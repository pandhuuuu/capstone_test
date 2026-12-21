# apps/dashboard/services/wa_formatter.py


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def format_wa_sitrep(verified_events: list[dict], current_cycle: dict, narasi_draft: str = "") -> str:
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

    if not verified_events:
        lines.append("Nihil kejadian bencana terverifikasi pada siklus pemantauan ini.")
    else:
        sorted_events = sorted(verified_events, key=lambda e: (_get(e, "jenis_bencana", ""), _get(e, "kode_kejadian", "")))
        current_cluster = None
        cluster_counter = 0
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        for ev in sorted_events:
            jenis = _get(ev, "jenis_bencana", "Lainnya")
            if jenis != current_cluster:
                current_cluster = jenis
                cluster_label = letters[cluster_counter % len(letters)]
                cluster_counter += 1
                lines.append(f"*{cluster_label}. {current_cluster.upper()}*")

            lead = _get(ev, "lead_article") or {}
            title = _get(lead, "judul") or jenis
            loc = _get(ev, "wilayah_hierarchy") or "Wilayah Terdampak"
            lines.append(f"- *{title}*")
            lines.append(f"  Lokasi: {loc}")
            lines.append(f"  Waktu: {_get(ev, 'waktu_kejadian_text') or '-'}")

            korban = []
            if int(_get(ev, "korban_meninggal", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_meninggal')} MD")
            if int(_get(ev, "korban_luka", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_luka')} Luka")
            if int(_get(ev, "korban_hilang", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_hilang')} Hilang")
            if int(_get(ev, "korban_mengungsi", 0)) > 0:
                korban.append(f"{_get(ev, 'korban_mengungsi')} Mengungsi")
            dampak_str = ", ".join(korban) if korban else "Nihil korban jiwa"
            lines.append(f"  Dampak: {dampak_str}")
            lines.append(f"  Kondisi: {_get(ev, 'kondisi_mutakhir') or '-'}")
            lines.append("")

    lines.append("----------------------------------------")
    lines.append("Demikian dilaporkan. Pusdalops-PB BNPB Siaga 24 Jam.")
    return "\n".join(lines)
