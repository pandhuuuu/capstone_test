# apps/dashboard/services/docx_builder.py
import io
from pathlib import Path

import requests
from django.conf import settings
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Inches, Pt, RGBColor

from apps.sanity_client.repositories import (
    DEFAULT_KOP_CONFIG,
    format_kerusakan_text,
    format_korban_text,
    has_pending_impact_data,
    sanitize_operational_text,
)

from .wa_formatter import build_infografis_narrative


def _fetch_image_bytes(url: str, *, width: int = 800, timeout: int = 4) -> io.BytesIO | None:
    if not url:
        return None
    try:
        target = url
        if "cdn.sanity.io" in url and "?" not in url:
            target = f"{url}?w={width}&fit=max&fm=jpg&q=80"
        resp = requests.get(target, timeout=timeout)
        if resp.status_code == 200 and resp.content and len(resp.content) <= 5 * 1024 * 1024:
            return io.BytesIO(resp.content)
    except Exception:
        return None
    return None


def _get_logo_path() -> Path:
    return Path(settings.BASE_DIR) / "apps" / "dashboard" / "static" / "dashboard" / "images" / "logo_bnpb.png"


def _get(obj, key, default=""):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=60, bottom=60, left=100, right=100) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_bottom_border(paragraph, color_hex="000000", sz="16") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/>'
        f"</w:pBdr>"
    )
    pPr.append(pBdr)


def _set_table_no_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def build_sitrep_docx(
    verified_events: list[dict],
    current_cycle: dict,
    *,
    nomor_laporan: str = "",
    judul_laporan: str = "",
    narasi_draft: str = "",
    disusun_oleh: str = "",
    custom_payload: dict | None = None,
    kop_config: dict | None = None,
) -> io.BytesIO:
    """
    Menghasilkan dokumen resmi Microsoft Word (.docx) sesuai template resmi
    Laporan Harian Direktorat Koordinasi Pengendalian Operasi Darurat (Dit. Koordalops) BNPB.
    """
    doc = Document()
    for s in doc.sections:
        s.top_margin = Inches(0.75)
        s.bottom_margin = Inches(0.75)
        s.left_margin = Inches(0.85)
        s.right_margin = Inches(0.85)

    custom = custom_payload or {}
    kop = {**DEFAULT_KOP_CONFIG, **(kop_config or {})}
    tanggal_laporan = (custom.get("tanggal_laporan") or "").strip() or _get(current_cycle, "range_display", "-")
    heading_title = (judul_laporan or "LAPORAN HARIAN").strip()

    # KOP SURAT RESMI DIT. KOORDALOPS BNPB (Terkonfigurasi dari Pengaturan Admin)
    logo_stream = _fetch_image_bytes(kop.get("logo_url", ""), width=300, timeout=4)
    logo_path = _get_logo_path()
    if logo_stream is not None:
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(1)
        try:
            p_logo.add_run().add_picture(logo_stream, width=Inches(0.62))
        except Exception:
            if logo_path.exists():
                p_logo.add_run().add_picture(str(logo_path), width=Inches(0.62))
    elif logo_path.exists():
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(1)
        p_logo.add_run().add_picture(str(logo_path), width=Inches(0.62))

    singkatan_txt = (kop.get("singkatan") or "").strip()
    if singkatan_txt and (kop.get("logo_url") or singkatan_txt.upper() != "BNPB"):
        p_bnpb = doc.add_paragraph()
        p_bnpb.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_bnpb.paragraph_format.space_after = Pt(2)
        r_bnpb = p_bnpb.add_run(singkatan_txt)
        r_bnpb.font.name = "Arial"
        r_bnpb.font.size = Pt(10)
        r_bnpb.font.bold = True
        r_bnpb.font.color.rgb = RGBColor(27, 42, 89)

    p_kop = doc.add_paragraph()
    p_kop.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_kop.paragraph_format.space_after = Pt(2)
    r_kop = p_kop.add_run(kop["instansi"].upper())
    r_kop.font.name = "Arial"
    r_kop.font.size = Pt(11)
    r_kop.font.bold = True
    r_kop.font.color.rgb = RGBColor(0, 0, 0)

    p_addr = doc.add_paragraph()
    p_addr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_addr.paragraph_format.space_after = Pt(8)
    r_addr = p_addr.add_run(f"{kop['alamat']}\n{kop['kontak']}\n{kop['email_web']}")
    r_addr.font.name = "Arial"
    r_addr.font.size = Pt(8.5)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(8)
    r_t1 = p_title.add_run(f"{heading_title.upper()}\n")
    r_t1.font.name = "Arial"
    r_t1.font.size = Pt(11)
    r_t1.font.bold = True
    r_t2 = p_title.add_run(tanggal_laporan)
    r_t2.font.name = "Arial"
    r_t2.font.size = Pt(10)
    r_t2.font.bold = True
    if nomor_laporan:
        r_t3 = p_title.add_run(f"\nNomor: {nomor_laporan}")
        r_t3.font.name = "Arial"
        r_t3.font.size = Pt(8.5)
        r_t3.font.color.rgb = RGBColor(71, 85, 105)
    _add_bottom_border(p_title, color_hex="000000", sz="16")

    # PARAGRAF PEMBUKA
    if narasi_draft:
        p_nar = doc.add_paragraph()
        p_nar.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_nar.paragraph_format.space_before = Pt(4)
        p_nar.paragraph_format.space_after = Pt(8)
        r_n = p_nar.add_run(narasi_draft)
        r_n.font.name = "Arial"
        r_n.font.size = Pt(9.5)

    # BAGIAN A. KEJADIAN BENCANA
    p_sec_a = doc.add_paragraph()
    p_sec_a.paragraph_format.space_before = Pt(2)
    p_sec_a.paragraph_format.space_after = Pt(6)
    r_sec_a = p_sec_a.add_run("A. Kejadian Bencana")
    r_sec_a.font.name = "Arial"
    r_sec_a.font.size = Pt(10.5)
    r_sec_a.font.bold = True

    if not verified_events:
        p_empty = doc.add_paragraph()
        r_empty = p_empty.add_run(
            "(Nihil kejadian bencana yang memenuhi kriteria laporan pada periode siklus ini.)"
        )
        r_empty.font.name = "Arial"
        r_empty.font.size = Pt(9.5)
        r_empty.font.italic = True
    else:
        custom_events = custom.get("events") or {}
        updated_fields_map = custom.get("updated_fields") or {}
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

            # Gray shaded event header bar (#A6A6A6)
            bar_tbl = doc.add_table(rows=1, cols=1)
            bar_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            _set_table_no_borders(bar_tbl)
            bar_cell = bar_tbl.rows[0].cells[0]
            bar_cell.width = Cm(17.2)
            _set_cell_shading(bar_cell, "A6A6A6")
            _set_cell_margins(bar_cell, top=55, bottom=55, left=100, right=100)
            p_bar = bar_cell.paragraphs[0]
            p_bar.paragraph_format.space_before = Pt(0)
            p_bar.paragraph_format.space_after = Pt(0)
            r_bar = p_bar.add_run(f"{idx}. {title}")
            r_bar.font.name = "Arial"
            r_bar.font.size = Pt(9.5)
            r_bar.font.bold = True

            berita_list = _get(ev, "berita_list") or []
            sources = sorted({b.get("nama_portal", "") for b in berita_list if b.get("nama_portal")})
            sources_str = ", ".join(sources) if sources else "Pusdalops BPBD"

            korban_text = ov.get("dampak_korban") or format_korban_text(ev, bullet="•")
            kerusakan_text = ov.get("kerusakan") or format_kerusakan_text(ev, bullet="•")
            clean_upaya = sanitize_operational_text(_get(ev, "upaya"))
            clean_kondisi = sanitize_operational_text(_get(ev, "kondisi_mutakhir"))
            links = [b.get("url_artikel", "") for b in berita_list if b.get("url_artikel")][:2]
            dok_label_val = ov.get("dokumentasi") or (links[0] if links else "Dokumentasi lapangan melalui BPBD setempat")

            attrs = [
                ("update", "Update", ov.get("update") or ov.get("waktu") or _get(ev, "waktu_kejadian_text") or tanggal_laporan, False),
                ("kronologi", "Kronologis", ov.get("kronologi") or _get(lead, "isi_ringkas") or _get(lead, "judul") or "-", False),
                ("lokasi", "Lokasi", ov.get("lokasi") or wilayah, False),
                ("dampak_korban", "Korban Jiwa", korban_text, True),
                ("kerusakan", "Kerugian Materiil", kerusakan_text, True),
                ("upaya", "Upaya", ov.get("upaya") or (f"• {clean_upaya}" if clean_upaya else "• BPBD setempat melakukan kaji cepat dan berkoordinasi dengan instansi terkait."), True),
                ("status", "Status", ov.get("status") or "• Penetapan Status: Dalam pemantauan.", True),
                ("unsur", "Unsur yang terlibat", ov.get("unsur") or "• BPBD, TNI, Polri, Relawan, dan Masyarakat.", True),
                ("kondisi_mutakhir", "Kondisi Mutakhir", ov.get("kondisi_mutakhir") or (f"• {clean_kondisi}" if clean_kondisi else "• Situasi kondusif dalam pemantauan."), True),
                ("dokumentasi", "Dokumentasi", dok_label_val, False),
            ]

            for field_key, label, val, is_multiline in attrs:
                p_line = doc.add_paragraph()
                p_line.paragraph_format.left_indent = Inches(0.22)
                p_line.paragraph_format.space_before = Pt(1.5)
                p_line.paragraph_format.space_after = Pt(1.5)

                is_blue = field_key in ev_blue_fields
                r_label = p_line.add_run(f"➢ {label}: ")
                r_label.font.name = "Arial"
                r_label.font.size = Pt(9.2)
                r_label.font.bold = True

                val_str = str(val).strip()
                if is_multiline and "\n" in val_str:
                    for sub_line in val_str.splitlines():
                        p_sub = doc.add_paragraph()
                        p_sub.paragraph_format.left_indent = Inches(0.45)
                        p_sub.paragraph_format.space_before = Pt(0.5)
                        p_sub.paragraph_format.space_after = Pt(1)
                        r_sv = p_sub.add_run(sub_line.strip())
                        r_sv.font.name = "Arial"
                        r_sv.font.size = Pt(9.2)
                        if is_blue:
                            r_sv.font.color.rgb = RGBColor(29, 78, 216)
                else:
                    r_val = p_line.add_run(val_str)
                    r_val.font.name = "Arial"
                    r_val.font.size = Pt(9.2)
                    if label == "Dokumentasi" and (val_str.startswith("http://") or val_str.startswith("https://")):
                        r_val.font.bold = True
                        r_val.font.underline = True
                        r_val.font.color.rgb = RGBColor(29, 78, 216)
                    elif is_blue:
                        r_val.font.color.rgb = RGBColor(29, 78, 216)

            sumber_val = ov.get("sumber") or f"Pusdalops BPBD / {sources_str} ({_get(ev, 'kode_kejadian')})"
            p_src = doc.add_paragraph()
            p_src.paragraph_format.left_indent = Inches(0.42)
            p_src.paragraph_format.space_before = Pt(2)
            p_src.paragraph_format.space_after = Pt(8)
            r_sl = p_src.add_run("Sumber: ")
            r_sl.font.name = "Arial"
            r_sl.font.size = Pt(9.2)
            r_sl.font.bold = True
            r_sv = p_src.add_run(str(sumber_val))
            r_sv.font.name = "Arial"
            r_sv.font.size = Pt(9.2)

    # BAGIAN B. INFOGRAFIS BENCANA INDONESIA (RINGKASAN REKAPITULASI)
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

    p_sec_b = doc.add_paragraph()
    p_sec_b.paragraph_format.space_before = Pt(8)
    p_sec_b.paragraph_format.space_after = Pt(5)
    r_sec_b = p_sec_b.add_run("B. Infografis Bencana Indonesia")
    r_sec_b.font.name = "Arial"
    r_sec_b.font.size = Pt(10.5)
    r_sec_b.font.bold = True

    tbl = doc.add_table(rows=2, cols=6)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Total Kejadian", "Meninggal", "Hilang", "Luka-Luka", "Mengungsi", "Rumah Terdampak"]
    values = [
        str(len(verified_events)),
        str(total_meninggal),
        str(total_hilang),
        str(total_luka),
        str(total_mengungsi),
        str(total_rumah),
    ]
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        _set_cell_shading(cell, "1B2A59")
        _set_cell_margins(cell, top=70, bottom=70, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Arial"
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(250, 204, 21)
    for i, v in enumerate(values):
        cell = tbl.rows[1].cells[i]
        _set_cell_margins(cell, top=70, bottom=70, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(v)
        r.font.name = "Arial"
        r.font.size = Pt(9.5)
        r.font.bold = True

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(3)
    p_cap.paragraph_format.space_after = Pt(4)
    r_cap = p_cap.add_run("Sumber: Pusat Data Informasi dan Komunikasi Kebencanaan BNPB")
    r_cap.font.name = "Arial"
    r_cap.font.size = Pt(8.5)
    r_cap.font.italic = True

    if has_pending_impact_data(verified_events):
        p_pend = doc.add_paragraph()
        p_pend.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_pend.paragraph_format.space_before = Pt(0)
        p_pend.paragraph_format.space_after = Pt(6)
        r_pend = p_pend.add_run("Catatan: Sebagian data dampak pada kejadian tertentu masih dalam proses pendataan.")
        r_pend.font.name = "Arial"
        r_pend.font.size = Pt(8.2)
        r_pend.font.italic = True
        r_pend.font.color.rgb = RGBColor(146, 64, 14)

    cycle_ctx = {
        "range_display": tanggal_laporan,
        "kode_siklus": _get(current_cycle, "kode_siklus", ""),
    }
    narasi_infografis = str(custom.get("narasi_infografis") or "").strip()
    if not narasi_infografis:
        narasi_infografis = build_infografis_narrative(verified_events, cycle_ctx)
    if narasi_infografis:
        nar_lines = [ln.strip() for ln in narasi_infografis.splitlines() if ln.strip()]
        for i_ln, ln in enumerate(nar_lines):
            p_info_nar = doc.add_paragraph()
            p_info_nar.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p_info_nar.paragraph_format.space_before = Pt(4 if i_ln == 0 else 2)
            p_info_nar.paragraph_format.space_after = Pt(8 if i_ln == len(nar_lines) - 1 else 3)
            r_in = p_info_nar.add_run(ln)
            r_in.font.name = "Arial"
            r_in.font.size = Pt(9.5)

    # BAGIAN TAMBAHAN DINAMIS (C, D, E, ...)
    for sec in custom.get("bagian_tambahan") or []:
        if not isinstance(sec, dict):
            continue
        kode_b = (sec.get("kode_bagian") or "").strip()
        judul_b = (sec.get("judul") or "").strip()
        isi_b = (sec.get("isi") or "").strip()
        if not judul_b and not isi_b:
            continue
        heading_txt = f"{kode_b}. {judul_b}" if kode_b else judul_b
        p_ext_h = doc.add_paragraph()
        p_ext_h.paragraph_format.space_before = Pt(8)
        p_ext_h.paragraph_format.space_after = Pt(4)
        r_eh = p_ext_h.add_run(heading_txt)
        r_eh.font.name = "Arial"
        r_eh.font.size = Pt(10.5)
        r_eh.font.bold = True

        if isi_b:
            for ln in isi_b.splitlines():
                p_ext_p = doc.add_paragraph()
                p_ext_p.paragraph_format.left_indent = Inches(0.2)
                p_ext_p.paragraph_format.space_before = Pt(1)
                p_ext_p.paragraph_format.space_after = Pt(2)
                r_ep = p_ext_p.add_run(ln)
                r_ep.font.name = "Arial"
                r_ep.font.size = Pt(9.2)

    # BAGIAN H. PETUGAS PIKET (DINAMIS SESUAI JUMLAH PETUGAS SHIFT, MINIMAL 5 BARIS)
    p_sec_h = doc.add_paragraph()
    p_sec_h.paragraph_format.space_before = Pt(8)
    p_sec_h.paragraph_format.space_after = Pt(5)
    r_sec_h = p_sec_h.add_run(f"H. Petugas Piket: {tanggal_laporan}")
    r_sec_h.font.name = "Arial"
    r_sec_h.font.size = Pt(10.5)
    r_sec_h.font.bold = True

    piket_raw = (custom.get("petugas_piket") or "").strip()
    officers = [ln.strip() for ln in piket_raw.splitlines() if ln.strip()]
    if not officers and disusun_oleh:
        officers = [disusun_oleh]

    piket_row_count = max(5, len(officers))
    t_piket = doc.add_table(rows=piket_row_count + 2, cols=2)
    t_piket.style = "Table Grid"
    t_piket.alignment = WD_TABLE_ALIGNMENT.LEFT

    # Row 0: Merged banner "OPERATOR DIT. KOORDALOPS BNPB"
    hdr_banner = t_piket.rows[0].cells[0].merge(t_piket.rows[0].cells[1])
    _set_cell_shading(hdr_banner, "D9D9D9")
    _set_cell_margins(hdr_banner, top=60, bottom=60, left=90, right=90)
    r_hb = hdr_banner.paragraphs[0].add_run("OPERATOR DIT. KOORDALOPS BNPB")
    r_hb.font.name = "Arial"
    r_hb.font.size = Pt(9)
    r_hb.font.bold = True

    # Row 1: Column headers "No." | "PETUGAS SHIFT"
    for i, (lbl, width, align) in enumerate(
        (("No.", Cm(1.4), WD_ALIGN_PARAGRAPH.CENTER), ("PETUGAS SHIFT", Cm(10.5), WD_ALIGN_PARAGRAPH.LEFT))
    ):
        c = t_piket.rows[1].cells[i]
        c.width = width
        _set_cell_shading(c, "D9D9D9")
        _set_cell_margins(c, top=55, bottom=55, left=80, right=80)
        p = c.paragraphs[0]
        p.alignment = align
        r = p.add_run(lbl)
        r.font.name = "Arial"
        r.font.size = Pt(9)
        r.font.bold = True

    for idx in range(piket_row_count):
        row = t_piket.rows[idx + 2]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Cm(1.4)
        c1.width = Cm(10.5)
        _set_cell_margins(c0, top=45, bottom=45, left=70, right=70)
        _set_cell_margins(c1, top=45, bottom=45, left=80, right=80)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = p0.add_run(str(idx + 1))
        r0.font.name = "Arial"
        r0.font.size = Pt(9)
        name_val = officers[idx] if idx < len(officers) else ""
        r1 = c1.paragraphs[0].add_run(name_val)
        r1.font.name = "Arial"
        r1.font.size = Pt(9)

    catatan_penutup = (custom.get("catatan_penutup") or "").strip()
    if catatan_penutup:
        p_cp_h = doc.add_paragraph()
        p_cp_h.paragraph_format.space_before = Pt(10)
        r_cph = p_cp_h.add_run("Catatan Tambahan & Penutup")
        r_cph.font.name = "Arial"
        r_cph.font.size = Pt(10)
        r_cph.font.bold = True

        p_cp = doc.add_paragraph()
        r_cp = p_cp.add_run(catatan_penutup)
        r_cp.font.name = "Arial"
        r_cp.font.size = Pt(9.2)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
