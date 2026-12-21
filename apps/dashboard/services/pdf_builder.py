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
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.2 * cm, f"Dit. Koordalops BNPB  |  Halaman {page_num}")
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
    Menghasilkan dokumen resmi PDF sesuai template resmi Laporan Harian
    Direktorat Koordinasi Pengendalian Operasi Darurat (Dit. Koordalops) BNPB.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title=judul_laporan or "Laporan Harian Dit. Koordalops BNPB",
    )

    styles = getSampleStyleSheet()
    black = colors.HexColor("#000000")
    navy = colors.HexColor("#1B2A59")
    yellow = colors.HexColor("#FACC15")
    gray_bar = colors.HexColor("#A6A6A6")
    gray_hdr = colors.HexColor("#D9D9D9")

    st_bnpb = ParagraphStyle(
        "BnpbAbbr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=11,
        alignment=1,
        textColor=navy,
        spaceAfter=2,
    )
    st_kop = ParagraphStyle(
        "Kop",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        alignment=1,
        textColor=black,
        spaceAfter=2,
    )
    st_addr = ParagraphStyle(
        "Addr",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.3,
        leading=11,
        alignment=1,
        textColor=black,
        spaceAfter=8,
    )
    st_title = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        alignment=1,
        textColor=black,
        spaceAfter=5,
    )
    st_sec = ParagraphStyle(
        "Sec",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=black,
        spaceBefore=9,
        spaceAfter=5,
    )
    st_bar = ParagraphStyle(
        "EvBar",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.2,
        leading=12.5,
        textColor=black,
    )
    st_body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=black,
        spaceAfter=4,
    )
    st_item = ParagraphStyle(
        "Item",
        parent=st_body,
        leftIndent=12,
        spaceAfter=2,
    )
    st_sumber = ParagraphStyle(
        "Sumber",
        parent=st_body,
        leftIndent=22,
        spaceBefore=2,
        spaceAfter=7,
    )
    st_cap = ParagraphStyle(
        "Caption",
        parent=st_body,
        fontName="Helvetica-Oblique",
        fontSize=8.2,
        alignment=1,
        spaceBefore=3,
        spaceAfter=6,
    )

    custom = custom_payload or {}
    tanggal_laporan = (custom.get("tanggal_laporan") or "").strip() or str(_get(current_cycle, "range_display", "-"))
    heading_title = (judul_laporan or "LAPORAN HARIAN").strip()

    story = []
    logo_path = _get_logo_path()
    if logo_path.exists():
        img = Image(str(logo_path), width=1.45 * cm, height=1.45 * cm, kind="proportional")
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 2))

    story.append(Paragraph("BNPB", st_bnpb))
    story.append(Paragraph("BADAN NASIONAL PENANGGULANGAN BENCANA", st_kop))
    story.append(
        Paragraph(
            "Gedung Graha BNPB Jl. Pramuka Kav. 38 Jakarta Timur 13120<br/>"
            "Dit. Koordalops BNPB: 117, Whatsapp: 0812-123-7575<br/>"
            "E-mail: pusdalops@bnpb.go.id, WEBSITE: www.bnpb.go.id",
            st_addr,
        )
    )

    title_html = f"{escape(heading_title.upper())}<br/>{escape(tanggal_laporan)}"
    if nomor_laporan:
        title_html += f"<br/><font size='8' color='#475569'>Nomor: {escape(nomor_laporan)}</font>"
    story.append(Paragraph(title_html, st_title))
    story.append(HRFlowable(width="100%", thickness=1.8, color=black, spaceAfter=8))

    if narasi_draft:
        story.append(Paragraph(escape(narasi_draft).replace("\n", "<br/>"), st_body))

    # A. Kejadian Bencana
    story.append(Paragraph("A. Kejadian Bencana", st_sec))

    if not verified_events:
        story.append(
            Paragraph(
                "<i>(Nihil kejadian bencana yang memenuhi kriteria laporan pada periode siklus ini.)</i>",
                st_body,
            )
        )
    else:
        custom_events = custom.get("events") or {}
        updated_fields_map = custom.get("updated_fields") or {}
        content_width = A4[0] - 3.6 * cm
        for idx, ev in enumerate(verified_events, 1):
            ev_id = str(_get(ev, "_id") or _get(ev, "id") or "")
            ov = custom_events.get(ev_id) or {}
            ev_blue_fields = set(updated_fields_map.get(ev_id) or [])
            lead = _get(ev, "lead_article") or {}
            jenis = _get(ev, "jenis_bencana", "Bencana")
            rumpun = str(_get(ev, "rumpun_bencana", "")).upper()
            prefix = "Bencana Non Alam" if ("NON" in rumpun or "SOSIAL" in rumpun) else "Bencana Alam"
            wilayah = _get(ev, "wilayah_hierarchy") or "Wilayah Indonesia"
            title = ov.get("judul") or f"{prefix} {jenis} di {wilayah}"

            bar_tbl = Table([[Paragraph(f"{idx}. {escape(str(title))}", st_bar)]], colWidths=[content_width])
            bar_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), gray_bar),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(bar_tbl)
            story.append(Spacer(1, 3))

            berita_list = _get(ev, "berita_list") or []
            sources = sorted({b.get("nama_portal", "") for b in berita_list if b.get("nama_portal")})
            sources_str = ", ".join(sources) if sources else "Pusdalops BPBD"
            links = [b.get("url_artikel", "") for b in berita_list if b.get("url_artikel")][:2]

            korban_parts = []
            if int(_get(ev, "korban_meninggal", 0)) > 0:
                korban_parts.append(f"- {_get(ev, 'korban_meninggal')} Jiwa Meninggal Dunia")
            if int(_get(ev, "korban_luka", 0)) > 0:
                korban_parts.append(f"- {_get(ev, 'korban_luka')} Jiwa Luka-Luka")
            if int(_get(ev, "korban_hilang", 0)) > 0:
                korban_parts.append(f"- {_get(ev, 'korban_hilang')} Jiwa Hilang")
            if int(_get(ev, "korban_mengungsi", 0)) > 0:
                korban_parts.append(f"- {_get(ev, 'korban_mengungsi')} Jiwa Mengungsi")
            korban_text = ov.get("dampak_korban") or ("\n".join(korban_parts) if korban_parts else "- Nihil")

            kerusakan_parts = []
            if int(_get(ev, "rumah_rusak_berat", 0)) > 0:
                kerusakan_parts.append(f"- {_get(ev, 'rumah_rusak_berat')} unit rumah rusak berat (RB)")
            if int(_get(ev, "rumah_rusak_sedang", 0)) > 0:
                kerusakan_parts.append(f"- {_get(ev, 'rumah_rusak_sedang')} unit rumah rusak sedang (RS)")
            if int(_get(ev, "rumah_rusak_ringan", 0)) > 0:
                kerusakan_parts.append(f"- {_get(ev, 'rumah_rusak_ringan')} unit rumah rusak ringan (RR)")
            if int(_get(ev, "rumah_terendam", 0)) > 0:
                kerusakan_parts.append(f"- {_get(ev, 'rumah_terendam')} unit rumah terendam")
            if int(_get(ev, "fasum", 0)) > 0:
                kerusakan_parts.append(f"- {_get(ev, 'fasum')} unit fasilitas umum terdampak")
            if float(_get(ev, "luas_ha", 0)) > 0:
                kerusakan_parts.append(f"- +/- {_get(ev, 'luas_ha')} Ha lahan terdampak")
            kerusakan_text = ov.get("kerusakan") or ("\n".join(kerusakan_parts) if kerusakan_parts else "- Dalam pendataan")

            def _fmt(txt: str) -> str:
                return escape(str(txt or "-")).replace("\n", "<br/>")

            attrs = [
                ("update", "Update", ov.get("update") or ov.get("waktu") or _get(ev, "waktu_kejadian_text") or tanggal_laporan),
                ("kronologi", "Kronologis", ov.get("kronologi") or _get(lead, "isi_ringkas") or _get(lead, "judul") or "-"),
                ("lokasi", "Lokasi", ov.get("lokasi") or wilayah),
                ("dampak_korban", "Korban Jiwa", korban_text),
                ("kerusakan", "Kerugian Materiil", kerusakan_text),
                ("upaya", "Upaya", ov.get("upaya") or _get(ev, "upaya") or "- BPBD setempat melakukan kaji cepat dan berkoordinasi dengan instansi terkait."),
                ("status", "Status", ov.get("status") or "- Penetapan Status: Dalam pemantauan."),
                ("unsur", "Unsur yang terlibat", ov.get("unsur") or "- BPBD, TNI, Polri, Relawan, dan Masyarakat."),
                ("kondisi_mutakhir", "Kondisi Mutakhir", ov.get("kondisi_mutakhir") or _get(ev, "kondisi_mutakhir") or "- Situasi kondusif dalam pemantauan."),
                ("dokumentasi", "Dokumentasi", ov.get("dokumentasi") or (", ".join(links) if links else "Link")),
            ]
            for field_key, label, val in attrs:
                val_html = _fmt(val)
                is_blue = field_key in ev_blue_fields
                if label == "Dokumentasi":
                    val_html = f"<b><u><font color='#1D4ED8'>{val_html}</font></u></b>"
                else:
                    if is_blue:
                        val_html = f"<font color='#1D4ED8'>{val_html}</font>"
                    if "\n" in str(val):
                        val_html = f"<br/>{val_html}"
                story.append(Paragraph(f"&#187; <b>{escape(label)}:</b> {val_html}", st_item))

            sumber_val = ov.get("sumber") or f"Pusdalops BPBD / {sources_str} ({_get(ev, 'kode_kejadian')})"
            story.append(Paragraph(f"<b>Sumber:</b> {_fmt(sumber_val)}", st_sumber))

    # B. Infografis Bencana Indonesia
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

    story.append(Paragraph("B. Infografis Bencana Indonesia", st_sec))
    summary_data = [
        ["Total Kejadian", "Meninggal", "Hilang", "Luka-Luka", "Mengungsi", "Rumah Terdampak"],
        [
            str(len(verified_events)),
            str(total_meninggal),
            str(total_hilang),
            str(total_luka),
            str(total_mengungsi),
            str(total_rumah),
        ],
    ]
    tbl = Table(summary_data, colWidths=[2.8 * cm, 2.5 * cm, 2.3 * cm, 2.5 * cm, 3.0 * cm, 4.3 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), yellow),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.6, black),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)
    story.append(Paragraph("Sumber: Pusat Data Informasi dan Komunikasi Kebencanaan BNPB", st_cap))

    # H. Petugas Piket (5 rows)
    story.append(Paragraph(f"H. Petugas Piket: {escape(tanggal_laporan)}", st_sec))
    piket_raw = (custom.get("petugas_piket") or "").strip()
    officers = [ln.strip() for ln in piket_raw.splitlines() if ln.strip()]
    if not officers and disusun_oleh:
        officers = [disusun_oleh]

    piket_rows = [
        ["OPERATOR DIT. KOORDALOPS BNPB", ""],
        ["No.", "PETUGAS SHIFT"],
    ]
    for idx in range(5):
        piket_rows.append([str(idx + 1), officers[idx] if idx < len(officers) else ""])

    t_piket = Table(piket_rows, colWidths=[1.4 * cm, 11.0 * cm], hAlign="LEFT")
    t_piket.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (1, 0)),
                ("BACKGROUND", (0, 0), (1, 1), gray_hdr),
                ("FONTNAME", (0, 0), (1, 1), "Helvetica-Bold"),
                ("FONTNAME", (0, 2), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (1, 0), (1, -1), "LEFT"),
                ("GRID", (0, 0), (-1, -1), 0.6, black),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t_piket)

    catatan_penutup = (custom.get("catatan_penutup") or "").strip()
    if catatan_penutup:
        story.append(Paragraph("Catatan Tambahan &amp; Penutup", st_sec))
        story.append(Paragraph(escape(catatan_penutup).replace("\n", "<br/>"), st_body))

    doc.build(story, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    buffer.seek(0)
    return buffer
