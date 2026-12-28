"""
Layanan scraping multi-sumber (BMKG, USGS Indonesia, RSS Media Nasional, & Google News)
yang menulis langsung ke Sanity CMS dengan penyaringan ketat bencana alam Indonesia,
deduplikasi 2 lapis (TF-IDF Python murni + pencocokan seismik waktu/koordinat),
pencocokan wilayah 38 Provinsi / 514 Kab-Kota Kemendagri (tanpa fallback palsu DKI Jakarta),
dan klasifikasi otomatis.
"""
from collections import deque
import re
from typing import Any

from apps.analytics.deduplication import DeduplicationEngine, pairwise_similarity
from apps.analytics.disaster_filter import (
    extract_initial_impacts,
    extract_magnitude,
    is_recent_article,
    is_relevant_disaster_article,
    parse_published_datetime,
    strip_html,
)
from apps.analytics.issue_tagger import detect_aid_issue
from apps.analytics.kemendagri_matcher import KemendagriMatcher, get_kemendagri_matcher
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

# Domain resmi pemda untuk membantu identifikasi provinsi jika judul tidak menyebut provinsi
_GOV_DOMAIN_PROVINCE_HINTS = {
    "acehprov.go.id": "ACEH",
    "sumutprov.go.id": "SUMATERA UTARA",
    "sumbarprov.go.id": "SUMATERA BARAT",
    "riau.go.id": "RIAU",
    "jambiprov.go.id": "JAMBI",
    "sumselprov.go.id": "SUMATERA SELATAN",
    "bengkuluprov.go.id": "BENGKULU",
    "lampungprov.go.id": "LAMPUNG",
    "babelprov.go.id": "KEPULAUAN BANGKA BELITUNG",
    "kepriprov.go.id": "KEPULAUAN RIAU",
    "jakarta.go.id": "DKI JAKARTA",
    "jabarprov.go.id": "JAWA BARAT",
    "jatengprov.go.id": "JAWA TENGAH",
    "jogjaprov.go.id": "DI YOGYAKARTA",
    "jatimprov.go.id": "JAWA TIMUR",
    "bantenprov.go.id": "BANTEN",
    "baliprov.go.id": "BALI",
    "ntbprov.go.id": "NUSA TENGGARA BARAT",
    "nttprov.go.id": "NUSA TENGGARA TIMUR",
    "kalbarprov.go.id": "KALIMANTAN BARAT",
    "kalteng.go.id": "KALIMANTAN TENGAH",
    "kalselprov.go.id": "KALIMANTAN SELATAN",
    "kaltimprov.go.id": "KALIMANTAN TIMUR",
    "kaltaraprov.go.id": "KALIMANTAN UTARA",
    "sulutprov.go.id": "SULAWESI UTARA",
    "sultengprov.go.id": "SULAWESI TENGAH",
    "sulselprov.go.id": "SULAWESI SELATAN",
    "sultraprov.go.id": "SULAWESI TENGGARA",
    "gorontaloprov.go.id": "GORONTALO",
    "sulbarprov.go.id": "SULAWESI BARAT",
    "malukuprov.go.id": "MALUKU",
    "malutprov.go.id": "MALUKU UTARA",
    "papua.go.id": "PAPUA",
    "papuabaratprov.go.id": "PAPUA BARAT",
}


def _strip_html(text: str) -> str:
    return strip_html(text)


def _normalize_title_key(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())).strip()


def _clean_redundant_summary(title: str, summary: str, portal: str, pub_dt) -> str:
    """
    Google News RSS sering mengisi summary dengan duplikasi persis '<Judul> <Nama Portal>'.
    Jika ringkasan tidak menambah informasi baru, ganti dengan deskripsi singkat yang bersih.
    """
    s = _strip_html(summary)[:500]
    norm_t = _normalize_title_key(title)
    norm_s = _normalize_title_key(s)
    norm_p = _normalize_title_key(portal)
    stripped_portal = norm_s
    if norm_p and stripped_portal.endswith(norm_p):
        stripped_portal = stripped_portal[: -len(norm_p)].strip()
    if not s or norm_s == norm_t or stripped_portal == norm_t:
        waktu_lbl = pub_dt.strftime("%d/%m/%Y %H:%M WIB") if pub_dt else ""
        return (
            f"Laporan kejadian dari {portal} ({waktu_lbl}). "
            "Buka tautan sumber asli untuk membaca kronologi lengkap."
        ).strip()
    return s


def _resolve_location(
    article: dict[str, Any],
    combined_text: str,
    matcher: KemendagriMatcher,
) -> dict[str, Any] | None:
    """
    Mencocokkan wilayah Indonesia dari teks berita (memprioritaskan judul agar nama
    portal pada ringkasan tidak menimpa kabupaten/kota), hint domain pemda resmi,
    atau koordinat seismik BMKG/USGS (khusus gempa di perairan Indonesia).
    Mengembalikan None jika tidak terbukti terjadi di Indonesia.
    """
    title = _strip_html(article.get("title") or "")
    loc = matcher.match_hierarchy_from_text(title) if title else None
    if not loc or loc.get("matched_level") == "PROVINSI":
        loc_full = matcher.match_hierarchy_from_text(combined_text)
        if loc_full and (
            not loc
            or loc_full.get("matched_level") in ("KECAMATAN", "KAB_KOTA")
        ):
            loc = loc_full

    if loc:
        if not loc.get("kecamatan"):
            extra_kec = matcher.extract_kecamatan_from_text(
                combined_text,
                kab_kota_name=loc.get("kab_kota") or "",
                provinsi_name=loc.get("provinsi") or "",
            )
            if extra_kec:
                loc = dict(loc)
                loc["kecamatan"] = extra_kec
                if loc.get("kab_kota"):
                    loc["hierarchy"] = f"{loc['provinsi']} > {loc['kab_kota']} > {extra_kec}"
        return loc

    source_blob = f"{article.get('source_name', '')} {article.get('url', '')}".lower()
    for domain, prov_name in _GOV_DOMAIN_PROVINCE_HINTS.items():
        if domain in source_blob:
            loc = matcher.match_hierarchy_from_text(prov_name)
            if loc:
                return loc

    # Untuk gempa resmi BMKG/USGS di perairan Indonesia, petakan koordinat ke provinsi terdekat
    if article.get("event_type") == "SEISMIC":
        lat = article.get("lat")
        lon = article.get("lon")
        if lat is not None and lon is not None:
            return matcher.match_province_from_coords(float(lat), float(lon))

    return None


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


def _promote_best_cluster_lead(cluster: dict[str, Any]) -> dict[str, Any]:
    """
    Memilih artikel utama terbaik dalam klaster: prioritaskan sumber resmi BMKG/RSS langsung
    yang memiliki ringkasan kronologi asli dan lokasi wilayah paling spesifik (Kab/Kota > Provinsi).
    """
    arts = cluster.get("all_articles") or []
    if len(arts) <= 1:
        return cluster

    level_rank = {"KECAMATAN": 3, "KAB_KOTA": 2, "PROVINSI": 1}

    def _score(art: dict[str, Any]) -> tuple[int, int, int]:
        src_type = art.get("source_type", "")
        has_real_summary = 0 if "Buka tautan sumber asli" in (art.get("summary") or "") else 1
        src_prio = 3 if src_type == "API_GOV" else (2 if src_type == "RSS_DIRECT" else 1)
        loc_prio = level_rank.get((art.get("_loc_match") or {}).get("matched_level", ""), 0)
        return (has_real_summary, src_prio, loc_prio)

    best_idx = max(range(len(arts)), key=lambda i: _score(arts[i]))
    if best_idx != 0:
        arts = [arts[best_idx]] + arts[:best_idx] + arts[best_idx + 1 :]
        cluster = dict(cluster)
        cluster["lead_article"] = arts[0]
        cluster["all_articles"] = arts
    return cluster


def _interleave_clusters(clusters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Mengurutkan klaster secara seimbang lintas sumber (Google News, RSS Nasional, BMKG, USGS)
    dan menghindari dominasi satu sumber saja ketika jumlah kuota terbatas.
    """
    buckets: dict[str, deque] = {
        "GOOGLE_NEWS": deque(),
        "RSS_NATIONAL": deque(),
        "SEISMIC": deque(),
    }
    for cl in clusters:
        lead = cl["lead_article"]
        if lead.get("event_type") == "SEISMIC":
            buckets["SEISMIC"].append(cl)
        elif lead.get("source_type") == "RSS_PORTAL":
            buckets["GOOGLE_NEWS"].append(cl)
        else:
            buckets["RSS_NATIONAL"].append(cl)

    # Prioritaskan ragam berita bencana daerah + gempa signifikan secara bergiliran
    order = ["GOOGLE_NEWS", "RSS_NATIONAL", "GOOGLE_NEWS", "SEISMIC"]
    balanced: list[dict[str, Any]] = []
    while any(buckets.values()):
        for key in order:
            if buckets[key]:
                balanced.append(buckets[key].popleft())
    return balanced


def _record_sync_metadata(trigger_source: str, summary: str) -> None:
    """Menyimpan waktu & ringkasan sinkronisasi terakhir di pengaturanSistem."""
    try:
        now = now_wib()
        PengaturanRepo.upsert(
            kunci_pengaturan="last_sync_at",
            nilai_pengaturan=now.isoformat(),
            kategori_pengaturan="SCRAPING",
            deskripsi="Waktu penarikan otomatis / manual berita bencana terakhir (WIB).",
            admin_user_id=None,
        )
        PengaturanRepo.upsert(
            kunci_pengaturan="last_sync_summary",
            nilai_pengaturan=f"[{trigger_source.upper()}] {summary}",
            kategori_pengaturan="SCRAPING",
            deskripsi="Ringkasan hasil sinkronisasi berita bencana terakhir.",
            admin_user_id=None,
        )
    except Exception:
        pass


def run_live_ingestion_to_sanity(
    max_new_events: int = 8,
    *,
    trigger_source: str = "manual",
) -> dict[str, Any]:
    """
    Menarik data bencana Indonesia terkini dari 4 sumber terbuka:
    1. Google News RSS Multi-Cluster Tematik (+ klaster dinamis dari Master Kategori)
    2. RSS Media Nasional Langsung (Antara, CNN, Detik, Sindonews Daerah, Tempo)
    3. BMKG Open Data (gempa signifikan terbaru + shakemap)
    4. USGS Earthquake GeoJSON (gempa signifikan khusus wilayah Indonesia)
    Mendukung validasi kategori dinamis (termasuk Non-Alam seperti Kebakaran Pemukiman),
    deduplikasi lintas hari (72 jam), pencocokan 38 Provinsi/514 Kab-Kota, dan pencatatan waktu sync.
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

    categories = KategoriBencanaRepo.list_all()
    raw_articles: list[dict[str, Any]] = []
    errors: list[str] = []

    adapters = [
        ("Google News", GoogleNewsAdapter(limit_per_cluster=8, max_age_hours=48.0, custom_categories=categories)),
        ("RSS Nasional", NationalMediaRSSAdapter(limit_per_feed=8, max_age_hours=48.0, custom_categories=categories)),
        ("BMKG", BMKGAdapter(max_age_hours=48.0)),
        ("USGS", USGSAdapter(feed_level="4.5_day", max_age_hours=48.0)),
    ]
    for label, adapter in adapters:
        try:
            fetched = adapter.fetch_latest()
            raw_articles.extend(fetched)
        except Exception as exc:
            errors.append(f"{label}: {exc}")

    if not raw_articles:
        msg = "Tidak ada berita bencana Indonesia terbaru yang berhasil ditarik dari sumber eksternal."
        _record_sync_metadata(trigger_source, "0 berita baru (sumber eksternal kosong)")
        return {
            "status": "empty",
            "added_events": 0,
            "merged_articles": 0,
            "fetched_raw": 0,
            "errors": errors,
            "message": msg,
        }

    matcher = get_kemendagri_matcher()
    now = now_wib()
    cycle_end = cycle.get("waktu_tutup_dt") or parse_published_datetime(cycle.get("waktu_tutup") or "")

    # Tahap penyaringan ketat & pengayaan metadata sebelum deduplikasi (jendela 48 jam lintas hari)
    validated_articles: list[dict[str, Any]] = []
    for art in raw_articles:
        title = _strip_html(art.get("title") or "")
        summary = _strip_html(art.get("summary") or title)[:500]
        url = (art.get("url") or "").strip()
        published_at = (art.get("published_at") or "").strip()
        is_seismic = art.get("event_type") == "SEISMIC"

        if not title:
            continue

        # Validasi umur 48 jam agar berita susulan lintas hari (setelah cut-off 07.00 WIB) tidak terbuang
        pub_dt = parse_published_datetime(published_at)
        if pub_dt is not None:
            if not is_recent_article(published_at, now=now, max_age_hours=48.0):
                continue
            if cycle_end and pub_dt > cycle_end:
                continue
        else:
            pub_dt = now

        # Validasi konten bencana (alam bawaan + kategori dinamis dari Master Kategori)
        if not is_seismic:
            ok, _reason = is_relevant_disaster_article(
                title,
                summary,
                url=url,
                published_at=published_at,
                max_age_hours=48.0,
                now=now,
                custom_categories=categories,
            )
            if not ok:
                continue

        combined_text = f"{title} {summary}"
        matched_cat = KategoriBencanaRepo.match_from_text(
            combined_text,
            categories=categories,
            title=title,
        )
        if not matched_cat:
            continue

        loc_match = _resolve_location(art, combined_text, matcher)
        if not loc_match:
            continue

        portal = (art.get("source_name") or "Media Online").strip()
        clean_summary = _clean_redundant_summary(title, summary, portal, pub_dt)

        enriched = dict(art)
        enriched["title"] = title
        enriched["summary"] = clean_summary
        enriched["url"] = url
        enriched["_raw_text"] = combined_text
        enriched["_cat"] = matched_cat
        enriched["_cat_id"] = matched_cat["_id"]
        enriched["_loc_match"] = loc_match
        enriched["_prov_code"] = (loc_match.get("id_wilayah") or "").split(".")[0]
        enriched["_pub_dt"] = pub_dt
        enriched["_pub_ts"] = pub_dt.timestamp()
        if enriched.get("magnitude") is None and "gempa" in (matched_cat.get("nama_kategori") or "").lower():
            enriched["magnitude"] = extract_magnitude(combined_text)
        validated_articles.append(enriched)

    if not validated_articles:
        _record_sync_metadata(trigger_source, f"0 kejadian baru (dari {len(raw_articles)} kandidat)")
        return {
            "status": "empty",
            "added_events": 0,
            "merged_articles": 0,
            "fetched_raw": len(raw_articles),
            "filtered_valid": 0,
            "errors": errors,
            "message": (
                f"Dari {len(raw_articles)} kandidat sumber terbuka, tidak ada kejadian bencana "
                "Indonesia baru yang memenuhi kriteria validasi."
            ),
        }

    clusters = DeduplicationEngine(
        threshold=threshold_2,
        high_threshold=threshold_1,
    ).cluster_articles(validated_articles)
    clusters = [_promote_best_cluster_lead(c) for c in clusters]
    clusters = _interleave_clusters(clusters)

    # Deduplikasi lintas siklus (72 jam terakhir = siklus aktif + 1-2 siklus sebelumnya)
    existing_events = KejadianBencanaRepo.list_recent_events(hours=72)
    existing_ids_seen = {ev["_id"] for ev in existing_events}
    for ev in KejadianBencanaRepo.list_by_cycle(cycle["_id"]):
        if ev["_id"] not in existing_ids_seen:
            existing_events.append(ev)
            existing_ids_seen.add(ev["_id"])

    wilayah_all = MasterWilayahRepo.list_all()
    wilayah_id_set = {w["_id"] for w in wilayah_all}

    existing_urls = {
        (b.get("url_artikel") or "").strip().lower()
        for ev in existing_events
        for b in (ev.get("berita_list") or [])
    }
    existing_titles = {
        _normalize_title_key(b.get("judul") or "")
        for ev in existing_events
        for b in (ev.get("berita_list") or [])
        if b.get("judul")
    }

    id_pattern = PengaturanRepo.get_by_key("format_kode_kejadian", "BNPB-{YYYY}{MM}{DD}-{SEQ3}")
    added_events = 0
    merged_articles = 0
    cross_day_updates = 0

    for cluster in clusters:
        if added_events >= max_new_events:
            break

        lead = cluster["lead_article"]
        lead_url = (lead.get("url") or "").strip()
        lead_title = lead["title"]
        lead_title_key = _normalize_title_key(lead_title)
        lead_summary = lead["summary"]
        lead_portal = (lead.get("source_name") or "Media Online").strip()
        matched_cat = lead["_cat"]
        loc_match = lead["_loc_match"]
        pub_dt = lead["_pub_dt"]

        if (lead_url and lead_url.lower() in existing_urls) or (lead_title_key in existing_titles):
            continue

        wilayah_id = _ensure_wilayah_in_sanity(loc_match, matcher, wilayah_id_set)
        if not wilayah_id:
            continue

        combined_text = lead.get("_raw_text") or f"{lead_title} {lead_summary}"
        lead_prov_code = lead["_prov_code"]
        lead_kab_norm = (loc_match.get("kab_kota") or "").strip().lower()
        lead_kec_norm = (loc_match.get("kecamatan") or "").strip().lower()
        lead_level = loc_match.get("matched_level", "PROVINSI")
        lead_mag = lead.get("magnitude")
        is_quake_cat = "gempa" in (matched_cat.get("nama_kategori") or "").lower()

        matched_existing = None
        best_score = 0.0
        for ev in existing_events:
            ev_lead = ev.get("lead_article") or {}
            ev_text = f"{ev_lead.get('judul', '')} {ev_lead.get('isi_ringkas', '')}"
            same_cat = (ev.get("kategori") or {}).get("_id") == matched_cat["_id"]
            ev_wil = ev.get("wilayah") or {}
            ev_wil_code = (ev_wil.get("id_wilayah") or "").strip()
            ev_prov_code = ev_wil_code.split(".")[0] if ev_wil_code else ""
            ev_kab_norm = (ev.get("kab_kota_text") or (ev_wil.get("nama_wilayah") if ev_wil.get("level") == "KAB_KOTA" else "") or "").strip().lower()
            ev_kec_norm = (ev.get("kecamatan_text") or (ev_wil.get("nama_wilayah") if ev_wil.get("level") == "KECAMATAN" else "") or "").strip().lower()

            same_exact_subloc = (
                (ev_wil.get("_id") == wilayah_id and lead_level in ("KAB_KOTA", "KECAMATAN"))
                or (bool(lead_kab_norm) and bool(ev_kab_norm) and lead_kab_norm == ev_kab_norm)
            )
            same_exact_kec = bool(lead_kec_norm) and bool(ev_kec_norm) and lead_kec_norm == ev_kec_norm
            different_known_kab = bool(lead_kab_norm) and bool(ev_kab_norm) and lead_kab_norm != ev_kab_norm
            same_loc = same_exact_subloc or (
                not different_known_kab and bool(lead_prov_code) and lead_prov_code == ev_prov_code
            )

            # Khusus kejadian gempa (BMKG/USGS maupun berita media): gabungkan jika provinsi & magnitudo sama
            if is_quake_cat and same_cat and same_loc:
                ev_dt = ev.get("waktu_riil_dt") or parse_published_datetime(ev.get("waktu_kejadian_riil") or "")
                ev_mag = extract_magnitude(ev_text)
                if lead.get("event_type") == "SEISMIC" and ev_dt and abs((pub_dt - ev_dt).total_seconds()) <= 900:
                    matched_existing = ev
                    best_score = 0.92
                    break
                if (
                    lead_mag is not None
                    and ev_mag is not None
                    and abs(float(lead_mag) - float(ev_mag)) <= 0.3
                    and (ev_dt is None or abs((pub_dt - ev_dt).total_seconds()) <= 43200)
                ):
                    matched_existing = ev
                    best_score = 0.90
                    break
                if lead.get("event_type") == "SEISMIC":
                    continue

            score = pairwise_similarity(combined_text, ev_text)
            # Jika kategori & Kab/Kota (atau Kecamatan) persis sama dalam jendela 72 jam,
            # media berbeda sering menulis redaksi berbeda sehingga ambang TF-IDF 2-dokumen lebih longgar.
            subloc_threshold = min(threshold_2, 0.25 if same_exact_kec else 0.35)
            is_match = (
                (score >= threshold_1 and same_cat)
                or (score >= threshold_2 and same_cat and same_loc)
                or (score >= subloc_threshold and same_cat and same_exact_subloc)
            )
            if is_match:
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
                waktu_terbit=pub_dt.isoformat(),
                similarity_score=round(best_score, 4),
                is_master_source=False,
            )
            # Jika berita susulan menempel ke kejadian dari siklus sebelumnya, tandai ada_update_baru
            matched_cycle_id = (matched_existing.get("siklus") or {}).get("_id", "")
            if matched_cycle_id and matched_cycle_id != cycle["_id"]:
                KejadianBencanaRepo.update_event(
                    matched_existing["_id"],
                    {
                        "ada_update_baru": True,
                        "last_article_added_at": now.isoformat(),
                    },
                )
                cross_day_updates += 1
            if lead_url:
                existing_urls.add(lead_url.lower())
            existing_titles.add(lead_title_key)
            merged_articles += 1
            continue

        kat_code = re.sub(r"[^A-Za-z0-9]+", "", (matched_cat.get("nama_kategori") or "GEN").upper())[:4]
        kode_kejadian = KejadianBencanaRepo.next_kode_kejadian(
            cycle["kode_siklus"],
            wilayah_code=loc_match.get("id_wilayah") or "",
            kategori_code=kat_code,
            pattern=id_pattern,
        )
        aid_info = detect_aid_issue(combined_text)
        is_isu_bantuan = (
            bool(aid_info.get("is_issue") or aid_info.get("is_aid_issue"))
            if isinstance(aid_info, dict)
            else bool(aid_info)
        )

        init_korban, init_kerusakan = extract_initial_impacts(combined_text)
        init_korban = dict(init_korban or {})
        init_kerusakan = dict(init_kerusakan or {})
        init_korban["status_pelaporan"] = (
            "TERDATA"
            if any(int(init_korban.get(k) or 0) > 0 for k in ("meninggal", "luka_berat", "luka_ringan", "hilang", "mengungsi"))
            else "DALAM_PENDATAAN"
        )
        init_kerusakan["status_pelaporan"] = (
            "TERDATA"
            if any(int(init_kerusakan.get(k) or 0) > 0 for k in ("rumah_rb", "rumah_rs", "rumah_rr", "rumah_terendam", "fasum"))
            or float(init_kerusakan.get("luas_ha") or 0) > 0
            else "DALAM_PENDATAAN"
        )

        ev_doc = KejadianBencanaRepo.create_event(
            kode_kejadian=kode_kejadian,
            siklus_id=cycle["_id"],
            wilayah_id=wilayah_id,
            kategori_id=matched_cat["_id"],
            waktu_kejadian_riil=pub_dt.isoformat(),
            waktu_kejadian_text=pub_dt.strftime("%d/%m/%Y %H:%M WIB"),
            kab_kota_text=loc_match.get("kab_kota") or None,
            kecamatan_text=loc_match.get("kecamatan") or None,
            dampak_korban=init_korban,
            dampak_kerusakan=init_kerusakan,
            upaya="",
            kondisi_mutakhir="",
            status_verifikasi="PENDING",
            is_manual_entry=False,
            is_isu_bantuan=is_isu_bantuan,
        )

        for idx, art in enumerate(cluster["all_articles"]):
            art_url = (art.get("url") or "https://www.bnpb.go.id").strip()
            art_title = (art.get("title") or lead_title).strip()
            art_pub_dt = art.get("_pub_dt") or pub_dt
            BeritaBencanaRepo.create(
                kejadian_id=ev_doc["_id"],
                judul=art_title,
                url_artikel=art_url,
                nama_portal=(art.get("source_name") or lead_portal).strip(),
                isi_ringkas=_strip_html(art.get("summary") or art_title)[:500],
                waktu_terbit=art_pub_dt.isoformat(),
                similarity_score=1.0 if idx == 0 else float(art.get("similarity_score", 0.75)),
                is_master_source=(idx == 0),
            )
            existing_urls.add(art_url.lower())
            existing_titles.add(_normalize_title_key(art_title))

        existing_events.append(
            {
                "_id": ev_doc["_id"],
                "siklus": {"_id": cycle["_id"]},
                "kategori": matched_cat,
                "wilayah": {"_id": wilayah_id, "id_wilayah": loc_match.get("id_wilayah", "")},
                "waktu_kejadian_riil": pub_dt.isoformat(),
                "waktu_riil_dt": pub_dt,
                "lead_article": {"judul": lead_title, "isi_ringkas": lead_summary},
            }
        )
        added_events += 1

    short_summary = f"{added_events} kejadian baru, {merged_articles} berita susulan"
    if cross_day_updates:
        short_summary += f" ({cross_day_updates} update lintas hari)"
    _record_sync_metadata(trigger_source, short_summary)

    return {
        "status": "success",
        "added_events": added_events,
        "merged_articles": merged_articles,
        "cross_day_updates": cross_day_updates,
        "fetched_raw": len(raw_articles),
        "filtered_valid": len(validated_articles),
        "errors": errors,
        "message": (
            f"Sinkronisasi selesai: {len(validated_articles)} berita bencana Indonesia tervalidasi "
            f"(dari {len(raw_articles)} kandidat); {added_events} kejadian baru ditambahkan, "
            f"{merged_articles} berita susulan digabungkan"
            + (f" ({cross_day_updates} memperbarui kejadian siklus sebelumnya)." if cross_day_updates else ".")
        ),
    }


def run_seed_and_ingest():
    """Alias kompatibilitas untuk memicu penarikan data ke Sanity CMS."""
    return run_live_ingestion_to_sanity()
