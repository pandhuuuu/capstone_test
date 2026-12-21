# DOKUMENTASI LENGKAP SEQUENCE DIAGRAM SISTEM INFORMASI PUSDALOPS BNPB
## Berdasarkan Use Case Description (UC-01 s.d. UC-13) Proposal Capstone Design 2026

**Standar Notasi:** OMG Unified Modeling Language (UML) 2.5.1  
**Lokasi Berkas Asset:** `docs/capstone/diagrams/sequence/`  
**Format Tersedia:** `.puml` (PlantUML Source), `.svg` (Vektor), `.png` (Resolusi Tinggi Siap Cetak)

---

## 1. Ringkasan Pemetaan Arsitektur dan Komponen UML

Setiap Sequence Diagram dimodelkan secara konsisten mengikuti pola arsitektur **Boundary-Controller-Entity (BCE)** sesuai prinsip analisis berorientasi objek (*Object-Oriented Analysis and Design*):

1. **Aktor (*Actor*)**:
   - `Petugas Verifikasi`: Operator meja piket yang bertugas mengumpulkan, memverifikasi, dan mengoreksi data kebencanaan.
   - `Petugas Penyusun Laporan`: Operator meja piket yang bertugas menyusun, memformat, dan mengekspor Laporan Harian Situasi Bencana (Lapsit Bagian A).
   - `Administrator`: Superuser pengelola siklus 24 jam, master data Kemendagri, dan manajemen pengguna (*Role-Based Access Control*).

2. **Antarmuka / Batasan (*Boundary*)**:
   - Komponen UI peramban web tempat pengguna berinteraksi (contoh: `:DashboardView`, `:VerificationModalView`, `:ExportCenterView`).

3. **Pengendali / Logika (*Control*)**:
   - Lapisan *business logic* dan *API views* Django (contoh: `:IngestionController`, `:DisasterEventController`, `:DeduplicationEngine`, `:DocxSitrepGenerator`).

4. **Entitas / Penyimpanan (*Entity / Database*)**:
   - Model basis data Django ORM yang merepresentasikan tabel persisten (contoh: `:BeritaBencana`, `:KejadianBencana`, `:SiklusHarian`, `:AuditLog`).

---

## 2. Katalog 13 Sequence Diagram Berdasarkan Use Case

| No | ID Use Case | Nama Use Case | Aktor Terlibat | Berkas PNG | Berkas PUML |
|:--:|:-----------|:--------------|:---------------|:-----------|:------------|
| 1 | **UC-01** | Menjalankan Scraping Melalui Sync Now | Petugas Verifikasi, Administrator | [UC-01 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-01_Sequence_Diagram.png) | [UC-01 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-01_Sequence_Diagram.puml) |
| 2 | **UC-02** | Menambahkan Kejadian Manual | Petugas Verifikasi, Administrator | [UC-02 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-02_Sequence_Diagram.png) | [UC-02 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-02_Sequence_Diagram.puml) |
| 3 | **UC-03** | Memverifikasi Berita & Memperbarui Status | Petugas Verifikasi, Administrator | [UC-03 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-03_Sequence_Diagram.png) | [UC-03 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-03_Sequence_Diagram.puml) |
| 4 | **UC-04** | Mengoreksi Data Kejadian | Petugas Verifikasi, Administrator | [UC-04 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-04_Sequence_Diagram.png) | [UC-04 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-04_Sequence_Diagram.puml) |
| 5 | **UC-05** | Menggabungkan Berita Duplikat | Petugas Verifikasi, Administrator | [UC-05 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-05_Sequence_Diagram.png) | [UC-05 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-05_Sequence_Diagram.puml) |
| 6 | **UC-06** | Melihat Logbook dan Detail Kejadian | Petugas Verifikasi, Administrator | [UC-06 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-06_Sequence_Diagram.png) | [UC-06 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-06_Sequence_Diagram.puml) |
| 7 | **UC-07** | Mengunci dan Membuka Siklus 24 Jam | Administrator | [UC-07 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-07_Sequence_Diagram.png) | [UC-07 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-07_Sequence_Diagram.puml) |
| 8 | **UC-08** | Mengelola Pengaturan dan Master Data | Administrator | [UC-08 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-08_Sequence_Diagram.png) | [UC-08 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-08_Sequence_Diagram.puml) |
| 9 | **UC-09** | Mengelola Akun dan Role | Administrator | [UC-09 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-09_Sequence_Diagram.png) | [UC-09 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-09_Sequence_Diagram.puml) |
| 10 | **UC-10** | Melihat Dashboard dan Detail Kejadian | Petugas Penyusun Laporan, Admin | [UC-10 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-10_Sequence_Diagram.png) | [UC-10 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-10_Sequence_Diagram.puml) |
| 11 | **UC-11** | Menyusun Laporan Harian | Petugas Penyusun Laporan, Admin | [UC-11 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-11_Sequence_Diagram.png) | [UC-11 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-11_Sequence_Diagram.puml) |
| 12 | **UC-12** | Mengunduh Laporan Word | Petugas Penyusun Laporan, Admin | [UC-12 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-12_Sequence_Diagram.png) | [UC-12 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-12_Sequence_Diagram.puml) |
| 13 | **UC-13** | Menyalin Format Laporan WhatsApp | Petugas Penyusun Laporan, Admin | [UC-13 PNG](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-13_Sequence_Diagram.png) | [UC-13 PUML](file:///c:/Users/athal/Documents/bnpb_disaster_system/docs/capstone/diagrams/sequence/UC-13_Sequence_Diagram.puml) |

---

## 3. Rincian Teknis Alur Tiap Diagram

### UC-01: Menjalankan Scraping Melalui Sync Now
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor menekan tombol `Sync Now` pada UI Dasbor $\rightarrow$ UI mengirim request `POST /api/ingestion/sync-now/` $\rightarrow$ `IngestionController` memicu `LiveSyncPipeline` $\rightarrow$ Pipeline memanggil sumber eksternal (Antara RSS, BMKG, USGS, Google News) $\rightarrow$ Hasil diekstraksi, dicocokkan dengan master wilayah Kemendagri, dan disimpan ke entitas `berita_bencana` berstatus `PENDING` $\rightarrow$ Dasbor menampilkan ringkasan data baru yang berhasil ditarik.

### UC-02: Menambahkan Kejadian Manual
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor membuka form pencatatan manual $\rightarrow$ Mengisi data 5 Blok (waktu, jenis, wilayah, dampak korban, kerusakan) $\rightarrow$ Mengirim request simpan $\rightarrow$ `DisasterEventController` memvalidasi field wajib $\rightarrow$ Sistem menyimpan entitas `kejadian_bencana` berstatus `PENDING` dan mencatat jejak di `audit_log` $\rightarrow$ Menampilkan notifikasi sukses simpan dan mengarahkan ke antrean verifikasi.
* *Alternate Flow A-1:* Jika data wajib belum lengkap, sistem mengembalikan error validasi form 400.

### UC-03: Memverifikasi Berita & Memperbarui Status
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor memilih berita pending $\rightarrow$ Sistem membuka modal verifikasi 5 blok $\rightarrow$ Aktor melakukan konfirmasi lapangan ke BPBD daerah (via telp/WA) $\rightarrow$ Aktor memilih hasil verifikasi:
  - **Valid:** Sistem memperbarui status berita menjadi `TERVERIFIKASI`, membuat record `kejadian_bencana` valid masuk logbook, dan mencatat log audit.
  - **Hoaks (A-2):** Sistem memperbarui status berita menjadi `HOAKS` dan mengarsipkannya dengan alasan disinformasi.
  - **Belum Pasti (A-1):** Berita tetap berstatus `PENDING` dan belum masuk logbook.

### UC-04: Mengoreksi Data Kejadian
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor memilih kejadian valid yang memerlukan perbaikan rincian dampak/kerusakan $\rightarrow$ Membuka form koreksi $\rightarrow$ Mengubah nilai metadata $\rightarrow$ Sistem memvalidasi dan memperbarui record `kejadian_bencana` serta mencatat riwayat perubahan nilai sebelum dan sesudah di `audit_log`.

### UC-05: Menggabungkan Berita Duplikat
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor menandai 2 atau lebih berita yang memiliki kesamaan topik $\rightarrow$ Sistem menampilkan komparasi teks berdampingan beserta skor kemiripan NLP Cosine Similarity $\rightarrow$ Aktor memilih berita rujukan utama (*lead news*) $\rightarrow$ Sistem mengaitkan berita turunan (`master_source_id`) dan menandai flag duplikat $\rightarrow$ Berita terkelompok ke dalam 1 entri kejadian terpadu.

### UC-06: Melihat Logbook dan Detail Kejadian
* **Aktor:** Petugas Verifikasi, Administrator
* **Alur:** Aktor membuka menu Logbook $\rightarrow$ Sistem menyaring hanya kejadian yang berstatus `VALID` $\rightarrow$ Aktor memilih baris kejadian $\rightarrow$ Sistem menampilkan detail rincian narasi dan riwayat verifikasi secara lengkap (*read-only interaction*).

### UC-07: Mengunci dan Membuka Siklus 24 Jam
* **Aktor:** Administrator
* **Alur:** Administrator membuka manajemen siklus 24 jam $\rightarrow$ Memilih siklus tanggal aktif $\rightarrow$ Menjalankan aksi:
  - **Kunci Siklus (S-1):** Mengubah status siklus menjadi `LOCKED`, membekukan data (*snapshot lock*) agar tidak mengalami mutasi saat laporan sedang diproses.
  - **Buka Siklus (S-2):** Mengubah status siklus menjadi `OPEN` jika terdapat data susulan mendesak dari BPBD.
  - Setiap perubahan siklus dicatat forensik di `audit_log`.

### UC-08: Mengelola Pengaturan dan Master Data
* **Aktor:** Administrator
* **Alur:** Administrator mengakses Django Admin (`/admin/`) $\rightarrow$ Memilih master wilayah Kemendagri atau sumber scraper $\rightarrow$ Melakukan aksi Tambah (S-1) atau Ubah (S-2) $\rightarrow$ Sistem memvalidasi keunikan kode wilayah dan menyimpan ke basis data.

### UC-09: Mengelola Akun dan Role
* **Aktor:** Administrator
* **Alur:** Administrator membuka antarmuka manajemen akun $\rightarrow$ Melakukan registrasi akun baru atau pembaruan peran $\rightarrow$ Sistem mengenkripsi kata sandi (PBKDF2 SHA-256), mengaitkan ke tabel relasi grup peran (`TIM_PIKET`, `TIM_LAPORAN`, `ADMIN`), dan mencatat log aktivitas.

### UC-10: Melihat Dashboard dan Detail Kejadian
* **Aktor:** Petugas Penyusun Laporan, Administrator
* **Alur:** Aktor membuka dashboard pemantauan $\rightarrow$ Sistem merender indikator statistik ringkasan dan feed kejadian $\rightarrow$ Aktor membuka detail kejadian $\rightarrow$ Sistem menampilkan rincian data dalam mode baca saja (*read-only*) tanpa tombol manipulasi status.

### UC-11: Menyusun Laporan Harian
* **Aktor:** Petugas Penyusun Laporan, Administrator
* **Alur:** Aktor memilih periode siklus 24 jam $\rightarrow$ Sistem menyaring data logbook valid yang memenuhi kriteria pelaporan dinas $\rightarrow$ Sistem menyusun draf narasi awal $\rightarrow$ Aktor meninjau format narasi dan melakukan penyuntingan (S-1) $\rightarrow$ Sistem menyimpan draf laporan ke entitas `laporan_harian`.

### UC-12: Mengunduh Laporan Word
* **Aktor:** Petugas Penyusun Laporan, Administrator
* **Alur:** Aktor membuka Pusat Ekspor $\rightarrow$ Memilih periode laporan $\rightarrow$ Menekan tombol `Unduh Laporan Word` $\rightarrow$ `ExportController` memanggil `DocxSitrepGenerator` $\rightarrow$ Generator menyusun dokumen `.docx` sesuai standar resmi Tata Naskah Dinas BNPB (Kop surat, tabel 5 blok terformat, ringkasan korban) $\rightarrow$ Berkas dialirkan (*streaming download*) ke peramban aktor dalam $\le 5$ detik.

### UC-13: Menyalin Format Laporan WhatsApp
* **Aktor:** Petugas Penyusun Laporan, Administrator
* **Alur:** Aktor membuka Pusat Ekspor $\rightarrow$ Memilih periode laporan $\rightarrow$ Menekan tombol `Format WhatsApp` $\rightarrow$ `WhatsAppFormatter` merangkum kejadian valid menjadi teks siaran berformat emoji dan klaster ringkas $\rightarrow$ Aktor menekan `Salin ke Clipboard` $\rightarrow$ Teks otomatis tersalin ke memori komputer dan siap ditempelkan ke grup pimpinan BNPB.

