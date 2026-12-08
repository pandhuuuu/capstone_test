# apps/dashboard/views/export.py
from django.http import HttpResponse, JsonResponse
from apps.disasters.models import SiklusLaporan, KejadianBencana
from apps.dashboard.services import build_sitrep_docx, format_wa_sitrep


def export_word_report(request):
    """
    Ekspor Dokumen Microsoft Word (.docx) Bagian A BNPB.
    Menyertakan kejadian berstatus 'TERVERIFIKASI' yang dipilih masuk ke Laporan Harian (masuk_laporan_harian=True).
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    verified_events = KejadianBencana.objects.filter(
        siklus=current_cycle,
        status_verifikasi='TERVERIFIKASI'
    )

    sitrep_events = verified_events.filter(masuk_laporan_harian=True).order_by('created_at')
    if not sitrep_events.exists() and verified_events.exists():
        sitrep_events = verified_events.order_by('created_at')

    buffer = build_sitrep_docx(sitrep_events, current_cycle)
    date_str = current_cycle.waktu_buka.astimezone(current_cycle.waktu_buka.tzinfo).strftime('%Y%m%d')
    filename = f"Laporan_Harian_PUSDALOPS_BNPB_{date_str}.docx"
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def export_wa_summary(request):
    """
    Menghasilkan ringkasan teks siaran WhatsApp Pimpinan Pusdalops BNPB.
    Menyertakan kejadian berstatus 'TERVERIFIKASI' yang dipilih masuk ke Laporan Harian.
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    verified_events = KejadianBencana.objects.filter(
        siklus=current_cycle,
        status_verifikasi='TERVERIFIKASI'
    )

    sitrep_events = verified_events.filter(masuk_laporan_harian=True).order_by('jenis_bencana', 'created_at')
    if not sitrep_events.exists() and verified_events.exists():
        sitrep_events = verified_events.order_by('jenis_bencana', 'created_at')

    text_output = format_wa_sitrep(sitrep_events, current_cycle)
    return JsonResponse({"status": "success", "text": text_output})
