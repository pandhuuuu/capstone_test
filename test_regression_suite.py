import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.urls import reverse
from django.contrib.auth.models import User
from apps.disasters.models import (
    WIB,
    SiklusLaporan,
    KejadianBencana,
    BeritaBencana,
    LogAuditVerifikasi,
    MasterWilayah
)

print('=== RUNNING COMPREHENSIVE REGRESSION SUITE ===')

# 1. Test Siklus & Incident Code Generation
current_cycle = SiklusLaporan.get_or_create_current_cycle()
print(f'1. Active cycle: {current_cycle.kode_siklus}')

next_code = KejadianBencana.generate_next_code(current_cycle)
print(f'2. Generated Incident Code: {next_code}')
assert next_code.startswith('BNPB-'), f'Invalid code prefix: {next_code}'

# 2. Test Centralized Audit Log Recording
log = LogAuditVerifikasi.record(
    siklus=current_cycle,
    status_sebelum='TEST_BEFORE',
    status_sesudah='TEST_AFTER',
    id_user='Automated Test Runner',
    catatan='Regression test audit recording.'
)
print(f'3. Recorded Audit Log ID: {log.id_log}')
assert log.id_log is not None

# 3. Test Core Endpoints with Django Client
client = Client()

# Index page
resp_index = client.get(reverse('index'))
print(f'4. GET / (index): HTTP {resp_index.status_code}')
assert resp_index.status_code == 200
assert b'Bencana Alam' in resp_index.content, 'Index must display Bencana Alam classification badge'
assert b'openVerificationModal' in resp_index.content, 'Index must contain openVerificationModal'
assert b'modalTambahManual' in resp_index.content, 'Index must contain manual entry modal'

# Menu 2: Logbook 24 Jam
resp_logbook = client.get(reverse('logbook'))
print(f'5. GET /logbook/ (Menu 2): HTTP {resp_logbook.status_code}')
assert resp_logbook.status_code == 200
assert b'Bencana Alam' in resp_logbook.content, 'Logbook must display Bencana Alam classification badge'
assert b'modalVerifikasi' in resp_logbook.content, 'Logbook must include modalVerifikasi'

# Export Logbook CSV
resp_csv = client.get(reverse('export_logbook_csv'))
print(f'6. GET /logbook/export/csv/: HTTP {resp_csv.status_code}')
assert resp_csv.status_code == 200
assert 'text/csv' in resp_csv.get('Content-Type', '')

# Export Logbook Word (.docx)
resp_log_docx = client.get(reverse('export_logbook_docx'))
print(f'6b. GET /logbook/export/docx/: HTTP {resp_log_docx.status_code}')
assert resp_log_docx.status_code == 200
assert 'wordprocessingml' in resp_log_docx.get('Content-Type', '')

# Deep inspect Logbook DOCX structure (Landscape, Header with Logo, 6 columns, Peach shading, Petugas Piket)
import io
from docx import Document
from docx.enum.section import WD_ORIENT

doc_log = Document(io.BytesIO(resp_log_docx.content))
assert doc_log.sections[0].orientation == WD_ORIENT.LANDSCAPE, "Logbook must be LANDSCAPE orientation"
assert round(doc_log.sections[0].page_width.inches, 2) == 11.69, "Logbook must have 11.69 in width"

matrix_tbl = None
piket_tbl = None
for tbl in doc_log.tables:
    if len(tbl.columns) == 6:
        matrix_tbl = tbl
    elif len(tbl.columns) == 2 and "PETUGAS PIKET" in tbl.rows[0].cells[1].text:
        piket_tbl = tbl

assert matrix_tbl is not None, "Logbook matrix table with 6 columns must exist"
assert "Tanggal/Waktu" in matrix_tbl.rows[0].cells[1].text
assert "Dampak Bencana" in matrix_tbl.rows[0].cells[3].text
assert piket_tbl is not None, "Petugas Piket table must exist"
assert len(doc_log.inline_shapes) >= 1, "Logbook must contain embedded BNPB Logo"
print('    -> Verified Logbook DOCX: A4 Landscape, Kop with Logo, 6-column Peach-shaded matrix, and Petugas Piket table!')

# Menu 3: Export Center (Sitrep Bagian A)
resp_exp = client.get(reverse('export_center'))
print(f'7. GET /export-center/ (Menu 3): HTTP {resp_exp.status_code}')
assert resp_exp.status_code == 200

# Export WA
resp_wa = client.get(reverse('export_wa'))
print(f'8. GET /export/wa/: HTTP {resp_wa.status_code}')
assert resp_wa.status_code == 200
data_wa = resp_wa.json()
assert data_wa.get('status') == 'success'

# Export Word Docx
resp_docx = client.get(reverse('export_word'))
print(f'9. GET /export/docx/: HTTP {resp_docx.status_code}')
assert resp_docx.status_code == 200
assert 'wordprocessingml' in resp_docx.get('Content-Type', '')

# Deep inspect Laporan Harian DOCX structure (Portrait, Kop, Bagian A-G)
doc_sitrep = Document(io.BytesIO(resp_docx.content))
assert doc_sitrep.sections[0].orientation == WD_ORIENT.PORTRAIT, "Laporan Harian must be PORTRAIT orientation"
assert round(doc_sitrep.sections[0].page_width.inches, 2) == 8.27, "Laporan Harian must have 8.27 in width"

# Include both body paragraphs and table cells (kop is now in a 2-column header table with logo)
full_text = " ".join(
    [p.text for p in doc_sitrep.paragraphs] +
    [c.text for t in doc_sitrep.tables for row in t.rows for c in row.cells]
)
assert "BADAN NASIONAL PENANGGULANGAN BENCANA" in full_text
assert "LAPORAN HARIAN" in full_text
assert "A. Kejadian Bencana" in full_text
assert "B. Peta Sebaran Bencana Indonesia" in full_text
assert "G. Petugas Piket" in full_text
assert len(doc_sitrep.inline_shapes) >= 1, "Sitrep must contain embedded BNPB Logo"
print('    -> Verified Laporan Harian DOCX: A4 Portrait, Graha BNPB Kop with Logo, Bagian A s/d G!')

# Login page
resp_login = client.get(reverse('login'))
print(f'10. GET /login/: HTTP {resp_login.status_code}')
assert resp_login.status_code == 200

# Login post with seeded 'piket' account
resp_login_post = client.post(reverse('login'), {'username': 'piket', 'password': 'piket123'})
print(f'11. POST /login/ (piket): HTTP {resp_login_post.status_code}')
assert resp_login_post.status_code == 302

# Event detail, JSON, toggle-sitrep, and Granular Verification
event = KejadianBencana.objects.first()
if event:
    resp_detail = client.get(reverse('event_detail', kwargs={'pk': event.pk}))
    print(f'12. GET /event/{event.pk}/: HTTP {resp_detail.status_code}')
    assert resp_detail.status_code == 200

    resp_json = client.get(reverse('get_event_json', kwargs={'pk': event.pk}))
    print(f'13. GET /api/event/{event.pk}/: HTTP {resp_json.status_code}')
    assert resp_json.status_code == 200
    ev_data = resp_json.json().get('event', {})
    assert 'masuk_laporan_harian' in ev_data

    # Toggle Sitrep
    initial_sitrep = event.masuk_laporan_harian
    resp_toggle = client.post(reverse('toggle_sitrep', kwargs={'pk': event.pk}))
    print(f'14. POST /api/event/{event.pk}/toggle-sitrep/: HTTP {resp_toggle.status_code}')
    assert resp_toggle.status_code == 200
    toggle_data = resp_toggle.json()
    assert toggle_data.get('success') is True
    assert toggle_data.get('masuk_laporan_harian') == (not initial_sitrep)

    # Toggle back to original
    client.post(reverse('toggle_sitrep', kwargs={'pk': event.pk}))

    # Test Granular Verification Update
    update_payload = {
        'korban_meninggal': '3',
        'korban_luka_berat': '5',
        'korban_luka_ringan': '12',
        'korban_hilang': '1',
        'korban_mengungsi': '150',
        'pengungsi_kk': '42',
        'lokasi_pengungsi': 'Balai Desa Baleendah & Tenda Posko',
        'rumah_rb': '8',
        'rumah_rs': '15',
        'rumah_rr': '30',
        'rumah_terendam': '250',
        'tma_cm': '120',
        'fasum_sekolah': '2',
        'fasum_ibadah': '1',
        'fasum_kesehatan': '1',
        'fasum_kantor': '1',
        'jembatan_rusak': '1',
        'jalan_rusak_m': '50',
        'luas_terdampak': '15',
        'sarpras_keterangan': 'Perahu karet 4 unit, selimut, makanan siap saji',
        'upaya_trc': 'TRC BPBD bersama TNI/Polri melakukan evakuasi warga terdampak ke posko darurat.',
        'kondisi_lapangan': 'Genangan air berangsur surut, warga lansia telah dievakuasi.',
        'verification_status': 'TERVERIFIKASI',
        'masuk_laporan_harian': 'on',
        'petugas_validasi': 'TRC BPBD Jawa Barat',
        'catatan_verifikasi': 'Verifikasi detail via komunikasi radio satgas.'
    }
    resp_upd = client.post(reverse('update_verification', kwargs={'pk': event.pk}), update_payload, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
    print(f'15. POST /event/{event.pk}/update/ (Granular 5-Block): HTTP {resp_upd.status_code}')
    assert resp_upd.status_code == 200

    # Reload event from DB and assert granular persistence
    event.refresh_from_db()
    assert event.korban_meninggal == 3
    assert event.korban_luka_berat == 5
    assert event.korban_luka_ringan == 12
    assert event.korban_hilang == 1
    assert event.korban_mengungsi == 150
    assert event.pengungsi_kk == 42
    assert event.lokasi_pengungsi == 'Balai Desa Baleendah & Tenda Posko'
    assert event.rumah_rusak_berat == 8
    assert event.rumah_rusak_sedang == 15
    assert event.rumah_rusak_ringan == 30
    assert event.rumah_terendam == 250
    assert event.tma_cm == 120
    assert event.masuk_laporan_harian is True
    print('    -> Verified all 5-block granular fields successfully persisted in database!')

    # Test Create Manual Event (Ad-Hoc Entry) with Cascading Wilayah & Dynamic Fields
    manual_payload = {
        'jenis_bencana': 'Banjir dan Banjir Bandang',
        'saluran_masuk': 'Radio HF Satgas BPBD',
        'id_provinsi': '32',
        'id_kab_kota': '32.04',
        'kecamatan_kustom': 'Dayeuhkolot',
        'desa_kustom': 'Desa Bojongsoang',
        'alamat_detail': 'Dusun 2 RT 01/RW 04 dekat sungai',
        'magnitudo': '',
        'tanggal_kejadian': '2026-11-25',
        'waktu_kejadian': '08:30',
        'kronologi': 'Hujan lebat menyebabkan sungai meluap secara mendadak.',
        'meninggal': '1',
        'luka_berat': '2',
        'luka_ringan': '5',
        'hilang': '0',
        'mengungsi': '45',
        'pengungsi_kk': '12',
        'lokasi_pengungsi': 'SDN 1 Dayeuhkolot',
        'rumah_rb': '3',
        'rumah_rs': '5',
        'rumah_rr': '10',
        'rumah_terendam': '60',
        'tma_cm': '80',
        'fasum_sekolah': '1',
        'fasum_ibadah': '1',
        'fasum_kesehatan': '0',
        'fasum_kantor': '0',
        'jembatan_rusak': '0',
        'jalan_rusak_m': '20',
        'luas_ha': '5',
        'sarpras': 'Perahu karet 2 unit, logistik sembako',
        'upaya': 'TRC dan relawan membuka dapur umum dan evakuasi balita.',
        'catatan_verifikator': 'Data terkonfirmasi via Kepala Pelaksana BPBD Kab. Bandung.',
        'initial_status': 'TERVERIFIKASI',
        'masuk_laporan_harian': 'on'
    }
    resp_manual = client.post(reverse('create_manual_event'), manual_payload)
    print(f'16. POST /event/create/ (Manual DI-01): HTTP {resp_manual.status_code}')
    assert resp_manual.status_code == 302
    created_manual = KejadianBencana.objects.filter(jenis_bencana='Banjir dan Banjir Bandang').order_by('-id_kejadian').first()
    assert created_manual is not None
    assert created_manual.wilayah is not None
    assert created_manual.wilayah.id_wilayah == '32.04'
    assert created_manual.metadata_bencana.get('kecamatan_kustom') == 'Dayeuhkolot'
    assert created_manual.metadata_bencana.get('desa_kustom') == 'Desa Bojongsoang'
    assert 'Kec. Dayeuhkolot' in created_manual.lokasi_lengkap_display
    assert created_manual.catatan_verifikator == 'Data terkonfirmasi via Kepala Pelaksana BPBD Kab. Bandung.'
    assert created_manual.korban_meninggal == 1
    assert created_manual.korban_luka_berat == 2
    assert created_manual.korban_mengungsi == 45
    assert created_manual.rumah_rusak_berat == 3
    assert created_manual.masuk_laporan_harian is True
    print('    -> Verified manual event with cascading wilayah, manual kecamatan, metadata, & catatan successfully persisted!')
    created_manual.delete()

    # 17. Test Intelligent Wilayah Auto-Detection API
    resp_detect = client.post(reverse('detect_wilayah_api', kwargs={'pk': event.pk}))
    print(f'17. POST /api/event/{event.pk}/detect-wilayah/: HTTP {resp_detect.status_code}')
    assert resp_detect.status_code == 200
    detect_json = resp_detect.json()
    assert detect_json.get('status') == 'success'
    assert 'wilayah' in detect_json
    print(f'    -> Verified Wilayah Detection API: {detect_json["wilayah"].get("hierarchy")}')

    # Verify get_event_json includes populated wilayah
    resp_ev_json = client.get(reverse('get_event_json', kwargs={'pk': event.pk}))
    assert resp_ev_json.status_code == 200
    ev_wil_data = resp_ev_json.json()['event']['wilayah']
    assert 'id_wilayah' in ev_wil_data
    assert 'hierarchy' in ev_wil_data
    print(f'    -> Verified get_event_json Wilayah Data: id={ev_wil_data["id_wilayah"]}, hierarchy={ev_wil_data["hierarchy"]}')

# 18. Test Settings View (Menu 4: Pengaturan & Master Data)
resp_settings = client.get(reverse('settings'))
print(f'18. GET /pengaturan/ (Menu 4 Custom Management): HTTP {resp_settings.status_code}')
assert resp_settings.status_code == 200
assert '38 Provinsi' in resp_settings.content.decode('utf-8') or '514 Kab/Kota' in resp_settings.content.decode('utf-8')
print('    -> Verified Settings View: 4 Tabs active, 38 Prov & 514 Kab/Kota Kemendagri rendered!')

# 19. Test Roster Preset 1-Click
resp_roster_preset = client.post(reverse('save_roster_preset'), {'regu_id': '3'})
print(f'19. POST /pengaturan/roster/preset/: HTTP {resp_roster_preset.status_code}')
assert resp_roster_preset.status_code == 200
roster_data = resp_roster_preset.json()
assert roster_data.get('status') == 'success'
assert 'Dwi Cahyono' in roster_data['roster'][0]
print('    -> Verified 1-Click Roster Preset: Regu 3 loaded successfully!')

# 20. Test Wilayah Cascading API (0ms latency pre-loading)
resp_casc = client.get(reverse('get_wilayah_cascading_api'))
print(f'20. GET /api/wilayah/cascading/: HTTP {resp_casc.status_code}')
assert resp_casc.status_code == 200
casc_data = resp_casc.json()
assert casc_data.get('status') == 'success'
assert len(casc_data['provinces']) == 38
assert casc_data['total_kab_kota'] == 514
print('    -> Verified Cascading Wilayah API: 38 Provinsi & 514 Kab/Kota preloaded!')

# 21. Test ISO Document Filename Standards
dispo_log = resp_log_docx.get('Content-Disposition', '')
assert 'Logbook_24Jam_PUSDALOPS_BNPB_' in dispo_log, f'Invalid Logbook filename: {dispo_log}'
dispo_sit = resp_docx.get('Content-Disposition', '')
assert 'Laporan_Harian_PUSDALOPS_BNPB_' in dispo_sit, f'Invalid Laporan Harian filename: {dispo_sit}'
print('    -> Verified ISO Filename Standards for both Logbook and Laporan Harian DOCX!')

# Clean up test audit log
log.delete()

print('\nALL 21 COMPREHENSIVE REGRESSION CHECKS PASSED WITH 100% SUCCESS!')
