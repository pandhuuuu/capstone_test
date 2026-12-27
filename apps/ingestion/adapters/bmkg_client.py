# apps/ingestion/adapters/bmkg_client.py
import re
import requests

from apps.analytics.disaster_filter import (
    is_recent_article,
    is_significant_earthquake,
    parse_published_datetime,
)
from .base import BaseScraperAdapter


def _parse_float(val, default=0.0) -> float:
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(val or ""))
    if not m:
        return default
    try:
        return float(m.group(0).replace(",", "."))
    except ValueError:
        return default


def _parse_coords(coord_str: str):
    parts = [p.strip() for p in str(coord_str or "").split(",")]
    if len(parts) != 2:
        return None, None
    try:
        return float(parts[0]), float(parts[1])
    except ValueError:
        return None, None


class BMKGAdapter(BaseScraperAdapter):
    def __init__(self, max_age_hours: float = 36.0, min_magnitude_terkini: float = 5.0):
        self.endpoint_autogempa = "https://data.bmkg.go.id/DataMKG/TEWS/autogempa.json"
        self.endpoint_terkini = "https://data.bmkg.go.id/DataMKG/TEWS/gempaterkini.json"
        self.max_age_hours = max_age_hours
        self.min_magnitude_terkini = min_magnitude_terkini

    def _build_event_item(self, data: dict, *, is_autogempa: bool) -> dict | None:
        raw_dt = data.get("DateTime") or f"{data.get('Tanggal', '')} {data.get('Jam', '')}".strip()
        if not is_recent_article(raw_dt, max_age_hours=self.max_age_hours):
            return None

        mag = _parse_float(data.get("Magnitude"), 0.0)
        depth_km = _parse_float(data.get("Kedalaman"), 0.0)
        dirasakan = (data.get("Dirasakan") or "").strip()

        # Terapkan kriteria signifikansi gempa SOP BNPB:
        # M >= 5.0 atau M >= 4.5 dengan intensitas >= III MMI
        if is_autogempa:
            if not is_significant_earthquake(f"M {mag:g}", "", dirasakan=dirasakan):
                return None
        else:
            if mag < self.min_magnitude_terkini:
                return None

        lat, lon = _parse_coords(data.get("Coordinates", ""))
        pub_dt = parse_published_datetime(raw_dt)
        slug_time = pub_dt.strftime("%Y%m%dT%H%M%S") if pub_dt else re.sub(r"\W+", "", raw_dt)[:16]

        wilayah = (data.get("Wilayah") or "Wilayah Indonesia").strip()
        title = f"GEMPA BUMI M {data.get('Magnitude')} - {wilayah}"
        summary_parts = [
            f"Pusat gempa berada di kedalaman {data.get('Kedalaman')}.",
            f"Waktu: {data.get('Tanggal')} {data.get('Jam')}.",
        ]
        if data.get("Coordinates"):
            summary_parts.append(f"Koordinat: {data.get('Coordinates')}.")
        if data.get("Potensi"):
            summary_parts.append(f"Potensi: {data.get('Potensi')}.")
        if dirasakan:
            summary_parts.append(f"Dirasakan (MMI): {dirasakan}.")
        summary = " ".join(summary_parts)

        shakemap = (data.get("Shakemap") or "").strip()
        if shakemap:
            url = f"https://data.bmkg.go.id/DataMKG/TEWS/{shakemap}"
        else:
            url = f"https://www.bmkg.go.id/gempabumi/gempabumi-terkini.bmkg#{slug_time}-M{mag:g}"

        return {
            "title": title,
            "summary": summary,
            "url": url,
            "source_name": "BMKG Open Data",
            "source_type": "API_GOV",
            "published_at": pub_dt.isoformat() if pub_dt else raw_dt,
            "event_type": "SEISMIC",
            "magnitude": mag,
            "depth_km": depth_km,
            "lat": lat,
            "lon": lon,
            "_dedup_key": slug_time,
        }

    def fetch_latest(self) -> list:
        results = []
        seen_keys = set()

        try:
            resp = requests.get(self.endpoint_autogempa, timeout=10)
            if resp.status_code == 200:
                data = resp.json().get("Infogempa", {}).get("gempa", {})
                if data:
                    item = self._build_event_item(data, is_autogempa=True)
                    if item:
                        seen_keys.add(item["_dedup_key"])
                        results.append(item)
        except Exception as e:
            print(f"[BMKGAdapter] Gagal mengambil autogempa: {e}")

        try:
            resp_terkini = requests.get(self.endpoint_terkini, timeout=10)
            if resp_terkini.status_code == 200:
                gempa_list = resp_terkini.json().get("Infogempa", {}).get("gempa", [])
                for g in gempa_list[:10]:
                    item = self._build_event_item(g, is_autogempa=False)
                    if item and item["_dedup_key"] not in seen_keys:
                        seen_keys.add(item["_dedup_key"])
                        results.append(item)
        except Exception as e:
            print(f"[BMKGAdapter] Gagal mengambil gempa terkini: {e}")

        return results
