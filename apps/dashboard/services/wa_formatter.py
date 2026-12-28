# apps/dashboard/services/wa_formatter.py
from apps.sanity_client.repositories import (
    DEFAULT_KOP_CONFIG,
    format_kerusakan_text,
    format_korban_text,
    has_pending_impact_data,
    sanitize_operational_text,
)


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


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
