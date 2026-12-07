# Maktabah Al-Irshad — Deployment Guide

App: **Maktabah Al-Irshad** (مکتبۃ الارشاد) — MEEM ONLINE ACADEMY
Stack: static HTML/JS frontend + FastAPI backend + PostgreSQL 16.
Project folder: `~/workspace/maktabah-al-irshad/`
Docs: `README.md` (overview), `backend/API.md` (API contract),
`TESTING_REPORT.md` (verification evidence).

---

## 1. Prerequisites

| Component | Version used | Notes |
|---|---|---|
| Python | 3.11+ | backend virtualenv at `backend/.venv` |
| PostgreSQL | 16 | server + `psql`, `pg_dump`, `pg_restore` |
| Node.js | 20+ | only for the local dev static server (optional) |
| ffmpeg | any recent | only used for generating test media — not needed for deployment |
| Android Studio | Ladybug (2024.2)+ | only for the Android build (§6) |

## 2. Backend setup

```bash
cd ~/workspace/maktabah-al-irshad/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 2.1 Environment file — `backend/.env`

Create it from the existing file on the server (it already exists here).
Required keys:

```dotenv
DATABASE_URL=postgresql+psycopg://maktaba:<DB_PASSWORD>@localhost:5432/maktaba_al_irshad
TEST_DATABASE_URL=postgresql+psycopg://maktaba:<DB_PASSWORD>@localhost:5432/maktaba_al_irshad_test
SECRET_KEY=<long random string, used to sign JWTs>
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<initial admin password; set it, then change it after first login>
JWT_SECRET_KEY=<long random string>
```

Rules:

- **Never commit `.env` to git.** It is not tracked.
- `SECRET_KEY` and `JWT_SECRET_KEY` must be long random strings, different
  from each other, and different from the development values.
- `ALLOWED_ORIGINS` is **not** set in the default `.env`, so the API uses
  its default `http://127.0.0.1:8000,http://localhost:8000`. For production
  add the exact origins that may call the API, e.g.

  ```dotenv
  ALLOWED_ORIGINS=https://maktabah.example.com,https://www.maktabah.example.com
  ```

  Without this, browsers will block the frontend's API calls from any other
  origin (CORS).

### 2.2 Database

```bash
# as the postgres superuser (or a role with CREATEDB)
sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE maktaba LOGIN PASSWORD '<DB_PASSWORD>';
CREATE DATABASE maktaba_al_irshad OWNER maktaba;
CREATE DATABASE maktaba_al_irshad_test OWNER maktaba;  -- only for running the test suite
SQL

cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python setup.py
# applies migrations 001_initial, 002_chapter_photo; seeds the admin user
```

Notes:

- The `maktaba` role does **not** have `CREATEDB`. Creating the databases
  (and any scratch database for restore tests) needs the `postgres`
  superuser.
- `scripts/backup.sh` / `scripts/restore.sh` strip the `+psycopg` suffix
  from `DATABASE_URL` before calling `pg_dump`/`pg_restore` (libpq rejects
  the `+psycopg` scheme).

### 2.3 Admin password (set before going live)

The admin password is **not** recoverable from the database and there is
no email reset. Set it with the reset script (server-side only):

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python reset_admin_password.py admin
# prints a new random password ONCE — save it immediately, then log in and
# change it: POST /api/v1/auth/change-password
```

The live database currently holds a random password generated during
setup that was never saved anywhere — the owner **must** run this script
before going live (see TESTING_REPORT.md §8).

### 2.4 Starting the API

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python start_api.py
# API on http://127.0.0.1:8000 ; check: curl http://127.0.0.1:8000/health
# → {"status":"ok","db":"ok"}
```

### 2.5 Admin panel (`/admin/`)

Open `http://127.0.0.1:8000/admin/admin.html` and log in with the admin
username/password (seeded user `admin`; see §2.3). The panel is a plain
static page (`admin/admin.html` + `admin.css` + `admin.js`) served by the
API itself; it talks to `/api/v1` on the same origin, so no CORS setup is
needed. The login token lives in `sessionStorage` only (cleared on tab
close). Only **Published** items — and testimonials only when also
**Approved** — appear in the public app; drafts / under-review / archived
items are hidden from the public.

**Roles.** Users have role `admin` or `editor` (from `GET /api/v1/auth/me`
after login). Admins see everything, including the **Users** page
(👥 صارفین) for creating users (username + password + role), changing a
user's role, and deleting users (never themselves). Editors do **not** see
the Users page, see an "Editor" badge next to their name, and cannot delete
published items (the delete button is disabled) or delete book volumes.

**Dashboard.** Real counts from `GET /api/v1/admin/stats` (per section:
total / published / draft / review / archived; uploaded-files total and
pending-approval counts when the API provides them), plus **Recent
uploads** (`GET /api/v1/admin/files?sort=desc&limit=10`) and **Recent
activity** (`GET /api/v1/admin/activity?limit=10`). Empty states stay
honest ("No uploads yet" etc.); if an endpoint is not on the server yet
the panel says so instead of showing fake numbers.

**Bulk / folder upload (⬆️ اپ لوڈ).** Step 1 is mandatory: pick one of
the six sections (Biography / Audio / Video / Books / Articles /
Testimonials) before any file can be chosen. Then choose whole folders
(`webkitdirectory` — relative paths are preserved and sent as
`original_path`), multiple files, or drag & drop onto the zone (desktop);
on Android the normal file manager opens. Each file gets its own progress
bar plus an overall bar, per-file status (uploading / done / duplicate /
failed), a **Retry** button for failed files, and duplicate warnings from
the server response. Uploads go to `POST /api/v1/admin/uploads/bulk`
(multipart: `section` + `files[]`) and are **always saved as DRAFT —
never auto-published**. After a successful upload the result list links
each created draft to its edit form so it can be reviewed and published.

**File manager (🗂️ فائلز).** Table from `GET /api/v1/admin/files` with
search, section filter, file-type filter and newest/oldest sort; columns
show size, upload date, section, linked item and an **Unused** badge.
Per row: **Preview**, **Download**, **Replace** (file picker →
`POST /api/v1/admin/files/{id}/replace`) and **Delete** with a
confirmation modal. If the server answers `409` (file linked to published
content) the panel names the referencing item and offers a "delete anyway"
confirm that retries with `?force=true`.

**Previews.** The preview modal picks the viewer by MIME type: PDF opens
in the existing PDF.js book reader (`pages/book-reader.html?src=…`, the
same reader the public app uses) with an embedded fallback and download
link; audio gets `<audio controls>` (play/pause/seek/duration); video gets
`<video controls>` (fullscreen + volume); images get zoom in/out; Urdu
text gets an RTL Nastaliq preview with A− / A+ font-size buttons. A
**Preview** button sits on every content-list row and every file-manager
row.

**Content forms.** Every form carries a status selector
(draft / review / published / archived). Fields per section (only fields
the API actually has — see `backend/API.md`): Biography — chapter_no,
sort_order + ↑/↓ reorder buttons (`POST /api/v1/admin/biography/reorder`,
falling back to swapping `sort_order`), photo, PDF attachment; Audio —
title, description/topic, published_date, duration (manual — the server
does not auto-detect it from the upload); Video — file or streaming URL,
thumbnail upload, duration, published_date; Books — author, cover,
volumes with numbers and ordering; Articles — body (Urdu text), source,
issue_no, page_no, category, PDF, allow-download; Testimonials — prominent
Approve / Reject buttons (approve sets `approved=true` + `published`, so
only approved testimonials go public).

**Password reset.** There is no email reset. In the panel: Settings →
Change password (current + new, min 8 chars). If the password is lost, run
on the server: `cd backend && .venv/bin/python reset_admin_password.py
<username>` — it prints a new password once. Admins can also reset another
user's password via `POST /api/v1/auth/admin/reset-password`.

**Mobile.** At 390 px the sidebar collapses behind a ☰ hamburger in the
top bar; tables stack/scroll and forms stay usable. Urdu labels are RTL
throughout. Brand colours: Charcoal `#171717`, Antique Gold `#C9A653`,
Warm Cream `#F4E4B8`, Soft Gold `#E7CC86`, Off White `#F8F5EC`.

## 3. Serving the frontend

The public frontend is plain static files (`splash.html`, `home.html`,
`pages/*.html`, `search.html`, `downloads.html`, `assets/`). Any static
host works: nginx, Apache, GitHub Pages, Netlify, or the same host as the
API behind a reverse proxy.

Local development:

```bash
cd ~/workspace/maktabah-al-irshad
python3 -m http.server 8001
# open http://127.0.0.1:8001/splash.html
```

(The testing stage used a range-capable Node server on `127.0.0.1:8080`;
audio/video seeking needs a host that answers `Range` requests with
`206` — most static hosts do. The API's own `/media/*` routes also
support `Range`.)

**API base address.** The frontend reads the API base from
`assets/js/api.js` (`window.MAKTABA_API_BASE`, default
`http://127.0.0.1:8000`). Change it to the production origin (HTTPS) when
deploying — one line. The same applies to the Android app (§6).

## 4. Backup & restore

```bash
cd ~/workspace/maktabah-al-irshad/backend
bash scripts/backup.sh
# writes backend/backups/maktaba_al_irshad_<YYYYMMDD_HHMMSS>.dump
# keeps the last 3 dumps

bash scripts/restore.sh backend/backups/<dump-file>
# restores into the LIVE database — use only to roll back a real backup
```

Test a backup without touching live data (restore into a scratch DB):

```bash
sudo -u postgres createdb maktaba_restore_scratch
pg_restore --no-owner --no-privileges -d maktaba_restore_scratch \
  backend/backups/<dump-file>
# compare row counts with the live DB, then:
sudo -u postgres dropdb maktaba_restore_scratch
```

A scheduled backup cron is configured for the Mufti Online project at
03:00 PKT daily; for this project, run `scripts/backup.sh` from a cron
entry on the server and keep the dumps off the web root. The backup covers
the **database only** — copy `backend/uploads/` (uploaded audio/video/PDFs)
alongside it; the frontend files are in the project repo/backup folder.

## 5. VM-replacement recovery (this actually happened on 2026-12-06)

A VM replacement wipes `/var` — PostgreSQL and its data are lost, and
`/tmp` is wiped too. `~` (home) survives, including the project, the
virtualenv, and the Android SDK. Recovery:

```bash
# 1. Reinstall PostgreSQL (debs are usually cached, so apt is quick)
sudo apt update && sudo apt install -y postgresql-16
sudo pg_ctlcluster 16 main start

# 2. Recreate role + databases (password from backend/.env — never source
#    .env in bash; read it with Python or copy the value by hand)
sudo -u postgres psql -c "CREATE ROLE maktaba LOGIN PASSWORD '<DB_PASSWORD>';"
sudo -u postgres psql -c "CREATE DATABASE maktaba_al_irshad OWNER maktaba;"
sudo -u postgres psql -c "CREATE DATABASE maktaba_al_irshad_test OWNER maktaba;"

# 3. Apply migrations + seed admin
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python setup.py

# 4. Reset the admin password (the seeded one is random and unknown)
.venv/bin/python reset_admin_password.py admin

# 5. Restart the API and verify
.venv/bin/python start_api.py
curl http://127.0.0.1:8000/health   # {"status":"ok","db":"ok"}
curl http://127.0.0.1:8000/api/v1/stats/public
```

If a database backup dump survives (keep one off the VM), restore it with
`scripts/restore.sh` instead of starting from an empty database — the
steps above only recreate an **empty** database.

## 6. Android build

Project: `~/workspace/maktabah-al-irshad/android/` (see `android/README.md`).

### 6.1 Normal build (Android Studio / any normal machine)

Requirements: Android Studio Ladybug (2024.2) or newer, JDK 17, Android
SDK with API 34 platform + build-tools 34.0.0, Gradle 8.7, AGP 8.5.2
(the wrapper downloads Gradle; AGP/Kotlin versions are pinned in the
project).

```bash
export ANDROID_HOME=$HOME/Android/Sdk
cd ~/workspace/maktabah-al-irshad/android
./gradlew assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

**2026-12-07 note — Gradle daemon broken on this VM:** `assembleDebug` fails with `Could not receive a message from the daemon` / `Unexpected type tag 109` (Gradle 8.7 and 8.11.1 alike; localhost TCP itself is fine). For an asset-only change, repack the last good APK instead: replace the file under `assets/`, re-zip, `zipalign -f 4`, `apksigner sign` with the debug keystore below, then `apksigner verify`. **If a repack will not install, build fresh without Gradle:** `android/manual-build/build.sh` (kotlinc + d8 + aapt2, documented in TESTING_REPORT.md §13). A full rebuild needs Android Studio or a fixed Gradle environment.

**Debug keystore (created 2026-12-07; the Dec 6 one was lost in a VM replacement):** `~/.android/debug.keystore`, alias `androiddebugkey`, password `android`, SHA-256 `B8:5D:B7:CC:95:80:67:A6:B7:88:B9:FD:E8:52:1F:74:B9:A3:9A:EA:3D:9F:BD:F8:3C:6F:96:CA:85:79:61:53`. Keep using this keystore for every debug build/repack — a different key means the user must uninstall before reinstalling. Fixed APK 2026-12-07: `~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-fixed.apk` (SHA-256 `23c06f1e…`), splash Continue button fixed (was a dead `<div>`, now a link to `home.html`).

Verify:

```bash
$ANDROID_HOME/build-tools/34.0.0/apksigner verify app/build/outputs/apk/debug/app-debug.apk
$ANDROID_HOME/build-tools/34.0.0/aapt dump badging app/build/outputs/apk/debug/app-debug.apk \
  | grep -E "^package:|^application-label|^launchable-activity"
sha256sum app/build/outputs/apk/debug/app-debug.apk
```

Expected: package `com.meemacademy.maktabah`, versionCode 1,
versionName 1.0.0, label "Maktabah Al-Irshad". The debug APK built on
2026-12-06 was 3,235,537 bytes, SHA-256
`4a551ae2194b73d7ad59a742c1659b22cb29c1b5f47ea3e6c6d0e21926cbd6fe`.

### 6.2 Before shipping the APK

1. **API base address** — the bundled pages default to
   `http://127.0.0.1:8000`, which on a real phone is the phone itself.
   Set `window.MAKTABA_API_BASE` in `android/app/src/main/assets/assets/js/api.js`
   (and in the web copy) to the hosted HTTPS API origin, and set
   `usesCleartextTraffic=false` in `AndroidManifest.xml` (currently `true`
   for the dev HTTP API only).
2. **Release signing** — create a release keystore, sign a release build
   (`./gradlew bundleRelease`), and keep the keystore + passwords safe;
   they are required for every future Play Store update.
3. **Test on a real device** — the debug APK has only been verified by
   `apksigner`/`aapt`; it has never been installed or run on a phone.
4. **Content** — the app currently has no real content; all sections show
   honest empty states until the owner adds bayan, books, articles and
   biography entries via the admin panel.

### 6.3 Known defect to fix before release

`splash.html` is fixed 720px wide and is clipped on small phones (390px
viewport). Apply the same fluid `max-width:720px` + viewport treatment
used on `home.html`. See TESTING_REPORT.md D-01. This is a design fix the
owner must approve (the splash design itself is approved as-is).

## 7. Owner checklist (before going live)

- [ ] Host the backend (VPS / cloud) with HTTPS (reverse proxy).
- [ ] Host the frontend (same host or a static host) and set the API base
      to the HTTPS origin in `assets/js/api.js`.
- [ ] Set `ALLOWED_ORIGINS` in `backend/.env` to the frontend origin(s).
- [ ] Set fresh `SECRET_KEY` / `JWT_SECRET_KEY` (long, random, unique).
- [ ] Run `reset_admin_password.py admin`, save the password, then change
      it after first login.
- [ ] Add real content via the admin panel (audio, video, books + volumes,
      articles, biography chapters, approve testimonials).
- [ ] Fix the splash 390px overflow (D-01) — owner-approved one-line fix.
- [ ] Set up scheduled backups (`scripts/backup.sh` + `backend/uploads/`
      copy) and test a restore.
- [ ] Build the release APK/AAB with a release keystore; test on a real
      phone; set `usesCleartextTraffic=false`.
- [ ] Domain + DNS, site icon, and (if wanted) Play Store listing.

## 8. Free hosting: Render + Neon + Cloudflare R2 (2026-12-07)

Full exact setup guide: `deploy/free-render/README.md`. Summary:

**Architecture.** Render free web service runs the FastAPI app (Docker,
`deploy/free-render/Dockerfile` + `render.yaml` Blueprint). Neon free
PostgreSQL holds the database (`DATABASE_URL` pasted from the Neon
dashboard — pooled string, `sslmode=require&channel_binding=require`,
used as-is). Cloudflare R2 free holds every uploaded file
(`STORAGE_BACKEND=r2`). No Render Postgres — its free database expires
30 days after creation and is then deleted.

**Storage backends** (`app/storage.py`, env `STORAGE_BACKEND`):
- `local` (default): files on disk under `UPLOAD_DIR`. Dev + VPS.
- `r2`: files in R2 via the S3-compatible API (boto3). DB paths never
  change (`uploads/<dir>/<rel>`); the R2 key is the same path without
  the `uploads/` prefix, subfolders preserved. R2 settings come from
  server-side env vars only: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
  `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` (optional `R2_ENDPOINT`, default
  `https://<account>.r2.cloudflarestorage.com`). Missing vars with
  `STORAGE_BACKEND=r2` fail loudly at startup. Secrets never appear in
  served files, logs, or the app (enforced by `tests/test_storage.py`).

**Per-file limits** (`app/uploads.py` `UPLOAD_TYPES`): audio 200 MB,
video 500 MB, PDFs 200 MB, images 20 MB. Extension + MIME validated;
oversize rejected 413 while streaming.

**Free-tier limits (verified 2026-12-07 from the providers' own docs):**
- R2: 10 GB storage/month, 1M Class A ops/month, 10M Class B ops/month,
  egress free. Sources: developers.cloudflare.com/r2/pricing/,
  developers.cloudflare.com/r2/platform/limits/.
- Neon: 100 CU-hours/month/project, 1 GB storage/project, scale-to-zero
  after 5 min idle, no card required, permanent free plan.
  Source: neon.com/pricing.
- Render free web service: 512 MB RAM, 0.1 CPU, 750 hrs/month, spins
  down after 15 min idle (~1 min wake), no shell, no persistent disk.
  Source: render.com/docs/free.
- **Guards in the app:** `GET /api/v1/admin/stats` returns a `storage`
  block (backend, used_bytes, limit_bytes, used_percent, warning at
  >=80%, full at 100%); the admin dashboard shows the warning; uploads
  are rejected with 413 at 100%, so the R2 free allowance is never
  exceeded by uploads. Neon suspends compute (never deletes data) when
  its CU-hours run out.

**Media serving.** All `/media/*` routes stream from the configured
backend with HTTP Range support (200/206/416, suffix + open-ended
ranges), in 1 MB chunks — audio/video seeking and PDF.js reading work
identically on local disk and R2.

**Backups.** DB: `scripts/backup.sh` (pg_dump; works with the Neon URL
— it is a plain `postgresql://` string). File manifest:
`GET /api/v1/admin/backup/manifest` (admin only) or
`backend/.venv/bin/python scripts/r2_manifest.py` — lists every stored
object (key, size, etag, SHA-256 where the DB knows it) plus every DB
file row and any rows missing from storage. Restore: restore the dump
(`scripts/restore.sh`), then compare with the manifest and re-upload
any missing objects from a local copy. See `deploy/free-render/README.md`
§ "بیک اپ اور واپسی".

**Android API base.** `assets/js/api.js` reads
`window.MAKTABA_API_BASE` (default `http://127.0.0.1:8000`). Production:
set it to the Render origin, e.g.
`window.MAKTABA_API_BASE = 'https://maktabah-api.onrender.com'`
(before api.js loads), in both the web copy and
`android/app/src/main/assets/assets/js/api.js`. The admin panel needs
no change (same-origin). Set `usesCleartextTraffic=false` once the API
is HTTPS, then rebuild the APK.
