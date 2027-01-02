# apps/dashboard/services/wa_formatter.py
import datetime
import re
from typing import Any

from apps.sanity_client.repositories import (
    DEFAULT_KOP_CONFIG,
    WIB,
    format_kerusakan_text,
    format_korban_text,
    has_pending_impact_data,
    is_system_placeholder_text,
    now_wib,
    sanitize_operational_text,
)

_NON_SPECIFIC_LOCATIONS = {
    "",
    "-",
    "nasional",
    "wilayah nasional",
    "wilayah indonesia",
    "indonesia",
}


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _safe_int(val: Any) -> int:
    try:
        return max(0, int(val or 0))
    except (TypeError, ValueError):
        return 0


def _safe_float(val: Any) -> float:
    try:
        return max(0.0, float(val or 0))
    except (TypeError, ValueError):
        return 0.0


def _fmt_id_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _join_id(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} dan {items[1]}"
    return f"{', '.join(items[:-1])}, dan {items[-1]}"


def _ev_int(ev: Any, flat_key: str, nested_block: str, nested_key: str) -> int:
    val = _get(ev, flat_key, None)
    if val is not None and val != "":
        return _safe_int(val)
    block = _get(ev, nested_block, None)
    if isinstance(block, dict):
        return _safe_int(block.get(nested_key))
    return 0


def _ev_float(ev: Any, flat_key: str, nested_block: str, nested_key: str) -> float:
    val = _get(ev, flat_key, None)
    if val is not None and val != "":
        return _safe_float(val)
    block = _get(ev, nested_block, None)
    if isinstance(block, dict):
        return _safe_float(block.get(nested_key))
    return 0.0


def _ev_luka(ev: Any) -> int:
    val = _get(ev, "korban_luka", None)
    if val is not None and val != "":
        luka = _safe_int(val)
        if luka > 0:
            return luka
    lb = _ev_int(ev, "korban_luka_berat", "dampak_korban", "luka_berat")
    lr = _ev_int(ev, "korban_luka_ringan", "dampak_korban", "luka_ringan")
    return lb + lr


def _stat_int(
    stats: dict | None,
    stat_keys: tuple[str, ...],
    events: list[dict],
    flat_key: str,
    nested_block: str,
    nested_key: str,
) -> int:
    if isinstance(stats, dict):
        for k in stat_keys:
            if k in stats and stats[k] is not None:
                return _safe_int(stats[k])
    return sum(_ev_int(e, flat_key, nested_block, nested_key) for e in events)


def _stat_float(
    stats: dict | None,
    stat_keys: tuple[str, ...],
    events: list[dict],
    flat_key: str,
    nested_block: str,
    nested_key: str,
) -> float:
    if isinstance(stats, dict):
        for k in stat_keys:
            if k in stats and stats[k] is not None:
                return _safe_float(stats[k])
    return round(sum(_ev_float(e, flat_key, nested_block, nested_key) for e in events), 2)


def _safe_now_wib() -> datetime.datetime:
    try:
        return now_wib()
    except Exception:
        return datetime.datetime.now(tz=WIB)


def _is_boilerplate_summary(text: str) -> bool:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return True
    if "buka tautan sumber asli" in clean.lower():
        return True
    return is_system_placeholder_text(clean)


def _truncate_text(text: str, max_len: int = 220) -> str:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if len(clean) <= max_len:
        return clean
    cut = clean[: max_len - 3].rstrip()
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return f"{cut}..."


def build_infografis_narrative(
    events: list[dict],
    current_cycle: dict | None = None,
    *,
    stats: dict | None = None,
    category_summary: list[dict] | None = None,
) -> str:
    """
    Menghasilkan narasi penjelasan Bagian B (Infografis Bencana Indonesia)
    dalam bahasa Indonesia resmi kedinasan BNPB secara otomatis dari statistik siklus.
    """
    event_list = list(events or [])
    if not event_list:
        return (
            "Pada periode pemantauan ini tidak terdapat kejadian bencana yang tercatat "
            "dalam Logbook Pusdalops BNPB."
        )

    # 1. Periode, total kejadian, dan sebaran provinsi
    periode_raw = ""
    if current_cycle:
        for key in ("tanggal_laporan", "range_display", "kode_siklus"):
            cand = str(_get(current_cycle, key, "") or "").strip()
            if cand and cand != "-":
                periode_raw = cand
                break
    periode_phrase = f"periode {periode_raw}" if periode_raw else "periode pemantauan ini"

    total_kejadian = (
        _safe_int(stats["total_kejadian"])
        if isinstance(stats, dict) and stats.get("total_kejadian") is not None
        else len(event_list)
    )

    provinces: set[str] = set()
    for ev in event_list:
        prov = str(_get(ev, "provinsi_nama", "") or "").strip()
        if prov.lower() in _NON_SPECIFIC_LOCATIONS:
            hier = str(_get(ev, "wilayah_hierarchy", "") or "").strip()
            if ">" in hier:
                prov = hier.split(">", 1)[0].strip()
            else:
                prov = hier
        if prov.lower() not in _NON_SPECIFIC_LOCATIONS:
            provinces.add(prov)

    if len(provinces) == 1:
        prov_phrase = f"di 1 provinsi ({next(iter(provinces))})"
    elif len(provinces) > 1:
        prov_phrase = f"di {_fmt_id_int(len(provinces))} provinsi"
    else:
        prov_phrase = "di wilayah Indonesia"

    sentences = [
        f"Berdasarkan rekapitulasi kejadian bencana pada {periode_phrase}, tercatat sebanyak "
        f"{_fmt_id_int(total_kejadian)} kejadian bencana {prov_phrase}."
    ]

    # 2. Jenis bencana dominan / sebaran jenis bencana
    cats: list[tuple[str, int]] = []
    if category_summary:
        for item in category_summary:
            if not isinstance(item, dict):
                continue
            nama = str(item.get("nama") or item.get("jenis_bencana") or "").strip()
            jumlah = _safe_int(item.get("jumlah"))
            if nama and jumlah > 0:
                cats.append((nama, jumlah))
        cats.sort(key=lambda x: (-x[1], x[0]))
    if not cats:
        cat_counter: dict[str, int] = {}
        for ev in event_list:
            jenis = str(_get(ev, "jenis_bencana", "") or "Lainnya").strip() or "Lainnya"
            cat_counter[jenis] = cat_counter.get(jenis, 0) + 1
        cats = sorted(cat_counter.items(), key=lambda x: (-x[1], x[0]))

    if len(cats) == 1:
        sentences.append(f"Seluruh kejadian merupakan jenis {cats[0][0]}.")
    elif len(cats) == 2:
        (n1, c1), (n2, c2) = cats
        if c1 > c2:
            sentences.append(
                f"Kejadian didominasi oleh {n1} ({_fmt_id_int(c1)} kejadian), "
                f"diikuti {n2} ({_fmt_id_int(c2)} kejadian)."
            )
        else:
            sentences.append(
                f"Sebaran kejadian terdiri atas {n1} ({_fmt_id_int(c1)} kejadian) "
                f"dan {n2} ({_fmt_id_int(c2)} kejadian)."
            )
    elif len(cats) >= 3:
        (n1, c1), (n2, c2), (n3, c3) = cats[:3]
        if len(cats) == 3:
            if c1 > c2:
                sentences.append(
                    f"Kejadian didominasi oleh {n1} ({_fmt_id_int(c1)} kejadian), "
                    f"diikuti {n2} ({_fmt_id_int(c2)} kejadian), dan {n3} ({_fmt_id_int(c3)} kejadian)."
                )
            else:
                sentences.append(
                    f"Sebaran kejadian meliputi {n1} ({_fmt_id_int(c1)} kejadian), "
                    f"{n2} ({_fmt_id_int(c2)} kejadian), dan {n3} ({_fmt_id_int(c3)} kejadian)."
                )
        else:
            sisa_jenis = len(cats) - 3
            sisa_kejadian = sum(c for _, c in cats[3:])
            if c1 > c2:
                sentences.append(
                    f"Kejadian didominasi oleh {n1} ({_fmt_id_int(c1)} kejadian), "
                    f"diikuti {n2} ({_fmt_id_int(c2)} kejadian), {n3} ({_fmt_id_int(c3)} kejadian), "
                    f"serta {_fmt_id_int(sisa_kejadian)} kejadian dari {_fmt_id_int(sisa_jenis)} jenis bencana lainnya."
                )
            else:
                sentences.append(
                    f"Sebaran kejadian meliputi {n1} ({_fmt_id_int(c1)} kejadian), "
                    f"{n2} ({_fmt_id_int(c2)} kejadian), {n3} ({_fmt_id_int(c3)} kejadian), "
                    f"serta {_fmt_id_int(sisa_kejadian)} kejadian dari {_fmt_id_int(sisa_jenis)} jenis bencana lainnya."
                )

    # 3. Ringkasan dampak korban jiwa
    total_meninggal = _stat_int(stats, ("total_meninggal",), event_list, "korban_meninggal", "dampak_korban", "meninggal")
    total_hilang = _stat_int(stats, ("total_hilang",), event_list, "korban_hilang", "dampak_korban", "hilang")
    if isinstance(stats, dict) and stats.get("total_luka") is not None:
        total_luka = _safe_int(stats["total_luka"])
    else:
        total_luka = sum(_ev_luka(e) for e in event_list)
    total_mengungsi = _stat_int(stats, ("total_mengungsi",), event_list, "korban_mengungsi", "dampak_korban", "mengungsi")

    korban_parts: list[str] = []
    if total_meninggal > 0:
        korban_parts.append(f"{_fmt_id_int(total_meninggal)} jiwa meninggal dunia")
    if total_hilang > 0:
        korban_parts.append(f"{_fmt_id_int(total_hilang)} jiwa hilang")
    if total_luka > 0:
        korban_parts.append(f"{_fmt_id_int(total_luka)} jiwa luka-luka")
    if total_mengungsi > 0:
        korban_parts.append(f"{_fmt_id_int(total_mengungsi)} jiwa menderita & mengungsi")

    if korban_parts:
        sentences.append(f"Dari sisi dampak korban jiwa, tercatat {_join_id(korban_parts)}.")
    else:
        any_korban_pending = any(
            _get(e, "korban_status") == "DALAM_PENDATAAN" or _get(e, "korban_sebagian_pendataan")
            for e in event_list
        )
        if any_korban_pending:
            sentences.append("Dari sisi dampak korban jiwa, belum tercatat adanya korban terverifikasi.")
        else:
            sentences.append("Dari sisi dampak korban jiwa, tercatat nihil korban jiwa.")

    # 4. Ringkasan dampak kerusakan rumah / fasilitas umum / lahan
    total_rb = _stat_int(
        stats, ("total_rumah_rb", "total_rusak_berat"), event_list, "rumah_rusak_berat", "dampak_kerusakan", "rumah_rb"
    )
    total_rs = _stat_int(
        stats, ("total_rumah_rs", "total_rusak_sedang"), event_list, "rumah_rusak_sedang", "dampak_kerusakan", "rumah_rs"
    )
    total_rr = _stat_int(
        stats, ("total_rumah_rr", "total_rusak_ringan"), event_list, "rumah_rusak_ringan", "dampak_kerusakan", "rumah_rr"
    )
    total_terendam = _stat_int(
        stats, ("total_terendam", "total_rumah_terendam"), event_list, "rumah_terendam", "dampak_kerusakan", "rumah_terendam"
    )
    if isinstance(stats, dict) and stats.get("total_rumah") is not None:
        total_rumah = _safe_int(stats["total_rumah"])
    else:
        total_rumah = total_rb + total_rs + total_rr + total_terendam
    total_fasum = _stat_int(stats, ("total_fasum",), event_list, "fasum", "dampak_kerusakan", "fasum")
    total_luas_ha = _stat_float(stats, ("total_luas_ha",), event_list, "luas_ha", "dampak_kerusakan", "luas_ha")

    rumah_details: list[str] = []
    if total_rb > 0:
        rumah_details.append(f"{_fmt_id_int(total_rb)} rusak berat")
    if total_rs > 0:
        rumah_details.append(f"{_fmt_id_int(total_rs)} rusak sedang")
    if total_rr > 0:
        rumah_details.append(f"{_fmt_id_int(total_rr)} rusak ringan")
    if total_terendam > 0:
        rumah_details.append(f"{_fmt_id_int(total_terendam)} terendam")

    kerusakan_clauses: list[str] = []
    if total_rumah > 0:
        if rumah_details:
            kerusakan_clauses.append(f"{_fmt_id_int(total_rumah)} unit rumah terdampak ({_join_id(rumah_details)})")
        else:
            kerusakan_clauses.append(f"{_fmt_id_int(total_rumah)} unit rumah terdampak")
    if total_fasum > 0:
        kerusakan_clauses.append(f"{_fmt_id_int(total_fasum)} unit fasilitas umum terdampak")
    if total_luas_ha > 0:
        luas_str = f"{total_luas_ha:g}".replace(".", ",")
        kerusakan_clauses.append(f"lahan terdampak seluas ± {luas_str} Ha")

    if kerusakan_clauses:
        sentences.append(f"Sementara itu, dampak kerusakan materiil meliputi {_join_id(kerusakan_clauses)}.")
    else:
        any_kerusakan_pending = any(
            _get(e, "kerusakan_status") == "DALAM_PENDATAAN" or _get(e, "kerusakan_sebagian_pendataan")
            for e in event_list
        )
        if any_kerusakan_pending:
            sentences.append("Sementara itu, rincian kerusakan rumah dan fasilitas umum masih dalam pendataan.")
        else:
            sentences.append("Sementara itu, dampak kerusakan rumah dan fasilitas umum tercatat nihil.")

    # 5. Catatan pendataan lapangan BPBD bila ada dampak yang belum final
    if has_pending_impact_data(event_list):
        sentences.append(
            "Sebagian data dampak pada kejadian tertentu masih dalam proses pendataan lapangan oleh BPBD setempat."
        )

    return " ".join(sentences)


def format_wa_sitrep(
    verified_events: list[dict],
    current_cycle: dict,
    narasi_draft: str = "",
    custom_payload: dict | None = None,
    kop_config: dict | None = None,
) -> str:
    """
    Menghasilkan ringkasan teks Laporan Harian Dit. Koordalops BNPB
    yang siap disiarkan ke WhatsApp Pimpinan dan Posko Pusdalops BNPB.
    """
    custom = custom_payload or {}
    kop = {**DEFAULT_KOP_CONFIG, **(kop_config or {})}
    tanggal_laporan = (custom.get("tanggal_laporan") or "").strip() or str(_get(current_cycle, "range_display", "-"))
    lines = [
        f"*{kop['instansi'].upper()}*",
        "*LAPORAN HARIAN DIT. KOORDALOPS BNPB*",
        f"*{tanggal_laporan}*",
        "----------------------------------------",
        "",
    ]

    if narasi_draft:
        lines.append(narasi_draft.strip())
        lines.append("")

    lines.append("*A. Kejadian Bencana*")
    lines.append("")

    custom_events = custom.get("events") or {}
    if not verified_events:
        lines.append("Nihil kejadian bencana terverifikasi pada siklus pemantauan ini.")
        lines.append("")
    else:
        for idx, ev in enumerate(verified_events, 1):
            ev_id = str(_get(ev, "_id") or _get(ev, "id") or "")
            ov = custom_events.get(ev_id) or {}
            lead = _get(ev, "lead_article") or {}
            jenis = _get(ev, "jenis_bencana", "Bencana")
            rumpun = str(_get(ev, "rumpun_bencana") or _get(ev, "kelompok_bencana") or "").upper()
            prefix = "Bencana Non Alam" if ("NON" in rumpun or "SOSIAL" in rumpun) else "Bencana Alam"
            wilayah = _get(ev, "wilayah_hierarchy") or "Wilayah Indonesia"

            title = ov.get("judul") or f"{prefix} {jenis} di {wilayah}"
            update_txt = ov.get("update") or ov.get("waktu") or _get(ev, "waktu_kejadian_text") or tanggal_laporan
            kronologi = ov.get("kronologi") or _get(lead, "isi_ringkas") or _get(lead, "judul") or "-"
            lokasi = ov.get("lokasi") or wilayah

            dampak_str = ov.get("dampak_korban") or format_korban_text(ev, bullet="-").replace("\n", "; ")
            kerusakan_str = ov.get("kerusakan") or format_kerusakan_text(ev, bullet="-").replace("\n", "; ")
            clean_upaya = sanitize_operational_text(_get(ev, "upaya"))
            clean_kondisi = sanitize_operational_text(_get(ev, "kondisi_mutakhir"))
            upaya_str = ov.get("upaya") or clean_upaya or "Dalam koordinasi BPBD setempat."
            status_str = ov.get("status") or "Dalam pemantauan Pusdalops BNPB / BPBD."
            unsur_str = ov.get("unsur") or "BPBD, TNI, Polri, Relawan, dan Masyarakat."
            kondisi_str = ov.get("kondisi_mutakhir") or clean_kondisi or "Situasi kondusif."

            berita_list = _get(ev, "berita_list") or []
            links = [b.get("url_artikel", "") for b in berita_list if b.get("url_artikel")][:2]
            dok_str = ov.get("dokumentasi") or (links[0] if links else "Dokumentasi lapangan melalui BPBD setempat")
            sumber_str = ov.get("sumber") or f"Pusdalops BPBD ({_get(ev, 'kode_kejadian')})"

            lines.append(f"*{idx}. {title}*")
            lines.append(f"➢ *Update:* {update_txt}")
            lines.append(f"➢ *Kronologis:* {kronologi}")
            lines.append(f"➢ *Lokasi:* {lokasi}")
            lines.append(f"➢ *Korban Jiwa:* {dampak_str}")
            lines.append(f"➢ *Kerugian Materiil:* {kerusakan_str}")
            lines.append(f"➢ *Upaya:* {upaya_str}")
            lines.append(f"➢ *Status:* {status_str}")
            lines.append(f"➢ *Unsur yang terlibat:* {unsur_str}")
            lines.append(f"➢ *Kondisi Mutakhir:* {kondisi_str}")
            lines.append(f"➢ *Dokumentasi:* {dok_str}")
            lines.append(f"*Sumber:* {sumber_str}")
            lines.append("")

        if has_pending_impact_data(verified_events):
            lines.append("_Catatan: Sebagian data dampak pada kejadian tertentu masih dalam proses pendataan._")
            lines.append("")

    # B. Ringkasan Infografis Bencana Indonesia
    cycle_ctx = {
        "range_display": tanggal_laporan,
        "kode_siklus": _get(current_cycle, "kode_siklus", ""),
    }
    narasi_infografis = str(custom.get("narasi_infografis") or "").strip()
    if not narasi_infografis:
        narasi_infografis = build_infografis_narrative(verified_events, cycle_ctx)
    if narasi_infografis:
        lines.append("*B. Ringkasan Infografis Bencana Indonesia*")
        lines.append(narasi_infografis)
        lines.append("")

    for sec in custom.get("bagian_tambahan") or []:
        if not isinstance(sec, dict):
            continue
        kode_b = (sec.get("kode_bagian") or "").strip()
        judul_b = (sec.get("judul") or "").strip()
        isi_b = (sec.get("isi") or "").strip()
        if not judul_b and not isi_b:
            continue
        heading_txt = f"{kode_b}. {judul_b}" if kode_b else judul_b
        lines.append(f"*{heading_txt}*")
        if isi_b:
            lines.append(isi_b)
        lines.append("")

    piket_raw = (custom.get("petugas_piket") or "").strip()
    if piket_raw:
        lines.append(f"*H. Petugas Piket ({tanggal_laporan}):*")
        for i, name in enumerate([n.strip() for n in piket_raw.splitlines() if n.strip()], 1):
            lines.append(f"{i}. {name}")
        lines.append("")

    catatan_penutup = (custom.get("catatan_penutup") or "").strip()
    if catatan_penutup:
        lines.append(catatan_penutup)
        lines.append("")

    lines.append("----------------------------------------")
    lines.append(f"{kop['kontak']} | {kop['email_web']}")
    return "\n".join(lines)


def _format_pending_initial_impact(ev: dict) -> str:
    md = _ev_int(ev, "korban_meninggal", "dampak_korban", "meninggal")
    hl = _ev_int(ev, "korban_hilang", "dampak_korban", "hilang")
    luka = _ev_luka(ev)
    mg = _ev_int(ev, "korban_mengungsi", "dampak_korban", "mengungsi")
    rb = _ev_int(ev, "rumah_rusak_berat", "dampak_kerusakan", "rumah_rb")
    rs = _ev_int(ev, "rumah_rusak_sedang", "dampak_kerusakan", "rumah_rs")
    rr = _ev_int(ev, "rumah_rusak_ringan", "dampak_kerusakan", "rumah_rr")
    tr = _ev_int(ev, "rumah_terendam", "dampak_kerusakan", "rumah_terendam")
    fasum = _ev_int(ev, "fasum", "dampak_kerusakan", "fasum")
    luas = _ev_float(ev, "luas_ha", "dampak_kerusakan", "luas_ha")

    parts: list[str] = []
    if md > 0:
        parts.append(f"{_fmt_id_int(md)} meninggal")
    if hl > 0:
        parts.append(f"{_fmt_id_int(hl)} hilang")
    if luka > 0:
        parts.append(f"{_fmt_id_int(luka)} luka-luka")
    if mg > 0:
        parts.append(f"{_fmt_id_int(mg)} mengungsi/terdampak")
    if rb > 0:
        parts.append(f"{_fmt_id_int(rb)} rumah RB")
    if rs > 0:
        parts.append(f"{_fmt_id_int(rs)} rumah RS")
    if rr > 0:
        parts.append(f"{_fmt_id_int(rr)} rumah RR")
    if tr > 0:
        parts.append(f"{_fmt_id_int(tr)} rumah terendam")
    if fasum > 0:
        parts.append(f"{_fmt_id_int(fasum)} fasum terdampak")
    if luas > 0:
        luas_str = f"{luas:g}".replace(".", ",")
        parts.append(f"± {luas_str} Ha lahan terdampak")

    return ", ".join(parts) if parts else "Dalam pendataan"


def format_wa_pending_recap(
    pending_events: list[dict],
    current_cycle: dict | None = None,
    *,
    kop_config: dict | None = None,
    filter_note: str = "",
) -> str:
    """
    Menghasilkan rekapitulasi berita bencana BELUM TERVERIFIKASI (PENDING)
    dari meja piket verifikasi dalam format pesan WhatsApp siap kirim.
    """
    kop = {**DEFAULT_KOP_CONFIG, **(kop_config or {})}
    events = list(pending_events or [])
    periode = str(_get(current_cycle, "range_display", "") or "").strip()
    kode_siklus = str(_get(current_cycle, "kode_siklus", "") or "").strip()
    if not periode or periode == "-":
        periode = kode_siklus or "-"
    elif kode_siklus and kode_siklus not in periode:
        periode = f"{periode} ({kode_siklus})"

    waktu_tarik = _safe_now_wib().strftime("%d/%m/%Y %H:%M WIB")

    lines = [
        f"*{kop['instansi'].upper()}*",
        "*REKAPITULASI BERITA BENCANA (BELUM TERVERIFIKASI / PENDING)*",
        f"Periode Siklus: {periode}",
        f"Waktu Tarik: {waktu_tarik}",
    ]
    if filter_note and filter_note.strip():
        lines.append(f"Filter: {filter_note.strip()}")
    lines.append("----------------------------------------")
    lines.append("")

    if not events:
        lines.append("Total: 0 kejadian pending")
        lines.append("_Status: Menunggu verifikasi & konfirmasi resmi BPBD setempat._")
        lines.append("")
        lines.append("Nihil berita bencana berstatus belum terverifikasi (pending) pada periode ini.")
        lines.append("")
        lines.append("----------------------------------------")
        lines.append(f"{kop['kontak']} | {kop['email_web']}")
        return "\n".join(lines)

    cat_counter: dict[str, int] = {}
    for ev in events:
        jenis = str(_get(ev, "jenis_bencana", "") or "Lainnya").strip() or "Lainnya"
        cat_counter[jenis] = cat_counter.get(jenis, 0) + 1
    cat_breakdown = ", ".join(
        f"{k}: {_fmt_id_int(v)}" for k, v in sorted(cat_counter.items(), key=lambda x: (-x[1], x[0]))
    )

    lines.append(f"*Total: {_fmt_id_int(len(events))} kejadian pending ({cat_breakdown})*")
    lines.append("_Status: Menunggu verifikasi & konfirmasi resmi BPBD setempat._")
    lines.append("")

    for idx, ev in enumerate(events, 1):
        jenis = str(_get(ev, "jenis_bencana", "") or "Bencana").strip() or "Bencana"
        wilayah = str(_get(ev, "wilayah_hierarchy", "") or _get(ev, "provinsi_nama", "") or "Wilayah Indonesia").strip()
        berita_list = _get(ev, "berita_list") or []
        lead = _get(ev, "lead_article") or (berita_list[0] if berita_list else {}) or {}

        judul_berita = re.sub(
            r"\s+",
            " ",
            str(_get(lead, "judul", "") or _get(ev, "judul", "") or f"{jenis} di {wilayah}").strip(),
        )
        isu_tag = " [ISU BANTUAN]" if _get(ev, "is_isu_bantuan") else ""
        kode = str(_get(ev, "kode_kejadian", "") or _get(ev, "_id", "") or "-").strip() or "-"
        waktu_text = str(_get(ev, "waktu_kejadian_text", "") or "").strip()
        if not waktu_text:
            waktu_dt = _get(ev, "waktu_riil_dt", None)
            if isinstance(waktu_dt, datetime.datetime):
                waktu_text = waktu_dt.strftime("%d/%m/%Y %H:%M WIB")
            else:
                waktu_text = "-"

        lines.append(f"*{idx}. [{jenis}] {judul_berita}{isu_tag}*")
        lines.append(f"• Kode: {kode} | Waktu: {waktu_text}")
        lines.append(f"• Lokasi: {wilayah}")

        raw_summary = str(_get(lead, "isi_ringkas", "") or "").strip()
        if raw_summary and not _is_boilerplate_summary(raw_summary):
            lines.append(f"• Ringkasan: {_truncate_text(raw_summary, max_len=220)}")

        dampak_awal = _format_pending_initial_impact(ev)
        lines.append(f"• Dampak Awal: {dampak_awal}")

        source_count = _safe_int(_get(ev, "source_count", None)) or len(berita_list)
        portals: list[str] = []
        for b in berita_list:
            portal = str(_get(b, "nama_portal", "") or "").strip()
            if portal and portal not in portals:
                portals.append(portal)
        if not portals:
            lead_portal = str(_get(lead, "nama_portal", "") or "").strip()
            if lead_portal:
                portals.append(lead_portal)
                if source_count == 0:
                    source_count = 1
        portals_str = ", ".join(portals) if portals else "Belum tercatat"

        lead_url = str(_get(lead, "url_artikel", "") or "").strip()
        if not lead_url:
            lead_url = next(
                (str(_get(b, "url_artikel", "") or "").strip() for b in berita_list if str(_get(b, "url_artikel", "") or "").strip()),
                "",
            )

        lines.append(f"• Sumber ({source_count} rujukan): {portals_str}")
        if lead_url:
            lines.append(f"  Tautan: {lead_url}")
        lines.append("")

    lines.append("----------------------------------------")
    lines.append(f"{kop['kontak']} | {kop['email_web']}")
    return "\n".join(lines)
