# apps/ingestion/adapters/national_rss.py
import requests
import feedparser
import urllib3

from apps.analytics.disaster_filter import (
    has_natural_disaster_signal,
    is_relevant_disaster_article,
    strip_html,
)
from .base import BaseScraperAdapter

# Nonaktifkan peringatan SSL tidak aman untuk kestabilan koneksi feed tertentu
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class NationalMediaRSSAdapter(BaseScraperAdapter):
    """
    Adapter untuk menarik berita bencana alam terkini langsung dari RSS feed resmi
    portal media daring nasional dan jaringan daerah di Indonesia.
    100% Gratis dan tanpa API Key.
    """

    DEFAULT_FEEDS = [
        {"name": "Antara Terkini", "url": "https://www.antaranews.com/rss/terkini.xml"},
        {"name": "CNN Indonesia", "url": "https://www.cnnindonesia.com/nasional/rss"},
        {"name": "Detik News", "url": "https://news.detik.com/rss"},
        {"name": "Sindonews Daerah", "url": "https://daerah.sindonews.com/rss"},
        {"name": "Tempo Nasional", "url": "https://rss.tempo.co/nasional"},
    ]

    DEFAULT_KEYWORDS = [
        "banjir", "banjir bandang", "banjir rob", "longsor", "tanah longsor",
        "gempa", "gempa bumi", "tsunami", "erupsi", "gunung api", "lahar dingin",
        "karhutla", "kebakaran hutan", "kebakaran lahan",
        "puting beliung", "angin kencang", "cuaca ekstrem", "gelombang tinggi",
        "abrasi", "kekeringan", "tanggul jebol",
    ]

    def __init__(
        self,
        feeds=None,
        keywords=None,
        limit_per_feed: int = 8,
        max_age_hours: float = 36.0,
        custom_categories: list[dict] | None = None,
    ):
        self.feeds = feeds or self.DEFAULT_FEEDS
        self.keywords = [k.lower() for k in (keywords or self.DEFAULT_KEYWORDS)]
        self.limit_per_feed = limit_per_feed
        self.max_age_hours = max_age_hours
        self.custom_categories = custom_categories or []
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 PusdalopsBot/1.0"
            )
        }

    def _matches_keywords(self, title: str, summary: str) -> bool:
        return has_natural_disaster_signal(title)

    def fetch_latest(self) -> list:
        results = []
        seen_urls = set()

        for feed_config in self.feeds:
            portal_name = feed_config["name"]
            feed_url = feed_config["url"]
            portal_count = 0

            try:
                resp = requests.get(
                    feed_url,
                    headers=self.headers,
                    timeout=8,
                    verify=False,
                )
                if resp.status_code != 200:
                    continue

                feed = feedparser.parse(resp.content)
                for entry in feed.entries:
                    if portal_count >= self.limit_per_feed:
                        break

                    link = getattr(entry, "link", "").strip()
                    if not link or link in seen_urls:
                        continue

                    title = strip_html(getattr(entry, "title", ""))
                    raw_summary = getattr(entry, "summary", "") or getattr(entry, "description", "") or title
                    summary = strip_html(raw_summary)
                    published_at = getattr(entry, "published", "") or getattr(entry, "updated", "")

                    is_valid, _reason = is_relevant_disaster_article(
                        title,
                        summary,
                        url=link,
                        published_at=published_at,
                        max_age_hours=self.max_age_hours,
                        custom_categories=self.custom_categories,
                    )
                    if not is_valid:
                        continue

                    seen_urls.add(link)
                    portal_count += 1
                    results.append({
                        "title": title,
                        "summary": summary,
                        "url": link,
                        "source_name": portal_name,
                        "source_type": "RSS_DIRECT",
                        "published_at": published_at,
                    })

            except Exception as e:
                print(f"[NationalMediaRSSAdapter] Error fetching {portal_name}: {e}")

        return results
