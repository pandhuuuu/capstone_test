import os
import re
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from docx import Document
from pypdf import PdfReader

import apps.dashboard.services as dashboard_services
from apps.dashboard.services import (
    build_infografis_narrative,
    build_sitrep_docx,
    build_sitrep_pdf,
    format_wa_pending_recap,
    format_wa_sitrep,
)


def _sample_cycle() -> dict:
    return {
        "_id": "siklus-20261010",
        "kode_siklus": "SIKLUS-20261010",
        "range_display": "09/10/2026 07:00 WIB - 10/10/2026 07:00 WIB",
    }


def _sample_verified_events() -> list[dict]:
    return [
        {
            "_id": "ev-banjir-1",
            "kode_kejadian": "KJD-20261010-001",
            "jenis_bencana": "Banjir",
            "rumpun_bencana": "HIDROMETEOROLOGI",
            "provinsi_nama": "Jawa Barat",
            "wilayah_hierarchy": "Jawa Barat > Kabupaten Bandung > Kecamatan Dayeuhkolot",
            "waktu_kejadian_text": "09/10/2026 14:30 WIB",
            "korban_meninggal": 2,
            "korban_hilang": 1,
            "korban_luka_berat": 1,
            "korban_luka_ringan": 3,
            "korban_luka": 4,
            "korban_mengungsi": 480,
            "korban_status": "TERDATA",
            "korban_sebagian_pendataan": False,
            "rumah_rusak_berat": 5,
            "rumah_rusak_sedang": 8,
            "rumah_rusak_ringan": 12,
            "rumah_terendam": 1120,
            "fasum": 5,
            "luas_ha": 0,
            "kerusakan_status": "TERDATA",
            "kerusakan_sebagian_pendataan": False,
            "upaya": "BPBD Kab. Bandung melakukan evakuasi warga dan mendirikan posko pengungsian.",
            "kondisi_mutakhir": "Air berangsur surut 10-20 cm.",
            "lead_article": {
                "judul": "Banjir Rendam Ribuan Rumah di Dayeuhkolot Bandung",
                "isi_ringkas": "Hujan intensitas tinggi menyebabkan Sungai Citarum meluap dan merendam permukiman.",
                "nama_portal": "Antara News",
                "url_artikel": "https://www.antaranews.com/berita/banjir-bandung",
            },
            "berita_list": [
                {
                    "nama_portal": "Antara News",
                    "url_artikel": "https://www.antaranews.com/berita/banjir-bandung",
                }
            ],
        },
        {
            "_id": "ev-banjir-2",
            "kode_kejadian": "KJD-20261010-002",
            "jenis_bencana": "Banjir",
            "rumpun_bencana": "HIDROMETEOROLOGI",
            "provinsi_nama": "Jawa Tengah",
            "wilayah_hierarchy": "Jawa Tengah > Kabupaten Demak > Kecamatan Karanganyar",
            "waktu_kejadian_text": "09/10/2026 18:00 WIB",
            "korban_meninggal": 0,
            "korban_hilang": 0,
            "korban_luka": 0,
            "korban_mengungsi": 120,
            "korban_status": "TERDATA",
            "korban_sebagian_pendataan": False,
            "rumah_rusak_berat": 0,
            "rumah_rusak_sedang": 0,
            "rumah_rusak_ringan": 0,
            "rumah_terendam": 65,
            "fasum": 1,
            "luas_ha": 0,
            "kerusakan_status": "TERDATA",
            "kerusakan_sebagian_pendataan": False,
            "lead_article": {
                "judul": "Banjir Genangi Pemukiman di Karanganyar Demak",
                "isi_ringkas": "Luapan sungai menggenangi permukiman warga dengan tinggi muka air 40 cm.",
                "nama_portal": "Detikcom",
                "url_artikel": "https://news.detik.com/banjir-demak",
            },
            "berita_list": [
                {
                    "nama_portal": "Detikcom",
                    "url_artikel": "https://news.detik.com/banjir-demak",
                }
            ],
        },
        {
            "_id": "ev-longsor-1",
            "kode_kejadian": "KJD-20261010-003",
            "jenis_bencana": "Tanah Longsor",
            "rumpun_bencana": "HIDROMETEOROLOGI",
            "provinsi_nama": "Sumatera Utara",
            "wilayah_hierarchy": "Sumatera Utara > Kabupaten Tapanuli Utara > Kecamatan Tarutung",
            "waktu_kejadian_text": "09/10/2026 21:15 WIB",
            "korban_meninggal": 0,
            "korban_hilang": 0,
            "korban_luka": 0,
            "korban_mengungsi": 0,
            "korban_status": "NIHIL",
            "korban_sebagian_pendataan": False,
            "rumah_rusak_berat": 2,
            "rumah_rusak_sedang": 0,
            "rumah_rusak_ringan": 0,
            "rumah_terendam": 0,
            "fasum": 0,
            "luas_ha": 0,
            "kerusakan_status": "TERDATA",
            "kerusakan_sebagian_pendataan": False,
            "lead_article": {
                "judul": "Tanah Longsor Tutup Akses Jalan di Tarutung",
                "isi_ringkas": "Material longsor menutup badan jalan lintas dan merusak dua rumah warga.",
                "nama_portal": "Kompas.com",
                "url_artikel": "https://regional.kompas.com/longsor-tarutung",
            },
            "berita_list": [
                {
                    "nama_portal": "Kompas.com",
                    "url_artikel": "https://regional.kompas.com/longsor-tarutung",
                }
            ],
        },
    ]


def _extract_docx_paragraphs(buf) -> list[str]:
    buf.seek(0)
    doc = Document(buf)
    return [p.text for p in doc.paragraphs if p.text.strip()]


def _extract_pdf_text(buf) -> str:
    buf.seek(0)
    reader = PdfReader(buf)
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    return re.sub(r"\s+", " ", text).strip()


class TestExportsFromServicesInit(unittest.TestCase):
    def test_public_exports_exist(self):
        expected = {
            "build_sitrep_docx",
            "build_sitrep_pdf",
            "build_infografis_narrative",
            "format_wa_sitrep",
            "format_wa_pending_recap",
        }
        for name in expected:
            self.assertIn(name, dashboard_services.__all__)
            self.assertTrue(callable(getattr(dashboard_services, name)))


class TestBuildInfografisNarrative(unittest.TestCase):
    def test_empty_events(self):
        text = build_infografis_narrative([], _sample_cycle())
        self.assertEqual(
            text,
            "Pada periode pemantauan ini tidak terdapat kejadian bencana yang tercatat dalam Logbook Pusdalops BNPB.",
        )

    def test_events_with_impacts_and_multiple_categories(self):
        events = _sample_verified_events()
        text = build_infografis_narrative(events, _sample_cycle())

        self.assertIn("09/10/2026 07:00 WIB - 10/10/2026 07:00 WIB", text)
        self.assertIn("3 kejadian bencana", text)
        self.assertIn("3 provinsi", text)
        self.assertIn("didominasi oleh Banjir (2 kejadian)", text)
        self.assertIn("Tanah Longsor (1 kejadian)", text)
        self.assertIn("2 jiwa meninggal dunia", text)
        self.assertIn("1 jiwa hilang", text)
        self.assertIn("4 jiwa luka-luka", text)
        self.assertIn("600 jiwa menderita & mengungsi", text)
        self.assertIn("1.212 unit rumah terdampak", text)
        self.assertIn("7 rusak berat", text)
        self.assertIn("8 rusak sedang", text)
        self.assertIn("12 rusak ringan", text)
        self.assertIn("1.185 terendam", text)
        self.assertIn("6 unit fasilitas umum terdampak", text)
        self.assertNotIn("pendataan lapangan oleh BPBD setempat", text)

    def test_single_category_and_single_province(self):
        ev = dict(_sample_verified_events()[0])
        text = build_infografis_narrative([ev], _sample_cycle())
        self.assertIn("1 kejadian bencana di 1 provinsi (Jawa Barat)", text)
        self.assertIn("Seluruh kejadian merupakan jenis Banjir.", text)

    def test_nihil_impacts(self):
        events = [
            {
                "_id": "ev-nihil-1",
                "jenis_bencana": "Angin Puting Beliung",
                "provinsi_nama": "Bali",
                "korban_status": "NIHIL",
                "kerusakan_status": "NIHIL",
            }
        ]
        text = build_infografis_narrative(events, _sample_cycle())
        self.assertIn("tercatat nihil korban jiwa", text)
        self.assertIn("dampak kerusakan rumah dan fasilitas umum tercatat nihil", text)
        self.assertNotIn("pendataan lapangan oleh BPBD setempat", text)

    def test_pending_impacts_adds_bpbd_note(self):
        events = [
            {
                "_id": "ev-pend-1",
                "jenis_bencana": "Gempa Bumi",
                "provinsi_nama": "Sulawesi Tengah",
                "korban_status": "DALAM_PENDATAAN",
                "kerusakan_status": "DALAM_PENDATAAN",
            }
        ]
        text = build_infografis_narrative(events, _sample_cycle())
        self.assertIn("belum tercatat adanya korban terverifikasi", text)
        self.assertIn("rincian kerusakan rumah dan fasilitas umum masih dalam pendataan", text)
        self.assertIn("pendataan lapangan oleh BPBD setempat", text)

    def test_custom_stats_and_category_summary(self):
        events = [_sample_verified_events()[0]]
        stats = {
            "total_kejadian": 6,
            "total_meninggal": 3,
            "total_hilang": 0,
            "total_luka": 5,
            "total_mengungsi": 250,
            "total_rumah_rb": 4,
            "total_rumah_rs": 6,
            "total_rumah_rr": 10,
            "total_terendam": 30,
            "total_rumah": 50,
            "total_fasum": 2,
        }
        cat_summary = [
            {"nama": "Banjir", "jumlah": 3},
            {"nama": "Tanah Longsor", "jumlah": 2},
            {"nama": "Kebakaran Pemukiman", "jumlah": 1},
        ]
        text = build_infografis_narrative(
            events,
            _sample_cycle(),
            stats=stats,
            category_summary=cat_summary,
        )
        self.assertIn("6 kejadian bencana", text)
        self.assertIn("Banjir (3 kejadian)", text)
        self.assertIn("Tanah Longsor (2 kejadian)", text)
        self.assertIn("Kebakaran Pemukiman (1 kejadian)", text)
        self.assertIn("3 jiwa meninggal dunia", text)
        self.assertIn("50 unit rumah terdampak", text)
        self.assertIn("2 unit fasilitas umum terdampak", text)


class TestSitrepDocxAndPdfInfografisNarrative(unittest.TestCase):
    def test_docx_contains_default_infografis_narrative_under_section_b(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        buf = build_sitrep_docx(events, cycle, disusun_oleh="Petugas A")
        paragraphs = _extract_docx_paragraphs(buf)
        full_text = "\n".join(paragraphs)

        expected_narasi = build_infografis_narrative(events, cycle)
        self.assertIn("B. Infografis Bencana Indonesia", full_text)
        self.assertIn(expected_narasi, full_text)
        self.assertLess(
            full_text.index("B. Infografis Bencana Indonesia"),
            full_text.index(expected_narasi),
        )
        self.assertLess(
            full_text.index(expected_narasi),
            full_text.index("H. Petugas Piket"),
        )

    def test_docx_contains_custom_infografis_narrative(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        custom_nar = "Narasi infografis kustom dari editor A4.\nParagraf kedua narasi khusus."
        buf = build_sitrep_docx(
            events,
            cycle,
            custom_payload={"narasi_infografis": custom_nar},
        )
        full_text = "\n".join(_extract_docx_paragraphs(buf))
        self.assertIn("Narasi infografis kustom dari editor A4.", full_text)
        self.assertIn("Paragraf kedua narasi khusus.", full_text)
        self.assertNotIn("Berdasarkan rekapitulasi kejadian bencana", full_text)

    def test_pdf_contains_default_infografis_narrative(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        buf = build_sitrep_pdf(events, cycle, disusun_oleh="Petugas A")
        text = _extract_pdf_text(buf)

        self.assertIn("B. Infografis Bencana Indonesia", text)
        self.assertIn("tercatat sebanyak 3 kejadian bencana di 3 provinsi", text)
        self.assertIn("didominasi oleh Banjir (2 kejadian)", text)
        self.assertIn("1.212 unit rumah terdampak", text)
        self.assertLess(
            text.index("B. Infografis Bencana Indonesia"),
            text.index("tercatat sebanyak 3 kejadian bencana"),
        )
        self.assertLess(
            text.index("tercatat sebanyak 3 kejadian bencana"),
            text.index("H. Petugas Piket"),
        )

    def test_pdf_contains_custom_infografis_narrative_and_escapes_xml(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        custom_nar = "Narasi kustom PDF: Banjir & Longsor berdampak > 100 jiwa & < 50 unit rumah."
        buf = build_sitrep_pdf(
            events,
            cycle,
            custom_payload={"narasi_infografis": custom_nar},
        )
        text = _extract_pdf_text(buf)
        self.assertIn("Banjir & Longsor berdampak > 100 jiwa & < 50 unit rumah.", text)

    def test_docx_and_pdf_empty_events_include_empty_narrative(self):
        cycle = _sample_cycle()
        expected = build_infografis_narrative([], cycle)

        docx_text = "\n".join(_extract_docx_paragraphs(build_sitrep_docx([], cycle)))
        pdf_text = _extract_pdf_text(build_sitrep_pdf([], cycle))

        self.assertIn(expected, docx_text)
        self.assertIn(expected, pdf_text)


class TestFormatWaSitrep(unittest.TestCase):
    def test_wa_sitrep_contains_section_b_between_a_and_extra_sections(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        out = format_wa_sitrep(
            events,
            cycle,
            custom_payload={
                "bagian_tambahan": [
                    {"kode_bagian": "C", "judul": "Peringatan Dini BMKG", "isi": "Potensi hujan lebat."}
                ],
                "petugas_piket": "Budi Santoso\nSiti Rahma",
            },
        )
        expected_narasi = build_infografis_narrative(events, cycle)

        self.assertIn("*A. Kejadian Bencana*", out)
        self.assertIn("*B. Ringkasan Infografis Bencana Indonesia*", out)
        self.assertIn(expected_narasi, out)
        self.assertIn("*C. Peringatan Dini BMKG*", out)
        self.assertIn("*H. Petugas Piket", out)

        idx_a = out.index("*A. Kejadian Bencana*")
        idx_b = out.index("*B. Ringkasan Infografis Bencana Indonesia*")
        idx_c = out.index("*C. Peringatan Dini BMKG*")
        idx_h = out.index("*H. Petugas Piket")
        self.assertTrue(idx_a < idx_b < idx_c < idx_h)

    def test_wa_sitrep_uses_custom_narasi_infografis(self):
        events = _sample_verified_events()
        cycle = _sample_cycle()
        out = format_wa_sitrep(
            events,
            cycle,
            custom_payload={"narasi_infografis": "Ringkasan khusus pimpinan dari Editor A4."},
        )
        self.assertIn("*B. Ringkasan Infografis Bencana Indonesia*", out)
        self.assertIn("Ringkasan khusus pimpinan dari Editor A4.", out)
        self.assertNotIn("Berdasarkan rekapitulasi kejadian bencana", out)


class TestFormatWaPendingRecap(unittest.TestCase):
    def test_pending_recap_formats_items_impacts_boilerplate_and_filter(self):
        long_summary = (
            "Hujan deras disertai angin kencang sejak dini hari mengakibatkan tanggul sungai jebol "
            "dan merendam ratusan rumah warga di tiga kelurahan utama. Petugas BPBD kabupaten bersama "
            "relawan gabungan telah mengerahkan perahu karet untuk mengevakuasi lansia serta balita "
            "menuju posko darurat sementara di aula kecamatan."
        )
        self.assertGreater(len(long_summary), 220)

        pending_events = [
            {
                "_id": "pend-1",
                "kode_kejadian": "KJD-20261010-101",
                "jenis_bencana": "Banjir",
                "is_isu_bantuan": True,
                "wilayah_hierarchy": "Jawa Barat > Kabupaten Bandung > Kecamatan Baleendah",
                "waktu_kejadian_text": "10/10/2026 08:15 WIB",
                "korban_meninggal": 2,
                "korban_mengungsi": 120,
                "rumah_terendam": 35,
                "source_count": 2,
                "lead_article": {
                    "judul": "Banjir Bandang Terjang Baleendah, Warga Butuh Bantuan Logistik",
                    "isi_ringkas": long_summary,
                    "nama_portal": "Detikcom",
                    "url_artikel": "https://news.detik.com/banjir-baleendah",
                },
                "berita_list": [
                    {
                        "nama_portal": "Detikcom",
                        "url_artikel": "https://news.detik.com/banjir-baleendah",
                    },
                    {
                        "nama_portal": "Kompas.com",
                        "url_artikel": "https://regional.kompas.com/banjir-baleendah",
                    },
                ],
            },
            {
                "_id": "pend-2",
                "kode_kejadian": "KJD-20261010-102",
                "jenis_bencana": "Kebakaran Pemukiman",
                "is_isu_bantuan": False,
                "wilayah_hierarchy": "DKI Jakarta > Jakarta Timur > Kecamatan Matraman",
                "waktu_kejadian_text": "10/10/2026 09:00 WIB",
                "source_count": 1,
                "lead_article": {
                    "judul": "Kebakaran Landa Pemukiman Padat di Matraman",
                    "isi_ringkas": (
                        "Laporan kejadian dari Antara News (10/10/2026). "
                        "Buka tautan sumber asli untuk membaca kronologi lengkap."
                    ),
                    "nama_portal": "Antara News",
                    "url_artikel": "https://www.antaranews.com/kebakaran-matraman",
                },
                "berita_list": [
                    {
                        "nama_portal": "Antara News",
                        "url_artikel": "https://www.antaranews.com/kebakaran-matraman",
                    }
                ],
            },
            {
                "_id": "pend-3",
                "kode_kejadian": "KJD-20261010-103",
                "jenis_bencana": "Banjir",
                "is_isu_bantuan": False,
                "wilayah_hierarchy": "Banten > Kota Tangerang",
                "waktu_kejadian_text": "10/10/2026 09:30 WIB",
                "lead_article": {
                    "judul": "Genangan Air Mulai Masuk Permukiman di Tangerang",
                    "isi_ringkas": "",
                    "nama_portal": "Tribunnews",
                    "url_artikel": "https://www.tribunnews.com/banjir-tangerang",
                },
                "berita_list": [
                    {
                        "nama_portal": "Tribunnews",
                        "url_artikel": "https://www.tribunnews.com/banjir-tangerang",
                    }
                ],
            },
        ]

        out = format_wa_pending_recap(
            pending_events,
            _sample_cycle(),
            filter_note="Provinsi: Jawa Barat, Banten, DKI Jakarta",
        )

        self.assertIn("*REKAPITULASI BERITA BENCANA (BELUM TERVERIFIKASI / PENDING)*", out)
        self.assertIn("BADAN NASIONAL PENANGGULANGAN BENCANA", out)
        self.assertIn("Periode Siklus: 09/10/2026 07:00 WIB - 10/10/2026 07:00 WIB (SIKLUS-20261010)", out)
        self.assertRegex(out, r"Waktu Tarik: \d{2}/\d{2}/\d{4} \d{2}:\d{2} WIB")
        self.assertIn("Filter: Provinsi: Jawa Barat, Banten, DKI Jakarta", out)
        self.assertIn("Total: 3 kejadian pending (Banjir: 2, Kebakaran Pemukiman: 1)", out)
        self.assertIn("_Status: Menunggu verifikasi & konfirmasi resmi BPBD setempat._", out)

        # Item 1 checks
        self.assertIn("*1. [Banjir] Banjir Bandang Terjang Baleendah, Warga Butuh Bantuan Logistik [ISU BANTUAN]*", out)
        self.assertIn("• Kode: KJD-20261010-101 | Waktu: 10/10/2026 08:15 WIB", out)
        self.assertIn("• Lokasi: Jawa Barat > Kabupaten Bandung > Kecamatan Baleendah", out)
        self.assertIn("• Dampak Awal: 2 meninggal, 120 mengungsi/terdampak, 35 rumah terendam", out)
        self.assertIn("• Sumber (2 rujukan): Detikcom, Kompas.com", out)
        self.assertIn("https://news.detik.com/banjir-baleendah", out)

        summary_lines = [ln for ln in out.splitlines() if ln.startswith("• Ringkasan: ")]
        self.assertEqual(len(summary_lines), 1)
        summary_body = summary_lines[0].removeprefix("• Ringkasan: ")
        self.assertLessEqual(len(summary_body), 220)
        self.assertTrue(summary_body.endswith("..."))

        # Item 2 checks (boilerplate skipped, zero impacts -> Dalam pendataan)
        self.assertIn("*2. [Kebakaran Pemukiman] Kebakaran Landa Pemukiman Padat di Matraman*", out)
        self.assertNotIn("Buka tautan sumber asli", out)
        self.assertIn("• Dampak Awal: Dalam pendataan", out)
        self.assertIn("• Sumber (1 rujukan): Antara News", out)

        # Footer checks
        self.assertIn("pusdalops@bnpb.go.id", out)

    def test_pending_recap_empty_list(self):
        out = format_wa_pending_recap([], _sample_cycle())
        self.assertIn("*REKAPITULASI BERITA BENCANA (BELUM TERVERIFIKASI / PENDING)*", out)
        self.assertIn("Total: 0 kejadian pending", out)
        self.assertIn("Nihil berita bencana berstatus belum terverifikasi (pending)", out)
        self.assertIn("pusdalops@bnpb.go.id", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
