# apps/dashboard/services/docx_builder.py
import io
from pathlib import Path
from django.conf import settings
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


def _get_logo_path() -> Path:
    return Path(settings.BASE_DIR) / "apps" / "dashboard" / "static" / "dashboard" / "images" / "logo_bnpb.png"


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def build_sitrep_docx(
    verified_events: list[dict],
    current_cycle: dict,
    *,
    nomor_laporan: str = "",
    judul_laporan: str = "",
    narasi_draft: str = "",
    disusun_oleh: str = "",
    custom_payload: dict | None = None,
) -> io.BytesIO:
    """
    Menghasilkan dokumen resmi Microsoft Word (.docx) format SITREP Bagian A Pusdalops BNPB.
    Kompatibel dengan struktur data Sanity CMS.
    """
    doc = Document()
    for s in doc.sections:
        s.top_margin = Inches(0.9)
        s.bottom_margin = Inches(0.9)
        s.left_margin = Inches(1.0)
        s.right_margin = Inches(0.9)

    # Kop Pusdalops BNPB (Logo Resmi + Teks Kop)
    logo_path = _get_logo_path()
    if logo_path.exists():
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(4)
        p_logo.add_run().add_picture(str(logo_path), width=Inches(0.68))

    p_kop = doc.add_paragraph()
    r_kop = p_kop.add_run(
        "BADAN NASIONAL PENANGGULANGAN BENCANA\n"
        "PUSAT PENGENDALIAN OPERASI PENANGGULANGAN BENCANA (PUSDALOPS-PB)"
    )
    r_kop.font.name = "Arial"
    r_kop.font.size = Pt(12.5)
    r_kop.font.bold = True
    r_kop.font.color.rgb = RGBColor(11, 25, 44)
    p_kop.alignment = WD_ALIGN_PARAGRAPH.CENTER

    range_display = _get(current_cycle, "range_display", "-")
    kode_siklus = _get(current_cycle, "kode_siklus", "-")
    heading_title = judul_laporan or "LAPORAN HARIAN SITUASI BENCANA (LAPSIT BAGIAN A)"

    p_sub = doc.add_paragraph()
    sub_lines = [heading_title.upper(), f"PERIODE SIKLUS: {range_display.upper()} ({kode_siklus})"]
    if nomor_laporan:
        sub_lines.append(f"NOMOR: {nomor_laporan}")
    r_sub = p_sub.add_run("\n".join(sub_lines))
    r_sub.font.name = "Arial"
    r_sub.font.size = Pt(10.5)
    r_sub.font.bold = True
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Ringkasan Eksekutif
    if narasi_draft:
        p_nar_h = doc.add_paragraph()
        r_nh = p_nar_h.add_run("I. RINGKASAN SITUASI UMUM")
        r_nh.font.name = "Arial"
        r_nh.font.size = Pt(10.5)
        r_nh.font.bold = True

        p_nar = doc.add_paragraph()
        r_n = p_nar.add_run(narasi_draft)
        r_n.font.name = "Arial"
        r_n.font.size = Pt(10)

    # Tabel Rekapitulasi Dampak
    total_meninggal = sum(int(_get(e, "korban_meninggal", 0)) for e in verified_events)
    total_luka = sum(int(_get(e, "korban_luka", 0)) for e in verified_events)
    total_hilang = sum(int(_get(e, "korban_hilang", 0)) for e in verified_events)
    total_mengungsi = sum(int(_get(e, "korban_mengungsi", 0)) for e in verified_events)
    total_rumah = sum(
        int(_get(e, "rumah_rusak_berat", 0))
        + int(_get(e, "rumah_rusak_sedang", 0))
        + int(_get(e, "rumah_rusak_ringan", 0))
        + int(_get(e, "rumah_terendam", 0))
        for e in verified_events
    )

    p_rekap = doc.add_paragraph()
    r_rk = p_rekap.add_run("II. REKAPITULASI DAMPAK TERVERIFIKASI")
    r_rk.font.name = "Arial"
    r_rk.font.size = Pt(10.5)
    r_rk.font.bold = True

    table = doc.add_table(rows=2, cols=6)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Total Kejadian", "Meninggal", "Luka-Luka", "Hilang", "Mengungsi", "Rumah Terdampak"]
    values = [
        str(len(verified_events)),
        str(total_meninggal),
        str(total_luka),
        str(total_hilang),
        str(total_mengungsi),
        str(total_rumah),
    ]
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Arial"
        r.font.size = Pt(9)
        r.font.bold = True
    for i, v in enumerate(values):
        cell = table.rows[1].cells[i]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(v)
        r.font.name = "Arial"
        r.font.size = Pt(9.5)

    p_sec = doc.add_paragraph()
    p_sec.paragraph_format.space_before = Pt(10)
    r_sec = p_sec.add_run("III. BAGIAN A — RINCIAN KEJADIAN BENCANA")
    r_sec.font.name = "Arial"
    r_sec.font.size = Pt(10.5)
    r_sec.font.bold = True

    if not verified_events:
        p_empty = doc.add_paragraph()
        r_empty = p_empty.add_run(
            "(Nihil kejadian bencana yang memenuhi kriteria laporan pada periode siklus ini.)"
        )
        r_empty.font.name = "Arial"
        r_empty.font.italic = True
    else:
        custom_events = (custom_payload or {}).get("events") or {}
        for idx, ev in enumerate(verified_events, 1):
            ev_id = str(_get(ev, "_id") or _get(ev, "id") or "")
            ov = custom_events.get(ev_id) or {}
            lead = _get(ev, "lead_article") or {}
            jenis = _get(ev, "jenis_bencana", "Bencana")
            title = ov.get("judul") or _get(lead, "judul") or f"Kejadian {jenis}"

            p_ev_t = doc.add_paragraph()
            p_ev_t.paragraph_format.space_before = Pt(6)
            p_ev_t.paragraph_format.space_after = Pt(2)
            r_ev_t = p_ev_t.add_run(f"{idx}. [{jenis.upper()}] {str(title).upper()}")
            r_ev_t.font.name = "Arial"
            r_ev_t.font.size = Pt(10)
            r_ev_t.font.bold = True

            berita_list = _get(ev, "berita_list") or []
            sources = sorted({b.get("nama_portal", "") for b in berita_list if b.get("nama_portal")})
            sources_str = ", ".join(sources) if sources else "Pusdalops BNPB / BPBD"

            korban_parts = []
            if int(_get(ev, "korban_meninggal", 0)) > 0:
                korban_parts.append(f"{_get(ev, 'korban_meninggal')} Meninggal Dunia")
            if int(_get(ev, "korban_luka", 0)) > 0:
                korban_parts.append(f"{_get(ev, 'korban_luka')} Luka-Luka")
            if int(_get(ev, "korban_hilang", 0)) > 0:
                korban_parts.append(f"{_get(ev, 'korban_hilang')} Hilang")
            if int(_get(ev, "korban_mengungsi", 0)) > 0:
                korban_parts.append(f"{_get(ev, 'korban_mengungsi')} Mengungsi")
            korban_text = ov.get("dampak_korban") or ("; ".join(korban_parts) if korban_parts else "Nihil korban jiwa")

            kerusakan_parts = []
            if int(_get(ev, "rumah_rusak_berat", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'rumah_rusak_berat')} rumah rusak berat")
            if int(_get(ev, "rumah_rusak_sedang", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'rumah_rusak_sedang')} rumah rusak sedang")
            if int(_get(ev, "rumah_rusak_ringan", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'rumah_rusak_ringan')} rumah rusak ringan")
            if int(_get(ev, "rumah_terendam", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'rumah_terendam')} rumah terendam")
            if int(_get(ev, "fasum", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'fasum')} fasilitas umum terdampak")
            if float(_get(ev, "luas_ha", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'luas_ha')} Ha lahan terdampak")
            kerusakan_text = ov.get("kerusakan") or ("; ".join(kerusakan_parts) if kerusakan_parts else "Nihil kerusakan berat")

            attrs = [
                ("Waktu Kejadian", ov.get("waktu") or _get(ev, "waktu_kejadian_text") or "Dalam konfirmasi"),
                ("Lokasi Kejadian", ov.get("lokasi") or _get(ev, "wilayah_hierarchy") or "Wilayah Nasional"),
                ("Kronologi Ringkas", ov.get("kronologi") or _get(lead, "isi_ringkas") or "-"),
                ("Korban Jiwa & Pengungsi", korban_text),
                ("Kerusakan Materil & Sarpras", kerusakan_text),
                ("Upaya Penanganan TRC", ov.get("upaya") or _get(ev, "upaya") or "Dalam koordinasi BPBD setempat."),
                ("Kondisi Mutakhir", ov.get("kondisi_mutakhir") or _get(ev, "kondisi_mutakhir") or "Situasi dalam pemantauan."),
                ("Kode & Status", f"{_get(ev, 'kode_kejadian')} ({_get(ev, 'status_verifikasi')})"),
                ("Sumber Rujukan", ov.get("sumber") or f"{sources_str} ({len(berita_list)} rujukan)"),
            ]

            for label, val in attrs:
                p_line = doc.add_paragraph()
                p_line.paragraph_format.left_indent = Inches(0.25)
                p_line.paragraph_format.space_after = Pt(1.5)

                r_label = p_line.add_run(f"• {label}: ")
                r_label.font.name = "Arial"
                r_label.font.size = Pt(9.5)
                r_label.font.bold = True

                r_val = p_line.add_run(str(val))
                r_val.font.name = "Arial"
                r_val.font.size = Pt(9.5)

    catatan_penutup = ((custom_payload or {}).get("catatan_penutup") or "").strip()
    if catatan_penutup:
        p_cp_h = doc.add_paragraph()
        p_cp_h.paragraph_format.space_before = Pt(10)
        r_cph = p_cp_h.add_run("IV. CATATAN TAMBAHAN & PENUTUP")
        r_cph.font.name = "Arial"
        r_cph.font.size = Pt(10.5)
        r_cph.font.bold = True

        p_cp = doc.add_paragraph()
        r_cp = p_cp.add_run(catatan_penutup)
        r_cp.font.name = "Arial"
        r_cp.font.size = Pt(9.5)

    if disusun_oleh:
        p_foot = doc.add_paragraph()
        p_foot.paragraph_format.space_before = Pt(14)
        p_foot.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_f = p_foot.add_run(f"Disusun oleh:\nPetugas Penyusun Laporan Pusdalops-PB BNPB\n{disusun_oleh}")
        r_f.font.name = "Arial"
        r_f.font.size = Pt(9.5)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
