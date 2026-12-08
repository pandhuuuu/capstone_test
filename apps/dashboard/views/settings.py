# apps/dashboard/views/settings.py
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages
from apps.disasters.models import MasterWilayah, SiklusLaporan, JENIS_BENCANA_DICT
from apps.dashboard.permissions import piket_or_admin_required

PRESET_REGU_PIKET = {
    "1": [
        "Fuji Setiawan (Katim)",
        "Rahmat Suganda",
        "Haris Ariwibowo",
        "Ade Wahyudin",
        "Johan Maliki",
        "M. Yudha E.P.",
        "Iala Setiawan",
        "Teddy Darmawan",
    ],
    "2": [
        "Budi Prasetyo (Katim)",
        "Agus Hermawan",
        "Dedi Supriadi",
        "Eko Wahyudi",
        "Fajar Nugraha",
        "Gilang Ramadhan",
        "Hendra Gunawan",
        "Imam Santoso",
    ],
    "3": [
        "Dwi Cahyono (Katim)",
        "Joko Susilo",
        "Kurniawan Saputra",
        "Lukman Hakim",
        "Mustofa Kamal",
        "Nanang Qosim",
        "Oki Setiawan",
        "Pandu Wicaksono",
    ],
    "4": [
        "Rian Hidayat (Katim)",
        "Sigit Purnomo",
        "Taufik Ismail",
        "Untung Surapati",
        "Vicky Prasetya",
        "Wahyu Hidayat",
        "Yusuf Mansur",
        "Zainal Abidin",
    ]
}


def settings_view(request):
    """
    Menu 4: Pengaturan & Master Data Pusdalops BNPB.
    Antarmuka mandiri yang humanis, elegan, dan ramah pengguna (pengganti Django Admin standar).
    """
    current_cycle = SiklusLaporan.get_or_create_current_cycle()
    q_wilayah = request.GET.get('q_wilayah', '').strip()
    prov_filter = request.GET.get('prov', '').strip()

    wilayah_qs = MasterWilayah.objects.select_related('parent', 'parent__parent')
    if q_wilayah:
        wilayah_qs = wilayah_qs.filter(nama_wilayah__icontains=q_wilayah)
    if prov_filter:
        wilayah_qs = wilayah_qs.filter(
            models_parent_prov(prov_filter)
        )

    provinces = MasterWilayah.objects.filter(level='PROVINSI').order_by('nama_wilayah')
    total_prov = provinces.count()
    total_kab = MasterWilayah.objects.filter(level='KAB_KOTA').count()
    total_kec = MasterWilayah.objects.filter(level='KECAMATAN').count()

    wilayah_sample = wilayah_qs.order_by('id_wilayah')[:40]

    # Ambil regu piket dari session atau default Regu 1
    current_roster = request.session.get('piket_roster', PRESET_REGU_PIKET['1'])

    context = {
        'active_menu': 'settings',
        'current_cycle': current_cycle,
        'provinces': provinces,
        'total_prov': total_prov,
        'total_kab': total_kab,
        'total_kec': total_kec,
        'wilayah_sample': wilayah_sample,
        'q_wilayah': q_wilayah,
        'prov_filter': prov_filter,
        'disaster_categories': JENIS_BENCANA_DICT,
        'current_roster': current_roster,
        'preset_regu': PRESET_REGU_PIKET,
    }
    return render(request, 'dashboard/settings.html', context)


def models_parent_prov(prov_id):
    from django.db.models import Q
    return Q(id_wilayah=prov_id) | Q(parent_id=prov_id) | Q(parent__parent_id=prov_id)


@require_POST
@piket_or_admin_required
def save_roster_preset(request):
    """
    Menyimpan atau memuat preset 8 nama personel regu piket ke session/konfigurasi dinas.
    """
    regu_id = request.POST.get('regu_id')
    if regu_id in PRESET_REGU_PIKET:
        request.session['piket_roster'] = PRESET_REGU_PIKET[regu_id]
        messages.success(request, f"Regu Piket {regu_id} berhasil dimuat (8 personel aktif).")
        return JsonResponse({
            'status': 'success',
            'message': f"Regu Piket {regu_id} berhasil dimuat!",
            'roster': PRESET_REGU_PIKET[regu_id]
        })

    # Manual save
    names = []
    for i in range(1, 9):
        val = request.POST.get(f'petugas_{i}', '').strip()
        if val:
            names.append(val)
        else:
            names.append(f"Petugas {i}")

    request.session['piket_roster'] = names
    messages.success(request, "Daftar 8 nama personel piket berhasil diperbarui.")
    return redirect('settings')


@require_POST
@piket_or_admin_required
def add_custom_wilayah(request):
    """
    Menambahkan entitas wilayah baru (Kecamatan atau Desa) secara visual tanpa perlu Django Admin.
    """
    id_wil = request.POST.get('id_wilayah', '').strip()
    nama_wil = request.POST.get('nama_wilayah', '').strip()
    level = request.POST.get('level', 'KECAMATAN')
    parent_id = request.POST.get('parent_id', '').strip()

    if not id_wil or not nama_wil:
        messages.error(request, "Kode dan Nama Wilayah wajib diisi.")
        return redirect('settings')

    parent_obj = MasterWilayah.objects.filter(id_wilayah=parent_id).first() if parent_id else None

    obj, created = MasterWilayah.objects.update_or_create(
        id_wilayah=id_wil,
        defaults={
            'nama_wilayah': nama_wil,
            'level': level,
            'parent': parent_obj
        }
    )

    action_label = "ditambahkan" if created else "diperbarui"
    messages.success(request, f"Wilayah '{nama_wil}' [{id_wil}] berhasil {action_label}.")
    return redirect('settings')
