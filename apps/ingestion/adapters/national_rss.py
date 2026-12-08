# apps/ingestion/adapters/national_rss.py
import requests
import feedparser
import urllib3
from .base import BaseScraperAdapter

# Nonaktifkan peringatan SSL tidak aman untuk kestabilan koneksi feed tertentu
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class NationalMediaRSSAdapter(BaseScraperAdapter):
    """
    Adapter untuk menarik berita bencana langsung dari RSS feed resmi
    portal media daring nasional dan jaringan daerah terkemuka di Indonesia.
    100% Gratis dan tanpa API Key.
    """

    DEFAULT_FEEDS = [
        {"name": "Antara Warta Bumi", "url": "https://www.antaranews.com/rss/warta-bumi.xml"},
        {"name": "Antara Terkini", "url": "https://www.antaranews.com/rss/terkini.xml"},
        {"name": "CNN Indonesia", "url": "https://www.cnnindonesia.com/nasional/rss"},
        {"name": "Detik News", "url": "https://news.detik.com/rss"},
        {"name": "Sindonews Daerah", "url": "https://daerah.sindonews.com/rss"},
        {"name": "Tempo Nasional", "url": "https://rss.tempo.co/nasional"},
    ]

    DEFAULT_KEYWORDS = [
        "banjir", "longsor", "gempa", "bencana", "karhutla", "kebakaran",
        "cuaca", "hujan", "angin", "puting beliung", "rob", "abrasi",
        "erupsi", "gunung api", "tsunami", "kekeringan", "korban",
        "mengungsi", "pengungsi", "posko", "bpbd", "bnpb", "tanggul"
    ]

    def __init__(self, feeds=None, keywords=None):
        self.feeds = feeds or self.DEFAULT_FEEDS
        self.keywords = [k.lower() for k in (keywords or self.DEFAULT_KEYWORDS)]
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 PusdalopsBot/1.0"
        }

    def _matches_keywords(self, title: str, summary: str) -> bool:
        content = f"{title} {summary}".lower()
        return any(k in content for k in self.keywords)

    def fetch_latest(self) -> list:
        results = []
        seen_urls = set()

        for feed_config in self.feeds:
            portal_name = feed_config["name"]
            feed_url = feed_config["url"]

            try:
                resp = requests.get(
                    feed_url,
                    headers=self.headers,
                    timeout=8,
                    verify=False
                )
                if resp.status_code != 200:
                    continue

                feed = feedparser.parse(resp.content)
                for entry in feed.entries:
                    link = getattr(entry, "link", "").strip()
                    if not link or link in seen_urls:
                        continue

                    title = getattr(entry, "title", "").strip()
                    summary = getattr(entry, "summary", "") or getattr(entry, "description", "") or title

                    # Filter hanya berita yang memuat indikasi kebencanaan
                    if not self._matches_keywords(title, summary):
                        continue

                    seen_urls.add(link)
                    results.append({
                        "title": title,
                        "summary": summary,
                        "url": link,
                        "source_name": portal_name,
                        "source_type": "RSS_DIRECT",
                        "published_at": getattr(entry, "published", "")
                    })

            except Exception as e:
                # Kegagalan salah satu feed tidak boleh menghentikan feed lainnya
                print(f"[NationalMediaRSSAdapter] Error fetching {portal_name}: {e}")

        return results

