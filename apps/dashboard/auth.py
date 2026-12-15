# apps/dashboard/auth.py
"""Autentikasi berbasis sesi (signed cookies) & kontrol akses 3 aktor (RBAC) dengan Sanity CMS."""
from functools import wraps
from typing import Optional

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect

ROLE_VERIFIKATOR = "PETUGAS_VERIFIKASI"
ROLE_PENYUSUN = "PETUGAS_PENYUSUN_LAPORAN"
ROLE_ADMIN = "ADMIN"

ROLE_LABELS = {
    ROLE_VERIFIKATOR: "Petugas Verifikasi",
    ROLE_PENYUSUN: "Petugas Penyusun Laporan",
    ROLE_ADMIN: "Administrator",
}

SHIFT_LABELS = {
    "PAGI": "Shift 1 (07.00–15.00 WIB)",
    "SORE": "Shift 2 (15.00–23.00 WIB)",
    "MALAM": "Shift 3 (23.00–07.00 WIB)",
}

SESSION_KEY = "pusdalops_user"


def get_current_user(request) -> Optional[dict]:
    user = request.session.get(SESSION_KEY)
    if not isinstance(user, dict) or not user.get("_id"):
        return None
    user["role_label"] = ROLE_LABELS.get(user.get("role", ""), user.get("role", ""))
    user["shift_label"] = SHIFT_LABELS.get(user.get("shift", "PAGI"), user.get("shift", "PAGI"))
    return user


def set_session_user(request, user: dict) -> None:
    request.session[SESSION_KEY] = {
        "_id": user["_id"],
        "nama": user.get("nama", ""),
        "username": user.get("username", ""),
        "email": user.get("email", ""),
        "role": user.get("role", ROLE_VERIFIKATOR),
        "shift": user.get("shift", "PAGI"),
    }
    request.session.modified = True


def clear_session_user(request) -> None:
    request.session.pop(SESSION_KEY, None)
    request.session.modified = True


def home_url_for_role(role: str) -> str:
    if role == ROLE_PENYUSUN:
        return "report_workspace"
    if role == ROLE_ADMIN:
        return "admin_panel"
    return "index"


def has_role(user: Optional[dict], allowed_roles: tuple[str, ...]) -> bool:
    if not user:
        return False
    role = user.get("role")
    # Generalisasi Use Case: Administrator mewarisi seluruh kapabilitas petugas
    if role == ROLE_ADMIN:
        return True
    return role in allowed_roles


def login_required_sanity(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = get_current_user(request)
        if not user:
            if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.path.startswith("/api/"):
                return JsonResponse({"status": "error", "message": "Sesi berakhir. Silakan login kembali."}, status=401)
            return redirect(f"/login/?next={request.get_full_path()}")
        request.sanity_user = user
        return view_func(request, *args, **kwargs)

    return _wrapped


def roles_required(*allowed_roles: str):
    def decorator(view_func):
        @wraps(view_func)
        @login_required_sanity
        def _wrapped(request, *args, **kwargs):
            user = request.sanity_user
            if not has_role(user, allowed_roles):
                if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.path.startswith("/api/"):
                    return JsonResponse(
                        {"status": "error", "message": "Akses ditolak untuk peran Anda."},
                        status=403,
                    )
                messages.error(
                    request,
                    f"Halaman tersebut tidak tersedia untuk peran {user['role_label']}.",
                )
                return redirect(home_url_for_role(user["role"]))
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
