# apps/dashboard/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Autentikasi 3 Aktor
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    # Dashboard Grafik & Analitik Kebencanaan
    path("", views.index, name="index"),

    # Aktor 1: Halaman Khusus Verifikasi Bencana + Riwayat & Detail
    path("verifikasi/", views.verification_queue, name="verification_queue"),
    path("riwayat/", views.disaster_history, name="disaster_history"),
    path("kejadian/<str:event_id>/", views.event_detail, name="event_detail"),
    path("event/create/", views.create_manual_event, name="create_manual_event"),
    path("event/merge/", views.merge_events, name="merge_events"),
    path("event/<str:event_id>/update/", views.update_verification, name="update_verification"),
    path("event/<str:event_id>/delete/", views.delete_event_view, name="delete_event"),
    path("event/<str:event_id>/status-quick/", views.quick_status_change, name="quick_status_change"),
    path("api/event/<str:event_id>/", views.get_event_json, name="get_event_json"),
    path("api/wilayah/options/", views.api_wilayah_options, name="api_wilayah_options"),
    path("verifikasi/export/wa-pending/", views.export_pending_wa, name="export_pending_wa"),
    path("api/sync/", views.sync_now, name="sync_now"),
    path("api/cron/sync/", views.cron_sync_now, name="cron_sync_now"),

    # Aktor 2: Penyusunan Logbook (User Penyusun)
    path("logbook/", views.logbook_workspace, name="logbook_workspace"),
    path("logbook/save/", views.save_logbook, name="save_logbook"),
    path("logbook/export/docx/", views.export_logbook_docx, name="export_logbook_docx"),
    path("logbook/export/pdf/", views.export_logbook_pdf, name="export_logbook_pdf"),

    # Aktor 2: Penyusunan Draft Laporan (Live Edit) & Ekspor DOCX / PDF / WA
    path("laporan/", views.report_workspace, name="report_workspace"),
    path("laporan/save/", views.save_report_draft, name="save_report_draft"),
    path("laporan/upload-kop-logo/", views.upload_report_kop_logo, name="upload_report_kop_logo"),
    path("laporan/export/docx/", views.export_word_report, name="export_word"),
    path("laporan/export/pdf/", views.export_pdf_report, name="export_pdf"),
    path("laporan/export/wa/", views.export_wa_summary, name="export_wa"),

    # Aktor 3: Panel Administrator (Siklus 24 Jam, Akun/RBAC, Pengaturan, Master Kategori)
    path("admin-panel/", views.admin_panel, name="admin_panel"),
    path("admin-panel/cycles/create/", views.admin_create_cycle, name="admin_create_cycle"),
    path("admin-panel/cycles/lock/", views.lock_cycle, name="lock_cycle"),
    path("admin-panel/cycles/unlock/", views.unlock_cycle, name="unlock_cycle"),
    path("admin-panel/users/save/", views.admin_save_user, name="admin_save_user"),
    path("admin-panel/users/<str:user_id>/delete/", views.admin_delete_user, name="admin_delete_user"),
    path("admin-panel/settings/save/", views.admin_save_setting, name="admin_save_setting"),
    path("admin-panel/settings/kop/", views.admin_save_kop, name="admin_save_kop"),
    path("admin-panel/categories/save/", views.admin_save_category, name="admin_save_category"),
]
