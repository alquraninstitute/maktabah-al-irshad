# Maktabah Al-Irshad — Backend

FastAPI + PostgreSQL 16 backend for the Maktabah Al-Irshad app
(MEEM ONLINE ACADEMY). API contract: [`API.md`](API.md).

- **API base (dev):** `http://127.0.0.1:8000/api/v1`
- **Docs:** `http://127.0.0.1:8000/docs`
- **Health:** `http://127.0.0.1:8000/health`

## Layout

```
backend/
  app/               FastAPI app (main.py, config.py, database.py, models.py,
                     schemas.py, auth.py, deps.py, uploads.py, backup.py,
                     routers/{public,admin,auth_routes,uploads_routes,crud}.py)
  migrations/        Numbered SQL migrations (001_initial.sql)
  tests/             pytest suite (runs against maktaba_al_irshad_test)
  scripts/           backup.sh, restore.sh
  backups/           pg_dump outputs (timestamped, last 7 kept)
  uploads/           Uploaded files on disk, per type (never in the DB)
  .env               REAL secrets, chmod 600 — never commit/share
  .env.example       Placeholders only
  requirements.txt   Pinned dependencies
  start_api.py       Loads .env via Python, starts uvicorn on 127.0.0.1:8000
  setup.py           Applies migrations + seeds the admin user
  reset_admin_password.py   Server-side password reset (no email reset exists)
```

## Prerequisites

- Ubuntu 24.04, Python 3.12, PostgreSQL 16 cluster `main` on port 5432.
- No Docker is used.

## Install (first time)

```bash
cd ~/workspace/maktabah-al-irshad/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

PostgreSQL (if the cluster is down):

```bash
sudo service postgresql start
pg_lsclusters   # should show 16 main 5432 online
```

Database + role (already created on this machine; only needed on a fresh
machine — see "VM-replacement recovery" below):

```bash
sudo -u postgres psql <<'SQL'
CREATE ROLE maktaba LOGIN PASSWORD '<password from backend/.env>';
CREATE DATABASE maktaba_al_irshad OWNER maktaba;
CREATE DATABASE maktaba_al_irshad_test OWNER maktaba;
SQL
```

## Run

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python setup.py     # first time only: migrations + seed admin
                              # (prints the generated admin password ONCE)
.venv/bin/python start_api.py # serves http://127.0.0.1:8000
```

`start_api.py` loads `backend/.env` **via Python** — never `source` it in
bash (values may contain shell-special characters). The API refuses to start
if `JWT_SECRET` is missing or shorter than 32 characters.

First login:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<seed password>"}'
```

Change the seed password immediately afterwards:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/change-password \
  -H "Authorization: Bearer <token>" -H 'Content-Type: application/json' \
  -d '{"current_password":"<seed>","new_password":"<new, min 8 chars>"}'
```

## Tests

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python -m pytest tests/ -q
```

Tests run against the separate `maktaba_al_irshad_test` database, which the
suite drops and rebuilds from the migrations on every run. The dev database
is never touched by tests. Last run: **42 passed, 0 failed** (2026-12-06).

## Backup & restore

```bash
bash scripts/backup.sh            # pg_dump -Fc to backups/, keeps last 7
bash scripts/restore.sh           # restores the latest backup
bash scripts/restore.sh backups/maktaba_al_irshad_20261206_165425.dump
```

Restore **drops and recreates** the `maktaba_al_irshad` database, then
`pg_restore`s the dump. Uploaded files are NOT in the database dump — back
up `backend/uploads/` separately (e.g. `tar czf uploads-backup.tar.gz uploads/`).

Restore was verified 2026-12-06 into a scratch database: all 10 tables
restored, admin user present, scratch DB dropped afterwards.

## VM-replacement recovery

A VM replacement wipes the PostgreSQL data directory (`/var/lib/postgresql`).
Recovery order:

1. Reinstall PostgreSQL 16 and start the cluster:
   `sudo apt install postgresql-16 && sudo service postgresql start`
2. Recreate the role + databases (see "Install" above) using the password in
   `backend/.env` (`DATABASE_URL`). If `.env` itself is lost, the DB password
   must be re-chosen and `.env` rewritten (and the admin password reset after
   restore — see below).
3. Restore the latest dump: `bash scripts/restore.sh` (this recreates the
   schema and data, including `schema_migrations`).
4. Restore the uploads directory from its separate backup.
5. Run `python3 setup.py` — it is idempotent: if the admin user already
   exists it prints a message and changes nothing; if the restore predates
   the admin (or the admin was lost), it creates a fresh admin with a new
   generated password.
6. Start the API: `python3 start_api.py`.
7. If the admin password is unknown after recovery:
   `python3 reset_admin_password.py admin` (prints a new generated password once).

**Keep safe, outside this VM:** `backend/.env` (DB + JWT secrets),
`backend/backups/` (latest dumps), `backend/uploads/` (files). Without
`.env`, the database password and JWT secret are unrecoverable.

## Security notes (dev posture)

- JWT secret and DB password are random values in `backend/.env` (chmod 600).
- CORS is restricted via `ALLOWED_ORIGINS` in `.env`
  (default: `http://127.0.0.1:8000,http://localhost:8000`).
- The API binds `127.0.0.1` only. For public hosting, put it behind an
  HTTPS reverse proxy (see `SETUP_NOTES.md`) — never expose uvicorn directly.
- Uploads are validated by extension + MIME + size cap and stored under
  generated UUID filenames; path traversal is rejected.
- Public reads only return `published` content (and `approved` testimonials)
  — enforced in the SQL queries.
