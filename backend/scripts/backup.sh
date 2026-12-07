#!/usr/bin/env bash
# Maktabah Al-Irshad — PostgreSQL backup (pg_dump custom format).
# Usage:  bash scripts/backup.sh
# Output: backend/backups/maktaba_al_irshad_YYYYMMDD_HHMMSS.dump
# Keeps the last 7 backups, deletes older ones.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="$BACKEND_DIR/backups"
mkdir -p "$BACKUP_DIR"

# Load DATABASE_URL from backend/.env via Python (never source in bash).
export DATABASE_URL
DATABASE_URL="$(python3 - "$BACKEND_DIR/.env" <<'PY'
import sys
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if line.startswith("DATABASE_URL="):
        print(line.split("=", 1)[1].strip().strip('"').strip("'"))
        break
PY
)"
# libpq tools (pg_dump/psql/pg_restore) do not understand the
# SQLAlchemy "+psycopg" driver suffix — strip it for them.
DATABASE_URL="${DATABASE_URL/+psycopg/}"
if [ -z "$DATABASE_URL" ]; then
  echo "ERROR: DATABASE_URL not found in $BACKEND_DIR/.env" >&2
  exit 1
fi

TS="$(date +%Y%m%d_%H%M%S)"
OUT="$BACKUP_DIR/maktaba_al_irshad_${TS}.dump"
pg_dump -Fc -d "$DATABASE_URL" -f "$OUT"
echo "Backup written: $OUT"

# Keep last 7, delete older.
ls -1t "$BACKUP_DIR"/maktaba_al_irshad_*.dump 2>/dev/null | tail -n +8 | xargs -r rm --
echo "Backups kept: $(ls -1 "$BACKUP_DIR"/maktaba_al_irshad_*.dump 2>/dev/null | wc -l)"
