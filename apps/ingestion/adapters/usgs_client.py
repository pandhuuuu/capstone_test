# apps/ingestion/adapters/usgs_client.py
import datetime
import zoneinfo
import requests
from .base import BaseScraperAdapter

WIB = zoneinfo.ZoneInfo("Asia/Jakarta")

class USGSAdapter(BaseScraperAdapter):
    """
    Adapter USGS (United States Geological Survey) Earthquake GeoJSON Feed.
    Open Data Internasional 100% Gratis untuk pembanding seismik di kawasan Indonesia.
    """

    def __init__(self, feed_level="2.5_day"):
        # feed_level pilihan: 'all_hour', 'all_day', '2.5_day', '4.5_day'
        self.endpoint = f"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{feed_level}.geojson"
        
        # Bounding Box Teritori Indonesia (Lintang: -11.5 s/d 6.5, Bujur: 95.0 s/d 141.5)
        self.min_lat = -11.5
        self.max_lat = 6.5
        self.min_lon = 95.0
        self.max_lon = 141.5

    def _is_indonesia_region(self, lat: float, lon: float, place_text: str) -> bool:
        if "indonesia" in place_text.lower():
            return True
        return (self.min_lat <= lat <= self.max_lat) and (self.min_lon <= lon <= self.max_lon)

    def fetch_latest(self) -> list:
        results = []
        try:
            resp = requests.get(self.endpoint, timeout=10)
            if resp.status_code != 200:
                return []

            features = resp.json().get("features", [])
            for feat in features:
                props = feat.get("properties", {})
                geometry = feat.get("geometry", {})
                coords = geometry.get("coordinates", [])

                if len(coords) < 3:
                    continue

                lon, lat, depth = coords[0], coords[1], coords[2]
                place = props.get("place", "Wilayah Perairan/Daratan Indonesia")
                mag = props.get("mag")

                # Filter khusus gempa di wilayah kepulauan Indonesia
                if not self._is_indonesia_region(lat, lon, place):
                    continue

                epoch_time = props.get("time")
                if epoch_time:
                    dt = datetime.datetime.fromtimestamp(epoch_time / 1000.0, tz=datetime.timezone.utc).astimezone(WIB)
                    waktu_str = dt.strftime("%d/%m/%Y %H:%M WIB")
                else:
                    waktu_str = "Waktu dalam konfirmasi"

                title = f"GEMPA BUMI USGS M {mag} - {place}"
                summary = (
                    f"Pusat gempa tercatat oleh USGS pada kedalaman {depth:.1f} km. "
                    f"Waktu: {waktu_str}. Koordinat: {lat:.2f}, {lon:.2f}."
                )

                results.append({
                    "title": title,
                    "summary": summary,
                    "url": props.get("url", "https://earthquake.usgs.gov"),
                    "source_name": "USGS Earthquake Hazards",
                    "source_type": "API_INTL",
                    "published_at": waktu_str
                })

        except Exception as e:
            print(f"[USGSAdapter] Gagal mengambil data seismik USGS: {e}")

        return results

