# Sistem Pemantauan & Pelaporan Kebencanaan Pusdalops-PB BNPB

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.0+-green.svg)](https://www.djangoproject.com/)
[![Sanity](https://img.shields.io/badge/Database-Sanity%20CMS-F03E2F.svg)](https://www.sanity.io/)

> **Capstone Design Project** — S1 Sistem Informasi Telkom University Jakarta  
> **Unit Operasional:** Pusat Pengendalian Operasi Penanggulangan Bencana (Pusdalops-PB) BNPB

Platform pemantauan dan pelaporan kebencanaan 24 jam (siklus operasional 07:00 – 07:00 WIB) berbasis **Django + Sanity CMS** dengan kontrol akses **3 aktor** (*Petugas Verifikasi*, *Petugas Penyusun Laporan*, *Administrator*), **dashboard grafik kategorisasi**, *scraping* multi-sumber (**BMKG, USGS Indonesia, RSS Media Nasional, Google News**), deduplikasi 2 lapis Python murni, dan ekspor resmi **Lapsit Bagian A (DOCX, PDF, & WhatsApp)**.

---

## Struktur Proyek

```text
capstone_test/
├── apps/
│   ├── analytics/          # Deduplikasi TF-IDF Python murni, tagger isu bantuan, matcher 38 Provinsi/514 Kab-Kota
│   ├── dashboard/          # Autentikasi & RBAC 3 aktor, views, templates, static (CSS/JS/Logo BNPB), ekspor DOCX/PDF/WA
│   ├── disasters/          # Model & domain kebencanaan
│   ├── ingestion/          # 4 adapter scraping (BMKG, USGS, RSS Nasional, Google News) & live sync ke Sanity
│   └── sanity_client/      # Klien HTTP Sanity (GROQ & Mutations), repository 9 entitas, dan seeding
├── config/                 # Konfigurasi Django (settings, urls, wsgi, asgi)
├── data/                   # Master wilayah Kemendagri (38 Provinsi & 514 Kabupaten/Kota)
├── sanity/                 # Sanity Studio v3 & 9 skema dokumen database
├── scripts/                # Utilitas CLI (seed_sanity.py, pipeline_demo.py)
├── tests/                  # Pengujian deduplikasi, feed scraping, dan generator dokumen
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Panduan Menjalankan Secara Lokal

### 1. Instalasi Dependensi Python
```bash
python -m venv env
# Windows:
.\env\Scripts\activate
# Linux/macOS:
source env/bin/activate

pip install -r requirements.txt
```

### 2. Konfigurasi Environment
Salin `.env.example` menjadi `.env`, lalu isi `SANITY_PROJECT_ID`, `SANITY_DATASET`, dan `SANITY_API_TOKEN` (izin `Editor`).

### 3. Seeding Data Awal ke Sanity CMS
```bash
python scripts/seed_sanity.py
```

### 4. Menjalankan Server Web Django
```bash
python manage.py runserver
```
Buka `http://127.0.0.1:8000/` lalu login menggunakan salah satu dari 3 peran awal:
- **Petugas Verifikasi:** `verifikator` / `verifikator123`
- **Petugas Penyusun Laporan:** `penyusun` / `penyusun123`
- **Administrator:** `admin` / `admin123`

### 5. Membuka Sanity Studio (Opsional — Database Viewer)
```bash
cd sanity
npm install
npm run dev
```
Akses Studio di `http://localhost:3333/`.

---

## Lisensi
Capstone Design Project — S1 Sistem Informasi Telkom University Jakarta berkolaborasi dengan Pusdalops-PB BNPB.
