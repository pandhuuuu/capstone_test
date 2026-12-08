# apps/ingestion/live_sync.py
import re
from django.utils import timezone
from apps.disasters.models import (
    WIB,
    MasterWilayah,
    SiklusLaporan,
    KejadianBencana,
    BeritaBencana,
    LogAuditVerifikasi,
    default_dampak_korban,
    default_dampak_kerusakan,
)
from apps.ingestion.adapters import (
    GoogleNewsAdapter,
    BMKGAdapter,
    NationalMediaRSSAdapter,
    USGSAdapter,
)
from apps.analytics.deduplication import DeduplicationEngine
from apps.analytics.kemendagri_matcher import KemendagriMatcher
from apps.analytics.issue_tagger import detect_aid_issue


def infer_disaster_type(title_and_text: str) -> str:
    text = title_and_text.lower()
    if any(k in text for k in ["gempa", "seismik", "magnitudo"]):
        return "Gempa Bumi / Tsunami" if "tsunami" in text else "Gempa Bumi"
    if any(k in text for k in ["gunung api", "erupsi", "lahar", "awan panas"]):
        return "Erupsi Gunung Api"
    if any(k in text for k in ["banjir bandang", "banjir", "terendam", "genangan"]):
        return "Banjir"
    if any(k in text for k in ["longsor", "tanah longsor"]):
        return "Tanah Longsor"
    if any(k in text for k in ["karhutla", "kebakaran hutan", "kebakaran lahan"]):
        return "Karhutla"
    if any(k in text for k in ["puting beliung", "angin kencang", "hujan es", "cuaca ekstrem", "badai"]):
        return "Cuaca Ekstrem"
    if any(k in text for k in ["kekeringan", "krisis air"]):
        return "Kekeringan"
    return "Bencana Alam Lainnya"


def run_live_ingestion_pipeline():
    """
    Menjalankan alur penarikan data nyata (Multi-source Live Ingestion)
    ke dalam database Django untuk ditampilkan di dasbor meja piket Pusdalops BNPB.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    cycle_code = current_cycle.kode_siklus.replace("SIKLUS-", "")

    # 1. Panggil seluruh adapter multi-sumber
    gn_adapter = GoogleNewsAdapter(limit_per_cluster=25)
    nat_adapter = NationalMediaRSSAdapter()
    bmkg_adapter = BMKGAdapter()
    usgs_adapter = USGSAdapter()

    raw_articles = []
    
    # Ambil data seismik BMKG
    bmkg_data = bmkg_adapter.fetch_latest()
    raw_articles.extend(bmkg_data)

    # Ambil data seismik USGS
    usgs_data = usgs_adapter.fetch_latest()
    raw_articles.extend(usgs_data)

    # Ambil portal media daring langsung (Antara, Detik, CNN, Tempo, Sindonews)
    nat_data = nat_adapter.fetch_latest()
    raw_articles.extend(nat_data)

    # Ambil agregator Google News multi-cluster dengan URL yang sudah didecode langsung
    news_data = gn_adapter.fetch_latest()
    raw_articles.extend(news_data)

    if not raw_articles:
        return {"status": "success", "message": "Nihil data baru dari sumber eksternal.", "new_count": 0}

    # 2. Deduplikasi & Klastering Berita Kembar
    dedup = DeduplicationEngine(threshold=0.50)
    clusters = dedup.cluster_articles(raw_articles)

    # 3. Pencocokan Wilayah Kemendagri & Tagger Isu
    matcher = KemendagriMatcher()
    created_events = 0

    for cluster in clusters:
        lead = cluster["lead_article"]
        lead_url = lead.get("url", "").strip()
        lead_title = lead.get("title", "").strip()
        corpus = f"{lead_title} {lead.get('summary', '')}"

        # Periksa apakah berita utama ini sudah pernah masuk ke siklus ini
        if BeritaBencana.objects.filter(kejadian__siklus=current_cycle, url_artikel=lead_url).exists():
            continue

        kode_kejadian = KejadianBencana.generate_next_code(current_cycle)
        jenis_bencana = infer_disaster_type(corpus)

        # Cari wilayah Kemendagri yang cocok
        geo = matcher.match_hierarchy_from_text(corpus)
        wilayah_obj = None
        if geo and geo.get("id_wilayah"):
            wilayah_obj = MasterWilayah.objects.filter(id_wilayah=geo["id_wilayah"]).first()

        issue = detect_aid_issue(corpus)
        is_isu_bantuan = issue.get("is_issue", False)

        waktu_str = lead.get("published_at") or timezone.now().astimezone(WIB).strftime("%d/%m/%Y %H:%M WIB")

        kejadian = KejadianBencana.objects.create(
            kode_kejadian=kode_kejadian,
            siklus=current_cycle,
            jenis_bencana=jenis_bencana,
            wilayah=wilayah_obj,
            waktu_kejadian_riil=timezone.now(),
            waktu_kejadian_text=waktu_str,
            dampak_korban=default_dampak_korban(),
            dampak_kerusakan=default_dampak_kerusakan(),
            upaya="• TRC BPBD setempat melakukan peninjauan lapangan dan pendataan korban/kerusakan.",
            kondisi_mutakhir="• Terpantau melalui sistem intelijen kebencanaan terpadu Pusdalops BNPB.",
            status_verifikasi="PENDING",
            is_isu_bantuan=is_isu_bantuan,
            is_manual_entry=False
        )

        # Buat Lead Berita
        BeritaBencana.objects.create(
            kejadian=kejadian,
            judul=lead_title,
            url_artikel=lead_url,
            nama_portal=lead.get("source_name", "Portal Berita"),
            isi_ringkas=lead.get("summary", "")[:1000],
            waktu_terbit=timezone.now(),
            similarity_score=1.0,
            is_master_source=True
        )

        # Buat Berita Sekunder dalam klaster (jika ada)
        for extra in cluster["all_articles"][1:]:
            extra_url = extra.get("url", "").strip()
            if extra_url and extra_url != lead_url:
                BeritaBencana.objects.create(
                    kejadian=kejadian,
                    judul=extra.get("title", ""),
                    url_artikel=extra_url,
                    nama_portal=extra.get("source_name", "Portal Berita"),
                    isi_ringkas=extra.get("summary", "")[:1000],
                    waktu_terbit=timezone.now(),
                    similarity_score=0.85,
                    is_master_source=False
                )

        # Catat Log Audit Ingestion
        LogAuditVerifikasi.record(
            kejadian=kejadian,
            siklus=current_cycle,
            id_user="Sistem Otomasi Ingestion",
            shift="Pusdalops 24 Jam",
            status_sebelum="FEED_INGESTION",
            status_sesudah="PENDING",
            kontak_bpbd_dihubungi=lead.get("source_name", "Agregator Terpadu"),
            catatan=f"Penarikan otomatis dari {lead.get('source_name')} dengan rujukan {len(cluster['all_articles'])} portal."
        )

        created_events += 1

    return {
        "status": "success",
        "message": f"Berhasil menarik dan memutakhirkan {created_events} kejadian bencana baru ke dasbor!",
        "new_count": created_events
    }

