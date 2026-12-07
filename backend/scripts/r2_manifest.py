#!/usr/bin/env python3
"""Write an R2/local storage manifest under backend/backups/.

Usage (from backend/):  .venv/bin/python scripts/r2_manifest.py
Output: backend/backups/storage-manifest-YYYYMMDD_HHMMSS.json
Keeps the last 7 manifests. The manifest lists every stored object
(key, size, etag, SHA-256 where the DB knows it) plus every database
file row and any DB rows missing from storage — the restore checklist.
Pair it with scripts/backup.sh (the pg_dump DB backup, which holds all
metadata). On Render (no shell access) use the admin endpoint instead:
GET /api/v1/admin/backup/manifest.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from app.backup import write_storage_manifest  # noqa: E402
from app.database import SessionLocal  # noqa: E402

if __name__ == "__main__":
    db = SessionLocal()
    try:
        out = write_storage_manifest(db)
    finally:
        db.close()
    print(f"Manifest written: {out}")
