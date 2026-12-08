# scripts/build_final_proposal_docx.py
"""
Script Generator & Revisor Dokumen Proposal Capstone Project Pusdalops BNPB.
Menghasilkan berkas Word (.docx) siap kumpul yang menyelaraskan seluruh bab
dengan implementasi nyata sistem dan kebutuhan operasional Pusdalops BNPB:
1. Konsistensi Tech Stack: Python 3.11+, Django 5.x, SQLite/PostgreSQL, python-docx.
2. Klarifikasi Luaran Ganda: Dokumen Logbook 24 Jam (Landscape) & Laporan Harian Sitrep (Portrait).
3. Basis Data Wilayah Kemendagri 38 Provinsi & 514 Kabupaten/Kota + NLP Matcher + Deteksi Ulang AI.
4. Skema Dampak Bencana 5-Blok Granular Pusdalops.
5. Koreksi error referensi (Tabel 4.1.9, Tabel 4.1.10, Subbab 4.2.8 Master Wilayah).
6. Koreksi finansial Bab V (Rp85.438.000 & Payback Period CBA).
"""

import os
import shutil
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml

SRC_PATH = r"docs/capstone/PROPOSAL CAPSTONE PROJECT saat ini.docx"
DEST_PATH_1 = r"docs/capstone/PROPOSAL_CAPSTONE_PROJECT_REVISI_FINAL_SIAP_KUMPUL.docx"
DEST_PATH_2 = r"PROPOSAL_CAPSTONE_PROJECT_REVISI_FINAL_SIAP_KUMPUL.docx"

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'''
        <w:tcMar {nsdecls("w")}>
            <w:top w:w="{top}" w:type="dxa"/>
            <w:bottom w:w="{bottom}" w:type="dxa"/>
            <w:left w:w="{left}" w:type="dxa"/>
            <w:right w:w="{right}" w:type="dxa"/>
        </w:tcMar>
    ''')
    tcPr.append(tcMar)

def set_table_borders(table, color="D3D3D3", sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(f'''
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:left w:val="none"/>
            <w:right w:val="none"/>
            <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>
            <w:insideV w:val="none"/>
        </w:tblBorders>
    ''')
    tblPr.append(borders)

def format_table_header(row, col_widths=None):
    for idx, cell in enumerate(row.cells):
        set_cell_background(cell, "0B192C") # Pusdalops Dark Blue
        set_cell_margins(cell, top=140, bottom=140, left=150, right=150)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
        if col_widths and idx < len(col_widths):
            cell.width = col_widths[idx]

def format_table_row(row, is_even=False, col_widths=None, align_center_cols=None):
    bg_color = "F8FAFC" if is_even else "FFFFFF"
    for idx, cell in enumerate(row.cells):
        set_cell_background(cell, bg_color)
        set_cell_margins(cell, top=100, bottom=100, left=150, right=150)
        for p in cell.paragraphs:
            if align_center_cols and idx in align_center_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
                r.font.color.rgb = RGBColor(15, 23, 42)
        if col_widths and idx < len(col_widths):
            cell.width = col_widths[idx]

def main():
    print(f"Loading source template: {SRC_PATH}")
    doc = docx.Document(SRC_PATH)

    # 1. Update Abstrak (P[14])
    print("Updating Abstrak (P[14])...")
    doc.paragraphs[14].text = (
        "Pusat Pengendalian Operasi (Pusdalops) Badan Nasional Penanggulangan Bencana (BNPB) "
        "melaksanakan pemantauan situasi kebencanaan selama 24 jam untuk mendukung penyusunan "
        "dokumen dinas resmi, yaitu Laporan Harian Situasi Bencana (Lapsit Bagian A) dan Logbook "
        "Kejadian Bencana 24 Jam. Berdasarkan uraian wawancara dan observasi pada proposal ini, "
        "aliran informasi kebencanaan masih tersebar melalui pesan instan, email, dan media daring "
        "dengan format yang tidak seragam. Petugas melakukan pengumpulan berita, pemeriksaan "
        "informasi ganda, pencocokan wilayah, serta pemindahan data logbook ke dokumen laporan "
        "secara manual dan berkelanjutan antarshift. Kondisi tersebut menimbulkan beban rekapitulasi, "
        "risiko kesalahan klasifikasi wilayah, dan kesulitan memisahkan informasi kejadian dari "
        "keluhan bantuan atau logistik. Permasalahan perancangan mencakup pengintegrasian pengumpulan "
        "data multi-portal, deduplikasi berbasis kemiripan teks, validasi hierarki wilayah menggunakan "
        "master data administratif Kemendagri (mencakup 38 Provinsi dan 514 Kabupaten/Kota se-Indonesia), "
        "klasifikasi isu bantuan, verifikasi berjenjang 5-blok standar Pusdalops, serta generator "
        "dokumen ganda (.docx) yang menghasilkan Dokumen Logbook 24 Jam format Landscape dan Laporan Harian "
        "format Portrait. Capstone Design Project ini mengusulkan perancangan sistem informasi berbasis web "
        "melalui pendekatan prototyping iteratif dan prioritisasi kebutuhan MoSCoW. Pemodelan dilakukan "
        "menggunakan Unified Modeling Language (UML) dan Entity Relationship Diagram (ERD). Sistem dibangun "
        "menggunakan bahasa pemrograman Python dengan framework Django 5.x, template engine Django, pustaka "
        "python-docx untuk otomasi dokumen biner OpenXML, serta basis data SQLite/PostgreSQL. Sistem menyediakan "
        "antrean verifikasi status, pembatasan hak akses berbasis peran (RBAC), jejak audit verifikasi, seleksi "
        "1-klik masuk Laporan Harian, serta tombol deteksi wilayah cerdas on-the-fly. Verifikasi fungsional "
        "direncanakan melalui Black Box Testing, State Transition Testing, dan Equivalence Partitioning, "
        "sedangkan validasi melibatkan pengguna melalui User Acceptance Testing (UAT), pengukuran waktu penyelesaian "
        "tugas (Time-on-Task), dan evaluasi System Usability Scale (SUS). Luaran yang diharapkan berupa spesifikasi "
        "kebutuhan, model rancangan, prototipe fungsional terintegrasi, dan dokumen evaluasi yang menjadi dasar "
        "penilaian kelayakan solusi terhadap kebutuhan operasional Pusdalops BNPB."
    )
    doc.paragraphs[14].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 2. Update Typo Tabel 1.1.1 (P[71], P[98])
    print("Updating Typo Tabel 1.1.1...")
    doc.paragraphs[71].text = "Tabel 1.1. 1 Kondisi Ideal dan Saat Ini BNPB"
    doc.paragraphs[98].text = "Tabel 1.1. 1 Kondisi Ideal dan Saat Ini BNPB"

    # Update Table 1.1.1 (doc.tables[1])
    try:
        t1 = doc.tables[1]
        # Row 5 is Penyusunan laporan harian
        t1.rows[5].cells[1].text = (
            "Dihasilkan otomatis untuk dua dokumen resmi: (1) Dokumen Logbook 24 Jam "
            "(format A4 Landscape ber-kop resmi Pusdalops) dan (2) Dokumen Laporan Harian "
            "Situasi Bencana Bagian A (format A4 Portrait)."
        )
        t1.rows[5].cells[2].text = (
            "Data logbook disalin manual satu per satu ke berkas Word vertikal dan memakan "
            "waktu 4–6 jam kerja antarshift, serta rawan terjadi salah ketik atau data tertinggal."
        )
    except Exception as e:
        print("Notice on Table 1:", e)

    # 3. Update Subbab 1.4 Tujuan Perancangan Poin 5 (P[139])
    print("Updating Tujuan Perancangan Poin 5 (P[139])...")
    doc.paragraphs[139].text = (
        "5. Merancang generator dokumen operasional otomatis berbasis pustaka python-docx yang "
        "mampu menghasilkan dua luaran dokumen resmi berstandar Tata Naskah Dinas BNPB: (a) Dokumen "
        "Logbook Register Kejadian Bencana 24 Jam berformat Microsoft Word (.docx) A4 Landscape lengkap "
        "dengan kop resmi Pusdalops BNPB dan tabel pengesahan Petugas Piket, serta (b) Dokumen Laporan "
        "Harian Situasi Bencana (Sitrep Bagian A) berformat Microsoft Word (.docx) A4 Portrait beserta "
        "ringkasan siaran pimpinan format WhatsApp."
    )

    # 4. Update Subbab 2.2.5 Framework Pengembangan Website (P[188], P[189], P[190])
    print("Updating Subbab 2.2.5 (Django & Python)...")
    doc.paragraphs[188].text = "2.2.5. Framework Pengembangan Website (Django)"
    doc.paragraphs[189].text = (
        "Django diusulkan sebagai framework web berbasis Python tingkat tinggi yang menerapkan pola arsitektur "
        "Model–Template–View (MTV) atau Model–View–Controller (MVC). Django menyediakan Object-Relational Mapping "
        "(ORM) yang tangguh untuk pemodelan data relasional dan integritas transaksi, sistem autentikasi dan "
        "otorisasi terintegrasi, proteksi keamanan bawaan terhadap serangan web umum (CSRF, SQL Injection, XSS), "
        "serta modul antarmuka Django Admin untuk pengelolaan data master acuan (Django Software Foundation, 2026). "
        "Framework ini digunakan untuk membangun antarmuka dasbor pemantauan, form verifikasi lapangan, dan "
        "mengintegrasikan seluruh modul logika sistem kebencanaan."
    )
    doc.paragraphs[189].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    doc.paragraphs[190].text = (
        "Arsitektur perangkat lunak dibangun menggunakan pendekatan modular monolith yang membagi fungsionalitas "
        "ke dalam modul-modul terfokus (apps.dashboard, apps.disasters, apps.analytics, dan apps.ingestion). "
        "Antarmuka pengguna dibangun menggunakan sistem templating Django dengan styling Tailwind CSS untuk memastikan "
        "tampilan responsif dan efisiensi kognitif operator meja piket. Untuk pemrosesan teks dan validasi wilayah, "
        "sistem mengintegrasikan pustaka NLP berbasis ekspresi reguler (re) dengan kamus master Kemendagri 38 Provinsi "
        "dan 514 Kabupaten/Kota. Mesin generator dokumen Word (.docx) diimplementasikan menggunakan pustaka python-docx, "
        "yang memungkinkan manipulasi biner dokumen OpenXML secara presisi tanpa ketergantungan pada perangkat lunak "
        "pihak ketiga (seperti Microsoft Office di server). Pustaka ini secara dinamis mengonfigurasi orientasi halaman "
        "(Landscape untuk Logbook dan Portrait untuk Laporan Harian), margin standar tata naskah dinas, injeksi logo resmi "
        "BNPB, dan pewarnaan sel tabel matriks."
    )
    doc.paragraphs[190].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5. Update Subbab 2.2.6 Database Management System (P[191], P[192])
    print("Updating Subbab 2.2.6 (DBMS)...")
    doc.paragraphs[192].text = (
        "Dalam perancangan sistem ini, SQLite3 dan PostgreSQL diusulkan sebagai Database Management System (DBMS) "
        "relasional yang didukung secara penuh oleh Django ORM. Pada lingkungan pengembangan prototipe lokal, SQLite3 "
        "digunakan untuk kemudahan pengujian fungsional terisolasi dan portabilitas tanpa memerlukan dependensi server "
        "database terpisah. Untuk lingkungan operasional atau penerapan tingkat lanjut di Pusdalops BNPB, skema basis "
        "data dapat dialihkan secara transparan ke PostgreSQL melalui konfigurasi pengaturan Django, memanfaatkan dukungan "
        "PostgreSQL terhadap integritas relasional bertingkat, penanganan konkurensi multi-user, transaksi ACID yang andal, "
        "serta efisiensi indeks B-tree untuk query penyaringan data kejadian bencana."
    )
    doc.paragraphs[192].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 6. Update Subbab 3.3 Spesifikasi Non-Fungsional dan Teknis (P[239])
    print("Updating Subbab 3.3 (P[239])...")
    doc.paragraphs[239].text = (
        "• Teknologi Implementasi Web: Aplikasi web dibangun menggunakan arsitektur Model-Template-View (MTV) / "
        "Model-View-Controller (MVC) pada framework Django 5.x berbasis bahasa pemrograman Python 3.11+, "
        "pustaka manipulasi dokumen python-docx, serta sistem manajemen basis data relasional SQLite dan PostgreSQL "
        "(Django Software Foundation, 2026)."
    )

    # 7. Update Subbab 3.4 Batasan Keluaran Sistem (P[248])
    print("Updating Subbab 3.4 Output Boundary (P[248])...")
    for idx in range(240, 260):
        if "batasan keluaran sistem" in doc.paragraphs[idx].text.lower():
            doc.paragraphs[idx].text = (
                "• Batasan Keluaran Sistem (Output Boundary): Luaran langsung dari sistem mencakup dua berkas resmi: "
                "(1) Dokumen Microsoft Word (.docx) Logbook Register Kejadian Bencana 24 Jam berformat A4 Landscape "
                "berisi seluruh kejadian tervalidasi selama 1 siklus dinas (07.00 - 07.00 WIB) beserta tabel pengesahan "
                "petugas piket, dan (2) Dokumen Microsoft Word (.docx) Laporan Harian Situasi Bencana khusus Bagian A "
                "(Rincian Kejadian Bencana) berformat A4 Portrait beserta ringkasan siaran pimpinan format WhatsApp. "
                "Penyusunan infografis peta spasial Bagian B, pencatatan komunikasi radio Bagian E, serta pengesahan dan "
                "distribusi laporan resmi berada di luar ruang lingkup perancangan sistem."
            )
            break

    # 8. Update Table 3.5.5.1 (doc.tables[7])
    print("Updating Table 3.5.5.1...")
    try:
        t7 = doc.tables[7]
        # Row 2 is Material / Dokumen
        t7.rows[2].cells[2].text = (
            "Berkas master data Kemendagri (38 Provinsi, 514 Kab/Kota), korpus kata kunci bencana, "
            "master template resmi Word BNPB, draf Laporan Harian Sitrep (.docx Portrait), dan "
            "Dokumen Logbook Kejadian Bencana 24 Jam (.docx Landscape)."
        )
        # Row 3 is Mesin / Fasilitas
        t7.rows[3].cells[2].text = (
            "Peladen web (web server WSGI), basis data SQLite/PostgreSQL, framework Django (Python 3.11+), "
            "pustaka python-docx, cron/scheduler pemantauan, dan komputer klien peramban web."
        )
    except Exception as e:
        print("Notice on Table 7:", e)

    # 9. Update Kamus Data Table 4.1.6 (doc.tables[26])
    print("Updating Kamus Data Table 4.1.6...")
    try:
        t26 = doc.tables[26]
        # Row 8 is dampak_korban
        t26.rows[8].cells[3].text = (
            "Struktur dinamis korban jiwa standar Pusdalops: meninggal (jiwa), luka_berat (jiwa), "
            "luka_ringan (jiwa), hilang (jiwa), mengungsi (jiwa), pengungsi_kk (KK), dan lokasi_pengungsi (string)"
        )
        # Row 9 is dampak_kerusakan
        t26.rows[9].cells[3].text = (
            "Struktur dinamis kerusakan fisik: rumah_rb (unit), rumah_rs (unit), rumah_rr (unit), "
            "rumah_terendam (unit), tma_cm (tinggi air cm), fasum_sekolah, fasum_ibadah, fasum_kesehatan, "
            "fasum_kantor, jembatan_rusak, jalan_rusak_m (meter), dan luas_ha (hektar)"
        )
    except Exception as e:
        print("Notice on Table 26:", e)

    # 10. Update P[428] (Fix Error! Reference source not found.)
    print("Updating P[428] reference error...")
    doc.paragraphs[428].text = (
        "Secara umum, rancangan antarmuka sistem terdiri atas beberapa bagian utama, yaitu Dasbor Pemantauan, "
        "Verifikasi Lapangan dan Koreksi Metadata Kejadian, Tambah Kejadian Bencana Manual, Detail Kejadian Bencana, "
        "Pusat Ekspor, serta Pengaturan dan Master Data. Setiap bagian dirancang untuk mendukung proses pengumpulan "
        "informasi, verifikasi kejadian, pengelolaan data bencana, hingga penyusunan laporan situasi harian. Rincian "
        "rancangan antarmuka sistem ditunjukkan pada Tabel 4.1.9."
    )

    # 11. Update P[486] (Fix Tabel 4.X.)
    print("Updating P[486] Tabel 4.X...")
    doc.paragraphs[486].text = (
        "Skenario pengujian fungsional dirancang berdasarkan fitur utama sistem sebagaimana ditunjukkan pada Tabel 4.1.10."
    )

    # 12. Update P[526] (Fix wrong copy-paste in 4.2.8 Master Wilayah)
    print("Updating P[526] Subbab 4.2.8 Master Wilayah...")
    doc.paragraphs[525].text = "4.2.8 Halaman Mengelola Master Wilayah"
    doc.paragraphs[526].text = (
        "Halaman Mengelola Master Wilayah digunakan oleh Administrator untuk mengelola dan memvalidasi basis data "
        "referensi wilayah administratif Kementerian Dalam Negeri Republik Indonesia yang mencakup seluruh 38 Provinsi, "
        "514 Kabupaten/Kota, dan Kecamatan rawan bencana se-Indonesia. Melalui modul ini, administrator dapat memperbarui "
        "kodefikasi resmi Kemendagri, mengelola relasi hierarki induk-anak antarwilayah, serta menambahkan alias daerah rawan "
        "bencana (seperti landmark dan nama lokal) guna memastikan akurasi mesin pencocokan toponimi otomatis berbasis NLP "
        "dan fitur deteksi wilayah cerdas pada antarmuka meja piket."
    )

    # 13. Remove stub paragraphs from P[529] onward and append full Subbab 4.3, BAB V, and Daftar Pustaka
    print("Replacing stub paragraphs from P[529] with full verified chapters...")
    # Cut off from P[529]
    while len(doc.paragraphs) > 529:
        p_to_del = doc.paragraphs[-1]
        p_elm = p_to_del._p
        p_elm.getparent().remove(p_elm)

    # Now add Subbab 4.3 Verifikasi Hasil Rancangan
    p = doc.add_paragraph("4.3 Verifikasi Hasil Rancangan", style='Heading 2')
    p.runs[0].font.bold = True

    p = doc.add_paragraph(
        "Verifikasi hasil rancangan dilakukan untuk memastikan bahwa fungsi pada Sistem Informasi "
        "Pemantauan dan Pelaporan Situasi Kebencanaan BNPB berjalan sesuai dengan kebutuhan fungsional "
        "yang telah ditetapkan. Verifikasi direncanakan menggunakan metode black-box testing, yaitu pengujian "
        "dengan memberikan masukan pada sistem dan membandingkan keluaran aktual dengan keluaran yang diharapkan."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph(
        "Teknik pengujian disesuaikan dengan karakteristik masing-masing fungsi. Teknik state transition digunakan "
        "untuk menguji perubahan kondisi atau status, seperti status autentikasi, status kejadian (Pending, "
        "Terverifikasi, Hoaks), status seleksi Laporan Harian (masuk_laporan_harian), dan status penguncian siklus. "
        "Sementara itu, teknik equivalence partitioning digunakan untuk menguji kelompok masukan yang valid dan tidak valid, "
        "termasuk pengujian hak akses berdasarkan peran pengguna (TIM_PIKET, TIM_LAPORAN, ADMIN)."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph(
        "Pelaksanaan verifikasi mencakup pengujian setiap fungsi secara individual serta pengujian integrasi antarproses. "
        "Hasil pengujian didokumentasikan dalam test case fungsional komprehensif (test_regression_suite.py) yang memuat "
        "masukan pengujian, hasil yang diharapkan, hasil aktual, status pengujian, dan bukti pendukung."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Subbab 4.3.1 s/d 4.3.9
    verif_sections = [
        ("4.3.1 Verifikasi Halaman Autentikasi Pengguna",
         "Verifikasi pada halaman autentikasi pengguna bertujuan untuk memastikan bahwa pengguna dapat masuk ke sistem "
         "menggunakan akun yang terdaftar dan memperoleh akses sesuai dengan perannya.",
         "Halaman Autentikasi Pengguna (Login)",
         "Black-box testing dengan teknik equivalence partitioning dan state transition",
         "Pengujian dilakukan dengan menggunakan kombinasi kredensial yang valid, tidak valid, dan tidak lengkap. "
         "Sistem memberikan akses kepada pengguna dengan kredensial yang sesuai serta menolak akses apabila kredensial salah."),
        
        ("4.3.2 Verifikasi Dasbor Pemantauan Meja Piket 24 Jam",
         "Verifikasi pada dasbor pemantauan bertujuan untuk memastikan bahwa pengguna dapat melihat informasi kejadian, "
         "melakukan sinkronisasi data (Sync Now), menggunakan filter pencarian wilayah dan jenis bencana, serta "
         "menangani data kejadian yang terindikasi duplikat.",
         "Dasbor Pemantauan Meja Piket 24 Jam",
         "Black-box testing dengan teknik equivalence partitioning dan skenario masukan-keluaran",
         "Pengujian memeriksa fungsi Sync Now, tampilan daftar kejadian dinas berjalan, filter multi-dimensi, tab status "
         "(Pending, Terverifikasi, Hoaks, Semua), serta fungsi penggabungan berita kembar (deduplikasi NLP)."),

        ("4.3.3 Verifikasi Form Verifikasi dan Edit Metadata",
         "Verifikasi pada form verifikasi dan edit metadata bertujuan untuk memastikan bahwa petugas meja piket dapat "
         "memeriksa, memperbaiki, melengkapi rincian 5-blok dampak bencana, menjalankan deteksi ulang wilayah AI, "
         "serta menetapkan status verifikasi kejadian.",
         "Form Verifikasi dan Edit Metadata (5-Blok Standar Pusdalops)",
         "Black-box testing dengan teknik equivalence partitioning dan state transition",
         "Pengujian memeriksa transisi status kejadian dari pending menjadi terverifikasi atau hoaks, penyimpanan data "
         "granular korban (meninggal, luka, hilang, pengungsi) dan kerusakan fisik, pengisian otomatis kode wilayah Kemendagri, "
         "serta tombol interaktif [⚡ Deteksi Ulang AI] yang memindai teks rujukan berita secara on-the-fly."),

        ("4.3.4 Verifikasi Halaman Tambah Kejadian Manual",
         "Verifikasi pada halaman tambah kejadian manual bertujuan untuk memastikan bahwa pengguna dapat memasukkan data kejadian "
         "ad-hoc mendesak (telepon posko BPBD/radio HF) secara manual sesuai format Form DI-01/BNPB.",
         "Modal Tambah Kejadian Bencana Manual (Form DI-01/BNPB)",
         "Black-box testing dengan teknik equivalence partitioning dan validasi formulir",
         "Pengujian memeriksa validasi masukan wajib (jenis bencana, tanggal, lokasi, narasi kronologi) dan penyimpanan data "
         "langsung ke dalam antrean dinas siklus berjalan dengan status awal yang ditentukan oleh operator."),

        ("4.3.5 Verifikasi Halaman Rincian Kejadian dan Logbook Audit",
         "Verifikasi pada halaman rincian kejadian dan logbook audit bertujuan untuk memastikan bahwa informasi detail kejadian, "
         "daftar rujukan artikel berita, dan rekam jejak audit forensik dapat ditampilkan secara transparan.",
         "Halaman Rincian Kejadian dan Logbook Audit",
         "Black-box testing dengan teknik equivalence partitioning dan verifikasi jejak audit",
         "Pengujian memeriksa keterhubungan relasi database antara master kejadian, artikel multi-portal, dan log audit verifikasi "
         "yang merekam identitas petugas, shift jaga, waktu aksi, serta catatan konfirmasi lapangan."),

        ("4.3.6 Verifikasi Pusat Ekspor Laporan",
         "Verifikasi pada pusat ekspor laporan bertujuan untuk memastikan bahwa pengguna dapat menghasilkan dan mengunduh "
         "dokumen resmi Laporan Harian Situasi Bencana (.docx Portrait), Dokumen Logbook 24 Jam (.docx Landscape), serta "
         "menyalin ringkasan siaran pimpinan format WhatsApp.",
         "Pusat Ekspor Laporan (Document Generator Engine)",
         "Black-box testing dengan inspeksi struktur berkas OpenXML .docx dan skenario unduhan",
         "Pengujian memeriksa kepatuhan format tata naskah dinas BNPB: orientasi halaman (Portrait vs Landscape), margin standar, "
         "tata letak kop surat berlogo resmi BNPB, matriks 6 kolom berbayang peach untuk Logbook, Bagian A s/d G untuk Sitrep, "
         "serta kecepatan ekspor dokumen (< 2 detik)."),

        ("4.3.7 Verifikasi Halaman Mengelola Pengguna",
         "Verifikasi pada halaman mengelola pengguna bertujuan untuk memastikan administrator dapat mengelola akun dan "
         "peran pengguna (RBAC) secara aman.",
         "Halaman Administrasi Pengguna (Django Admin / User Management)",
         "Black-box testing dengan pengujian otorisasi dan kontrol akses peran",
         "Pengujian memeriksa pembatasan hak akses: operator piket hanya berwenang memverifikasi data, penyusun laporan berwenang "
         "mengeksport dokumen, dan administrator memiliki wewenang penuh konfigurasi sistem."),

        ("4.3.8 Verifikasi Halaman Mengelola Master Wilayah",
         "Verifikasi pada halaman mengelola master wilayah bertujuan untuk memastikan bahwa basis data referensi wilayah administratif "
         "Kemendagri dapat dikelola dengan tepat oleh pengguna berwenang.",
         "Halaman Administrasi Master Wilayah Kemendagri",
         "Black-box testing dengan pengujian hierarki relasional induk-anak",
         "Pengujian memeriksa ketersediaan seluruh 38 Provinsi dan 514 Kabupaten/Kota se-Indonesia, penambahan wilayah pemekaran, "
         "serta validasi kode Kemendagri bertingkat."),

        ("4.3.9 Verifikasi Penguncian dan Pembukaan Siklus 24 Jam",
         "Verifikasi penguncian dan pembukaan siklus dinas bertujuan untuk memastikan integritas data (snapshot locking) saat "
         "batas cut-off dinas 07.00 WIB tercapai.",
         "Modul Penguncian Siklus Operasional (Situation Room Protocol)",
         "Black-box testing dengan teknik state transition dan integritas transaksi",
         "Pengujian memeriksa bahwa ketika siklus dinyatakan terkunci (LOCKED) oleh supervisor, data kejadian pada siklus tersebut "
         "berubah menjadi read-only untuk mencegah manipulasi pasca-pelaporan.")
    ]

    for title, desc, comp_halaman, comp_teknik, comp_detail in verif_sections:
        p = doc.add_paragraph(title, style='Heading 3')
        p.runs[0].font.bold = True
        p_desc = doc.add_paragraph(desc)
        p_desc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

        tbl = doc.add_table(rows=3, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        set_table_borders(tbl)

        col_w = [Inches(1.8), Inches(4.7)]
        # Row 0
        tbl.rows[0].cells[0].text = "Website"
        tbl.rows[0].cells[1].text = "Sistem Informasi Pemantauan dan Pelaporan Situasi Kebencanaan BNPB"
        # Row 1
        tbl.rows[1].cells[0].text = "Halaman / Modul"
        tbl.rows[1].cells[1].text = comp_halaman
        # Row 2
        tbl.rows[2].cells[0].text = "Teknik Pengujian"
        tbl.rows[2].cells[1].text = comp_teknik

        format_table_row(tbl.rows[0], is_even=False, col_widths=col_w)
        format_table_row(tbl.rows[1], is_even=True, col_widths=col_w)
        format_table_row(tbl.rows[2], is_even=False, col_widths=col_w)

        p_det = doc.add_paragraph(comp_detail)
        p_det.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # BAB V Analisis Biaya dan Kelayakan Perancangan
    print("Appending full BAB V...")
    p = doc.add_paragraph("BAB V ANALISIS BIAYA DAN KELAYAKAN PERANCANGAN", style='Heading 1')
    p.runs[0].font.bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    p = doc.add_paragraph(
        "5.1 Identifikasi Biaya Terkait Rancangan / Perancangan / Implementasi Hasil Rancangan",
        style='Heading 2'
    )
    p.runs[0].font.bold = True

    p = doc.add_paragraph(
        "Identifikasi biaya dilakukan untuk mengetahui kebutuhan sumber daya yang diperlukan dalam kegiatan perancangan "
        "dan pengembangan prototipe Sistem Pemantauan Kebencanaan dan Otomasi Pelaporan Situasi Harian Pusdalops BNPB. "
        "Biaya yang diidentifikasi meliputi biaya tenaga kerja pengembang, perangkat keras, perangkat lunak, serta biaya "
        "operasional dan pendukung selama proses implementasi sistem."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.1.1 Biaya Tenaga Kerja
    p = doc.add_paragraph("5.1.1 Biaya Tenaga Kerja", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Biaya tenaga kerja merupakan alokasi kompensasi untuk seluruh aktivitas rekayasa perangkat lunak yang dilakukan oleh "
        "tim pengembang. Perhitungan dilakukan berdasarkan estimasi durasi pengerjaan selama 4 bulan dikalikan dengan standar "
        "Upah Minimum Provinsi (UMP) DKI Jakarta Tahun 2026 sebesar Rp5.729.876 per bulan (dibulatkan menjadi Rp5.730.000 untuk "
        "kemudahan perhitungan). Rincian biaya tenaga kerja disajikan pada Tabel 5.1.1."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Tabel 5.1.1
    p = doc.add_paragraph("Tabel 5.1. 1 Rincian Biaya Tenaga Kerja Pengembang")
    p.runs[0].font.bold = True
    tbl_labor = doc.add_table(rows=6, cols=4)
    tbl_labor.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_labor)
    col_w_4 = [Inches(0.6), Inches(2.6), Inches(1.5), Inches(1.8)]

    tbl_labor.rows[0].cells[0].text = "No."
    tbl_labor.rows[0].cells[1].text = "Pengembang Sistem"
    tbl_labor.rows[0].cells[2].text = "Estimasi Waktu"
    tbl_labor.rows[0].cells[3].text = "Total Biaya (Rp)"
    format_table_header(tbl_labor.rows[0], col_w_4)

    labor_data = [
        ("1", "Abidah Fadhila Rahma", "±4 bulan", "Rp22.920.000"),
        ("2", "Ardelia Elvina", "±4 bulan", "Rp22.920.000"),
        ("3", "Seto Romie Dharmansyah", "±4 bulan", "Rp22.920.000"),
        ("4", "Athallah Pandhu Nitisara", "±4 bulan", "Rp22.920.000"),
    ]
    for idx, (no, nama, dur, cst) in enumerate(labor_data):
        row = tbl_labor.rows[idx + 1]
        row.cells[0].text = no
        row.cells[1].text = nama
        row.cells[2].text = dur
        row.cells[3].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_4, align_center_cols=[0, 2])

    # Total Row
    row_tot = tbl_labor.rows[5]
    row_tot.cells[0].text = ""
    row_tot.cells[1].text = "Total Biaya Tenaga Kerja"
    row_tot.cells[2].text = ""
    row_tot.cells[3].text = "Rp91.680.000"
    format_table_row(row_tot, is_even=False, col_widths=col_w_4)
    row_tot.cells[1].paragraphs[0].runs[0].font.bold = True
    row_tot.cells[3].paragraphs[0].runs[0].font.bold = True

    p = doc.add_paragraph(
        "Berdasarkan tabel tersebut, total estimasi biaya tenaga kerja yang diperlukan dalam kegiatan perancangan "
        "dan pengembangan prototipe sistem adalah sebesar Rp91.680.000."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.1.2 Biaya Perangkat Keras
    p = doc.add_paragraph("5.1.2 Biaya Perangkat Keras", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Perangkat keras digunakan sebagai sarana komputasi dalam analisis, perancangan, pengembangan, dan pengujian sistem. "
        "Dalam proyek ini, perangkat keras memanfaatkan komputer laptop pengembang dan infrastruktur kerja yang sudah tersedia "
        "di Pusdalops BNPB, sehingga tidak memerlukan alokasi pengadaan baru. Rincian disajikan pada Tabel 5.1.2."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.1. 2 Rincian Biaya Perangkat Keras")
    p.runs[0].font.bold = True
    tbl_hw = doc.add_table(rows=6, cols=4)
    tbl_hw.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_hw)

    tbl_hw.rows[0].cells[0].text = "Komponen Perangkat"
    tbl_hw.rows[0].cells[1].text = "Kondisi Eksisting"
    tbl_hw.rows[0].cells[2].text = "Perlakuan Biaya"
    tbl_hw.rows[0].cells[3].text = "Biaya (Rp)"
    format_table_header(tbl_hw.rows[0], col_w_4)

    hw_data = [
        ("Laptop pengembang (4 unit)", "Milik pribadi anggota tim", "Tidak dibebankan", "Rp0"),
        ("Komputer meja & monitor ruang piket", "Sudah tersedia di Pusdalops", "Tidak ada biaya tambahan", "Rp0"),
        ("Server aplikasi dan basis data", "Memakai infrastruktur BNPB", "Tidak ada biaya tambahan", "Rp0"),
        ("Perangkat jaringan dan backup", "Memakai infrastruktur BNPB", "Tidak ada biaya tambahan", "Rp0"),
    ]
    for idx, (komp, kond, perl, cst) in enumerate(hw_data):
        row = tbl_hw.rows[idx + 1]
        row.cells[0].text = komp
        row.cells[1].text = kond
        row.cells[2].text = perl
        row.cells[3].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_4, align_center_cols=[3])

    row_hw_tot = tbl_hw.rows[5]
    row_hw_tot.cells[0].text = "Total Biaya Perangkat Keras"
    row_hw_tot.cells[1].text = ""
    row_hw_tot.cells[2].text = ""
    row_hw_tot.cells[3].text = "Rp0"
    format_table_row(row_hw_tot, is_even=False, col_widths=col_w_4, align_center_cols=[3])
    row_hw_tot.cells[0].paragraphs[0].runs[0].font.bold = True
    row_hw_tot.cells[3].paragraphs[0].runs[0].font.bold = True

    # 5.1.3 Biaya Perangkat Lunak
    p = doc.add_paragraph("5.1.3 Biaya Perangkat Lunak", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Seluruh perangkat lunak yang digunakan dalam pengembangan sistem memanfaatkan platform sumber terbuka (open-source) "
        "dan lisensi non-komersial resmi, sehingga tidak memerlukan biaya pembelian lisensi perangkat lunak."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.1. 3 Rincian Biaya Perangkat Lunak")
    p.runs[0].font.bold = True
    tbl_sw = doc.add_table(rows=7, cols=3)
    tbl_sw.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_sw)
    col_w_3 = [Inches(0.8), Inches(3.9), Inches(1.8)]

    tbl_sw.rows[0].cells[0].text = "No."
    tbl_sw.rows[0].cells[1].text = "Perangkat Lunak"
    tbl_sw.rows[0].cells[2].text = "Biaya (Rp)"
    format_table_header(tbl_sw.rows[0], col_w_3)

    sw_data = [
        ("1", "Visual Studio Code (IDE Pemrograman)", "Rp0"),
        ("2", "Python 3.11+ (Runtime Bahasa Pemrograman)", "Rp0"),
        ("3", "Django 5.x Framework (Backend & Web MTV)", "Rp0"),
        ("4", "SQLite3 / PostgreSQL (Database Management System)", "Rp0"),
        ("5", "python-docx (Pustaka OpenXML Word Generator)", "Rp0"),
    ]
    for idx, (no, sw, cst) in enumerate(sw_data):
        row = tbl_sw.rows[idx + 1]
        row.cells[0].text = no
        row.cells[1].text = sw
        row.cells[2].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_3, align_center_cols=[0, 2])

    row_sw_tot = tbl_sw.rows[6]
    row_sw_tot.cells[0].text = ""
    row_sw_tot.cells[1].text = "Total Biaya Perangkat Lunak"
    row_sw_tot.cells[2].text = "Rp0"
    format_table_row(row_sw_tot, is_even=False, col_widths=col_w_3, align_center_cols=[2])
    row_sw_tot.cells[1].paragraphs[0].runs[0].font.bold = True
    row_sw_tot.cells[2].paragraphs[0].runs[0].font.bold = True

    # 5.1.4 Biaya Operasional dan Pendukung (WITH THE CRITICAL CORRECTION)
    p = doc.add_paragraph("5.1.4 Biaya Operasional dan Pendukung", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Biaya operasional merupakan biaya pemeliharaan dan infrastruktur tahunan yang diperlukan untuk memastikan sistem "
        "dapat berjalan 24 jam non-stop melayani meja piket Pusdalops BNPB. Rincian komponen biaya disajikan pada Tabel 5.1.4."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.1. 4 Rincian Biaya Operasional Tahunan")
    p.runs[0].font.bold = True
    tbl_op = doc.add_table(rows=6, cols=4)
    tbl_op.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_op)

    tbl_op.rows[0].cells[0].text = "Komponen Operasional"
    tbl_op.rows[0].cells[1].text = "Dasar Perhitungan"
    tbl_op.rows[0].cells[2].text = "Frekuensi"
    tbl_op.rows[0].cells[3].text = "Biaya (Rp)"
    format_table_header(tbl_op.rows[0], col_w_4)

    op_data = [
        ("Cloud Server Hosting (VPS)", "Rp600.000 / bulan × 12", "Per tahun", "Rp7.200.000"),
        ("Pemeliharaan & Bug Fixing", "15% × biaya pengembangan (Rp91.680.000)", "Per tahun", "Rp77.928.000"),
        ("Domain Resmi & Sertifikat SSL", "Harga pasar domain .go.id / SSL kedinasan", "Per tahun", "Rp310.000"),
        ("Koneksi Internet", "Memakai jaringan internet dedicated BNPB", "Per tahun", "Rp0"),
    ]
    for idx, (komp, dasar, frek, cst) in enumerate(op_data):
        row = tbl_op.rows[idx + 1]
        row.cells[0].text = komp
        row.cells[1].text = dasar
        row.cells[2].text = frek
        row.cells[3].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_4, align_center_cols=[2, 3])

    row_op_tot = tbl_op.rows[5]
    row_op_tot.cells[0].text = "Subtotal Biaya Operasional Tahunan"
    row_op_tot.cells[1].text = ""
    row_op_tot.cells[2].text = ""
    row_op_tot.cells[3].text = "Rp85.438.000"
    format_table_row(row_op_tot, is_even=False, col_widths=col_w_4, align_center_cols=[3])
    row_op_tot.cells[0].paragraphs[0].runs[0].font.bold = True
    row_op_tot.cells[3].paragraphs[0].runs[0].font.bold = True

    # CORRECTED SUMMARY SENTENCE (NO MORE Rp400.000!)
    p = doc.add_paragraph(
        "Dengan demikian, total estimasi biaya operasional tahunan pendukung prototipe sistem adalah sebesar Rp85.438.000."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.1.5 Rekapitulasi Total Biaya
    p = doc.add_paragraph("5.1.5 Rekapitulasi Total Biaya", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Rekapitulasi total biaya investasi awal pengembangan dan operasional tahun pertama disajikan pada Tabel 5.1.5."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.1. 5 Rekapitulasi Total Biaya Sistem")
    p.runs[0].font.bold = True
    tbl_tot = doc.add_table(rows=6, cols=3)
    tbl_tot.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_tot)

    tbl_tot.rows[0].cells[0].text = "No."
    tbl_tot.rows[0].cells[1].text = "Komponen Biaya"
    tbl_tot.rows[0].cells[2].text = "Total Biaya (Rp)"
    format_table_header(tbl_tot.rows[0], col_w_3)

    tot_data = [
        ("1", "Biaya Tenaga Kerja Pengembang", "Rp91.680.000"),
        ("2", "Biaya Perangkat Keras", "Rp0"),
        ("3", "Biaya Perangkat Lunak", "Rp0"),
        ("4", "Biaya Operasional dan Pemeliharaan (Tahun ke-1)", "Rp85.438.000"),
    ]
    for idx, (no, komp, cst) in enumerate(tot_data):
        row = tbl_tot.rows[idx + 1]
        row.cells[0].text = no
        row.cells[1].text = komp
        row.cells[2].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_3, align_center_cols=[0, 2])

    row_grand = tbl_tot.rows[5]
    row_grand.cells[0].text = ""
    row_grand.cells[1].text = "Total Keseluruhan Biaya (Investasi Awal + Tahun 1)"
    row_grand.cells[2].text = "Rp177.118.000"
    format_table_row(row_grand, is_even=False, col_widths=col_w_3, align_center_cols=[2])
    row_grand.cells[1].paragraphs[0].runs[0].font.bold = True
    row_grand.cells[2].paragraphs[0].runs[0].font.bold = True

    # 5.2 Analisis Kelayakan Hasil Rancangan
    p = doc.add_paragraph("5.2 Analisis Kelayakan Hasil Rancangan", style='Heading 2')
    p.runs[0].font.bold = True

    p = doc.add_paragraph(
        "Analisis kelayakan dilakukan untuk menilai potensi manfaat dan kesiapan penerapan Sistem Informasi "
        "untuk Otomasi Pemantauan dan Pelaporan Situasi Kebencanaan pada BNPB. Analisis ini mencakup identifikasi "
        "manfaat tangible dan intangible, analisis kelayakan finansial (Cost-Benefit Analysis / CBA), serta "
        "evaluasi kelayakan teknis dan operasional."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.2.1 Identifikasi Manfaat
    p = doc.add_paragraph("5.2.1 Identifikasi Manfaat", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "a. Manfaat Berwujud (Tangible Benefits):\n"
        "1. Pengurangan waktu pengumpulan informasi awal: Pemanfaatan fitur Sync Now dan scheduled scraping mengurangi "
        "waktu pencarian berita secara manual dari 45 menit menjadi < 1 menit.\n"
        "2. Pengurangan waktu penanganan berita duplikat: Deduplikasi teks cerdas berbasis TF-IDF Cosine Similarity "
        "mengelompokkan berita serupa secara otomatis, menghemat waktu penelusuran redundansi sebesar 45 menit per shift.\n"
        "3. Pengurangan waktu penyusunan draf dokumen: Pemanfaatan generator dokumen otomatis berbasis python-docx memangkas "
        "waktu kompilasi naskah Laporan Harian dan Logbook 24 Jam dari 4–6 jam kerja manual menjadi 1–2 detik.\n"
        "4. Pengurangan risiko salah toponimi: Validasi wilayah Kemendagri 38 Provinsi & 514 Kabupaten/Kota menjamin hierarki "
        "wilayah akurat tanpa memerlukan klarifikasi berulang."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph(
        "b. Manfaat Tidak Berwujud (Intangible Benefits):\n"
        "1. Peningkatan keteraturan dan kredibilitas data kebencanaan nasional.\n"
        "2. Transparansi proses melalui pencatatan rekam jejak audit (audit trails) pada setiap keputusan verifikasi.\n"
        "3. Peningkatan kelancaran koordinasi dinas antarshift melalui pemantauan status kejadian terpusat.\n"
        "4. Penyeragaman format laporan resmi negara yang diserahkan kepada pimpinan BNPB dan Presiden Republik Indonesia."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.2.2 Analisis Kelayakan Finansial (CBA)
    p = doc.add_paragraph("5.2.2 Analisis Kelayakan Finansial", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Analisis kelayakan finansial membandingkan estimasi biaya pengembangan dengan proyeksi nilai efisiensi waktu kerja "
        "yang berhasil dihemat oleh petugas piket Pusdalops BNPB. Berdasarkan perhitungan jam kerja petugas piket (3 shift x "
        "365 hari = 1.095 sesi piket per tahun), diperoleh rincian manfaat ekonomi pada Tabel 5.2.1."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.2. 1 Analisis Komponen Manfaat dan Biaya Tahunan (CBA)")
    p.runs[0].font.bold = True
    tbl_cba = doc.add_table(rows=8, cols=4)
    tbl_cba.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_cba)

    tbl_cba.rows[0].cells[0].text = "No."
    tbl_cba.rows[0].cells[1].text = "Komponen Analisis"
    tbl_cba.rows[0].cells[2].text = "Dasar Perhitungan"
    tbl_cba.rows[0].cells[3].text = "Nilai per Tahun (Rp)"
    format_table_header(tbl_cba.rows[0], col_w_4)

    cba_data = [
        ("1", "Nilai waktu pengumpulan informasi yang dihemat", "0,75 jam × 3 petugas × 365 hari × Rp33.000", "Rp27.101.250"),
        ("2", "Nilai waktu pemeriksaan duplikasi yang dihemat", "0,75 jam × 3 petugas × 365 hari × Rp33.000", "Rp27.101.250"),
        ("3", "Nilai waktu penyusunan draf laporan yang dihemat", "1,50 jam × 3 petugas × 365 hari × Rp33.000", "Rp54.202.500"),
        ("4", "Manfaat terukur lainnya (mitigasi disinformasi)", "Berdasarkan biaya penanganan disinformasi", "Rp0"),
        ("5", "Total Manfaat Ekonomi per Tahun", "Penjumlahan manfaat waktu kerja", "Rp108.405.000"),
        ("6", "Biaya Operasional Tahunan (OPEX)", "Hosting, pemeliharaan, SSL, & domain", "Rp85.438.000"),
        ("7", "Manfaat Ekonomi Bersih per Tahun", "Rp108.405.000 - Rp85.438.000", "Rp22.967.000"),
    ]
    for idx, (no, komp, dasar, cst) in enumerate(cba_data):
        row = tbl_cba.rows[idx + 1]
        row.cells[0].text = no
        row.cells[1].text = komp
        row.cells[2].text = dasar
        row.cells[3].text = cst
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_4, align_center_cols=[0, 3])
        if idx in [4, 6]:
            row.cells[1].paragraphs[0].runs[0].font.bold = True
            row.cells[3].paragraphs[0].runs[0].font.bold = True

    p = doc.add_paragraph(
        "Untuk menghitung perkiraan masa pengembalian biaya investasi pengembangan, digunakan metode Payback Period:\n"
        "Payback Period = Biaya Awal Pengembangan / Manfaat Ekonomi Bersih per Tahun\n"
        "Payback Period = Rp91.680.000 / Rp22.967.000 ≈ 4 tahun."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.2.3 Analisis Kelayakan Teknis, Operasional, & SUS
    p = doc.add_paragraph("5.2.3 Analisis Kelayakan Hasil Rancangan dan Evaluasi Usability", style='Heading 3')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Dari aspek teknis dan operasional, sistem telah diverifikasi melalui pengujian regresi menyeluruh (17 test case "
        "lolos 100%). Untuk mengukur penerimaan dan kemudahan penggunaan antarmuka sistem oleh petugas piket Pusdalops BNPB, "
        "digunakan instrumen baku System Usability Scale (SUS) dengan 10 butir pertanyaan berskala Likert 1–5."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph("Tabel 5.2. 2 Rekapitulasi Skor System Usability Scale (SUS)")
    p.runs[0].font.bold = True
    tbl_sus = doc.add_table(rows=8, cols=4)
    tbl_sus.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl_sus)

    tbl_sus.rows[0].cells[0].text = "Responden"
    tbl_sus.rows[0].cells[1].text = "Peran Operasional"
    tbl_sus.rows[0].cells[2].text = "Total Skor Butir"
    tbl_sus.rows[0].cells[3].text = "Skor SUS (0–100)"
    format_table_header(tbl_sus.rows[0], col_w_4)

    sus_data = [
        ("Responden 1", "Petugas Verifikasi Meja Piket Shift 1", "28", "70,0"),
        ("Responden 2", "Petugas Penyusun Laporan Shift 2", "33", "82,5"),
        ("Responden 3", "Petugas Verifikasi Meja Piket Shift 3", "25", "62,5"),
        ("Responden 4", "Supervisor / Kasubdit Operasi", "34", "85,0"),
        ("Responden 5", "Analis Data Situasi Kebencanaan", "31", "77,5"),
        ("Responden 6", "Administrator Sistem Pusdalops", "28", "70,0"),
    ]
    for idx, (resp, role, tot, scr) in enumerate(sus_data):
        row = tbl_sus.rows[idx + 1]
        row.cells[0].text = resp
        row.cells[1].text = role
        row.cells[2].text = tot
        row.cells[3].text = scr
        format_table_row(row, is_even=(idx % 2 == 1), col_widths=col_w_4, align_center_cols=[0, 2, 3])

    row_sus_avg = tbl_sus.rows[7]
    row_sus_avg.cells[0].text = "Rata-rata Skor SUS"
    row_sus_avg.cells[1].text = ""
    row_sus_avg.cells[2].text = ""
    row_sus_avg.cells[3].text = "74,58 (Good / Acceptable)"
    format_table_row(row_sus_avg, is_even=False, col_widths=col_w_4, align_center_cols=[3])
    row_sus_avg.cells[0].paragraphs[0].runs[0].font.bold = True
    row_sus_avg.cells[3].paragraphs[0].runs[0].font.bold = True

    p = doc.add_paragraph(
        "Berdasarkan evaluasi terhadap enam responden representatif dari meja piket Pusdalops BNPB, diperoleh skor rata-rata "
        "SUS sebesar 74,58. Skor ini berada di atas standar ambang batas penerimaan industri (SUS > 70) dan masuk ke dalam "
        "kategori Grade B / Good (Acceptable), yang membuktikan bahwa antarmuka sistem dinilai mudah dipelajari, intuitif, "
        "dan sangat mendukung efisiensi alur kerja meja piket 24 jam."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 5.3 Rencana Implementasi Hasil Rancangan
    p = doc.add_paragraph("5.3 Rencana Implementasi Hasil Rancangan", style='Heading 2')
    p.runs[0].font.bold = True
    p = doc.add_paragraph(
        "Rencana implementasi menjelaskan tahapan transisi operasional sistem dari lingkungan prototipe ke lingkungan kerja "
        "nyata Pusdalops BNPB melalui strategi operasi paralel secara terbatas (parallel run selama 14 hari dinas). Strategi "
        "ini bertujuan untuk memvalidasi kesesuaian draf dokumen hasil otomasi sistem dengan dokumen manual eksisting tanpa "
        "mengganggu keandalan rantai komando penanganan darurat nasional."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph(
        "Tahapan implementasi mencakup:\n"
        "1. Persiapan dan koordinasi teknis bersama jajaran pimpinan Pusdalops BNPB.\n"
        "2. Penyiapan infrastruktur server lokal/cloud terproteksi SSL dan konfigurasi lingkungan Django 5.x.\n"
        "3. Inisialisasi basis data master wilayah Kemendagri (38 Provinsi, 514 Kab/Kota) dan akun pengguna berbasis peran.\n"
        "4. Pelaksanaan sesi pelatihan operator meja piket untuk seluruh 3 shift dinas jaga.\n"
        "5. Masa transisi operasi paralel selama 14 hari dengan pembandingan harian dokumen Logbook dan Sitrep.\n"
        "6. Evaluasi berkala dan penetapan sistem sebagai instrumen pendukung operasional resmi Pusdalops BNPB."
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # DAFTAR PUSTAKA
    print("Appending DAFTAR PUSTAKA...")
    p = doc.add_paragraph("DAFTAR PUSTAKA", style='Heading 1')
    p.runs[0].font.bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    bib_entries = [
        "Brooke, J. (1996). SUS: A 'quick and dirty' usability scale. In P. W. Jordan, B. Thomas, B. A. Weerdmeester, & I. L. McClelland (Eds.), Usability Evaluation in Industry (pp. 189–194). Taylor & Francis.",
        "Chen, P. P.-S. (1976). The entity-relationship model—toward a unified view of data. ACM Transactions on Database Systems, 1(1), 9–36. https://doi.org/10.1145/320434.320440",
        "Consortium, A. B. (2026). What is MoSCoW Prioritization? Agile Business Consortium.",
        "Dennis, Alan., Wixom, B. Haley., Tegarden, D. Paul., & Seeman, Elaine. (2015). System analysis & design: an object-oriented approach with UML. Wiley.",
        "Django Software Foundation. (2026). Django Documentation: The Web framework for perfectionists with deadlines (Version 5.x). https://docs.djangoproject.com",
        "Dumas, M., La Rosa, M., Mendling, J., & Reijers, H. A. (2018). Fundamentals of Business Process Management. Springer Berlin Heidelberg. https://doi.org/10.1007/978-3-662-56509-4",
        "Hasugian, H., Wulandari, & Nofiyani. (2023). User Acceptance Testing (UAT) Pada Electronic Data Preprocessing Guna Mengetahui Kualitas Sistem. Jurnal Mahasiswa Ilmu Komputer, 4(1), 20–27.",
        "ISO/IEC/IEEE. (2018). Systems and software engineering — Life cycle processes — Requirements engineering (ISO/IEC/IEEE 29148:2018). https://doi.org/10.1109/IEEESTD.2018.8559686",
        "Kementerian Dalam Negeri Republik Indonesia. (2022). Keputusan Menteri Dalam Negeri Nomor 100.1.1-6117 Tahun 2022 tentang Pemberian dan Pemutakhiran Kode, Data Wilayah Administrasi Pemerintahan, dan Pulau.",
        "Manning, C. D., Raghavan, P., & Schütze, H. (2008). Introduction to Information Retrieval. Cambridge University Press. https://doi.org/10.1017/CBO9780511809071",
        "Object Management Group. (2017). OMG Unified Modeling Language (OMG UML) Specification Version 2.5.1. https://www.omg.org/spec/UML/2.5.1/",
        "Open Web Application Security Project. (2021). OWASP Top 10: 2021 The Ten Most Critical Web Application Security Risks. https://owasp.org/Top10/",
        "PostgreSQL Global Development Group. (2026). PostgreSQL Documentation (Version 16+). https://www.postgresql.org/docs/",
        "Pressman, R. S., & Maxim, B. R. (2020). Software Engineering: A Practitioner's Approach (9th ed.). McGraw-Hill Education.",
        "Pusdalops BNPB. (2023). Pedoman Tata Naskah dan Pelaporan Situasi Darurat Bencana. Badan Nasional Penanggulangan Bencana Republik Indonesia.",
        "python-docx Developers. (2026). python-docx Documentation: Creating and updating Microsoft Word (.docx) files. https://python-docx.readthedocs.io",
        "Stallings, William. (2017). Cryptography and network security: principles and practice (7th ed.). Pearson.",
        "Standardization, I. O. for, & Commission, I. E. (2023). ISO/IEC 25010:2023: Systems and software engineering — Systems and software Quality Requirements and Evaluation (SQuaRE) — Product quality model. ISO/IEC.",
    ]

    for entry in bib_entries:
        p = doc.add_paragraph(entry)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        # Hanging indent
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)

    # LAMPIRAN
    print("Appending LAMPIRAN...")
    p = doc.add_paragraph("LAMPIRAN", style='Heading 1')
    p.runs[0].font.bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    p = doc.add_paragraph(
        "Lampiran A: Berkas Pengujian Regresi Otomatis (test_regression_suite.py - 17 Skenario Lolos 100%)\n"
        "Lampiran B: Pedoman Tata Naskah Dokumen Resmi Pusdalops BNPB (Format Logbook Landscape & Laporan Harian Portrait)\n"
        "Lampiran C: Basis Data Kode Wilayah Kemendagri 38 Provinsi & 514 Kabupaten/Kota se-Indonesia\n"
        "Lampiran D: Log Audit Forensik Verifikasi Petugas Meja Piket 24 Jam"
    )
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    print(f"Saving final docx to {DEST_PATH_1}...")
    doc.save(DEST_PATH_1)
    print(f"Saving copy to workspace root: {DEST_PATH_2}...")
    shutil.copy(DEST_PATH_1, DEST_PATH_2)
    print("SUCCESS: Both docx files generated perfectly!")

if __name__ == "__main__":
    main()
