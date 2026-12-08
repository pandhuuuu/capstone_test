# apps/dashboard/context_processors.py
from .permissions import get_user_role, ROLE_TIM_PIKET, ROLE_TIM_LAPORAN, ROLE_ADMIN

def auth_roles(request):
    """
    Context processor untuk menyuntikkan informasi peran pengguna ke seluruh template secara konsisten.
    """
    user = getattr(request, 'user', None)
    role = get_user_role(user)

    role_meta = {
        ROLE_TIM_PIKET: {
            'label': 'Tim Piket',
            'badge_bg': 'bg-blue-900/60 text-blue-200 border-blue-700',
            'icon': 'verified_user',
            'can_mutate': True,
            'can_admin': False,
        },
        ROLE_TIM_LAPORAN: {
            'label': 'Tim Laporan',
            'badge_bg': 'bg-emerald-900/60 text-emerald-200 border-emerald-700',
            'icon': 'description',
            'can_mutate': False,
            'can_admin': False,
        },
        ROLE_ADMIN: {
            'label': 'Administrator',
            'badge_bg': 'bg-rose-900/60 text-rose-200 border-rose-700',
            'icon': 'admin_panel_settings',
            'can_mutate': True,
            'can_admin': True,
        },
        'ANONYMOUS': {
            'label': 'Piket Tamu',
            'badge_bg': 'bg-slate-800 text-slate-300 border-slate-700',
            'icon': 'person',
            'can_mutate': True,
            'can_admin': True,
        }
    }

    current_meta = role_meta.get(role, role_meta['ANONYMOUS'])

    return {
        'current_user_role': role,
        'role_label': current_meta['label'],
        'role_badge_class': current_meta['badge_bg'],
        'role_icon': current_meta['icon'],
        'is_tim_piket': role in [ROLE_TIM_PIKET, ROLE_ADMIN, 'ANONYMOUS'],
        'is_tim_laporan': role == ROLE_TIM_LAPORAN,
        'is_admin_role': role in [ROLE_ADMIN, 'ANONYMOUS'],
        'can_mutate_data': current_meta['can_mutate'],
    }
