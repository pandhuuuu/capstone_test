# apps/dashboard/views/auth.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages


def login_view(request):
    """
    Halaman Login Pengguna Sistem Informasi Pusdalops BNPB.
    Mendukung input kredensial formal serta tombol login cepat per peran untuk kemudahan evaluasi/demo.
    """
    if request.user.is_authenticated:
        return redirect('index')

    error_msg = None

    if request.method == 'POST':
        # Dukungan quick switch via submit button value
        quick_role = request.POST.get('quick_role')
        if quick_role in ['piket', 'laporan', 'admin']:
            username = quick_role
            password = f"{quick_role}123"
        else:
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            next_url = request.GET.get('next') or request.POST.get('next') or 'index'
            return redirect(next_url)
        else:
            error_msg = "Nama pengguna atau kata sandi tidak valid. Silakan coba kembali."

    return render(request, 'dashboard/login.html', {
        'error_msg': error_msg,
        'next': request.GET.get('next', '')
    })


def logout_view(request):
    """
    Keluar dari sesi akun dan mengarahkan kembali ke halaman login.
    """
    logout(request)
    return redirect('login')
