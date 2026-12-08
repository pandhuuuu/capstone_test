import os
import re
import requests
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

output_dir = os.path.join(os.path.dirname(__file__), 'docs', 'capstone', 'diagrams', 'sequence')
os.makedirs(output_dir, exist_ok=True)

PUML_COMMON_STYLE = """
skinparam BackgroundColor #ffffff
skinparam Shadowing true
skinparam DefaultFontName "Segoe UI"
skinparam DefaultFontSize 11
skinparam DefaultFontColor #1e293b
skinparam RoundCorner 6
skinparam ArrowColor #334155
skinparam ArrowThickness 1.3
skinparam ArrowFontSize 10
skinparam SequenceLifeLineBackgroundColor #ffffff
skinparam SequenceLifeLineBorderColor #2563eb
skinparam SequenceParticipantBackgroundColor #f8fafc
skinparam SequenceParticipantBorderColor #1e293b
skinparam SequenceParticipantBorderThickness 1.3
skinparam SequenceParticipantFontSize 11
skinparam SequenceParticipantFontStyle bold
skinparam SequenceGroupBackgroundColor #f8fafc
skinparam SequenceGroupBorderColor #64748b
skinparam SequenceGroupHeaderFontColor #0f172a
skinparam SequenceGroupHeaderFontStyle bold
skinparam NoteBackgroundColor #fef9c3
skinparam NoteBorderColor #ca8a04
skinparam NoteFontColor #854d0e
"""

DIAGRAMS = {
    "UC-01": {
        "title": "UC-01: Menjalankan Scraping Melalui Sync Now",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-01 MENJALANKAN SCRAPING MELALUI SYNC NOW\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Dasbor Pemantauan\\n(:DashboardView)" as UI #ffffff
control "Ingestion Controller\\n(:IngestionController)" as Ctrl #eff6ff
control "Live Sync Pipeline\\n(:LiveSyncPipeline)" as Pipeline #f0fdf4
participant "External Sources\\n(RSS, BMKG, USGS)" as External #fef3c7
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Halaman Pemantauan Berita & Klik [🔄 Sync Now]
activate UI

UI -> Ctrl : POST /api/ingestion/sync-now/
activate Ctrl

Ctrl -> Pipeline : run_live_ingestion_pipeline()
activate Pipeline

Pipeline -> External : Request Feed Berita & Data Kegempaan
activate External
External --> Pipeline : Berkas Berita XML/JSON Multi-Kanal
deactivate External

Pipeline -> Pipeline : Ekstraksi Entitas & Filter Gempa Darat M>=4.5
Pipeline -> DB : SELECT master_wilayah (Kemendagri Hierarchy)
activate DB
DB --> Pipeline : Master Wilayah Provinsi / Kab / Kota
deactivate DB

Pipeline -> DB : INSERT INTO berita_bencana (status='PENDING', is_read=False)
activate DB
DB --> Pipeline : Records Tersimpan (ID Berita)
deactivate DB

Pipeline --> Ctrl : Ringkasan Hasil Scraping (Total: N Berita Baru)
deactivate Pipeline

Ctrl --> UI : 200 OK JSON (success=True, count=N, status='PENDING')
deactivate Ctrl

UI --> User : Tampilkan Notifikasi Sinkronisasi Berhasil & Muat Ulang Antrean Berita
deactivate UI

@enduml"""
    },

    "UC-02": {
        "title": "UC-02: Menambahkan Kejadian Manual",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-02 MENAMBAHKAN KEJADIAN MANUAL\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Form Kejadian Manual\\n(:ManualEventFormView)" as UI #ffffff
control "Disaster Event Controller\\n(:DisasterEventController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Formulir Tambah Kejadian Manual
activate UI
UI --> User : Tampilkan Form 5 Blok Kejadian (Tanggal, Jenis, Wilayah, Korban, Kerusakan)
deactivate UI

User -> UI : Isi Data Kejadian BPBD & Klik [💾 Simpan Kejadian]
activate UI

UI -> Ctrl : POST /api/disasters/manual-create/ (payload data)
activate Ctrl

Ctrl -> Ctrl : Validasi Kelengkapan Field Wajib (Tanggal, Jenis, Lokasi)

alt Data Wajib Lengkap & Valid
  Ctrl -> DB : INSERT INTO kejadian_bencana (status='PENDING', sumber='MANUAL_BPBD')
  activate DB
  DB --> Ctrl : Event ID Tersimpan
  deactivate DB

  Ctrl -> DB : INSERT INTO audit_log (action='CREATE_MANUAL', user=User)
  activate DB
  DB --> Ctrl : Log Audit Recorded
  deactivate DB

  Ctrl --> UI : 201 Created (Kejadian Berhasil Disimpan, Perlu Diverifikasi)
  UI --> User : Tampilkan Pesan Sukses & Arahkan ke Antrean Verifikasi
else Data Wajib Belum Lengkap [Alternate Flow A-1]
  Ctrl --> UI : 400 Bad Request (Pesan Kesalahan Field Belum Diisi)
  UI --> User : Tampilkan Peringatan Validasi (User Melengkapi Data Kembali)
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-03": {
        "title": "UC-03: Memverifikasi Berita/Kejadian dan Memperbarui Status",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-03 MEMVERIFIKASI BERITA & MEMPERBARUI STATUS\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Modal Verifikasi 5 Blok\\n(:VerificationModalView)" as UI #ffffff
control "Verification Controller\\n(:VerificationController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Berita Status Pending & Klik [🔍 Verifikasi]
activate UI

UI -> Ctrl : GET /api/disasters/event/{'{'}id{'}'}/detail/
activate Ctrl
Ctrl -> DB : SELECT berita_bencana JOIN master_wilayah WHERE id={'{'}id{'}'}
activate DB
DB --> Ctrl : Data Metadata Awal Berita
deactivate DB
Ctrl --> UI : Tampilkan Modal Form Verifikasi 5 Blok
deactivate Ctrl
UI --> User : Tampilkan Rincian Berita & Isian 5 Blok

note over User
  Aktor memeriksa rincian informasi dan dapat
  menghubungi BPBD (via Telp/WA) untuk konfirmasi faktual
end note

alt Verifikasi Dinyatakan VALID
  User -> UI : Lengkapi 5 Blok & Klik [✅ Simpan & Verifikasi Valid]
  UI -> Ctrl : POST /api/disasters/event/{'{'}id{'}'}/verify/ (status='TERVERIFIKASI')
  activate Ctrl

  Ctrl -> DB : UPDATE berita_bencana SET status='TERVERIFIKASI'
  activate DB
  DB --> Ctrl : OK
  deactivate DB

  Ctrl -> DB : INSERT INTO kejadian_bencana (status='VALID', masuk_logbook=True)
  activate DB
  DB --> Ctrl : Record Logbook Tersimpan
  deactivate DB

  Ctrl -> DB : INSERT INTO audit_log (action='VERIFIED', actor=User)
  activate DB
  DB --> Ctrl : Audit Recorded
  deactivate DB

  Ctrl --> UI : 200 OK (Data Valid Berhasil Masuk Logbook)
  deactivate Ctrl
  UI --> User : Tampilkan Pesan Sukses & Pindahkan ke Tab Terverifikasi

else Berita Dinyatakan HOAKS [Alternate Flow A-2]
  User -> UI : Pilih [❌ Tandai Sebagai Hoaks]
  UI -> Ctrl : POST /api/disasters/event/{'{'}id{'}'}/mark-hoax/ (alasan='DISINFORMASI')
  activate Ctrl
  Ctrl -> DB : UPDATE berita_bencana SET status='HOAKS', is_hoax=True
  activate DB
  DB --> Ctrl : Status Updated
  deactivate DB
  Ctrl -> DB : INSERT INTO audit_log (action='MARK_HOAX', actor=User)
  activate DB
  DB --> Ctrl : Log Recorded
  deactivate DB
  Ctrl --> UI : 200 OK (Berita Diarsipkan Sebagai Hoaks)
  deactivate Ctrl
  UI --> User : Tampilkan Notifikasi & Pindahkan ke Tab Hoaks

else Informasi Belum Pasti [Alternate Flow A-1]
  User -> UI : Tutup Modal / Simpan Catatan Sementara
  UI --> User : Data Tetap Berstatus PENDING (Belum Masuk Logbook)
end

deactivate UI

@enduml"""
    },

    "UC-04": {
        "title": "UC-04: Mengoreksi Data Kejadian",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-04 MENGOREKSI DATA KEJADIAN\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Form Koreksi Kejadian\\n(:EditEventModalView)" as UI #ffffff
control "Disaster Event Controller\\n(:DisasterEventController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Daftar Kejadian & Klik [✏️ Edit / Koreksi Data]
activate UI

UI -> Ctrl : GET /api/disasters/event/{'{'}id{'}'}/edit/
activate Ctrl
Ctrl -> DB : SELECT kejadian_bencana WHERE id={'{'}id{'}'}
activate DB
DB --> Ctrl : Record Kejadian Eksisting
deactivate DB
Ctrl --> UI : Render Form Koreksi dengan Data Eksisting
deactivate Ctrl
UI --> User : Tampilkan Form Isian Koreksi (Lokasi, Dampak, Kerusakan)
deactivate UI

User -> UI : Ubah Nilai Metadata & Klik [💾 Simpan Perubahan]
activate UI

UI -> Ctrl : PUT /api/disasters/event/{'{'}id{'}'}/update/ (data_koreksi)
activate Ctrl

Ctrl -> Ctrl : Validasi Format Nilai Koreksi

alt Data Valid
  Ctrl -> DB : UPDATE kejadian_bencana SET metadata=new_data, updated_at=NOW()
  activate DB
  DB --> Ctrl : Update Berhasil
  deactivate DB

  Ctrl -> DB : INSERT INTO audit_log (action='EDIT_EVENT', changes=diff_data, user=User)
  activate DB
  DB --> Ctrl : Audit Recorded
  deactivate DB

  Ctrl --> UI : 200 OK (Data Kejadian Berhasil Diperbarui)
  UI --> User : Tampilkan Pesan Sukses & Perbarui Tampilan Rincian
else Data Koreksi Tidak Valid [Alternate Flow A-1]
  Ctrl --> UI : 422 Unprocessable Entity (Detail Field Tidak Sesuai)
  UI --> User : Tampilkan Pesan Kesalahan (User Memperbaiki Isian)
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-05": {
        "title": "UC-05: Menggabungkan Berita Duplikat",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-05 MENGGABUNGKAN BERITA DUPLIKAT\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Modal Penggabungan\\n(:MergeDuplicateModal)" as UI #ffffff
control "Deduplication Engine\\n(:DeduplicationController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Daftar Berita & Pilih Berita Berindikasi Duplikat
activate UI

UI -> Ctrl : GET /api/dedup/candidates/?ids=101,102
activate Ctrl
Ctrl -> DB : SELECT berita_bencana WHERE id IN (101, 102)
activate DB
DB --> Ctrl : Rekaman Berita Terpilih
deactivate DB
Ctrl --> UI : Tampilkan Perbandingan Isi & Skor Kemiripan NLP
deactivate Ctrl
UI --> User : Tampilkan Layar Komparasi Berita Berdampingan

User -> User : Bandingkan Konten Berita & Konfirmasi Duplikasi

alt Konfirmasi Penggabungan Valid
  User -> UI : Pilih Berita Utama (Lead) & Klik [🔗 Gabungkan Berita]
  UI -> Ctrl : POST /api/dedup/merge/ (lead_id=101, child_id=102)
  activate Ctrl

  Ctrl -> DB : UPDATE berita_bencana SET master_source_id=101, is_duplicate=True WHERE id=102
  activate DB
  DB --> Ctrl : Relasi Duplikat Berhasil Dibuat
  deactivate DB

  Ctrl -> DB : INSERT INTO audit_log (action='MERGE_DUPLICATE', lead=101, merged=102, user=User)
  activate DB
  DB --> Ctrl : Log Audit Recorded
  deactivate DB

  Ctrl --> UI : 200 OK (Berita Berhasil Digabung ke Induk Tunggal)
  deactivate Ctrl
  UI --> User : Tampilkan Notifikasi Sukses & Perbarui Daftar Jadi 1 Entri Terkonsolidasi

else Berita Ternyata Bukan Duplikat [Alternate Flow A-1]
  User -> UI : Klik [Batal / Bukan Duplikat]
  UI --> User : Proses Penggabungan Dibatalkan (Berita Tetap Terpisah)
end

deactivate UI

@enduml"""
    },

    "UC-06": {
        "title": "UC-06: Melihat Logbook dan Detail Kejadian",
        "actor": 'actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-06 MELIHAT LOGBOOK DAN DETAIL KEJADIAN\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Verifikasi & Administrator</color></size>

actor "Petugas Verifikasi /\\nAdministrator" as User #e0f2fe
boundary "Halaman Logbook\\n(:LogbookView)" as UI #ffffff
control "Logbook Controller\\n(:LogbookController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Menu Logbook Bencana
activate UI

UI -> Ctrl : GET /api/logbook/list/?status=VALID
activate Ctrl

Ctrl -> DB : SELECT kejadian_bencana WHERE status='VALID' ORDER BY waktu_kejadian DESC
activate DB
DB --> Ctrl : Kumpulan Data Kejadian Valid
deactivate DB

alt Kejadian Valid Ditemukan
  Ctrl --> UI : 200 OK (Daftar Kejadian Logbook Resmi)
  UI --> User : Tampilkan Tabel Logbook Resmi Kejadian Bencana
  
  User -> UI : Klik Salah Satu Baris Kejadian
  UI -> Ctrl : GET /api/logbook/detail/{'{'}id{'}'}/
  Ctrl -> DB : SELECT kejadian_bencana JOIN audit_log WHERE id={'{'}id{'}'}
  activate DB
  DB --> Ctrl : Detail Lengkap & Riwayat Audit Logbook
  deactivate DB
  Ctrl --> UI : 200 OK (Detail Kejadian & Jejak Rekam)
  UI --> User : Tampilkan Halaman Detail Rincian Kejadian (Tanpa Mengubah Data)

else Data Logbook Kosong [Alternate Flow A-1]
  Ctrl --> UI : 200 OK (records=[])
  UI --> User : Tampilkan Informasi "Belum ada kejadian valid pada periode ini"
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-07": {
        "title": "UC-07: Mengunci dan Membuka Siklus 24 Jam",
        "actor": 'actor "Administrator" as Admin #fee2e2',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-07 MENGUNCI DAN MEMBUKA SIKLUS 24 JAM\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Administrator</color></size>

actor "Administrator" as Admin #fee2e2
boundary "Pengelolaan Siklus\\n(:SiklusManagementUI)" as UI #ffffff
control "Siklus Controller\\n(:SiklusController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

Admin -> UI : Buka Menu Pengelolaan Siklus 24 Jam
activate UI

UI -> Ctrl : GET /api/siklus/list/
activate Ctrl
Ctrl -> DB : SELECT siklus_harian ORDER BY tanggal DESC
activate DB
DB --> Ctrl : Daftar Rekaman Siklus Harian Beserta Statusnya
deactivate DB
Ctrl --> UI : Tampilkan Tabel Siklus (Terbuka / Terkunci)
deactivate Ctrl
UI --> Admin : Tampilkan Daftar Siklus 24 Jam Operasional

Admin -> UI : Pilih Siklus Target & Pilih Aksi (Kunci / Buka Kembali)
activate UI
UI --> Admin : Tampilkan Dialog Konfirmasi Tindakan Otoritas Admin
deactivate UI

Admin -> UI : Konfirmasi Tindakan
activate UI

alt Aksi KUNCI SIKLUS (Lock Snapshot) [Sub Flow S-1]
  UI -> Ctrl : POST /api/siklus/{'{'}kode{'}'}/lock/
  activate Ctrl
  Ctrl -> DB : UPDATE siklus_harian SET status='LOCKED', locked_at=NOW(), locked_by=Admin
  activate DB
  DB --> Ctrl : Siklus Terkunci
  deactivate DB
  Ctrl -> DB : INSERT INTO audit_log (action='LOCK_CYCLE', siklus=kode, user=Admin)
  activate DB
  DB --> Ctrl : Audit Recorded
  deactivate DB
  Ctrl --> UI : 200 OK (Siklus Berhasil Dikunci - Data Dibekukan dari Mutasi)
  UI --> Admin : Tampilkan Badge Terkunci & Notifikasi Keberhasilan

else Aksi BUKA KEMBALI SIKLUS (Unlock) [Sub Flow S-2]
  UI -> Ctrl : POST /api/siklus/{'{'}kode{'}'}/unlock/
  activate Ctrl
  Ctrl -> DB : UPDATE siklus_harian SET status='OPEN', unlocked_at=NOW(), unlocked_by=Admin
  activate DB
  DB --> Ctrl : Siklus Terbuka
  deactivate DB
  Ctrl -> DB : INSERT INTO audit_log (action='UNLOCK_CYCLE', siklus=kode, user=Admin)
  activate DB
  DB --> Ctrl : Audit Recorded
  deactivate DB
  Ctrl --> UI : 200 OK (Siklus Dibuka Kembali untuk Pembaruan Data)
  UI --> Admin : Tampilkan Badge Terbuka & Notifikasi Keberhasilan

else Kegagalan Operasi Sistem [Alternate Flow A-1]
  Ctrl --> UI : 500 Internal Error (Gagal Memperbarui Status Siklus)
  UI --> Admin : Tampilkan Pesan Galat (Status Sebelumnya Tetap Berlaku)
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-08": {
        "title": "UC-08: Mengelola Pengaturan dan Master Data",
        "actor": 'actor "Administrator" as Admin #fee2e2',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-08 MENGELOLA PENGATURAN DAN MASTER DATA\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Administrator</color></size>

actor "Administrator" as Admin #fee2e2
boundary "Django Admin UI\\n(:AdminMasterDataView)" as UI #ffffff
control "Admin Controller\\n(:ModelAdminController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

Admin -> UI : Buka Portal Django Admin (/admin/) & Pilih Master Data (Wilayah / Sumber)
activate UI

UI -> Ctrl : GET /admin/disasters/masterwilayah/
activate Ctrl
Ctrl -> DB : SELECT master_wilayah LIMIT 100
activate DB
DB --> Ctrl : Data Master Wilayah Kemendagri
deactivate DB
Ctrl --> UI : Tampilkan Tabel Master Data
deactivate Ctrl
UI --> Admin : Tampilkan Halaman Pengelolaan Data Acuan

alt Tambah Data Baru [Sub Flow S-1]
  Admin -> UI : Klik [Tambah Master Data], Masukkan Form & Simpan
  UI -> Ctrl : POST /admin/disasters/masterwilayah/add/ (payload)
  activate Ctrl
  Ctrl -> Ctrl : Validasi Format Kode Wilayah Kemendagri
  Ctrl -> DB : INSERT INTO master_wilayah (kode, provinsi, kabupaten, status_aktif=True)
  activate DB
  DB --> Ctrl : Record Berhasil Ditambahkan
  deactivate DB
  Ctrl --> UI : 302 Redirect (Pesan Berhasil: Data Berhasil Ditambahkan)
  UI --> Admin : Tampilkan Notifikasi Sukses & Muat Ulang Daftar

else Ubah Data Eksisting [Sub Flow S-2]
  Admin -> UI : Pilih Baris Data, Perbaiki Isian & Simpan
  UI -> Ctrl : POST /admin/disasters/masterwilayah/{'{'}id{'}'}/change/ (payload)
  activate Ctrl
  Ctrl -> DB : UPDATE master_wilayah SET nama=new_val WHERE id={'{'}id{'}'}
  activate DB
  DB --> Ctrl : Update Berhasil
  deactivate DB
  Ctrl --> UI : 302 Redirect (Perubahan Berhasil Disimpan)
  UI --> Admin : Tampilkan Notifikasi Sukses Pembaruan

else Data Masukan Tidak Valid [Alternate Flow A-1]
  Ctrl --> UI : Form Error (Kode Wilayah Duplikat atau Format Keliru)
  UI --> Admin : Tampilkan Pesan Kesalahan Validasi di Formulir
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-09": {
        "title": "UC-09: Mengelola Akun dan Role",
        "actor": 'actor "Administrator" as Admin #fee2e2',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-09 MENGELOLA AKUN DAN ROLE\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Administrator</color></size>

actor "Administrator" as Admin #fee2e2
boundary "Pengelolaan Akun & Role\\n(:UserManagementView)" as UI #ffffff
control "Auth RBAC Controller\\n(:AuthAdminController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

Admin -> UI : Buka Menu Pengelolaan Akun Pengguna (/admin/auth/user/)
activate UI

UI -> Ctrl : GET /admin/auth/user/
activate Ctrl
Ctrl -> DB : SELECT auth_user JOIN auth_group
activate DB
DB --> Ctrl : Daftar Pengguna & Penugasan Role (TIM_PIKET, TIM_LAPORAN, ADMIN)
deactivate DB
Ctrl --> UI : Tampilkan Tabel Pengguna Sistem
deactivate Ctrl
UI --> Admin : Tampilkan Daftar Akun dan Role Pengguna

alt Tambah Akun Baru [Sub Flow S-1]
  Admin -> UI : Klik [Tambah Pengguna], Masukkan Username, Email, Password, & Pilih Role
  UI -> Ctrl : POST /admin/auth/user/add/ (payload)
  activate Ctrl
  Ctrl -> Ctrl : Validasi Kredensial & Enkripsi Password (PBKDF2 SHA-256)
  Ctrl -> DB : INSERT INTO auth_user (username, password_hash, email, is_active=True)
  activate DB
  DB --> Ctrl : User ID Baru
  deactivate DB
  Ctrl -> DB : INSERT INTO auth_user_groups (user_id, group_id)
  activate DB
  DB --> Ctrl : Role Assigned
  deactivate DB
  Ctrl --> UI : 302 Redirect (Akun Berhasil Dibuat)
  UI --> Admin : Tampilkan Pesan Sukses Pembuatan Akun Baru

else Ubah Data Akun atau Role [Sub Flow S-2]
  Admin -> UI : Pilih Akun, Ubah Status Aktif / Penugasan Grup Role & Simpan
  UI -> Ctrl : POST /admin/auth/user/{'{'}id{'}'}/change/
  activate Ctrl
  Ctrl -> DB : UPDATE auth_user & auth_user_groups WHERE id={'{'}id{'}'}
  activate DB
  DB --> Ctrl : OK
  deactivate DB
  Ctrl --> UI : 302 Redirect (Perubahan Akun Berhasil Disimpan)
  UI --> Admin : Tampilkan Notifikasi Sukses Pembaruan Akun

else Kredensial Tidak Valid [Alternate Flow A-1]
  Ctrl --> UI : Form Error (Username Sudah Digunakan / Password Terlalu Pendek)
  UI --> Admin : Tampilkan Pesan Galat Validasi Pengguna
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-10": {
        "title": "UC-10: Melihat Dashboard dan Detail Kejadian",
        "actor": 'actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-10 MELIHAT DASHBOARD DAN DETAIL KEJADIAN\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Penyusun Laporan & Administrator</color></size>

actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7
boundary "Dasbor Pusdalops\\n(:DashboardReadOnlyView)" as UI #ffffff
control "Dashboard Controller\\n(:DashboardController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Dashboard Pemantauan Kejadian
activate UI

UI -> Ctrl : GET /dashboard/ (mode='READ_ONLY')
activate Ctrl

Ctrl -> DB : SELECT COUNT(*) FROM kejadian_bencana GROUP BY status
activate DB
DB --> Ctrl : Agregasi Statistik Ringkasan Kejadian
deactivate DB

Ctrl -> DB : SELECT * FROM kejadian_bencana ORDER BY waktu_kejadian DESC LIMIT 50
activate DB
DB --> Ctrl : Daftar Kejadian Bencana Terkini
deactivate DB

Ctrl --> UI : 200 OK (Render Ringkasan KPI & Feed Kejadian)
deactivate Ctrl
UI --> User : Tampilkan Dashboard Statistik & Daftar Kejadian (Mode Baca Saja)

User -> UI : Klik Salah Satu Kartu Kejadian untuk Melihat Rincian
activate UI
UI -> Ctrl : GET /disasters/event/{'{'}id{'}'}/read-only/
activate Ctrl
Ctrl -> DB : SELECT * FROM kejadian_bencana WHERE id={'{'}id{'}'}
activate DB
DB --> Ctrl : Rekaman Data Kejadian Terpilih
deactivate DB
Ctrl --> UI : 200 OK (Detail Kejadian Mode Baca Saja)
deactivate Ctrl
UI --> User : Tampilkan Detail Kejadian (Tanpa Akses Ubah / Koreksi)
deactivate UI

@enduml"""
    },

    "UC-11": {
        "title": "UC-11: Menyusun Laporan Harian",
        "actor": 'actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-11 MENYUSUN LAPORAN HARIAN\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Penyusun Laporan & Administrator</color></size>

actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7
boundary "Penyusunan Laporan\\n(:ReportDraftingView)" as UI #ffffff
control "Sitrep Controller\\n(:SitrepReportController)" as Ctrl #eff6ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Fitur Penyusunan Laporan & Pilih Periode Siklus 24 Jam
activate UI

UI -> Ctrl : GET /api/reports/draft-preview/?siklus={'{'}siklus_id{'}'}
activate Ctrl

Ctrl -> DB : SELECT * FROM kejadian_bencana WHERE siklus_id={'{'}siklus_id{'}'} AND status='VALID'
activate DB
DB --> Ctrl : Kumpulan Kejadian Valid Sesuai Kriteria Pelaporan
deactivate DB

alt Data Kejadian Valid Ditemukan
  Ctrl -> Ctrl : Agregasi Data per Klaster & Siapkan Narasi Draf Awal
  Ctrl --> UI : 200 OK (Draf Narasi Laporan Harian)
  UI --> User : Tampilkan Draf Laporan Harian di Antarmuka Editor

  opt Edit Narasi Draf [Sub Flow S-1]
    User -> UI : Perbaiki / Tambahkan Catatan Narasi Laporan
    User -> UI : Klik [💾 Simpan Draf Laporan]
    UI -> Ctrl : POST /api/reports/save-draft/ (payload narasi)
    Ctrl -> DB : INSERT / UPDATE laporan_harian (siklus_id, narasi_draft, updated_by=User)
    activate DB
    DB --> Ctrl : Draf Tersimpan
    deactivate DB
    Ctrl --> UI : 200 OK (Draf Laporan Berhasil Disimpan)
    UI --> User : Tampilkan Notifikasi Sukses & Simpan Status Siap Ekspor
  end

else Tidak Ada Data Memenuhi Kriteria [Alternate Flow A-1]
  Ctrl --> UI : 200 OK (data_count=0)
  UI --> User : Tampilkan Informasi "Data untuk periode ini belum tersedia / belum memenuhi kriteria"
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-12": {
        "title": "UC-12: Mengunduh Laporan Word",
        "actor": 'actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-12 MENGUNDUH LAPORAN WORD (.DOCX)\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Penyusun Laporan & Administrator</color></size>

actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7
boundary "Pusat Ekspor Laporan\\n(:ExportCenterView)" as UI #ffffff
control "Export Controller\\n(:ExportController)" as Ctrl #eff6ff
control "Docx Sitrep Generator\\n(:DocxSitrepGenerator)" as Generator #faf5ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Pusat Ekspor Laporan
activate UI

UI -> Ctrl : GET /export/center/
activate Ctrl
Ctrl -> DB : SELECT siklus_harian, laporan_harian ORDER BY tanggal DESC
activate DB
DB --> Ctrl : Daftar Laporan & Siklus yang Tersedia
deactivate DB
Ctrl --> UI : Tampilkan Pilihan Periode Laporan
deactivate Ctrl
UI --> User : Tampilkan Antarmuka Pusat Ekspor Dokumen

User -> UI : Pilih Periode & Klik [📄 Unduh Laporan Word]
activate UI

UI -> Ctrl : GET /export/docx/?siklus={'{'}siklus_id{'}'}
activate Ctrl

Ctrl -> DB : SELECT kejadian_bencana WHERE siklus_id={'{'}siklus_id{'}'} AND status='VALID'
activate DB
DB --> Ctrl : Data Terkurasi Kejadian Bencana
deactivate DB

alt Data Laporan Siap Diekspor
  Ctrl -> Generator : generate_bnpb_docx(kejadian_list, siklus_info)
  activate Generator
  Generator -> Generator : Format Standar Tata Naskah Dinas BNPB (Tabel 5 Blok, Kop Surat, Rekapitulasi)
  Generator --> Ctrl : Berkas Binary File (.docx)
  deactivate Generator

  Ctrl --> UI : 200 OK FileStream (Content-Type: application/vnd.openxmlformats-officedocument)
  UI --> User : Mulai Pengunduhan Berkas Otomatis (Lapsit_Bagian_A_BNPB.docx)

else Laporan Tidak Tersedia [Alternate Flow A-1]
  Ctrl --> UI : 404 Not Found (Data Laporan Belum Terbit untuk Periode Terpilih)
  UI --> User : Tampilkan Pesan Informasi "Laporan belum tersedia untuk diunduh"
end

deactivate Ctrl
deactivate UI

@enduml"""
    },

    "UC-13": {
        "title": "UC-13: Menyalin Format Laporan WhatsApp",
        "actor": 'actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7',
        "puml": f"""@startuml
{PUML_COMMON_STYLE}
autonumber
title SEQUENCE DIAGRAM: UC-13 MENYALIN FORMAT LAPORAN WHATSAPP\\n<size:10><color:#64748b>Standar: OMG UML 2.5.1 | Aktor: Petugas Penyusun Laporan & Administrator</color></size>

actor "Petugas Penyusun Laporan /\\nAdministrator" as User #dcfce7
boundary "Pusat Ekspor Laporan\\n(:ExportCenterView)" as UI #ffffff
control "Export Controller\\n(:ExportController)" as Ctrl #eff6ff
control "WA Summary Formatter\\n(:WhatsAppFormatter)" as Formatter #faf5ff
database "Basis Data\\n(:Django ORM)" as DB #fefce8

User -> UI : Buka Pusat Ekspor, Pilih Periode & Klik [📋 Format WhatsApp]
activate UI

UI -> Ctrl : GET /export/whatsapp/?siklus={'{'}siklus_id{'}'}
activate Ctrl

Ctrl -> DB : SELECT kejadian_bencana WHERE siklus_id={'{'}siklus_id{'}'} AND status='VALID'
activate DB
DB --> Ctrl : Data Kejadian Terverifikasi
deactivate DB

alt Data Laporan Tersedia
  Ctrl -> Formatter : format_wa_sitrep(kejadian_list, siklus_info)
  activate Formatter
  Formatter -> Formatter : Format Teks Siaran Komando (Emoji, Bold, Klaster Bencana, Rekap)
  Formatter --> Ctrl : String Teks Siaran WhatsApp Terstruktur
  deactivate Formatter

  Ctrl --> UI : 200 OK JSON ({{ text: wa_text }})
  deactivate Ctrl

  UI --> User : Tampilkan Kotak Tinjauan Teks WhatsApp & Aktifkan Tombol [Salin Teks]
  
  User -> UI : Klik [Salin ke Clipboard]
  UI -> UI : navigator.clipboard.writeText(wa_text)
  UI --> User : Tampilkan Alert "Teks Laporan Berhasil Disalin ke Clipboard"

else Data Belum Tersedia [Alternate Flow A-1]
  Ctrl --> UI : 404 Not Found (Data Belum Tersedia)
  UI --> User : Tampilkan Notifikasi "Teks laporan belum dapat disiapkan untuk periode ini"
end

deactivate UI

@enduml"""
    }
}

print(f"Total diagram yang akan dibuat: {len(DIAGRAMS)}")

# Setup Selenium Chrome Headless sekali untuk render semua PNG
print("Menginisialisasi Selenium Chrome Headless...")
opts = Options()
opts.add_argument('--headless=new')
opts.add_argument('--disable-gpu')
driver = webdriver.Chrome(options=opts)

report_records = []

for uc_id, data in DIAGRAMS.items():
    print(f"\nProcessing {uc_id}: {data['title']}...")
    puml_content = data['puml']
    
    # Simpan file PUML
    puml_filename = f"{uc_id}_Sequence_Diagram.puml"
    puml_path = os.path.join(output_dir, puml_filename)
    with open(puml_path, 'w', encoding='utf-8') as f:
        f.write(puml_content)
    
    # Render SVG via Kroki
    resp = requests.post("https://kroki.io/plantuml/svg", data=puml_content.encode('utf-8'), timeout=30)
    if resp.status_code == 200:
        svg_content = resp.text
        svg_filename = f"{uc_id}_Sequence_Diagram.svg"
        svg_path = os.path.join(output_dir, svg_filename)
        with open(svg_path, 'w', encoding='utf-8') as f:
            f.write(svg_content)
            
        # Render PNG via Selenium
        html_wrapper = f"""<!DOCTYPE html>
<html>
<head>
  <style>
    * {{ box-sizing: border-box; }}
    body, html {{
      margin: 0;
      padding: 20px;
      background: #ffffff;
      display: inline-block;
    }}
    svg {{
      display: block;
      margin: 0;
      padding: 0;
    }}
  </style>
</head>
<body>
  {svg_content}
</body>
</html>"""
        temp_html = os.path.join(output_dir, f"temp_{uc_id}.html")
        with open(temp_html, 'w', encoding='utf-8') as f:
            f.write(html_wrapper)
            
        driver.get(f"file:///{temp_html.replace(os.sep, '/')}")
        time.sleep(0.3)
        body = driver.find_element("tag name", "body")
        w = body.size['width']
        h = body.size['height']
        driver.set_window_size(max(w + 40, 1000), max(h + 40, 600))
        
        png_filename = f"{uc_id}_Sequence_Diagram.png"
        png_path = os.path.join(output_dir, png_filename)
        body.screenshot(png_path)
        
        if os.path.exists(temp_html):
            os.remove(temp_html)
            
        file_size = os.path.getsize(png_path)
        print(f"  [OK] PNG created: {png_filename} ({file_size} bytes)")
        report_records.append((uc_id, data['title'], puml_filename, svg_filename, png_filename, file_size))
    else:
        print(f"  [ERR] Failed Kroki render: {resp.status_code}")

driver.quit()

print("\n=== SEMUA 13 SEQUENCE DIAGRAM BERHASIL DIRENDER ===")
for r in report_records:
    print(f"{r[0]} | {r[1]} | {r[4]} ({r[5]} bytes)")

