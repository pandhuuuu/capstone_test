# apps/dashboard/views/__init__.py
"""
Modular views package for apps.dashboard.
Preserves 100% backward compatibility with public interface.
"""
from .dashboard import index, export_center
from .logbook import logbook_view, toggle_sitrep, export_logbook_csv, export_logbook_docx
from .events import (
    event_detail,
    get_event_json,
    detect_wilayah_api,
    update_verification,
    create_manual_event,
    merge_events,
    quick_status_change,
    get_wilayah_cascading_api,
)
from .cycle import lock_cycle, unlock_cycle
from .export import export_word_report, export_wa_summary
from .sync import sync_now
from .auth import login_view, logout_view
from .settings import settings_view, save_roster_preset, add_custom_wilayah

__all__ = [
    'index',
    'logbook_view',
    'toggle_sitrep',
    'export_logbook_csv',
    'export_logbook_docx',
    'export_center',
    'settings_view',
    'save_roster_preset',
    'add_custom_wilayah',
    'event_detail',
    'get_event_json',
    'detect_wilayah_api',
    'update_verification',
    'create_manual_event',
    'merge_events',
    'quick_status_change',
    'get_wilayah_cascading_api',
    'lock_cycle',
    'unlock_cycle',
    'export_word_report',
    'export_wa_summary',
    'sync_now',
    'login_view',
    'logout_view',
]
