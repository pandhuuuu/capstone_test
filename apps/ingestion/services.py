"""
Layanan scraping berita bencana & BMKG yang menulis langsung ke Sanity CMS
dengan deduplikasi 2 lapis (TF-IDF Cosine Similarity) dan klasifikasi kategori otomatis.
"""
import html
import re
from typing import Any

from apps.analytics.deduplication import DeduplicationEngine, pairwise_similarity
from apps.analytics.issue_tagger import detect_aid_issue
from apps.analytics.kemendagri_matcher import KemendagriMatcher
from apps.ingestion.adapters import BMKGAdapter, GoogleNewsAdapter
from apps.sanity_client.client import make_id
from apps.sanity_client.repositories import (
    BeritaBencanaRepo,
    KategoriBencanaRepo,
    KejadianBencanaRepo,
    MasterWilayahRepo,
    PengaturanRepo,
    SiklusLaporanRepo,
    now_wib,
)


def _strip_html(text: str) -> str:
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def run_live_ingestion_to_sanity(max_new_events: int = 8) -> dict[str, Any]:
    """
    Menarik data terkini dari BMKG Open Data & RSS Google News,
    menjalankan deduplikasi terhadap kejadian di siklus aktif Sanity,
    mencocokkan wilayah Kemendagri + kategori bencana, lalu menyimpan ke Sanity CMS.
    """
    cycle = SiklusLaporanRepo.get_or_create_current_cycle()
    if cycle.get("is_locked"):
        return {
            "status": "locked",
            "added_events": 0,
            "merged_articles": 0,
            "fetched_raw": 0,
            "message": f"Siklus {cycle['kode_siklus']} sedang terkunci (Read-Only).",
        }

    # Baca threshold deduplikasi dari Pengaturan Sistem di Sanity
    try:
        threshold_1 = float(PengaturanRepo.get_by_key("threshold_dedup_lapis_1", "0.80"))
    except ValueError:
        threshold_1 = 0.80
    try:
        threshold_2 = float(PengaturanRepo.get_by_key("threshold_dedup_lapis_2", "0.60"))
    except ValueError:
        threshold_2 = 0.60

    raw_articles: list[dict[str, Any]] = []
    errors: list[str] = []

    try:
        raw_articles.extend(BMKGAdapter().fetch_latest())
    except Exception as exc:
        errors.append(f"BMKG: {exc}")

    try:
        raw_articles.extend(GoogleNewsAdapter().fetch_latest()[:15])
    except Exception as exc:
        errors.append(f"Google News: {exc}")

    if not raw_articles:
        return {
            "status": "empty",
            "added_events": 0,
            "merged_articles": 0,
            "fetched_raw": 0,
            "errors": errors,
            "message": "Tidak ada artikel baru yang berhasil ditarik dari sumber eksternal.",
        }

    # Deduplikasi antar artikel baru yang baru ditarik
    clusters = DeduplicationEngine(threshold=threshold_2).cluster_articles(raw_articles)
    existing_events = KejadianBencanaRepo.list_by_cycle(cycle["_id"])
    categories = KategoriBencanaRepo.list_all()
    wilayah_all = MasterWilayahRepo.list_all()
    default_wilayah_id = wilayah_all[0]["_id"] if wilayah_all else make_id("wilayah", "31.74.05")
    wilayah_id_set = {w["_id"] for w in wilayah_all}

    matcher = KemendagriMatcher()
    existing_urls = {
        (b.get("url_artikel") or "").strip().lower()
        for ev in existing_events
        for b in (ev.get("berita_list") or [])
    }

    added_events = 0
    merged_articles = 0
    now = now_wib()

    for cluster in clusters:
        if added_events >= max_new_events:
            break

        lead = cluster["lead_article"]
        lead_url = (lead.get("url") or "").strip()
        lead_title = (lead.get("title") or "").strip()
        lead_summary = _strip_html(lead.get("summary") or lead_title)[:500]
        lead_portal = (lead.get("source_name") or "Media Online").strip()

        if not lead_title or lead_url.lower() in existing_urls:
            continue

        combined_text = f"{lead_title} {lead_summary}"

        # Cocokkan kategori bencana
        matched_cat = KategoriBencanaRepo.match_from_text(combined_text, categories=categories)
        if not matched_cat:
            continue

        # Cocokkan wilayah Kemendagri
        loc_match = matcher.match_hierarchy_from_text(combined_text)
        wilayah_id = default_wilayah_id
        if loc_match and loc_match.get("id_wilayah"):
            candidate_id = make_id("wilayah", loc_match["id_wilayah"])
            if candidate_id in wilayah_id_set:
                wilayah_id = candidate_id

        # Cek duplikasi terhadap kejadian yang sudah ada di siklus aktif (2 lapis)
        matched_existing = None
        best_score = 0.0
        for ev in existing_events:
            ev_lead = ev.get("lead_article") or {}
            ev_text = f"{ev_lead.get('judul', '')} {ev_lead.get('isi_ringkas', '')}"
            score = pairwise_similarity(combined_text, ev_text)
            same_cat = (ev.get("kategori") or {}).get("_id") == matched_cat["_id"]
            same_loc = (ev.get("wilayah") or {}).get("_id") == wilayah_id
            if score >= threshold_1 or (score >= threshold_2 and same_cat and same_loc):
                if score > best_score:
                    best_score = score
                    matched_existing = ev

        if matched_existing:
            BeritaBencanaRepo.create(
                kejadian_id=matched_existing["_id"],
                judul=lead_title,
                url_artikel=lead_url or "https://www.bnpb.go.id",
                nama_portal=lead_portal,
                isi_ringkas=lead_summary,
                waktu_terbit=now.isoformat(),
                similarity_score=round(best_score, 4),
                is_master_source=False,
            )
            existing_urls.add(lead_url.lower())
            merged_articles += 1
            continue

        # Buat kejadian bencana baru di Sanity (status awal PENDING)
        kode_kejadian = KejadianBencanaRepo.next_kode_kejadian(cycle["kode_siklus"])
        aid_info = detect_aid_issue(combined_text)
        is_isu_bantuan = bool(aid_info.get("is_aid_issue")) if isinstance(aid_info, dict) else bool(aid_info)

        ev_doc = KejadianBencanaRepo.create_event(
            kode_kejadian=kode_kejadian,
            siklus_id=cycle["_id"],
            wilayah_id=wilayah_id,
            kategori_id=matched_cat["_id"],
            waktu_kejadian_riil=now.isoformat(),
            waktu_kejadian_text=now.strftime("%d/%m/%Y %H:%M WIB"),
            upaya="Menunggu konfirmasi dan penanganan awal BPBD setempat.",
            kondisi_mutakhir="Hasil penarikan otomatis sumber terbuka; menunggu verifikasi meja piket.",
            status_verifikasi="PENDING",
            is_manual_entry=False,
            is_isu_bantuan=is_isu_bantuan,
        )

        # Simpan lead article & artikel susulan dalam klaster
        for idx, art in enumerate(cluster["all_articles"]):
            art_url = (art.get("url") or "https://www.bnpb.go.id").strip()
            BeritaBencanaRepo.create(
                kejadian_id=ev_doc["_id"],
                judul=(art.get("title") or lead_title).strip(),
                url_artikel=art_url,
                nama_portal=(art.get("source_name") or lead_portal).strip(),
                isi_ringkas=_strip_html(art.get("summary") or art.get("title") or "")[:500],
                waktu_terbit=now.isoformat(),
                similarity_score=1.0 if idx == 0 else float(art.get("similarity_score", 0.75)),
                is_master_source=(idx == 0),
            )
            existing_urls.add(art_url.lower())

        existing_events.append(
            {
                "_id": ev_doc["_id"],
                "kategori": matched_cat,
                "wilayah": {"_id": wilayah_id},
                "lead_article": {"judul": lead_title, "isi_ringkas": lead_summary},
            }
        )
        added_events += 1

    return {
        "status": "success",
        "added_events": added_events,
        "merged_articles": merged_articles,
        "fetched_raw": len(raw_articles),
        "errors": errors,
        "message": (
            f"Sinkronisasi selesai: {len(raw_articles)} berita ditarik, "
            f"{added_events} kejadian baru ditambahkan, {merged_articles} berita susulan digabungkan."
        ),
    }


def run_seed_and_ingest():
    """Alias kompatibilitas untuk memicu penarikan data ke Sanity CMS."""
    return run_live_ingestion_to_sanity()
