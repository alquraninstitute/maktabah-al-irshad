#!/usr/bin/env bash
# Maktabah Al-Irshad — PostgreSQL restore.
# Usage:  bash scripts/restore.sh [dump-file]
#   With no argument, restores the latest backup in backend/backups/.
#   The target database is DROPPED and recreated, then the dump is restored.
#   Run setup.py afterwards if the schema_migrations table is missing
#   (a pg_dump restore normally includes it).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="$BACKEND_DIR/backups"

DUMP="${1:-$(ls -1t "$BACKUP_DIR"/maktaba_al_irshad_*.dump 2>/dev/null | head -n 1)}"
if [ -z "$DUMP" ] || [ ! -f "$DUMP" ]; then
  echo "ERROR: no dump file found. Pass one explicitly: bash scripts/restore.sh <file>" >&2
  exit 1
fi

# Load DATABASE_URL from backend/.env via Python (never source in bash).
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

# Parse DB name + owner from the URL (postgresql://user:pass@host:port/dbname).
DB_NAME="$(python3 -c "import sys, urllib.parse; print(urllib.parse.urlparse(sys.argv[1]).path.lstrip('/'))" "$DATABASE_URL")"
DB_USER="$(python3 -c "import sys, urllib.parse; print(urllib.parse.urlparse(sys.argv[1]).username)" "$DATABASE_URL")"
MAINT_URL="$(python3 -c "import sys, urllib.parse; u=urllib.parse.urlparse(sys.argv[1]); print(u._replace(path='/postgres').geturl())" "$DATABASE_URL")"

echo "Restoring $DUMP into database '$DB_NAME' (dropping it first)..."
psql "$MAINT_URL" -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \"$DB_NAME\";"
psql "$MAINT_URL" -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"$DB_NAME\" OWNER \"$DB_USER\";"
pg_restore -d "$DATABASE_URL" --no-owner --no-privileges "$DUMP"
echo "Restore complete: $DUMP -> $DB_NAME"
