# apps/dashboard/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('logbook/', views.logbook_view, name='logbook'),
    path('logbook/export/csv/', views.export_logbook_csv, name='export_logbook_csv'),
    path('logbook/export/docx/', views.export_logbook_docx, name='export_logbook_docx'),
    path('api/event/<int:pk>/toggle-sitrep/', views.toggle_sitrep, name='toggle_sitrep'),
    path('event/create/', views.create_manual_event, name='create_manual_event'),
    path('event/merge/', views.merge_events, name='merge_events'),
    path('event/<int:pk>/', views.event_detail, name='event_detail'),
    path('event/<int:pk>/update/', views.update_verification, name='update_verification'),
    path('event/<int:pk>/status-quick/', views.quick_status_change, name='quick_status_change'),
    path('api/event/<int:pk>/', views.get_event_json, name='get_event_json'),
    path('api/event/<int:pk>/detect-wilayah/', views.detect_wilayah_api, name='detect_wilayah_api'),
    path('api/wilayah/cascading/', views.get_wilayah_cascading_api, name='get_wilayah_cascading_api'),
    path('export/docx/', views.export_word_report, name='export_word'),
    path('export/wa/', views.export_wa_summary, name='export_wa'),
    path('export-center/', views.export_center, name='export_center'),
    path('pengaturan/', views.settings_view, name='settings'),
    path('pengaturan/roster/preset/', views.save_roster_preset, name='save_roster_preset'),
    path('pengaturan/wilayah/add/', views.add_custom_wilayah, name='add_custom_wilayah'),
    path('cycle/lock/', views.lock_cycle, name='lock_cycle'),
    path('cycle/unlock/', views.unlock_cycle, name='unlock_cycle'),
    path('api/sync/', views.sync_now, name='sync_now'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
]
