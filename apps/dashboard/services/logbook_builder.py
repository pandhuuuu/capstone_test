# apps/dashboard/services/logbook_builder.py
import io
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def build_logbook_docx(
    entries: list[dict],
    current_cycle: dict,
    *,
    nomor_logbook: str = "",
    judul_logbook: str = "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
    hari_periode: str = "",
    tanggal_periode: str = "",
    petugas_piket: str = "",
    catatan_shift: str = "",
    disusun_oleh: str = "",
) -> io.BytesIO:
    """
    Menghasilkan dokumen resmi Microsoft Word (.docx) format Landscape A4
    Catatan Harian / Log Book Bencana Pusdalops BNPB (6 kolom standar).
    """
    doc = Document()
    for s in doc.sections:
        s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width = Cm(29.7)
        s.page_height = Cm(21.0)
        s.top_margin = Inches(0.6)
        s.bottom_margin = Inches(0.6)
        s.left_margin = Inches(0.6)
        s.right_margin = Inches(0.6)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(2)
    r_title = p_title.add_run(judul_logbook.upper())
    r_title.font.name = "Arial"
    r_title.font.size = Pt(12)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(11, 25, 44)

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(8)
    r_sub = p_sub.add_run("Kejadian Bencana di Indonesia")
    r_sub.font.name = "Arial"
    r_sub.font.size = Pt(10.5)
    r_sub.font.bold = True

    meta_lines = []
    if hari_periode:
        meta_lines.append(f"Hari      : {hari_periode}")
    if tanggal_periode:
        meta_lines.append(f"Tanggal : {tanggal_periode}")
    if nomor_logbook:
        meta_lines.append(f"Nomor   : {nomor_logbook} ({current_cycle.get('kode_siklus', '-')})")
    if meta_lines:
        p_meta = doc.add_paragraph()
        p_meta.paragraph_format.space_after = Pt(6)
        r_meta = p_meta.add_run("\n".join(meta_lines))
        r_meta.font.name = "Arial"
        r_meta.font.size = Pt(9.5)
        r_meta.font.bold = True

    headers = [
        "No.",
        "Tanggal/Waktu &\nJenis Kejadian",
        "Lokasi Kejadian",
        "Dampak Bencana",
        "Keterangan",
        "Sumber Informasi",
    ]
    col_widths = [Cm(1.2), Cm(4.0), Cm(4.2), Cm(5.5), Cm(7.5), Cm(4.2)]

    table = doc.add_table(rows=1, cols=6)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for i, h_text in enumerate(headers):
        cell = hdr_cells[i]
        cell.width = col_widths[i]
        _set_cell_shading(cell, "F4B183")
        _set_cell_margins(cell, top=90, bottom=90, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h_text)
        r.font.name = "Arial"
        r.font.size = Pt(9)
        r.font.bold = True
        r.font.color.rgb = RGBColor(15, 23, 42)

    if not entries:
        row_cells = table.add_row().cells
        row_cells[0].merge(row_cells[5])
        p = row_cells[0].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("Nihil catatan kejadian bencana pada periode logbook ini.")
        r.font.name = "Arial"
        r.font.size = Pt(9)
        r.font.italic = True
    else:
        for idx, item in enumerate(entries, 1):
            row_cells = table.add_row().cells
            vals = [
                f"{idx}.",
                item.get("waktu_jenis", "") or "-",
                item.get("lokasi", "") or "-",
                item.get("dampak", "") or "-",
                item.get("keterangan", "") or "-",
                item.get("sumber_informasi", "") or "-",
            ]
            for i, val in enumerate(vals):
                cell = row_cells[i]
                cell.width = col_widths[i]
                _set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i in (0, 1, 5) else WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(str(val))
                r.font.name = "Arial"
                r.font.size = Pt(8.5)
                if i == 0:
                    r.font.bold = True

    if catatan_shift:
        p_note = doc.add_paragraph()
        p_note.paragraph_format.space_before = Pt(10)
        r_nl = p_note.add_run("Catatan Shift / Tindak Lanjut:\n")
        r_nl.font.name = "Arial"
        r_nl.font.size = Pt(9.5)
        r_nl.font.bold = True
        r_nv = p_note.add_run(catatan_shift)
        r_nv.font.name = "Arial"
        r_nv.font.size = Pt(9)

    officers = [line.strip() for line in (petugas_piket or "").splitlines() if line.strip()]
    if officers:
        p_piket = doc.add_paragraph()
        p_piket.paragraph_format.space_before = Pt(12)
        p_piket.paragraph_format.space_after = Pt(4)
        r_pk = p_piket.add_run(f"PETUGAS PIKET PUSDALOPS ({tanggal_periode or current_cycle.get('kode_siklus', '')})")
        r_pk.font.name = "Arial"
        r_pk.font.size = Pt(9.5)
        r_pk.font.bold = True

        t_off = doc.add_table(rows=1, cols=2)
        t_off.style = "Table Grid"
        t_off.rows[0].cells[0].width = Cm(1.4)
        t_off.rows[0].cells[1].width = Cm(8.5)
        for i, lbl in enumerate(("No.", "PETUGAS PIKET PUSDALOPS")):
            c = t_off.rows[0].cells[i]
            _set_cell_shading(c, "F59E0B")
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(lbl)
            r.font.name = "Arial"
            r.font.size = Pt(9)
            r.font.bold = True

        for idx, name in enumerate(officers, 1):
            rc = t_off.add_row().cells
            rc[0].width = Cm(1.4)
            rc[1].width = Cm(8.5)
            p0 = rc[0].paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r0 = p0.add_run(str(idx))
            r0.font.name = "Arial"
            r0.font.size = Pt(9)
            r1 = rc[1].paragraphs[0].add_run(name)
            r1.font.name = "Arial"
            r1.font.size = Pt(9)

    if disusun_oleh:
        p_sign = doc.add_paragraph()
        p_sign.paragraph_format.space_before = Pt(10)
        p_sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_s = p_sign.add_run(f"Disusun oleh: {disusun_oleh} (Pusdalops-PB BNPB)")
        r_s.font.name = "Arial"
        r_s.font.size = Pt(8.5)
        r_s.font.italic = True

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def _add_landscape_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#475569"))
    page_num = canvas.getPageNumber()
    canvas.drawRightString(landscape(A4)[0] - 1.5 * cm, 0.9 * cm, f"Log Book Pusdalops-PB BNPB  |  Halaman {page_num}")
    canvas.restoreState()


def build_logbook_pdf(
    entries: list[dict],
    current_cycle: dict,
    *,
    nomor_logbook: str = "",
    judul_logbook: str = "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
    hari_periode: str = "",
    tanggal_periode: str = "",
    petugas_piket: str = "",
    catatan_shift: str = "",
    disusun_oleh: str = "",
) -> io.BytesIO:
    """
    Menghasilkan dokumen PDF Landscape A4 Catatan Harian / Log Book Bencana Pusdalops BNPB.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=1.3 * cm,
        rightMargin=1.3 * cm,
        topMargin=1.3 * cm,
        bottomMargin=1.5 * cm,
        title=judul_logbook or "Log Book Bencana Pusdalops BNPB",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0B192C")
    header_peach = colors.HexColor("#F4B183")
    amber = colors.HexColor("#F59E0B")
    border_col = colors.HexColor("#64748B")

    st_title = ParagraphStyle(
        "LbTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        alignment=1,
        textColor=navy,
        spaceAfter=2,
    )
    st_sub = ParagraphStyle(
        "LbSub",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12,
        alignment=1,
        textColor=navy,
        spaceAfter=8,
    )
    st_meta = ParagraphStyle(
        "LbMeta",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    st_th = ParagraphStyle(
        "LbTh",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.2,
        leading=10.5,
        alignment=1,
        textColor=colors.HexColor("#0F172A"),
    )
    st_td = ParagraphStyle(
        "LbTd",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.5,
        textColor=colors.HexColor("#0F172A"),
    )
    st_td_center = ParagraphStyle("LbTdCenter", parent=st_td, alignment=1)

    story = [
        Paragraph(escape(judul_logbook.upper()), st_title),
        Paragraph("Kejadian Bencana di Indonesia", st_sub),
    ]

    meta_parts = []
    if hari_periode:
        meta_parts.append(f"Hari : {escape(hari_periode)}")
    if tanggal_periode:
        meta_parts.append(f"Tanggal : {escape(tanggal_periode)}")
    if nomor_logbook:
        meta_parts.append(f"Nomor : {escape(nomor_logbook)} ({escape(str(current_cycle.get('kode_siklus', '-')))})")
    if meta_parts:
        story.append(Paragraph("<br/>".join(meta_parts), st_meta))

    def _nl(text: str) -> str:
        return escape(str(text or "-")).replace("\n", "<br/>")

    table_data = [
        [
            Paragraph("No.", st_th),
            Paragraph("Tanggal/Waktu &amp;<br/>Jenis Kejadian", st_th),
            Paragraph("Lokasi Kejadian", st_th),
            Paragraph("Dampak Bencana", st_th),
            Paragraph("Keterangan", st_th),
            Paragraph("Sumber Informasi", st_th),
        ]
    ]

    if not entries:
        table_data.append(
            [
                Paragraph("<i>Nihil catatan kejadian bencana pada periode logbook ini.</i>", st_td_center),
                "",
                "",
                "",
                "",
                "",
            ]
        )
    else:
        for idx, item in enumerate(entries, 1):
            table_data.append(
                [
                    Paragraph(f"<b>{idx}.</b>", st_td_center),
                    Paragraph(_nl(item.get("waktu_jenis")), st_td_center),
                    Paragraph(_nl(item.get("lokasi")), st_td),
                    Paragraph(_nl(item.get("dampak")), st_td),
                    Paragraph(_nl(item.get("keterangan")), st_td),
                    Paragraph(_nl(item.get("sumber_informasi")), st_td_center),
                ]
            )

    col_widths = [1.1 * cm, 4.0 * cm, 4.3 * cm, 5.6 * cm, 7.8 * cm, 4.3 * cm]
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_peach),
        ("GRID", (0, 0), (-1, -1), 0.55, border_col),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if not entries:
        tbl_style.append(("SPAN", (0, 1), (-1, 1)))
    tbl.setStyle(TableStyle(tbl_style))
    story.append(tbl)

    if catatan_shift:
        story.append(Spacer(1, 8))
        story.append(Paragraph(f"<b>Catatan Shift / Tindak Lanjut:</b><br/>{_nl(catatan_shift)}", st_td))

    officers = [line.strip() for line in (petugas_piket or "").splitlines() if line.strip()]
    if officers:
        story.append(Spacer(1, 10))
        story.append(Paragraph("<b>PETUGAS PIKET PUSDALOPS</b>", st_meta))
        off_rows = [[Paragraph("No.", st_th), Paragraph("PETUGAS PIKET PUSDALOPS", st_th)]]
        for idx, name in enumerate(officers, 1):
            off_rows.append([Paragraph(str(idx), st_td_center), Paragraph(escape(name), st_td)])
        t_off = Table(off_rows, colWidths=[1.3 * cm, 8.5 * cm], hAlign="LEFT")
        t_off.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), amber),
                    ("GRID", (0, 0), (-1, -1), 0.5, border_col),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(t_off)

    if disusun_oleh:
        story.append(Spacer(1, 8))
        st_sign = ParagraphStyle("LbSign", parent=st_td, alignment=2)
        story.append(Paragraph(f"<i>Disusun oleh: {escape(disusun_oleh)} (Pusdalops-PB BNPB)</i>", st_sign))

    doc.build(story, onFirstPage=_add_landscape_page_number, onLaterPages=_add_landscape_page_number)
    buffer.seek(0)
    return buffer
