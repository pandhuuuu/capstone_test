import datetime
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from django.test import Client, RequestFactory

from apps.dashboard.auth import ROLE_PENYUSUN, ROLE_VERIFIKATOR, SESSION_KEY
from apps.dashboard.views import _resolve_wilayah_submission
from apps.sanity_client.repositories import WIB


def _sample_cycle():
    buka = datetime.datetime(2026, 12, 28, 7, 0, tzinfo=WIB)
    tutup = datetime.datetime(2026, 12, 29, 7, 0, tzinfo=WIB)
    return {
        "_id": "siklus-20261228",
        "id": "siklus-20261228",
        "kode_siklus": "SIKLUS-20261228",
        "waktu_buka": buka.isoformat(),
        "waktu_tutup": tutup.isoformat(),
        "waktu_buka_dt": buka,
        "waktu_tutup_dt": tutup,
        "range_display": "28/12/2026 07:00 WIB - 29/12/2026 07:00 WIB",
        "is_locked": False,
        "locked_by_name": "",
    }


def _sample_event(ev_id="ev-1", kode="BNPB-20261228-001", status="PENDING", jenis="Banjir"):
    return {
        "_id": ev_id,
        "id": ev_id,
        "kode_kejadian": kode,
        "jenis_bencana": jenis,
        "kelompok_bencana": "HIDROMETEOROLOGI",
        "rumpun_bencana": "HIDROMETEOROLOGI",
        "kategori_warna": "#1D4ED8",
        "kategori": {"_id": "kategori-banjir", "nama_kategori": jenis, "kelompok_bencana": "HIDROMETEOROLOGI", "warna_grafik": "#1D4ED8"},
        "status_verifikasi": status,
        "is_isu_bantuan": status == "PENDING",
        "is_manual_entry": False,
        "ada_update_baru": False,
        "waktu_kejadian_text": "28/12/2026 21:16 WIB",
        "waktu_kejadian_riil": "2026-12-28T21:16:00+07:00",
        "waktu_riil_dt": datetime.datetime(2026, 12, 28, 21, 16, tzinfo=WIB),
        "wilayah": {"_id": "wilayah-32-04", "id_wilayah": "32.04", "nama_wilayah": "KABUPATEN BANDUNG", "level": "KAB_KOTA"},
        "wilayah_hierarchy": "JAWA BARAT > KABUPATEN BANDUNG > DAYEUHKOLOT",
        "provinsi_nama": "JAWA BARAT",
        "kab_kota_nama": "KABUPATEN BANDUNG",
        "kecamatan_nama": "DAYEUHKOLOT",
        "korban_meninggal": 0,
        "korban_luka_berat": 0,
        "korban_luka_ringan": 1,
        "korban_luka": 1,
        "korban_hilang": 0,
        "korban_mengungsi": 120,
        "korban_status": "TERDATA",
        "korban_sebagian_pendataan": False,
        "rumah_rusak_berat": 0,
        "rumah_rusak_sedang": 2,
        "rumah_rusak_ringan": 5,
        "rumah_terendam": 80,
        "fasum": 1,
        "luas_ha": 0.0,
        "kerusakan_status": "TERDATA",
        "kerusakan_sebagian_pendataan": False,
        "dampak_korban": {"meninggal": 0, "luka_berat": 0, "luka_ringan": 1, "hilang": 0, "mengungsi": 120, "status_pelaporan": "TERDATA"},
        "dampak_kerusakan": {"rumah_rb": 0, "rumah_rs": 2, "rumah_rr": 5, "rumah_terendam": 80, "fasum": 1, "luas_ha": 0.0, "status_pelaporan": "TERDATA"},
        "upaya": "BPBD melakukan kaji cepat dan evakuasi warga.",
        "kondisi_mutakhir": "Genangan mulai surut.",
        "lead_article": {
            "judul": "Banjir Luapan Citarum Rendam 80 Rumah di Dayeuhkolot",
            "nama_portal": "Detik News",
            "url_artikel": "https://news.detik.com/banjir-dayeuhkolot",
            "isi_ringkas": "Banjir akibat luapan Sungai Citarum merendam 80 rumah warga di Dayeuhkolot.",
            "is_master_source": True,
        },
        "berita_list": [
            {
                "judul": "Banjir Luapan Citarum Rendam 80 Rumah di Dayeuhkolot",
                "nama_portal": "Detik News",
                "url_artikel": "https://news.detik.com/banjir-dayeuhkolot",
                "isi_ringkas": "Banjir akibat luapan Sungai Citarum merendam 80 rumah warga di Dayeuhkolot.",
                "is_master_source": True,
            }
        ],
        "source_count": 1,
        "audit_logs": [],
    }


def _logged_in_client(role: str) -> Client:
    client = Client()
    session = client.session
    session[SESSION_KEY] = {
        "_id": f"user-{role.lower()}",
        "nama": "Petugas Uji",
        "username": "uji",
        "role": role,
        "shift": "PAGI",
        "is_active": True,
    }
    session.save()
    client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key
    return client


class FeedbackViewsIntegrationTests(unittest.TestCase):
    def test_api_wilayah_options_kab_kota_and_kecamatan(self):
        client = _logged_in_client(ROLE_VERIFIKATOR)

        # 1. Kab/Kota by Provinsi (Jawa Barat = 32 -> 27 Kab/Kota)
        resp = client.get("/api/wilayah/options/", {"level": "kab_kota", "provinsi": "wilayah-32"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(len(data["items"]), 27)
        names = {it["nama"] for it in data["items"]}
        self.assertIn("KABUPATEN BANDUNG", names)
        self.assertIn("KOTA BANDUNG", names)

        # 2. Global search Kab/Kota via alias 'jakpus'
        resp_alias = client.get("/api/wilayah/options/", {"level": "kab_kota", "q": "jakpus"})
        self.assertEqual(resp_alias.status_code, 200)
        alias_items = resp_alias.json()["items"]
        self.assertTrue(any(it["nama"] == "KOTA JAKARTA PUSAT" and it["provinsi_id"] == "wilayah-31" for it in alias_items))

        # 3. Kecamatan by Kab/Kota code (32.04 Kabupaten Bandung -> includes DAYEUHKOLOT)
        resp_kec = client.get("/api/wilayah/options/", {"level": "kecamatan", "kab_kota": "32.04", "q": "dayeuh"})
        self.assertEqual(resp_kec.status_code, 200)
        kec_items = resp_kec.json()["items"]
        self.assertTrue(any(it["nama"] == "DAYEUHKOLOT" and it["kode"] == "32.04.12" for it in kec_items))

        # 4. Kecamatan by Kab/Kota text fallback (Kota Jakarta Pusat -> 8 kecamatan)
        resp_jakpus = client.get(
            "/api/wilayah/options/",
            {"level": "kecamatan", "provinsi": "wilayah-31", "kab_kota_text": "KOTA JAKARTA PUSAT"},
        )
        self.assertEqual(resp_jakpus.status_code, 200)
        jakpus_data = resp_jakpus.json()
        self.assertEqual(jakpus_data["kab_kota_kode"], "31.71")
        self.assertEqual(len(jakpus_data["items"]), 8)
        self.assertIn("TANAH ABANG", {it["nama"] for it in jakpus_data["items"]})

    @patch("apps.dashboard.views.MasterWilayahRepo.ensure_from_kemendagri_row", return_value="wilayah-32-04-12")
    def test_resolve_wilayah_submission_maps_selected_kecamatan(self, mock_ensure):
        rf = RequestFactory()
        req = rf.post(
            "/event/create/",
            {
                "provinsi_id": "wilayah-32",
                "kab_kota_text": "KABUPATEN BANDUNG",
                "kab_kota_kode": "32.04",
                "kecamatan_text": "DAYEUHKOLOT",
                "kecamatan_kode": "32.04.12",
            },
        )
        wilayah_id, kab_text, kec_text = _resolve_wilayah_submission(req)
        self.assertEqual(wilayah_id, "wilayah-32-04-12")
        self.assertEqual(kab_text, "KABUPATEN BANDUNG")
        self.assertEqual(kec_text, "DAYEUHKOLOT")
        mock_ensure.assert_called_once()
        row_arg, level_arg = mock_ensure.call_args[0]
        self.assertEqual(level_arg, "KECAMATAN")
        self.assertEqual(row_arg["kecamatan_kode"], "32.04.12")

    @patch("apps.dashboard.views.PengaturanRepo.get_kop_config", return_value={})
    @patch("apps.dashboard.views.KejadianBencanaRepo.list_by_cycle")
    @patch("apps.dashboard.views.SiklusLaporanRepo.list_all")
    @patch("apps.dashboard.views.SiklusLaporanRepo.get_or_create_current_cycle")
    def test_export_pending_wa_endpoint(self, mock_cur, mock_all_cyc, mock_events, _mock_kop):
        cycle = _sample_cycle()
        mock_cur.return_value = cycle
        mock_all_cyc.return_value = [cycle]
        mock_events.return_value = [
            _sample_event("ev-pend-1", "BNPB-20261228-046", status="PENDING", jenis="Kebakaran Pemukiman"),
            _sample_event("ev-ver-1", "BNPB-20261228-001", status="TERVERIFIKASI", jenis="Banjir"),
        ]

        client = _logged_in_client(ROLE_VERIFIKATOR)
        resp = client.get("/verifikasi/export/wa-pending/")
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["count"], 1)
        self.assertIn("BELUM TERVERIFIKASI", payload["text"])
        self.assertIn("BNPB-20261228-046", payload["text"])
        self.assertNotIn("BNPB-20261228-001", payload["text"])

    @patch("apps.dashboard.views.PengaturanRepo.get_last_sync_info", return_value={})
    @patch("apps.dashboard.views.MasterWilayahRepo.list_by_level")
    @patch("apps.dashboard.views.KategoriBencanaRepo.list_all")
    @patch("apps.dashboard.views.KejadianBencanaRepo.list_by_cycle")
    @patch("apps.dashboard.views.SiklusLaporanRepo.list_all")
    @patch("apps.dashboard.views.SiklusLaporanRepo.get_or_create_current_cycle")
    def test_verification_page_renders_comboboxes_and_pending_wa_button(
        self, mock_cur, mock_all_cyc, mock_events, mock_cats, mock_provs, _mock_sync
    ):
        cycle = _sample_cycle()
        mock_cur.return_value = cycle
        mock_all_cyc.return_value = [cycle]
        mock_events.return_value = [_sample_event("ev-p1", "BNPB-20261228-010", status="PENDING")]
        mock_cats.return_value = [
            {"id": "kategori-banjir", "_id": "kategori-banjir", "nama_kategori": "Banjir", "kelompok_bencana": "HIDROMETEOROLOGI", "warna_grafik": "#1D4ED8"}
        ]
        mock_provs.return_value = [{"id": "wilayah-32", "_id": "wilayah-32", "nama_wilayah": "JAWA BARAT"}]

        client = _logged_in_client(ROLE_VERIFIKATOR)
        resp = client.get("/verifikasi/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertIn("Laporan WA Pending (1)", html)
        self.assertIn('id="pendingWaDialog"', html)
        self.assertIn('id="m_kab_listbox"', html)
        self.assertIn('id="m_kec_listbox"', html)
        self.assertIn('id="v_kab_listbox"', html)
        self.assertIn('id="v_kec_listbox"', html)

    @patch("apps.dashboard.views.PengaturanRepo.get_kop_config", return_value={})
    @patch("apps.dashboard.views.PenggunaRepo.list_all", return_value=[])
    @patch("apps.dashboard.views.LaporanHarianRepo.list_by_cycle", return_value=[])
    @patch("apps.dashboard.views.LogbookHarianRepo.list_by_cycle")
    @patch("apps.dashboard.views.KategoriBencanaRepo.list_all")
    @patch("apps.dashboard.views.KejadianBencanaRepo.list_by_cycle")
    @patch("apps.dashboard.views.SiklusLaporanRepo.list_all")
    @patch("apps.dashboard.views.SiklusLaporanRepo.get_or_create_current_cycle")
    def test_report_workspace_loads_all_logbook_events_without_filters_or_checkboxes_and_shows_infografis_narrative(
        self, mock_cur, mock_all_cyc, mock_events, mock_cats, mock_lbs, _mock_drafts, _mock_users, _mock_kop
    ):
        cycle = _sample_cycle()
        ev_verified = _sample_event("ev-v1", "BNPB-20261228-001", status="TERVERIFIKASI", jenis="Banjir")
        ev_pending = _sample_event("ev-p1", "BNPB-20261228-002", status="PENDING", jenis="Tanah Longsor")
        mock_cur.return_value = cycle
        mock_all_cyc.return_value = [cycle]
        mock_events.return_value = [ev_verified, ev_pending]
        mock_cats.return_value = [
            {"id": "kategori-banjir", "_id": "kategori-banjir", "nama_kategori": "Banjir", "kelompok_bencana": "HIDROMETEOROLOGI", "warna_grafik": "#1D4ED8"}
        ]
        mock_lbs.return_value = [
            {
                "_id": "lb-1",
                "entries_json": json.dumps(
                    [
                        {"kejadian_id": "ev-v1", "kode_kejadian": "BNPB-20261228-001"},
                        {
                            "kejadian_id": "",
                            "kode_kejadian": "LOG-MANUAL-01",
                            "waktu_jenis": "28/12/2026 10:00 WIB\nCuaca Ekstrem",
                            "lokasi": "Prov. JAWA TENGAH\nKABUPATEN DEMAK",
                            "dampak": "Korban Jiwa:\n• Nihil\n\nKerugian Materiil:\n• Dalam pendataan",
                            "keterangan": "Kronologi:\nAngin kencang merusak atap rumah warga.",
                            "sumber_informasi": "BPBD Demak",
                        },
                    ]
                ),
            }
        ]

        client = _logged_in_client(ROLE_PENYUSUN)
        resp = client.get("/laporan/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")

        # Filter & SOP drawer + checkbox event picker harus sudah hilang
        self.assertNotIn("Filter &amp; Kriteria SOP BNPB", html)
        self.assertNotIn('type="checkbox" name="kejadian_ids"', html)
        self.assertNotIn("selectAllLogbookEvents", html)

        # Semua isi Logbook (linked + manual row) otomatis muncul di A4, pending tidak ikut
        self.assertIn("BNPB-20261228-001", html)
        self.assertIn("LOG-MANUAL-01", html)
        self.assertNotIn("BNPB-20261228-002", html)

        # Narasi penjelasan infografis tampil & live editable
        self.assertIn('id="previewNarasiInfografis"', html)
        self.assertIn("Penjelasan Infografis:", html)
        self.assertIn("2 kejadian bencana", html)

    @patch("apps.dashboard.views.PengaturanRepo.get_kop_config", return_value={})
    @patch("apps.dashboard.views.LogbookHarianRepo.list_by_cycle")
    @patch("apps.dashboard.views.KejadianBencanaRepo.list_by_cycle")
    @patch("apps.dashboard.views.SiklusLaporanRepo.get_by_id")
    def test_export_wa_live_includes_all_logbook_events_and_custom_infografis_narrative(
        self, mock_cyc, mock_events, mock_lbs, _mock_kop
    ):
        cycle = _sample_cycle()
        ev_verified = _sample_event("ev-v1", "BNPB-20261228-001", status="TERVERIFIKASI", jenis="Banjir")
        mock_cyc.return_value = cycle
        mock_events.return_value = [ev_verified]
        mock_lbs.return_value = [
            {"_id": "lb-1", "entries_json": json.dumps([{"kejadian_id": "ev-v1", "kode_kejadian": "BNPB-20261228-001"}])}
        ]

        client = _logged_in_client(ROLE_PENYUSUN)
        resp = client.post(
            "/laporan/export/wa/",
            {
                "siklus_id": cycle["_id"],
                "nomor_laporan": "LAPSIT-20261228-01",
                "judul_laporan": "LAPORAN HARIAN",
                "narasi_draft": "Narasi pembuka resmi.",
                "isi_laporan_custom": json.dumps(
                    {"narasi_infografis": "Infografis menunjukkan 1 kejadian banjir yang terkendali."}
                ),
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("BNPB-20261228-001", data["text"])
        self.assertIn("*B. Ringkasan Infografis Bencana Indonesia*", data["text"])
        self.assertIn("Infografis menunjukkan 1 kejadian banjir yang terkendali.", data["text"])

    @patch("apps.dashboard.views.PengaturanRepo.get_kop_config", return_value={})
    @patch("apps.dashboard.views.PenggunaRepo.list_all", return_value=[])
    @patch("apps.dashboard.views.LaporanHarianRepo.list_by_cycle")
    @patch("apps.dashboard.views.LogbookHarianRepo.list_by_cycle")
    @patch("apps.dashboard.views.KategoriBencanaRepo.list_all")
    @patch("apps.dashboard.views.KejadianBencanaRepo.list_by_cycle")
    @patch("apps.dashboard.views.SiklusLaporanRepo.list_all")
    @patch("apps.dashboard.views.SiklusLaporanRepo.get_or_create_current_cycle")
    def test_stale_empty_saved_infografis_narrative_auto_refreshes_when_logbook_has_events(
        self, mock_cur, mock_all_cyc, mock_events, mock_cats, mock_lbs, mock_drafts, _mock_users, _mock_kop
    ):
        cycle = _sample_cycle()
        ev_verified = _sample_event("ev-v1", "BNPB-20261228-001", status="TERVERIFIKASI", jenis="Banjir")
        mock_cur.return_value = cycle
        mock_all_cyc.return_value = [cycle]
        mock_events.return_value = [ev_verified]
        mock_cats.return_value = [
            {"id": "kategori-banjir", "_id": "kategori-banjir", "nama_kategori": "Banjir", "kelompok_bencana": "HIDROMETEOROLOGI", "warna_grafik": "#1D4ED8"}
        ]
        mock_lbs.return_value = [
            {"_id": "lb-1", "entries_json": json.dumps([{"kejadian_id": "ev-v1", "kode_kejadian": "BNPB-20261228-001"}])}
        ]
        # Simulasikan draft lama yang sempat disimpan ketika logbook masih kosong (0 kejadian)
        mock_drafts.return_value = [
            {
                "_id": "laporan-stale-1",
                "id": "laporan-stale-1",
                "nomor_laporan": "LAPSIT-20261228-01",
                "judul_laporan": "LAPORAN HARIAN",
                "narasi_draft": "Narasi pembuka.",
                "status_laporan": "DRAFT",
                "daftar_kejadian_ids": [],
                "isi_laporan_custom": json.dumps(
                    {
                        "narasi_infografis": "Pada periode pemantauan ini tidak terdapat kejadian bencana yang tercatat dalam Logbook Pusdalops BNPB."
                    }
                ),
            }
        ]

        client = _logged_in_client(ROLE_PENYUSUN)
        resp = client.get("/laporan/")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode("utf-8")
        self.assertNotIn("tidak terdapat kejadian bencana yang tercatat dalam Logbook", html)
        self.assertIn("tercatat sebanyak 1 kejadian bencana", html)

    @patch("apps.dashboard.views.KejadianBencanaRepo.get_by_id")
    def test_get_event_json_location_hint_omits_kemendagri_word(self, mock_get_ev):
        ev = _sample_event("ev-1", "BNPB-20261228-001", status="PENDING")
        ev["kab_kota_text"] = None
        ev["kecamatan_text"] = None
        ev["siklus"] = _sample_cycle()
        mock_get_ev.return_value = ev

        client = _logged_in_client(ROLE_VERIFIKATOR)
        resp = client.get("/api/event/BNPB-20261228-001/")
        self.assertEqual(resp.status_code, 200)
        note = resp.json()["wilayah"]["auto_filled_note"]
        self.assertNotIn("Kemendagri", note)
        self.assertIn("dropdown", note)


if __name__ == "__main__":
    unittest.main()
