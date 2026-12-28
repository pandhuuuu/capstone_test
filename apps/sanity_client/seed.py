import datetime
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password

from .client import get_sanity_client, keyed_ref, make_id, ref
from .repositories import (
    DEFAULT_DAMPAK_KERUSAKAN,
    DEFAULT_DAMPAK_KORBAN,
    SiklusLaporanRepo,
    now_wib,
)


def seed_all_to_sanity() -> dict:
    """
    Menyiapkan data awal (idempoten via createIfNotExists) pada 9 tipe dokumen Sanity CMS:
    1. pengguna (3 aktor: Petugas Verifikasi, Petugas Penyusun Laporan, Administrator)
    2. kategoriBencana (6 kategori resmi BNPB + warna grafik)
    3. masterWilayah (hierarki Kemendagri dari data/kemendagri_sample.json)
    4. pengaturanSistem (4 parameter operasional)
    5. siklusLaporan (siklus aktif 24 jam 07.00-07.00 WIB)
    6. kejadianBencana (6 kejadian representatif lintas kategori & status)
    7. beritaBencana (artikel utama & rujukan susulan)
    8. logAuditVerifikasi (catatan jejak audit)
    9. laporanHarian (1 draft laporan harian)
    """
    client = get_sanity_client()
    now = now_wib()
    mutations: list[dict] = []

    # 1. PENGGUNA (3 Aktor Resmi)
    users = [
        {
            "_id": "user-verifikator",
            "_type": "pengguna",
            "nama": "Budi Santoso",
            "username": "verifikator",
            "email": "verifikator.pusdalops@bnpb.go.id",
            "password": make_password("verifikator123"),
            "password_display": "verifikator123",
            "role": "PETUGAS_VERIFIKASI",
            "no_hp": "0812-1001-2001",
            "shift": "PAGI",
            "is_active": True,
        },
        {
            "_id": "user-penyusun",
            "_type": "pengguna",
            "nama": "Siti Rahmawati",
            "username": "penyusun",
            "email": "lapsit.pusdalops@bnpb.go.id",
            "password": make_password("penyusun123"),
            "password_display": "penyusun123",
            "role": "PETUGAS_PENYUSUN_LAPORAN",
            "no_hp": "0812-1001-2002",
            "shift": "PAGI",
            "is_active": True,
        },
        {
            "_id": "user-admin",
            "_type": "pengguna",
            "nama": "Hendra Wijaya",
            "username": "admin",
            "email": "admin.pusdalops@bnpb.go.id",
            "password": make_password("admin123"),
            "password_display": "admin123",
            "role": "ADMIN",
            "no_hp": "0812-1001-2000",
            "shift": "PAGI",
            "is_active": True,
        },
    ]
    for u in users:
        mutations.append({"createIfNotExists": u})

    # 2. KATEGORI BENCANA (6 Kategori Resmi BNPB dengan warna grafik konsisten)
    categories = [
        {
            "_id": "kategori-banjir",
            "_type": "kategoriBencana",
            "nama_kategori": "Banjir",
            "kelompok_bencana": "HIDROMETEOROLOGI",
            "warna_grafik": "#1D4ED8",
            "kata_kunci": ["banjir", "genangan", "luapan", "rob", "tanggul jebol"],
        },
        {
            "_id": "kategori-tanah-longsor",
            "_type": "kategoriBencana",
            "nama_kategori": "Tanah Longsor",
            "kelompok_bencana": "HIDROMETEOROLOGI",
            "warna_grafik": "#B45309",
            "kata_kunci": ["longsor", "tebing runtuh", "tanah bergerak", "ambles"],
        },
        {
            "_id": "kategori-karhutla",
            "_type": "kategoriBencana",
            "nama_kategori": "Karhutla",
            "kelompok_bencana": "HIDROMETEOROLOGI",
            "warna_grafik": "#DC2626",
            "kata_kunci": ["karhutla", "kebakaran hutan", "lahan gambut", "titik api", "kabut asap"],
        },
        {
            "_id": "kategori-gempa-bumi",
            "_type": "kategoriBencana",
            "nama_kategori": "Gempa Bumi / Tsunami",
            "kelompok_bencana": "GEOLOGI",
            "warna_grafik": "#7C2D12",
            "kata_kunci": ["gempa", "tsunami", "seismik", "magnitudo", "guncangan", "mmi"],
        },
        {
            "_id": "kategori-cuaca-ekstrem",
            "_type": "kategoriBencana",
            "nama_kategori": "Cuaca Ekstrem",
            "kelompok_bencana": "HIDROMETEOROLOGI",
            "warna_grafik": "#0F766E",
            "kata_kunci": ["puting beliung", "angin kencang", "cuaca ekstrem", "badai", "hujan es"],
        },
        {
            "_id": "kategori-erupsi",
            "_type": "kategoriBencana",
            "nama_kategori": "Erupsi Gunung Api",
            "kelompok_bencana": "GEOLOGI",
            "warna_grafik": "#475569",
            "kata_kunci": ["erupsi", "gunung api", "abu vulkanik", "lahar dingin", "awan panas"],
        },
    ]
    for c in categories:
        mutations.append({"createIfNotExists": c})

    # 3. MASTER WILAYAH KEMENDAGRI (38 Provinsi lengkap + sampel Kab/Kota & Kecamatan)
    full_wilayah_path = Path(settings.BASE_DIR) / "data" / "kemendagri_indonesia.json"
    sample_wilayah_path = Path(settings.BASE_DIR) / "data" / "kemendagri_sample.json"

    seen_wilayah: set[str] = set()
    if full_wilayah_path.exists():
        with open(full_wilayah_path, "r", encoding="utf-8") as f:
            for item in json.load(f):
                prov_code = (item.get("provinsi_kode") or "").strip()
                prov_name = (item.get("provinsi_nama") or "").strip()
                if not prov_code or not prov_name:
                    continue
                prov_id = make_id("wilayah", prov_code)
                if prov_id not in seen_wilayah:
                    seen_wilayah.add(prov_id)
                    mutations.append(
                        {
                            "createIfNotExists": {
                                "_id": prov_id,
                                "_type": "masterWilayah",
                                "id_wilayah": prov_code,
                                "nama_wilayah": prov_name,
                                "level": "PROVINSI",
                            }
                        }
                    )

    with open(sample_wilayah_path, "r", encoding="utf-8") as f:
        wilayah_list = json.load(f)

    for item in wilayah_list:
        prov_id = make_id("wilayah", item["provinsi_kode"])
        if prov_id not in seen_wilayah:
            seen_wilayah.add(prov_id)
            mutations.append(
                {
                    "createIfNotExists": {
                        "_id": prov_id,
                        "_type": "masterWilayah",
                        "id_wilayah": item["provinsi_kode"],
                        "nama_wilayah": item["provinsi_nama"],
                        "level": "PROVINSI",
                    }
                }
            )

        kab_id = make_id("wilayah", item["kab_kota_kode"])
        if kab_id not in seen_wilayah:
            seen_wilayah.add(kab_id)
            mutations.append(
                {
                    "createIfNotExists": {
                        "_id": kab_id,
                        "_type": "masterWilayah",
                        "id_wilayah": item["kab_kota_kode"],
                        "nama_wilayah": item["kab_kota_nama"],
                        "level": "KAB_KOTA",
                        "parent": ref(prov_id),
                    }
                }
            )

        kec_id = make_id("wilayah", item["kecamatan_kode"])
        if kec_id not in seen_wilayah:
            seen_wilayah.add(kec_id)
            mutations.append(
                {
                    "createIfNotExists": {
                        "_id": kec_id,
                        "_type": "masterWilayah",
                        "id_wilayah": item["kecamatan_kode"],
                        "nama_wilayah": item["kecamatan_nama"],
                        "level": "KECAMATAN",
                        "parent": ref(kab_id),
                    }
                }
            )

    # 4. PENGATURAN SISTEM
    settings_docs = [
        {
            "_id": "setting-jam-cutoff-wib",
            "_type": "pengaturanSistem",
            "kunci_pengaturan": "jam_cutoff_wib",
            "nilai_pengaturan": "07:00",
            "kategori_pengaturan": "SIKLUS",
            "deskripsi": "Jam pergantian siklus pelaporan harian 24 jam Pusdalops BNPB (WIB).",
            "updated_at": now.isoformat(),
            "updated_by": ref("user-admin"),
        },
        {
            "_id": "setting-threshold-dedup-lapis-1",
            "_type": "pengaturanSistem",
            "kunci_pengaturan": "threshold_dedup_lapis_1",
            "nilai_pengaturan": "0.80",
            "kategori_pengaturan": "SCRAPING",
            "deskripsi": "Ambang kemiripan Cosine Similarity lapis 1 (teks utuh lintas media).",
            "updated_at": now.isoformat(),
            "updated_by": ref("user-admin"),
        },
        {
            "_id": "setting-threshold-dedup-lapis-2",
            "_type": "pengaturanSistem",
            "kunci_pengaturan": "threshold_dedup_lapis_2",
            "nilai_pengaturan": "0.60",
            "kategori_pengaturan": "SCRAPING",
            "deskripsi": "Ambang kemiripan lapis 2 jika wilayah dan jenis bencana sama (< 24 jam).",
            "updated_at": now.isoformat(),
            "updated_by": ref("user-admin"),
        },
        {
            "_id": "setting-ambang-gempa-signifikan",
            "_type": "pengaturanSistem",
            "kunci_pengaturan": "ambang_gempa_signifikan",
            "nilai_pengaturan": "M >= 5.0 (kedalaman <= 20 km) atau M >= 4.5 (>= III MMI)",
            "kategori_pengaturan": "KRITERIA_LAPORAN",
            "deskripsi": "Kriteria penyaringan gempa bumi signifikan untuk masuk antrean laporan harian.",
            "updated_at": now.isoformat(),
            "updated_by": ref("user-admin"),
        },
        {
            "_id": "setting-format-kode-kejadian",
            "_type": "pengaturanSistem",
            "kunci_pengaturan": "format_kode_kejadian",
            "nilai_pengaturan": "BNPB-{YYYY}{MM}{DD}-{SEQ3}",
            "kategori_pengaturan": "UMUM",
            "deskripsi": "Pola generator ID bencana resmi. Placeholder: {YYYY}, {YY}, {MM}, {DD}, {KODE_WILAYAH}, {KODE_KATEGORI}, {SEQ3}, {SEQ4}.",
            "updated_at": now.isoformat(),
            "updated_by": ref("user-admin"),
        },
    ]
    for s in settings_docs:
        mutations.append({"createIfNotExists": s})

    # 5. SIKLUS LAPORAN AKTIF (24 JAM 07.00 - 07.00 WIB)
    siklus_id, kode_siklus, waktu_buka, waktu_tutup = SiklusLaporanRepo.current_cycle_spec(now)
    date_part = kode_siklus.replace("SIKLUS-", "")
    mutations.append(
        {
            "createIfNotExists": {
                "_id": siklus_id,
                "_type": "siklusLaporan",
                "kode_siklus": kode_siklus,
                "waktu_buka": waktu_buka.isoformat(),
                "waktu_tutup": waktu_tutup.isoformat(),
                "is_locked": False,
            }
        }
    )

    # Eksekusi batch 1 dalam potongan 35 mutasi agar payload tetap ringan
    for i in range(0, len(mutations), 35):
        client.mutate(mutations[i : i + 35])

    # 6. KEJADIAN BENCANA + 7. BERITA + 8. LOG AUDIT
    child_mutations: list[dict] = []
    sample_incidents = [
        {
            "seq": "001",
            "kategori_id": "kategori-banjir",
            "wilayah_id": make_id("wilayah", "32.04.11"),
            "waktu_riil": now - datetime.timedelta(minutes=25),
            "status": "PENDING",
            "is_isu_bantuan": False,
            "is_manual": False,
            "created_by": None,
            "dampak_korban": {
                "meninggal": 0,
                "luka_berat": 0,
                "luka_ringan": 2,
                "hilang": 0,
                "mengungsi": 450,
                "lokasi_pengungsi": "Posko Kantor Desa Dayeuhkolot & Masjid As-Shofia",
            },
            "dampak_kerusakan": {
                "rumah_rb": 0,
                "rumah_rs": 0,
                "rumah_rr": 0,
                "rumah_terendam": 127,
                "fasum": 1,
                "luas_ha": 15,
                "sarpras_keterangan": "Akses jalan penghubung Dayeuhkolot - Baleendah terputus",
            },
            "upaya": "TRC BPBD Kab. Bandung mendirikan 2 tenda darurat dan menerjunkan 3 unit perahu karet evakuasi warga kelompok rentan.",
            "kondisi_mutakhir": "Tinggi muka air genangan 40-70 cm, cuaca gerimis, situasi evakuasi terkendali.",
            "lead": (
                "Banjir Luapan Citarum Rendam Ratusan Rumah di Dayeuhkolot",
                "Detikcom",
                "https://news.detik.com/berita/banjir-citarum-dayeuhkolot",
                "Tinggi muka air mencapai 80-150 cm akibat hujan deras berdurasi 4 jam di hulu sungai. 450 jiwa mengungsi di kantor desa.",
            ),
            "extras": [
                (
                    "Kompas.com",
                    "https://kompas.com/regional/banjir-bandung",
                    "Ketinggian air banjir Dayeuhkolot belum surut petang ini.",
                ),
                (
                    "Antara News",
                    "https://antaranews.com/berita/banjir-jabar",
                    "BPBD Jabar salurkan bantuan selimut dan perahu ke Dayeuhkolot.",
                ),
            ],
        },
        {
            "seq": "002",
            "kategori_id": "kategori-karhutla",
            "wilayah_id": make_id("wilayah", "94.01.01"),
            "waktu_riil": now - datetime.timedelta(hours=2, minutes=10),
            "status": "PENDING",
            "is_isu_bantuan": True,
            "is_manual": False,
            "created_by": None,
            "dampak_korban": {
                "meninggal": 0,
                "luka_berat": 0,
                "luka_ringan": 0,
                "hilang": 0,
                "mengungsi": 35,
                "lokasi_pengungsi": "Puskesmas Nabire Kota",
            },
            "dampak_kerusakan": {
                "rumah_rb": 0,
                "rumah_rs": 0,
                "rumah_rr": 0,
                "rumah_terendam": 0,
                "fasum": 0,
                "luas_ha": 172,
                "sarpras_keterangan": "Lahan gambut pesisir terbakar, jarak pandang < 400 meter",
            },
            "upaya": "Manggala Agni bersama BPBD memblokade rembetan titik api menuju perkampungan padat.",
            "kondisi_mutakhir": "Asap pekat masih mengepul, kebutuhan mendesak: 5.000 masker N95 & tangki air portabel.",
            "lead": (
                "Karhutla 172 Ha Lahan Gambut, Warga Keluhkan Bantuan Masker Terlambat",
                "Antara News",
                "https://antaranews.com/karhutla-nabire-papua",
                "Kabut asap mengganggu jarak pandang di pesisir Nabire di bawah 400 meter. Warga mendesak distribusi masker N95.",
            ),
            "extras": [],
        },
        {
            "seq": "003",
            "kategori_id": "kategori-tanah-longsor",
            "wilayah_id": make_id("wilayah", "13.06.01"),
            "waktu_riil": now - datetime.timedelta(hours=3, minutes=40),
            "status": "TERVERIFIKASI",
            "is_isu_bantuan": False,
            "is_manual": False,
            "created_by": None,
            "dampak_korban": {
                "meninggal": 0,
                "luka_berat": 1,
                "luka_ringan": 2,
                "hilang": 0,
                "mengungsi": 80,
                "lokasi_pengungsi": "Balai Pertemuan Nagari Tanjung Sani",
            },
            "dampak_kerusakan": {
                "rumah_rb": 2,
                "rumah_rs": 3,
                "rumah_rr": 5,
                "rumah_terendam": 0,
                "fasum": 1,
                "luas_ha": 3,
                "sarpras_keterangan": "Akses jalan lingkar danau tertutup material longsor sepanjang 35 meter",
            },
            "upaya": "Dua alat berat loader dikerahkan dari posko Maninjau untuk pembersihan badan jalan.",
            "kondisi_mutakhir": "Jalan dibuka darurat satu jalur, pembersihan material terus berlangsung.",
            "lead": (
                "Material Longsor Tutup Badan Jalan Kelok 44, Tim TRC Bersihkan Jalur",
                "Padang Ekspres",
                "https://padek.jawapos.com/longsor-kelok-44",
                "Tebing setinggi 12 meter runtuh menutupi tikungan ke-17. Dua alat berat loader dikerahkan dari posko Maninjau.",
            ),
            "extras": [],
        },
        {
            "seq": "004",
            "kategori_id": "kategori-gempa-bumi",
            "wilayah_id": make_id("wilayah", "31.72.01"),
            "waktu_riil": now - datetime.timedelta(hours=5),
            "status": "HOAKS",
            "is_isu_bantuan": False,
            "is_manual": False,
            "created_by": None,
            "dampak_korban": DEFAULT_DAMPAK_KORBAN,
            "dampak_kerusakan": DEFAULT_DAMPAK_KERUSAKAN,
            "upaya": "Tim Pusdalops BNPB mengklarifikasi video arsip tahun 2021 yang disebarkan ulang tanpa konteks.",
            "kondisi_mutakhir": "Situasi perairan Teluk Jakarta normal, sensor BMKG nihil anomali seismik.",
            "lead": (
                "Beredar Video Bernarasi Tsunami Teluk Jakarta — Cek Fakta BMKG Nihil Aktivitas Seismik",
                "Cek Fakta BNPB",
                "https://cekfakta.bnpb.go.id/hoaks-tsunami-jakarta",
                "Potongan video gelombang tinggi di pelabuhan adalah arsip 2021. BMKG mengonfirmasi nihil anomali sensor pasut.",
            ),
            "extras": [],
        },
        {
            "seq": "005",
            "kategori_id": "kategori-banjir",
            "wilayah_id": make_id("wilayah", "31.74.05"),
            "waktu_riil": now - datetime.timedelta(hours=6),
            "status": "TERVERIFIKASI",
            "is_isu_bantuan": False,
            "is_manual": True,
            "created_by": "user-verifikator",
            "dampak_korban": {
                "meninggal": 0,
                "luka_berat": 0,
                "luka_ringan": 0,
                "hilang": 0,
                "mengungsi": 25,
                "lokasi_pengungsi": "Masjid Al-Ihsan Kebayoran Lama",
            },
            "dampak_kerusakan": {
                "rumah_rb": 0,
                "rumah_rs": 0,
                "rumah_rr": 0,
                "rumah_terendam": 40,
                "fasum": 0,
                "luas_ha": 2,
                "sarpras_keterangan": "Genangan jalan Ciputat Raya 30-50 cm, surut dalam 2 jam",
            },
            "upaya": "Pompa mobil Dinas SDA DKI dan Damkar dikerahkan menyedot genangan ke Kali Pesanggrahan.",
            "kondisi_mutakhir": "Air telah surut total, warga membersihkan sisa lumpur, lalu lintas lancar.",
            "lead": (
                "Genangan Air Luapan Kali Pesanggrahan di Kebayoran Lama Surut Total",
                "Radio Satgas BPBD DKI",
                "https://bpbd.jakarta.go.id/pantauan-kali-pesanggrahan",
                "Laporan manual ad-hoc via radio satgas. Pompa mobil mengatasi genangan dalam dua jam.",
            ),
            "extras": [],
        },
        {
            "seq": "006",
            "kategori_id": "kategori-cuaca-ekstrem",
            "wilayah_id": make_id("wilayah", "35.08.01"),
            "waktu_riil": now - datetime.timedelta(hours=4, minutes=15),
            "status": "TERVERIFIKASI",
            "is_isu_bantuan": True,
            "is_manual": False,
            "created_by": None,
            "dampak_korban": {
                "meninggal": 0,
                "luka_berat": 0,
                "luka_ringan": 4,
                "hilang": 0,
                "mengungsi": 60,
                "lokasi_pengungsi": "Balai Desa Pronojiwo",
            },
            "dampak_kerusakan": {
                "rumah_rb": 1,
                "rumah_rs": 6,
                "rumah_rr": 18,
                "rumah_terendam": 0,
                "fasum": 2,
                "luas_ha": 0,
                "sarpras_keterangan": "Pohon tumbang menimpa jaringan listrik dan atap sekolah dasar",
            },
            "upaya": "BPBD Lumajang bersama PLN dan relawan membersihkan pohon tumbang serta mendistribusikan terpal darurat.",
            "kondisi_mutakhir": "Listrik 70% pulih, warga membutuhkan tambahan terpal dan logistik permakanan.",
            "lead": (
                "Angin Kencang Rusak 25 Rumah di Kecamatan Pronojiwo Lumajang",
                "Kompas.com",
                "https://surabaya.kompas.com/cuaca-ekstrem-pronojiwo-lumajang",
                "Hujan disertai angin kencang merusak atap rumah warga dan 2 fasilitas umum di Pronojiwo. Warga memerlukan bantuan terpal darurat.",
            ),
            "extras": [],
        },
    ]

    verified_ids: list[str] = []
    for item in sample_incidents:
        kode = f"BNPB-{date_part}-{item['seq']}"
        ev_id = make_id("kejadian", kode)
        if item["status"] == "TERVERIFIKASI":
            verified_ids.append(ev_id)

        ev_doc = {
            "_id": ev_id,
            "_type": "kejadianBencana",
            "kode_kejadian": kode,
            "siklus": ref(siklus_id),
            "wilayah": ref(item["wilayah_id"]),
            "kategori": ref(item["kategori_id"]),
            "waktu_kejadian_riil": item["waktu_riil"].isoformat(),
            "waktu_kejadian_text": item["waktu_riil"].strftime("%d/%m/%Y %H:%M WIB"),
            "dampak_korban": {**DEFAULT_DAMPAK_KORBAN, **item["dampak_korban"]},
            "dampak_kerusakan": {**DEFAULT_DAMPAK_KERUSAKAN, **item["dampak_kerusakan"]},
            "upaya": item["upaya"],
            "kondisi_mutakhir": item["kondisi_mutakhir"],
            "status_verifikasi": item["status"],
            "is_manual_entry": item["is_manual"],
            "is_isu_bantuan": item["is_isu_bantuan"],
        }
        if item["created_by"]:
            ev_doc["created_by"] = ref(item["created_by"])
        child_mutations.append({"createIfNotExists": ev_doc})

        lead_judul, lead_portal, lead_url, lead_ringkas = item["lead"]
        child_mutations.append(
            {
                "createIfNotExists": {
                    "_id": make_id("berita", f"{kode}-lead"),
                    "_type": "beritaBencana",
                    "kejadian": ref(ev_id),
                    "judul": lead_judul,
                    "url_artikel": lead_url,
                    "nama_portal": lead_portal,
                    "isi_ringkas": lead_ringkas,
                    "waktu_terbit": item["waktu_riil"].isoformat(),
                    "similarity_score": 1.0,
                    "is_master_source": True,
                }
            }
        )

        for idx, (portal, url, ringkas) in enumerate(item["extras"], start=1):
            child_mutations.append(
                {
                    "createIfNotExists": {
                        "_id": make_id("berita", f"{kode}-extra-{idx}"),
                        "_type": "beritaBencana",
                        "kejadian": ref(ev_id),
                        "judul": f"{lead_judul} ({portal})",
                        "url_artikel": url,
                        "nama_portal": portal,
                        "isi_ringkas": ringkas,
                        "waktu_terbit": (item["waktu_riil"] + datetime.timedelta(minutes=10 * idx)).isoformat(),
                        "similarity_score": 0.88,
                        "is_master_source": False,
                    }
                }
            )

        child_mutations.append(
            {
                "createIfNotExists": {
                    "_id": make_id("audit", f"{kode}-init"),
                    "_type": "logAuditVerifikasi",
                    "kejadian": ref(ev_id),
                    "pengguna": ref("user-verifikator"),
                    "jenis_aksi": "ENTRI_MANUAL" if item["is_manual"] else "VERIFIKASI",
                    "shift": "PAGI",
                    "status_sebelum": "DRAFT_INGESTION",
                    "status_sesudah": item["status"],
                    "kontak_bpbd_dihubungi": "TRC BPBD Setempat",
                    "catatan": "Pencatatan awal pada siklus operasional 24 jam Pusdalops BNPB.",
                    "waktu_aksi": item["waktu_riil"].isoformat(),
                }
            }
        )

    # 9. LAPORAN HARIAN (Draft awal untuk Petugas Penyusun Laporan)
    nomor_lapsit = f"LAPSIT-{date_part}-01"
    child_mutations.append(
        {
            "createIfNotExists": {
                "_id": make_id("laporan", nomor_lapsit),
                "_type": "laporanHarian",
                "siklus": ref(siklus_id),
                "disusun_oleh": ref("user-penyusun"),
                "daftar_kejadian": [keyed_ref(kid) for kid in verified_ids],
                "nomor_laporan": nomor_lapsit,
                "judul_laporan": f"Laporan Harian Situasi Bencana (Bagian A) — {kode_siklus}",
                "kriteria_penyaringan": {
                    "hanya_terverifikasi": True,
                    "kategori_ids": [],
                    "provinsi_nama": "",
                    "minimal_korban": 0,
                    "minimal_rumah_rusak": 0,
                    "hanya_isu_bantuan": False,
                },
                "narasi_draft": (
                    f"Pada periode siklus {kode_siklus} (07.00 – 07.00 WIB), Pusdalops-PB BNPB "
                    f"mencatat {len(verified_ids)} kejadian bencana signifikan yang telah terverifikasi "
                    "bersama BPBD daerah. Seluruh unsur TRC di wilayah terdampak telah melaksanakan "
                    "evakuasi, pembersihan akses jalan, dan pemenuhan kebutuhan dasar penyintas."
                ),
                "status_laporan": "DRAFT",
                "file_docx_url": "",
                "file_pdf_url": "",
            }
        }
    )

    # Split mutations in chunks of 30 to keep request payloads compact
    for i in range(0, len(child_mutations), 30):
        client.mutate(child_mutations[i : i + 30])

    return client.ping()
