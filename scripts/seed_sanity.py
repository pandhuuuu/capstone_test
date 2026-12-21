"""CLI runner untuk seeding 9 entitas awal ke database Sanity CMS."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from apps.sanity_client.seed import seed_all_to_sanity  # noqa: E402


if __name__ == "__main__":
    print("=== MENJALANKAN SEEDING 9 ENTITAS KE SANITY CMS ===")
    info = seed_all_to_sanity()
    print(f"Project ID : {info['project_id']}")
    print(f"Dataset    : {info['dataset']}")
    print("Jumlah dokumen per entitas di Sanity:")
    for doc_type, count in info["counts"].items():
        print(f"  - {doc_type:<22}: {count}")
