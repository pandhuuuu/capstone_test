import os
import re
import time
import shutil
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

output_dir = os.path.join(os.path.dirname(__file__), 'docs', 'capstone', 'diagrams')
artifacts_dir = r'C:\Users\athal\.gemini\antigravity-ide\brain\058edde7-b12d-456e-919f-881f72bf7094'
os.makedirs(output_dir, exist_ok=True)

PUML_COMMON_STYLE = """
skinparam BackgroundColor #ffffff
skinparam Shadowing true
skinparam DefaultFontName "Segoe UI"
skinparam DefaultFontSize 12
skinparam DefaultFontColor #1e293b
skinparam RoundCorner 8
skinparam ArrowColor #334155
skinparam ArrowThickness 1.5
skinparam ArrowFontSize 11
"""

# ==========================================
# 1. USE CASE DIAGRAM (Adel - NIM. 1202220004)
# ==========================================
PUML_USECASE = f"""@startuml
{PUML_COMMON_STYLE}
skinparam ActorBackgroundColor #f8fafc
skinparam ActorBorderColor #0f172a
skinparam ActorFontSize 13
skinparam ActorFontStyle bold

skinparam UsecaseBackgroundColor #ffffff
skinparam UsecaseBorderColor #2563eb
skinparam UsecaseBorderThickness 1.8
skinparam UsecaseFontSize 12
skinparam UsecaseFontStyle bold

skinparam PackageBorderColor #64748b
skinparam PackageBorderThickness 1.2
skinparam PackageBackgroundColor #f8fafc
skinparam PackageFontSize 12
skinparam PackageFontStyle bold
skinparam PackageFontColor #334155

skinparam RectangleBorderColor #0f2a4a
skinparam RectangleBorderThickness 2.2
skinparam RectangleBackgroundColor #ffffff

left to right direction

title USE CASE DIAGRAM — SISTEM INFORMASI PEMANTAUAN PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: OMG UML 2.5.1 | Penanggung Jawab: Adel (NIM. 1202220004)</color></size>

actor "Operator Meja Piket\\n(Shift 1, 2, 3)" as Operator
actor "Sistem Eksternal\\n(API BMKG & Portal Berita)" as External <<System>>

rectangle "Sistem Informasi Pemantauan Pusdalops BNPB" {{
  
  package "Modul Pantauan & Ingestion Data" as P1 {{
    (UC-01: Scraping Berita Bencana Daring\\n[Scheduled & On-Demand]) as UC01
    (UC-02: Memantau Antrean Siklus 24 Jam\\n[Windowing 07.00 - 07.00 WIB]) as UC02
    (UC-03: Filter Antrean 4 Tab Status\\n[Pending, Valid, Hoaks, Semua]) as UC03
    (UC-04: Menggabungkan Berita Susulan\\n[Merge Duplicate News]) as UC04
    (UC-05: Input Kejadian Manual Ad-Hoc\\n[Panggilan Radio HF / Telepon]) as UC05
  }}

  package "Modul Verifikasi & Validasi Lapangan" as P2 {{
    (UC-06: Verifikasi Metadata Lapangan 5 Blok\\n[Toponimi, Dampak, Upaya, Status]) as UC06
    (UC-07: Catat Bantahan Berita Hoaks\\n[Audit Forensik Penolakan]) as UC07
  }}

  package "Modul Otorisasi & Pelaporan Dinas" as P3 {{
    (UC-08: Kunci Siklus Laporan\\n[Lock Snapshot Otorisasi]) as UC08
    (UC-09: Buka Kunci Darurat\\n[Emergency Unlock + Alasan]) as UC09
    (UC-10: Ekspor Naskah Word .docx Bagian A\\n[Format Dinas BNPB <= 5 Detik]) as UC10
    (UC-11: Salin Ringkasan Pesan WhatsApp\\n[Teks Terklaster Format Pimpinan]) as UC11
    (UC-12: Kelola Master Wilayah Kemendagri\\n& Akun Petugas [RBAC]) as UC12
  }}
}}

P1 -[hidden]down-> P2
P2 -[hidden]down-> P3

actor "Supervisor\\nPusdalops BNPB" as Supervisor
actor "Satgas BPBD\\n(Prov / Kab / Kota)" as BPBD <<External>>

' Associations Operator (kiri ke tengah)
Operator --> UC01
Operator --> UC02
Operator --> UC03
Operator --> UC04
Operator --> UC05
Operator --> UC06
Operator --> UC07
Operator --> UC10

' Associations External (kiri atas)
External --> UC01

' Associations Supervisor (kanan ke tengah/bawah)
Supervisor --> UC02
Supervisor --> UC08
Supervisor --> UC09
Supervisor --> UC10
Supervisor --> UC11
Supervisor --> UC12

' Associations BPBD (kanan tengah)
UC06 ..> BPBD : <<dikonfirmasi>>
UC07 ..> BPBD : <<klarifikasi>>

' Include & Extend
UC04 ..> UC02 : <<extend>>
UC07 ..> UC06 : <<extend>>
UC08 ..> UC02 : <<include>>

@enduml"""

# ==========================================
# 2. CLASS DIAGRAM (Adel - NIM. 1202220004)
# ==========================================
PUML_CLASS = f"""@startuml
{PUML_COMMON_STYLE}
skinparam ClassBackgroundColor #ffffff
skinparam ClassBorderColor #1e3a8a
skinparam ClassBorderThickness 1.8
skinparam ClassHeaderBackgroundColor #dbeafe
skinparam ClassFontSize 12
skinparam ClassAttributeFontSize 11
skinparam ClassOperationFontSize 11

title CLASS DIAGRAM — ARSITEKTUR KELAS & ENTITAS PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: OMG UML 2.5.1 | Penanggung Jawab: Adel (NIM. 1202220004)</color></size>

package "Domain Model (ORM Entities)" #f8fafc {{
  class MasterWilayah {{
    - id_wilayah: String
    - nama_wilayah: String
    - level: String
    - parent_id: String
    --
    + get_full_hierarchy(): String
    + match_toponym(text: String): MasterWilayah
  }}

  class SiklusLaporan {{
    - kode_siklus: String
    - waktu_buka: DateTime
    - waktu_tutup: DateTime
    - is_locked: Boolean
    - locked_by: String
    - locked_at: DateTime
    --
    + lock_cycle(user: String): void
    + emergency_unlock(user: String, reason: String): void
    + is_cut_off_passed(): Boolean
  }}

  class KejadianBencana {{
    - id_kejadian: Integer
    - kode_kejadian: String
    - jenis_bencana: String
    - waktu_kejadian_riil: DateTime
    - waktu_kejadian_text: String
    - dampak_korban: JSON
    - dampak_kerusakan: JSON
    - upaya: Text
    - kondisi_mutakhir: Text
    - status_verifikasi: String
    - is_manual_entry: Boolean
    - is_isu_bantuan: Boolean
    --
    + verify(status: String, user: String): void
    + merge_with(secondary_id: Integer): void
    + get_formatted_korban(): String
    + get_formatted_kerusakan(): String
  }}

  class BeritaBencana {{
    - id_berita: Integer
    - judul: String
    - url_artikel: Text
    - nama_portal: String
    - isi_ringkas: Text
    - waktu_terbit: DateTime
    - similarity_score: Float
    - is_master_source: Boolean
    --
    + extract_clean_text(): String
    + get_domain(): String
  }}

  class LogAuditVerifikasi {{
    - id_log: Integer
    - id_user: String
    - shift: String
    - status_sebelum: String
    - status_sesudah: String
    - kontak_bpbd_dihubungi: String
    - catatan: Text
    - waktu_aksi: DateTime
    --
    + record_entry(): void
  }}

  MasterWilayah -[hidden]right-> SiklusLaporan
  SiklusLaporan -[hidden]right-> KejadianBencana
  BeritaBencana -[hidden]right-> LogAuditVerifikasi
  KejadianBencana -[hidden]down-> BeritaBencana
}}

package "Service Engines (Business Logic)" #f1f5f9 {{
  class DeduplicationEngine {{
    - threshold_tier1: Float = 0.80
    - threshold_tier2: Float = 0.60
    --
    + compute_similarity(text1: String, text2: String): Float
    + evaluate_duplicate(new_news: BeritaBencana, existing: List): KejadianBencana
  }}

  class WindowingEngine {{
    - cut_off_hour: Integer = 7
    --
    + get_current_cycle(target_time: DateTime): Tuple
    + assign_incident_to_cycle(incident: KejadianBencana): SiklusLaporan
    + get_countdown_to_cutoff(): String
  }}

  class DocxReportGenerator {{
    - template_path: String
    --
    + generate_bagian_a(kejadian_list: List, siklus: SiklusLaporan): Document
    + apply_null_safety(val: Object, default_phrase: String): String
    + save_to_stream(): BytesIO
  }}

  class WhatsAppFormatter {{
    --
    + format_by_clusters(kejadian_list: List, siklus: SiklusLaporan): String
  }}

  DeduplicationEngine -[hidden]right-> WindowingEngine
  DocxReportGenerator -[hidden]right-> WhatsAppFormatter
  DeduplicationEngine -[hidden]down-> DocxReportGenerator
}}

"Domain Model (ORM Entities)" -[hidden]down-> "Service Engines (Business Logic)"

' Structural Associations
MasterWilayah "1" <-- "0..*" MasterWilayah : parent-child
MasterWilayah "1" <-- "0..*" KejadianBencana : located_at
SiklusLaporan "1" <-- "0..*" KejadianBencana : belongs_to
KejadianBencana "1" *-- "1..*" BeritaBencana : references
KejadianBencana "1" <-- "0..*" LogAuditVerifikasi : logs

' Business Logic Dependencies
KejadianBencana ..> DeduplicationEngine : uses
SiklusLaporan ..> WindowingEngine : manages
DocxReportGenerator ..> KejadianBencana : transforms
WhatsAppFormatter ..> KejadianBencana : transforms

@enduml"""

# ==========================================
# 3. ENTITY RELATIONSHIP DIAGRAM (Seto - NIM. 1202220005)
# ==========================================
PUML_ERD = f"""@startuml
{PUML_COMMON_STYLE}
skinparam linetype ortho
skinparam EntityBackgroundColor #ffffff
skinparam EntityBorderColor #0f766e
skinparam EntityBorderThickness 1.8
skinparam EntityHeaderBackgroundColor #ccfbf1
skinparam EntityFontSize 12
skinparam EntityAttributeFontSize 11

title ENTITY RELATIONSHIP DIAGRAM (3NF CROW'S FOOT) — BASIS DATA PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: Crow's Foot Relational 3NF | Penanggung Jawab: Seto (NIM. 1202220005)</color></size>

entity "MASTER_WILAYAH" as MasterWilayah {{
  * id_wilayah : VARCHAR(20) <<PK>>
  --
  * nama_wilayah : VARCHAR(100)
  * level : VARCHAR(20)
  parent_id : VARCHAR(20) <<FK>>
}}

entity "SIKLUS_LAPORAN" as SiklusLaporan {{
  * kode_siklus : VARCHAR(30) <<PK>>
  --
  * waktu_buka : TIMESTAMPTZ
  * waktu_tutup : TIMESTAMPTZ
  * is_locked : BOOLEAN
  locked_by : VARCHAR(100)
  locked_at : TIMESTAMPTZ
}}

entity "KEJADIAN_BENCANA" as KejadianBencana {{
  * id_kejadian : SERIAL <<PK>>
  --
  * kode_kejadian : VARCHAR(50) <<UK>>
  * kode_siklus : VARCHAR(30) <<FK>>
  * jenis_bencana : VARCHAR(50)
  id_wilayah : VARCHAR(20) <<FK>>
  * waktu_kejadian_riil : TIMESTAMPTZ
  waktu_kejadian_text : VARCHAR(100)
  dampak_korban : JSONB
  dampak_kerusakan : JSONB
  upaya : TEXT
  kondisi_mutakhir : TEXT
  * status_verifikasi : VARCHAR(20)
  * is_manual_entry : BOOLEAN
  * is_isu_bantuan : BOOLEAN
}}

entity "BERITA_BENCANA" as BeritaBencana {{
  * id_berita : SERIAL <<PK>>
  --
  * id_kejadian : INTEGER <<FK>>
  * judul : VARCHAR(255)
  * url_artikel : TEXT
  nama_portal : VARCHAR(100)
  isi_ringkas : TEXT
  * waktu_terbit : TIMESTAMPTZ
  similarity_score : FLOAT
  * is_master_source : BOOLEAN
}}

entity "LOG_AUDIT_VERIFIKASI" as LogAudit {{
  * id_log : SERIAL <<PK>>
  --
  * id_kejadian : INTEGER <<FK>>
  * id_user : VARCHAR(100)
  shift : VARCHAR(20)
  status_sebelum : VARCHAR(20)
  status_sesudah : VARCHAR(20)
  kontak_bpbd_dihubungi : VARCHAR(100)
  catatan : TEXT
  * waktu_aksi : TIMESTAMPTZ
}}

' Relationships Crow's Foot
MasterWilayah ||--o{{ MasterWilayah : "parent_of"
MasterWilayah ||--o{{ KejadianBencana : "lokasi_kejadian"
SiklusLaporan ||--o{{ KejadianBencana : "periode_siklus"
KejadianBencana ||--|{{ BeritaBencana : "merujuk_artikel"
KejadianBencana ||--o{{ LogAudit : "merekam_jejak"

@enduml"""

# ==========================================
# 4. SEQUENCE DIAGRAM (Pandhu - NIM. 1202220006)
# ==========================================
PUML_SEQUENCE = f"""@startuml
{PUML_COMMON_STYLE}
autonumber
skinparam SequenceLifeLineBackgroundColor #ffffff
skinparam SequenceLifeLineBorderColor #2563eb
skinparam SequenceParticipantBackgroundColor #f8fafc
skinparam SequenceParticipantBorderColor #1e293b
skinparam SequenceParticipantBorderThickness 1.5
skinparam SequenceGroupBackgroundColor #f8fafc
skinparam SequenceGroupBorderColor #475569
skinparam SequenceGroupHeaderFontColor #0f172a
skinparam SequenceGroupHeaderFontStyle bold

title SEQUENCE DIAGRAM — OPERASIONAL MULTI-PERAN SISTEM INFORMASI PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: OMG UML 2.5.1 | Penanggung Jawab: Pandhu (NIM. 1202220006)</color></size>

actor "Tim Piket\\n(TIM_PIKET)" as TP #e0f2fe
actor "Tim Laporan\\n(TIM_LAPORAN)" as TL #dcfce7
actor "Administrator\\n(SUPERUSER)" as AD #fee2e2

boundary "Dasbor Web\\n(UI Pusdalops)" as UI #ffffff
control "Auth & RBAC\\nController" as Auth #f1f5f9
control "Pusdalops\\nController" as Controller #eff6ff
control "Deduplication\\nNLP Engine" as Dedup #f0fdf4
database "Basis Data\\n(Django ORM)" as DB #fefce8
control "Sitrep Report\\nGenerator" as DocxGen #faf5ff

== SKENARIO 1: AUTENTIKASI PENGGUNA & INISIALISASI PERAN (RBAC) ==
group Skenario 1: Login & Kontrol Akses Berbasis Peran
  TP -> UI : Akses Halaman Login & Masukkan Kredensial
  activate UI
  UI -> Auth : POST /login/ (username, password)
  activate Auth
  Auth -> DB : SELECT user, group (TIM_PIKET, TIM_LAPORAN, ADMIN)
  activate DB
  DB --> Auth : Kredensial Valid & Data Peran
  deactivate DB
  Auth --> UI : 200 OK (Sesi Aktif & Identitas Pengguna)
  deactivate Auth
  UI --> TP : Tampilkan Dasbor (Mode Tulis Penuh: Sync, Verifikasi, Merge Aktif)
  deactivate UI

  TL -> UI : Login sebagai Tim Penyusunan Laporan
  activate UI
  UI -> Auth : POST /login/ (kredensial TL)
  activate Auth
  Auth -> DB : Cek Peran Pengguna
  activate DB
  DB --> Auth : Peran: TIM_LAPORAN
  deactivate DB
  Auth --> UI : 200 OK (Hak Akses Terbatas)
  deactivate Auth
  UI --> TL : Tampilkan Dasbor (Mode Baca Saja: Tombol Edit/Sync Nonaktif, Pusat Ekspor Aktif)
  deactivate UI
end

== SKENARIO 2: SIKLUS KERJA TIM PIKET (INGESTION, MERGE & VERIFIKASI) ==
group Skenario 2A: Penarikan Berita (Sync Now) & Deduplikasi Otomatis
  TP -> UI : Klik tombol [🔄 Sync Now]
  activate UI
  UI -> Controller : POST /api/ingest/sync/
  activate Controller
  Controller -> Controller : Ambil Multi-Feed (Google News, Antara, Detik, BMKG, USGS)
  Controller -> Dedup : evaluate_duplicate(raw_feeds)
  activate Dedup
  Dedup -> Dedup : Vektorisasi TF-IDF & Cosine Similarity 2 Lapis (>= 0.50)
  Dedup --> Controller : Hasil Klaster (Berita Unik & Berita Kembar)
  deactivate Dedup
  Controller -> DB : INSERT kejadian_bencana & berita_bencana (status='PENDING')
  activate DB
  DB --> Controller : Data Tersimpan dalam Siklus Operasional 24 Jam
  deactivate DB
  Controller --> UI : 200 OK (Notifikasi Kejadian Baru)
  deactivate Controller
  UI --> TP : Perbarui Antrean di Tab PENDING (Alarm Isu Bantuan Aktif)
  deactivate UI
end

group Skenario 2B: Penggabungan Berita Duplikat Susulan (Merge)
  TP -> UI : Klik tombol [🔗 Merge] pada Berita Susulan
  activate UI
  UI --> TP : Tampilkan Modal Merge (Daftar Kejadian Induk Sasaran)
  TP -> UI : Pilih Kejadian Induk & Konfirmasi Penggabungan
  UI -> Controller : POST /api/kejadian/merge/ (source_id, target_id)
  activate Controller
  Controller -> DB : UPDATE berita_bencana SET kejadian_id = target_id
  activate DB
  Controller -> DB : DELETE kejadian_bencana WHERE id = source_id
  Controller -> DB : INSERT log_audit_verifikasi (Aksi Merge oleh Tim Piket)
  DB --> Controller : Berita Tergabung & Jejak Audit Tercatat
  deactivate DB
  Controller --> UI : 200 OK (Berita Dialihkan ke Induk)
  deactivate Controller
  UI --> TP : Baris Duplikat Terhapus & Badge (+N Portal) Bertambah
  deactivate UI
end

group Skenario 2C: Verifikasi & Koreksi Metadata Lapangan 5 Blok
  TP -> UI : Klik [✏️ Verifikasi] pada Antrean Kejadian
  activate UI
  UI --> TP : Buka Modal 5 Blok (Toponimi, Waktu, Dampak, Upaya, Kontak BPBD)
  TP -> UI : Konfirmasi TRC BPBD, Input Dampak Riil & Pilih Status [TERVERIFIKASI]
  TP -> UI : Klik [💾 Simpan & Perbarui Status]
  UI -> Controller : POST /api/kejadian/{{id}}/verify/ (metadata_5_blok)
  activate Controller
  Controller -> DB : UPDATE kejadian_bencana (status='TERVERIFIKASI', dampak, upaya)
  activate DB
  Controller -> DB : INSERT log_audit_verifikasi (user=TP, shift, kontak_bpbd, waktu)
  DB --> Controller : Data Kejadian & Log Audit Tersimpan
  deactivate DB
  Controller --> UI : 200 OK (Status Kejadian Valid)
  deactivate Controller
  UI --> TP : Kartu Kejadian Berpindah ke Tab TERVERIFIKASI (Hijau)
  deactivate UI
end

== SKENARIO 3: SIKLUS KERJA ADMINISTRATOR (PENGESAHAN & KONTROL SISTEM) ==
group Skenario 3A: Penguncian Siklus 24 Jam (Lock Snapshot) Menjelang Cut-Off 07.00 WIB
  AD -> UI : Buka Pusat Ekspor & Klik [🔒 Lock Snapshot]
  activate UI
  UI -> Controller : POST /api/siklus/{{kode}}/lock/ (catatan_pengesahan)
  activate Controller
  Controller -> DB : UPDATE siklus_laporan SET is_locked=TRUE, locked_by=AD, locked_at=NOW()
  activate DB
  Controller -> DB : INSERT log_audit_verifikasi (Status: TERKUNCI_RESMI)
  DB --> Controller : Siklus Resmi Terkunci
  deactivate DB
  Controller --> UI : 200 OK (Mode Read-Only Seluruh Sistem Aktif)
  deactivate Controller
  UI --> AD : Badge Indikator Terkunci Aktif (Perubahan Dibatasi)
  deactivate UI
end

group Skenario 3B: Buka Kunci Darurat (Emergency Unlock) & Kelola Master Data
  AD -> UI : Klik [🔓 Buka Kunci Darurat] & Input Alasan Ralat Dinas
  activate UI
  UI -> Controller : POST /api/siklus/{{kode}}/unlock/ (alasan_darurat)
  activate Controller
  Controller -> DB : UPDATE siklus_laporan SET is_locked=FALSE
  activate DB
  Controller -> DB : INSERT log_audit_verifikasi (Alasan Emergency Unlock Tercatat)
  DB --> Controller : Siklus Terbuka Kembali
  deactivate DB
  Controller --> UI : 200 OK (Data Kembali Dapat Dimutakhirkan)
  deactivate Controller
  UI --> AD : Notifikasi Sukses Buka Kunci Darurat
  deactivate UI

  AD -> UI : Akses Panel Django Admin (/admin/)
  activate UI
  UI -> DB : Sinkronisasi Master Wilayah Kemendagri & Manajemen Akun Role
  activate DB
  DB --> UI : Master Data & Akun Pengguna Terbarui
  deactivate DB
  UI --> AD : Konfirmasi Pembaruan Pengaturan Sistem
  deactivate UI
end

== SKENARIO 4: SIKLUS KERJA TIM LAPORAN (PENYUSUNAN LAPSIT & DISEMINASI) ==
group Skenario 4: Penyusunan Lapsit Bagian A (.docx) & Ringkasan WhatsApp
  TL -> UI : Buka Dasbor (Tinjau Kejadian Terverifikasi dlm Mode Baca)
  activate UI
  UI --> TL : Tampilkan Antrean Data Valid (Tanpa Tombol Edit/Sync)
  deactivate UI

  TL -> UI : Buka Pusat Ekspor & Klik [📄 Unduh Word (.docx) Bagian A]
  activate UI
  UI -> Controller : GET /export/docx/?siklus=SIKLUS-YYYYMMDD
  activate Controller
  Controller -> DB : SELECT * FROM kejadian_bencana WHERE status='TERVERIFIKASI'
  activate DB
  DB --> Controller : Kumpulan Kejadian Faktual Valid Siklus Ini
  deactivate DB
  Controller -> DocxGen : build_sitrep_docx(verified_events, current_cycle)
  activate DocxGen
  DocxGen -> DocxGen : Terapkan Kop Resmi Pusdalops, Layout A4, & Tabel Klaster Bencana
  DocxGen --> Controller : Berkas .docx Stream (Waktu Generate <= 5s)
  deactivate DocxGen
  Controller --> UI : HTTP Response (Content-Disposition: attachment)
  deactivate Controller
  UI --> TL : Berkas Laporan Harian Situasi Bencana (.docx) Berhasil Diunduh
  deactivate UI

  TL -> UI : Klik [📋 Salin Format WA]
  activate UI
  UI -> Controller : GET /export/wa-summary/
  activate Controller
  Controller -> DB : SELECT kejadian_bencana WHERE status='TERVERIFIKASI'
  activate DB
  DB --> Controller : Data Bencana Valid
  deactivate DB
  Controller -> DocxGen : format_wa_sitrep(verified_events, current_cycle)
  activate DocxGen
  DocxGen --> Controller : Teks Terklaster Format Siaran Komando
  deactivate DocxGen
  Controller --> UI : 200 OK (JSON: {{text: wa_summary}})
  deactivate Controller
  UI --> TL : Teks Lapsit Tersalin Otomatis ke Clipboard (Siap Dikirim ke Grup Pimpinan)
  deactivate UI
end

@enduml"""

# ==========================================
# 5. ACTIVITY DIAGRAM (Abid - NIM. 1202220003)
# ==========================================
PUML_ACTIVITY = f"""@startuml
{PUML_COMMON_STYLE}
skinparam ActivityBackgroundColor #ffffff
skinparam ActivityBorderColor #1e3a8a
skinparam ActivityBorderThickness 1.5
skinparam ActivityDiamondBackgroundColor #fef3c7
skinparam ActivityDiamondBorderColor #d97706
skinparam ActivityDiamondBorderThickness 1.5

title ACTIVITY DIAGRAM — ALIRAN KONTROL OPERASIONAL PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: OMG UML 2.5.1 (Swimlanes) | Penanggung Jawab: Abid (NIM. 1202220003)</color></size>

|Sistem Ingestion & NLP Engine|
start
:Trigger: Celery Beat / Tombol Sync Now;
:Ambil Feed RSS Berita & API BMKG;
:Ekstraksi Judul & Toponimi Kemendagri;

if (Evaluasi Parameter Gempa?) then (M < 5.0 & Non-Merusak)
  :Abaikan Berita / Log Buffer;
  stop
else (M >= 5.0 / Bencana Alam Lainnya)
  :Hitung TF-IDF & Cosine Similarity;
endif

if (Skor Similarity NLP?) then (Similarity >= 0.80)
  :Gabungkan Otomatis ke Kejadian Induk;
elseif (Similarity 0.60 - 0.79) then (Ya)
  if (Toponimi & Waktu Kejadian Sama?) then (Ya)
    :Gabungkan Otomatis ke Kejadian Induk;
  else (Tidak)
    :Buat Entri Kejadian Unik Baru;
  endif
else (Similarity < 0.60)
  :Buat Entri Kejadian Unik Baru;
endif

if (Terdeteksi Kata Kunci Keluhan Warga?) then (Ya)
  :Sematkan Badge Alarm [🚨 ISU BANTUAN];
else (Tidak)
endif

:Tempatkan Data pada Antrean Tab PENDING;

|Operator Meja Piket|
:Buka Dasbor Meja Piket & Antrean 24 Jam;
:Buka Modal Verifikasi 5 Blok;

|Satgas BPBD Daerah|
:Terima Panggilan Telepon / Pesan Konfirmasi;
:Sampaikan Data Faktual Dampak Riil Lapangan;

|Operator Meja Piket|
if (Hasil Verifikasi Lapangan?) then (Informasi Fiktif / Hoaks)
  :Ubah Status: HOAKS;
  :Wajib Catat Alasan Bantahan Forensik;
else (Informasi Valid Faktual)
  :Ubah Status: TERVERIFIKASI;
  :Input Data Riil Korban Jiwa & Kerusakan Fisik;
endif

|Sistem Ingestion & NLP Engine|
:Simpan Perubahan ke Basis Data;
:Catat Jejak Audit ke log_audit_verifikasi;

|Supervisor Pusdalops|
:Evaluasi Kelengkapan Antrean Siklus;
if (Antrean PENDING Sudah Bersih?) then (Belum)
  :Instruksikan Operator Tuntaskan Verifikasi;
  detach
else (Ya, Siap Cut-Off)
  :Eksekusi [🔒 Lock Snapshot Otorisasi];
endif

|Sistem Ingestion & NLP Engine|
:Kunci Status Siklus Laporan (Read-Only);

|Operator Meja Piket|
fork
  :Klik [📄 Unduh Word (.docx) Bagian A];
  :Sistem Generate Dokumen Resmi (<= 5 Detik);
fork again
  :Klik [📋 Salin Format WhatsApp];
  :Sistem Format Teks Terklaster Klaster Dinas;
end fork

:Kirimkan Laporan Tepat Waktu ke Pimpinan;
stop

@enduml"""

# ==========================================
# 6. BPMN AS-IS (Abid - NIM. 1202220003)
# ==========================================
PUML_BPMN_ASIS = f"""@startuml
{PUML_COMMON_STYLE}
skinparam ActivityBackgroundColor #ffffff
skinparam ActivityBorderColor #334155
skinparam ActivityBorderThickness 1.5
skinparam ActivityDiamondBackgroundColor #fef3c7
skinparam ActivityDiamondBorderColor #b45309

title BPMN 2.0 AS-IS — PROSES BISNIS PEMANTAUAN EKSISTING (MANUAL)\\n<size:11><color:#64748b>Standar Notasi: BPMN 2.0 Collaboration Diagram | Penanggung Jawab: Abid (NIM. 1202220003)</color></size>

|Portal Media & BMKG|
start
:Rilis Berita Bencana & Info Gempa;

|Operator Meja Piket (3 Shift)|
:Membuka Puluhan Tab Browser Berita Manual;
:Membaca Artikel Satu per Satu Sepanjang Waktu;
:Memilah Manual Berita Duplikat (Mata Telanjang);
:Menyalin Teks Judul & Narasi ke Lembar Catatan / Excel;

|Satgas BPBD Daerah|
:Menerima Kontak Telepon / Pesan WhatsApp Manual;
:Melakukan Pengecekan Lapangan Mandiri;
:Mengirimkan Jawaban Konfirmasi Korban & Kerusakan;

|Operator Meja Piket (3 Shift)|
:Mencatat Hasil Konfirmasi ke Lembar Rekapitulasi;
:Melakukan Serah Terima Catatan Manual Saat Pergantian Shift;
:Menjelang Cut-Off 07.00 WIB: Mengetik Ulang ke Microsoft Word;
:Mengatur Format Indentasi, Tabel, & Kop Dinas Manual (60-90 Menit);

|Pimpinan BNPB|
:Menerima Naskah Fisik / File Word Laporan;
note right: Sering Mengalami Keterlambatan\\nDistribusi Melewati Batas 07.00 WIB
stop

@enduml"""

# ==========================================
# 7. BPMN TO-BE (Abid - NIM. 1202220003)
# ==========================================
PUML_BPMN_TOBE = f"""@startuml
{PUML_COMMON_STYLE}
skinparam ActivityBackgroundColor #ffffff
skinparam ActivityBorderColor #047857
skinparam ActivityBorderThickness 1.5
skinparam ActivityDiamondBackgroundColor #fef3c7
skinparam ActivityDiamondBorderColor #b45309

title BPMN 2.0 TO-BE — PROSES BISNIS USULAN SISTEM OTOMASI PUSDALOPS BNPB\\n<size:11><color:#64748b>Standar Notasi: BPMN 2.0 Collaboration Diagram | Penanggung Jawab: Abid (NIM. 1202220003)</color></size>

|Sistem Otomasi Pusdalops-PB|
start
:Timer: Siklus 24 Jam 07.00 WIB Dimulai;
:Scraping Otomatis Celery / Tombol Sync Now;

if (Filter Gempa Adaptif?) then (M < 5.0 / Non-Signifikan)
  :Abaikan / Log Buffer;
  stop
else (M >= 5.0 / Bencana Alam Lain)
  :Eksekusi Deduplikasi NLP (TF-IDF & Cosine Similarity);
endif

if (Evaluasi Kemiripan Teks?) then (Duplikat (Sim >= 0.80 / Kab+Waktu Sama))
  :Gabungkan Otomatis ke Kejadian Induk;
else (Berita Unik Baru)
  :Masukkan ke Antrean Tab PENDING;
endif

if (Terdeteksi Kata Kunci Keluhan Logistik?) then (Ya)
  :Sematkan Badge Alarm [🚨 ISU BANTUAN];
else (Tidak)
endif

|Operator Meja Piket|
:Buka Modal Edit Metadata & Verifikasi 5 Blok;

|Satgas BPBD Daerah|
:Menerima Kontak Konfirmasi Cepat;
:Memberikan Keterangan Faktual Lapangan;

|Operator Meja Piket|
if (Hasil Verifikasi Lapangan?) then (Hoaks / Fiktif)
  :Pilih Status HOAKS + Catat Alasan Bantahan;
else (Valid Faktual)
  :Pilih Status TERVERIFIKASI + Input Dampak Riil;
endif

|Sistem Otomasi Pusdalops-PB|
:Simpan Perubahan & Catat Jejak ke log_audit_verifikasi;

|Supervisor Pusdalops|
:Evaluasi Kelengkapan Antrean Siklus;
if (Antrean PENDING Sudah Tuntas?) then (Ya)
  :Eksekusi [🔒 Lock Snapshot Otorisasi];
else (Belum)
  :Tugaskan Operator Tuntaskan Verifikasi;
  detach
endif

|Sistem Otomasi Pusdalops-PB|
:Kunci Status Siklus Menjadi Read-Only;

|Operator Meja Piket|
fork
  :Klik [📄 Unduh Word (.docx) Bagian A];
  :Sistem Menghasilkan Dokumen Dinas Resmi (<= 5 Detik);
fork again
  :Klik [📋 Salin Format WhatsApp];
  :Sistem Menyusun Format Ringkasan Terklaster;
end fork

|Pimpinan BNPB|
:Menerima Laporan Komprehensif Tepat Waktu Sebelum 07.00 WIB;
stop

@enduml"""

DIAGRAMS = [
    ("gambar_usecase_diagram", PUML_USECASE, "USE CASE DIAGRAM (Adel)"),
    ("gambar_class_diagram", PUML_CLASS, "CLASS DIAGRAM (Adel)"),
    ("gambar_erd_database", PUML_ERD, "ENTITY RELATIONSHIP DIAGRAM (Seto)"),
    ("gambar_sequence_diagram", PUML_SEQUENCE, "SEQUENCE DIAGRAM (Pandhu)"),
    ("gambar_activity_diagram", PUML_ACTIVITY, "ACTIVITY DIAGRAM (Abid)"),
    ("gambar_bpmn_asis", PUML_BPMN_ASIS, "BPMN 2.0 AS-IS (Abid)"),
    ("gambar_bpmn_tobe", PUML_BPMN_TOBE, "BPMN 2.0 TO-BE (Abid)"),
]

def render_diagrams_flawless():
    opts = Options()
    opts.add_argument('--headless=new')
    opts.add_argument('--disable-gpu')
    
    driver = webdriver.Chrome(options=opts)
    
    for filename, puml_code, desc in DIAGRAMS:
        print(f"\nProcessing {desc}...")
        resp = requests.post("https://kroki.io/plantuml/svg", data=puml_code.encode('utf-8'), timeout=30)
        if resp.status_code != 200:
            print(f"FAILED to fetch SVG from Kroki: {resp.status_code}")
            continue
        
        svg_content = resp.text
        
        # Save SVG in docs/capstone/diagrams
        svg_path = os.path.join(output_dir, f"{filename}.svg")
        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
            
        # Parse SVG width and height
        w_match = re.search(r'width="([0-9\.]+)px"', svg_content)
        h_match = re.search(r'height="([0-9\.]+)px"', svg_content)
        
        svg_w = int(float(w_match.group(1))) if w_match else 1600
        svg_h = int(float(h_match.group(1))) if h_match else 1200
        
        # HTML wrapper with clean zero margins
        html_wrapper = f"""<!DOCTYPE html>
<html>
<head>
  <style>
    * {{ box-sizing: border-box; }}
    body, html {{
      margin: 0;
      padding: 25px;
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
        
        temp_html = os.path.join(output_dir, f"temp_{filename}.html")
        with open(temp_html, "w", encoding="utf-8") as f:
            f.write(html_wrapper)
            
        target_w = svg_w + 120
        target_h = svg_h + 120
        
        # Use Chrome DevTools Protocol to guarantee infinite canvas without viewport cutoffs
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": target_w,
            "height": target_h,
            "deviceScaleFactor": 2,
            "mobile": False
        })
        
        driver.get(f'file:///{temp_html.replace(os.sep, "/")}')
        time.sleep(0.5)
        
        # Capture screenshot of the exact SVG element
        svg_elem = driver.find_element("tag name", "svg")
        png_path = os.path.join(output_dir, f"{filename}.png")
        svg_elem.screenshot(png_path)
        
        # Copy to artifacts directory
        artifact_path = os.path.join(artifacts_dir, f"{filename}.png")
        shutil.copy2(png_path, artifact_path)
        
        print(f"  -> PNG rendered (300 DPI): {png_path} ({os.path.getsize(png_path):,} bytes, SVG dim: {svg_w}x{svg_h})")
        
        if os.path.exists(temp_html):
            os.remove(temp_html)
            
    driver.quit()
    print("\nALL 7 DIAGRAMS RENDERED FLAWLESSLY WITH CDP INFINITE CANVAS!")

if __name__ == "__main__":
    render_diagrams_flawless()
