# apps/dashboard/views/cycle.py
from django.shortcuts import redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from apps.disasters.models import SiklusLaporan, LogAuditVerifikasi
from apps.dashboard.permissions import admin_required


@require_POST
@admin_required
def lock_cycle(request):
    """
    Mengunci siklus pemantauan 24 jam (Lock Snapshot) oleh Supervisor.
    Setelah dikunci, data berstatus Read-Only untuk mencegah perubahan tanpa izin.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    supervisor_name = request.POST.get('supervisor_name', 'Kasubdit Pengendalian Operasi').strip() or 'Kasubdit Pengendalian Operasi'
    catatan = request.POST.get('catatan', 'Pengesahan dan penguncian resmi laporan siklus 24 jam untuk penyerahan ke Kepala BNPB.').strip()

    if current_cycle.is_locked:
        return JsonResponse({"status": "error", "message": "Siklus ini sudah terkunci sebelumnya."}, status=400)

    current_cycle.is_locked = True
    current_cycle.locked_by = supervisor_name
    current_cycle.locked_at = timezone.now()
    current_cycle.save()

    # Catat audit log terpusat
    LogAuditVerifikasi.record(
        siklus=current_cycle,
        id_user=supervisor_name,
        shift='Supervisor Pusdalops',
        status_sebelum='DRAF_TERBUKA',
        status_sesudah='TERKUNCI_RESMI',
        catatan=catatan
    )

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json':
        return JsonResponse({
            "status": "success",
            "message": f"Siklus {current_cycle.kode_siklus} berhasil dikunci secara resmi oleh {supervisor_name}."
        })
    return redirect('export_center')


@require_POST
@admin_required
def unlock_cycle(request):
    """
    Buka Kunci Darurat (Emergency Unlock) oleh Supervisor.
    Wajib menyertakan alasan pembukaan kunci untuk akuntabilitas dinas Pusdalops.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    supervisor_name = request.POST.get('supervisor_name', 'Supervisor Pusdalops').strip() or 'Supervisor Pusdalops'
    alasan_unlock = request.POST.get('alasan_unlock', '').strip()

    if not current_cycle.is_locked:
        return JsonResponse({"status": "error", "message": "Siklus ini saat ini tidak terkunci."}, status=400)

    if not alasan_unlock:
        return JsonResponse({"status": "error", "message": "Alasan pembukaan kunci darurat wajib diisi demi kepatuhan audit!"}, status=400)

    current_cycle.is_locked = False
    current_cycle.locked_by = None
    current_cycle.locked_at = None
    current_cycle.save()

    # Catat audit log terpusat
    LogAuditVerifikasi.record(
        siklus=current_cycle,
        id_user=supervisor_name,
        shift='Supervisor Pusdalops',
        status_sebelum='TERKUNCI_RESMI',
        status_sesudah='DRAF_TERBUKA',
        catatan=f"EMERGENCY UNLOCK: {alasan_unlock}"
    )

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json':
        return JsonResponse({
            "status": "success",
            "message": f"Siklus {current_cycle.kode_siklus} berhasil dibuka kuncinya. Data kembali dapat dimutakhirkan."
        })
    return redirect('export_center')
