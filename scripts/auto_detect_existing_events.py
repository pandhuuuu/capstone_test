# scripts/auto_detect_existing_events.py
"""
Script untuk mendeteksi dan mengisi otomatis wilayah Kemendagri
pada seluruh kejadian bencana di database yang belum memiliki relasi wilayah (wilayah=None).
"""

import os
import sys
import django
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from apps.disasters.models import KejadianBencana, MasterWilayah
from apps.analytics.kemendagri_matcher import KemendagriMatcher

def auto_detect_all():
    matcher = KemendagriMatcher()
    unassigned = KejadianBencana.objects.filter(wilayah__isnull=True)
    total_unassigned = unassigned.count()
    print(f"Total kejadian tanpa wilayah: {total_unassigned}")

    matched_count = 0
    for ev in unassigned:
        lead = ev.lead_article
        corpus = f"{ev.jenis_bencana} {lead.judul if lead else ''} {lead.isi_ringkas if lead else ''}"
        geo = matcher.match_hierarchy_from_text(corpus)

        if geo and geo.get("id_wilayah"):
            wil_obj = MasterWilayah.objects.filter(id_wilayah=geo["id_wilayah"]).first()
            if wil_obj:
                ev.wilayah = wil_obj
                ev.save(update_fields=['wilayah', 'updated_at'])
                matched_count += 1
                print(f"[OK] {ev.kode_kejadian} -> {wil_obj.id_wilayah} [{wil_obj.level}] {wil_obj.hierarchy_display}")

    print(f"\nSelesai! Berhasil mendeteksi dan menautkan {matched_count} dari {total_unassigned} kejadian.")

if __name__ == '__main__':
    auto_detect_all()
