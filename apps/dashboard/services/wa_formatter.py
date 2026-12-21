# apps/dashboard/services/wa_formatter.py


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def format_wa_sitrep(
    verified_events: list[dict],
    current_cycle: dict,
    narasi_draft: str = "",
    custom_payload: dict | None = None,
) -> str:
    """
    Menghasilkan ringkasan teks laporan situasi terkluster (A, B, C...)
    yang siap disiarkan ke WhatsApp Pimpinan dan Posko Pusdalops BNPB.
    """
    range_display = _get(current_cycle, "range_display", "-")
    kode_siklus = _get(current_cycle, "kode_siklus", "-")
    lines = [
        "*LAPORAN SITUASI BENCANA — PUSDALOPS-PB BNPB*",
        f"Periode Siklus: *{range_display}* ({kode_siklus})",
        "----------------------------------------",
        "",
    ]

    if narasi_draft:
        lines.append(narasi_draft.strip())
        lines.append("")

    custom_events = (custom_payload or {}).get("events") or {}
    if not verified_events:
        lines.append("Nihil kejadian bencana terverifikasi pada siklus pemantauan ini.")
    else:
        sorted_events = sorted(verified_events, key=lambda e: (_get(e, "jenis_bencana", ""), _get(e, "kode_kejadian", "")))
        current_cluster = None
        cluster_counter = 0
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        for ev in sorted_events:
            ev_id = str(_get(ev, "_id") or _get(ev, "id") or "")
            ov = custom_events.get(ev_id) or {}
            jenis = _get(ev, "jenis_bencana", "Lainnya")
            if jenis != current_cluster:
                current_cluster = jenis
                cluster_label = letters[cluster_counter % len(letters)]
                cluster_counter += 1
                lines.append(f"*{cluster_label}. {current_cluster.upper()}*")

            lead = _get(ev, "lead_article") or {}
            title = ov.get("judul") or _get(lead, "judul") or jenis
            loc = ov.get("lokasi") or _get(ev, "wilayah_hierarchy") or "Wilayah Terdampak"
            waktu = ov.get("waktu") or _get(ev, "waktu_kejadian_text") or "-"
            lines.append(f"- *{title}*")
            lines.append(f"  Lokasi: {loc}")
            lines.append(f"  Waktu: {waktu}")

            korban = []
            if int(_get(ev, "korban_meninggal", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_meninggal')} MD")
            if int(_get(ev, "korban_luka", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_luka')} Luka")
            if int(_get(ev, "korban_hilang", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_hilang')} Hilang")
            if int(_get(ev, "korban_mengungsi", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_mengungsi')} Mengungsi")
            dampak_str = ov.get("dampak_korban") or (", ".join(korban) if korban else "Nihil korban jiwa")
            lines.append(f"  Dampak: {dampak_str}")
            lines.append(f"  Kondisi: {ov.get('kondisi_mutakhir') or _get(ev, 'kondisi_mutakhir') or '-'}")
            lines.append("")

    catatan_penutup = ((custom_payload or {}).get("catatan_penutup") or "").strip()
    if catatan_penutup:
        lines.append(catatan_penutup)
        lines.append("")

    lines.append("----------------------------------------")
    lines.append("Demikian dilaporkan. Pusdalops-PB BNPB Siaga 24 Jam.")
    return "\n".join(lines)
