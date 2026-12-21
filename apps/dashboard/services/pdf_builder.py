# apps/dashboard/services/pdf_builder.py
import io
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _get_logo_path() -> Path:
    return Path(settings.BASE_DIR) / "apps" / "dashboard" / "static" / "dashboard" / "images" / "logo_bnpb.png"


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#475569"))
    page_num = canvas.getPageNumber()
    canvas.drawRightString(A4[0] - 2.0 * cm, 1.3 * cm, f"Pusdalops-PB BNPB  |  Halaman {page_num}")
    canvas.restoreState()


def build_sitrep_pdf(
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
    Menghasilkan dokumen resmi PDF format SITREP Bagian A Pusdalops BNPB
    menggunakan ReportLab (pure Python, kompatibel penuh di Vercel serverless).
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=1.8 * cm,
        bottomMargin=2.0 * cm,
        title=judul_laporan or "Laporan Harian Situasi Bencana BNPB",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0B192C")
    slate = colors.HexColor("#334155")
    border_col = colors.HexColor("#CBD5E1")
    header_fill = colors.HexColor("#F1F5F9")

    st_kop = ParagraphStyle(
        "Kop",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        alignment=1,
        textColor=navy,
        spaceAfter=4,
    )
    st_sub = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        alignment=1,
        textColor=slate,
        spaceAfter=8,
    )
    st_sec = ParagraphStyle(
        "Sec",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=navy,
        spaceBefore=10,
        spaceAfter=5,
    )
    st_ev_title = ParagraphStyle(
        "EvTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        textColor=navy,
        spaceBefore=7,
        spaceAfter=2,
    )
    st_body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=3,
    )
    st_item = ParagraphStyle(
        "Item",
        parent=st_body,
        leftIndent=14,
        spaceAfter=2,
    )

    story = []
    logo_path = _get_logo_path()
    if logo_path.exists():
        img = Image(str(logo_path), width=1.45 * cm, height=1.85 * cm, kind="proportional")
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 4))

    story.append(
        Paragraph(
            "BADAN NASIONAL PENANGGULANGAN BENCANA<br/>"
            "PUSAT PENGENDALIAN OPERASI PENANGGULANGAN BENCANA (PUSDALOPS-PB)",
            st_kop,
        )
    )

    range_display = escape(str(_get(current_cycle, "range_display", "-")))
    kode_siklus = escape(str(_get(current_cycle, "kode_siklus", "-")))
    heading_title = escape(judul_laporan or "LAPORAN HARIAN SITUASI BENCANA (LAPSIT BAGIAN A)")

    sub_html = f"{heading_title.upper()}<br/>PERIODE: {range_display.upper()} ({kode_siklus})"
    if nomor_laporan:
        sub_html += f"<br/>NOMOR: {escape(nomor_laporan)}"
    story.append(Paragraph(sub_html, st_sub))
    story.append(HRFlowable(width="100%", thickness=1.5, color=navy, spaceAfter=8))

    if narasi_draft:
        story.append(Paragraph("I. RINGKASAN SITUASI UMUM", st_sec))
        story.append(Paragraph(escape(narasi_draft).replace("\n", "<br/>"), st_body))

    # Tabel Rekapitulasi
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

    story.append(Paragraph("II. REKAPITULASI DAMPAK TERVERIFIKASI", st_sec))
    summary_data = [
        ["Kejadian", "Meninggal", "Luka-Luka", "Hilang", "Mengungsi", "Rumah Terdampak"],
        [
            str(len(verified_events)),
            str(total_meninggal),
            str(total_luka),
            str(total_hilang),
            str(total_mengungsi),
            str(total_rumah),
        ],
    ]
    tbl = Table(summary_data, colWidths=[2.6 * cm, 2.5 * cm, 2.5 * cm, 2.2 * cm, 3.0 * cm, 4.2 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_fill),
                ("TEXTCOLOR", (0, 0), (-1, 0), navy),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.6, border_col),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)

    story.append(Paragraph("III. BAGIAN A — RINCIAN KEJADIAN BENCANA", st_sec))

    if not verified_events:
        story.append(
            Paragraph(
                "<i>(Nihil kejadian bencana yang memenuhi kriteria laporan pada periode siklus ini.)</i>",
                st_body,
            )
        )
    else:
        custom_events = (custom_payload or {}).get("events") or {}
        for idx, ev in enumerate(verified_events, 1):
            ev_id = str(_get(ev, "_id") or _get(ev, "id") or "")
            ov = custom_events.get(ev_id) or {}
            lead = _get(ev, "lead_article") or {}
            jenis = _get(ev, "jenis_bencana", "Bencana")
            title = ov.get("judul") or _get(lead, "judul") or f"Kejadian {jenis}"
            story.append(Paragraph(f"{idx}. [{escape(jenis.upper())}] {escape(str(title).upper())}", st_ev_title))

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
                kerusakan_parts.append(f"{_get(ev, 'fasum')} fasilitas umum")
            if float(_get(ev, "luas_ha", 0)) > 0:
                kerusakan_parts.append(f"{_get(ev, 'luas_ha')} Ha lahan terdampak")
            kerusakan_text = ov.get("kerusakan") or ("; ".join(kerusakan_parts) if kerusakan_parts else "Nihil kerusakan berat")

            attrs = [
                ("Waktu Kejadian", ov.get("waktu") or _get(ev, "waktu_kejadian_text") or "Dalam konfirmasi"),
                ("Lokasi", ov.get("lokasi") or _get(ev, "wilayah_hierarchy") or "Wilayah Nasional"),
                ("Kronologi", ov.get("kronologi") or _get(lead, "isi_ringkas") or "-"),
                ("Dampak Korban", korban_text),
                ("Kerusakan Fisik", kerusakan_text),
                ("Upaya Penanganan", ov.get("upaya") or _get(ev, "upaya") or "Dalam koordinasi BPBD setempat."),
                ("Kondisi Mutakhir", ov.get("kondisi_mutakhir") or _get(ev, "kondisi_mutakhir") or "Situasi dalam pemantauan."),
                ("Kode & Rujukan", ov.get("sumber") or f"{_get(ev, 'kode_kejadian')} — {sources_str} ({len(berita_list)} rujukan)"),
            ]
            for label, val in attrs:
                story.append(Paragraph(f"<b>{escape(label)}:</b> {escape(str(val))}", st_item))

    catatan_penutup = ((custom_payload or {}).get("catatan_penutup") or "").strip()
    if catatan_penutup:
        story.append(Paragraph("IV. CATATAN TAMBAHAN &amp; PENUTUP", st_sec))
        story.append(Paragraph(escape(catatan_penutup).replace("\n", "<br/>"), st_body))

    if disusun_oleh:
        story.append(Spacer(1, 14))
        st_sign = ParagraphStyle("Sign", parent=st_body, alignment=2)
        story.append(
            Paragraph(
                f"Disusun oleh,<br/>Petugas Penyusun Laporan Pusdalops-PB BNPB<br/><b>{escape(disusun_oleh)}</b>",
                st_sign,
            )
        )

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    buffer.seek(0)
    return buffer
