# Maktabah Al-Irshad — Setup Notes (things the owner must provide)

## Already done (on this machine)

- PostgreSQL 16 cluster `main` running on port 5432; database
  `maktaba_al_irshad` (+ `maktaba_al_irshad_test` for tests); role `maktaba`.
- Backend complete and verified: 42/42 pytest tests pass; live API verified
  (login, public lists, admin 401, upload, media Range 206); backup +
  restore verified into a scratch database.
- Seed admin user exists: username **`admin`**. The password was generated
  once by `setup.py` and printed once at setup time — it is **not stored
  anywhere**. If it is lost, reset it on the server with:
  `python3 reset_admin_password.py admin`
  (then change it after login via `POST /api/v1/auth/change-password`).
  There is no email-based password reset.

## The owner must provide / decide

1. **Hosting for the API** — the API currently runs only on this VM at
   `http://127.0.0.1:8000`. For real use it needs a server (VPS or similar)
   with Python 3.12 + PostgreSQL 16, running `start_api.py` behind a
   reverse proxy.
2. **Domain + HTTPS** — a domain (e.g. `api.emaktab.net` or similar) and an
   HTTPS reverse proxy (nginx/Caddy) in front of uvicorn, with a TLS
   certificate (e.g. Let's Encrypt). The API must never be exposed over
   plain HTTP publicly, and `ALLOWED_ORIGINS` in `backend/.env` must be
   updated to the real frontend origin(s).
3. **Production secrets** — on the production server, generate a fresh
   `JWT_SECRET` and DB password in `backend/.env` (never reuse the dev
   values); set a strong admin password after first login.
4. **Real content** — the database is currently EMPTY (0 items in every
   section). No demo/fake content was seeded. Audio, videos, books, articles,
   testimonials and biography chapters must be added via the Admin Panel
   (or the API) by the owner. Uploads go to `backend/uploads/` — back this
   directory up separately from the database.
5. **Backup storage** — `scripts/backup.sh` keeps the last 7 dumps in
   `backend/backups/` on the same VM. For safety, copy dumps (and the
   uploads directory) off the VM regularly (e.g. Google Drive / external
   storage). A daily cron for `backup.sh` is recommended on the production
   server (example: `0 3 * * * cd <backend> && bash scripts/backup.sh`).
6. **Email (only if ever wanted)** — there is deliberately no email-based
   password reset. If the owner later wants one, they must provide an SMTP
   account / transactional-email service and ask for the reset flow to be
   built; until then the server-side reset script is the only path.
7. **Android app / frontend wiring** — the app must point at the production
   API base URL (`https://<domain>/api/v1`) and the media base
   (`https://<domain>/media/...`). The API contract is in `API.md`.
   The app currently points at an emulator-only address in the Mufti Online
   project — that is a different app and is out of scope here.
8. **Play Store / deployment** — out of scope for this backend task; the
   owner (or another developer) handles the Android build and store listing.
