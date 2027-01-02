# apps/dashboard/views.py
import datetime
import hmac
import json
import re
import uuid
from typing import Any

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.analytics.issue_tagger import detect_aid_issue
from apps.analytics.kemendagri_matcher import LANDMARK_TO_KAB, get_kemendagri_matcher
from apps.dashboard.auth import (
    ROLE_ADMIN,
    ROLE_LABELS,
    ROLE_PENYUSUN,
    ROLE_VERIFIKATOR,
    SHIFT_LABELS,
    clear_session_user,
    get_current_user,
    has_role,
    home_url_for_role,
    login_required_sanity,
    roles_required,
    set_session_user,
)
from apps.dashboard.services import (
    build_infografis_narrative,
    build_logbook_docx,
    build_logbook_pdf,
    build_sitrep_docx,
    build_sitrep_pdf,
    format_wa_pending_recap,
    format_wa_sitrep,
)
from apps.ingestion.services import run_live_ingestion_to_sanity
from apps.sanity_client.client import SanityError, get_sanity_client, make_id, ref
from apps.sanity_client.repositories import (
    BeritaBencanaRepo,
    KategoriBencanaRepo,
    KejadianBencanaRepo,
    LaporanHarianRepo,
    LogAuditRepo,
    LogbookHarianRepo,
    MasterWilayahRepo,
    PengaturanRepo,
    PenggunaRepo,
    SiklusLaporanRepo,
    WIB,
    extract_wilayah_parts,
    format_kerusakan_text,
    format_korban_text,
    has_pending_impact_data,
    now_wib,
    sanitize_operational_text,
)


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return default


def _current_shift_key() -> str:
    h = now_wib().hour
    if 7 <= h < 15:
        return "PAGI"
    if 15 <= h < 23:
        return "SORE"
    return "MALAM"


def _build_shift_officers_map(all_users: list[dict[str, Any]], current_user: dict[str, Any] | None = None) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = {"PAGI": [], "SORE": [], "MALAM": [], "ALL": []}
    for u in all_users:
        if not u.get("is_active", True):
            continue
        nama = (u.get("nama") or "").strip()
        if not nama:
            continue
        sh = (u.get("shift") or "PAGI").strip().upper()
        if sh not in ("PAGI", "SORE", "MALAM"):
            sh = "PAGI"
        if nama not in buckets[sh]:
            buckets[sh].append(nama)
        if nama not in buckets["ALL"]:
            buckets["ALL"].append(nama)
    if current_user and current_user.get("nama"):
        cn = current_user["nama"].strip()
        csh = (current_user.get("shift") or "PAGI").strip().upper()
        if csh in ("PAGI", "SORE", "MALAM") and cn not in buckets[csh]:
            buckets[csh].insert(0, cn)
        if cn not in buckets["ALL"]:
            buckets["ALL"].insert(0, cn)
    return buckets


def _parse_impact_payload(request) -> tuple[dict[str, Any], dict[str, Any]]:
    """Membangun objek dampak_korban & dampak_kerusakan lengkap dengan status kepastian data."""
    md = _safe_int(request.POST.get("korban_meninggal"))
    lb = _safe_int(request.POST.get("korban_luka_berat"))
    lr = _safe_int(request.POST.get("korban_luka_ringan"))
    hl = _safe_int(request.POST.get("korban_hilang"))
    mg = _safe_int(request.POST.get("korban_mengungsi"))
    has_korban_num = (md + lb + lr + hl + mg) > 0
    raw_k_status = (request.POST.get("korban_status") or "").strip().upper()
    if has_korban_num:
        k_status = "TERDATA"
    elif raw_k_status in ("NIHIL", "DALAM_PENDATAAN"):
        k_status = raw_k_status
    else:
        k_status = "NIHIL" if raw_k_status == "TERDATA" else "DALAM_PENDATAAN"

    rb = _safe_int(request.POST.get("rumah_rb"))
    rs = _safe_int(request.POST.get("rumah_rs"))
    rr = _safe_int(request.POST.get("rumah_rr"))
    tr = _safe_int(request.POST.get("rumah_terendam"))
    fasum = _safe_int(request.POST.get("fasum"))
    luas = _safe_float(request.POST.get("luas_ha"))
    has_kerusakan_num = (rb + rs + rr + tr + fasum) > 0 or luas > 0
    raw_r_status = (request.POST.get("kerusakan_status") or "").strip().upper()
    if has_kerusakan_num:
        r_status = "TERDATA"
    elif raw_r_status in ("NIHIL", "DALAM_PENDATAAN"):
        r_status = raw_r_status
    else:
        r_status = "NIHIL" if raw_r_status == "TERDATA" else "DALAM_PENDATAAN"

    dampak_korban = {
        "status_pelaporan": k_status,
        "sebagian_dalam_pendataan": request.POST.get("korban_sebagian_pendataan") == "on",
        "meninggal": md,
        "luka_berat": lb,
        "luka_ringan": lr,
        "hilang": hl,
        "mengungsi": mg,
        "lokasi_pengungsi": request.POST.get("lokasi_pengungsi", "").strip(),
    }
    dampak_kerusakan = {
        "status_pelaporan": r_status,
        "sebagian_dalam_pendataan": request.POST.get("kerusakan_sebagian_pendataan") == "on",
        "rumah_rb": rb,
        "rumah_rs": rs,
        "rumah_rr": rr,
        "rumah_terendam": tr,
        "fasum": fasum,
        "luas_ha": luas,
        "sarpras_keterangan": request.POST.get("sarpras_keterangan", "").strip(),
    }
    return dampak_korban, dampak_kerusakan


def _resolve_active_cycle(request) -> tuple[dict, list[dict], dict | None, dict | None]:
    """Memuat siklus yang diminta (?cycle=...) atau siklus berjalan, plus navigasi prev/next."""
    current_default = SiklusLaporanRepo.get_or_create_current_cycle()
    all_cycles = SiklusLaporanRepo.list_all()
    if not any(c["_id"] == current_default["_id"] for c in all_cycles):
        all_cycles.insert(0, current_default)

    requested_code = request.GET.get("cycle", "").strip()
    active_cycle = current_default
    if requested_code:
        found = next(
            (c for c in all_cycles if c["kode_siklus"] == requested_code or c["_id"] == requested_code),
            None,
        )
        if found:
            active_cycle = found

    # all_cycles terurut terbaru -> terlama (desc)
    idx = next((i for i, c in enumerate(all_cycles) if c["_id"] == active_cycle["_id"]), 0)
    prev_cycle = all_cycles[idx + 1] if idx + 1 < len(all_cycles) else None
    next_cycle = all_cycles[idx - 1] if idx - 1 >= 0 else None
    return active_cycle, all_cycles, prev_cycle, next_cycle


def _base_context(request, active_menu: str, current_cycle: dict | None = None) -> dict[str, Any]:
    user = getattr(request, "sanity_user", None) or get_current_user(request)
    role = user.get("role") if user else ""
    return {
        "current_user": user,
        "active_menu": active_menu,
        "current_cycle": current_cycle,
        "now_wib": now_wib(),
        "can_verify": has_role(user, (ROLE_VERIFIKATOR,)),
        "can_view_verification": has_role(user, (ROLE_VERIFIKATOR, ROLE_PENYUSUN)),
        "can_compose_report": has_role(user, (ROLE_PENYUSUN,)),
        "is_admin": role == ROLE_ADMIN,
        "role_labels": ROLE_LABELS,
        "shift_labels": SHIFT_LABELS,
    }


def _aggregate_impacts(events: list[dict]) -> dict[str, Any]:
    return {
        "total_kejadian": len(events),
        "total_meninggal": sum(e["korban_meninggal"] for e in events),
        "total_luka_berat": sum(e["korban_luka_berat"] for e in events),
        "total_luka_ringan": sum(e["korban_luka_ringan"] for e in events),
        "total_luka": sum(e["korban_luka"] for e in events),
        "total_hilang": sum(e["korban_hilang"] for e in events),
        "total_mengungsi": sum(e["korban_mengungsi"] for e in events),
        "total_rusak_berat": sum(e["rumah_rusak_berat"] for e in events),
        "total_rusak_sedang": sum(e["rumah_rusak_sedang"] for e in events),
        "total_rusak_ringan": sum(e["rumah_rusak_ringan"] for e in events),
        "total_terendam": sum(e["rumah_terendam"] for e in events),
        "total_fasum": sum(e["fasum"] for e in events),
        "total_luas_ha": round(sum(e["luas_ha"] for e in events), 1),
        "total_rumah_rb": sum(e["rumah_rusak_berat"] for e in events),
        "total_rumah_rs": sum(e["rumah_rusak_sedang"] for e in events),
        "total_rumah_rr": sum(e["rumah_rusak_ringan"] for e in events),
        "total_rumah": sum(
            e["rumah_rusak_berat"] + e["rumah_rusak_sedang"] + e["rumah_rusak_ringan"] + e["rumah_terendam"]
            for e in events
        ),
        "total_isu_bantuan": sum(1 for e in events if e.get("is_isu_bantuan")),
    }


def _priority_alerts(events: list[dict], limit: int = 4) -> list[dict]:
    """Menyorot kejadian PENDING paling mendesak (Isu Bantuan atau dampak tinggi)."""
    pending = [e for e in events if e.get("status_verifikasi") == "PENDING"]
    pending.sort(
        key=lambda e: (
            0 if e.get("is_isu_bantuan") else 1,
            -(e["korban_meninggal"] * 100 + e["korban_mengungsi"] + e["rumah_rusak_berat"] * 10 + e["rumah_terendam"]),
        )
    )
    return pending[:limit]


def _recent_cycle_audits(events: list[dict], limit: int = 5) -> list[dict]:
    """Mengumpulkan aktivitas log audit terbaru dari kejadian dalam siklus berjalan."""
    rows = []
    for ev in events:
        for log in ev.get("audit_logs") or []:
            item = dict(log)
            item["kode_kejadian"] = ev["kode_kejadian"]
            item["jenis_bencana"] = ev["jenis_bencana"]
            rows.append(item)
    rows.sort(key=lambda r: r.get("waktu_aksi") or "", reverse=True)
    return rows[:limit]


# ==============================================================================
# AUTENTIKASI (LOGIN / LOGOUT)
# ==============================================================================
def login_view(request):
    existing = get_current_user(request)
    if existing:
        return redirect(home_url_for_role(existing["role"]))

    error_message = ""
    username_val = ""
    if request.method == "POST":
        username_val = request.POST.get("username", "").strip()
        password_val = request.POST.get("password", "")
        if not username_val or not password_val:
            error_message = "Username dan kata sandi wajib diisi."
        else:
            try:
                user = PenggunaRepo.verify_login(username_val, password_val)
            except SanityError as exc:
                error_message = f"Koneksi ke database Sanity gagal: {exc}"
                user = None

            if user:
                set_session_user(request, user)
                next_url = request.POST.get("next") or request.GET.get("next")
                if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(home_url_for_role(user["role"]))
            elif not error_message:
                error_message = "Username atau kata sandi tidak cocok, atau akun sedang dinonaktifkan."

    return render(
        request,
        "dashboard/login.html",
        {
            "error_message": error_message,
            "username_val": username_val,
            "next_url": request.GET.get("next", ""),
        },
    )


@require_POST
def logout_view(request):
    clear_session_user(request)
    messages.info(request, "Anda telah keluar dari sistem Pusdalops BNPB.")
    return redirect("login")


# ==============================================================================
# DASHBOARD GRAFIK & ANALITIK KEBENCANAAN (KHUSUS GRAFIK)
# ==============================================================================
@login_required_sanity
def index(request):
    """
    Dashboard Pemantauan Kebencanaan 24 Jam — Khusus Grafik & Visualisasi Analitik.
    Daftar antrean verifikasi bencana dipisahkan ke halaman /verifikasi/.
    """
    active_cycle, all_cycles, prev_cycle, next_cycle = _resolve_active_cycle(request)
    all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    categories = KategoriBencanaRepo.list_all()

    chart_data = KejadianBencanaRepo.compute_dashboard_charts(all_cycle_events, categories)
    impact_stats = _aggregate_impacts(all_cycle_events)
    counts = {
        "pending": chart_data["by_status"]["PENDING"],
        "terverifikasi": chart_data["by_status"]["TERVERIFIKASI"],
        "hoaks": chart_data["by_status"]["HOAKS"],
        "semua": len(all_cycle_events),
    }

    context = _base_context(request, active_menu="dashboard", current_cycle=active_cycle)
    context.update(
        {
            "all_cycles": all_cycles,
            "prev_cycle": prev_cycle,
            "next_cycle": next_cycle,
            "counts": counts,
            "impact_stats": impact_stats,
            "chart_data": chart_data,
            "chart_data_json": json.dumps(chart_data, ensure_ascii=False),
            "categories": categories,
        }
    )
    return render(request, "dashboard/index.html", context)


# ==============================================================================
# AKTOR 1: HALAMAN KHUSUS VERIFIKASI BENCANA (MEJA PIKET ANTREAN KEJADIAN)
# ==============================================================================
@roles_required(ROLE_VERIFIKATOR, ROLE_PENYUSUN)
def verification_queue(request):
    """
    Halaman khusus daftar bencana yang perlu diverifikasi (Meja Piket Verifikasi).
    - Petugas Verifikasi: akses penuh (verifikasi, koreksi, entri manual, merge, sync, hapus).
    - Petugas Penyusun Laporan: akses tinjau (read-only).
    - Administrator: tidak mengakses ruang kerja verifikasi (fokus pada dashboard grafik, riwayat, & panel administrasi).
    """
    active_cycle, all_cycles, prev_cycle, next_cycle = _resolve_active_cycle(request)
    status_tab = request.GET.get("tab", "PENDING").upper()
    if status_tab not in ("PENDING", "TERVERIFIKASI", "HOAKS", "SEMUA"):
        status_tab = "PENDING"

    search_query = request.GET.get("q", "").strip()
    provinsi_filter = request.GET.get("provinsi", "").strip()
    kategori_filter = request.GET.get("kategori", "").strip()

    all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    categories = KategoriBencanaRepo.list_all()
    provinces = MasterWilayahRepo.list_by_level("PROVINSI")

    chart_data = KejadianBencanaRepo.compute_dashboard_charts(all_cycle_events, categories)
    impact_stats = _aggregate_impacts(all_cycle_events)
    priority_alerts = _priority_alerts(all_cycle_events, limit=4)

    counts = {
        "pending": chart_data["by_status"]["PENDING"],
        "terverifikasi": chart_data["by_status"]["TERVERIFIKASI"],
        "hoaks": chart_data["by_status"]["HOAKS"],
        "semua": len(all_cycle_events),
    }

    filtered_events = list(all_cycle_events)
    if status_tab in ("PENDING", "TERVERIFIKASI", "HOAKS"):
        filtered_events = [e for e in filtered_events if e["status_verifikasi"] == status_tab]

    if search_query:
        q = search_query.lower()
        filtered_events = [
            e
            for e in filtered_events
            if q in e["kode_kejadian"].lower()
            or q in e["jenis_bencana"].lower()
            or q in e["wilayah_hierarchy"].lower()
            or any(q in (b.get("judul", "") + " " + b.get("isi_ringkas", "")).lower() for b in e.get("berita_list") or [])
        ]

    if provinsi_filter:
        pf = provinsi_filter.lower()
        filtered_events = [e for e in filtered_events if pf in e["provinsi_nama"].lower()]

    if kategori_filter:
        filtered_events = [
            e
            for e in filtered_events
            if (e.get("kategori") or {}).get("_id") == kategori_filter or e["jenis_bencana"].lower() == kategori_filter.lower()
        ]

    context = _base_context(request, active_menu="verification", current_cycle=active_cycle)
    context.update(
        {
            "all_cycles": all_cycles,
            "prev_cycle": prev_cycle,
            "next_cycle": next_cycle,
            "status_tab": status_tab,
            "events": filtered_events,
            "all_cycle_events": all_cycle_events,
            "counts": counts,
            "impact_stats": impact_stats,
            "priority_alerts": priority_alerts,
            "categories": categories,
            "provinces": provinces,
            "search_query": search_query,
            "provinsi_filter": provinsi_filter,
            "kategori_filter": kategori_filter,
            "last_sync": PengaturanRepo.get_last_sync_info(),
        }
    )
    return render(request, "dashboard/verification.html", context)


@login_required_sanity
def event_detail(request, event_id: str):
    event = KejadianBencanaRepo.get_by_id(event_id)
    if not event:
        raise Http404("Kejadian bencana tidak ditemukan di Sanity.")
    event["upaya"] = sanitize_operational_text(event.get("upaya"))
    event["kondisi_mutakhir"] = sanitize_operational_text(event.get("kondisi_mutakhir"))
    active_cycle = SiklusLaporanRepo.get_by_id((event.get("siklus") or {}).get("_id", "")) or SiklusLaporanRepo.get_or_create_current_cycle()
    categories = KategoriBencanaRepo.list_all()
    provinces = MasterWilayahRepo.list_by_level("PROVINSI")
    context = _base_context(request, active_menu="dashboard", current_cycle=active_cycle)
    context.update(
        {
            "event": event,
            "categories": categories,
            "provinces": provinces,
        }
    )
    return render(request, "dashboard/detail.html", context)


@login_required_sanity
def disaster_history(request):
    """Arsip / Riwayat Bencana lintas siklus dari Sanity CMS."""
    active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()
    all_events = KejadianBencanaRepo.list_all()
    categories = KategoriBencanaRepo.list_all()
    all_cycles = SiklusLaporanRepo.list_all()
    provinces = MasterWilayahRepo.list_by_level("PROVINSI")

    q = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "TERVERIFIKASI").upper()
    kategori_filter = request.GET.get("kategori", "").strip()
    provinsi_filter = request.GET.get("provinsi", "").strip()
    cycle_filter = request.GET.get("cycle", "").strip()

    filtered = list(all_events)
    if status_filter in ("PENDING", "TERVERIFIKASI", "HOAKS"):
        filtered = [e for e in filtered if e["status_verifikasi"] == status_filter]
    if kategori_filter:
        filtered = [e for e in filtered if (e.get("kategori") or {}).get("_id") == kategori_filter]
    if provinsi_filter:
        filtered = [e for e in filtered if provinsi_filter.lower() in e["provinsi_nama"].lower()]
    if cycle_filter:
        filtered = [e for e in filtered if (e.get("siklus") or {}).get("kode_siklus") == cycle_filter]
    if q:
        ql = q.lower()
        filtered = [
            e
            for e in filtered
            if ql in e["kode_kejadian"].lower()
            or ql in e["jenis_bencana"].lower()
            or ql in e["wilayah_hierarchy"].lower()
            or any(ql in (b.get("judul") or "").lower() for b in e.get("berita_list") or [])
        ]

    chart_data = KejadianBencanaRepo.compute_dashboard_charts(filtered, categories)

    context = _base_context(request, active_menu="history", current_cycle=active_cycle)
    context.update(
        {
            "events": filtered,
            "categories": categories,
            "all_cycles": all_cycles,
            "provinces": provinces,
            "impact_stats": _aggregate_impacts(filtered),
            "chart_data_json": json.dumps(chart_data, ensure_ascii=False),
            "q": q,
            "status_filter": status_filter,
            "kategori_filter": kategori_filter,
            "provinsi_filter": provinsi_filter,
            "cycle_filter": cycle_filter,
        }
    )
    return render(request, "dashboard/history.html", context)


# ==============================================================================
# API WILAYAH KEMENDAGRI (SEARCHABLE DROPDOWN KAB/KOTA & KECAMATAN)
# & EKSPOR REKAP BERITA PENDING KE WHATSAPP
# ==============================================================================
@login_required_sanity
@require_GET
def api_wilayah_options(request):
    """
    Mengembalikan daftar Kabupaten/Kota (514) atau Kecamatan (~7.278) resmi Kemendagri/BPS
    untuk searchable dropdown pada form Tambah Kejadian Manual & Verifikasi/Koreksi.
    """
    level = (request.GET.get("level") or "kab_kota").strip().lower()
    provinsi_param = (request.GET.get("provinsi") or "").strip()
    kab_kode_param = (request.GET.get("kab_kota") or "").strip()
    kab_text_param = (request.GET.get("kab_kota_text") or "").strip()
    query = (request.GET.get("q") or "").strip().lower()

    matcher = get_kemendagri_matcher()
    prov_code = provinsi_param.removeprefix("wilayah-").replace("-", ".").strip() if provinsi_param else ""
    if prov_code and prov_code not in matcher.provinsis_by_code:
        prov_doc = MasterWilayahRepo.get_by_id(provinsi_param)
        if prov_doc:
            prov_code = (prov_doc.get("id_wilayah") or "").split(".")[0].strip()

    if level == "kab_kota":
        if prov_code:
            raw_items = matcher.list_kab_kota_by_prov(prov_code)
        else:
            raw_items = sorted(
                (
                    {
                        "kode": row.get("kab_kota_kode", ""),
                        "nama": row.get("kab_kota_nama", ""),
                        "provinsi_kode": row.get("provinsi_kode", ""),
                        "provinsi_nama": row.get("provinsi_nama", ""),
                    }
                    for row in matcher.kab_by_code.values()
                    if row.get("kab_kota_kode") and row.get("kab_kota_nama")
                ),
                key=lambda item: item["nama"],
            )

        items = [
            {
                "kode": item["kode"],
                "nama": item["nama"],
                "provinsi_kode": item["provinsi_kode"],
                "provinsi_nama": item["provinsi_nama"],
                "provinsi_id": make_id("wilayah", item["provinsi_kode"]) if item.get("provinsi_kode") else "",
            }
            for item in raw_items
        ]
        if query:
            alias_target = (LANDMARK_TO_KAB.get(query) or "").lower()
            items = [
                it
                for it in items
                if query in it["nama"].lower()
                or query in it["provinsi_nama"].lower()
                or query in it["kode"].lower()
                or (alias_target and it["nama"].lower() == alias_target)
            ]
        if not prov_code:
            items = items[:80]
        return JsonResponse({"status": "success", "level": "kab_kota", "items": items})

    if level == "kecamatan":
        kab_code = kab_kode_param.removeprefix("wilayah-").replace("-", ".").strip()
        if not kab_code and kab_text_param:
            kab_code = matcher.find_kab_kota_code(prov_code, kab_text_param)
        raw_items = matcher.list_kecamatan_by_kab_kota(kab_code) if kab_code else []
        items = [
            {
                "kode": item["kode"],
                "nama": item["nama"],
                "kab_kota_kode": item["kab_kota_kode"],
                "kab_kota_nama": item["kab_kota_nama"],
                "provinsi_kode": item["provinsi_kode"],
                "provinsi_nama": item["provinsi_nama"],
                "provinsi_id": make_id("wilayah", item["provinsi_kode"]) if item.get("provinsi_kode") else "",
            }
            for item in raw_items
        ]
        if query:
            items = [
                it
                for it in items
                if query in it["nama"].lower() or query in it["kode"].lower()
            ]
        return JsonResponse(
            {
                "status": "success",
                "level": "kecamatan",
                "kab_kota_kode": kab_code,
                "items": items,
            }
        )

    return JsonResponse({"status": "error", "message": "Parameter level tidak valid."}, status=400)


@roles_required(ROLE_VERIFIKATOR, ROLE_PENYUSUN)
@require_GET
def export_pending_wa(request):
    """Menarik rekapitulasi berita belum terverifikasi (PENDING) menjadi format laporan WhatsApp."""
    active_cycle, _, _, _ = _resolve_active_cycle(request)
    all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    pending_events = [e for e in all_cycle_events if e.get("status_verifikasi") == "PENDING"]

    filter_parts: list[str] = []
    if request.GET.get("use_filter") == "1":
        q = request.GET.get("q", "").strip()
        prov = request.GET.get("provinsi", "").strip()
        kat = request.GET.get("kategori", "").strip()
        if q:
            ql = q.lower()
            pending_events = [
                e
                for e in pending_events
                if ql in e["kode_kejadian"].lower()
                or ql in e["jenis_bencana"].lower()
                or ql in e["wilayah_hierarchy"].lower()
                or any(ql in (b.get("judul", "") + " " + b.get("isi_ringkas", "")).lower() for b in e.get("berita_list") or [])
            ]
            filter_parts.append(f"Kata kunci '{q}'")
        if prov:
            pl = prov.lower()
            pending_events = [e for e in pending_events if pl in e["provinsi_nama"].lower()]
            filter_parts.append(f"Provinsi {prov}")
        if kat:
            pending_events = [
                e
                for e in pending_events
                if (e.get("kategori") or {}).get("_id") == kat or e["jenis_bencana"].lower() == kat.lower()
            ]
            kat_doc = KategoriBencanaRepo.get_by_id(kat)
            kat_label = (kat_doc or {}).get("nama_kategori") or kat
            filter_parts.append(f"Kategori {kat_label}")

    filter_note = ", ".join(filter_parts)
    text_output = format_wa_pending_recap(
        pending_events,
        active_cycle,
        kop_config=PengaturanRepo.get_kop_config(),
        filter_note=filter_note,
    )
    return JsonResponse(
        {
            "status": "success",
            "count": len(pending_events),
            "cycle": active_cycle["kode_siklus"],
            "filter_note": filter_note,
            "text": text_output,
        }
    )


# ==============================================================================
# API & AKSI VERIFIKASI (KHUSUS PETUGAS VERIFIKASI & ADMINISTRATOR)
# ==============================================================================
def _resolve_wilayah_submission(
    request,
    *,
    fallback_wilayah_id: str = "",
) -> tuple[str, str | None, str | None]:
    """
    Memproses input lokasi dari form (Provinsi dropdown + searchable dropdown Kab/Kota & Kecamatan).
    Memetakan ke dokumen masterWilayah Kemendagri (38 prov / 514 kab-kota / 7.278 kec) bila cocok,
    sambil tetap mempertahankan teks kustom/multi-kecamatan bila diisi manual.
    """
    provinsi_id = request.POST.get("provinsi_id", "").strip()
    has_text_fields = ("kab_kota_text" in request.POST) or ("kecamatan_text" in request.POST)

    if not has_text_fields:
        legacy_id = (
            request.POST.get("kecamatan_id")
            or request.POST.get("kab_kota_id")
            or provinsi_id
            or fallback_wilayah_id
        ).strip()
        return legacy_id, None, None

    kab_text = request.POST.get("kab_kota_text", "").strip()
    kec_text = request.POST.get("kecamatan_text", "").strip()
    kab_kode = request.POST.get("kab_kota_kode", "").strip()
    kec_kode = request.POST.get("kecamatan_kode", "").strip()

    matcher = get_kemendagri_matcher()
    prov_code = ""
    if provinsi_id:
        candidate_code = provinsi_id.removeprefix("wilayah-").strip()
        if candidate_code in matcher.provinsis_by_code:
            prov_code = candidate_code
        else:
            prov_doc = MasterWilayahRepo.get_by_id(provinsi_id)
            if prov_doc:
                prov_code = (prov_doc.get("id_wilayah") or "").split(".")[0].strip()

    if not prov_code and kab_kode and "." in kab_kode:
        inferred_prov = kab_kode.split(".")[0].strip()
        if inferred_prov in matcher.provinsis_by_code:
            prov_code = inferred_prov

    if not kab_text and kab_kode and kab_kode in matcher.kab_by_code:
        kab_text = matcher.kab_by_code[kab_kode].get("kab_kota_nama", "")
    if not kec_text and kec_kode and kec_kode in matcher.kecamatan_by_code:
        kec_text = matcher.kecamatan_by_code[kec_kode].get("kecamatan_nama", "")

    resolved = matcher.resolve_manual_wilayah(
        provinsi_code=prov_code,
        kab_kota_text=kab_text or kab_kode,
        kecamatan_text=kec_text or kec_kode,
    )
    target_wilayah_id = ""
    if resolved and resolved.get("row"):
        target_wilayah_id = (
            MasterWilayahRepo.ensure_from_kemendagri_row(resolved["row"], resolved["matched_level"]) or ""
        )
        if resolved.get("kab_kota"):
            kab_text = resolved["kab_kota"]
        if resolved.get("matched_level") == "KECAMATAN" and resolved.get("kecamatan"):
            kec_text = resolved["kecamatan"]

    if not target_wilayah_id:
        target_wilayah_id = provinsi_id or (make_id("wilayah", prov_code) if prov_code else "") or fallback_wilayah_id

    return target_wilayah_id, kab_text, kec_text


@roles_required(ROLE_VERIFIKATOR)
@require_GET
def get_event_json(request, event_id: str):
    event = KejadianBencanaRepo.get_by_id(event_id)
    if not event:
        return JsonResponse({"status": "error", "message": "Kejadian tidak ditemukan."}, status=404)

    wilayah = event.get("wilayah") or {}
    wil_parts = extract_wilayah_parts(
        wilayah,
        kab_kota_text=event.get("kab_kota_text"),
        kecamatan_text=event.get("kecamatan_text"),
    )
    prov_id = wil_parts["provinsi_id"]
    prov_nama = wil_parts["provinsi_nama"]
    kab_id = wil_parts["kab_kota_id"]
    kab_nama = wil_parts["kab_kota_nama"]
    kec_id = wil_parts["kecamatan_id"]
    kec_nama = wil_parts["kecamatan_nama"]

    has_saved_kab = event.get("kab_kota_text") is not None
    has_saved_kec = event.get("kecamatan_text") is not None

    auto_filled_fields: list[str] = []
    if (not has_saved_kab and not kab_nama) or (not has_saved_kec and not kec_nama) or not prov_id:
        news_loc = get_kemendagri_matcher().extract_location_from_articles(
            event.get("berita_list") or [],
            provinsi_hint=prov_nama,
            kab_hint=kab_nama,
        )
        if not prov_id and news_loc.get("provinsi_kode"):
            prov_id = make_id("wilayah", news_loc["provinsi_kode"])
            prov_nama = news_loc.get("provinsi_nama") or prov_nama
        if not has_saved_kab and not kab_nama and news_loc.get("kab_kota_nama"):
            news_prov_id = make_id("wilayah", news_loc["provinsi_kode"]) if news_loc.get("provinsi_kode") else ""
            if not prov_id or not news_prov_id or news_prov_id == prov_id:
                kab_nama = news_loc["kab_kota_nama"]
                auto_filled_fields.append("Kabupaten/Kota")
                if not prov_id and news_prov_id:
                    prov_id = news_prov_id
                    prov_nama = news_loc.get("provinsi_nama") or prov_nama
        if not has_saved_kec and not kec_nama and news_loc.get("kecamatan_nama"):
            kec_nama = news_loc["kecamatan_nama"]
            auto_filled_fields.append("Kecamatan")

    if auto_filled_fields:
        auto_filled_note = f"{' & '.join(auto_filled_fields)} terisi otomatis dari teks berita (dapat dicari/diubah melalui dropdown)."
    elif not event.get("is_manual_entry") and (kab_nama or kec_nama) and not (has_saved_kab or has_saved_kec):
        present_labels = [lbl for lbl, val in (("Kabupaten/Kota", kab_nama), ("Kecamatan", kec_nama)) if val]
        auto_filled_note = f"{' & '.join(present_labels)} terisi otomatis dari informasi berita (dapat dicari/diubah melalui dropdown)."
    elif not kab_nama and not kec_nama:
        auto_filled_note = "Lokasi spesifik belum terdeteksi dari berita; pilih atau ketik untuk mencari Kabupaten/Kota dan Kecamatan."
    else:
        auto_filled_note = ""

    matcher = get_kemendagri_matcher()
    prov_code = prov_id.removeprefix("wilayah-").replace("-", ".").strip() if prov_id else ""
    kab_kode = kab_id.removeprefix("wilayah-").replace("-", ".").strip() if kab_id else ""
    if (not kab_kode or kab_kode not in matcher.kab_by_code) and kab_nama:
        kab_kode = matcher.find_kab_kota_code(prov_code, kab_nama)
    if not prov_id and kab_kode and "." in kab_kode:
        prov_code = kab_kode.split(".")[0]
        prov_id = make_id("wilayah", prov_code)
    kec_kode = kec_id.removeprefix("wilayah-").replace("-", ".").strip() if kec_id else ""
    if (not kec_kode or kec_kode not in matcher.kecamatan_by_code) and kec_nama and kab_kode:
        resolved_kec = matcher.resolve_manual_wilayah(
            provinsi_code=prov_code,
            kab_kota_text=kab_nama or kab_kode,
            kecamatan_text=kec_nama,
        )
        if resolved_kec and resolved_kec.get("matched_level") == "KECAMATAN":
            kec_kode = resolved_kec.get("id_wilayah") or ""

    lead = event.get("lead_article") or {}
    return JsonResponse(
        {
            "id": event["_id"],
            "kode_kejadian": event["kode_kejadian"],
            "kategori_id": (event.get("kategori") or {}).get("_id", ""),
            "jenis_bencana": event["jenis_bencana"],
            "status_verifikasi": event["status_verifikasi"],
            "is_isu_bantuan": event.get("is_isu_bantuan", False),
            "is_manual_entry": event.get("is_manual_entry", False),
            "waktu_kejadian_text": event.get("waktu_kejadian_text", ""),
            "waktu_kejadian_riil": event.get("waktu_kejadian_riil", ""),
            "wilayah": {
                "id": wilayah.get("_id", ""),
                "hierarchy": event["wilayah_hierarchy"],
                "provinsi_id": prov_id,
                "provinsi_nama": prov_nama,
                "kab_kota_id": kab_id,
                "kab_kota_kode": kab_kode,
                "kab_kota_nama": kab_nama,
                "kecamatan_id": kec_id,
                "kecamatan_kode": kec_kode,
                "kecamatan_nama": kec_nama,
                "auto_filled_note": auto_filled_note,
            },
            "dampak_korban": event["dampak_korban"],
            "dampak_kerusakan": event["dampak_kerusakan"],
            "upaya": sanitize_operational_text(event.get("upaya", "")),
            "kondisi_mutakhir": sanitize_operational_text(event.get("kondisi_mutakhir", "")),
            "ada_update_baru": bool(event.get("ada_update_baru")),
            "lead_article": {
                "judul": lead.get("judul", ""),
                "nama_portal": lead.get("nama_portal", ""),
                "url_artikel": lead.get("url_artikel", ""),
                "isi_ringkas": lead.get("isi_ringkas", ""),
            },
            "is_locked": bool((event.get("siklus") or {}).get("is_locked")),
        }
    )


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def create_manual_event(request):
    user = request.sanity_user
    cycle_id = request.POST.get("siklus_id", "").strip()
    current_cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()
    if not current_cycle:
        current_cycle = SiklusLaporanRepo.get_or_create_current_cycle()

    if current_cycle.get("is_locked"):
        return JsonResponse(
            {"status": "error", "message": f"Siklus {current_cycle['kode_siklus']} terkunci (Read-Only)."},
            status=403,
        )

    kategori_id = request.POST.get("kategori_id", "").strip()
    wilayah_id, kab_kota_text, kecamatan_text = _resolve_wilayah_submission(request)

    judul = request.POST.get("judul", "").strip()
    kronologi = request.POST.get("kronologi", "").strip()
    nama_sumber = request.POST.get("nama_sumber", "Radio / Telepon Satgas BPBD").strip()
    status_awal = request.POST.get("status_verifikasi", "TERVERIFIKASI").upper()
    if status_awal not in ("PENDING", "TERVERIFIKASI", "HOAKS"):
        status_awal = "TERVERIFIKASI"

    if not kategori_id or not wilayah_id or not judul:
        return JsonResponse(
            {"status": "error", "message": "Kategori bencana, lokasi wilayah, dan judul kejadian wajib diisi."},
            status=400,
        )

    waktu_text = request.POST.get("waktu_kejadian_text", "").strip()
    now = now_wib()
    if not waktu_text:
        waktu_text = now.strftime("%d/%m/%Y %H:%M WIB")

    aid_info = detect_aid_issue(f"{judul} {kronologi}")
    is_isu_bantuan = request.POST.get("is_isu_bantuan") == "on" or (
        bool(aid_info.get("is_issue") or aid_info.get("is_aid_issue"))
        if isinstance(aid_info, dict)
        else bool(aid_info)
    )

    custom_kode = request.POST.get("kode_kejadian", "").strip()
    if custom_kode:
        if KejadianBencanaRepo.exists_kode_kejadian(custom_kode):
            return JsonResponse(
                {"status": "error", "message": f"Kode kejadian '{custom_kode}' sudah digunakan oleh kejadian lain."},
                status=400,
            )
        kode_kejadian = custom_kode
    else:
        cat_doc = KategoriBencanaRepo.get_by_id(kategori_id) or {}
        kat_code = re.sub(r"[^A-Za-z0-9]+", "", (cat_doc.get("nama_kategori") or "GEN").upper())[:4]
        wil_code = wilayah_id.removeprefix("wilayah-").replace("-", ".")
        kode_kejadian = KejadianBencanaRepo.next_kode_kejadian(
            current_cycle["kode_siklus"],
            wilayah_code=wil_code,
            kategori_code=kat_code,
        )

    dampak_korban, dampak_kerusakan = _parse_impact_payload(request)
    upaya_clean = sanitize_operational_text(request.POST.get("upaya", ""))
    kondisi_clean = sanitize_operational_text(request.POST.get("kondisi_mutakhir", ""))
    if status_awal == "TERVERIFIKASI":
        if not upaya_clean:
            upaya_clean = "TRC BPBD setempat melakukan kaji cepat dan koordinasi penanganan darurat."
        if not kondisi_clean:
            kondisi_clean = "Situasi dalam pemantauan Pusdalops BPBD setempat."

    ev_doc = KejadianBencanaRepo.create_event(
        kode_kejadian=kode_kejadian,
        siklus_id=current_cycle["_id"],
        wilayah_id=wilayah_id,
        kategori_id=kategori_id,
        waktu_kejadian_riil=now.isoformat(),
        waktu_kejadian_text=waktu_text,
        kab_kota_text=kab_kota_text,
        kecamatan_text=kecamatan_text,
        dampak_korban=dampak_korban,
        dampak_kerusakan=dampak_kerusakan,
        upaya=upaya_clean,
        kondisi_mutakhir=kondisi_clean,
        status_verifikasi=status_awal,
        is_manual_entry=True,
        is_isu_bantuan=is_isu_bantuan,
        created_by_id=user["_id"],
    )

    BeritaBencanaRepo.create(
        kejadian_id=ev_doc["_id"],
        judul=judul,
        url_artikel="https://pusdalops.bnpb.go.id/entri-manual",
        nama_portal=nama_sumber,
        isi_ringkas=kronologi or judul,
        waktu_terbit=now.isoformat(),
        similarity_score=1.0,
        is_master_source=True,
    )

    LogAuditRepo.record(
        kejadian_id=ev_doc["_id"],
        pengguna_id=user["_id"],
        jenis_aksi="ENTRI_MANUAL",
        shift=user.get("shift", "PAGI"),
        status_sebelum="NEW_MANUAL",
        status_sesudah=status_awal,
        kontak_bpbd_dihubungi=nama_sumber,
        catatan=f"Entri manual kejadian bencana oleh {user['nama']}.",
    )

    synced_lb = False
    if status_awal == "TERVERIFIKASI":
        synced_lb = _sync_verified_event_to_logbook(ev_doc["_id"], user)

    extra_msg = " dan otomatis masuk ke Logbook." if synced_lb else "."
    return JsonResponse(
        {
            "status": "success",
            "event_id": ev_doc["_id"],
            "kode_kejadian": kode_kejadian,
            "synced_to_logbook": synced_lb,
            "message": f"Kejadian manual {kode_kejadian} berhasil dicatat ke arsip siklus{extra_msg}",
        }
    )


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def update_verification(request, event_id: str):
    """Memverifikasi informasi kejadian & <<Extend>> Mengoreksi data kejadian (tercatat di Log Audit)."""
    user = request.sanity_user
    event = KejadianBencanaRepo.get_by_id(event_id)
    if not event:
        return JsonResponse({"status": "error", "message": "Kejadian tidak ditemukan."}, status=404)

    if (event.get("siklus") or {}).get("is_locked"):
        return JsonResponse(
            {"status": "error", "message": "Siklus terkunci (Read-Only). Hubungi Administrator untuk Emergency Unlock."},
            status=403,
        )

    old_status = event["status_verifikasi"]
    new_status = request.POST.get("status_verifikasi", old_status).upper()
    if new_status not in ("PENDING", "TERVERIFIKASI", "HOAKS"):
        new_status = old_status

    catatan = request.POST.get("catatan_konfirmasi", "").strip()
    kontak_bpbd = request.POST.get("kontak_bpbd", "").strip()

    if new_status == "HOAKS" and not catatan:
        return JsonResponse(
            {"status": "error", "message": "Alasan bantahan / klarifikasi wajib diisi jika status ditetapkan HOAKS."},
            status=400,
        )

    new_kode = request.POST.get("kode_kejadian", "").strip()
    if new_kode and new_kode != event["kode_kejadian"]:
        if KejadianBencanaRepo.exists_kode_kejadian(new_kode, exclude_id=event["_id"]):
            return JsonResponse(
                {"status": "error", "message": f"Kode kejadian '{new_kode}' sudah digunakan oleh kejadian lain."},
                status=400,
            )

    dampak_korban, dampak_kerusakan = _parse_impact_payload(request)
    upaya_clean = sanitize_operational_text(request.POST.get("upaya", ""))
    kondisi_clean = sanitize_operational_text(request.POST.get("kondisi_mutakhir", ""))
    if new_status == "TERVERIFIKASI":
        if not upaya_clean:
            upaya_clean = "BPBD setempat melakukan kaji cepat dan koordinasi penanganan darurat di lokasi kejadian."
        if not kondisi_clean:
            kondisi_clean = "Situasi dalam pemantauan Pusdalops BPBD setempat."

    patch_fields: dict[str, Any] = {
        "status_verifikasi": new_status,
        "waktu_kejadian_text": request.POST.get("waktu_kejadian_text", event.get("waktu_kejadian_text", "")).strip(),
        "is_isu_bantuan": request.POST.get("is_isu_bantuan") == "on",
        "dampak_korban": dampak_korban,
        "dampak_kerusakan": dampak_kerusakan,
        "upaya": upaya_clean,
        "kondisi_mutakhir": kondisi_clean,
        "ada_update_baru": False,
    }
    if new_kode and new_kode != event["kode_kejadian"]:
        patch_fields["kode_kejadian"] = new_kode

    wilayah_id, kab_kota_text, kecamatan_text = _resolve_wilayah_submission(
        request,
        fallback_wilayah_id=(event.get("wilayah") or {}).get("_id", ""),
    )
    if wilayah_id:
        patch_fields["wilayah"] = ref(wilayah_id)
    if kab_kota_text is not None:
        patch_fields["kab_kota_text"] = kab_kota_text
    if kecamatan_text is not None:
        patch_fields["kecamatan_text"] = kecamatan_text

    kategori_id = request.POST.get("kategori_id", "").strip()
    if kategori_id:
        patch_fields["kategori"] = ref(kategori_id)

    KejadianBencanaRepo.update_event(event["_id"], patch_fields)

    jenis_aksi = "VERIFIKASI" if old_status != new_status else "KOREKSI_DATA"
    LogAuditRepo.record(
        kejadian_id=event["_id"],
        pengguna_id=user["_id"],
        jenis_aksi=jenis_aksi,
        shift=user.get("shift", "PAGI"),
        status_sebelum=old_status,
        status_sesudah=new_status,
        kontak_bpbd_dihubungi=kontak_bpbd,
        catatan=catatan or f"Pembaruan metadata & data dampak lapangan ({jenis_aksi}).",
    )

    synced_lb = False
    removed_lb = False
    if new_status == "TERVERIFIKASI":
        synced_lb = _sync_verified_event_to_logbook(event["_id"], user)
    else:
        removed_lb = _remove_event_from_logbook(event["_id"], user)

    if synced_lb:
        extra_msg = " & otomatis masuk ke Logbook."
    elif removed_lb:
        extra_msg = " & otomatis dikeluarkan dari Logbook."
    else:
        extra_msg = "."
    return JsonResponse(
        {
            "status": "success",
            "synced_to_logbook": synced_lb,
            "removed_from_logbook": removed_lb,
            "message": f"{event['kode_kejadian']} berhasil diperbarui ({new_status}){extra_msg}",
        }
    )


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def quick_status_change(request, event_id: str):
    user = request.sanity_user
    event = KejadianBencanaRepo.get_by_id(event_id)
    if not event:
        return JsonResponse({"status": "error", "message": "Kejadian tidak ditemukan."}, status=404)

    if (event.get("siklus") or {}).get("is_locked"):
        return JsonResponse({"status": "error", "message": "Siklus terkunci (Read-Only)."}, status=403)

    new_status = request.POST.get("status", "").upper()
    if new_status not in ("PENDING", "TERVERIFIKASI", "HOAKS"):
        return JsonResponse({"status": "error", "message": "Status tidak valid."}, status=400)

    old_status = event["status_verifikasi"]
    synced_lb = False
    removed_lb = False
    if old_status != new_status:
        KejadianBencanaRepo.update_event(event["_id"], {"status_verifikasi": new_status})
        LogAuditRepo.record(
            kejadian_id=event["_id"],
            pengguna_id=user["_id"],
            jenis_aksi="VERIFIKASI",
            shift=user.get("shift", "PAGI"),
            status_sebelum=old_status,
            status_sesudah=new_status,
            catatan=f"Perubahan status cepat dari {old_status} ke {new_status}.",
        )
        if new_status == "TERVERIFIKASI":
            synced_lb = _sync_verified_event_to_logbook(event["_id"], user)
        else:
            removed_lb = _remove_event_from_logbook(event["_id"], user)
    return JsonResponse(
        {
            "status": "success",
            "new_status": new_status,
            "synced_to_logbook": synced_lb,
            "removed_from_logbook": removed_lb,
        }
    )


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def merge_events(request):
    user = request.sanity_user
    primary_id = request.POST.get("primary_event_id", "").strip()
    duplicate_id = request.POST.get("duplicate_event_id", "").strip()

    if not primary_id or not duplicate_id or primary_id == duplicate_id:
        return JsonResponse({"status": "error", "message": "Pilih dua kejadian yang berbeda untuk digabung."}, status=400)

    primary = KejadianBencanaRepo.get_by_id(primary_id)
    duplicate = KejadianBencanaRepo.get_by_id(duplicate_id)
    if not primary or not duplicate:
        return JsonResponse({"status": "error", "message": "Salah satu kejadian tidak ditemukan."}, status=404)

    if (primary.get("siklus") or {}).get("is_locked"):
        return JsonResponse({"status": "error", "message": "Siklus terkunci (Read-Only)."}, status=403)

    dup_berita_ids = [b["_id"] for b in (duplicate.get("berita_list") or [])]
    BeritaBencanaRepo.reassign_to_event(dup_berita_ids, primary["_id"])

    if duplicate.get("is_isu_bantuan") and not primary.get("is_isu_bantuan"):
        KejadianBencanaRepo.update_event(primary["_id"], {"is_isu_bantuan": True})

    LogAuditRepo.record(
        kejadian_id=primary["_id"],
        pengguna_id=user["_id"],
        jenis_aksi="MERGE_BERITA",
        shift=user.get("shift", "PAGI"),
        status_sebelum=primary["status_verifikasi"],
        status_sesudah=primary["status_verifikasi"],
        catatan=f"Menggabungkan {len(dup_berita_ids)} berita susulan dari {duplicate['kode_kejadian']} ke {primary['kode_kejadian']}.",
    )

    # Hapus audit log milik duplicate agar referensi tidak menggantung, lalu hapus duplicate
    dup_audit_ids = [l["_id"] for l in (duplicate.get("audit_logs") or [])]
    if dup_audit_ids:
        from apps.sanity_client.client import get_sanity_client

        get_sanity_client().mutate([{"delete": {"id": aid}} for aid in dup_audit_ids])
    KejadianBencanaRepo.delete_event(duplicate["_id"])

    return JsonResponse(
        {
            "status": "success",
            "message": f"Berhasil menggabungkan {duplicate['kode_kejadian']} ke dalam {primary['kode_kejadian']}.",
        }
    )


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def delete_event_view(request, event_id: str):
    """Menghapus permanen kejadian bencana beserta berita & log audit terkait dari antrean verifikasi."""
    event = KejadianBencanaRepo.get_by_id(event_id)
    next_url = request.POST.get("next", "").strip()
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = "/verifikasi/"

    if not event:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": "Kejadian tidak ditemukan."}, status=404)
        messages.error(request, "Kejadian yang akan dihapus tidak ditemukan.")
        return redirect(next_url)

    if (event.get("siklus") or {}).get("is_locked"):
        msg = "Siklus sudah terkunci (Read-Only). Kejadian tidak dapat dihapus."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": msg}, status=403)
        messages.error(request, msg)
        return redirect(next_url)

    kode = event.get("kode_kejadian") or event["_id"]
    try:
        KejadianBencanaRepo.delete_event(event["_id"])
    except SanityError as exc:
        msg = f"Gagal menghapus kejadian {kode}: {exc}"
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": msg}, status=502)
        messages.error(request, msg)
        return redirect(next_url)

    msg = f"Kejadian {kode} berhasil dihapus permanen."
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"status": "success", "message": msg})
    messages.success(request, msg)
    return redirect(next_url)


@roles_required(ROLE_VERIFIKATOR)
@require_POST
def sync_now(request):
    """Memicu scraping langsung BMKG + Google News RSS lalu deduplikasi & simpan ke Sanity."""
    try:
        result = run_live_ingestion_to_sanity(max_new_events=8, trigger_source="manual")
        code = 403 if result.get("status") == "locked" else 200
        return JsonResponse(result, status=code)
    except Exception as exc:
        return JsonResponse({"status": "error", "message": f"Gagal sinkronisasi: {exc}"}, status=500)


@csrf_exempt
def cron_sync_now(request):
    """
    Endpoint khusus penarikan otomatis berkala (GitHub Actions / Vercel Cron / cron-job.org).
    Otorisasi memakai header 'Authorization: Bearer <CRON_SECRET>' atau 'X-Cron-Secret'.
    """
    if request.method not in ("GET", "POST"):
        return JsonResponse({"status": "error", "message": "Method tidak diizinkan."}, status=405)

    expected = (getattr(settings, "CRON_SECRET", "") or "").strip()
    if not expected:
        return JsonResponse(
            {"status": "error", "message": "CRON_SECRET belum dikonfigurasi pada environment server."},
            status=503,
        )

    auth_header = (request.headers.get("Authorization") or "").strip()
    provided = ""
    if auth_header.lower().startswith("bearer "):
        provided = auth_header[7:].strip()
    if not provided:
        provided = (request.headers.get("X-Cron-Secret") or "").strip()

    if not provided or not hmac.compare_digest(provided, expected):
        return JsonResponse({"status": "error", "message": "Token cron tidak valid."}, status=401)

    try:
        result = run_live_ingestion_to_sanity(max_new_events=8, trigger_source="cron")
        code = 403 if result.get("status") == "locked" else 200
        return JsonResponse(result, status=code)
    except Exception as exc:
        return JsonResponse({"status": "error", "message": f"Gagal cron sinkronisasi: {exc}"}, status=500)


# ==============================================================================
# AKTOR 2A: PENYUSUNAN LOGBOOK HARIAN (CATATAN HARIAN / LOG BOOK PUSDALOPS BNPB)
# ==============================================================================
_ID_DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
_ID_MONTHS = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def _format_id_date(dt: datetime.datetime | None) -> str:
    if not dt:
        return "-"
    return f"{dt.day} {_ID_MONTHS[dt.month]} {dt.year}"


def _format_id_day(dt: datetime.datetime | None) -> str:
    if not dt:
        return "-"
    return _ID_DAYS[dt.weekday()]


def _event_to_logbook_entry(ev: dict[str, Any], user_name: str = "") -> dict[str, str]:
    lead = ev.get("lead_article") or {}
    waktu = ev.get("waktu_kejadian_text") or "-"
    jenis = ev.get("jenis_bencana") or "Bencana"
    waktu_jenis = f"{waktu}\n{jenis}\n({ev.get('kode_kejadian', '-')})"

    wilayah_raw = ev.get("wilayah_hierarchy") or "Wilayah Nasional"
    wilayah_parts = [p.strip() for p in wilayah_raw.split(",") if p.strip()]
    if len(wilayah_parts) >= 2:
        lokasi = f"Prov. {wilayah_parts[-1]}\n" + "\n".join(wilayah_parts[:-1])
    else:
        lokasi = wilayah_raw

    korban_text = format_korban_text(ev, bullet="•")
    materiil_text = format_kerusakan_text(ev, bullet="•")

    dampak = f"Korban Jiwa:\n{korban_text}\n\nKerugian Materiil:\n{materiil_text}"

    kronologi = lead.get("isi_ringkas") or lead.get("judul") or "-"
    upaya = sanitize_operational_text(
        ev.get("upaya"),
        default="BPBD setempat melakukan asesmen cepat, kaji cepat, dan koordinasi penanganan darurat.",
    )
    status_darurat = "Dalam pemantauan Pusdalops BNPB / BPBD."
    unsur = "BPBD, TNI, Polri, Relawan, dan Masyarakat."
    kondisi = sanitize_operational_text(
        ev.get("kondisi_mutakhir"),
        default="Situasi kondusif dalam pemantauan.",
    )
    berita_list = ev.get("berita_list") or []
    links = [b.get("url_artikel", "") for b in berita_list if b.get("url_artikel")][:2]
    dok_link = "\n".join(links) if links else "Dokumentasi lapangan melalui BPBD setempat"

    keterangan = (
        f"Kronologi:\n{kronologi}\n\n"
        f"Upaya:\n• {upaya}\n\n"
        f"Status:\n• {status_darurat}\n\n"
        f"Unsur yang terlibat:\n• {unsur}\n\n"
        f"Kondisi Mutakhir:\n• {kondisi}\n\n"
        f"Dokumentasi:\n{dok_link}"
    )

    portals = sorted({b.get("nama_portal", "") for b in berita_list if b.get("nama_portal")})
    portal_str = ", ".join(portals) if portals else "Pusdalops BPBD"
    inputter = user_name or (ev.get("created_by") or {}).get("nama") or "Petugas Piket"
    sumber_informasi = (
        f"Pusdalops BPBD / {portal_str}\nvia WA / Tlp.\n\n"
        f"Dokumentasi Informasi:\n{dok_link}\n\n"
        f"Diinput oleh:\n{inputter}\n\n"
        f"Simampu: OK"
    )

    return {
        "kejadian_id": ev.get("_id", ""),
        "kode_kejadian": ev.get("kode_kejadian", ""),
        "waktu_jenis": waktu_jenis,
        "lokasi": lokasi,
        "dampak": dampak,
        "keterangan": keterangan,
        "sumber_informasi": sumber_informasi,
    }


def _sync_verified_event_to_logbook(event_id: str, user: dict[str, Any]) -> bool:
    """
    Otomatis memasukkan kejadian yang baru diverifikasi (TERVERIFIKASI)
    ke dalam Logbook Harian siklus terkait (membuat DRAFT logbook jika belum ada).
    """
    try:
        ev = KejadianBencanaRepo.get_by_id(event_id)
        if not ev or ev.get("status_verifikasi") != "TERVERIFIKASI":
            return False

        cycle_ref = ev.get("siklus") or {}
        cycle_id = cycle_ref.get("_id")
        if not cycle_id:
            return False
        cycle = SiklusLaporanRepo.get_by_id(cycle_id)
        if not cycle:
            return False

        user_name = user.get("nama", "Petugas Piket")
        new_entry = _event_to_logbook_entry(ev, user_name=user_name)
        logbooks = LogbookHarianRepo.list_by_cycle(cycle["_id"])

        if logbooks:
            lb = logbooks[0]
            entries = _parse_json_list(lb.get("entries_json", "[]"))
            if any(isinstance(r, dict) and r.get("kejadian_id") == ev["_id"] for r in entries):
                return False
            entries.append(new_entry)
            seen: set[str] = set()
            unique_event_ids: list[str] = []
            for row in entries:
                kid = row.get("kejadian_id") if isinstance(row, dict) else ""
                if kid and kid not in seen:
                    seen.add(kid)
                    unique_event_ids.append(kid)

            LogbookHarianRepo.save_logbook(
                siklus_id=cycle["_id"],
                disusun_oleh_id=(lb.get("disusun_oleh") or {}).get("_id") or user["_id"],
                daftar_kejadian_ids=unique_event_ids,
                nomor_logbook=lb.get("nomor_logbook") or f"LOGBOOK-{cycle['kode_siklus'].replace('SIKLUS-', '')}-01",
                judul_logbook=lb.get("judul_logbook") or "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
                hari_periode=lb.get("hari_periode", ""),
                tanggal_periode=lb.get("tanggal_periode", ""),
                petugas_piket=lb.get("petugas_piket", ""),
                catatan_shift=lb.get("catatan_shift", ""),
                entries_json=json.dumps(entries, ensure_ascii=False),
                status_logbook=lb.get("status_logbook", "DRAFT"),
                doc_id=lb["_id"],
            )
            return True

        # Belum ada logbook pada siklus ini -> buat otomatis dengan semua kejadian terverifikasi
        buka_dt = cycle.get("waktu_buka_dt")
        tutup_dt = cycle.get("waktu_tutup_dt")
        hari_periode = (
            f"{_format_id_day(buka_dt)} (Pkl. 07.00 WIB) - {_format_id_day(tutup_dt)} (Pkl. 07.00 WIB)"
            if buka_dt and tutup_dt
            else "-"
        )
        tanggal_periode = (
            f"{_format_id_date(buka_dt)} - {_format_id_date(tutup_dt)}"
            if buka_dt and tutup_dt
            else cycle.get("range_display", "-")
        )
        all_users = PenggunaRepo.list_all()
        active_names = [u["nama"] for u in all_users if u.get("is_active", True) and u.get("nama")]
        if user_name and user_name not in active_names:
            active_names.insert(0, user_name)
        petugas_piket = "\n".join(active_names[:5])

        all_cycle_events = KejadianBencanaRepo.list_by_cycle(cycle["_id"])
        verified_events = [e for e in all_cycle_events if e.get("status_verifikasi") == "TERVERIFIKASI"]
        if not any(e["_id"] == ev["_id"] for e in verified_events):
            verified_events.append(ev)

        entries = [_event_to_logbook_entry(e, user_name=user_name) for e in verified_events]
        event_ids = [e["_id"] for e in verified_events]
        date_part = cycle["kode_siklus"].replace("SIKLUS-", "")

        LogbookHarianRepo.save_logbook(
            siklus_id=cycle["_id"],
            disusun_oleh_id=user["_id"],
            daftar_kejadian_ids=event_ids,
            nomor_logbook=f"LOGBOOK-{date_part}-01",
            judul_logbook="CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
            hari_periode=hari_periode,
            tanggal_periode=tanggal_periode,
            petugas_piket=petugas_piket,
            catatan_shift="",
            entries_json=json.dumps(entries, ensure_ascii=False),
            status_logbook="DRAFT",
        )
        return True
    except Exception:
        return False


def _remove_event_from_logbook(event_id: str, user: dict[str, Any]) -> bool:
    """
    Otomatis mengeluarkan kejadian dari Logbook Harian siklus terkait
    apabila status verifikasinya dikembalikan ke PENDING atau diubah menjadi HOAKS.
    """
    try:
        ev = KejadianBencanaRepo.get_by_id(event_id)
        if not ev:
            return False
        cycle_id = (ev.get("siklus") or {}).get("_id")
        if not cycle_id:
            return False

        logbooks = LogbookHarianRepo.list_by_cycle(cycle_id)
        if not logbooks:
            return False

        removed_any = False
        for lb in logbooks:
            entries = _parse_json_list(lb.get("entries_json", "[]"))
            new_entries = [
                row for row in entries
                if not (isinstance(row, dict) and row.get("kejadian_id") == ev["_id"])
            ]
            if len(new_entries) == len(entries):
                continue

            seen: set[str] = set()
            unique_event_ids: list[str] = []
            for row in new_entries:
                kid = row.get("kejadian_id") if isinstance(row, dict) else ""
                if kid and kid not in seen:
                    seen.add(kid)
                    unique_event_ids.append(kid)

            LogbookHarianRepo.save_logbook(
                siklus_id=cycle_id,
                disusun_oleh_id=(lb.get("disusun_oleh") or {}).get("_id") or user["_id"],
                daftar_kejadian_ids=unique_event_ids,
                nomor_logbook=lb.get("nomor_logbook", ""),
                judul_logbook=lb.get("judul_logbook") or "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
                hari_periode=lb.get("hari_periode", ""),
                tanggal_periode=lb.get("tanggal_periode", ""),
                petugas_piket=lb.get("petugas_piket", ""),
                catatan_shift=lb.get("catatan_shift", ""),
                entries_json=json.dumps(new_entries, ensure_ascii=False),
                status_logbook=lb.get("status_logbook", "DRAFT"),
                doc_id=lb["_id"],
            )
            removed_any = True
        return removed_any
    except Exception:
        return False


def _parse_json_list(raw: str) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def _parse_json_dict(raw: str) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


@roles_required(ROLE_PENYUSUN)
def logbook_workspace(request):
    """
    Halaman Penyusunan Logbook Harian (Catatan Harian / Log Book Bencana Pusdalops BNPB)
    khusus Petugas Penyusun Laporan (& Administrator).
    """
    user = request.sanity_user
    active_cycle, all_cycles, prev_cycle, next_cycle = _resolve_active_cycle(request)
    all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    verified_events = [e for e in all_cycle_events if e["status_verifikasi"] == "TERVERIFIKASI"]
    logbooks = LogbookHarianRepo.list_by_cycle(active_cycle["_id"])

    is_new = request.GET.get("new") == "1"
    selected_id = request.GET.get("logbook", "").strip()
    if is_new:
        active_logbook = None
    elif selected_id:
        active_logbook = next((lb for lb in logbooks if lb["_id"] == selected_id), None)
    else:
        active_logbook = logbooks[0] if logbooks else None

    buka_dt = active_cycle.get("waktu_buka_dt")
    tutup_dt = active_cycle.get("waktu_tutup_dt")
    default_hari = (
        f"{_format_id_day(buka_dt)} (Pkl. 07.00 WIB) - {_format_id_day(tutup_dt)} (Pkl. 07.00 WIB)"
        if buka_dt and tutup_dt
        else "-"
    )
    default_tanggal = (
        f"{_format_id_date(buka_dt)} - {_format_id_date(tutup_dt)}"
        if buka_dt and tutup_dt
        else active_cycle.get("range_display", "-")
    )
    default_hari_singkat = (
        f"{_format_id_day(buka_dt)}, {_format_id_date(buka_dt)}"
        if buka_dt
        else active_cycle.get("kode_siklus", "-")
    )

    date_part = active_cycle["kode_siklus"].replace("SIKLUS-", "")
    default_nomor = (
        active_logbook["nomor_logbook"]
        if active_logbook
        else f"LOGBOOK-{date_part}-{len(logbooks) + 1:02d}"
    )
    default_judul = (
        active_logbook.get("judul_logbook")
        if active_logbook
        else "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB"
    )
    default_hari_val = active_logbook.get("hari_periode") if active_logbook else default_hari
    default_tanggal_val = active_logbook.get("tanggal_periode") if active_logbook else default_tanggal
    default_catatan = active_logbook.get("catatan_shift", "") if active_logbook else ""

    all_users = PenggunaRepo.list_all()
    shift_officers = _build_shift_officers_map(all_users, user)
    active_shift = _current_shift_key()
    if active_logbook and active_logbook.get("petugas_piket"):
        default_petugas = active_logbook["petugas_piket"]
    else:
        shift_names = shift_officers.get(active_shift) or shift_officers.get("ALL") or []
        default_petugas = "\n".join(shift_names) if shift_names else user.get("nama", "Petugas Piket")

    # Map semua kejadian siklus ke template baris logbook agar user bisa menambah/sinkronisasi instan
    event_templates = {
        ev["_id"]: _event_to_logbook_entry(ev, user_name=user.get("nama", ""))
        for ev in all_cycle_events
    }

    auto_synced_count = 0
    verified_id_set = {ev["_id"] for ev in verified_events}
    all_cycle_id_set = {ev["_id"] for ev in all_cycle_events}
    if active_logbook and active_logbook.get("entries_json"):
        raw_entries = _parse_json_list(active_logbook["entries_json"])
        # Singkirkan baris kejadian siklus yang statusnya sudah bukan TERVERIFIKASI (tetap pertahankan baris manual)
        entries = [
            row for row in raw_entries
            if not (
                isinstance(row, dict)
                and row.get("kejadian_id")
                and row.get("kejadian_id") in all_cycle_id_set
                and row.get("kejadian_id") not in verified_id_set
            )
        ]
        existing_kids = {row.get("kejadian_id") for row in entries if isinstance(row, dict) and row.get("kejadian_id")}
        for ev in verified_events:
            if ev["_id"] not in existing_kids:
                entries.append(event_templates[ev["_id"]])
                existing_kids.add(ev["_id"])
                auto_synced_count += 1
    else:
        entries = [event_templates[ev["_id"]] for ev in verified_events]

    selected_event_ids = {row.get("kejadian_id") for row in entries if row.get("kejadian_id")}

    petugas_list = [p.strip() for p in default_petugas.splitlines() if p.strip()]
    petugas_row_count = max(5, len(petugas_list))
    petugas_rows = [
        {"no": idx + 1, "nama": petugas_list[idx] if idx < len(petugas_list) else ""}
        for idx in range(petugas_row_count)
    ]

    context = _base_context(request, active_menu="logbook", current_cycle=active_cycle)
    context.update(
        {
            "all_cycles": all_cycles,
            "prev_cycle": prev_cycle,
            "next_cycle": next_cycle,
            "logbooks": logbooks,
            "active_logbook": active_logbook,
            "all_cycle_events": all_cycle_events,
            "verified_count": len(verified_events),
            "selected_event_ids": selected_event_ids,
            "auto_synced_count": auto_synced_count,
            "entries": entries,
            "entries_json": json.dumps(entries, ensure_ascii=False),
            "event_templates_json": json.dumps(event_templates, ensure_ascii=False),
            "default_nomor": default_nomor,
            "default_judul": default_judul,
            "default_hari": default_hari_val,
            "default_tanggal": default_tanggal_val,
            "default_hari_singkat": default_hari_singkat,
            "default_petugas": default_petugas,
            "petugas_rows": petugas_rows,
            "shift_officers_json": json.dumps(shift_officers, ensure_ascii=False),
            "active_shift": active_shift,
            "default_catatan": default_catatan,
        }
    )
    return render(request, "dashboard/logbook.html", context)


@roles_required(ROLE_PENYUSUN)
@require_POST
def save_logbook(request):
    user = request.sanity_user
    cycle_id = request.POST.get("siklus_id", "").strip()
    active_cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()

    nomor_logbook = request.POST.get("nomor_logbook", "").strip()
    judul_logbook = request.POST.get("judul_logbook", "").strip() or "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB"
    hari_periode = request.POST.get("hari_periode", "").strip()
    tanggal_periode = request.POST.get("tanggal_periode", "").strip()
    petugas_piket = request.POST.get("petugas_piket", "").strip()
    catatan_shift = request.POST.get("catatan_shift", "").strip()
    entries_json = request.POST.get("entries_json", "[]").strip() or "[]"
    logbook_id = request.POST.get("logbook_id", "").strip() or None

    submit_action = request.POST.get("submit_action", "").strip().lower()
    status_logbook = request.POST.get("status_logbook", "DRAFT").upper()
    if submit_action == "publish":
        status_logbook = "PUBLISHED"
    elif status_logbook not in ("DRAFT", "PUBLISHED"):
        status_logbook = "DRAFT"

    if not nomor_logbook:
        messages.error(request, "Nomor logbook wajib diisi.")
        return redirect(f"/logbook/?cycle={active_cycle['kode_siklus']}")

    entries = _parse_json_list(entries_json)
    valid_event_ids = [
        e["kejadian_id"]
        for e in entries
        if isinstance(e, dict) and e.get("kejadian_id")
    ]
    # Unikkan event IDs dengan mempertahankan urutan
    seen: set[str] = set()
    unique_event_ids = []
    for eid in valid_event_ids:
        if eid not in seen:
            seen.add(eid)
            unique_event_ids.append(eid)

    saved = LogbookHarianRepo.save_logbook(
        siklus_id=active_cycle["_id"],
        disusun_oleh_id=user["_id"],
        daftar_kejadian_ids=unique_event_ids,
        nomor_logbook=nomor_logbook,
        judul_logbook=judul_logbook,
        hari_periode=hari_periode,
        tanggal_periode=tanggal_periode,
        petugas_piket=petugas_piket,
        catatan_shift=catatan_shift,
        entries_json=json.dumps(entries, ensure_ascii=False),
        status_logbook=status_logbook,
        doc_id=logbook_id,
    )
    status_msg = "dipublikasikan (PUBLISHED)" if status_logbook == "PUBLISHED" else "disimpan sebagai DRAFT"
    messages.success(
        request,
        f"Logbook {nomor_logbook} berhasil {status_msg} ({len(entries)} baris catatan).",
    )
    return redirect(f"/logbook/?cycle={active_cycle['kode_siklus']}&logbook={saved['_id']}")


def _resolve_logbook_export(request):
    if request.method == "POST":
        cycle_id = request.POST.get("siklus_id", "").strip() or request.POST.get("cycle", "").strip()
        active_cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()
        if not active_cycle:
            active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()
        logbook_id = request.POST.get("logbook_id", "").strip()
        entries = _parse_json_list(request.POST.get("entries_json", "[]"))
        payload = {
            "nomor_logbook": request.POST.get("nomor_logbook", "").strip(),
            "judul_logbook": request.POST.get("judul_logbook", "").strip() or "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
            "hari_periode": request.POST.get("hari_periode", "").strip(),
            "tanggal_periode": request.POST.get("tanggal_periode", "").strip(),
            "petugas_piket": request.POST.get("petugas_piket", "").strip(),
            "catatan_shift": request.POST.get("catatan_shift", "").strip(),
        }
        return active_cycle, logbook_id or None, entries, payload

    cycle_code = request.GET.get("cycle", "").strip()
    logbook_id = request.GET.get("logbook", "").strip()
    active_cycle = SiklusLaporanRepo.get_by_id(cycle_code) if cycle_code else SiklusLaporanRepo.get_or_create_current_cycle()
    if not active_cycle:
        active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()

    lb = LogbookHarianRepo.get_by_id(logbook_id) if logbook_id else None
    if lb:
        entries = _parse_json_list(lb.get("entries_json", "[]"))
        payload = {
            "nomor_logbook": lb.get("nomor_logbook", ""),
            "judul_logbook": lb.get("judul_logbook", "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB"),
            "hari_periode": lb.get("hari_periode", ""),
            "tanggal_periode": lb.get("tanggal_periode", ""),
            "petugas_piket": lb.get("petugas_piket", ""),
            "catatan_shift": lb.get("catatan_shift", ""),
        }
        return active_cycle, lb["_id"], entries, payload

    all_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    verified = [e for e in all_events if e["status_verifikasi"] == "TERVERIFIKASI"]
    entries = [_event_to_logbook_entry(e) for e in (verified or all_events)]
    payload = {
        "nomor_logbook": f"LOGBOOK-{active_cycle['kode_siklus'].replace('SIKLUS-', '')}-01",
        "judul_logbook": "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB",
        "hari_periode": "",
        "tanggal_periode": active_cycle.get("range_display", "-"),
        "petugas_piket": "",
        "catatan_shift": "",
    }
    return active_cycle, None, entries, payload


@roles_required(ROLE_PENYUSUN)
def export_logbook_docx(request):
    user = request.sanity_user
    active_cycle, logbook_id, entries, payload = _resolve_logbook_export(request)
    buf = build_logbook_docx(
        entries,
        active_cycle,
        nomor_logbook=payload["nomor_logbook"],
        judul_logbook=payload["judul_logbook"],
        hari_periode=payload["hari_periode"],
        tanggal_periode=payload["tanggal_periode"],
        petugas_piket=payload["petugas_piket"],
        catatan_shift=payload["catatan_shift"],
        disusun_oleh=user["nama"],
    )
    if logbook_id:
        LogbookHarianRepo.mark_exported(logbook_id)
    filename = f"Logbook_Pusdalops_BNPB_{active_cycle['kode_siklus']}.docx"
    response = HttpResponse(
        buf.read(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@roles_required(ROLE_PENYUSUN)
def export_logbook_pdf(request):
    user = request.sanity_user
    active_cycle, logbook_id, entries, payload = _resolve_logbook_export(request)
    buf = build_logbook_pdf(
        entries,
        active_cycle,
        nomor_logbook=payload["nomor_logbook"],
        judul_logbook=payload["judul_logbook"],
        hari_periode=payload["hari_periode"],
        tanggal_periode=payload["tanggal_periode"],
        petugas_piket=payload["petugas_piket"],
        catatan_shift=payload["catatan_shift"],
        disusun_oleh=user["nama"],
    )
    if logbook_id:
        LogbookHarianRepo.mark_exported(logbook_id)
    filename = f"Logbook_Pusdalops_BNPB_{active_cycle['kode_siklus']}.pdf"
    response = HttpResponse(buf.read(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# ==============================================================================
# AKTOR 2B: DASHBOARD PETUGAS PENYUSUN LAPORAN (FILTER, LIVE EDIT, DOCX/PDF/WA)
# ==============================================================================
def _extract_lb_section(text: str, label: str, stop_labels: tuple[str, ...]) -> str:
    """Mengambil isi sub-bagian berlabel dari teks kolom Logbook (misal 'Kronologi:', 'Upaya:', dll.)."""
    lines = (text or "").splitlines()
    target = label.lower().rstrip(":") + ":"
    stops = {s.lower().rstrip(":") + ":" for s in stop_labels}
    collecting = False
    collected: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        low = stripped.lower()
        if low.startswith(target):
            collecting = True
            rest = stripped[len(target):].strip()
            if rest:
                collected.append(rest)
            continue
        if collecting:
            if any(low.startswith(st) for st in stops):
                break
            if stripped:
                collected.append(stripped)
    return "\n".join(collected).strip()


def _logbook_entry_to_report_event(entry: dict[str, Any], syn_id: str, row_num: int) -> dict[str, Any]:
    """Mengonversi baris manual pada Logbook menjadi struktur kejadian siap muat ke Laporan Harian."""
    wj_lines = [ln.strip() for ln in (entry.get("waktu_jenis") or "").splitlines() if ln.strip()]
    waktu_text = wj_lines[0] if wj_lines else "-"
    jenis = wj_lines[1] if len(wj_lines) > 1 else "Bencana"

    lok_lines = [ln.strip() for ln in (entry.get("lokasi") or "").splitlines() if ln.strip()]
    wilayah = ", ".join(lok_lines[:3]) if lok_lines else "Wilayah Indonesia"

    dampak = entry.get("dampak") or ""
    ket = entry.get("keterangan") or ""
    sumber_raw = entry.get("sumber_informasi") or ""
    sumber_lines = [ln.strip() for ln in sumber_raw.splitlines() if ln.strip()]
    sumber_short = sumber_lines[0] if sumber_lines else "Logbook Pusdalops BNPB"

    ket_stops = ("Kronologi", "Kronologis", "Upaya", "Status", "Unsur yang terlibat", "Kondisi Mutakhir", "Dokumentasi")
    dampak_stops = ("Korban Jiwa", "Kerugian Materiil")

    kronologi = _extract_lb_section(ket, "Kronologi", ket_stops) or _extract_lb_section(ket, "Kronologis", ket_stops) or ket.strip() or "-"
    upaya = _extract_lb_section(ket, "Upaya", ket_stops) or "• Dalam koordinasi BPBD setempat."
    status_txt = _extract_lb_section(ket, "Status", ket_stops) or "• Dalam pemantauan Pusdalops BNPB / BPBD."
    unsur_txt = _extract_lb_section(ket, "Unsur yang terlibat", ket_stops) or "• BPBD, TNI, Polri, Relawan, dan Masyarakat."
    kondisi = _extract_lb_section(ket, "Kondisi Mutakhir", ket_stops) or "• Situasi kondusif dalam pemantauan."
    dok = _extract_lb_section(ket, "Dokumentasi", ket_stops) or "Link"
    korban_txt = _extract_lb_section(dampak, "Korban Jiwa", dampak_stops) or "• Nihil"
    materiil_txt = _extract_lb_section(dampak, "Kerugian Materiil", dampak_stops) or "• Dalam pendataan"

    kode = (entry.get("kode_kejadian") or "").strip() or f"LOG-{row_num:02d}"
    return {
        "_id": syn_id,
        "id": syn_id,
        "kode_kejadian": kode,
        "jenis_bencana": jenis,
        "rumpun_bencana": "ALAM",
        "wilayah_hierarchy": wilayah,
        "waktu_kejadian_text": waktu_text,
        "korban_meninggal": 0,
        "korban_luka": 0,
        "korban_luka_berat": 0,
        "korban_luka_ringan": 0,
        "korban_hilang": 0,
        "korban_mengungsi": 0,
        "rumah_rusak_berat": 0,
        "rumah_rusak_sedang": 0,
        "rumah_rusak_ringan": 0,
        "rumah_terendam": 0,
        "fasum": 0,
        "luas_ha": 0.0,
        "upaya": upaya,
        "kondisi_mutakhir": kondisi,
        "status_verifikasi": "TERVERIFIKASI",
        "is_isu_bantuan": False,
        "lead_article": {"judul": f"{jenis} di {wilayah}", "isi_ringkas": kronologi},
        "berita_list": [],
        "in_logbook": True,
        "is_logbook_manual": True,
        "_lb_parsed": {
            "kronologi": kronologi,
            "dampak_korban": korban_txt,
            "kerusakan": materiil_txt,
            "upaya": upaya,
            "status": status_txt,
            "unsur": unsur_txt,
            "kondisi_mutakhir": kondisi,
            "dokumentasi": dok,
            "sumber": f"{sumber_short} (Logbook {kode})",
        },
    }


def _get_logbook_report_events(
    active_cycle: dict[str, Any],
    all_cycle_events: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """
    Mengambil seluruh kejadian dari Logbook siklus ini secara otomatis untuk dimuat ke Laporan Harian.
    Semua kejadian di Logbook (termasuk baris manual Logbook serta kejadian terverifikasi yang
    otomatis tersinkron ke Logbook) langsung masuk ke laporan tanpa perlu pemilihan ulang.
    """
    if all_cycle_events is None:
        all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])

    cycle_logbooks = LogbookHarianRepo.list_by_cycle(active_cycle["_id"])
    latest_lb = cycle_logbooks[0] if cycle_logbooks else None
    event_by_id = {e["_id"]: e for e in all_cycle_events}
    verified_events = [e for e in all_cycle_events if e.get("status_verifikasi") == "TERVERIFIKASI"]
    verified_id_set = {e["_id"] for e in verified_events}

    report_events: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if latest_lb and latest_lb.get("entries_json"):
        lb_entries = _parse_json_list(latest_lb.get("entries_json", "[]"))
        for idx, entry in enumerate(lb_entries, 1):
            if not isinstance(entry, dict):
                continue
            kid = (entry.get("kejadian_id") or "").strip()
            if kid and kid in event_by_id:
                if kid not in verified_id_set:
                    continue
                if kid not in seen_ids:
                    ev = dict(event_by_id[kid])
                    ev["in_logbook"] = True
                    ev["_lb_entry"] = entry
                    report_events.append(ev)
                    seen_ids.add(kid)
            else:
                syn_id = f"lb-row-{idx}"
                if syn_id not in seen_ids:
                    report_events.append(_logbook_entry_to_report_event(entry, syn_id, idx))
                    seen_ids.add(syn_id)

        # Pastikan kejadian terverifikasi baru yang otomatis tersinkron ke Logbook juga ikut tampil
        for ev in verified_events:
            if ev["_id"] not in seen_ids:
                ev_copy = dict(ev)
                ev_copy["in_logbook"] = True
                report_events.append(ev_copy)
                seen_ids.add(ev["_id"])
    else:
        for ev in verified_events:
            ev_copy = dict(ev)
            ev_copy["in_logbook"] = True
            report_events.append(ev_copy)

    return report_events, latest_lb


def _attach_report_preview_fields(
    events: list[dict],
    custom_events: dict[str, Any],
    default_update_text: str = "",
) -> None:
    """Menyiapkan teks awal dan teks hasil suntingan live sesuai format resmi Laporan Harian Dit. Koordalops BNPB."""
    for ev in events:
        ov = custom_events.get(ev["_id"]) or {}
        lb_parsed = ev.get("_lb_parsed") or {}
        lead = ev.get("lead_article") or {}
        berita_list = ev.get("berita_list") or []
        sources = sorted({b.get("nama_portal", "") for b in berita_list if b.get("nama_portal")})
        sources_str = ", ".join(sources) if sources else "Pusdalops BPBD"
        links = [b.get("url_artikel", "") for b in berita_list if b.get("url_artikel")][:2]

        rumpun = (ev.get("rumpun_bencana") or ev.get("kelompok_bencana") or "").upper()
        jenis = ev.get("jenis_bencana") or "Bencana"
        jenis_prefix = "Bencana Non Alam" if ("NON" in rumpun or "SOSIAL" in rumpun) else "Bencana Alam"
        wilayah = ev.get("wilayah_hierarchy") or "Wilayah Indonesia"

        default_korban = lb_parsed.get("dampak_korban") or format_korban_text(ev, bullet="•")
        default_kerusakan = lb_parsed.get("kerusakan") or format_kerusakan_text(ev, bullet="•")
        clean_upaya = sanitize_operational_text(ev.get("upaya"))
        clean_kondisi = sanitize_operational_text(ev.get("kondisi_mutakhir"))
        default_dok = links[0] if links else "Dokumentasi lapangan melalui BPBD setempat"

        default_judul = f"{jenis_prefix} {jenis} di {wilayah}"
        ev["rpt_judul"] = ov.get("judul") or default_judul
        ev["rpt_update"] = ov.get("update") or ov.get("waktu") or ev.get("waktu_kejadian_text") or default_update_text or "Dalam konfirmasi"
        ev["rpt_lokasi"] = ov.get("lokasi") or wilayah
        ev["rpt_waktu"] = ev["rpt_update"]
        ev["rpt_kronologi"] = ov.get("kronologi") or lb_parsed.get("kronologi") or lead.get("isi_ringkas") or lead.get("judul") or "-"
        ev["rpt_dampak_korban"] = ov.get("dampak_korban") or default_korban
        ev["rpt_kerusakan"] = ov.get("kerusakan") or default_kerusakan
        ev["rpt_upaya"] = ov.get("upaya") or lb_parsed.get("upaya") or (f"• {clean_upaya}" if clean_upaya else "• BPBD setempat melakukan kaji cepat dan berkoordinasi dengan instansi terkait.")
        ev["rpt_status"] = ov.get("status") or lb_parsed.get("status") or "• Penetapan Status: Dalam pemantauan (format TMT: Tanggap Darurat TMT dd/mm/yyyy s.d dd/mm/yyyy)"
        ev["rpt_unsur"] = ov.get("unsur") or lb_parsed.get("unsur") or "• BPBD, TNI, Polri, Relawan, dan Masyarakat."
        ev["rpt_kondisi"] = ov.get("kondisi_mutakhir") or lb_parsed.get("kondisi_mutakhir") or (f"• {clean_kondisi}" if clean_kondisi else "• Situasi kondusif dalam pemantauan.")
        ev["rpt_dokumentasi"] = ov.get("dokumentasi") or lb_parsed.get("dokumentasi") or default_dok
        ev["rpt_sumber"] = ov.get("sumber") or lb_parsed.get("sumber") or f"Pusdalops BPBD / {sources_str} ({ev['kode_kejadian']})"


def _resolve_infografis_narrative(
    custom_payload: dict[str, Any] | None,
    events: list[dict[str, Any]],
    active_cycle: dict[str, Any],
    *,
    stats: dict[str, Any] | None = None,
    category_summary: list[dict[str, Any]] | None = None,
) -> tuple[str, str, bool]:
    """
    Menghasilkan narasi penjelasan infografis otomatis terbaru dari data Logbook,
    sambil tetap menghormati suntingan manual penyusun dan mengabaikan snapshot otomatis lama yang usang.
    Mengembalikan (narasi_aktif, narasi_otomatis, is_manual_custom).
    """
    auto_text = build_infografis_narrative(
        events,
        active_cycle,
        stats=stats,
        category_summary=category_summary,
    )
    payload = custom_payload or {}
    saved = (payload.get("narasi_infografis") or "").strip()
    is_manual = bool(payload.get("narasi_infografis_manual"))

    if not saved or saved == auto_text:
        return auto_text, auto_text, False

    if not is_manual:
        low = saved.lower()
        is_stale_auto = (
            (bool(events) and "tidak terdapat kejadian bencana yang tercatat dalam logbook" in low)
            or low.startswith("berdasarkan rekapitulasi kejadian bencana pada ")
        )
        if is_stale_auto:
            return auto_text, auto_text, False

    return saved, auto_text, True


@roles_required(ROLE_PENYUSUN)
def report_workspace(request):
    """
    Dashboard khusus Petugas Penyusun Laporan:
    1. Seluruh kejadian pada Logbook siklus otomatis masuk ke laporan tanpa pemilihan ulang
    2. Menyusun & mengedit live isi laporan harian (A4 live editable + narasi infografis)
    3. Publish atau menghasilkan keluaran resmi format DOCX, PDF, dan WhatsApp
    """
    active_cycle, all_cycles, prev_cycle, next_cycle = _resolve_active_cycle(request)
    all_cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    categories = KategoriBencanaRepo.list_all()
    drafts = LaporanHarianRepo.list_by_cycle(active_cycle["_id"])

    is_new = request.GET.get("new") == "1"
    selected_draft_id = request.GET.get("draft", "").strip()
    if is_new:
        active_draft = None
    elif selected_draft_id:
        active_draft = next((d for d in drafts if d["_id"] == selected_draft_id), None)
    else:
        active_draft = drafts[0] if drafts else None

    filtered_events, latest_logbook = _get_logbook_report_events(active_cycle, all_cycle_events)

    chart_data = KejadianBencanaRepo.compute_dashboard_charts(filtered_events, categories)
    stats = _aggregate_impacts(filtered_events)

    buka_dt = active_cycle.get("waktu_buka_dt")
    tutup_dt = active_cycle.get("waktu_tutup_dt")
    hari_buka = _format_id_day(buka_dt) if buka_dt else "-"
    tgl_buka = _format_id_date(buka_dt) if buka_dt else active_cycle["kode_siklus"]
    hari_tutup = _format_id_day(tutup_dt) if tutup_dt else "-"
    tgl_tutup = _format_id_date(tutup_dt) if tutup_dt else active_cycle["kode_siklus"]
    tahun_laporan = str(buka_dt.year) if buka_dt else "2026"

    custom_payload = _parse_json_dict((active_draft or {}).get("isi_laporan_custom", ""))
    default_tanggal_laporan = custom_payload.get("tanggal_laporan") or (
        f"{hari_buka}, {tgl_buka}" if buka_dt else active_cycle.get("range_display", "-")
    )
    _attach_report_preview_fields(
        filtered_events,
        custom_payload.get("events") or {},
        default_update_text=f"{default_tanggal_laporan}, Pkl. 07.00 WIB",
    )
    default_catatan_penutup = custom_payload.get("catatan_penutup", "")

    all_users = PenggunaRepo.list_all()
    shift_officers = _build_shift_officers_map(all_users, request.sanity_user)
    active_shift = _current_shift_key()
    if custom_payload.get("petugas_piket"):
        default_petugas_piket = custom_payload["petugas_piket"]
    else:
        shift_names = shift_officers.get(active_shift) or shift_officers.get("ALL") or []
        default_petugas_piket = "\n".join(shift_names)

    piket_names = [n.strip() for n in default_petugas_piket.splitlines() if n.strip()]
    piket_row_count = max(5, len(piket_names))
    petugas_piket_rows = [
        {"no": idx + 1, "nama": piket_names[idx] if idx < len(piket_names) else ""}
        for idx in range(piket_row_count)
    ]

    bagian_tambahan = custom_payload.get("bagian_tambahan")
    if not isinstance(bagian_tambahan, list):
        bagian_tambahan = (active_draft or {}).get("bagian_tambahan") or []
    kop_config = _merge_kop_config(PengaturanRepo.get_kop_config(), custom_payload)
    has_pending_impacts = has_pending_impact_data(filtered_events)

    cat_counter: dict[str, int] = {}
    for ev in filtered_events:
        j = ev.get("jenis_bencana") or "Lainnya"
        cat_counter[j] = cat_counter.get(j, 0) + 1
    category_summary = [
        {"nama": k, "jumlah": v}
        for k, v in sorted(cat_counter.items(), key=lambda x: (-x[1], x[0]))
    ]
    default_narasi_infografis, auto_narasi_infografis, is_custom_narasi_infografis = _resolve_infografis_narrative(
        custom_payload,
        filtered_events,
        active_cycle,
        stats=stats,
        category_summary=category_summary,
    )
    if not is_custom_narasi_infografis and "narasi_infografis" in custom_payload:
        custom_payload["narasi_infografis"] = ""
        custom_payload["narasi_infografis_manual"] = False

    date_part = active_cycle["kode_siklus"].replace("SIKLUS-", "")
    default_nomor = active_draft["nomor_laporan"] if active_draft else f"LAPSIT-{date_part}-{len(drafts) + 1:02d}"
    default_judul = (
        active_draft["judul_laporan"]
        if active_draft
        else "LAPORAN HARIAN"
    )
    default_narasi = (
        active_draft["narasi_draft"]
        if active_draft
        else (
            f"Dilaporkan kejadian bencana di Wilayah Indonesia yang dihimpun oleh Direktorat "
            f"Koordinasi Pengendalian Operasi Darurat BNPB sejak hari {hari_buka}, {tgl_buka} "
            f"pukul 07.00 WIB sampai dengan hari {hari_tutup}, {tgl_tutup} pukul 07.00 WIB, sebagai berikut:"
        )
    )

    context = _base_context(request, active_menu="reports", current_cycle=active_cycle)
    context.update(
        {
            "all_cycles": all_cycles,
            "prev_cycle": prev_cycle,
            "next_cycle": next_cycle,
            "drafts": drafts,
            "active_draft": active_draft,
            "filtered_events": filtered_events,
            "logbook_events_count": len(filtered_events),
            "latest_logbook": latest_logbook,
            "updated_fields_json": json.dumps(custom_payload.get("updated_fields") or {}, ensure_ascii=False),
            "categories": categories,
            "stats": stats,
            "has_pending_impacts": has_pending_impacts,
            "kop_config": kop_config,
            "bagian_tambahan_json": json.dumps(bagian_tambahan, ensure_ascii=False),
            "shift_officers_json": json.dumps(shift_officers, ensure_ascii=False),
            "active_shift": active_shift,
            "category_summary": category_summary,
            "default_narasi_infografis": default_narasi_infografis,
            "auto_narasi_infografis": auto_narasi_infografis,
            "is_custom_narasi_infografis": is_custom_narasi_infografis,
            "tahun_laporan": tahun_laporan,
            "chart_data_json": json.dumps(chart_data, ensure_ascii=False),
            "default_nomor": default_nomor,
            "default_judul": default_judul,
            "default_tanggal_laporan": default_tanggal_laporan,
            "default_narasi": default_narasi,
            "default_catatan_penutup": default_catatan_penutup,
            "default_petugas_piket": default_petugas_piket,
            "petugas_piket_rows": petugas_piket_rows,
            "custom_payload_json": json.dumps(custom_payload, ensure_ascii=False),
            "total_all_cycle": len(all_cycle_events),
        }
    )
    return render(request, "dashboard/reports.html", context)


@roles_required(ROLE_PENYUSUN)
@require_POST
def save_report_draft(request):
    """Menyimpan atau mempublikasikan dokumen LAPORAN_HARIAN beserta hasil live edit di Sanity CMS."""
    user = request.sanity_user
    cycle_id = request.POST.get("siklus_id", "").strip()
    active_cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()

    nomor_laporan = request.POST.get("nomor_laporan", "").strip()
    judul_laporan = request.POST.get("judul_laporan", "").strip()
    narasi_draft = request.POST.get("narasi_draft", "").strip()
    isi_laporan_custom = request.POST.get("isi_laporan_custom", "").strip()

    submit_action = request.POST.get("submit_action", "").strip().lower()
    status_laporan = request.POST.get("status_laporan", "DRAFT").upper()
    if submit_action == "publish":
        status_laporan = "FINAL"
    elif status_laporan not in ("DRAFT", "FINAL"):
        status_laporan = "DRAFT"

    draft_id = request.POST.get("draft_id", "").strip() or None
    # Seluruh kejadian di Logbook otomatis masuk ke Laporan Harian
    logbook_events, _ = _get_logbook_report_events(active_cycle)
    raw_event_ids = [ev["_id"] for ev in logbook_events]
    sanity_event_ids = [eid for eid in raw_event_ids if not eid.startswith("lb-row-")]
    manual_lb_ids = [eid for eid in raw_event_ids if eid.startswith("lb-row-")]

    # Simpan baris manual logbook & narasi infografis di dalam isi_laporan_custom
    custom_dict = _parse_json_dict(isi_laporan_custom)
    custom_dict["selected_logbook_rows"] = manual_lb_ids
    raw_extra_sections = custom_dict.get("bagian_tambahan") or []
    bagian_tambahan = [
        {
            "_key": str(sec.get("_key") or uuid.uuid4().hex[:10]),
            "kode_bagian": str(sec.get("kode_bagian") or "").strip(),
            "judul": str(sec.get("judul") or "").strip(),
            "isi": str(sec.get("isi") or "").strip(),
        }
        for sec in raw_extra_sections
        if isinstance(sec, dict) and (str(sec.get("judul") or "").strip() or str(sec.get("isi") or "").strip())
    ]
    custom_dict["bagian_tambahan"] = bagian_tambahan
    kop_override = custom_dict.get("kop")
    if isinstance(kop_override, dict):
        for field_key, setting_key, desc in (
            ("instansi", "kop_instansi", "Nama instansi resmi pada kop surat laporan."),
            ("alamat", "kop_alamat", "Baris alamat gedung pada kop surat laporan."),
            ("kontak", "kop_kontak", "Baris nomor call center & WhatsApp pada kop surat."),
            ("email_web", "kop_email_web", "Baris email & website resmi pada kop surat."),
        ):
            val = str(kop_override.get(field_key) or "").strip()
            if val:
                try:
                    PengaturanRepo.upsert(
                        kunci_pengaturan=setting_key,
                        nilai_pengaturan=val,
                        kategori_pengaturan="LAPORAN",
                        deskripsi=desc,
                        admin_user_id=user["_id"],
                    )
                except Exception:
                    pass
    isi_laporan_custom = json.dumps(custom_dict, ensure_ascii=False)

    if not nomor_laporan or not judul_laporan or not narasi_draft:
        messages.error(request, "Nomor laporan, judul, dan narasi draft wajib diisi.")
        return redirect(f"/laporan/?cycle={active_cycle['kode_siklus']}")

    criteria = {
        "sop_mode": "semua",
        "hanya_terverifikasi": True,
        "kategori_ids": [],
        "provinsi_nama": "",
        "minimal_korban": 0,
        "minimal_rumah_rusak": 0,
        "hanya_isu_bantuan": False,
    }

    saved = LaporanHarianRepo.save_draft(
        siklus_id=active_cycle["_id"],
        disusun_oleh_id=user["_id"],
        daftar_kejadian_ids=sanity_event_ids,
        nomor_laporan=nomor_laporan,
        judul_laporan=judul_laporan,
        kriteria_penyaringan=criteria,
        narasi_draft=narasi_draft,
        isi_laporan_custom=isi_laporan_custom,
        bagian_tambahan=bagian_tambahan,
        status_laporan=status_laporan,
        doc_id=draft_id,
    )
    action_label = "dipublikasikan (FINAL)" if status_laporan == "FINAL" else "disimpan sebagai DRAFT"
    messages.success(
        request,
        f"Laporan {nomor_laporan} berhasil {action_label} ({len(raw_event_ids)} kejadian dari Logbook).",
    )
    return redirect(f"/laporan/?cycle={active_cycle['kode_siklus']}&draft={saved['_id']}")


def _merge_kop_config(base_kop: dict, custom_payload: dict | None) -> dict:
    """Menggabungkan hasil suntingan langsung Kop Surat pada live editor A4 dengan kop tersimpan."""
    merged = dict(base_kop or {})
    kop_ov = (custom_payload or {}).get("kop")
    if not isinstance(kop_ov, dict):
        return merged
    for key in ("instansi", "alamat", "kontak", "email_web", "singkatan"):
        val = kop_ov.get(key)
        if isinstance(val, str) and val.strip():
            merged[key] = val.strip()
    if "logo_url" in kop_ov and isinstance(kop_ov.get("logo_url"), str):
        merged["logo_url"] = kop_ov["logo_url"].strip()
    return merged


@roles_required(ROLE_PENYUSUN)
@require_POST
def upload_report_kop_logo(request):
    """Mengunggah atau mereset logo kop surat langsung dari editor Laporan Harian."""
    user = request.sanity_user
    if request.POST.get("reset_logo") == "1":
        try:
            PengaturanRepo.upsert(
                kunci_pengaturan="kop_logo_url",
                nilai_pengaturan="",
                kategori_pengaturan="LAPORAN",
                deskripsi="URL logo kustom kop laporan (kosong = logo bawaan BNPB).",
                admin_user_id=user["_id"],
            )
        except SanityError as exc:
            return JsonResponse({"status": "error", "message": f"Gagal mereset logo: {exc}"}, status=502)
        return JsonResponse({"status": "success", "logo_url": "", "message": "Logo dikembalikan ke bawaan BNPB."})

    logo_file = request.FILES.get("kop_logo")
    if not logo_file:
        return JsonResponse({"status": "error", "message": "Berkas gambar logo belum dipilih."}, status=400)
    ct = (logo_file.content_type or "image/png").lower()
    if not ct.startswith("image/"):
        return JsonResponse({"status": "error", "message": "Logo harus berupa file gambar (PNG/JPG/WebP)."}, status=400)
    raw = logo_file.read()
    if len(raw) > 2 * 1024 * 1024:
        return JsonResponse({"status": "error", "message": "Ukuran logo maksimal 2 MB."}, status=400)

    try:
        uploaded = get_sanity_client().upload_image_asset(
            raw, filename=logo_file.name or "logo_kop.png", content_type=ct
        )
        PengaturanRepo.upsert(
            kunci_pengaturan="kop_logo_url",
            nilai_pengaturan=uploaded["asset_url"],
            kategori_pengaturan="LAPORAN",
            deskripsi="URL logo kustom kop laporan (kosong = logo bawaan BNPB).",
            admin_user_id=user["_id"],
        )
    except SanityError as exc:
        return JsonResponse({"status": "error", "message": f"Gagal mengunggah logo: {exc}"}, status=502)

    return JsonResponse(
        {
            "status": "success",
            "logo_url": uploaded["asset_url"],
            "message": "Logo kop surat berhasil diperbarui.",
        }
    )


def _resolve_export_payload(request):
    """Memuat payload ekspor dari POST (live-edited) maupun GET (draft tersimpan) dengan seluruh isi Logbook."""
    base_kop = PengaturanRepo.get_kop_config()
    if request.method == "POST":
        cycle_id = request.POST.get("siklus_id", "").strip() or request.POST.get("cycle", "").strip()
        active_cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()
        if not active_cycle:
            active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()

        all_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
        events, _ = _get_logbook_report_events(active_cycle, all_events)

        draft_id = request.POST.get("draft_id", "").strip()
        draft = LaporanHarianRepo.get_by_id(draft_id) if draft_id else None

        custom_payload = _parse_json_dict(request.POST.get("isi_laporan_custom", ""))
        resolved_narasi, _, _ = _resolve_infografis_narrative(custom_payload, events, active_cycle)
        custom_payload["narasi_infografis"] = resolved_narasi
        kop_config = _merge_kop_config(base_kop, custom_payload)
        meta = {
            "nomor_laporan": request.POST.get("nomor_laporan", "").strip() or (draft or {}).get("nomor_laporan", ""),
            "judul_laporan": request.POST.get("judul_laporan", "").strip() or (draft or {}).get("judul_laporan", ""),
            "narasi_draft": request.POST.get("narasi_draft", "").strip() or (draft or {}).get("narasi_draft", ""),
            "custom_payload": custom_payload,
            "kop_config": kop_config,
        }
        return active_cycle, draft, events, meta

    cycle_code = request.GET.get("cycle", "").strip()
    draft_id = request.GET.get("draft", "").strip()
    active_cycle = SiklusLaporanRepo.get_by_id(cycle_code) if cycle_code else SiklusLaporanRepo.get_or_create_current_cycle()
    if not active_cycle:
        active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()

    all_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    events, _ = _get_logbook_report_events(active_cycle, all_events)

    draft = LaporanHarianRepo.get_by_id(draft_id) if draft_id else None
    custom_payload = _parse_json_dict((draft or {}).get("isi_laporan_custom", ""))
    if not custom_payload.get("bagian_tambahan") and (draft or {}).get("bagian_tambahan"):
        custom_payload["bagian_tambahan"] = draft["bagian_tambahan"]
    kop_config = _merge_kop_config(base_kop, custom_payload)

    # Fallback aman untuk draft arsip lama apabila Logbook siklus tersebut belum ada
    if not events and draft and draft.get("daftar_kejadian_ids"):
        id_set = set(draft.get("daftar_kejadian_ids") or [])
        events = [e for e in all_events if e["_id"] in id_set]

    resolved_narasi, _, _ = _resolve_infografis_narrative(custom_payload, events, active_cycle)
    custom_payload["narasi_infografis"] = resolved_narasi

    meta = {
        "nomor_laporan": (draft or {}).get("nomor_laporan", ""),
        "judul_laporan": (draft or {}).get("judul_laporan", ""),
        "narasi_draft": (draft or {}).get("narasi_draft", ""),
        "custom_payload": custom_payload,
        "kop_config": kop_config,
    }
    return active_cycle, draft, events, meta


@roles_required(ROLE_PENYUSUN)
def export_word_report(request):
    user = request.sanity_user
    active_cycle, draft, events, meta = _resolve_export_payload(request)
    buf = build_sitrep_docx(
        events,
        active_cycle,
        nomor_laporan=meta["nomor_laporan"],
        judul_laporan=meta["judul_laporan"],
        narasi_draft=meta["narasi_draft"],
        disusun_oleh=user["nama"],
        custom_payload=meta["custom_payload"],
        kop_config=meta["kop_config"],
    )
    filename = f"Lapsit_BNPB_Bagian_A_{active_cycle['kode_siklus']}.docx"
    if draft and request.method == "GET":
        LaporanHarianRepo.mark_exported(draft["_id"], docx_url=f"/laporan/export/docx/?draft={draft['_id']}")
    response = HttpResponse(
        buf.read(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@roles_required(ROLE_PENYUSUN)
def export_pdf_report(request):
    user = request.sanity_user
    active_cycle, draft, events, meta = _resolve_export_payload(request)
    buf = build_sitrep_pdf(
        events,
        active_cycle,
        nomor_laporan=meta["nomor_laporan"],
        judul_laporan=meta["judul_laporan"],
        narasi_draft=meta["narasi_draft"],
        disusun_oleh=user["nama"],
        custom_payload=meta["custom_payload"],
        kop_config=meta["kop_config"],
    )
    filename = f"Lapsit_BNPB_Bagian_A_{active_cycle['kode_siklus']}.pdf"
    if draft and request.method == "GET":
        LaporanHarianRepo.mark_exported(draft["_id"], pdf_url=f"/laporan/export/pdf/?draft={draft['_id']}")
    response = HttpResponse(buf.read(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@roles_required(ROLE_PENYUSUN)
def export_wa_summary(request):
    active_cycle, draft, events, meta = _resolve_export_payload(request)
    text_output = format_wa_sitrep(
        events,
        active_cycle,
        narasi_draft=meta["narasi_draft"],
        custom_payload=meta["custom_payload"],
        kop_config=meta["kop_config"],
    )
    return JsonResponse({"status": "success", "text": text_output})


# ==============================================================================
# AKTOR 3: DASHBOARD ADMINISTRATOR (SIKLUS 24 JAM, AKUN/RBAC, PENGATURAN, MASTER)
# ==============================================================================
@roles_required(ROLE_ADMIN)
def admin_panel(request):
    """
    Dashboard khusus Administrator:
    - Kelola siklus pelaporan 24 jam (buka siklus baru, lock snapshot, emergency unlock)
    - Kelola akun & peran 3 aktor (PENGGUNA di Sanity)
    - Kelola pengaturan sistem (PENGATURAN_SISTEM di Sanity)
    - Kelola master kategori bencana (KATEGORI_BENCANA) & lihat log audit terbaru
    """
    active_cycle = SiklusLaporanRepo.get_or_create_current_cycle()
    cycles = SiklusLaporanRepo.list_all()
    users = PenggunaRepo.list_all()
    for u in users:
        u["role_label"] = ROLE_LABELS.get(u.get("role", ""), u.get("role", ""))
        u["shift_label"] = SHIFT_LABELS.get(u.get("shift", "PAGI"), u.get("shift", "PAGI"))
    categories = KategoriBencanaRepo.list_all()
    recent_audits = LogAuditRepo.list_recent(limit=20)
    cycle_events = KejadianBencanaRepo.list_by_cycle(active_cycle["_id"])
    chart_data = KejadianBencanaRepo.compute_dashboard_charts(cycle_events, categories)

    active_section = request.GET.get("section", "overview")
    if active_section not in ("overview", "cycles", "users", "categories"):
        active_section = "overview"

    context = _base_context(request, active_menu="admin", current_cycle=active_cycle)
    context.update(
        {
            "active_section": active_section,
            "cycles": cycles,
            "users": users,
            "categories": categories,
            "recent_audits": recent_audits,
            "cycle_events_count": len(cycle_events),
            "chart_data_json": json.dumps(chart_data, ensure_ascii=False),
            "today_iso": now_wib().date().isoformat(),
            "login_url": request.build_absolute_uri("/login/"),
        }
    )
    return render(request, "dashboard/admin_panel.html", context)


@roles_required(ROLE_ADMIN)
@require_POST
def admin_create_cycle(request):
    raw_date = request.POST.get("tanggal_siklus", "").strip()
    try:
        target_date = datetime.date.fromisoformat(raw_date)
    except ValueError:
        messages.error(request, "Format tanggal siklus tidak valid.")
        return redirect("/admin-panel/?section=cycles")
    created = SiklusLaporanRepo.create_cycle_for_date(target_date)
    messages.success(request, f"Siklus operasional {created['kode_siklus']} siap digunakan.")
    return redirect("/admin-panel/?section=cycles")


@roles_required(ROLE_ADMIN)
@require_POST
def lock_cycle(request):
    user = request.sanity_user
    cycle_id = request.POST.get("cycle_id", "").strip()
    cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()
    if not cycle:
        return JsonResponse({"status": "error", "message": "Siklus tidak ditemukan."}, status=404)

    SiklusLaporanRepo.lock_cycle(cycle["_id"], user["_id"])
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"status": "success", "message": f"Siklus {cycle['kode_siklus']} berhasil dikunci."})
    messages.success(request, f"Siklus {cycle['kode_siklus']} resmi dikunci (Read-Only).")
    return redirect(request.POST.get("next") or "/admin-panel/?section=cycles")


@roles_required(ROLE_ADMIN)
@require_POST
def unlock_cycle(request):
    cycle_id = request.POST.get("cycle_id", "").strip()
    alasan = request.POST.get("alasan_unlock", "").strip()
    cycle = SiklusLaporanRepo.get_by_id(cycle_id) if cycle_id else SiklusLaporanRepo.get_or_create_current_cycle()
    if not cycle:
        return JsonResponse({"status": "error", "message": "Siklus tidak ditemukan."}, status=404)
    if not alasan:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"status": "error", "message": "Alasan Emergency Unlock wajib diisi."}, status=400)
        messages.error(request, "Alasan Emergency Unlock wajib diisi.")
        return redirect(request.POST.get("next") or "/admin-panel/?section=cycles")

    SiklusLaporanRepo.unlock_cycle(cycle["_id"])
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"status": "success", "message": f"Kunci siklus {cycle['kode_siklus']} dibuka kembali."})
    messages.warning(request, f"Emergency Unlock dieksekusi untuk {cycle['kode_siklus']} (Alasan: {alasan}).")
    return redirect(request.POST.get("next") or "/admin-panel/?section=cycles")


@roles_required(ROLE_ADMIN)
@require_POST
def admin_save_user(request):
    doc_id = request.POST.get("user_id", "").strip() or None
    nama = request.POST.get("nama", "").strip()
    username = request.POST.get("username", "").strip().lower()
    email = request.POST.get("email", "").strip()
    role = request.POST.get("role", ROLE_VERIFIKATOR).strip()
    no_hp = request.POST.get("no_hp", "").strip()
    shift = request.POST.get("shift", "PAGI").strip()
    password = request.POST.get("password", "").strip()
    is_active = request.POST.get("is_active") == "on"

    if role not in (ROLE_VERIFIKATOR, ROLE_PENYUSUN, ROLE_ADMIN):
        messages.error(request, "Peran pengguna tidak valid.")
        return redirect("/admin-panel/?section=users")

    if doc_id:
        PenggunaRepo.update_user(
            doc_id,
            nama=nama or None,
            email=email,
            role=role,
            no_hp=no_hp,
            shift=shift,
            is_active=is_active,
            new_password=password or None,
        )
        messages.success(request, f"Akun pengguna '{nama or username}' berhasil diperbarui.")
    else:
        if not nama or not username or not password:
            messages.error(request, "Nama lengkap, username, dan kata sandi wajib diisi untuk akun baru.")
            return redirect("/admin-panel/?section=users")
        if PenggunaRepo.get_by_username(username):
            messages.error(request, f"Username '{username}' sudah digunakan.")
            return redirect("/admin-panel/?section=users")
        PenggunaRepo.create_user(
            nama=nama,
            username=username,
            password=password,
            role=role,
            email=email,
            no_hp=no_hp,
            shift=shift,
            is_active=True,
        )
        messages.success(request, f"Akun baru '{username}' ({ROLE_LABELS[role]}) berhasil ditambahkan.")
    return redirect("/admin-panel/?section=users")


@roles_required(ROLE_ADMIN)
@require_POST
def admin_delete_user(request, user_id: str):
    """Menghapus permanen akun petugas dari Sanity CMS dengan proteksi akun aktif sendiri."""
    acting_user = request.sanity_user
    target_user = PenggunaRepo.get_by_id(user_id)
    if not target_user:
        messages.error(request, "Akun pengguna tidak ditemukan.")
        return redirect("/admin-panel/?section=users")

    if target_user["_id"] == acting_user["_id"]:
        messages.error(request, "Anda tidak dapat menghapus akun Administrator yang sedang digunakan login.")
        return redirect("/admin-panel/?section=users")

    try:
        PenggunaRepo.delete_user(target_user["_id"])
    except SanityError as exc:
        messages.error(request, f"Gagal menghapus akun '{target_user.get('username', user_id)}': {exc}")
        return redirect("/admin-panel/?section=users")

    messages.success(
        request,
        f"Akun '{target_user.get('nama') or target_user.get('username')}' (@{target_user.get('username')}) berhasil dihapus.",
    )
    return redirect("/admin-panel/?section=users")


@roles_required(ROLE_ADMIN)
@require_POST
def admin_save_kop(request):
    """Menyimpan konfigurasi Kop Surat & Logo Laporan Resmi di pengaturanSistem."""
    user = request.sanity_user
    kop_fields = [
        ("kop_singkatan", request.POST.get("kop_singkatan", "").strip(), "Singkatan instansi pada kop laporan (misal BNPB)."),
        ("kop_instansi", request.POST.get("kop_instansi", "").strip(), "Nama instansi resmi pada kop surat laporan."),
        ("kop_alamat", request.POST.get("kop_alamat", "").strip(), "Baris alamat gedung pada kop surat laporan."),
        ("kop_kontak", request.POST.get("kop_kontak", "").strip(), "Baris nomor call center & WhatsApp pada kop surat."),
        ("kop_email_web", request.POST.get("kop_email_web", "").strip(), "Baris email & website resmi pada kop surat."),
    ]
    for key, val, desc in kop_fields:
        if val:
            PengaturanRepo.upsert(
                kunci_pengaturan=key,
                nilai_pengaturan=val,
                kategori_pengaturan="LAPORAN",
                deskripsi=desc,
                admin_user_id=user["_id"],
            )

    if request.POST.get("reset_logo") == "1":
        PengaturanRepo.upsert(
            kunci_pengaturan="kop_logo_url",
            nilai_pengaturan="",
            kategori_pengaturan="LAPORAN",
            deskripsi="URL logo kustom kop laporan (kosong = logo bawaan BNPB).",
            admin_user_id=user["_id"],
        )
    elif request.FILES.get("kop_logo"):
        logo_file = request.FILES["kop_logo"]
        ct = (logo_file.content_type or "image/png").lower()
        raw = logo_file.read()
        if not ct.startswith("image/") or len(raw) > 2 * 1024 * 1024:
            messages.error(request, "Logo harus berupa gambar (PNG/JPG/WebP) maksimal 2 MB.")
            return redirect("/admin-panel/?section=settings")
        try:
            uploaded = get_sanity_client().upload_image_asset(raw, filename=logo_file.name or "logo_kop.png", content_type=ct)
            PengaturanRepo.upsert(
                kunci_pengaturan="kop_logo_url",
                nilai_pengaturan=uploaded["asset_url"],
                kategori_pengaturan="LAPORAN",
                deskripsi="URL logo kustom kop laporan (kosong = logo bawaan BNPB).",
                admin_user_id=user["_id"],
            )
        except SanityError as exc:
            messages.error(request, f"Gagal mengunggah logo kop: {exc}")
            return redirect("/admin-panel/?section=settings")

    messages.success(request, "Konfigurasi Kop & Logo Laporan berhasil diperbarui.")
    return redirect("/admin-panel/?section=settings")


@roles_required(ROLE_ADMIN)
@require_POST
def admin_save_setting(request):
    user = request.sanity_user
    kunci = request.POST.get("kunci_pengaturan", "").strip()
    nilai = request.POST.get("nilai_pengaturan", "").strip()
    kategori = request.POST.get("kategori_pengaturan", "UMUM").strip()
    deskripsi = request.POST.get("deskripsi", "").strip()
    if not kunci or not nilai:
        messages.error(request, "Kunci dan nilai pengaturan wajib diisi.")
        return redirect("/admin-panel/?section=settings")

    PengaturanRepo.upsert(
        kunci_pengaturan=kunci,
        nilai_pengaturan=nilai,
        kategori_pengaturan=kategori,
        deskripsi=deskripsi,
        admin_user_id=user["_id"],
    )
    messages.success(request, f"Pengaturan '{kunci}' berhasil diperbarui.")
    return redirect("/admin-panel/?section=settings")


@roles_required(ROLE_ADMIN)
@require_POST
def admin_save_category(request):
    doc_id = request.POST.get("kategori_id", "").strip() or None
    nama = request.POST.get("nama_kategori", "").strip()
    kelompok = request.POST.get("kelompok_bencana", "HIDROMETEOROLOGI").strip()
    warna = request.POST.get("warna_grafik", "#1D4ED8").strip()
    raw_kw = request.POST.get("kata_kunci", "")
    kata_kunci = [k.strip() for k in raw_kw.split(",") if k.strip()]
    if not nama:
        messages.error(request, "Nama kategori bencana wajib diisi.")
        return redirect("/admin-panel/?section=categories")

    KategoriBencanaRepo.upsert(
        nama_kategori=nama,
        kelompok_bencana=kelompok,
        warna_grafik=warna,
        kata_kunci=kata_kunci,
        doc_id=doc_id,
    )
    messages.success(request, f"Kategori bencana '{nama}' berhasil disimpan.")
    return redirect("/admin-panel/?section=categories")
