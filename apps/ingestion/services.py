"""
Layanan scraping multi-sumber (BMKG, USGS Indonesia, RSS Media Nasional, & Google News)
yang menulis langsung ke Sanity CMS dengan deduplikasi 2 lapis (TF-IDF Python murni),
pencocokan wilayah 38 Provinsi / 514 Kab-Kota Kemendagri (auto-upsert), dan klasifikasi otomatis.
"""
import html
import re
from typing import Any

from apps.analytics.deduplication import DeduplicationEngine, pairwise_similarity
from apps.analytics.issue_tagger import detect_aid_issue
from apps.analytics.kemendagri_matcher import KemendagriMatcher
from apps.ingestion.adapters import (
    BMKGAdapter,
    GoogleNewsAdapter,
    NationalMediaRSSAdapter,
    USGSAdapter,
)
from apps.sanity_client.client import get_sanity_client, make_id, ref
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


def _ensure_wilayah_in_sanity(
    loc_match: dict[str, Any],
    matcher: KemendagriMatcher,
    wilayah_id_set: set[str],
) -> str | None:
    """
    Memastikan dokumen masterWilayah (Provinsi -> Kab/Kota -> Kecamatan) hasil pencocokan
    KemendagriMatcher tersedia di Sanity CMS sebelum direferensikan oleh kejadianBencana.
    """
    code = (loc_match.get("id_wilayah") or "").strip()
    if not code:
        return None

    target_id = make_id("wilayah", code)
    if target_id in wilayah_id_set:
        return target_id

    # Cari baris sumber lengkap pada master_data Kemendagri
    level = loc_match.get("matched_level", "PROVINSI")
    matched_row = None
    for row in matcher.master_data:
        if level == "KECAMATAN" and row.get("kecamatan_kode") == code:
            matched_row = row
            break
        if level == "KAB_KOTA" and row.get("kab_kota_kode") == code:
            matched_row = row
            break
        if level == "PROVINSI" and row.get("provinsi_kode") == code:
            matched_row = row
            break

    if not matched_row:
        return None

    mutations: list[dict[str, Any]] = []
    prov_code = (matched_row.get("provinsi_kode") or "").strip()
    prov_name = (matched_row.get("provinsi_nama") or "").strip()
    prov_id = make_id("wilayah", prov_code) if prov_code else None
    if prov_id and prov_id not in wilayah_id_set:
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
        wilayah_id_set.add(prov_id)

    kab_code = (matched_row.get("kab_kota_kode") or "").strip()
    kab_name = (matched_row.get("kab_kota_nama") or "").strip()
    kab_id = make_id("wilayah", kab_code) if kab_code else None
    if level in ("KAB_KOTA", "KECAMATAN") and kab_id and kab_id not in wilayah_id_set:
        kab_doc: dict[str, Any] = {
            "_id": kab_id,
            "_type": "masterWilayah",
            "id_wilayah": kab_code,
            "nama_wilayah": kab_name,
            "level": "KAB_KOTA",
        }
        if prov_id:
            kab_doc["parent"] = ref(prov_id)
        mutations.append({"createIfNotExists": kab_doc})
        wilayah_id_set.add(kab_id)

    kec_code = (matched_row.get("kecamatan_kode") or "").strip()
    kec_name = (matched_row.get("kecamatan_nama") or "").strip()
    kec_id = make_id("wilayah", kec_code) if kec_code else None
    if level == "KECAMATAN" and kec_id and kec_id not in wilayah_id_set:
        kec_doc: dict[str, Any] = {
            "_id": kec_id,
            "_type": "masterWilayah",
            "id_wilayah": kec_code,
            "nama_wilayah": kec_name,
            "level": "KECAMATAN",
        }
        if kab_id:
            kec_doc["parent"] = ref(kab_id)
        mutations.append({"createIfNotExists": kec_doc})
        wilayah_id_set.add(kec_id)

    if mutations:
        get_sanity_client().mutate(mutations)

    return target_id if target_id in wilayah_id_set else prov_id


def run_live_ingestion_to_sanity(max_new_events: int = 8) -> dict[str, Any]:
    """
    Menarik data terkini dari 4 sumber terbuka:
    1. BMKG Open Data (gempa signifikan + shakemap)
    2. USGS Earthquake GeoJSON (gempa M >= 4.5 wilayah Indonesia)
    3. RSS Media Nasional Langsung (Antara, CNN, Detik, Sindonews, Tempo)
    4. Google News RSS Multi-Cluster Tematik
    Lalu deduplikasi 2 lapis, pencocokan 38 Provinsi/514 Kab-Kota Kemendagri, dan simpan ke Sanity CMS.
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

    adapters = [
        ("BMKG", BMKGAdapter()),
        ("USGS", USGSAdapter(feed_level="4.5_day")),
        ("RSS Nasional", NationalMediaRSSAdapter()),
        ("Google News", GoogleNewsAdapter(limit_per_cluster=6)),
    ]
    for label, adapter in adapters:
        try:
            fetched = adapter.fetch_latest()
            raw_articles.extend(fetched[:20])
        except Exception as exc:
            errors.append(f"{label}: {exc}")

    if not raw_articles:
        return {
            "status": "empty",
            "added_events": 0,
            "merged_articles": 0,
            "fetched_raw": 0,
            "errors": errors,
            "message": "Tidak ada artikel baru yang berhasil ditarik dari sumber eksternal.",
        }

    clusters = DeduplicationEngine(threshold=threshold_2).cluster_articles(raw_articles)
    existing_events = KejadianBencanaRepo.list_by_cycle(cycle["_id"])
    categories = KategoriBencanaRepo.list_all()
    wilayah_all = MasterWilayahRepo.list_all()
    default_wilayah_id = next(
        (w["_id"] for w in wilayah_all if w.get("id_wilayah") == "31"),
        wilayah_all[0]["_id"] if wilayah_all else make_id("wilayah", "31"),
    )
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

        if not lead_title or (lead_url and lead_url.lower() in existing_urls):
            continue

        combined_text = f"{lead_title} {lead_summary}"

        matched_cat = KategoriBencanaRepo.match_from_text(combined_text, categories=categories)
        if not matched_cat:
            continue

        loc_match = matcher.match_hierarchy_from_text(combined_text)
        wilayah_id = default_wilayah_id
        if loc_match:
            resolved_id = _ensure_wilayah_in_sanity(loc_match, matcher, wilayah_id_set)
            if resolved_id:
                wilayah_id = resolved_id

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
            if lead_url:
                existing_urls.add(lead_url.lower())
            merged_articles += 1
            continue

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
            kondisi_mutakhir="Hasil penarikan otomatis multi-sumber; menunggu verifikasi meja piket.",
            status_verifikasi="PENDING",
            is_manual_entry=False,
            is_isu_bantuan=is_isu_bantuan,
        )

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
            f"Sinkronisasi selesai: {len(raw_articles)} berita dari BMKG, USGS, & RSS nasional diproses; "
            f"{added_events} kejadian baru ditambahkan, {merged_articles} berita susulan digabungkan."
        ),
    }


def run_seed_and_ingest():
    """Alias kompatibilitas untuk memicu penarikan data ke Sanity CMS."""
    return run_live_ingestion_to_sanity()
