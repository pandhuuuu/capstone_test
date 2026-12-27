# apps/ingestion/adapters/google_news.py
import urllib.parse
import feedparser

from apps.analytics.disaster_filter import is_relevant_disaster_article, strip_html
from .base import BaseScraperAdapter

try:
    from googlenewsdecoder import gnewsdecoder
    HAS_DECODER = True
except ImportError:
    HAS_DECODER = False


class GoogleNewsAdapter(BaseScraperAdapter):
    """
    Adapter Agregator Google News Indonesia dengan Multi-Cluster Thematic Query
    khusus kejadian bencana alam aktual di Indonesia dan penyaringan konten non-bencana.
    """

    DEFAULT_CLUSTERS = [
        (
            "Banjir & Tanah Longsor",
            '("banjir" OR "banjir bandang" OR "tanah longsor" OR "banjir rob") '
            '(merendam OR terendam OR menerjang OR mengungsi OR tertutup OR terputus OR BPBD) '
            '-tips -museum -ziarah -peringatan -konser -salurkan -sembako -banpres -Ekuador -Sudan when:1d',
        ),
        (
            "Gempa Bumi & Erupsi",
            '("gempa bumi" OR "gempa" OR "erupsi" OR "gunung api" OR "lahar dingin") '
            '(BMKG OR PVMBG OR BPBD OR mengguncang OR meletus OR "kolom abu" OR "lava pijar") '
            '-"22 tahun" -museum -ziarah -peringatan -tips -salurkan when:1d',
        ),
        (
            "Cuaca Ekstrem & Karhutla",
            '("puting beliung" OR "angin kencang" OR "cuaca ekstrem" OR "karhutla" OR "kebakaran hutan" OR "kebakaran lahan") '
            '(rusak OR roboh OR tumbang OR terbakar OR melanda OR menerjang OR BPBD) '
            '-tips -peringatan -kamtibmas -pendakian -orangutan -salurkan -banpres -peralatan when:1d',
        ),
        (
            "Dampak & Pengungsian Bencana",
            '("pengungsi banjir" OR "pengungsi longsor" OR "pengungsi erupsi" OR "rumah terendam" OR "warga mengungsi" OR "keluhkan bantuan") '
            '(BPBD OR BNPB OR Indonesia) -Palestina -Sudan -Gaza -konser -salurkan -sembako when:1d',
        ),
    ]

    def __init__(self, query=None, limit_per_cluster=15, max_age_hours: float = 36.0):
        self.custom_query = query
        self.limit_per_cluster = limit_per_cluster
        self.max_age_hours = max_age_hours

    def _build_url(self, q: str) -> str:
        encoded_query = urllib.parse.quote_plus(q)
        return f"https://news.google.com/rss/search?q={encoded_query}&hl=id&gl=ID&ceid=ID:id"

    def fetch_latest(self) -> list:
        raw_candidates = []
        seen_links = set()
        seen_titles = set()

        if self.custom_query:
            query_list = [("Kustom", self.custom_query)]
        else:
            query_list = self.DEFAULT_CLUSTERS

        scan_limit = max(self.limit_per_cluster * 3, 25)

        for cluster_name, q in query_list:
            feed_url = self._build_url(q)
            accepted_in_cluster = 0
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:scan_limit]:
                    if accepted_in_cluster >= self.limit_per_cluster:
                        break

                    raw_link = getattr(entry, "link", "").strip()
                    raw_title = getattr(entry, "title", "").strip()
                    if not raw_title:
                        continue

                    title_parts = raw_title.rsplit(" - ", 1)
                    clean_title = strip_html(title_parts[0])
                    source_name = strip_html(title_parts[1]) if len(title_parts) > 1 else "Google News"

                    title_key = clean_title.lower()
                    if raw_link in seen_links or title_key in seen_titles:
                        continue

                    clean_summary = strip_html(getattr(entry, "summary", "") or clean_title)
                    published_at = getattr(entry, "published", "") or ""

                    is_valid, _reason = is_relevant_disaster_article(
                        clean_title,
                        clean_summary,
                        url=raw_link,
                        published_at=published_at,
                        max_age_hours=self.max_age_hours,
                    )
                    if not is_valid:
                        continue

                    seen_links.add(raw_link)
                    seen_titles.add(title_key)
                    accepted_in_cluster += 1

                    raw_candidates.append({
                        "title": clean_title,
                        "summary": clean_summary,
                        "raw_link": raw_link,
                        "source_name": source_name,
                        "source_type": "RSS_PORTAL",
                        "published_at": published_at,
                        "cluster_topic": cluster_name,
                    })
            except Exception as e:
                print(f"[GoogleNewsAdapter] Gagal mengambil cluster '{cluster_name}': {e}")

        # Resolusi URL Google News menjadi URL asli penerbit langsung (jika paket tersedia)
        direct_url_map = {}
        if HAS_DECODER and raw_candidates:
            all_raw_links = [c["raw_link"] for c in raw_candidates]
            try:
                decoded_batch = gnewsdecoder(all_raw_links)
                if isinstance(decoded_batch, list):
                    for raw_url, dec_item in zip(all_raw_links, decoded_batch):
                        if isinstance(dec_item, dict) and dec_item.get("decoded_url"):
                            direct_url_map[raw_url] = dec_item["decoded_url"]
            except Exception as e:
                print(f"[GoogleNewsAdapter] Error decoding batch Google URLs: {e}")

        results = []
        for c in raw_candidates:
            clean_url = direct_url_map.get(c["raw_link"], c["raw_link"])
            results.append({
                "title": c["title"],
                "summary": c["summary"],
                "url": clean_url,
                "source_name": c["source_name"],
                "source_type": c["source_type"],
                "published_at": c["published_at"],
                "cluster_topic": c["cluster_topic"],
            })

        return results
