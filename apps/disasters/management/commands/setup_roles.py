# apps/disasters/management/commands/setup_roles.py
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Group, Permission

class Command(BaseCommand):
    help = 'Inisialisasi 3 Peran (TIM_PIKET, TIM_LAPORAN, ADMIN) dan Pengguna Awal BNPB'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Memulai inisialisasi RBAC Pusdalops BNPB..."))

        # 1. Buat Grup Peran
        roles = ['TIM_PIKET', 'TIM_LAPORAN', 'ADMIN']
        created_groups = {}
        for role_name in roles:
            group, created = Group.objects.get_or_create(name=role_name)
            created_groups[role_name] = group
            status_str = "Dibuat" if created else "Sudah ada"
            self.stdout.write(f"  • Grup [{role_name}]: {status_str}")

        # 2. Buat Pengguna Default untuk Pengujian & Presentasi
        accounts = [
            {
                'username': 'piket',
                'email': 'piket@bnpb.go.id',
                'password': 'piket123',
                'is_staff': False,
                'is_superuser': False,
                'role': 'TIM_PIKET',
                'first_name': 'Budi',
                'last_name': 'Operator Piket'
            },
            {
                'username': 'laporan',
                'email': 'laporan@bnpb.go.id',
                'password': 'laporan123',
                'is_staff': False,
                'is_superuser': False,
                'role': 'TIM_LAPORAN',
                'first_name': 'Siti',
                'last_name': 'Penyusun Laporan'
            },
            {
                'username': 'admin',
                'email': 'admin@bnpb.go.id',
                'password': 'admin123',
                'is_staff': True,
                'is_superuser': True,
                'role': 'ADMIN',
                'first_name': 'Administrator',
                'last_name': 'Pusdalops'
            }
        ]

        for acc in accounts:
            user = User.objects.filter(username=acc['username']).first()
            if not user:
                user = User.objects.create_user(
                    username=acc['username'],
                    email=acc['email'],
                    password=acc['password'],
                    is_staff=acc['is_staff'],
                    is_superuser=acc['is_superuser'],
                    first_name=acc['first_name'],
                    last_name=acc['last_name']
                )
                self.stdout.write(self.style.SUCCESS(f"  [+] Akun '{acc['username']}' berhasil dibuat (Password: {acc['password']})."))
            else:
                user.is_staff = acc['is_staff']
                user.is_superuser = acc['is_superuser']
                user.set_password(acc['password'])
                user.first_name = acc['first_name']
                user.last_name = acc['last_name']
                user.save()
                self.stdout.write(f"  [*] Akun '{acc['username']}' dimutakhirkan (Password: {acc['password']}).")

            # Assign group
            user.groups.clear()
            user.groups.add(created_groups[acc['role']])
            self.stdout.write(f"      -> Ditugaskan ke peran: {acc['role']}")

        self.stdout.write(self.style.SUCCESS("\nInisialisasi RBAC 3-Peran berhasil 100%!"))
