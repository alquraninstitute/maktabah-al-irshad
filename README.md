# Maktabah Al-Irshad (مکتبۃ الارشاد)

An Islamic digital library app for **MEEM ONLINE ACADEMY**, dedicated to
the memory of Hazrat Aqdas Sheikh-ul-Hadith Maulana Irshad Ahmad (Rahimahullah),
former Muhtamim of Jamia Darul Uloom Kabirwala.

**Design:** charcoal black `#171717`, antique gold `#C9A653`, warm cream
`#F4E4B8`, off-white `#F8F5EC`. The splash screen and the six-card home
screen are approved designs — do not redesign them.

## Sections (home screen, in order)

1. سوانح حیات — Biography (chapters + reader)
2. آڈیو بیانات — Audio bayan (player, seek, download, downloads library)
3. ویڈیو بیانات — Video bayan (player, seek)
4. کتب — Books (detail page + PDF reader with search & bookmarks)
5. مضامین — Articles (reader with font controls + find)
6. تاثرات — Testimonials (public submit form; shown only after admin approval)

Plus global search (`search.html`), a downloads library
(`downloads.html`), and an admin panel (`admin/` served by the API).

> **No fake content anywhere.** Until the owner adds real content, every
> section shows an honest empty state ("ابھی کوئی … موجود نہیں").

## Project structure

```
maktabah-al-irshad/
├── splash.html                 # approved splash / welcome screen
├── home.html                   # approved 6-card home screen
├── pages/                      # section pages + detail/reader pages
├── search.html  downloads.html
├── assets/                     # js (api.js, readers, players), css, images, fonts
│   └── js/vendor/pdfjs/        # vendored PDF.js (offline reading)
├── backend/                    # FastAPI + PostgreSQL API
│   ├── main.py  models.py  auth.py  crud.py  admin.py
│   ├── setup.py                # migrations + admin seed
│   ├── reset_admin_password.py # set the admin password (server-side only)
│   ├── scripts/backup.sh  scripts/restore.sh
│   ├── tests/                  # 45-test pytest suite
│   └── API.md                  # API contract
├── admin/                      # admin panel UI (served by the API at /admin/)
├── android/                    # Android Studio WebView project
│   └── README.md               # how to open & build
├── final-shots/                # 28 screenshots (14 pages × 720px / 390px)
├── TESTING_REPORT.md           # full verification evidence
├── DEPLOYMENT.md               # installation, hosting, backup, Android build
└── README.md                   # this file
```

## Run locally

### Frontend only (static pages)

```bash
cd ~/workspace/maktabah-al-irshad
python3 -m http.server 8001
# open http://127.0.0.1:8001/splash.html
```

### Backend API

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python start_api.py
# API on http://127.0.0.1:8000
curl http://127.0.0.1:8000/health   # {"status":"ok","db":"ok"}
```

Full backend setup (DB, `.env`, admin password) is in `DEPLOYMENT.md` §2.
The frontend talks to the API base set in `assets/js/api.js`
(`window.MAKTABA_API_BASE`, default `http://127.0.0.1:8000`).

### Tests

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python -m pytest tests/ -q
# 45 passed

cd ~/workspace/maktabah-al-irshad
NODE_PATH=/home/hatch/workspace/reels-storyboards/asma-ul-husna/node_modules node test-nav.js
# 6/6 cards passed
```

### Android

```bash
export ANDROID_HOME=$HOME/Android/Sdk
cd ~/workspace/maktabah-al-irshad/android
./gradlew assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

Details and verification steps: `android/README.md` and `DEPLOYMENT.md` §6.

## Documentation

- `backend/API.md` — API contract (endpoints, auth, pagination, uploads)
- `TESTING_REPORT.md` — every test with evidence, defect list, what was
  **not** tested (real device, production hosting)
- `DEPLOYMENT.md` — installation, `.env`, DB, admin password, CORS,
  backup/restore, VM-replacement recovery, Android build, owner checklist
- `android/README.md` — Android project guide

## Status (2026-12-06)

- All 12 build stages complete; final testing passed (see
  `TESTING_REPORT.md`): nav 6/6, pytest 45/45, feature tests 33/33,
  pagination verified, backup/restore verified.
- Debug APK built and verified (3.2 MB, `com.meemacademy.maktabah`
  v1.0.0) — **not yet tested on a real device**.
- One known defect: splash page clips at 390px viewport (D-01) — needs an
  owner-approved one-line fluid fix.
- Live database is empty (all test data deleted); the admin password is
  unknown and must be reset with `reset_admin_password.py` before going live.
