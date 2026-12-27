# apps/ingestion/adapters/usgs_client.py
import datetime
import re
import zoneinfo
import requests

from apps.analytics.disaster_filter import is_recent_article
from .base import BaseScraperAdapter

WIB = zoneinfo.ZoneInfo("Asia/Jakarta")

# Negara / wilayah tetangga yang masuk bounding box persegi tetapi BUKAN Indonesia
_NON_INDONESIA_PLACE_PATTERN = re.compile(
    r"\b(?:philippines|timor\s+leste|timor-leste|malaysia|singapore|brunei|"
    r"papua\s+new\s+guinea|australia|palau|micronesia|vietnam|thailand|india|myanmar|"
    r"sarangani|mindanao|lospalos|dili|sabah|sarawak|nicobar|andaman)\b",
    re.IGNORECASE,
)

# Perairan resmi Indonesia pada label USGS yang kadang tidak menulis kata 'Indonesia'
_INDONESIA_SEA_PATTERN = re.compile(
    r"\b(?:banda\s+sea|molucca\s+sea|seram\s+sea|flores\s+sea|savu\s+sea|"
    r"java\s+sea|bali\s+sea|halmahera\s+sea|celebes\s+sea|sulawesi\s+sea|"
    r"arafura\s+sea|sunda\s+strait|makassar\s+strait|lombok\s+strait|"
    r"kepulauan\s+(?:mentawai|talaud|sangihe|barat\s+daya|babars?)|"
    r"sumatra|java|sulawesi|maluku|halmahera|irian\s+jaya|papua,\s*indonesia)\b",
    re.IGNORECASE,
)


class USGSAdapter(BaseScraperAdapter):
    """
    Adapter USGS (United States Geological Survey) Earthquake GeoJSON Feed.
    Open Data Internasional 100% Gratis khusus gempa signifikan di wilayah Indonesia.
    """

    def __init__(self, feed_level="2.5_day", max_age_hours: float = 36.0):
        # feed_level pilihan: 'all_hour', 'all_day', '2.5_day', '4.5_day'
        self.endpoint = f"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{feed_level}.geojson"
        self.max_age_hours = max_age_hours

        # Bounding Box Teritori Indonesia (Lintang: -11.5 s/d 6.5, Bujur: 95.0 s/d 141.5)
        self.min_lat = -11.5
        self.max_lat = 6.5
        self.min_lon = 95.0
        self.max_lon = 141.5

    def _is_indonesia_region(self, lat: float, lon: float, place_text: str) -> bool:
        place = (place_text or "").strip()
        if not place:
            return False

        # 1. Tolak keras jika USGS menandai negara tetangga (Filipina, Timor Leste, PNG, Malaysia, dll.)
        if _NON_INDONESIA_PLACE_PATTERN.search(place):
            return False

        # 2. Terima jika eksplisit berlabel Indonesia
        if re.search(r"\bindonesia\b", place, re.IGNORECASE):
            return True

        # 3. Terima jika perairan Indonesia dan berada dalam bounding box teritori Indonesia
        in_bbox = (self.min_lat <= lat <= self.max_lat) and (self.min_lon <= lon <= self.max_lon)
        if in_bbox and _INDONESIA_SEA_PATTERN.search(place):
            return True

        return False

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

                lon, lat, depth = float(coords[0]), float(coords[1]), float(coords[2])
                place = props.get("place") or ""
                mag = props.get("mag")
                if mag is None:
                    continue
                mag = float(mag)

                # Filter khusus gempa di wilayah kepulauan Indonesia
                if not self._is_indonesia_region(lat, lon, place):
                    continue

                # Filter signifikansi: M >= 5.0 atau gempa dangkal M >= 4.5 (<= 60 km)
                if mag < 5.0 and not (mag >= 4.5 and depth <= 60.0):
                    continue

                epoch_time = props.get("time")
                if epoch_time:
                    dt = datetime.datetime.fromtimestamp(epoch_time / 1000.0, tz=datetime.timezone.utc).astimezone(WIB)
                    iso_str = dt.isoformat()
                    waktu_str = dt.strftime("%d/%m/%Y %H:%M WIB")
                    if not is_recent_article(iso_str, max_age_hours=self.max_age_hours):
                        continue
                else:
                    iso_str = ""
                    waktu_str = "Waktu dalam konfirmasi"

                title = f"GEMPA BUMI USGS M {mag:g} - {place}"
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
                    "published_at": iso_str or waktu_str,
                    "event_type": "SEISMIC",
                    "magnitude": mag,
                    "depth_km": depth,
                    "lat": lat,
                    "lon": lon,
                })

        except Exception as e:
            print(f"[USGSAdapter] Gagal mengambil data seismik USGS: {e}")

        return results
