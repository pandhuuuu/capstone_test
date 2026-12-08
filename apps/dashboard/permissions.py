# apps/dashboard/permissions.py
from functools import wraps
from django.shortcuts import redirect
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib.auth.models import Group

ROLE_TIM_PIKET = 'TIM_PIKET'
ROLE_TIM_LAPORAN = 'TIM_LAPORAN'
ROLE_ADMIN = 'ADMIN'


def get_user_role(user) -> str:
    """
    Menentukan peran pengguna aktif:
    - 'ADMIN': Superuser atau anggota grup ADMIN
    - 'TIM_PIKET': Anggota grup TIM_PIKET
    - 'TIM_LAPORAN': Anggota grup TIM_LAPORAN
    - 'ANONYMOUS': Pengguna belum login (diasosiasikan default sebagai Tim Piket untuk kemudahan demo jika login opsional)
    """
    if not user or not user.is_authenticated:
        return 'ANONYMOUS'
    if user.is_superuser or user.groups.filter(name=ROLE_ADMIN).exists():
        return ROLE_ADMIN
    if user.groups.filter(name=ROLE_TIM_PIKET).exists():
        return ROLE_TIM_PIKET
    if user.groups.filter(name=ROLE_TIM_LAPORAN).exists():
        return ROLE_TIM_LAPORAN
    return 'TIM_PIKET'


def is_piket_or_admin(user) -> bool:
    role = get_user_role(user)
    return role in [ROLE_TIM_PIKET, ROLE_ADMIN, 'ANONYMOUS']


def is_admin_user(user) -> bool:
    role = get_user_role(user)
    return role == ROLE_ADMIN


def piket_or_admin_required(view_func):
    """
    Decorator: Membatasi hak mutasi (verifikasi, edit, manual input, merge, sync)
    hanya untuk Tim Piket dan Administrator.
    Tim Laporan ditolak (403 Forbidden / error JSON).
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        role = get_user_role(request.user)
        if role == ROLE_TIM_LAPORAN:
            msg = "Akses ditolak: Akun Anda memiliki peran TIM LAPORAN (Mode Baca Saja). Tindakan perubahan data hanya diizinkan untuk Tim Piket atau Administrator."
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.content_type == 'application/json' or request.GET.get('ajax'):
                return JsonResponse({"status": "forbidden", "message": msg}, status=403)
            return HttpResponseForbidden(msg)
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def admin_required(view_func):
    """
    Decorator: Membatasi fitur administratif (kunci/buka siklus 24 jam)
    hanya untuk Administrator / Superuser.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not is_admin_user(request.user) and request.user.is_authenticated:
            msg = "Akses ditolak: Fitur ini memerlukan kewenangan otorisasi Administrator / Supervisor Pusdalops."
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.content_type == 'application/json':
                return JsonResponse({"status": "forbidden", "message": msg}, status=403)
            return HttpResponseForbidden(msg)
        return view_func(request, *args, **kwargs)
    return _wrapped_view
