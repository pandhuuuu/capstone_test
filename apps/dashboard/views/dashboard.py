# apps/dashboard/views/dashboard.py
from django.shortcuts import render
from django.utils import timezone
from django.db import models
from apps.disasters.models import (
    WIB,
    MasterWilayah,
    SiklusLaporan,
    KejadianBencana,
    LogAuditVerifikasi,
)


def index(request):
    """
    Dasbor Pemantauan Kebencanaan 24 Jam (Meja Piket Pusdalops BNPB).
    Mendukung tab status dinamis (PENDING, TERVERIFIKASI, HOAKS, SEMUA) & filter multi-dimensi.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    status_tab = request.GET.get('tab', 'PENDING').upper()
    search_query = request.GET.get('q', '').strip()
    provinsi_filter = request.GET.get('provinsi', '').strip()
    bencana_filter = request.GET.get('bencana', '').strip()

    events_qs = KejadianBencana.objects.filter(siklus=current_cycle).select_related('wilayah', 'siklus').prefetch_related('berita_list')

    # Status Tab Filter
    if status_tab in ['PENDING', 'TERVERIFIKASI', 'HOAKS']:
        events = events_qs.filter(status_verifikasi=status_tab)
    else:
        events = events_qs

    # Search & Dropdown Filters
    if search_query:
        events = events.filter(
            models.Q(jenis_bencana__icontains=search_query) |
            models.Q(berita_list__judul__icontains=search_query) |
            models.Q(wilayah__nama_wilayah__icontains=search_query)
        ).distinct()
    if provinsi_filter and provinsi_filter != 'Semua Provinsi (38)':
        events = events.filter(wilayah__nama_wilayah__icontains=provinsi_filter)
    if bencana_filter and bencana_filter != 'Semua Jenis Bencana':
        events = events.filter(jenis_bencana__icontains=bencana_filter)

    events = events.order_by('-created_at')

    # Pill Counter Stats
    counts = {
        'pending': events_qs.filter(status_verifikasi='PENDING').count(),
        'terverifikasi': events_qs.filter(status_verifikasi='TERVERIFIKASI').count(),
        'hoaks': events_qs.filter(status_verifikasi='HOAKS').count(),
        'semua': events_qs.count(),
    }

    # Data for Modals & Dropdowns
    provinces = MasterWilayah.objects.filter(level='PROVINSI').order_by('nama_wilayah')
    kab_kotas = MasterWilayah.objects.filter(level='KAB_KOTA').order_by('nama_wilayah')
    kecamatans = MasterWilayah.objects.filter(level='KECAMATAN').order_by('nama_wilayah')
    all_wilayah = MasterWilayah.objects.exclude(level='PROVINSI').select_related('parent', 'parent__parent').order_by('nama_wilayah')

    context = {
        'current_cycle': current_cycle,
        'status_tab': status_tab,
        'events': events,
        'counts': counts,
        'provinces': provinces,
        'kab_kotas': kab_kotas,
        'kecamatans': kecamatans,
        'all_wilayah': all_wilayah,
        'search_query': search_query,
        'provinsi_filter': provinsi_filter,
        'bencana_filter': bencana_filter,
        'now_wib': timezone.now().astimezone(WIB),
        'active_menu': 'dashboard',
    }
    return render(request, 'dashboard/index.html', context)


def export_center(request):
    """
    Menu 3: Pusat Ekspor Laporan & Pengesahan Sitrep Bagian A (PRD Section 4.3 & DESIGN Section 3.5).
    Menyediakan:
    - Pratinjau Naskah Dinas Resmi Pusdalops BNPB format cetak A4.
    - Kontrol status siklus: Draf Terbuka vs Terkunci Resmi.
    - Tombol Lock Snapshot & Emergency Unlock (Supervisor).
    - Ekspor berkas Word (.docx) & format siaran WhatsApp.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    all_verified = KejadianBencana.objects.filter(
        siklus=current_cycle,
        status_verifikasi='TERVERIFIKASI'
    )
    total_logbook_verified = all_verified.count()

    # Menu 3 Sitrep: Hanya menyertakan kejadian terpilih (masuk_laporan_harian=True)
    sitrep_events = all_verified.filter(
        masuk_laporan_harian=True
    ).select_related('wilayah').prefetch_related('berita_list').order_by('jenis_bencana', 'created_at')

    # Fallback cerdas: Jika belum ada yang ditandai secara eksplisit, tampilkan seluruh verified
    is_fallback = False
    if not sitrep_events.exists() and total_logbook_verified > 0:
        sitrep_events = all_verified.select_related('wilayah').prefetch_related('berita_list').order_by('jenis_bencana', 'created_at')
        is_fallback = True

    # Ringkasan Eksekutif Dampak Bencana
    stats = {
        'total_kejadian': sitrep_events.count(),
        'total_meninggal': sum(ev.korban_meninggal for ev in sitrep_events),
        'total_luka': sum(ev.korban_luka for ev in sitrep_events),
        'total_hilang': sum(ev.korban_hilang for ev in sitrep_events),
        'total_mengungsi': sum(ev.korban_mengungsi for ev in sitrep_events),
        'total_rusak_berat': sum(ev.rumah_rusak_berat for ev in sitrep_events),
        'total_rusak_sedang': sum(ev.rumah_rusak_sedang for ev in sitrep_events),
        'total_rusak_ringan': sum(ev.rumah_rusak_ringan for ev in sitrep_events),
        'total_terendam': sum(ev.rumah_terendam for ev in sitrep_events),
    }

    # Pengelompokan kejadian berdasarkan Jenis Bencana (A. BANJIR, B. GEMPA BUMI, ...)
    clusters = []
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    grouped = {}
    for ev in sitrep_events:
        grouped.setdefault(ev.jenis_bencana, []).append(ev)

    for i, (jenis, items) in enumerate(grouped.items()):
        clusters.append({
            'label': letters[i % len(letters)],
            'jenis': jenis,
            'items': items,
        })

    # Jejak Audit Siklus
    cycle_logs = LogAuditVerifikasi.objects.filter(siklus=current_cycle).order_by('-waktu_aksi')[:10]

    context = {
        'current_cycle': current_cycle,
        'verified_events': sitrep_events,
        'total_logbook_verified': total_logbook_verified,
        'is_fallback': is_fallback,
        'clusters': clusters,
        'stats': stats,
        'cycle_logs': cycle_logs,
        'now_wib': timezone.now().astimezone(WIB),
        'active_menu': 'export_center',
    }
    return render(request, 'dashboard/export_center.html', context)
