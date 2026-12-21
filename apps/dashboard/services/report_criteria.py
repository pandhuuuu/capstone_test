# apps/dashboard/services/report_criteria.py
"""
Engine evaluasi kriteria resmi penulisan Laporan Harian, Laporan Menonjol (Lapjol),
dan Gateway berdasarkan SOP Direktorat Koordinasi Pengendalian Operasi Darurat BNPB.
"""
from __future__ import annotations

import re
from typing import Any

KARHUTLA_PRIORITY_PROVINCES = (
    "riau",
    "jambi",
    "sumatera selatan",
    "sumsel",
    "kalimantan barat",
    "kalbar",
    "kalimantan tengah",
    "kalteng",
    "kalimantan selatan",
    "kalsel",
)

_MAG_PATTERN = re.compile(
    r"(?:magnitudo|mag|m)\s*[:=]?\s*(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)


def _extract_magnitude(ev: dict[str, Any]) -> float:
    lead = ev.get("lead_article") or {}
    text_blob = " ".join(
        [
            str(lead.get("judul") or ""),
            str(lead.get("isi_ringkas") or ""),
            str(ev.get("kondisi_mutakhir") or ""),
        ]
    )
    match = _MAG_PATTERN.search(text_blob)
    if not match:
        return 0.0
    try:
        return float(match.group(1).replace(",", "."))
    except ValueError:
        return 0.0


def evaluate_event_criteria(ev: dict[str, Any]) -> dict[str, Any]:
    """
    Mengevaluasi satu kejadian bencana terhadap 3 standar resmi BNPB:
    1. Laporan Harian (Ambang Batas + Pengecualian)
    2. Laporan Menonjol / Lapjol (Kejadian Berdampak Signifikan, cut-off 18.00 WIB)
    3. Gateway (1 MD / 100 terdampak / 10 rumah RB)
    """
    jenis = (ev.get("jenis_bencana") or "").lower()
    prov = (ev.get("provinsi_nama") or ev.get("wilayah_hierarchy") or "").lower()

    md = int(ev.get("korban_meninggal") or 0)
    hilang = int(ev.get("korban_hilang") or 0)
    luka_berat = int(ev.get("korban_luka_berat") or 0)
    luka_ringan = int(ev.get("korban_luka_ringan") or 0)
    luka_total = int(ev.get("korban_luka") or (luka_berat + luka_ringan))
    mengungsi = int(ev.get("korban_mengungsi") or 0)

    rb = int(ev.get("rumah_rusak_berat") or 0)
    rs = int(ev.get("rumah_rusak_sedang") or 0)
    rr = int(ev.get("rumah_rusak_ringan") or 0)
    terendam = int(ev.get("rumah_terendam") or 0)
    fasum = int(ev.get("fasum") or 0)
    luas_ha = float(ev.get("luas_ha") or 0.0)
    is_isu_bantuan = bool(ev.get("is_isu_bantuan"))

    rumah_rusak_total = rb + rs + rr
    bangunan_rusak = rumah_rusak_total + fasum
    ada_dampak_manusia = (md + hilang + luka_total + mengungsi) > 0
    ada_kerusakan_infra = (bangunan_rusak + terendam) > 0
    ada_dampak_atau_infra = ada_dampak_manusia or ada_kerusakan_infra
    ada_korban_berat = (md >= 1) or (hilang >= 1) or (luka_berat >= 1)
    magnitudo = _extract_magnitude(ev) if "gempa" in jenis else 0.0

    # =========================================================================
    # 1. KRITERIA LAPORAN HARIAN (Ambang batas + Pengecualian)
    # =========================================================================
    alasan_harian: list[str] = []
    if md >= 1:
        alasan_harian.append(f"Jiwa MD ≥ 1 ({md} jiwa)")
    if hilang >= 1:
        alasan_harian.append(f"Jiwa Hilang ≥ 1 ({hilang} jiwa)")
    if mengungsi >= 50:
        alasan_harian.append(f"Jiwa Terdampak/Mengungsi ≥ 50 ({mengungsi} jiwa)")
    if luka_total >= 5:
        alasan_harian.append(f"Jiwa Luka ≥ 5 ({luka_total} jiwa)")
    if luka_berat >= 1:
        alasan_harian.append(f"Jiwa Luka Berat ≥ 1 ({luka_berat} jiwa)")
    if bangunan_rusak >= 5:
        alasan_harian.append(f"Rumah/Fasum rusak ≥ 5 unit ({bangunan_rusak} unit)")
    if luas_ha >= 1.0:
        alasan_harian.append(f"Lahan terbakar/terdampak ≥ 1 Ha ({luas_ha:g} Ha)")

    # Pengecualian Laporan Harian
    if is_isu_bantuan:
        alasan_harian.append("Pengecualian: Permintaan bantuan nasional / atensi")
    if "gempa" in jenis and (magnitudo > 5.0 or ada_dampak_atau_infra):
        mag_lbl = f"M {magnitudo:g}" if magnitudo > 5.0 else "berdampak"
        alasan_harian.append(f"Pengecualian: Gempabumi ({mag_lbl})")
    if "tsunami" in jenis and ada_dampak_atau_infra:
        alasan_harian.append("Pengecualian: Tsunami berdampak")
    if ("erupsi" in jenis or "gunung" in jenis) and ada_dampak_atau_infra:
        alasan_harian.append("Pengecualian: Erupsi Gunung Api berdampak")
    if ("konflik" in jenis or "sosial" in jenis) and ada_dampak_atau_infra:
        alasan_harian.append("Pengecualian: Konflik Sosial berdampak")

    lolos_harian = len(alasan_harian) > 0

    # =========================================================================
    # 2. KRITERIA LAPORAN MENONJOL (LAPJOL — Cut-off 18.00 WIB)
    # =========================================================================
    alasan_menonjol: list[str] = []
    if "banjir" in jenis or "kekeringan" in jenis:
        if mengungsi >= 200:
            alasan_menonjol.append(f"Banjir/Kekeringan ≥ 200 jiwa ({mengungsi} jiwa)")
        if luas_ha >= 10.0:
            alasan_menonjol.append(f"Lahan pertanian terdampak ≥ 10 Ha ({luas_ha:g} Ha)")
        if ada_korban_berat:
            alasan_menonjol.append("Banjir/Kekeringan dengan korban MD/Hilang/Luka Berat")
    elif any(k in jenis for k in ("longsor", "cuaca", "puting", "angin", "gelombang", "abrasi")):
        if mengungsi >= 80:
            alasan_menonjol.append(f"Longsor/Cuaca/Abrasi ≥ 80 jiwa ({mengungsi} jiwa)")
        if ada_korban_berat:
            alasan_menonjol.append("Longsor/Cuaca/Abrasi dengan korban MD/Hilang/Luka Berat")
        if bangunan_rusak >= 10:
            alasan_menonjol.append(f"Rumah/Fasum rusak ≥ 10 unit ({bangunan_rusak} unit)")
    elif "karhutla" in jenis or "kebakaran hutan" in jenis or "lahan" in jenis:
        in_priority_prov = any(p in prov for p in KARHUTLA_PRIORITY_PROVINCES)
        if luas_ha >= 2.0:
            alasan_menonjol.append(f"Karhutla ≥ 2 Ha ({luas_ha:g} Ha)")
        if in_priority_prov and (luas_ha > 0 or is_isu_bantuan):
            alasan_menonjol.append("Karhutla di 6 provinsi prioritas")
    elif "gempa" in jenis and (magnitudo > 5.0 or ada_dampak_atau_infra):
        alasan_menonjol.append(f"Gempabumi {f'M {magnitudo:g}' if magnitudo > 5.0 else 'berdampak'}")
    elif "tsunami" in jenis and ada_dampak_atau_infra:
        alasan_menonjol.append("Tsunami berdampak")
    elif ("erupsi" in jenis or "gunung" in jenis) and ada_dampak_atau_infra:
        alasan_menonjol.append("Erupsi Gunung Api berdampak")
    elif ("konflik" in jenis or "sosial" in jenis) and ada_dampak_atau_infra:
        alasan_menonjol.append("Konflik Sosial berdampak")
    elif is_isu_bantuan:
        alasan_menonjol.append("Atensi pimpinan / bantuan nasional")

    lolos_menonjol = len(alasan_menonjol) > 0

    # =========================================================================
    # 3. KRITERIA GATEWAY
    # =========================================================================
    alasan_gateway: list[str] = []
    if md >= 1:
        alasan_gateway.append(f"Korban MD ≥ 1 ({md} jiwa)")
    if mengungsi >= 100:
        alasan_gateway.append(f"Terdampak ≥ 100 jiwa ({mengungsi} jiwa)")
    if rb >= 10:
        alasan_gateway.append(f"Rumah Rusak Berat ≥ 10 ({rb} unit)")

    lolos_gateway = len(alasan_gateway) > 0

    return {
        "lolos_laporan_harian": lolos_harian,
        "alasan_laporan_harian": alasan_harian,
        "lolos_laporan_menonjol": lolos_menonjol,
        "alasan_laporan_menonjol": alasan_menonjol,
        "lolos_gateway": lolos_gateway,
        "alasan_gateway": alasan_gateway,
        "ringkasan_alasan": "; ".join(alasan_harian[:3]) if alasan_harian else "Belum memenuhi ambang batas otomatis",
    }


def filter_events_by_sop_mode(events: list[dict[str, Any]], sop_mode: str) -> list[dict[str, Any]]:
    """Menyaring daftar kejadian berdasarkan mode SOP BNPB yang dipilih."""
    mode = (sop_mode or "semua").strip().lower()
    if mode == "laporan_harian":
        return [e for e in events if (e.get("sop") or evaluate_event_criteria(e))["lolos_laporan_harian"]]
    if mode == "laporan_menonjol":
        return [e for e in events if (e.get("sop") or evaluate_event_criteria(e))["lolos_laporan_menonjol"]]
    if mode == "gateway":
        return [e for e in events if (e.get("sop") or evaluate_event_criteria(e))["lolos_gateway"]]
    return events
