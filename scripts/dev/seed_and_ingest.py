"""CLI runner untuk seeding master wilayah & data contoh siklus berjalan."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from apps.ingestion.services import run_seed_and_ingest  # noqa: E402


if __name__ == "__main__":
    run_seed_and_ingest()
