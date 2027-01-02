import datetime
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402
from django.apps import apps as django_apps  # noqa: E402

if not django_apps.ready:
    django.setup()

from apps.analytics.deduplication import (  # noqa: E402
    DeduplicationEngine,
    clean_text,
    compute_tfidf_similarity_matrix,
    extract_distinctive_tokens,
)
from apps.analytics.kemendagri_matcher import get_kemendagri_matcher  # noqa: E402
from apps.ingestion import services as ingestion_services  # noqa: E402
from apps.sanity_client.repositories import KategoriBencanaRepo, WIB  # noqa: E402


SAMPLE_CATEGORIES = [
    {
        "_id": "kategori-banjir",
        "nama_kategori": "Banjir",
        "kelompok_bencana": "HIDROMETEOROLOGI",
        "warna_grafik": "#1D4ED8",
        "kata_kunci": ["banjir", "genangan", "luapan", "rob", "tanggul jebol"],
    },
    {
        "_id": "kategori-tanah-longsor",
        "nama_kategori": "Tanah Longsor",
        "kelompok_bencana": "HIDROMETEOROLOGI",
        "warna_grafik": "#B45309",
        "kata_kunci": ["longsor", "tebing runtuh", "tanah bergerak", "ambles"],
    },
    {
        "_id": "kategori-karhutla",
        "nama_kategori": "Karhutla",
        "kelompok_bencana": "HIDROMETEOROLOGI",
        "warna_grafik": "#DC2626",
        "kata_kunci": ["karhutla", "kebakaran hutan", "lahan gambut", "titik api", "kabut asap"],
    },
    {
        "_id": "kategori-gempa-bumi",
        "nama_kategori": "Gempa Bumi / Tsunami",
        "kelompok_bencana": "GEOLOGI",
        "warna_grafik": "#7C2D12",
        "kata_kunci": ["gempa", "tsunami", "seismik", "magnitudo", "guncangan", "mmi"],
    },
    {
        "_id": "kategori-cuaca-ekstrem",
        "nama_kategori": "Cuaca Ekstrem",
        "kelompok_bencana": "HIDROMETEOROLOGI",
        "warna_grafik": "#0F766E",
        "kata_kunci": ["puting beliung", "angin kencang", "cuaca ekstrem", "badai", "hujan es"],
    },
    {
        "_id": "kategori-erupsi",
        "nama_kategori": "Erupsi Gunung Api",
        "kelompok_bencana": "GEOLOGI",
        "warna_grafik": "#475569",
        "kata_kunci": ["erupsi", "gunung api", "abu vulkanik", "lahar dingin", "awan panas"],
    },
    {
        "_id": "kategori-kebakaran-pemukiman",
        "nama_kategori": "Kebakaran Pemukiman",
        "kelompok_bencana": "NON_ALAM",
        "warna_grafik": "#EA580C",
        # Sengaja dibuat minimal untuk memastikan sinonim aman tetap bekerja
        "kata_kunci": ["kebakaran pemukiman"],
    },
]


def _karet_tengsin_real_articles() -> list[dict]:
    """4 berita nyata kejadian kebakaran permukiman Karet Tengsin Jakpus (28/12/2026)."""
    return [
        {
            "id": "BNPB-20261228-046",
            "source_name": "Detik News",
            "source_type": "RSS_DIRECT",
            "url": "https://news.detik.com/berita/d-1/damkar-pastikan-titik-api-karet-jakpus",
            "title": "Damkar Pastikan Sudah Tak Ada Titik Api di Lapak Terbakar di Karet Jakpus",
            "summary": "Petugas damkar berhasil padamkan kebakaran di Karet Tengsin, Jakarta Pusat setelah berjibaku beberapa jam.",
            "published_at": "2026-12-28T23:05:00+07:00",
        },
        {
            "id": "BNPB-20261228-047",
            "source_name": "Detik News",
            "source_type": "RSS_DIRECT",
            "url": "https://news.detik.com/berita/d-2/kebakaran-hebat-permukiman-karet-tengsin",
            "title": "Kebakaran Hebat Hanguskan Permukiman Padat di Karet Tengsin",
            "summary": "Kebakaran hebat melanda permukiman padat di Karet Tengsin, Jakarta Pusat pada Senin malam.",
            "published_at": "2026-12-28T22:26:00+07:00",
        },
        {
            "id": "BNPB-20261228-039",
            "source_name": "Okezone.com",
            "source_type": "RSS_PORTAL",
            "url": "https://megapolitan.okezone.com/read/2026/12/28/kebakaran-padam-100-rumah-karet-tengsin",
            "title": "Kebakaran Padam, 100 Rumah di Tiga RT Karet Tengsin Jakpus Ludes Dilahap Api",
            "summary": "Laporan kejadian dari Okezone.com (28/12/2026 21:16 WIB). Buka tautan sumber asli untuk membaca kronologi lengkap.",
            "published_at": "2026-12-28T21:16:00+07:00",
        },
        {
            "id": "BNPB-20261228-048",
            "source_name": "Detik News",
            "source_type": "RSS_DIRECT",
            "url": "https://news.detik.com/berita/d-4/awal-mula-kebakaran-karet-jakpus-lapak",
            "title": "Awal Mula Kebakaran di Karet Jakpus, Api Muncul dari Rumah Merembet ke Lapak",
            "summary": "Kebakaran rumah merembet ke lapak di Karet Tengsin, Jakarta Pusat berawal dari salah satu rumah warga.",
            "published_at": "2026-12-28T20:59:00+07:00",
        },
    ]


def _enrich_article_like_ingestion(art: dict, matcher) -> dict:
    title = art["title"]
    summary = art.get("summary", "")
    combined = f"{title} {summary}".strip()
    cat = KategoriBencanaRepo.match_from_text(combined, categories=SAMPLE_CATEGORIES, title=title)
    loc = ingestion_services._resolve_location(art, combined, matcher)
    pub_dt = datetime.datetime.fromisoformat(art["published_at"]).astimezone(WIB)
    id_parts = [p for p in ((loc or {}).get("id_wilayah") or "").split(".") if p]

    enriched = dict(art)
    enriched["_raw_text"] = combined
    enriched["_cat"] = cat
    enriched["_cat_id"] = cat["_id"] if cat else None
    enriched["_loc_match"] = loc
    enriched["_prov_code"] = id_parts[0] if len(id_parts) >= 1 else ""
    enriched["_kab_code"] = f"{id_parts[0]}.{id_parts[1]}" if len(id_parts) >= 2 else ""
    enriched["_prov_norm"] = ((loc or {}).get("provinsi") or "").strip().lower()
    enriched["_kab_norm"] = ((loc or {}).get("kab_kota") or "").strip().lower()
    enriched["_kec_norm"] = ((loc or {}).get("kecamatan") or "").strip().lower()
    enriched["_pub_dt"] = pub_dt
    enriched["_pub_ts"] = pub_dt.timestamp()
    return enriched


class LegacyTfidfSimilarityTests(unittest.TestCase):
    """Mempertahankan pengujian dasar TF-IDF murni pada kasus Banjir Dayeuhkolot vs Longsor Tarutung."""

    def test_dayeuhkolot_vs_tarutung_tfidf_matrix(self):
        articles = [
            {
                "id": 1,
                "source": "Detikcom",
                "title": "Banjir Rendam Puluhan Rumah di Dayeuhkolot Kabupaten Bandung Akibat Luapan Citarum",
                "summary": "Banjir setinggi 50 hingga 100 cm merendam pemukiman warga di Dayeuhkolot Bandung setelah Sungai Citarum meluap.",
            },
            {
                "id": 2,
                "source": "Kompas.com",
                "title": "Sungai Citarum Meluap, Ratusan Rumah di Dayeuhkolot Bandung Terendam Banjir",
                "summary": "Hujan deras menyebabkan Sungai Citarum meluap dan membanjiri kawasan Dayeuhkolot Kabupaten Bandung setinggi 1 meter.",
            },
            {
                "id": 3,
                "source": "Tribunnews",
                "title": "Tanah Longsor Terjang Jalur Utama di Tarutung Tapanuli Utara",
                "summary": "Material longsor menutupi badan jalan lintas Sumatera di Tarutung Tapanuli Utara sehingga arus lalu lintas lumpuh.",
            },
        ]

        corpus = [clean_text(f"{a['title']} {a['summary']}") for a in articles]
        sim_matrix = compute_tfidf_similarity_matrix(corpus)

        self.assertGreater(sim_matrix[0][1], 0.60)
        self.assertLess(sim_matrix[0][2], 0.10)

        clusters = DeduplicationEngine(threshold=0.60).cluster_articles(articles)
        self.assertEqual(len(clusters), 2)
        self.assertEqual(clusters[0]["total_sources"], 2)
        self.assertEqual(clusters[1]["total_sources"], 1)


class KategoriBencanaClassificationTests(unittest.TestCase):
    """Pengujian klasifikasi Kebakaran Pemukiman vs Karhutla agar tidak salah kategori."""

    def test_four_karet_tengsin_articles_all_classified_as_kebakaran_pemukiman(self):
        for art in _karet_tengsin_real_articles():
            combined = f"{art['title']} {art['summary']}"
            matched = KategoriBencanaRepo.match_from_text(
                combined,
                categories=SAMPLE_CATEGORIES,
                title=art["title"],
            )
            self.assertIsNotNone(matched, f"Gagal mengklasifikasikan: {art['title']}")
            self.assertEqual(
                matched["_id"],
                "kategori-kebakaran-pemukiman",
                f"Berita '{art['title']}' salah masuk ke {matched['nama_kategori']}",
            )

    def test_titik_api_urban_fire_never_misclassified_as_karhutla_even_without_non_alam_category(self):
        natural_only = [c for c in SAMPLE_CATEGORIES if c["kelompok_bencana"] != "NON_ALAM"]
        art = _karet_tengsin_real_articles()[0]
        matched = KategoriBencanaRepo.match_from_text(
            f"{art['title']} {art['summary']}",
            categories=natural_only,
            title=art["title"],
        )
        self.assertIsNone(matched)

    def test_real_karhutla_articles_remain_karhutla(self):
        karhutla_cases = [
            (
                "Titik Api di Lahan Gambut Riau Meluas Hingga Puluhan Hektare",
                "Manggala Agni dan BPBD Riau memadamkan titik api di lahan gambut Kecamatan Rupat.",
            ),
            (
                "Karhutla 172 Ha Lahan Gambut di Kalimantan Tengah Ancam Permukiman Warga",
                "Kabut asap akibat karhutla di lahan gambut membuat jarak pandang menurun drastis.",
            ),
            (
                "Petugas Damkar Padamkan Kebakaran Lahan Gambut di Ogan Ilir",
                "Tim gabungan damkar dan Manggala Agni berjibaku memadamkan api di lahan gambut.",
            ),
            (
                "Satelit Pantau 42 Titik Api di Wilayah Kalimantan Barat",
                "BMKG mendeteksi puluhan hotspot titik api sepanjang pagi ini.",
            ),
        ]
        for title, summary in karhutla_cases:
            matched = KategoriBencanaRepo.match_from_text(
                f"{title} {summary}",
                categories=SAMPLE_CATEGORIES,
                title=title,
            )
            self.assertIsNotNone(matched, f"Karhutla gagal terklasifikasi: {title}")
            self.assertEqual(
                matched["_id"],
                "kategori-karhutla",
                f"Karhutla '{title}' salah masuk ke {matched['nama_kategori']}",
            )

    def test_non_fire_damkar_and_permukiman_padat_not_misclassified_as_fire(self):
        title = "Banjir Rendam Permukiman Padat di Jakarta Timur, Damkar Evakuasi Warga"
        summary = "Petugas damkar mengevakuasi warga terdampak banjir setinggi 1 meter di permukiman padat."
        matched = KategoriBencanaRepo.match_from_text(
            f"{title} {summary}",
            categories=SAMPLE_CATEGORIES,
            title=title,
        )
        self.assertIsNotNone(matched)
        self.assertEqual(matched["_id"], "kategori-banjir")


class InBatchDeduplicationTests(unittest.TestCase):
    """Pengujian deduplikasi in-batch pada kejadian sama, lokasi berbeda, & gempa lintas sumber."""

    def setUp(self):
        self.matcher = get_kemendagri_matcher()
        self.engine = DeduplicationEngine(threshold=0.60, high_threshold=0.85)

    def test_four_karet_tengsin_articles_merge_into_single_cluster_with_four_sources(self):
        enriched = [_enrich_article_like_ingestion(a, self.matcher) for a in _karet_tengsin_real_articles()]
        for art in enriched:
            self.assertEqual(art["_cat_id"], "kategori-kebakaran-pemukiman")
            self.assertEqual(art["_kab_code"], "31.71")

        clusters = self.engine.cluster_articles(enriched)
        self.assertEqual(len(clusters), 1, f"Harusnya 1 klaster, dapat {len(clusters)}")
        self.assertEqual(clusters[0]["total_sources"], 4)
        self.assertTrue(clusters[0]["is_duplicated"])

    def test_multi_article_chain_clustering_a_b_c_d_does_not_split(self):
        """Rantai A ('Lapak Jakpus') -> D ('Karet Jakpus... Lapak') -> B ('Karet Tengsin') -> C ('Tengsin Jakpus')."""
        base_ts = datetime.datetime(2026, 12, 28, 21, 0, tzinfo=WIB).timestamp()
        chain_articles = [
            {
                "title": "Damkar Pastikan Sudah Tak Ada Titik Api di Lapak Terbakar di Jakpus",
                "summary": "Petugas damkar memadamkan lapak terbakar di Jakarta Pusat.",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "31.71",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta pusat",
                "_pub_ts": base_ts + 7200,
            },
            {
                "title": "Kebakaran Hebat Hanguskan Permukiman Padat di Karet Tengsin",
                "summary": "Kebakaran hebat melanda permukiman padat di Karet Tengsin, Jakarta Pusat.",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "31.71",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta pusat",
                "_pub_ts": base_ts + 5000,
            },
            {
                "title": "Kebakaran Padam, 100 Rumah di Tiga RT Tengsin Jakpus Ludes Dilahap Api",
                "summary": "Laporan kejadian dari Okezone.com (28/12/2026 21:16 WIB).",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "31.71",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta pusat",
                "_pub_ts": base_ts + 1000,
            },
            {
                "title": "Awal Mula Kebakaran di Karet Jakpus, Api Muncul dari Rumah Merembet ke Lapak",
                "summary": "Api merembet ke lapak di kawasan Karet, Jakarta Pusat.",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "31.71",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta pusat",
                "_pub_ts": base_ts,
            },
        ]
        clusters = self.engine.cluster_articles(chain_articles)
        self.assertEqual(len(clusters), 1)
        self.assertEqual(clusters[0]["total_sources"], 4)

    def test_different_fires_in_same_city_karet_tengsin_vs_kemayoran_do_not_merge(self):
        karet_arts = [_enrich_article_like_ingestion(a, self.matcher) for a in _karet_tengsin_real_articles()]
        kemayoran_arts = [
            _enrich_article_like_ingestion(
                {
                    "id": "KEM-1",
                    "source_name": "Kompas.com",
                    "source_type": "RSS_DIRECT",
                    "url": "https://megapolitan.kompas.com/kemayoran-gudang",
                    "title": "Kebakaran Hanguskan Gudang di Kemayoran Jakarta Pusat",
                    "summary": "Petugas damkar memadamkan kebakaran gudang di Kemayoran, Jakarta Pusat.",
                    "published_at": "2026-12-28T22:10:00+07:00",
                },
                self.matcher,
            ),
            _enrich_article_like_ingestion(
                {
                    "id": "KEM-2",
                    "source_name": "CNN Indonesia",
                    "source_type": "RSS_DIRECT",
                    "url": "https://www.cnnindonesia.com/kemayoran-rumah",
                    "title": "Kebakaran Hebat Melanda Rumah Warga di Kemayoran Jakarta Pusat",
                    "summary": "Api hanguskan sejumlah bangunan di kawasan Kemayoran, Jakarta Pusat.",
                    "published_at": "2026-12-28T22:40:00+07:00",
                },
                self.matcher,
            ),
        ]

        clusters = self.engine.cluster_articles(karet_arts + kemayoran_arts)
        self.assertEqual(len(clusters), 2, "Karet Tengsin dan Kemayoran di Jakpus tidak boleh tergabung")
        sizes = sorted(c["total_sources"] for c in clusters)
        self.assertEqual(sizes, [2, 4])

    def test_different_floods_in_same_city_without_local_overlap_do_not_merge(self):
        base_ts = datetime.datetime(2026, 12, 28, 10, 0, tzinfo=WIB).timestamp()
        articles = [
            {
                "title": "Banjir Rendam Permukiman Warga di Kampung Melayu Jakarta Timur",
                "summary": "Hujan deras menyebabkan banjir setinggi 1 meter di Kampung Melayu, Jakarta Timur.",
                "_cat_id": "kategori-banjir",
                "_prov_code": "31",
                "_kab_code": "31.75",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta timur",
                "_pub_ts": base_ts,
            },
            {
                "title": "Banjir Rendam Permukiman Warga di Cawang Jakarta Timur",
                "summary": "Hujan deras menyebabkan banjir setinggi 1 meter di Cawang, Jakarta Timur.",
                "_cat_id": "kategori-banjir",
                "_prov_code": "31",
                "_kab_code": "31.75",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta timur",
                "_pub_ts": base_ts + 1800,
            },
        ]
        clusters = self.engine.cluster_articles(articles)
        self.assertEqual(len(clusters), 2)

    def test_floods_in_different_cities_and_provinces_do_not_merge(self):
        base_ts = datetime.datetime(2026, 12, 28, 11, 0, tzinfo=WIB).timestamp()
        articles = [
            {
                "title": "Banjir Rendam Ratusan Rumah Warga di Kabupaten Bekasi Jawa Barat",
                "summary": "Banjir akibat hujan deras merendam rumah warga di Kabupaten Bekasi, Jawa Barat.",
                "_cat_id": "kategori-banjir",
                "_prov_code": "32",
                "_kab_code": "32.16",
                "_prov_norm": "jawa barat",
                "_kab_norm": "kabupaten bekasi",
                "_pub_ts": base_ts,
            },
            {
                "title": "Banjir Rendam Ratusan Rumah Warga di Kabupaten Karawang Jawa Barat",
                "summary": "Banjir akibat hujan deras merendam rumah warga di Kabupaten Karawang, Jawa Barat.",
                "_cat_id": "kategori-banjir",
                "_prov_code": "32",
                "_kab_code": "32.15",
                "_prov_norm": "jawa barat",
                "_kab_norm": "kabupaten karawang",
                "_pub_ts": base_ts + 600,
            },
            {
                "title": "Banjir Rendam Ratusan Rumah Warga di Kabupaten Demak Jawa Tengah",
                "summary": "Banjir akibat hujan deras merendam rumah warga di Kabupaten Demak, Jawa Tengah.",
                "_cat_id": "kategori-banjir",
                "_prov_code": "33",
                "_kab_code": "33.21",
                "_prov_norm": "jawa tengah",
                "_kab_norm": "kabupaten demak",
                "_pub_ts": base_ts + 900,
            },
        ]
        clusters = self.engine.cluster_articles(articles)
        self.assertEqual(len(clusters), 3)

    def test_earthquake_bmkg_usgs_and_media_deduplication(self):
        base_ts = datetime.datetime(2026, 12, 28, 14, 0, tzinfo=WIB).timestamp()
        articles = [
            {
                "title": "Gempa Bumi M 5.4 Guncang Minahasa Sulawesi Utara",
                "summary": "BMKG mencatat gempa M 5.4 kedalaman 10 km tidak berpotensi tsunami.",
                "event_type": "SEISMIC",
                "lat": 0.55,
                "lon": 124.02,
                "magnitude": 5.4,
                "_cat_id": "kategori-gempa-bumi",
                "_prov_code": "71",
                "_pub_ts": base_ts,
            },
            {
                "title": "M 5.5 - Sulawesi Utara, Indonesia",
                "summary": "USGS gempa bumi M 5.5 kedalaman 12 km.",
                "event_type": "SEISMIC",
                "lat": 0.61,
                "lon": 124.10,
                "magnitude": 5.5,
                "_cat_id": "kategori-gempa-bumi",
                "_prov_code": "71",
                "_pub_ts": base_ts + 120,
            },
            {
                "title": "Gempa Magnitudo 5,4 Guncang Sulawesi Utara, Warga Sempat Panik",
                "summary": "Getaran gempa M 5,4 dirasakan warga di Sulawesi Utara pada Senin siang.",
                "event_type": "NEWS",
                "magnitude": 5.4,
                "_cat_id": "kategori-gempa-bumi",
                "_prov_code": "71",
                "_kab_code": "71.02",
                "_kab_norm": "kabupaten minahasa",
                "_pub_ts": base_ts + 1800,
            },
            {
                "title": "Gempa Bumi M 5.2 Guncang Jayapura Papua",
                "summary": "BMKG melaporkan gempa M 5.2 di Papua tidak berpotensi tsunami.",
                "event_type": "SEISMIC",
                "lat": -2.53,
                "lon": 140.71,
                "magnitude": 5.2,
                "_cat_id": "kategori-gempa-bumi",
                "_prov_code": "91",
                "_pub_ts": base_ts + 300,
            },
        ]
        clusters = self.engine.cluster_articles(articles)
        self.assertEqual(len(clusters), 2)
        sizes = sorted(c["total_sources"] for c in clusters)
        self.assertEqual(sizes, [1, 3])

    def test_province_level_and_kab_level_karet_tengsin_still_merge(self):
        base_ts = datetime.datetime(2026, 12, 28, 22, 0, tzinfo=WIB).timestamp()
        articles = [
            {
                "title": "Kebakaran Hebat Hanguskan Permukiman Padat di Karet Tengsin Jakarta",
                "summary": "Kebakaran melanda kawasan Karet Tengsin, DKI Jakarta malam ini.",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "",
                "_pub_ts": base_ts,
            },
            {
                "title": "Damkar Pastikan Sudah Tak Ada Titik Api di Lapak Terbakar di Karet Jakpus",
                "summary": "Petugas damkar berhasil padamkan kebakaran di Karet Tengsin, Jakarta Pusat.",
                "_cat_id": "kategori-kebakaran-pemukiman",
                "_prov_code": "31",
                "_kab_code": "31.71",
                "_prov_norm": "dki jakarta",
                "_kab_norm": "kota jakarta pusat",
                "_pub_ts": base_ts + 1800,
            },
        ]
        clusters = self.engine.cluster_articles(articles)
        self.assertEqual(len(clusters), 1)
        self.assertEqual(clusters[0]["total_sources"], 2)

    def test_distinctive_tokens_strip_boilerplate_and_city_aliases(self):
        tokens = extract_distinctive_tokens(
            "Kebakaran Padam, 100 Rumah di Tiga RT Karet Tengsin Jakpus Ludes Dilahap Api "
            "Laporan kejadian dari Okezone.com (28/12/2026 21:16 WIB). "
            "Buka tautan sumber asli untuk membaca kronologi lengkap.",
            exclude_locations=("DKI JAKARTA", "KOTA JAKARTA PUSAT"),
        )
        self.assertEqual(tokens, {"karet", "tengsin"})


class CrossSyncIngestionDeduplicationTests(unittest.TestCase):
    """Pengujian deduplikasi lintas sync di apps/ingestion/services.py."""

    def setUp(self):
        self.matcher = get_kemendagri_matcher()

    def test_cross_sync_matches_using_full_berita_list_aliases_and_rejects_kemayoran(self):
        # Kejadian existing di Sanity: lead hanya menyebut "Karet Jakpus", namun rujukan ke-2 menyebut "Tengsin"
        ev_time = datetime.datetime(2026, 12, 28, 20, 59, tzinfo=WIB)
        existing_events = [
            {
                "_id": "kejadian-karet-1",
                "siklus": {"_id": "siklus-20261228"},
                "kategori": {"_id": "kategori-kebakaran-pemukiman", "nama_kategori": "Kebakaran Pemukiman"},
                "wilayah": {
                    "_id": "wilayah-31-71",
                    "id_wilayah": "31.71",
                    "level": "KAB_KOTA",
                    "nama_wilayah": "KOTA JAKARTA PUSAT",
                },
                "provinsi_nama": "DKI JAKARTA",
                "kab_kota_text": "KOTA JAKARTA PUSAT",
                "kecamatan_text": "",
                "waktu_kejadian_riil": ev_time.isoformat(),
                "waktu_riil_dt": ev_time,
                "lead_article": {
                    "judul": "Awal Mula Kebakaran di Karet Jakpus, Api Muncul dari Rumah Merembet ke Lapak",
                    "isi_ringkas": "Api muncul dari rumah warga di Jakarta Pusat.",
                },
                "berita_list": [
                    {
                        "judul": "Awal Mula Kebakaran di Karet Jakpus, Api Muncul dari Rumah Merembet ke Lapak",
                        "isi_ringkas": "Api muncul dari rumah warga di Jakarta Pusat.",
                    },
                    {
                        "judul": "Kebakaran Hebat Hanguskan Permukiman Padat di Tengsin",
                        "isi_ringkas": "Kebakaran hebat melanda permukiman padat di Jakarta Pusat.",
                    },
                ],
            }
        ]

        # Klaster baru menyebut "Tengsin Jakpus" (match lewat judul rujukan berita_list!)
        follow_up = _enrich_article_like_ingestion(
            {
                "source_name": "Okezone.com",
                "source_type": "RSS_PORTAL",
                "url": "https://okezone.com/tengsin-follow-up",
                "title": "Kebakaran Padam, 100 Rumah di Tiga RT Tengsin Jakpus Ludes Dilahap Api",
                "summary": "Laporan kejadian dari Okezone.com (28/12/2026 21:16 WIB).",
                "published_at": "2026-12-28T21:16:00+07:00",
            },
            self.matcher,
        )
        matched, score = ingestion_services._find_matching_existing_event(
            {"lead_article": follow_up, "all_articles": [follow_up]},
            existing_events,
            wilayah_id="wilayah-31-71",
            threshold_1=0.80,
            threshold_2=0.60,
        )
        self.assertIsNotNone(matched)
        self.assertEqual(matched["_id"], "kejadian-karet-1")
        self.assertGreaterEqual(score, 0.70)

        # Klaster kebakaran Kemayoran di kota & jam sama TIDAK boleh cocok ke kejadian Karet Tengsin
        kemayoran = _enrich_article_like_ingestion(
            {
                "source_name": "Kompas.com",
                "source_type": "RSS_DIRECT",
                "url": "https://kompas.com/kemayoran-fire",
                "title": "Kebakaran Hanguskan Gudang di Kemayoran Jakarta Pusat",
                "summary": "Petugas damkar memadamkan kebakaran gudang di Kemayoran, Jakarta Pusat.",
                "published_at": "2026-12-28T22:15:00+07:00",
            },
            self.matcher,
        )
        matched_kem, _ = ingestion_services._find_matching_existing_event(
            {"lead_article": kemayoran, "all_articles": [kemayoran]},
            existing_events,
            wilayah_id="wilayah-31-71",
            threshold_1=0.80,
            threshold_2=0.60,
        )
        self.assertIsNone(matched_kem)

        # Kejadian yang terpaut > 36 jam dengan redaksi berbeda tidak digabung via aturan subloc
        late_event = _enrich_article_like_ingestion(
            {
                "source_name": "Detik News",
                "source_type": "RSS_DIRECT",
                "url": "https://news.detik.com/karet-tengsin-48h-later",
                "title": "Kebakaran Kembali Landa Lapak di Karet Tengsin Jakpus",
                "summary": "Insiden kebakaran baru kembali terjadi dua hari kemudian di Jakarta Pusat.",
                "published_at": "2026-12-30T22:00:00+07:00",
            },
            self.matcher,
        )
        matched_late, _ = ingestion_services._find_matching_existing_event(
            {"lead_article": late_event, "all_articles": [late_event]},
            existing_events,
            wilayah_id="wilayah-31-71",
            threshold_1=0.80,
            threshold_2=0.60,
        )
        self.assertIsNone(matched_late)

    def test_run_live_ingestion_merges_all_cluster_articles_into_existing_event_across_syncs(self):
        """
        Simulasi 2 kali sync:
        - Sync 1: Berita #1 (Karet Jakpus) masuk -> 1 kejadian baru (1 berita).
        - Sync 2: Berita #2, #3, #4 (Karet Tengsin) + 1 berita Kemayoran masuk ->
          semua 3 berita Karet Tengsin menempel ke kejadian Sync 1 (bukan hanya lead),
          dan Kemayoran menjadi 1 kejadian terpisah!
        """
        fixed_now = datetime.datetime(2026, 12, 28, 23, 30, tzinfo=WIB)
        cycle = {
            "_id": "siklus-20261228",
            "kode_siklus": "SIKLUS-20261228",
            "waktu_buka": "2026-12-28T07:00:00+07:00",
            "waktu_tutup": "2026-12-29T07:00:00+07:00",
            "waktu_tutup_dt": datetime.datetime(2026, 12, 29, 7, 0, tzinfo=WIB),
            "is_locked": False,
        }

        stored_events: dict[str, dict] = {}
        stored_berita: list[dict] = []
        seq_counter = {"n": 0}

        def fake_create_event(**kwargs):
            seq_counter["n"] += 1
            ev_id = f"ev-{seq_counter['n']}"
            cat = next(c for c in SAMPLE_CATEGORIES if c["_id"] == kwargs["kategori_id"])
            ev_doc = {
                "_id": ev_id,
                "kode_kejadian": kwargs["kode_kejadian"],
                "siklus": {"_id": kwargs["siklus_id"]},
                "kategori": cat,
                "wilayah": {
                    "_id": kwargs["wilayah_id"],
                    "id_wilayah": "31.71",
                    "level": "KAB_KOTA",
                    "nama_wilayah": "KOTA JAKARTA PUSAT",
                },
                "provinsi_nama": "DKI JAKARTA",
                "kab_kota_text": kwargs.get("kab_kota_text") or "",
                "kecamatan_text": kwargs.get("kecamatan_text") or "",
                "waktu_kejadian_riil": kwargs["waktu_kejadian_riil"],
                "waktu_riil_dt": datetime.datetime.fromisoformat(kwargs["waktu_kejadian_riil"]),
                "berita_list": [],
                "lead_article": None,
            }
            stored_events[ev_id] = ev_doc
            return ev_doc

        def fake_create_berita(**kwargs):
            b = {
                "kejadian_id": kwargs["kejadian_id"],
                "judul": kwargs["judul"],
                "url_artikel": kwargs["url_artikel"],
                "nama_portal": kwargs["nama_portal"],
                "isi_ringkas": kwargs["isi_ringkas"],
                "waktu_terbit": kwargs["waktu_terbit"],
                "similarity_score": kwargs["similarity_score"],
                "is_master_source": kwargs["is_master_source"],
            }
            stored_berita.append(b)
            ev = stored_events[kwargs["kejadian_id"]]
            ev["berita_list"].append(b)
            if ev["lead_article"] is None or kwargs["is_master_source"]:
                ev["lead_article"] = b
            return b

        def fake_list_events(*args, **kwargs):
            # Kembalikan salinan baru layaknya hasil query HTTP Sanity CMS
            return [
                {
                    **ev,
                    "berita_list": [dict(b) for b in ev["berita_list"]],
                    "lead_article": dict(ev["lead_article"]) if ev["lead_article"] else None,
                }
                for ev in stored_events.values()
            ]

        real_four = _karet_tengsin_real_articles()
        kemayoran_art = {
            "source_name": "Kompas.com",
            "source_type": "RSS_DIRECT",
            "url": "https://megapolitan.kompas.com/kemayoran-gudang-2812",
            "title": "Kebakaran Hanguskan Gudang di Kemayoran Jakarta Pusat",
            "summary": "Petugas damkar memadamkan kebakaran gudang di Kemayoran, Jakarta Pusat.",
            "published_at": "2026-12-28T22:15:00+07:00",
        }

        class _StubAdapter:
            def __init__(self, items):
                self._items = items

            def fetch_latest(self):
                return list(self._items)

        def run_sync(batch_items):
            with (
                patch.object(ingestion_services, "now_wib", return_value=fixed_now),
                patch.object(ingestion_services, "_record_sync_metadata"),
                patch.object(ingestion_services.SiklusLaporanRepo, "get_or_create_current_cycle", return_value=cycle),
                patch.object(ingestion_services.PengaturanRepo, "get_by_key", side_effect=lambda k, d="": d),
                patch.object(ingestion_services.KategoriBencanaRepo, "list_all", return_value=SAMPLE_CATEGORIES),
                patch.object(ingestion_services.MasterWilayahRepo, "list_all", return_value=[{"_id": "wilayah-31-71"}]),
                patch.object(ingestion_services.KejadianBencanaRepo, "list_recent_events", side_effect=fake_list_events),
                patch.object(ingestion_services.KejadianBencanaRepo, "list_by_cycle", side_effect=fake_list_events),
                patch.object(
                    ingestion_services.KejadianBencanaRepo,
                    "next_kode_kejadian",
                    side_effect=lambda *a, **kw: f"BNPB-20261228-{seq_counter['n'] + 1:03d}",
                ),
                patch.object(ingestion_services.KejadianBencanaRepo, "create_event", side_effect=fake_create_event),
                patch.object(ingestion_services.BeritaBencanaRepo, "create", side_effect=fake_create_berita),
                patch.object(ingestion_services, "GoogleNewsAdapter", return_value=_StubAdapter(batch_items)),
                patch.object(ingestion_services, "NationalMediaRSSAdapter", return_value=_StubAdapter([])),
                patch.object(ingestion_services, "BMKGAdapter", return_value=_StubAdapter([])),
                patch.object(ingestion_services, "USGSAdapter", return_value=_StubAdapter([])),
            ):
                return ingestion_services.run_live_ingestion_to_sanity(max_new_events=10)

        # Sync 1: hanya berita #1 (Damkar... Titik Api di Lapak Terbakar di Karet Jakpus)
        res1 = run_sync([real_four[0]])
        self.assertEqual(res1["status"], "success")
        self.assertEqual(res1["added_events"], 1)
        self.assertEqual(res1["merged_articles"], 0)
        self.assertEqual(len(stored_events), 1)
        self.assertEqual(stored_events["ev-1"]["kategori"]["_id"], "kategori-kebakaran-pemukiman")

        # Sync 2: berita #2 & #3 (Karet Tengsin, tanpa #1) + 1 berita kebakaran Kemayoran
        # Memastikan _find_matching_existing_event menggabungkan seluruh klaster [#2, #3] ke ev-1!
        res2 = run_sync([real_four[1], real_four[2], kemayoran_art])
        self.assertEqual(res2["status"], "success")
        self.assertEqual(res2["added_events"], 1)  # Hanya Kemayoran yang jadi kejadian baru
        self.assertEqual(res2["merged_articles"], 2)  # #2 dan #3 digabung ke ev-1
        self.assertEqual(len(stored_events), 2)
        self.assertEqual(len(stored_events["ev-1"]["berita_list"]), 3)
        self.assertEqual(len(stored_events["ev-2"]["berita_list"]), 1)

        # Sync 3: berita #1 (masih ada di RSS) + berita #4 (baru) dalam klaster yang sama
        # Memastikan berita #4 tetap tertempel ke ev-1 dan tidak ikut terlewati saat #1 di-skip!
        res3 = run_sync([real_four[0], real_four[3]])
        self.assertEqual(res3["status"], "success")
        self.assertEqual(res3["added_events"], 0)
        self.assertEqual(res3["merged_articles"], 1)
        self.assertEqual(len(stored_events), 2)
        self.assertEqual(len(stored_events["ev-1"]["berita_list"]), 4)
        ev1_stored_berita = [b for b in stored_berita if b["kejadian_id"] == "ev-1"]
        self.assertEqual(len(ev1_stored_berita), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
