# apps/dashboard/views/events.py
import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone
from apps.dashboard.permissions import piket_or_admin_required
from apps.disasters.models import (
    WIB,
    MasterWilayah,
    SiklusLaporan,
    KejadianBencana,
    BeritaBencana,
    LogAuditVerifikasi,
)
from apps.analytics.kemendagri_matcher import KemendagriMatcher


def event_detail(request, pk):
    """
    Halaman detail terdedikasi untuk suatu kejadian bencana.
    """
    event = get_object_or_404(
        KejadianBencana.objects.select_related('wilayah', 'siklus').prefetch_related('berita_list', 'audit_logs'),
        pk=pk
    )
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    context = {
        'event': event,
        'current_cycle': current_cycle,
        'now_wib': timezone.now().astimezone(WIB),
    }
    return render(request, 'dashboard/detail.html', context)


@require_GET
def get_event_json(request, pk):
    """
    Mengembalikan data kejadian dalam format JSON untuk kebutuhan pemuatan modal verifikasi via AJAX.
    Melakukan auto-deteksi wilayah cerdas on-the-fly jika kejadian belum terhubung ke MasterWilayah.
    """
    event = get_object_or_404(
        KejadianBencana.objects.select_related('wilayah', 'siklus').prefetch_related('berita_list'),
        pk=pk
    )

    # Auto-deteksi wilayah on-the-fly jika belum terasosiasi
    if not event.wilayah:
        try:
            matcher = KemendagriMatcher()
            text_corpus = f"{event.jenis_bencana} {event.upaya or ''} {event.kondisi_mutakhir or ''}"
            for b in event.berita_list.all():
                text_corpus += f" {b.judul} {b.isi_ringkas or ''}"

            match_res = matcher.match_hierarchy_from_text(text_corpus)
            if match_res and match_res.get('id_wilayah'):
                wil_obj = MasterWilayah.objects.filter(id_wilayah=match_res['id_wilayah']).first()
                if wil_obj:
                    event.wilayah = wil_obj
                    event.save(update_fields=['wilayah'])
        except Exception:
            pass

    lead = event.lead_article

    wilayah_data = {
        "id_wilayah": event.wilayah.id_wilayah if event.wilayah else "",
        "nama_wilayah": event.wilayah.nama_wilayah if event.wilayah else "",
        "hierarchy": event.wilayah.hierarchy_display if event.wilayah else "Wilayah Nasional",
        "provinsi_id": "",
        "kab_kota_id": "",
        "kecamatan_id": ""
    }

    if event.wilayah:
        if event.wilayah.level == 'KECAMATAN':
            wilayah_data['kecamatan_id'] = event.wilayah.id_wilayah
            if event.wilayah.parent:
                wilayah_data['kab_kota_id'] = event.wilayah.parent.id_wilayah
                if event.wilayah.parent.parent:
                    wilayah_data['provinsi_id'] = event.wilayah.parent.parent.id_wilayah
        elif event.wilayah.level == 'KAB_KOTA':
            wilayah_data['kab_kota_id'] = event.wilayah.id_wilayah
            if event.wilayah.parent:
                wilayah_data['provinsi_id'] = event.wilayah.parent.id_wilayah
        elif event.wilayah.level == 'PROVINSI':
            wilayah_data['provinsi_id'] = event.wilayah.id_wilayah

    data = {
        "id": event.id_kejadian,
        "id_kejadian": event.id_kejadian,
        "kode_kejadian": event.kode_kejadian,
        "jenis_bencana": event.jenis_bencana,
        "status_verifikasi": event.status_verifikasi,
        "masuk_laporan_harian": event.masuk_laporan_harian,
        "is_critical": event.is_critical,
        "waktu_kejadian_text": event.waktu_kejadian_text or "",
        "waktu_kejadian_riil": event.waktu_kejadian_riil.strftime('%Y-%m-%d') if event.waktu_kejadian_riil else "",
        "waktu_kejadian_jam": event.waktu_kejadian_riil.strftime('%H:%M') if event.waktu_kejadian_riil else "",
        "upaya": event.upaya,
        "kondisi_mutakhir": event.kondisi_mutakhir,
        "wilayah": wilayah_data,
        "dampak_korban": event.dampak_korban or {},
        "dampak_kerusakan": event.dampak_kerusakan or {},
        "metadata_bencana": event.metadata_bencana or {},
        "catatan_verifikator": event.catatan_verifikator or "",
        "lead_judul": lead.judul if lead else f"Kejadian {event.jenis_bencana}",
        "lead_portal": lead.nama_portal if lead else "Pusdalops BNPB",
        "lead_url": lead.url_artikel if lead else "#",
        "lead_ringkas": lead.isi_ringkas if lead else "",
        "lead_waktu": lead.waktu_terbit.strftime('%d/%m/%Y %H:%M WIB') if (lead and lead.waktu_terbit) else ""
    }
    return JsonResponse({"status": "success", "event": data})


@require_POST
@piket_or_admin_required
def detect_wilayah_api(request, pk):
    """
    API 1-Click untuk mendeteksi ulang wilayah secara cerdas via NLP/Kemendagri Matcher
    berdasarkan judul, ringkasan, dan teks artikel rujukan siber.
    """
    event = get_object_or_404(
        KejadianBencana.objects.select_related('wilayah', 'siklus').prefetch_related('berita_list'),
        pk=pk
    )
    matcher = KemendagriMatcher()
    text_corpus = f"{event.jenis_bencana} {event.upaya or ''} {event.kondisi_mutakhir or ''}"
    for b in event.berita_list.all():
        text_corpus += f" {b.judul} {b.isi_ringkas or ''}"

    match_res = matcher.match_hierarchy_from_text(text_corpus)
    if match_res and match_res.get('id_wilayah'):
        wil_obj = MasterWilayah.objects.filter(id_wilayah=match_res['id_wilayah']).first()
        if wil_obj:
            event.wilayah = wil_obj
            event.save(update_fields=['wilayah'])
            return JsonResponse({
                'status': 'success',
                'detected': True,
                'wilayah': {
                    'id_wilayah': wil_obj.id_wilayah,
                    'nama_wilayah': wil_obj.nama_wilayah,
                    'hierarchy': wil_obj.hierarchy_display,
                    'matched_name': match_res.get('matched_name', '')
                },
                'message': f"Wilayah berhasil terdeteksi otomatis: {wil_obj.hierarchy_display} (Kode Kemendagri: {wil_obj.id_wilayah})"
            })

    return JsonResponse({
        'status': 'success',
        'detected': False,
        'wilayah': {
            'id_wilayah': event.wilayah.id_wilayah if event.wilayah else '',
            'nama_wilayah': event.wilayah.nama_wilayah if event.wilayah else '',
            'hierarchy': event.wilayah.hierarchy_display if event.wilayah else 'Belum Terdeteksi',
        },
        'message': "Tidak ditemukan kecocokan entitas nama kabupaten/kota atau provinsi pada teks berita rujukan."
    })


@require_POST
@piket_or_admin_required
def update_verification(request, pk):
    """
    Menyimpan pembaruan hasil verifikasi lapangan 5 blok dari modal verifikasi.
    """
    event = get_object_or_404(KejadianBencana, pk=pk)
    old_status = event.status_verifikasi

    # 1. Wilayah Administratif Berjenjang (Cascading Hierarchy)
    id_kab_kota = request.POST.get('id_kab_kota')
    id_provinsi = request.POST.get('id_provinsi')
    id_kecamatan = request.POST.get('id_kecamatan')
    id_wilayah = id_kecamatan or id_kab_kota or id_provinsi or request.POST.get('id_wilayah')

    if id_wilayah:
        wilayah_obj = MasterWilayah.objects.filter(id_wilayah=id_wilayah).first()
        if wilayah_obj:
            event.wilayah = wilayah_obj

    # 1.b. Jenis Bencana Resmi (UU 24/2007)
    jenis_bencana_post = request.POST.get('jenis_bencana')
    if jenis_bencana_post:
        event.jenis_bencana = jenis_bencana_post.strip()

    # 1.c. Metadata Bencana Khusus (Smart Fields & Manual Subdistricts)
    meta = dict(event.metadata_bencana or {})
    kecamatan_input = request.POST.get('kecamatan_kustom') or request.POST.get('nama_kecamatan')
    if kecamatan_input is not None:
        meta['kecamatan_kustom'] = kecamatan_input.strip()
    if request.POST.get('desa_kustom'):
        meta['desa_kustom'] = request.POST.get('desa_kustom').strip()
    if request.POST.get('alamat_detail'):
        meta['alamat_detail'] = request.POST.get('alamat_detail').strip()
    if request.POST.get('magnitudo'):
        meta['magnitudo'] = request.POST.get('magnitudo').strip()
    if request.POST.get('kedalaman_km'):
        meta['kedalaman_km'] = request.POST.get('kedalaman_km').strip()
    if request.POST.get('skala_mmi'):
        meta['skala_mmi'] = request.POST.get('skala_mmi').strip()
    if request.POST.get('nama_gunung'):
        meta['nama_gunung'] = request.POST.get('nama_gunung').strip()
    if request.POST.get('status_gunung'):
        meta['status_gunung'] = request.POST.get('status_gunung').strip()
    event.metadata_bencana = meta

    if request.POST.get('catatan_verifikator') is not None:
        event.catatan_verifikator = request.POST.get('catatan_verifikator').strip()

    # 2. Waktu Kejadian Riil
    tanggal_str = request.POST.get('incident_date')
    waktu_str = request.POST.get('incident_time')
    if tanggal_str and waktu_str:
        try:
            time_part = waktu_str.replace(" WIB", "").strip()
            dt_raw = datetime.datetime.strptime(f"{tanggal_str} {time_part}", "%Y-%m-%d %H:%M")
            event.waktu_kejadian_riil = dt_raw.replace(tzinfo=WIB)
            event.waktu_kejadian_text = f"{dt_raw.strftime('%d/%m/%Y')} {time_part} WIB"
        except Exception:
            event.waktu_kejadian_text = f"{tanggal_str} {waktu_str}"

    # 3. Fakta Dampak Lapangan (Detail Granular Sesuai Masukan Stakeholder)
    korban = dict(event.dampak_korban or {})
    korban['meninggal'] = int(request.POST.get('korban_meninggal', 0) or 0)
    korban['luka_berat'] = int(request.POST.get('korban_luka_berat', 0) or 0)
    korban['luka_ringan'] = int(request.POST.get('korban_luka_ringan', request.POST.get('korban_luka', 0)) or 0)
    korban['hilang'] = int(request.POST.get('korban_hilang', 0) or 0)
    korban['mengungsi'] = int(request.POST.get('korban_mengungsi', 0) or 0)
    korban['pengungsi_kk'] = int(request.POST.get('pengungsi_kk', 0) or 0)
    korban['lokasi_pengungsi'] = request.POST.get('lokasi_pengungsi', korban.get('lokasi_pengungsi', '')).strip()
    event.dampak_korban = korban

    kerusakan = dict(event.dampak_kerusakan or {})
    kerusakan['rumah_rb'] = int(request.POST.get('rumah_rb', 0) or 0)
    kerusakan['rumah_rs'] = int(request.POST.get('rumah_rs', 0) or 0)
    kerusakan['rumah_rr'] = int(request.POST.get('rumah_rr', 0) or 0)
    kerusakan['rumah_terendam'] = int(request.POST.get('rumah_terendam', 0) or 0)
    kerusakan['tma_cm'] = int(request.POST.get('tma_cm', 0) or 0)
    kerusakan['fasum_sekolah'] = int(request.POST.get('fasum_sekolah', 0) or 0)
    kerusakan['fasum_ibadah'] = int(request.POST.get('fasum_ibadah', 0) or 0)
    kerusakan['fasum_kesehatan'] = int(request.POST.get('fasum_kesehatan', 0) or 0)
    kerusakan['fasum_kantor'] = int(request.POST.get('fasum_kantor', 0) or 0)
    kerusakan['jembatan_rusak'] = int(request.POST.get('jembatan_rusak', 0) or 0)
    kerusakan['jalan_rusak_m'] = int(request.POST.get('jalan_rusak_m', 0) or 0)
    kerusakan['luas_ha'] = int(request.POST.get('luas_terdampak', request.POST.get('luas_ha', 0)) or 0)
    kerusakan['sarpras_keterangan'] = request.POST.get('sarpras_keterangan', request.POST.get('kebutuhan_mendesak', kerusakan.get('sarpras_keterangan', ''))).strip()
    kerusakan['fasum'] = (
        kerusakan['fasum_sekolah'] + kerusakan['fasum_ibadah'] +
        kerusakan['fasum_kesehatan'] + kerusakan['fasum_kantor']
    )
    event.dampak_kerusakan = kerusakan

    # 4. Upaya TRC & Kondisi
    if request.POST.get('upaya_trc'):
        event.upaya = request.POST.get('upaya_trc').strip()
    if request.POST.get('kondisi_lapangan'):
        event.kondisi_mutakhir = request.POST.get('kondisi_lapangan').strip()

    # 5. Keputusan Status & Jejak Audit
    new_status = request.POST.get('verification_status', old_status).upper()
    if new_status in ['PENDING', 'TERVERIFIKASI', 'HOAKS']:
        event.status_verifikasi = new_status

    # Seleksi Laporan Harian (Sitrep Bagian A)
    if 'masuk_laporan_harian' in request.POST:
        val = request.POST.get('masuk_laporan_harian')
        event.masuk_laporan_harian = (val in ['1', 'true', 'True', 'on'])
    elif new_status == 'HOAKS':
        event.masuk_laporan_harian = False

    event.save()

    # Catat Log Audit Forensik terpusat
    petugas = request.POST.get('petugas_validasi', 'Personel TRC Lapangan')
    catatan = request.POST.get('catatan_verifikasi', 'Pembaruan verifikasi via modal lapangan')
    LogAuditVerifikasi.record(
        kejadian=event,
        id_user="Operator Shift 1 (Budi)",
        shift="Shift 1 (07.00 - 15.00 WIB)",
        status_sebelum=old_status,
        status_sesudah=event.status_verifikasi,
        kontak_bpbd_dihubungi=petugas,
        catatan=catatan
    )

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('ajax'):
        return JsonResponse({"status": "success", "message": f"Kejadian {event.kode_kejadian} berhasil diperbarui!"})

    return redirect('index')


@require_POST
@piket_or_admin_required
def create_manual_event(request):
    """
    Menyimpan laporan kejadian manual ad-hoc (FORM: DI-01/BNPB).
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    now = timezone.now().astimezone(WIB)

    # Generate sequential incident code terpusat
    new_code = KejadianBencana.generate_next_code(current_cycle)

    jenis_bencana = request.POST.get('jenis_bencana', 'Banjir').strip()
    saluran_masuk = request.POST.get('saluran_masuk', 'Telepon/Radio Satgas BPBD').strip()

    # Wilayah Kemendagri Berjenjang
    id_kecamatan = request.POST.get('id_kecamatan')
    id_kab_kota = request.POST.get('id_kab_kota')
    id_provinsi = request.POST.get('id_provinsi')
    id_wilayah = id_kecamatan or id_kab_kota or id_provinsi or request.POST.get('id_wilayah')
    wilayah_obj = MasterWilayah.objects.filter(id_wilayah=id_wilayah).first() if id_wilayah else None

    # Metadata Bencana Khusus (Smart Fields & Manual Subdistricts)
    meta = {}
    kecamatan_input = request.POST.get('kecamatan_kustom') or request.POST.get('nama_kecamatan')
    if kecamatan_input:
        meta['kecamatan_kustom'] = kecamatan_input.strip()
    if request.POST.get('desa_kustom'):
        meta['desa_kustom'] = request.POST.get('desa_kustom').strip()
    if request.POST.get('alamat_detail') or request.POST.get('landmark'):
        meta['alamat_detail'] = (request.POST.get('alamat_detail') or request.POST.get('landmark')).strip()
    if request.POST.get('magnitudo'):
        meta['magnitudo'] = request.POST.get('magnitudo').strip()
    if request.POST.get('kedalaman_km'):
        meta['kedalaman_km'] = request.POST.get('kedalaman_km').strip()
    if request.POST.get('skala_mmi'):
        meta['skala_mmi'] = request.POST.get('skala_mmi').strip()
    if request.POST.get('nama_gunung'):
        meta['nama_gunung'] = request.POST.get('nama_gunung').strip()
    if request.POST.get('status_gunung'):
        meta['status_gunung'] = request.POST.get('status_gunung').strip()

    catatan_verifikator = request.POST.get('catatan_verifikator', '').strip()

    # Waktu
    tanggal_str = request.POST.get('tanggal_kejadian', now.strftime('%Y-%m-%d'))
    waktu_str = request.POST.get('waktu_kejadian', now.strftime('%H:%M'))
    try:
        dt_raw = datetime.datetime.strptime(f"{tanggal_str} {waktu_str}", "%Y-%m-%d %H:%M")
        waktu_riil = dt_raw.replace(tzinfo=WIB)
        waktu_text = f"{dt_raw.strftime('%d/%m/%Y')} {waktu_str} WIB"
    except Exception:
        waktu_riil = now
        waktu_text = f"{now.strftime('%d/%m/%Y')} {now.strftime('%H:%M')} WIB"

    # Kronologi & Dampak Detail Sesuai Masukan Stakeholder
    kronologi = request.POST.get('kronologi', 'Laporan ad-hoc via satgas daerah').strip()
    sarpras = request.POST.get('sarpras', request.POST.get('sarpras_keterangan', '')).strip()
    upaya = request.POST.get('upaya', 'BPBD setempat menuju lokasi asesmen').strip()

    dampak_korban = {
        "meninggal": int(request.POST.get('meninggal', request.POST.get('korban_meninggal', 0)) or 0),
        "luka_berat": int(request.POST.get('luka_berat', request.POST.get('korban_luka_berat', 0)) or 0),
        "luka_ringan": int(request.POST.get('luka_ringan', request.POST.get('luka', request.POST.get('korban_luka_ringan', 0))) or 0),
        "hilang": int(request.POST.get('hilang', request.POST.get('korban_hilang', 0)) or 0),
        "mengungsi": int(request.POST.get('mengungsi', request.POST.get('korban_mengungsi', 0)) or 0),
        "pengungsi_kk": int(request.POST.get('pengungsi_kk', 0) or 0),
        "lokasi_pengungsi": request.POST.get('lokasi_pengungsi', 'Posko Darurat Lapangan').strip()
    }

    fasum_sekolah = int(request.POST.get('fasum_sekolah', 0) or 0)
    fasum_ibadah = int(request.POST.get('fasum_ibadah', 0) or 0)
    fasum_kesehatan = int(request.POST.get('fasum_kesehatan', 0) or 0)
    fasum_kantor = int(request.POST.get('fasum_kantor', 0) or 0)
    fasum_total = int(request.POST.get('fasum', 0) or 0) or (fasum_sekolah + fasum_ibadah + fasum_kesehatan + fasum_kantor)

    dampak_kerusakan = {
        "rumah_rb": int(request.POST.get('rumah_rb', 0) or 0),
        "rumah_rs": int(request.POST.get('rumah_rs', 0) or 0),
        "rumah_rr": int(request.POST.get('rumah_rr', 0) or 0),
        "rumah_terendam": int(request.POST.get('rumah_terendam', 0) or 0),
        "tma_cm": int(request.POST.get('tma_cm', 0) or 0),
        "fasum_sekolah": fasum_sekolah,
        "fasum_ibadah": fasum_ibadah,
        "fasum_kesehatan": fasum_kesehatan,
        "fasum_kantor": fasum_kantor,
        "jembatan_rusak": int(request.POST.get('jembatan_rusak', 0) or 0),
        "jalan_rusak_m": int(request.POST.get('jalan_rusak_m', 0) or 0),
        "luas_ha": int(request.POST.get('luas_ha', request.POST.get('luas_terdampak', 0)) or 0),
        "fasum": fasum_total,
        "sarpras_keterangan": sarpras
    }

    initial_status = request.POST.get('initial_status', 'PENDING').upper()
    if initial_status not in ['PENDING', 'TERVERIFIKASI']:
        initial_status = 'PENDING'

    masuk_sitrep = (request.POST.get('masuk_laporan_harian') in ['1', 'true', 'True', 'on'])
    if masuk_sitrep and initial_status != 'TERVERIFIKASI':
        initial_status = 'TERVERIFIKASI'

    kejadian = KejadianBencana.objects.create(
        kode_kejadian=new_code,
        siklus=current_cycle,
        jenis_bencana=jenis_bencana,
        wilayah=wilayah_obj,
        waktu_kejadian_riil=waktu_riil,
        waktu_kejadian_text=waktu_text,
        dampak_korban=dampak_korban,
        dampak_kerusakan=dampak_kerusakan,
        upaya=upaya,
        kondisi_mutakhir="Dalam penanganan awal tim gabungan satgas.",
        status_verifikasi=initial_status,
        masuk_laporan_harian=masuk_sitrep,
        is_manual_entry=True,
        metadata_bencana=meta,
        catatan_verifikator=catatan_verifikator
    )

    # Buat berita lead internal
    judul_lead = f"Laporan {jenis_bencana} di {wilayah_obj.hierarchy_display if wilayah_obj else 'Wilayah Nasional'}"
    BeritaBencana.objects.create(
        kejadian=kejadian,
        judul=judul_lead,
        url_artikel="#",
        nama_portal=saluran_masuk,
        isi_ringkas=kronologi,
        waktu_terbit=waktu_riil,
        similarity_score=1.0,
        is_master_source=True
    )

    # Audit log terpusat
    LogAuditVerifikasi.record(
        kejadian=kejadian,
        id_user="Operator Shift 1 (Budi)",
        shift="Shift 1 (07.00 - 15.00 WIB)",
        status_sebelum="INPUT_BARU",
        status_sesudah=initial_status,
        kontak_bpbd_dihubungi=saluran_masuk,
        catatan="Input manual formulir DI-01/BNPB ke dalam siklus aktif."
    )

    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.GET.get('ajax'):
        return JsonResponse({"status": "success", "message": f"Kejadian manual {new_code} berhasil diterbitkan!", "kode": new_code})

    return redirect('index')


@require_POST
@piket_or_admin_required
def merge_events(request):
    """
    Menggabungkan artikel berita dari kejadian duplikat/susulan ke kejadian target induk.
    """
    source_id = request.POST.get('source_id')
    target_id = request.POST.get('target_id')

    source_event = get_object_or_404(KejadianBencana, pk=source_id)
    target_event = get_object_or_404(KejadianBencana, pk=target_id)

    # Pindahkan seluruh berita dari source ke target
    for b in source_event.berita_list.all():
        b.kejadian = target_event
        b.is_master_source = False
        b.similarity_score = 0.85
        b.save()

    # Catat audit log pada target event terpusat
    LogAuditVerifikasi.record(
        kejadian=target_event,
        id_user="Operator Shift 1 (Budi)",
        shift="Shift 1 (07.00 - 15.00 WIB)",
        status_sebelum=target_event.status_verifikasi,
        status_sesudah=target_event.status_verifikasi,
        kontak_bpbd_dihubungi="Sistem Deduplikasi",
        catatan=f"Penggabungan berita susulan dari #{source_event.kode_kejadian}."
    )

    # Hapus source event yang telah dimerge
    source_event.delete()

    return JsonResponse({
        "status": "success",
        "message": f"Berita berhasil digabungkan ke kejadian induk #{target_event.kode_kejadian}."
    })


@require_POST
@piket_or_admin_required
def quick_status_change(request, pk):
    """
    Mengubah status verifikasi secara langsung dari dropdown baris tabel (Pending / Terverifikasi / Hoaks).
    """
    event = get_object_or_404(KejadianBencana, pk=pk)
    old_status = event.status_verifikasi
    new_status = request.POST.get('status', '').upper()

    if new_status in ['PENDING', 'TERVERIFIKASI', 'HOAKS'] and new_status != old_status:
        event.status_verifikasi = new_status
        event.save()

        LogAuditVerifikasi.record(
            kejadian=event,
            id_user="Operator Shift 1 (Budi)",
            shift="Shift 1 (07.00 - 15.00 WIB)",
            status_sebelum=old_status,
            status_sesudah=new_status,
            kontak_bpbd_dihubungi="Dropdown Meja Kerja",
            catatan=f"Pembaruan status kilat via dropdown tabel dari {old_status} menjadi {new_status}."
        )

    return JsonResponse({"status": "success", "new_status": event.status_verifikasi})


@require_GET
def get_wilayah_cascading_api(request):
    """
    Endpoint cerdas untuk antarmuka cascading wilayah berjenjang.
    1. Tanpa parameter: mengembalikan 38 provinsi dan seluruh 514 kabupaten/kota terkelompokkan (Preloaded in-memory).
    2. Dengan ?kab_id=: mengembalikan daftar kecamatan di bawah kabupaten terkait.
    3. Dengan ?q=: pencarian fleksibel mengabaikan awalan 'KAB.', 'KOTA', dsb.
    """
    kab_id = request.GET.get('kab_id')
    q = request.GET.get('q', '').strip().lower()

    if kab_id:
        kecamatans = MasterWilayah.objects.filter(parent_id=kab_id, level='KECAMATAN').order_by('nama_wilayah')
        data = [{'id': k.id_wilayah, 'name': k.nama_wilayah} for k in kecamatans]
        return JsonResponse({'status': 'success', 'level': 'KECAMATAN', 'data': data})

    if q:
        q_clean = q.replace('kabupaten', '').replace('kab.', '').replace('kota', '').strip()
        matches = MasterWilayah.objects.filter(
            level__in=['KAB_KOTA', 'PROVINSI']
        ).filter(nama_wilayah__icontains=q_clean)[:30]
        data = [{
            'id': m.id_wilayah,
            'name': m.nama_wilayah,
            'level': m.level,
            'hierarchy': m.hierarchy_display
        } for m in matches]
        return JsonResponse({'status': 'success', 'data': data})

    provinces = list(MasterWilayah.objects.filter(level='PROVINSI').order_by('nama_wilayah').values('id_wilayah', 'nama_wilayah'))
    kab_kotas = list(MasterWilayah.objects.filter(level='KAB_KOTA').order_by('nama_wilayah').values('id_wilayah', 'nama_wilayah', 'parent_id'))

    kab_by_prov = {}
    for k in kab_kotas:
        p_id = k['parent_id']
        if p_id not in kab_by_prov:
            kab_by_prov[p_id] = []
        kab_by_prov[p_id].append({'id': k['id_wilayah'], 'name': k['nama_wilayah']})

    return JsonResponse({
        'status': 'success',
        'provinces': provinces,
        'kab_by_prov': kab_by_prov,
        'total_provinces': len(provinces),
        'total_kab_kota': len(kab_kotas)
    })

