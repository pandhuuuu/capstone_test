# Sistem Otomasi Pemantauan Kebencanaan Pusdalops BNPB

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.0+-green.svg)](https://www.djangoproject.com/)
[![License](https://img.shields.io/badge/License-Academic-lightgrey.svg)]()

> **Capstone Design Project** — S1 Sistem Informasi Telkom University Jakarta  
> **Unit Operasional:** Pusat Pengendalian Operasi Penanggulangan Bencana (Pusdalops-PB) BNPB

Platform pemantauan dan pelaporan kebencanaan 24 jam (siklus operasional 07:00 – 07:00 WIB) yang mengintegrasikan scraping berita & data BMKG, deduplikasi laporan multi-lapis, verifikasi berbasis peran (3 aktor), grafik kategorisasi, serta penyusunan **Laporan Harian Situasi Bencana (Lapsit Bagian A)**.

---

## Struktur Direktori

```text
capstone_test/
├── apps/                        # Aplikasi modular Django (inti website)
│   ├── analytics/               # Deduplikasi, tagger isu bantuan, pencocokan wilayah Kemendagri
│   ├── dashboard/               # Views, templates, dan layanan ekspor laporan (DOCX/WA/PDF)
│   ├── disasters/               # Domain data kejadian bencana, siklus, dan audit verifikasi
│   └── ingestion/               # Adapter scraping (BMKG, Google News, sosial) & service ingest
├── config/                      # Konfigurasi Django (settings, urls, wsgi, asgi)
├── data/                        # Master data wilayah referensi (Kemendagri)
├── sanity/                      # Skema & konfigurasi database Sanity CMS (9 dokumen)
├── tests/                       # Script pengujian (deduplikasi, feed scraping, generator dokumen)
├── scripts/
│   ├── dev/                     # Script utilitas pengembangan (seed_and_ingest, pipeline_demo)
│   └── laporan/                 # Script penyusunan laporan Word & generator diagram aktif
├── docs/
│   ├── specs/                   # Spesifikasi sistem (PRD, DESIGN, Revisi ERD & Class Diagram)
│   ├── laporan/                 # Naskah laporan Capstone (Proposal, BAB 1-7, Lampiran)
│   ├── diagrams/                # File gambar diagram aktif (PNG/SVG)
│   └── reference/               # Dokumen panduan akademik Capstone
├── archive/                     # Arsip referensi lama (mockup Stitch, script & diagram lama)
├── manage.py                    # Utilitas CLI Django
├── requirements.txt             # Dependensi Python
├── .env.example                 # Template variabel lingkungan (Django & Sanity)
└── README.md
```

---

## Panduan Menjalankan Sistem (Lokal)

### 1. Prasyarat
- Python 3.10 atau lebih baru
- Virtual environment (direkomendasikan)

### 2. Instalasi Dependensi
```bash
python -m venv env
# Windows:
.\env\Scripts\activate
# Linux/macOS:
source env/bin/activate

pip install -r requirements.txt
```

### 3. Konfigurasi Environment
Salin `.env.example` menjadi `.env` lalu sesuaikan nilainya (termasuk kredensial Sanity saat integrasi aktif).

### 4. Migrasi & Seeding Data Awal
```bash
python manage.py migrate
python scripts/dev/seed_and_ingest.py
```

### 5. Menjalankan Server Pengembangan
```bash
python manage.py runserver
```
Buka dashboard melalui: `http://127.0.0.1:8000/`

---

## Lisensi & Hak Cipta
Capstone Design Project — S1 Sistem Informasi Telkom University Jakarta berkolaborasi dengan Pusdalops-PB BNPB.
