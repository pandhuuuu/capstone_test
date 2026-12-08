# apps/dashboard/views/sync.py
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from apps.dashboard.permissions import piket_or_admin_required


@require_POST
@piket_or_admin_required
def sync_now(request):
    """Trigger manual sinkronisasi data live multi-sumber."""
    try:
        from apps.ingestion.live_sync import run_live_ingestion_pipeline
        result = run_live_ingestion_pipeline()
        return JsonResponse(result)
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)
