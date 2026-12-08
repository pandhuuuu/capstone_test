# apps/dashboard/views/logbook.py
import csv
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.db.models import Q
from apps.disasters.models import SiklusLaporan, KejadianBencana, LogAuditVerifikasi, WIB, MasterWilayah
from apps.dashboard.permissions import piket_or_admin_required
from apps.dashboard.services import build_logbook_docx


def logbook_view(request):
    """
    Menu 2: Logbook Bencana (24 Jam Operasional 07.00 - 07.00 WIB).
    Mendokumentasikan seluruh kejadian bencana yang tercatat dan terverifikasi
    selama 24 jam shift jaga meja piket Pusdalops BNPB.
    """
    siklus_code = request.GET.get('siklus')
    if siklus_code:
        current_cycle = get_object_or_404(SiklusLaporan, kode_siklus=siklus_code)
    else:
        current_cycle = SiklusLaporan.get_or_create_current_cycle()

    q_search = request.GET.get('q', '').strip()
    jenis_filter = request.GET.get('jenis', '').strip()

    # Logbook 24 Jam: 100% data yang masuk adalah kejadian yang SUDAH terverifikasi resmi di Dashboard
    events_qs = KejadianBencana.objects.filter(
        siklus=current_cycle,
        status_verifikasi='TERVERIFIKASI'
    ).select_related('wilayah').prefetch_related('berita_list')

    if jenis_filter:
        events_qs = events_qs.filter(jenis_bencana__icontains=jenis_filter)

    if q_search:
        events_qs = events_qs.filter(
            Q(kode_kejadian__icontains=q_search) |
            Q(jenis_bencana__icontains=q_search) |
            Q(wilayah__nama_wilayah__icontains=q_search) |
            Q(upaya__icontains=q_search) |
            Q(kondisi_mutakhir__icontains=q_search)
        )

    # Urutkan kronologis terbaru ke terlama
    events = events_qs.order_by('-waktu_kejadian_riil', '-created_at')

    # Statistik Khusus 24 Jam Logbook
    all_cycle_events = KejadianBencana.objects.filter(siklus=current_cycle)
    verified_events = all_cycle_events.filter(status_verifikasi='TERVERIFIKASI')

    stats = {
        'total_tercatat': all_cycle_events.count(),
        'total_terverifikasi': verified_events.count(),
        'total_sitrep': verified_events.filter(masuk_laporan_harian=True).count(),
        'total_meninggal': sum(ev.korban_meninggal for ev in verified_events),
        'total_luka_berat': sum(ev.korban_luka_berat for ev in verified_events),
        'total_luka_ringan': sum(ev.korban_luka_ringan for ev in verified_events),
        'total_hilang': sum(ev.korban_hilang for ev in verified_events),
        'total_mengungsi': sum(ev.korban_mengungsi for ev in verified_events),
        'total_rb': sum(ev.rumah_rusak_berat for ev in verified_events),
        'total_rs': sum(ev.rumah_rusak_sedang for ev in verified_events),
        'total_rr': sum(ev.rumah_rusak_ringan for ev in verified_events),
        'total_terendam': sum(ev.rumah_terendam for ev in verified_events),
        'total_fasum': sum(ev.fasum_rusak for ev in verified_events),
    }

    available_cycles = SiklusLaporan.objects.order_by('-waktu_buka')[:12]
    all_disaster_types = (
        all_cycle_events.values_list('jenis_bencana', flat=True)
        .distinct()
        .order_by('jenis_bencana')
    )

    # Data Wilayah untuk Modal Verifikasi di Halaman Logbook
    provinces = MasterWilayah.objects.filter(level='PROVINSI').order_by('nama_wilayah')
    kab_kotas = MasterWilayah.objects.filter(level='KAB_KOTA').order_by('nama_wilayah')
    kecamatans = MasterWilayah.objects.filter(level='KECAMATAN').order_by('nama_wilayah')
    all_wilayah = MasterWilayah.objects.exclude(level='PROVINSI').select_related('parent', 'parent__parent').order_by('nama_wilayah')
    status_filter = 'TERVERIFIKASI'

    context = {
        'current_cycle': current_cycle,
        'events': events,
        'stats': stats,
        'available_cycles': available_cycles,
        'all_disaster_types': all_disaster_types,
        'provinces': provinces,
        'kab_kotas': kab_kotas,
        'kecamatans': kecamatans,
        'all_wilayah': all_wilayah,
        'status_filter': status_filter,
        'q_search': q_search,
        'jenis_filter': jenis_filter,
        'now_wib': timezone.now().astimezone(WIB),
        'active_menu': 'logbook',
    }
    return render(request, 'dashboard/logbook.html', context)


@require_POST
def toggle_sitrep(request, pk):
    """
    AJAX Endpoint untuk mengubah apakah kejadian masuk ke Laporan Harian (Sitrep Bagian A).
    Hanya dapat diubah jika siklus belum dikunci.
    """
    kejadian = get_object_or_404(KejadianBencana, pk=pk)

    if kejadian.siklus.is_locked:
        return JsonResponse({
            'success': False,
            'message': 'Siklus operasional saat ini terkunci. Harap buka kunci terlebih dahulu.'
        }, status=403)

    # Toggle status
    new_status = not kejadian.masuk_laporan_harian
    kejadian.masuk_laporan_harian = new_status

    # Jika dimasukkan ke sitrep tapi status belum terverifikasi, auto-verifikasi
    if new_status and kejadian.status_verifikasi != 'TERVERIFIKASI':
        kejadian.status_verifikasi = 'TERVERIFIKASI'

    kejadian.save(update_fields=['masuk_laporan_harian', 'status_verifikasi', 'updated_at'])

    # Audit Trail
    status_label = "DIMASUKKAN ke" if new_status else "DIKELUARKAN dari"
    petugas_name = request.user.first_name or request.user.username if request.user.is_authenticated else "Operator Meja Piket"
    LogAuditVerifikasi.record(
        kejadian=kejadian,
        id_user=petugas_name,
        status_sebelum=kejadian.status_verifikasi,
        status_sesudah=kejadian.status_verifikasi,
        catatan=f"Status Laporan Harian: Kejadian {status_label} Laporan Harian (Sitrep Bagian A)."
    )

    return JsonResponse({
        'success': True,
        'id': kejadian.id_kejadian,
        'kode_kejadian': kejadian.kode_kejadian,
        'masuk_laporan_harian': kejadian.masuk_laporan_harian,
        'status_verifikasi': kejadian.status_verifikasi,
        'message': f"Kejadian {kejadian.kode_kejadian} berhasil {status_label} Laporan Harian."
    })


def export_logbook_csv(request):
    """
    Unduh Rekapitulasi Logbook Meja Piket 24 Jam Format CSV (Dapat dibuka di Microsoft Excel).
    """
    siklus_code = request.GET.get('siklus')
    if siklus_code:
        current_cycle = get_object_or_404(SiklusLaporan, kode_siklus=siklus_code)
    else:
        current_cycle = SiklusLaporan.get_or_create_current_cycle()

    events = KejadianBencana.objects.filter(
        siklus=current_cycle
    ).select_related('wilayah').order_by('waktu_kejadian_riil', 'created_at')

    filename = f"Logbook_Pusdalops_BNPB_{current_cycle.kode_siklus}.csv"
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        "No",
        "Kode Insiden",
        "Waktu Kejadian (WIB)",
        "Jenis Bencana",
        "Provinsi",
        "Kabupaten/Kota",
        "Kecamatan",
        "Meninggal (Jiwa)",
        "Luka Berat (Jiwa)",
        "Luka Ringan (Jiwa)",
        "Hilang (Jiwa)",
        "Mengungsi (Jiwa)",
        "Pengungsi (KK)",
        "Lokasi Pengungsian",
        "Rumah Rusak Berat (Unit)",
        "Rumah Rusak Sedang (Unit)",
        "Rumah Rusak Ringan (Unit)",
        "Rumah Terendam (Unit)",
        "Tinggi Air (cm)",
        "Fasum Rusak (Unit)",
        "Status Verifikasi",
        "Masuk Laporan Harian (Sitrep)",
        "Upaya Penanganan TRC BPBD",
        "Kondisi Mutakhir"
    ])

    for i, ev in enumerate(events, 1):
        prov = ""
        kab = ""
        kec = ""
        if ev.wilayah:
            if ev.wilayah.level == 'KECAMATAN':
                kec = ev.wilayah.nama_wilayah
                kab = ev.wilayah.parent.nama_wilayah if ev.wilayah.parent else ""
                prov = ev.wilayah.parent.parent.nama_wilayah if (ev.wilayah.parent and ev.wilayah.parent.parent) else ""
            elif ev.wilayah.level == 'KAB_KOTA':
                kab = ev.wilayah.nama_wilayah
                prov = ev.wilayah.parent.nama_wilayah if ev.wilayah.parent else ""
            else:
                prov = ev.wilayah.nama_wilayah

        waktu_str = ev.waktu_kejadian_text or (ev.waktu_kejadian_riil.astimezone(WIB).strftime('%d/%m/%Y %H:%M WIB') if ev.waktu_kejadian_riil else "-")

        writer.writerow([
            i,
            ev.kode_kejadian,
            waktu_str,
            ev.jenis_bencana,
            prov,
            kab,
            kec,
            ev.korban_meninggal,
            ev.korban_luka_berat,
            ev.korban_luka_ringan,
            ev.korban_hilang,
            ev.korban_mengungsi,
            ev.pengungsi_kk,
            ev.lokasi_pengungsi,
            ev.rumah_rusak_berat,
            ev.rumah_rusak_sedang,
            ev.rumah_rusak_ringan,
            ev.rumah_terendam,
            ev.tma_cm,
            ev.fasum_rusak,
            ev.status_verifikasi,
            "YA" if ev.masuk_laporan_harian else "TIDAK",
            ev.upaya,
            ev.kondisi_mutakhir
        ])

    return response


def export_logbook_docx(request):
    """
    Unduh Dokumen Resmi Microsoft Word (.docx) BUKU LOG OPERASIONAL / LOGBOOK BENCANA 24 JAM.
    Mendokumentasikan 100% kejadian terverifikasi dalam siklus operasional meja piket (07.00 - 07.00 WIB).
    """
    siklus_code = request.GET.get('siklus')
    if siklus_code:
        current_cycle = get_object_or_404(SiklusLaporan, kode_siklus=siklus_code)
    else:
        current_cycle = SiklusLaporan.get_or_create_current_cycle()

    events = KejadianBencana.objects.filter(
        siklus=current_cycle,
        status_verifikasi='TERVERIFIKASI'
    ).select_related('wilayah').prefetch_related('berita_list').order_by('waktu_kejadian_riil', 'created_at')

    buffer = build_logbook_docx(events, current_cycle)
    date_str = current_cycle.waktu_buka.astimezone(WIB).strftime('%Y%m%d')
    filename = f"Logbook_24Jam_PUSDALOPS_BNPB_{date_str}.docx"
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
