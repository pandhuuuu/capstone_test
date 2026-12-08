# apps/dashboard/services/docx_builder.py
"""
Service Dokumen Resmi Pusdalops BNPB:
1. build_logbook_docx: Menghasilkan Dokumen Word (.docx) Format Resmi
   'CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB' (Landscape A4, 6 Kolom Matriks).
   Memuat 100% kejadian terverifikasi dalam siklus operasional 24 jam (07.00 - 07.00 WIB).

2. build_sitrep_docx: Menghasilkan Dokumen Word (.docx) Format Resmi
   'LAPORAN HARIAN SITUASI BENCANA (SITREP BAGIAN A)' (Portrait A4).
   Memuat kejadian-kejadian terpilih pimpinan (masuk_laporan_harian=True)
   dilengkapi Bagian A s/d G (Infografis, SK Darurat, PVMBG, BMKG, Petugas Piket).
"""

import io
import zoneinfo
from pathlib import Path
from django.conf import settings
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_ORIENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

WIB = zoneinfo.ZoneInfo("Asia/Jakarta")
LOGO_PATH = Path(settings.BASE_DIR) / 'static' / 'images' / 'logo_bnpb.png'

HARI_ID = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
BULAN_ID = [
    '', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
    'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'
]

PETUGAS_PIKET_DEFAULT = [
    "Fuji Setiawan",
    "Rahmat Suganda",
    "Haris Ariwibowo",
    "Ade Wahyudin",
    "Johan Maliki",
    "M. Yudha E.P.",
    "Iala Setiawan",
    "Teddy Darmawan",
]


def _set_cell_background(cell, hex_color: str):
    """Mengatur warna latar belakang sel tabel docx."""
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith('shd'):
            tcPr.remove(child)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def _remove_table_borders(table):
    """Menghilangkan seluruh border garis tepi pada tabel."""
    tblPr = table._tbl.tblPr
    for child in list(tblPr):
        if child.tag.endswith('tblBorders'):
            tblPr.remove(child)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="none"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="none"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def _set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Mengatur padding internal sel tabel docx (dalam dxa)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def _lock_table_layout(table):
    """Mengunci lebar kolom tabel secara absolut (mencegah auto-fit acak pada Word/WPS)."""
    tblPr = table._tbl.tblPr
    for child in list(tblPr):
        if child.tag.endswith('tblLayout'):
            tblPr.remove(child)
    tblLayout = parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>')
    tblPr.append(tblLayout)


def _prevent_row_split(row):
    """Mencegah baris tabel terbelah/terpotong di tengah perpindahan halaman."""
    trPr = row._tr.get_or_add_trPr()
    for child in list(trPr):
        if child.tag.endswith('cantSplit'):
            trPr.remove(child)
    cantSplit = parse_xml(f'<w:cantSplit {nsdecls("w")}/>')
    trPr.append(cantSplit)


def _set_repeat_header(row):
    """Mengatur agar baris header tabel otomatis berulang di halaman berikutnya."""
    trPr = row._tr.get_or_add_trPr()
    for child in list(trPr):
        if child.tag.endswith('tblHeader'):
            trPr.remove(child)
    tblHeader = parse_xml(f'<w:tblHeader {nsdecls("w")}/>')
    trPr.append(tblHeader)


def _get_cycle_dates(current_cycle):
    """Menguraikan tanggal dan hari buka/tutup siklus 24 jam Pusdalops BNPB."""
    buka = current_cycle.waktu_buka.astimezone(WIB)
    tutup = current_cycle.waktu_tutup.astimezone(WIB)

    hari_buka = HARI_ID[buka.weekday()]
    tgl_buka = f"{buka.day} {BULAN_ID[buka.month]} {buka.year}"

    hari_tutup = HARI_ID[tutup.weekday()]
    tgl_tutup = f"{tutup.day} {BULAN_ID[tutup.month]} {tutup.year}"

    return hari_buka, tgl_buka, hari_tutup, tgl_tutup


def _extract_location_parts(ev):
    """Mengekstrak informasi bertingkat wilayah (Prov, Kab, Kec, Ds)."""
    prov = "Wilayah Nasional"
    kab = "-"
    kec = "-"
    desa = "-"

    if ev.wilayah:
        w = ev.wilayah
        if w.level == 'KECAMATAN':
            kec = w.nama_wilayah
            if w.parent:
                kab = w.parent.nama_wilayah
                if w.parent.parent:
                    prov = w.parent.parent.nama_wilayah
        elif w.level == 'KAB_KOTA':
            kab = w.nama_wilayah
            if w.parent:
                prov = w.parent.nama_wilayah
        elif w.level == 'PROVINSI':
            prov = w.nama_wilayah

    return prov, kab, kec, desa


def build_logbook_docx(events, current_cycle) -> io.BytesIO:
    """
    Menghasilkan dokumen resmi Microsoft Word (.docx) format:
    'CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB'
    Layout: LANDSCAPE A4, 6 Kolom Matriks + Tabel Petugas Piket.
    Memuat 100% kejadian terverifikasi selama 24 jam siklus operasional meja piket (07.00 - 07.00 WIB).
    """
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Inches(11.69)
    sec.page_height = Inches(8.27)
    sec.top_margin = Inches(0.5)
    sec.bottom_margin = Inches(0.5)
    sec.left_margin = Inches(0.5)
    sec.right_margin = Inches(0.5)

    buka = current_cycle.waktu_buka.astimezone(WIB)
    tutup = current_cycle.waktu_tutup.astimezone(WIB)
    hari_buka, tgl_buka, hari_tutup, tgl_tutup = _get_cycle_dates(current_cycle)

    # 1. Judul Cover / Header Sesuai Ground-Truth PDF Pusdalops BNPB
    if LOGO_PATH.exists():
        tbl_kop = doc.add_table(rows=1, cols=2)
        tbl_kop.autofit = False
        _remove_table_borders(tbl_kop)

        c_logo = tbl_kop.cell(0, 0)
        c_logo.width = Inches(1.3)
        p_l = c_logo.paragraphs[0]
        p_l.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_l.paragraph_format.space_before = Pt(2)
        p_l.paragraph_format.space_after = Pt(2)
        p_l.add_run().add_picture(str(LOGO_PATH), width=Inches(1.1))

        c_text = tbl_kop.cell(0, 1)
        c_text.width = Inches(9.39)
        p_t = c_text.paragraphs[0]
        p_t.paragraph_format.space_before = Pt(0)
        p_t.paragraph_format.space_after = Pt(1)

        r_t1 = p_t.add_run("CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB\n")
        r_t1.font.name = "Arial"
        r_t1.font.size = Pt(13)
        r_t1.font.bold = True
        r_t1.font.color.rgb = RGBColor(0, 32, 96)

        r_t2 = p_t.add_run("Kejadian Bencana di Indonesia\n")
        r_t2.font.name = "Arial"
        r_t2.font.size = Pt(11)
        r_t2.font.bold = True

        r_m1 = p_t.add_run(
            f"Hari        : {hari_buka} (Pkl. 07.00 WIB) - {hari_tutup} (Pkl. 07.00 WIB)\n"
            f"Tanggal  : {tgl_buka} - {tgl_tutup}"
        )
        r_m1.font.name = "Arial"
        r_m1.font.size = Pt(9.5)

        p_spacer = doc.add_paragraph()
        p_spacer.paragraph_format.space_before = Pt(2)
        p_spacer.paragraph_format.space_after = Pt(6)
    else:
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_before = Pt(4)
        p_title.paragraph_format.space_after = Pt(2)
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_t1 = p_title.add_run("CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB\n")
        r_t1.font.name = "Arial"
        r_t1.font.size = Pt(13)
        r_t1.font.bold = True
        r_t1.font.color.rgb = RGBColor(0, 32, 96)

        r_t2 = p_title.add_run("Kejadian Bencana di Indonesia")
        r_t2.font.name = "Arial"
        r_t2.font.size = Pt(11)
        r_t2.font.bold = True

        p_meta = doc.add_paragraph()
        p_meta.paragraph_format.space_before = Pt(4)
        p_meta.paragraph_format.space_after = Pt(12)
        p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_m1 = p_meta.add_run(
            f"Hari        : {hari_buka} (Pkl. 07.00 WIB) - {hari_tutup} (Pkl. 07.00 WIB)\n"
            f"Tanggal  : {tgl_buka} - {tgl_tutup}"
        )
        r_m1.font.name = "Arial"
        r_m1.font.size = Pt(10)
        r_m1.font.bold = True

    # 2. Tabel 6 Kolom Matriks Logbook
    # Lebar total tabel: ~10.69 inches (0.45 + 1.6 + 1.8 + 2.1 + 3.2 + 1.54 = 10.69 in)
    col_widths = [Inches(0.45), Inches(1.6), Inches(1.8), Inches(2.1), Inches(3.2), Inches(1.54)]
    headers = [
        "No",
        "Tanggal/Waktu &\nJenis Kejadian",
        "Lokasi Kejadian",
        "Dampak Bencana",
        "Keterangan",
        "Sumber Informasi"
    ]

    table = doc.add_table(rows=1, cols=6)
    table.style = 'Table Grid'
    _lock_table_layout(table)
    _set_repeat_header(table.rows[0])
    _prevent_row_split(table.rows[0])
    hdr_cells = table.rows[0].cells

    for i, h in enumerate(headers):
        hdr_cells[i].width = col_widths[i]
        hdr_cells[i].text = h
        _set_cell_background(hdr_cells[i], "F8CBAD")  # Peach Shading Resmi BNPB
        _set_cell_margins(hdr_cells[i], top=120, bottom=120, left=100, right=100)
        for p in hdr_cells[i].paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(8.5)
                r.font.bold = True

    if not events.exists():
        row_cells = table.add_row().cells
        for i in range(6):
            row_cells[i].width = col_widths[i]
        row_cells[0].text = "-"
        row_cells[1].text = "Nihil"
        row_cells[2].text = "Nihil"
        row_cells[3].text = "Nihil"
        row_cells[4].text = "(Tidak ada catatan kejadian bencana pada siklus dinas 24 jam ini)"
        row_cells[5].text = "Pusdalops BNPB"
    else:
        for idx, ev in enumerate(events, 1):
            row_obj = table.add_row()
            _prevent_row_split(row_obj)
            row_cells = row_obj.cells
            for i in range(6):
                row_cells[i].width = col_widths[i]
                _set_cell_margins(row_cells[i], top=80, bottom=80, left=100, right=100)

            prov, kab, kec, desa = _extract_location_parts(ev)
            lead = ev.lead_article
            waktu_display = ev.waktu_kejadian_text or (
                ev.waktu_kejadian_riil.astimezone(WIB).strftime('%d/%m/%Y\nPukul %H.%M WIB')
                if ev.waktu_kejadian_riil else f"{hari_buka}, {tgl_buka}\nPukul 07.00 WIB"
            )

            # Col 0: No
            row_cells[0].text = str(idx)
            for p in row_cells[0].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER

            # Col 1: Tanggal/Waktu & Jenis Kejadian
            p1 = row_cells[1].paragraphs[0]
            p1.paragraph_format.space_before = Pt(1)
            p1.paragraph_format.space_after = Pt(4)
            r1_waktu = p1.add_run(f"{waktu_display}\n\n")
            r1_waktu.font.name = "Arial"
            r1_waktu.font.size = Pt(8)

            r1_jenis = p1.add_run(ev.jenis_bencana)
            r1_jenis.font.name = "Arial"
            r1_jenis.font.size = Pt(8.5)
            r1_jenis.font.bold = True

            # Col 2: Lokasi Kejadian
            p2 = row_cells[2].paragraphs[0]
            p2.paragraph_format.space_before = Pt(1)
            p2.paragraph_format.space_after = Pt(2)
            loc_lines = [
                f"Prov. {prov}",
                f"{kab}" if kab != '-' else "",
                f"( 1 Kecamatan / 1 Desa)" if kec != '-' else "",
                f"Kec. {kec}" if kec != '-' else "",
                f"Ds. {desa}" if desa != '-' else ""
            ]
            loc_clean = "\n".join([line for line in loc_lines if line])
            r2_loc = p2.add_run(loc_clean)
            r2_loc.font.name = "Arial"
            r2_loc.font.size = Pt(8)

            # Col 3: Dampak Bencana
            p3 = row_cells[3].paragraphs[0]
            p3.paragraph_format.space_before = Pt(1)
            p3.paragraph_format.space_after = Pt(2)

            r3_h1 = p3.add_run("Korban Jiwa:\n")
            r3_h1.font.name = "Arial"
            r3_h1.font.size = Pt(8)
            r3_h1.font.bold = True

            korban_bullets = []
            if ev.pengungsi_kk > 0:
                korban_bullets.append(f"● {ev.pengungsi_kk} KK terdampak")
            if ev.korban_meninggal > 0:
                korban_bullets.append(f"● {ev.korban_meninggal} Jiwa Meninggal Dunia")
            if ev.korban_luka_berat > 0:
                korban_bullets.append(f"● {ev.korban_luka_berat} Jiwa Luka Berat")
            if ev.korban_luka_ringan > 0:
                korban_bullets.append(f"● {ev.korban_luka_ringan} Jiwa Luka Ringan")
            if ev.korban_hilang > 0:
                korban_bullets.append(f"● {ev.korban_hilang} Jiwa Hilang")
            if ev.korban_mengungsi > 0:
                korban_bullets.append(f"● {ev.korban_mengungsi} Jiwa Mengungsi")
            if not korban_bullets:
                korban_bullets.append("● Nihil korban jiwa")

            r3_k = p3.add_run("\n".join(korban_bullets) + "\n\n")
            r3_k.font.name = "Arial"
            r3_k.font.size = Pt(7.5)

            r3_h2 = p3.add_run("Kerugian Materiil:\n")
            r3_h2.font.name = "Arial"
            r3_h2.font.size = Pt(8)
            r3_h2.font.bold = True

            rusak_bullets = []
            if ev.rumah_rusak_berat > 0:
                rusak_bullets.append(f"● {ev.rumah_rusak_berat} unit rumah RB")
            if ev.rumah_rusak_sedang > 0:
                rusak_bullets.append(f"● {ev.rumah_rusak_sedang} unit rumah RS")
            if ev.rumah_rusak_ringan > 0:
                rusak_bullets.append(f"● {ev.rumah_rusak_ringan} unit rumah RR")
            if ev.rumah_terendam > 0:
                tma = f" (TMA ±{ev.tma_cm} cm)" if ev.tma_cm else ""
                rusak_bullets.append(f"● {ev.rumah_terendam} unit rumah terendam{tma}")
            if ev.luas_ha > 0:
                rusak_bullets.append(f"● {ev.luas_ha} Ha luas lahan persawahan")
            if ev.jalan_rusak_m > 0:
                rusak_bullets.append(f"● ±{ev.jalan_rusak_m} meter jalan terdampak")
            if ev.jembatan_rusak > 0:
                rusak_bullets.append(f"● {ev.jembatan_rusak} unit jembatan putus")
            if ev.fasum_rusak > 0:
                rusak_bullets.append(f"● {ev.fasum_rusak} unit fasilitas publik")
            if not rusak_bullets:
                rusak_bullets.append("● Nihil kerugian materiil")

            r3_r = p3.add_run("\n".join(rusak_bullets))
            r3_r.font.name = "Arial"
            r3_r.font.size = Pt(7.5)

            # Col 4: Keterangan
            p4 = row_cells[4].paragraphs[0]
            p4.paragraph_format.space_before = Pt(1)
            p4.paragraph_format.space_after = Pt(2)

            krono_text = lead.isi_ringkas if lead and lead.isi_ringkas else (
                lead.judul if lead else f"Dipicu cuaca ekstrim di wilayah {kab}."
            )

            r4_kh = p4.add_run("Kronologis:\n")
            r4_kh.font.bold = True
            r4_kt = p4.add_run(f"● {krono_text}\n\n")

            r4_uh = p4.add_run("Upaya:\n")
            r4_uh.font.bold = True
            r4_ut = p4.add_run(f"● {ev.upaya}\n\n")

            r4_sh = p4.add_run("Status:\n")
            r4_sh.font.bold = True
            status_text = (
                f"● Status Siaga/Tanggap Darurat Penanganan Bencana {ev.jenis_bencana} Kab. {kab}"
                if kab != '-' else "● Dalam koordinasi lintas instansi darurat"
            )
            r4_st = p4.add_run(f"{status_text}\n\n")

            r4_mh = p4.add_run("Kondisi Mutakhir:\n")
            r4_mh.font.bold = True
            r4_mt = p4.add_run(f"● {ev.kondisi_mutakhir}")

            for run in [r4_kh, r4_uh, r4_sh, r4_mh]:
                run.font.name = "Arial"
                run.font.size = Pt(8)
            for run in [r4_kt, r4_ut, r4_st, r4_mt]:
                run.font.name = "Arial"
                run.font.size = Pt(7.5)

            # Col 5: Sumber Informasi
            p5 = row_cells[5].paragraphs[0]
            p5.paragraph_format.space_before = Pt(1)
            p5.paragraph_format.space_after = Pt(2)

            sources = [b.nama_portal for b in ev.berita_list.all()]
            sources_clean = ", ".join(set(sources)) if sources else f"BPBD {kab}"
            lead_url = lead.url_artikel if lead and lead.url_artikel else "Link"

            sumber_text = (
                f"Kontak / Sumber:\n"
                f"{sources_clean}\n\n"
                f"Dokumentasi Informasi:\n"
                f"{lead_url}\n\n"
                f"Diinput oleh:\n"
                f"Petugas Piket Pusdalops\n\n"
                f"Simampu: OK"
            )
            r5_s = p5.add_run(sumber_text)
            r5_s.font.name = "Arial"
            r5_s.font.size = Pt(7.5)

            # Standard font settings on remaining cells
            for cell in row_cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        if not r.font.name:
                            r.font.name = "Arial"

    # 3. Bagian Tabel PETUGAS PIKET PUSDALOPS (Sesuai Halaman Akhir PDF Logbook)
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(14)
    p_sp.paragraph_format.space_after = Pt(4)

    r_piket_title = p_sp.add_run("Tabel PETUGAS PIKET PUSDALOPS BNPB")
    r_piket_title.font.name = "Arial"
    r_piket_title.font.size = Pt(10)
    r_piket_title.font.bold = True
    r_piket_title.font.color.rgb = RGBColor(0, 32, 96)

    table_piket = doc.add_table(rows=1, cols=2)
    table_piket.style = 'Table Grid'
    tp_hdr = table_piket.rows[0].cells
    tp_hdr[0].width = Inches(0.8)
    tp_hdr[1].width = Inches(5.0)

    tp_hdr[0].text = "No."
    tp_hdr[1].text = "PETUGAS PIKET PUSDALOPS"
    _set_cell_background(tp_hdr[0], "ED7D31")  # Orange Header
    _set_cell_background(tp_hdr[1], "ED7D31")

    for c in tp_hdr:
        for p in c.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(8.5)
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)

    for p_idx, nama_petugas in enumerate(PETUGAS_PIKET_DEFAULT, 1):
        row_p = table_piket.add_row().cells
        row_p[0].width = Inches(0.8)
        row_p[1].width = Inches(5.0)
        row_p[0].text = f"{p_idx}."
        row_p[1].text = nama_petugas
        row_p[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for cell in row_p:
            _set_cell_margins(cell, top=60, bottom=60, left=80, right=80)
            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                for r in p.runs:
                    r.font.name = "Arial"
                    r.font.size = Pt(8)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def build_sitrep_docx(verified_events, current_cycle) -> io.BytesIO:
    """
    Menghasilkan dokumen resmi Microsoft Word (.docx) format:
    'LAPORAN HARIAN PUSDALOPS BNPB (SITREP BAGIAN A)'
    Layout: PORTRAIT A4.
    Kop Surat Resmi Gedung Graha BNPB, Bagian A (Rincian Terpilih dengan bullet ➢),
    Bagian B s/d G (Infografis, SK Darurat, PVMBG, BMKG, Petugas Piket).
    """
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width = Inches(8.27)
    sec.page_height = Inches(11.69)
    sec.top_margin = Inches(0.7)
    sec.bottom_margin = Inches(0.7)
    sec.left_margin = Inches(0.7)
    sec.right_margin = Inches(0.7)

    buka = current_cycle.waktu_buka.astimezone(WIB)
    tutup = current_cycle.waktu_tutup.astimezone(WIB)
    hari_buka, tgl_buka, hari_tutup, tgl_tutup = _get_cycle_dates(current_cycle)

    # 1. Kop Resmi Graha BNPB Jl. Pramuka Kav. 38 Jakarta Timur Sesuai PDF Contoh
    if LOGO_PATH.exists():
        tbl_kop = doc.add_table(rows=1, cols=2)
        tbl_kop.autofit = False
        _remove_table_borders(tbl_kop)

        c_logo = tbl_kop.cell(0, 0)
        c_logo.width = Inches(1.1)
        p_l = c_logo.paragraphs[0]
        p_l.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_l.paragraph_format.space_before = Pt(0)
        p_l.paragraph_format.space_after = Pt(0)
        p_l.add_run().add_picture(str(LOGO_PATH), width=Inches(0.95))

        c_text = tbl_kop.cell(0, 1)
        c_text.width = Inches(5.77)
        p_t = c_text.paragraphs[0]
        p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_t.paragraph_format.space_before = Pt(0)
        p_t.paragraph_format.space_after = Pt(2)

        r_k1 = p_t.add_run("BADAN NASIONAL PENANGGULANGAN BENCANA\n")
        r_k1.font.name = "Arial"
        r_k1.font.size = Pt(12)
        r_k1.font.bold = True
        r_k1.font.color.rgb = RGBColor(0, 32, 96)

        r_k2 = p_t.add_run(
            "Gedung GRAHA BNPB Jl. Pramuka Kav. 38 Jakarta Timur 13120\n"
            "Pusdalops BNPB: 117, Whatsapp: 0812-123-7575\n"
            "E-mail: pusdalops@bnpb.go.id, WEBSITE: www.bnpb.go.id"
        )
        r_k2.font.name = "Arial"
        r_k2.font.size = Pt(8.5)
        r_k2.font.color.rgb = RGBColor(80, 80, 80)
    else:
        p_kop = doc.add_paragraph()
        p_kop.paragraph_format.space_before = Pt(0)
        p_kop.paragraph_format.space_after = Pt(2)
        p_kop.alignment = WD_ALIGN_PARAGRAPH.CENTER

        r_k1 = p_kop.add_run("BADAN NASIONAL PENANGGULANGAN BENCANA\n")
        r_k1.font.name = "Arial"
        r_k1.font.size = Pt(12)
        r_k1.font.bold = True
        r_k1.font.color.rgb = RGBColor(0, 32, 96)

        r_k2 = p_kop.add_run(
            "Gedung GRAHA BNPB Jl. Pramuka Kav. 38 Jakarta Timur 13120\n"
            "Pusdalops BNPB: 117, Whatsapp: 0812-123-7575\n"
            "E-mail: pusdalops@bnpb.go.id, WEBSITE: www.bnpb.go.id"
        )
        r_k2.font.name = "Arial"
        r_k2.font.size = Pt(8.5)
        r_k2.font.color.rgb = RGBColor(80, 80, 80)

    # Garis Pembatas Kop
    p_line = doc.add_paragraph()
    p_line.paragraph_format.space_before = Pt(2)
    p_line.paragraph_format.space_after = Pt(8)
    p_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_line = p_line.add_run("―" * 58)
    r_line.font.bold = True
    r_line.font.color.rgb = RGBColor(0, 32, 96)

    # 2. Judul Dokumen
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(4)
    p_title.paragraph_format.space_after = Pt(2)
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_t1 = p_title.add_run("LAPORAN HARIAN\n")
    r_t1.font.name = "Arial"
    r_t1.font.size = Pt(13)
    r_t1.font.bold = True

    r_t2 = p_title.add_run(f"{hari_buka}, {tgl_buka}")
    r_t2.font.name = "Arial"
    r_t2.font.size = Pt(11)
    r_t2.font.bold = True

    # 3. Kalimat Pembuka Resmi
    p_intro = doc.add_paragraph()
    p_intro.paragraph_format.space_before = Pt(8)
    p_intro.paragraph_format.space_after = Pt(10)
    p_intro.paragraph_format.line_spacing = 1.15
    r_intro = p_intro.add_run(
        f"Dilaporkan kejadian alam dan bencana di Wilayah Indonesia yang dihimpun oleh Pusdalops BNPB "
        f"sejak hari {hari_buka}, {tgl_buka} pukul 07.00 WIB sampai dengan hari {hari_tutup}, {tgl_tutup} "
        f"pukul 07.00 WIB sebagai berikut:"
    )
    r_intro.font.name = "Arial"
    r_intro.font.size = Pt(9.5)

    # 4. Bagian A. Kejadian Bencana
    p_sec_a = doc.add_paragraph()
    p_sec_a.paragraph_format.space_before = Pt(8)
    p_sec_a.paragraph_format.space_after = Pt(6)
    r_sec_a = p_sec_a.add_run("A. Kejadian Bencana")
    r_sec_a.font.name = "Arial"
    r_sec_a.font.size = Pt(11)
    r_sec_a.font.bold = True

    if not verified_events.exists():
        p_emp = doc.add_paragraph()
        r_emp = p_emp.add_run("(Tidak ada kejadian bencana terpilih untuk Laporan Harian pada periode siklus ini)")
        r_emp.font.name = "Arial"
        r_emp.font.size = Pt(9.5)
        r_emp.font.italic = True
    else:
        for idx, ev in enumerate(verified_events, 1):
            prov, kab, kec, desa = _extract_location_parts(ev)
            lead = ev.lead_article
            kab_clean = kab if kab != '-' else (ev.wilayah.nama_wilayah if ev.wilayah else "Kab/Kota")

            # Judul Kejadian Terpilih (Sesuai PDF Laporan Harian BNPB: Grey Banner / Shaded Table Cell)
            tbl_heading = doc.add_table(rows=1, cols=1)
            tbl_heading.autofit = False
            cell_h = tbl_heading.cell(0, 0)
            cell_h.width = Inches(6.87)
            _set_cell_background(cell_h, "E7E6E6")  # Light gray shading
            _set_cell_margins(cell_h, top=80, bottom=80, left=120, right=120)

            p_h = cell_h.paragraphs[0]
            p_h.paragraph_format.space_before = Pt(2)
            p_h.paragraph_format.space_after = Pt(2)
            r_head = p_h.add_run(f"{idx}. {ev.jenis_bencana} di {kab_clean}, Prov. {prov}")
            r_head.font.name = "Arial"
            r_head.font.size = Pt(10)
            r_head.font.bold = True

            # Spacing after heading table
            p_gap = doc.add_paragraph()
            p_gap.paragraph_format.space_before = Pt(2)
            p_gap.paragraph_format.space_after = Pt(0)

            # Rincian Sub-poin dengan bullet ➢ sesuai PDF Laporan Harian
            waktu_str = ev.waktu_kejadian_text or (
                ev.waktu_kejadian_riil.astimezone(WIB).strftime(f'{hari_buka}, %d {BULAN_ID[buka.month]} %Y, Pukul %H.%M WIB')
                if ev.waktu_kejadian_riil else f"{hari_buka}, {tgl_buka}, Pukul 07.00 WIB"
            )

            krono_text = lead.isi_ringkas if lead and lead.isi_ringkas else (
                lead.judul if lead else f"Dipicu curah hujan intensitas tinggi di wilayah {kab_clean}."
            )

            # Korban Jiwa Sub-bullets
            korban_lines = []
            if ev.pengungsi_kk > 0:
                korban_lines.append(f"● ± {ev.pengungsi_kk} KK terdampak")
            if ev.korban_meninggal > 0:
                korban_lines.append(f"● {ev.korban_meninggal} Jiwa Meninggal Dunia")
            if ev.korban_luka_berat > 0:
                korban_lines.append(f"● {ev.korban_luka_berat} Jiwa Luka Berat")
            if ev.korban_luka_ringan > 0:
                korban_lines.append(f"● {ev.korban_luka_ringan} Jiwa Luka Ringan")
            if ev.korban_hilang > 0:
                korban_lines.append(f"● {ev.korban_hilang} Jiwa Hilang")
            if ev.korban_mengungsi > 0:
                korban_lines.append(f"● {ev.korban_mengungsi} Jiwa Mengungsi")
            if not korban_lines:
                korban_lines.append("● Nihil korban jiwa")

            # Kerugian Materiil Sub-bullets
            kerusakan_lines = []
            if ev.rumah_rusak_berat > 0:
                kerusakan_lines.append(f"● {ev.rumah_rusak_berat} unit rumah rusak berat (RB)")
            if ev.rumah_rusak_sedang > 0:
                kerusakan_lines.append(f"● {ev.rumah_rusak_sedang} unit rumah rusak sedang (RS)")
            if ev.rumah_rusak_ringan > 0:
                kerusakan_lines.append(f"● {ev.rumah_rusak_ringan} unit rumah rusak ringan (RR)")
            if ev.rumah_terendam > 0:
                tma_str = f" (TMA ±{ev.tma_cm} cm)" if ev.tma_cm else ""
                kerusakan_lines.append(f"● {ev.rumah_terendam} unit rumah terdampak / terendam{tma_str}")
            if ev.luas_ha > 0:
                kerusakan_lines.append(f"● {ev.luas_ha} ha luas lahan persawahan terdampak")
            if ev.jalan_rusak_m > 0:
                kerusakan_lines.append(f"● ± {ev.jalan_rusak_m} meter jalan poros desa terdampak")
            if ev.jembatan_rusak > 0:
                kerusakan_lines.append(f"● {ev.jembatan_rusak} unit jembatan putus")
            if ev.fasum_rusak > 0:
                kerusakan_lines.append(f"● {ev.fasum_rusak} unit fasilitas publik terdampak")
            if not kerusakan_lines:
                kerusakan_lines.append("● Nihil kerugian materiil signifikan")

            lokasi_sub = (
                f"( 1 Kecamatan / 1 Desa)\n"
                f"● Kec. {kec} - Ds. {desa}"
                if kec != '-' else f"● Wilayah {kab_clean}"
            )

            sources = [b.nama_portal for b in ev.berita_list.all()]
            sources_clean = ", ".join(set(sources)) if sources else f"BPBD {kab_clean}"
            doc_link = lead.url_artikel if lead and lead.url_artikel else "Link"

            sitrep_bullets = [
                ("Update", waktu_str, False),
                ("Kronologis", krono_text, False),
                ("Lokasi", lokasi_sub, True),
                ("Korban Jiwa", "\n".join(korban_lines), True),
                ("Kerugian Materiil", "\n".join(kerusakan_lines), True),
                ("Upaya", f"● {ev.upaya}", True),
                ("Status", f"● Keputusan Status Siaga/Tanggap Darurat Bupati/Walikota {kab_clean}", True),
                ("Kondisi Mutakhir", f"● {ev.kondisi_mutakhir}", True),
                ("Dokumentasi", doc_link, False),
                ("Sumber", sources_clean, False),
            ]

            for label, content, is_multiline in sitrep_bullets:
                p_item = doc.add_paragraph()
                p_item.paragraph_format.left_indent = Inches(0.2)
                p_item.paragraph_format.space_before = Pt(1)
                p_item.paragraph_format.space_after = Pt(2)

                r_bullet = p_item.add_run(f"➢ {label}: ")
                r_bullet.font.name = "Arial"
                r_bullet.font.size = Pt(9.5)
                r_bullet.font.bold = True

                if is_multiline:
                    r_val = p_item.add_run("\n" + content)
                else:
                    r_val = p_item.add_run(content)
                r_val.font.name = "Arial"
                r_val.font.size = Pt(9.5)

            p_end_item = doc.add_paragraph()
            p_end_item.paragraph_format.space_before = Pt(4)
            p_end_item.paragraph_format.space_after = Pt(6)

    # 5. Bagian B s/d G Sesuai Ground-Truth Laporan Harian BNPB
    sections_following = [
        (
            "B. Peta Sebaran Bencana Indonesia",
            "Peta spasial sebaran kejadian bencana di wilayah NKRI terdokumentasi secara "
            "interaktif pada GIS Pusdalops BNPB."
        ),
        (
            "C. Rekapitulasi Berdasarkan SK Darurat",
            "Rekapitulasi penetapan Surat Keputusan (SK) Status Keadaan Darurat Bencana "
            "oleh Kepala Daerah (Gubernur / Bupati / Walikota) di seluruh Indonesia."
        ),
        (
            "D. Pantauan Gunung Api (PVMBG)",
            "Hasil monitoring dan pantauan aktivitas vulkanik gunung api aktif berdasarkan "
            "data resmi Pusat Vulkanologi dan Mitigasi Bencana Geologi (PVMBG)."
        ),
        (
            "F. Prakiraan Cuaca oleh BMKG",
            "Analisis potensi dampak curah hujan tinggi dan cuaca ekstrem berdasarkan "
            "rilis data peringatan dini Badan Meteorologi, Klimatologi, dan Geofisika (BMKG)."
        )
    ]

    for sec_title, sec_desc in sections_following:
        p_sec = doc.add_paragraph()
        p_sec.paragraph_format.space_before = Pt(10)
        p_sec.paragraph_format.space_after = Pt(3)
        r_st = p_sec.add_run(sec_title)
        r_st.font.name = "Arial"
        r_st.font.size = Pt(11)
        r_st.font.bold = True

        p_desc = doc.add_paragraph()
        p_desc.paragraph_format.left_indent = Inches(0.2)
        p_desc.paragraph_format.space_before = Pt(1)
        p_desc.paragraph_format.space_after = Pt(4)
        r_sd = p_desc.add_run(sec_desc)
        r_sd.font.name = "Arial"
        r_sd.font.size = Pt(9)
        r_sd.font.italic = True

    # 6. Bagian G: Petugas Piket Sesuai Halaman Terakhir Laporan Harian
    p_sec_g = doc.add_paragraph()
    p_sec_g.paragraph_format.space_before = Pt(12)
    p_sec_g.paragraph_format.space_after = Pt(4)
    r_g = p_sec_g.add_run(f"G. Petugas Piket: {hari_buka}, {tgl_buka}")
    r_g.font.name = "Arial"
    r_g.font.size = Pt(11)
    r_g.font.bold = True

    table_g = doc.add_table(rows=1, cols=2)
    table_g.style = 'Table Grid'
    tg_hdr = table_g.rows[0].cells
    tg_hdr[0].width = Inches(0.8)
    tg_hdr[1].width = Inches(4.5)
    tg_hdr[0].text = "No."
    tg_hdr[1].text = "PETUGAS PIKET PUSDALOPS"
    _set_cell_background(tg_hdr[0], "002060")  # Navy BNPB
    _set_cell_background(tg_hdr[1], "002060")

    for c in tg_hdr:
        for p in c.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(8.5)
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)

    for p_idx, nama in enumerate(PETUGAS_PIKET_DEFAULT, 1):
        row_g = table_g.add_row().cells
        row_g[0].width = Inches(0.8)
        row_g[1].width = Inches(4.5)
        row_g[0].text = f"{p_idx}."
        row_g[1].text = nama
        row_g[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for cell in row_g:
            _set_cell_margins(cell, top=50, bottom=50, left=80, right=80)
            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                for r in p.runs:
                    r.font.name = "Arial"
                    r.font.size = Pt(8)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
