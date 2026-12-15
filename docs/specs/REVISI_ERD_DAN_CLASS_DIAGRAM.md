# Revisi Entity Relationship Diagram (ERD) & Spesifikasi Class Diagram 1:1
## Sistem Pemantauan dan Pelaporan Kebencanaan BNPB

Dokumen ini menjadi acuan sinkronisasi antara **Use Case Diagram Revisi** (`USECASE BNPB_revisian.png`), **ERD Notasi Chen Revisi** (`ERD_BNPB_revisian.png` / `erd_chen_revisi.svg`), **Class Diagram (dengan visibility `+` public dan `-` private)**, dan implementasi basis data **Sanity CMS (deploy Vercel)**.

---

## 1. Pemetaan Ketertelusuran (*Traceability*) Use Case & Catatan Bimbingan ke ERD

| Sumber Kebutuhan (Use Case Revisi / Catatan Bimbingan) | Aktor Terkait | Entitas & Relasi ERD yang Mendukung |
| :--- | :--- | :--- |
| **Memantau informasi kebencanaan** + **Dashboard grafik kategorisasi** | Petugas Verifikasi, Administrator | `KEJADIAN_BENCANA`, `BERITA_BENCANA`, `MASTER_WILAYAH`, `KATEGORI_BENCANA` (`mengkategorikan`), `SIKLUS_LAPORAN` |
| **Menambahkan kejadian secara manual** | Petugas Verifikasi, Administrator | `PENGGUNA` (`mencatat_kejadian`) → `KEJADIAN_BENCANA` (`is_manual_entry`), `MASTER_WILAYAH`, `KATEGORI_BENCANA`, `SIKLUS_LAPORAN` |
| **Memverifikasi informasi kejadian** `<<Extend>>` **Mengoreksi data kejadian** | Petugas Verifikasi, Administrator | `KEJADIAN_BENCANA` (`status_verifikasi`, dampak, upaya), `PENGGUNA` (`melakukan_audit`) → `LOG_AUDIT_VERIFIKASI` (`jenis_aksi`: `VERIFIKASI` / `KOREKSI_DATA`) ← `KEJADIAN_BENCANA` (`merekam_jejak`) |
| **Mengelola siklus pelaporan 24 jam** | Administrator | `PENGGUNA` (`mengelola_siklus`) → `SIKLUS_LAPORAN` (`waktu_buka`, `waktu_tutup`, `is_locked`, `locked_at`) |
| **Mengelola akun, peran, dan pengaturan sistem** | Administrator | `PENGGUNA` (`role`: `PETUGAS_VERIFIKASI`, `PETUGAS_PENYUSUN_LAPORAN`, `ADMIN`; `is_active`) dan `PENGGUNA` (`mengelola_pengaturan`) → `PENGATURAN_SISTEM` |
| **Menyusun draft laporan harian** `<<Include>>` **Menyaring kejadian sesuai kriteria laporan** | Petugas Penyusun Laporan, Administrator | `PENGGUNA` (`menyusun_laporan`) → `LAPORAN_HARIAN` (`kriteria_penyaringan`, `narasi_draft`, `status_laporan`), terhubung ke `SIKLUS_LAPORAN` (`memiliki_laporan`) dan `KEJADIAN_BENCANA` (`memuat_kejadian`, relasi `M:N`) |
| **Menghasilkan keluaran laporan (format docs dan pdf)** | Petugas Penyusun Laporan, Administrator | `LAPORAN_HARIAN` (`file_docx_url`, `file_pdf_url`, `exported_at`, `status_laporan`) |

> **Catatan Generalisasi Aktor:** Pada `USECASE BNPB_revisian.png`, `Administrator` mewarisi (*generalization*) seluruh kapabilitas `Petugas Verifikasi` dan `Petugas Penyusun Laporan`. Pada basis data, seluruh aktor dikelola dalam satu entitas `PENGGUNA` dengan pembeda atribut `role` (`PETUGAS_VERIFIKASI`, `PETUGAS_PENYUSUN_LAPORAN`, `ADMIN`) sehingga manajemen akun dan kontrol akses berbasis peran (RBAC) tetap terpusat.

---

## 2. Matriks Relasi dan Kardinalitas Antar Entitas (13 Relasi)

| No | Entitas Asal | Relasi (Diamond) | Entitas Tujuan | Kardinalitas | Derajat | Multiplisitas Class Diagram | Pemetaan di Sanity CMS |
| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | `MASTER_WILAYAH` | `parent_of` | `MASTER_WILAYAH` | `1 : N` | Unary (Rekursif) | `0..1` — `0..*` | Field `parent` (`reference` ke `masterWilayah`) |
| 2 | `MASTER_WILAYAH` | `lokasi_kejadian` | `KEJADIAN_BENCANA` | `1 : N` | Binary | `1` — `0..*` | Field `wilayah` (`reference` ke `masterWilayah`) di `kejadianBencana` |
| 3 | `KATEGORI_BENCANA` | `mengkategorikan` | `KEJADIAN_BENCANA` | `1 : N` | Binary | `1` — `0..*` | Field `kategori` (`reference` ke `kategoriBencana`) di `kejadianBencana` |
| 4 | `KEJADIAN_BENCANA` | `merujuk_artikel` | `BERITA_BENCANA` | `1 : N` | Binary | `1` — `0..*` | Field `kejadian` (`reference` ke `kejadianBencana`) di `beritaBencana` |
| 5 | `KEJADIAN_BENCANA` | `merekam_jejak` | `LOG_AUDIT_VERIFIKASI` | `1 : N` | Binary | `1` — `0..*` | Field `kejadian` (`reference` ke `kejadianBencana`) di `logAuditVerifikasi` |
| 6 | `SIKLUS_LAPORAN` | `periode_siklus` | `KEJADIAN_BENCANA` | `1 : N` | Binary | `1` — `0..*` | Field `siklus` (`reference` ke `siklusLaporan`) di `kejadianBencana` |
| 7 | `SIKLUS_LAPORAN` | `memiliki_laporan` | `LAPORAN_HARIAN` | `1 : N` | Binary | `1` — `0..*` | Field `siklus` (`reference` ke `siklusLaporan`) di `laporanHarian` |
| 8 | `LAPORAN_HARIAN` | `memuat_kejadian` | `KEJADIAN_BENCANA` | `M : N` | Binary | `0..*` — `0..*` | Field `daftarKejadian` (`array` of `reference` ke `kejadianBencana`) di `laporanHarian` |
| 9 | `PENGGUNA` | `mengelola_pengaturan` | `PENGATURAN_SISTEM` | `1 : N` | Binary | `1` — `0..*` | Field `updatedBy` (`reference` ke `pengguna`) di `pengaturanSistem` |
| 10 | `PENGGUNA` | `mengelola_siklus` | `SIKLUS_LAPORAN` | `1 : N` | Binary | `0..1` — `0..*` | Field `lockedBy` (`reference` ke `pengguna`) di `siklusLaporan` |
| 11 | `PENGGUNA` | `mencatat_kejadian` | `KEJADIAN_BENCANA` | `1 : N` | Binary | `0..1` — `0..*` | Field `createdBy` (`reference` ke `pengguna`, opsional jika otomatis) di `kejadianBencana` |
| 12 | `PENGGUNA` | `menyusun_laporan` | `LAPORAN_HARIAN` | `1 : N` | Binary | `1` — `0..*` | Field `disusunOleh` (`reference` ke `pengguna`) di `laporanHarian` |
| 13 | `PENGGUNA` | `melakukan_audit` | `LOG_AUDIT_VERIFIKASI` | `1 : N` | Binary | `1` — `0..*` | Field `pengguna` (`reference` ke `pengguna`) di `logAuditVerifikasi` |

---

## 3. Kamus Data (9 Entitas — Tipe Konseptual & Pemetaan Sanity CMS)

> **Catatan Notasi Chen:** Pada diagram ERD konseptual (`ERD_BNPB_revisian.png`), *Foreign Key* / *Reference* tidak digambar sebagai oval atribut karena telah diwakili oleh simbol relasi (*diamond*). Pada Kamus Data dan Class Diagram di bawah, seluruh *Primary Key* maupun *Reference/Foreign Key* didokumentasikan lengkap.

### 3.1 Entitas `PENGGUNA` (Sanity document: `pengguna`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_user` | `String` | `string` (`_id`) | PK, Required | Identitas unik dokumen pengguna |
| 2 | `nama` | `String` | `string` | Required | Nama lengkap petugas Pusdalops BNPB |
| 3 | `username` | `String` | `slug` / `string` | UK, Required | Nama akun untuk autentikasi login |
| 4 | `email` | `String` | `string` | Optional | Alamat email kedinasan BNPB |
| 5 | `password` | `String` | `string` | Required | Hash kata sandi terenkripsi |
| 6 | `role` | `String` | `string` (list) | Required | Peran: `PETUGAS_VERIFIKASI`, `PETUGAS_PENYUSUN_LAPORAN`, `ADMIN` |
| 7 | `no_hp` | `String` | `string` | Optional | Nomor telepon/WhatsApp aktif petugas |
| 8 | `shift` | `String` | `string` (list) | Optional | Penugasan shift piket (`PAGI`, `SORE`, `MALAM`) |
| 9 | `is_active` | `Boolean` | `boolean` | Default `true` | Status aktif/nonaktif akun yang dikelola Administrator |

### 3.2 Entitas `PENGATURAN_SISTEM` (Sanity document: `pengaturanSistem`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_pengaturan` | `String` | `string` (`_id`) | PK, Required | Identitas unik konfigurasi sistem |
| 2 | `kunci_pengaturan` | `String` | `string` | UK, Required | Kode parameter (misal: `jam_cutoff_wib`, `ambang_kriteria_laporan`, `threshold_deduplikasi`) |
| 3 | `nilai_pengaturan` | `String` | `text` / `string` | Required | Nilai parameter konfigurasi aktif |
| 4 | `kategori_pengaturan` | `String` | `string` (list) | Required | Kelompok: `SIKLUS`, `KRITERIA_LAPORAN`, `SCRAPING`, `UMUM` |
| 5 | `deskripsi` | `String` | `text` | Optional | Penjelasan fungsi parameter pengaturan |
| 6 | `updated_at` | `DateTime` | `datetime` | Required | Waktu pembaruan pengaturan terakhir |
| 7 | `updated_by` | `Reference` | `reference(pengguna)` | FK, Required | Administrator yang terakhir mengubah pengaturan |

### 3.3 Entitas `MASTER_WILAYAH` (Sanity document: `masterWilayah`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_wilayah` | `String` | `string` (`_id`) | PK, Required | Kode wilayah administratif resmi Kemendagri (misal: `32.04.11`) |
| 2 | `nama_wilayah` | `String` | `string` | Required | Nama resmi Provinsi / Kabupaten-Kota / Kecamatan |
| 3 | `level` | `String` | `string` (list) | Required | Jenjang hierarki: `PROVINSI`, `KAB_KOTA`, `KECAMATAN` |
| 4 | `parent_id` | `Reference` | `reference(masterWilayah)` | FK, Optional | Referensi wilayah induk (kosong pada tingkat `PROVINSI`) |

### 3.4 Entitas `KATEGORI_BENCANA` (Sanity document: `kategoriBencana`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_kategori` | `String` | `string` (`_id`) | PK, Required | Identitas unik kategori bencana |
| 2 | `nama_kategori` | `String` | `string` | UK, Required | Nama kategori resmi BNPB (`Banjir`, `Tanah Longsor`, `Gempa Bumi`, `Cuaca Ekstrem`, `Karhutla`, dll.) |
| 3 | `kelompok_bencana` | `String` | `string` (list) | Required | Rumpun ancaman: `HIDROMETEOROLOGI`, `GEOLOGI`, `NON_ALAM` |
| 4 | `warna_grafik` | `String` | `string` | Required | Kode warna hex konsisten untuk grafik kategorisasi di Dashboard |
| 5 | `kata_kunci` | `Array<String>` | `array` of `string` | Optional | Daftar kata kunci klasifikasi otomatis berita hasil scraping |

### 3.5 Entitas `SIKLUS_LAPORAN` (Sanity document: `siklusLaporan`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `kode_siklus` | `String` | `string` (`_id`) | PK, Required | Kode siklus dinas 24 jam (format: `SIKLUS-YYYYMMDD`) |
| 2 | `waktu_buka` | `DateTime` | `datetime` | Required | Waktu mulai siklus operasional (07.00 WIB hari H) |
| 3 | `waktu_tutup` | `DateTime` | `datetime` | Required | Batas akhir siklus operasional (07.00 WIB hari H+1) |
| 4 | `is_locked` | `Boolean` | `boolean` | Default `false` | Status penguncian siklus (*snapshot lock*) oleh Administrator |
| 5 | `locked_at` | `DateTime` | `datetime` | Optional | Waktu eksekusi penguncian siklus |
| 6 | `locked_by` | `Reference` | `reference(pengguna)` | FK, Optional | Administrator yang mengunci/mengelola siklus |

### 3.6 Entitas `KEJADIAN_BENCANA` (Sanity document: `kejadianBencana`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_kejadian` | `String` | `string` (`_id`) | PK, Required | Identitas unik kejadian bencana |
| 2 | `kode_kejadian` | `String` | `string` | UK, Required | Nomor registrasi resmi kejadian (misal: `BNPB-20261214-001`) |
| 3 | `kode_siklus` | `Reference` | `reference(siklusLaporan)` | FK, Required | Tautan ke siklus pelaporan 24 jam |
| 4 | `id_wilayah` | `Reference` | `reference(masterWilayah)` | FK, Required | Tautan ke lokasi administratif Kemendagri |
| 5 | `id_kategori` | `Reference` | `reference(kategoriBencana)` | FK, Required | Tautan ke master kategori bencana (sumber grafik kategorisasi) |
| 6 | `created_by` | `Reference` | `reference(pengguna)` | FK, Optional | Petugas yang menambahkan kejadian secara manual (`null` jika otomatis dari scraping) |
| 7 | `waktu_kejadian_riil` | `DateTime` | `datetime` | Required | Waktu faktual terjadinya bencana |
| 8 | `waktu_kejadian_text` | `String` | `string` | Optional | Keterangan waktu dinas (misal: *"Minggu dini hari pukul 02.30 WIB"*) |
| 9 | `dampak_korban` | `Object` | `object` | Default `{}` | Struktur data korban (`meninggal`, `luka_berat`, `luka_ringan`, `hilang`, `mengungsi`) |
| 10 | `dampak_kerusakan` | `Object` | `object` | Default `{}` | Struktur data kerusakan (`rumah_rb`, `rumah_rs`, `rumah_rr`, `rumah_terendam`, `fasum`, `luas_ha`) |
| 11 | `upaya` | `String` | `text` | Optional | Narasi tindakan penanganan darurat BPBD/TRC |
| 12 | `kondisi_mutakhir` | `String` | `text` | Optional | Situasi terkini di lokasi kejadian |
| 13 | `status_verifikasi` | `String` | `string` (list) | Default `'PENDING'` | Status verifikasi: `PENDING`, `TERVERIFIKASI`, `HOAKS` |
| 14 | `is_manual_entry` | `Boolean` | `boolean` | Default `false` | Penanda kejadian yang diinput manual dari laporan BPBD/radio |
| 15 | `is_isu_bantuan` | `Boolean` | `boolean` | Default `false` | Penanda deteksi keluhan distribusi bantuan logistik masyarakat |

### 3.7 Entitas `BERITA_BENCANA` (Sanity document: `beritaBencana`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_berita` | `String` | `string` (`_id`) | PK, Required | Identitas unik artikel berita |
| 2 | `id_kejadian` | `Reference` | `reference(kejadianBencana)` | FK, Required | Tautan ke kejadian bencana induk hasil deduplikasi |
| 3 | `judul` | `String` | `string` | Required | Judul artikel media daring atau notifikasi BMKG |
| 4 | `url_artikel` | `String` | `url` | Required | Tautan asli artikel berita |
| 5 | `nama_portal` | `String` | `string` | Required | Nama media penerbit (`Kompas.com`, `Detikcom`, `Antara`, `BMKG`, dll.) |
| 6 | `isi_ringkas` | `String` | `text` | Optional | Ringkasan narasi atau kutipan isi artikel |
| 7 | `waktu_terbit` | `DateTime` | `datetime` | Required | Waktu publikasi artikel oleh portal media |
| 8 | `similarity_score` | `Number` | `number` | Default `0.0` | Skor kemiripan teks (TF-IDF Cosine) untuk deduplikasi |
| 9 | `is_master_source` | `Boolean` | `boolean` | Default `false` | Penanda berita rujukan utama (*lead media*) |

### 3.8 Entitas `LOG_AUDIT_VERIFIKASI` (Sanity document: `logAuditVerifikasi`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_log` | `String` | `string` (`_id`) | PK, Required | Identitas unik catatan audit |
| 2 | `id_kejadian` | `Reference` | `reference(kejadianBencana)` | FK, Required | Tautan ke kejadian bencana yang diverifikasi/dikoreksi |
| 3 | `id_user` | `Reference` | `reference(pengguna)` | FK, Required | Petugas yang melaksanakan aksi verifikasi/koreksi |
| 4 | `jenis_aksi` | `String` | `string` (list) | Required | Jenis tindakan: `VERIFIKASI`, `KOREKSI_DATA`, `ENTRI_MANUAL` |
| 5 | `shift` | `String` | `string` (list) | Required | Sesi shift piket saat aksi dieksekusi (`PAGI`, `SORE`, `MALAM`) |
| 6 | `status_sebelum` | `String` | `string` | Required | Status kejadian sebelum perubahan |
| 7 | `status_sesudah` | `String` | `string` | Required | Status kejadian sesudah perubahan |
| 8 | `kontak_bpbd_dihubungi` | `String` | `string` | Optional | Nama personel BPBD daerah dan kontak konfirmasi |
| 9 | `catatan` | `String` | `text` | Optional | Catatan hasil verifikasi, rincian koreksi, atau alasan bantahan hoaks |
| 10 | `waktu_aksi` | `DateTime` | `datetime` | Required | Waktu pencatatan jejak audit oleh sistem |

### 3.9 Entitas `LAPORAN_HARIAN` (Sanity document: `laporanHarian`)
| No | Nama Atribut | Tipe Konseptual | Tipe Sanity CMS | Kunci / Constraint | Keterangan Fungsional |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `id_laporan` | `String` | `string` (`_id`) | PK, Required | Identitas unik dokumen laporan harian |
| 2 | `kode_siklus` | `Reference` | `reference(siklusLaporan)` | FK, Required | Siklus pelaporan 24 jam yang dirangkum dalam laporan |
| 3 | `disusun_oleh` | `Reference` | `reference(pengguna)` | FK, Required | Petugas Penyusun Laporan / Administrator pembuat draft |
| 4 | `daftar_kejadian` | `Array<Reference>` | `array` of `reference(kejadianBencana)` | FK (M:N), Required | Daftar kejadian terverifikasi yang lolos kriteria penyaringan laporan |
| 5 | `nomor_laporan` | `String` | `string` | UK, Required | Nomor registrasi dokumen laporan (misal: `LAPSIT-20261214-01`) |
| 6 | `judul_laporan` | `String` | `string` | Required | Judul resmi Laporan Harian Situasi Bencana |
| 7 | `kriteria_penyaringan` | `Object` | `object` | Required | Parameter filter/ambang batas yang diterapkan saat menyusun draft |
| 8 | `narasi_draft` | `String` | `text` | Required | Isi narasi draft laporan harian yang dapat ditinjau dan diedit |
| 9 | `status_laporan` | `String` | `string` (list) | Default `'DRAFT'` | Status penyusunan: `DRAFT`, `FINAL` |
| 10 | `file_docx_url` | `File` / `String` | `file` / `url` | Optional | Tautan/berkas hasil ekspor Microsoft Word (`.docx`) |
| 11 | `file_pdf_url` | `File` / `String` | `file` / `url` | Optional | Tautan/berkas hasil ekspor dokumen final (`.pdf`) |
| 12 | `exported_at` | `DateTime` | `datetime` | Optional | Waktu terakhir keluaran laporan dihasilkan |

---

## 4. Spesifikasi Class Diagram 1:1 (Dengan Visibility `+` Public & `-` Private)

Agar memenuhi catatan bimbingan ***"class diagram pake visibility (public dan privat pada atributnya)"*** dan ***"erd sesuaiin persis sama class diagram"***, berikut spesifikasi **9 kelas entitas** yang nama kelas, atribut, tipe data, dan relasinya **100% identik** dengan 9 entitas pada ERD revisi.

### Prinsip Penentuan Visibility Atribut
- **`-` (Private):** Atribut sensitif/kredensial (`password`, `email`, `no_hp`, `kontak_bpbd_dihubungi`), identitas internal/kunci sistem (`id_*`), serta atribut status/aturan bisnis yang perubahannya wajib melewati metode terkontrol (`is_locked`, `status_verifikasi`, `status_laporan`, `nilai_pengaturan`, `similarity_score`, `kata_kunci`, `kriteria_penyaringan`).
- **`+` (Public):** Atribut deskriptif/display yang dibaca secara terbuka oleh tampilan antarmuka dashboard, tabel pemantauan, grafik kategorisasi, dan dokumen laporan (`nama`, `username`, `role`, `kode_kejadian`, `nama_wilayah`, `nama_kategori`, `warna_grafik`, `judul`, `narasi_draft`, `file_docx_url`, `file_pdf_url`, dll.).

### Kode Referensi Class Diagram (PlantUML — Siap Digambar / Diimpor di Visual Paradigm)

```plantuml
@startuml
skinparam classAttributeIconSize 0

class Pengguna {
  - id_user : String
  + nama : String
  + username : String
  - email : String
  - password : String
  + role : String
  - no_hp : String
  + shift : String
  + is_active : Boolean
  --
  + login(username: String, password: String) : Boolean
  + kelolaAkun(data: Object) : void
  + ubahPeran(roleBaru: String) : void
}

class PengaturanSistem {
  - id_pengaturan : String
  + kunci_pengaturan : String
  - nilai_pengaturan : String
  + kategori_pengaturan : String
  + deskripsi : String
  + updated_at : DateTime
  --
  + perbaruiPengaturan(nilai: String, admin: Pengguna) : void
  + getNilaiPengaturan(kunci: String) : String
}

class MasterWilayah {
  + id_wilayah : String
  + nama_wilayah : String
  + level : String
  --
  + getHierarkiLengkap() : String
  + cocokkanToponimi(teks: String) : MasterWilayah
}

class KategoriBencana {
  - id_kategori : String
  + nama_kategori : String
  + kelompok_bencana : String
  + warna_grafik : String
  - kata_kunci : Array<String>
  --
  + klasifikasiTeks(teks: String) : Boolean
  + hitungDistribusiGrafik(siklus: SiklusLaporan) : Object
}

class SiklusLaporan {
  + kode_siklus : String
  + waktu_buka : DateTime
  + waktu_tutup : DateTime
  - is_locked : Boolean
  + locked_at : DateTime
  --
  + bukaSiklusBaru() : SiklusLaporan
  + kunciSiklus(admin: Pengguna) : void
  + bukaKunciSiklus(admin: Pengguna, alasan: String) : void
  + isLewatCutOff() : Boolean
}

class KejadianBencana {
  - id_kejadian : String
  + kode_kejadian : String
  + waktu_kejadian_riil : DateTime
  + waktu_kejadian_text : String
  + dampak_korban : Object
  + dampak_kerusakan : Object
  + upaya : String
  + kondisi_mutakhir : String
  - status_verifikasi : String
  + is_manual_entry : Boolean
  + is_isu_bantuan : Boolean
  --
  + tambahManual(petugas: Pengguna) : void
  + verifikasi(statusBaru: String, petugas: Pengguna, catatan: String) : LogAuditVerifikasi
  + koreksiData(dataBaru: Object, petugas: Pengguna) : LogAuditVerifikasi
  + getStatusVerifikasi() : String
}

class BeritaBencana {
  - id_berita : String
  + judul : String
  + url_artikel : String
  + nama_portal : String
  + isi_ringkas : String
  + waktu_terbit : DateTime
  - similarity_score : Number
  + is_master_source : Boolean
  --
  + hitungKemiripan(beritaLain: BeritaBencana) : Number
  + tetapkanSumberUtama() : void
}

class LogAuditVerifikasi {
  - id_log : String
  + jenis_aksi : String
  + shift : String
  + status_sebelum : String
  + status_sesudah : String
  - kontak_bpbd_dihubungi : String
  + catatan : String
  + waktu_aksi : DateTime
  --
  + catatAudit() : void
  + getRiwayatKejadian(idKejadian: String) : Array<LogAuditVerifikasi>
}

class LaporanHarian {
  - id_laporan : String
  + nomor_laporan : String
  + judul_laporan : String
  - kriteria_penyaringan : Object
  + narasi_draft : String
  - status_laporan : String
  + file_docx_url : File
  + file_pdf_url : File
  + exported_at : DateTime
  --
  + saringKejadian(kriteria: Object) : Array<KejadianBencana>
  + susunDraft(siklus: SiklusLaporan, penyusun: Pengguna) : void
  + perbaruiNarasi(narasiBaru: String) : void
  + hasilkanDocx() : File
  + hasilkanPdf() : File
}

MasterWilayah "0..1" <-- "0..*" MasterWilayah : parent_of
MasterWilayah "1" -- "0..*" KejadianBencana : lokasi_kejadian
KategoriBencana "1" -- "0..*" KejadianBencana : mengkategorikan
KejadianBencana "1" -- "0..*" BeritaBencana : merujuk_artikel
KejadianBencana "1" -- "0..*" LogAuditVerifikasi : merekam_jejak
SiklusLaporan "1" -- "0..*" KejadianBencana : periode_siklus
SiklusLaporan "1" -- "0..*" LaporanHarian : memiliki_laporan
LaporanHarian "0..*" -- "0..*" KejadianBencana : memuat_kejadian
Pengguna "1" -- "0..*" PengaturanSistem : mengelola_pengaturan
Pengguna "0..1" -- "0..*" SiklusLaporan : mengelola_siklus
Pengguna "0..1" -- "0..*" KejadianBencana : mencatat_kejadian
Pengguna "1" -- "0..*" LaporanHarian : menyusun_laporan
Pengguna "1" -- "0..*" LogAuditVerifikasi : melakukan_audit
@enduml
```
