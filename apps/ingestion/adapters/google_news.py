# apps/ingestion/adapters/google_news.py
import urllib.parse
import feedparser
from .base import BaseScraperAdapter

try:
    from googlenewsdecoder import gnewsdecoder
    HAS_DECODER = True
except ImportError:
    HAS_DECODER = False


class GoogleNewsAdapter(BaseScraperAdapter):
    """
    Adapter Agregator Google News Indonesia dengan kemampuan Multi-Cluster Thematic Query
    dan Resolusi URL Asli Penerbit (Direct Clean Publisher URL).
    """

    DEFAULT_CLUSTERS = [
        ("Hidrometeorologi", 'banjir OR "banjir bandang" OR longsor OR "tanah longsor" OR rob when:1d'),
        ("Geologi & Vulkanologi", 'gempa OR "gempa bumi" OR erupsi OR "gunung api" OR tsunami when:1d'),
        ("Cuaca Ekstrem & Karhutla", 'karhutla OR "kebakaran hutan" OR "kebakaran lahan" OR "puting beliung" OR "cuaca ekstrem" when:1d'),
        ("Isu Kemanusiaan & Bantuan", '"pengungsi bencana" OR "bantuan bencana" OR "posko pengungsian" when:1d')
    ]

    def __init__(self, query=None, limit_per_cluster=30):
        self.custom_query = query
        self.limit_per_cluster = limit_per_cluster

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

        for cluster_name, q in query_list:
            feed_url = self._build_url(q)
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:self.limit_per_cluster]:
                    raw_link = getattr(entry, "link", "").strip()
                    raw_title = getattr(entry, "title", "").strip()

                    title_parts = raw_title.rsplit(" - ", 1)
                    clean_title = title_parts[0].strip()
                    source_name = title_parts[1].strip() if len(title_parts) > 1 else "Google News"

                    title_key = clean_title.lower()
                    if raw_link in seen_links or title_key in seen_titles:
                        continue

                    seen_links.add(raw_link)
                    seen_titles.add(title_key)

                    raw_candidates.append({
                        "title": clean_title,
                        "summary": getattr(entry, "summary", clean_title),
                        "raw_link": raw_link,
                        "source_name": source_name,
                        "source_type": "RSS_PORTAL",
                        "published_at": getattr(entry, "published", ""),
                        "cluster_topic": cluster_name
                    })
            except Exception as e:
                print(f"[GoogleNewsAdapter] Gagal mengambil cluster '{cluster_name}': {e}")

        # Resolusi URL Google News menjadi URL asli penerbit langsung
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
                "cluster_topic": c["cluster_topic"]
            })

        return results
