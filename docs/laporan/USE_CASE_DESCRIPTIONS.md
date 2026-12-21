# DOKUMEN USE CASE DESCRIPTIONS (UC-01 s.d. UC-13)

## UC-01: Menjalankan scraping melalui Sync Now

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Aktor ingin memperbarui data berita tanpa menunggu proses pengambilan terjadwal.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Sumber berita telah tersedia dalam sistem.
- **Postconditions:** Berita yang berhasil diperoleh tersimpan dan tersedia untuk pemeriksaan duplikasi atau verifikasi.
- **Normal Course (Main Flow):**
  1. Aktor membuka halaman pemantauan berita. 2. Aktor menekan tombol Sync Now. 3. Sistem menjalankan proses pengambilan berita dari sumber yang tersedia. 4. Sistem memproses dan menyimpan berita yang berhasil diperoleh. 5. Sistem memberikan status awal pending/belum terverifikasi pada berita yang memerlukan verifikasi. 6. Sistem menampilkan informasi hasil sinkronisasi.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Sumber tidak dapat diakses 1. Sistem gagal mengambil berita dari satu atau lebih sumber. 2. Sistem menampilkan informasi kegagalan. 3. Aktor dapat mencoba kembali.

---

## UC-02: Menambahkan kejadian manual

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Aktor menerima informasi kejadian yang perlu dicatat dalam sistem.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Aktor memiliki informasi awal mengenai kejadian.
- **Postconditions:** Kejadian manual tersimpan untuk diverifikasi. Kejadian belum masuk logbook sebagai kejadian valid sebelum verifikasi berhasil.
- **Normal Course (Main Flow):**
  1. Aktor memilih fitur tambah kejadian manual. 2. Sistem menampilkan formulir kejadian. 3. Aktor mengisi data yang tersedia, seperti tanggal, jenis bencana, lokasi, jumlah korban, dan kerusakan. 4. Aktor menekan tombol simpan. 5. Sistem memvalidasi data wajib. 6. Sistem menyimpan kejadian dengan status awal pending/belum terverifikasi. 7. Sistem menampilkan pesan bahwa kejadian berhasil disimpan dan perlu diverifikasi.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Data wajib belum lengkap 1. Sistem menemukan data wajib yang belum diisi. 2. Sistem menampilkan pesan kesalahan. 3. Aktor melengkapi data dan menyimpan kembali.

---

## UC-03: Memverifikasi berita/kejadian dan memperbarui status

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Terdapat berita atau kejadian berstatus pending yang perlu diverifikasi.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Berita atau kejadian yang akan diverifikasi tersedia dalam sistem.
- **Postconditions:** Hasil verifikasi dan status terbaru tercatat. Kejadian yang dinyatakan valid dapat masuk logbook.
- **Normal Course (Main Flow):**
  1. Aktor membuka daftar berita atau kejadian yang perlu diverifikasi. 2. Sistem menampilkan data beserta statusnya. 3. Aktor memilih berita atau kejadian yang akan diperiksa. 4. Sistem menampilkan rincian data yang dipilih. 5. Aktor memeriksa informasi dan menghubungi BPBD melalui telepon atau WhatsApp jika diperlukan. 6. Aktor menentukan hasil verifikasi berdasarkan informasi yang diperoleh. 7. Aktor melengkapi rincian dan catatan yang diperlukan. 8. Aktor menyimpan hasil verifikasi. 9. Sistem memperbarui status dan mencatat hasil verifikasi. 10. Jika kejadian dinyatakan valid, sistem memasukkannya ke logbook sesuai aturan sistem.

- **Sub Flows:**
  S-1: Memverifikasi kejadian manual 1. Aktor memilih kejadian manual yang masih pending. 2. Aktor memeriksa kebenaran data. 3. Aktor menyimpan hasil verifikasi. 4. Jika valid, kejadian masuk logbook.

- **Alternate Flows:**
  A-1: Informasi belum dapat dipastikan 1. Aktor belum memperoleh informasi yang cukup. 2. Data tetap berstatus pending dan belum masuk logbook sebagai kejadian valid.  A-2: Berita dinyatakan hoaks 1. Aktor memastikan bahwa berita tidak benar. 2. Aktor mengubah status berita menjadi hoaks. 3. Sistem menyimpan status berita sesuai aturan arsip yang berlaku.

---

## UC-04: Mengoreksi data kejadian

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Aktor menemukan data kejadian yang kurang lengkap atau tidak sesuai.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Data kejadian yang akan dikoreksi tersedia.
- **Postconditions:** Data kejadian diperbarui sesuai koreksi yang dilakukan.
- **Normal Course (Main Flow):**
  1. Aktor membuka daftar kejadian. 2. Aktor memilih kejadian yang akan dikoreksi. 3. Sistem menampilkan detail kejadian. 4. Aktor memilih fitur edit. 5. Aktor memperbaiki data yang diperlukan. 6. Aktor menyimpan perubahan. 7. Sistem memvalidasi dan menyimpan data yang telah diperbarui. 8. Sistem menampilkan pesan berhasil.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Data koreksi tidak valid 1. Sistem menemukan data yang tidak sesuai atau belum lengkap. 2. Sistem menampilkan pesan kesalahan. 3. Aktor memperbaiki data dan menyimpan kembali.

---

## UC-05: Menggabungkan berita duplikat

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Aktor menemukan atau menerima indikasi adanya berita duplikat dari hasil scraping.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Terdapat dua atau lebih berita yang diduga duplikat.
- **Postconditions:** Berita duplikat telah digabungkan dan satu berita dipilih sebagai berita utama untuk digunakan.
- **Normal Course (Main Flow):**
  1. Aktor membuka daftar berita hasil scraping. 2. Aktor memilih berita yang diduga duplikat. 3. Sistem menampilkan rincian berita yang dipilih. 4. Aktor membandingkan isi berita dan memastikan bahwa berita tersebut duplikat. 5. Aktor memilih tindakan gabungkan. 6. Aktor menentukan salah satu berita sebagai berita utama. 7. Aktor mengonfirmasi penggabungan. 8. Sistem memproses penggabungan dan menampilkan hasilnya.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Berita ternyata bukan duplikat 1. Aktor menemukan bahwa berita membahas kejadian yang berbeda. 2. Aktor tidak melanjutkan penggabungan. 3. Berita tetap terpisah.

---

## UC-06: Melihat logbook dan detail kejadian

- **Aktor:** Petugas Verifikasi, Administrator
- **Trigger:** Aktor membutuhkan informasi kejadian yang telah tersedia dalam logbook.
- **Preconditions:** Aktor telah berhasil login dan memiliki hak akses untuk melihat logbook.
- **Postconditions:** Aktor memperoleh informasi kejadian. Data tidak berubah hanya karena dilihat.
- **Normal Course (Main Flow):**
  1. Aktor membuka menu logbook. 2. Sistem menampilkan daftar kejadian valid sesuai hak akses dan aturan sistem. 3. Aktor memilih salah satu kejadian. 4. Sistem menampilkan rincian kejadian yang dipilih.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Tidak ada data 1. Sistem tidak menemukan kejadian yang tersedia. 2. Sistem menampilkan informasi bahwa data tidak tersedia.

---

## UC-07: Mengunci dan membuka siklus 24 jam

- **Aktor:** Administrator
- **Trigger:** Administrator perlu mengunci atau membuka kembali suatu siklus.
- **Preconditions:** 1. Administrator telah berhasil login. 2. Siklus yang akan dikelola tersedia atau dapat dipilih dalam sistem.
- **Postconditions:** Status siklus berubah menjadi terkunci atau terbuka sesuai tindakan Administrator.
- **Normal Course (Main Flow):**
  1. Administrator membuka fitur pengelolaan siklus. 2. Sistem menampilkan siklus dan statusnya. 3. Administrator memilih siklus yang akan dikelola. 4. Administrator memilih tindakan kunci atau buka kembali. 5. Administrator mengonfirmasi tindakan apabila diminta. 6. Sistem memperbarui status siklus. 7. Sistem menampilkan hasil perubahan status.

- **Sub Flows:**
  S-1: Mengunci siklus 1. Administrator memilih tindakan kunci. 2. Sistem mengubah status siklus menjadi terkunci.  S-2: Membuka kembali siklus 1. Administrator memilih tindakan buka kembali. 2. Sistem mengubah status siklus menjadi terbuka.

- **Alternate Flows:**
  A-1: Perubahan status gagal 1. Sistem menampilkan pesan kegagalan. 2. Status siklus sebelumnya tetap berlaku.

---

## UC-08: Mengelola pengaturan dan master data

- **Aktor:** Administrator
- **Trigger:** Administrator perlu menambah atau memperbarui data acuan maupun pengaturan sistem.
- **Preconditions:** 1. Administrator telah berhasil login dan memiliki hak akses administratif. 2. Fitur pengaturan dan master data tersedia melalui Django Admin.
- **Postconditions:** Pengaturan atau master data berhasil diperbarui.
- **Normal Course (Main Flow):**
  1. Administrator membuka Django Admin. 2. Administrator memilih bagian pengaturan atau master data. 3. Sistem menampilkan data yang tersedia. 4. Administrator memilih data atau pengaturan yang akan dikelola. 5. Administrator melakukan perubahan yang diperlukan. 6. Administrator menyimpan perubahan. 7. Sistem memvalidasi dan menyimpan perubahan. 8. Sistem menampilkan pesan berhasil.

- **Sub Flows:**
  S-1: Menambah data 1. Administrator memilih tambah data. 2. Administrator mengisi dan menyimpan data baru.  S-2: Mengubah data 1. Administrator memilih data yang tersedia. 2. Administrator mengubah data. 3. Administrator menyimpan perubahan.

- **Alternate Flows:**
  A-1: Data tidak valid 1. Sistem menampilkan informasi kesalahan. 2. Administrator memperbaiki data sebelum menyimpan kembali.

---

## UC-09: Mengelola akun dan role

- **Aktor:** Administrator
- **Trigger:** Terdapat pengguna baru, perubahan data pengguna, atau perubahan role.
- **Preconditions:** Administrator telah berhasil login dan memiliki hak akses administratif.
- **Postconditions:** Data akun atau role diperbarui sesuai tindakan Administrator.
- **Normal Course (Main Flow):**
  1. Administrator membuka fitur pengelolaan akun. 2. Sistem menampilkan daftar akun yang tersedia. 3. Administrator memilih tindakan pengelolaan akun atau role. 4. Administrator mengisi atau memperbarui data yang diperlukan. 5. Administrator menyimpan perubahan. 6. Sistem memvalidasi dan menyimpan data. 7. Sistem menampilkan pesan berhasil.

- **Sub Flows:**
  S-1: Menambah akun 1. Administrator memilih tambah akun. 2. Administrator mengisi data akun dan memilih role. 3. Administrator menyimpan akun.  S-2: Mengubah akun atau role 1. Administrator memilih akun. 2. Administrator mengubah data atau role. 3. Administrator menyimpan perubahan.

- **Alternate Flows:**
  A-1: Data akun tidak valid atau tidak lengkap 1. Sistem menampilkan pesan kesalahan. 2. Administrator memperbaiki data sebelum menyimpan kembali.

---

## UC-10: Melihat dashboard dan detail kejadian

- **Aktor:** Petugas Penyusun Laporan, Administrator
- **Trigger:** Aktor membutuhkan informasi kejadian untuk penyusunan laporan.
- **Preconditions:** Aktor telah berhasil login dan memiliki hak akses untuk melihat dashboard serta detail kejadian.
- **Postconditions:** Aktor dapat melihat informasi yang dibutuhkan tanpa mengubah data kejadian.
- **Normal Course (Main Flow):**
  1. Aktor membuka dashboard. 2. Sistem menampilkan informasi atau ringkasan kejadian yang tersedia. 3. Aktor memilih kejadian yang ingin diperiksa. 4. Sistem menampilkan detail kejadian dalam mode baca saja.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Data tidak tersedia 1. Sistem tidak menemukan data kejadian yang sesuai. 2. Sistem menampilkan informasi bahwa data tidak tersedia.

---

## UC-11: Menyusun laporan harian

- **Aktor:** Petugas Penyusun Laporan, Administrator
- **Trigger:** Aktor perlu menyiapkan laporan harian kebencanaan.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Data kejadian valid yang memenuhi aturan pelaporan tersedia untuk periode yang dipilih.
- **Postconditions:** Draf laporan harian tersimpan dan dapat digunakan untuk proses ekspor sesuai hak akses.
- **Normal Course (Main Flow):**
  1. Aktor membuka fitur penyusunan laporan. 2. Aktor memilih periode laporan, misalnya rentang 24 jam. 3. Sistem menyaring data logbook berdasarkan periode dan aturan pelaporan yang berlaku. 4. Aktor meminta sistem membuat draf laporan. 5. Sistem menyusun dan menampilkan draf laporan. 6. Aktor meninjau format dan narasi draf. 7. Aktor mengedit narasi apabila diperlukan. 8. Aktor menyimpan draf. 9. Sistem menyimpan draf laporan dan menampilkan pesan berhasil.

- **Sub Flows:**
  S-1: Mengedit narasi draf 1. Jika hasil tinjauan perlu diperbaiki, aktor memilih bagian narasi yang akan diubah. 2. Aktor memperbarui narasi. 3. Aktor menyimpan perubahan.

- **Alternate Flows:**
  A-1: Tidak ada data yang memenuhi kriteria 1. Sistem menampilkan informasi bahwa data untuk periode tersebut tidak tersedia atau tidak memenuhi kriteria. 2. Aktor dapat memilih periode lain.

---

## UC-12: Mengunduh laporan Word

- **Aktor:** Petugas Penyusun Laporan, Administrator
- **Trigger:** Aktor memerlukan berkas laporan Word untuk digunakan atau ditinjau lebih lanjut.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Data atau draf laporan yang akan diekspor tersedia.
- **Postconditions:** Berkas laporan Word tersedia untuk diunduh oleh aktor.
- **Normal Course (Main Flow):**
  1. Aktor membuka Pusat Ekspor. 2. Sistem menampilkan pilihan laporan yang tersedia. 3. Aktor memilih laporan atau periode yang akan diekspor. 4. Aktor memilih unduh laporan Word. 5. Sistem menyiapkan berkas .docx. 6. Sistem memulai pengunduhan berkas.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Laporan tidak tersedia 1. Sistem tidak menemukan laporan atau data untuk pilihan aktor. 2. Sistem menampilkan informasi bahwa laporan tidak tersedia untuk diunduh.

---

## UC-13: Menyalin format laporan WhatsApp

- **Aktor:** Petugas Penyusun Laporan, Administrator
- **Trigger:** Aktor membutuhkan teks laporan dalam format WhatsApp.
- **Preconditions:** 1. Aktor telah berhasil login dan memiliki hak akses. 2. Data laporan atau periode yang dibutuhkan tersedia.
- **Postconditions:** Teks laporan tersedia untuk ditempel oleh aktor. Sistem tidak otomatis mengirimkan pesan WhatsApp.
- **Normal Course (Main Flow):**
  1. Aktor membuka Pusat Ekspor atau fitur format laporan yang tersedia. 2. Aktor memilih laporan atau periode yang dibutuhkan. 3. Aktor memilih format WhatsApp. 4. Sistem menampilkan atau menyiapkan teks laporan. 5. Aktor memilih tindakan salin. 6. Sistem menyalin teks dan menampilkan informasi hasil tindakan.

- **Sub Flows:**
  Tidak ada.

- **Alternate Flows:**
  A-1: Data laporan tidak tersedia 1. Sistem menampilkan informasi bahwa teks laporan belum dapat disiapkan. 2. Aktor dapat memilih laporan atau periode lain.

---

