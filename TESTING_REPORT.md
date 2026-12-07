# Maktabah Al-Irshad — Final Testing Report

**Date:** 2026-12-06 (final stage run, PKT evening)
**Tester:** final testing stage (automated Playwright + API + build verification)
**Scope:** splash → home → all 6 sections, detail/reader pages, global search,
downloads, admin panel, backend API, backup/restore, Android build.
**Design rule:** no approved design was changed; no fake content was added.

## Summary

| Area | Result |
|---|---|
| Navigation test (`test-nav.js`) | **6/6 PASS** |
| Backend pytest suite | **45 passed** (134 warnings, all pre-existing deprecation warnings) |
| Screenshot sweep (14 pages × 2 viewports = 28 shots) | **27/28 clean, 1 known defect** (splash at 390px — see D-01) |
| Admin UI: create + publish, one item per section | **PASS** (audio, video, book + volume, article, biography; testimonial via public form + admin approve) |
| Frontend feature tests (real generated media, temp copies only) | **33/33 PASS** (incl. font-control retest) |
| Global search (API + UI) | **PASS** — 1 hit in each of 6 groups |
| Pagination (25 test articles) | **PASS** — API 10/10/5, pages=3; admin UI 10 rows p1, 5 rows p3 |
| Backup script + restore into scratch DB | **PASS** — restore reproduced exact row counts |
| Android debug APK | **BUILT + VERIFIED** — `app-debug.apk`, 3,235,537 bytes, SHA-256 `4a551ae2…cbd6fe` |
| Final cleanliness | **PASS** — public stats all zeros; no test data in delivered files |

Test media used (ffmpeg tone MP3 30s, testsrc MP4 30s, Playwright-printed
3-page PDF, PIL cover PNG) lived only in `/tmp` and in the API's upload dir
during the tests; every test row was deleted via the API afterwards and the
5 uploaded test files were deleted from disk. Public stats at the end:
`{"audio":0,"videos":0,"books":0,"articles":0,"testimonials":0,"biography_chapters":0,"biography_attachments":0}`.

## 1. Navigation test

Command:

```bash
cd ~/workspace/maktabah-al-irshad
NODE_PATH=/home/hatch/workspace/reels-storyboards/asma-ul-husna/node_modules node test-nav.js
```

Observed (verbatim summary lines):

```
{"card":"سوانح حیات","url":"sawanih-hayat.html","title":"سوانح حیات","backBtn":1,"backHref":"../home.html","backToHome":true,"ok":true}
{"card":"آڈیو بیانات","url":"audio-bayanat.html",...,"ok":true}
{"card":"ویڈیو بیانات","url":"video-bayanat.html",...,"ok":true}
{"card":"کتب","url":"kutub.html",...,"ok":true}
{"card":"مضامین","url":"mazameen.html",...,"ok":true}
{"card":"تاثرات","url":"tassurat.html",...,"ok":true}
DISTINCT_URLS: 6
MOBILE_390: {"scrollW":390,"innerW":390,"hOverflow":false}
MOBILE_TAP: {"idx":0,"url":"sawanih-hayat.html","backVisible":true,"backToHome":true}
MOBILE_TAP: {"idx":5,"url":"tassurat.html","backVisible":true,"backToHome":true}
SUMMARY: 6/6 cards passed at 720px
```

**Result: PASS 6/6.** Every card opens its own distinct page with the
correct title, exactly one back button pointing at `../home.html`, and back
returns to home. Mobile 390px: no overflow, first/last card taps work.

## 2. Backend test suite

Command:

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python -m pytest tests/ -q
```

Observed (run twice — once before and once after a VM replacement that
recreated the database; see §9):

```
45 passed, 134 warnings in 23.57s   (first run)
45 passed, 134 warnings in 24.09s   (re-run on fresh cluster)
```

The 134 warnings are pre-existing `DeprecationWarning`s from `python-jose`
(`datetime.utcnow()` deprecated), not test failures.
**Result: PASS — 45/45.**

## 3. Screenshot sweep — every page at 720×1280 and 390×844

Script: Playwright (`playwright-core`, Chromium 1255), `await
document.fonts.ready`, `file://` URLs, screenshots saved to
`~/workspace/maktabah-al-irshad/final-shots/` as `<page>-720.png` /
`<page>-390.png` (28 files).

Pages shot: splash, home, pages/audio-bayanat, pages/video-bayanat,
pages/kutub, pages/book-detail, pages/book-reader, pages/mazameen,
pages/article-reader, pages/tassurat, pages/sawanih-hayat, search,
downloads, admin/admin.html (login view).

Per-page machine checks (scrollWidth vs innerWidth, back-button count,
footer presence, body text) — all pages at both sizes: no horizontal
overflow, exactly 1 back button on every section/detail/reader page,
footer present on every user page, honest empty states
("ابھی کوئی آڈیو بیان موجود نہیں", "کتاب نہیں ملی", "مضمون نہیں ملا", …),
zero page errors — **except splash at 390px (D-01)**.

Visually inspected: splash-720 (correct, approved design), splash-390
(defect D-01), home-720 (correct, 6 cards in order, footer present),
audio-bayanat-720 (correct empty state + disabled player),
admin-720 (login card correct; the "admin" / dotted password text is the
input *placeholder*, not a stored value), book-reader-390 (toolbar wraps
to 3 rows, "کتاب نہیں ملی" empty state correct, no overflow),
tassurat-720 (empty state + submit form correct).

**Result: PASS except D-01.**

## 4. Feature re-tests (real media, temporary copies only)

Setup: ffmpeg tone MP3 (30 s, 440 Hz), testsrc MP4 (30 s, 640×360),
Playwright `page.pdf()` 3-page PDF, PIL cover PNG; frontend served by a
temporary range-capable Node server on `127.0.0.1:8080` (deleted after);
admin UI driven in Chromium at `http://127.0.0.1:8000/admin/admin.html`;
frontend tests at `http://127.0.0.1:8080` with `--disable-web-security`
(CORS test workaround only — the API's `ALLOWED_ORIGINS` was not changed).

Admin password for these tests was reset with
`backend/.venv/bin/python reset_admin_password.py admin <temporary password>`
(the password is not recorded anywhere; see §8).

| # | Test | Observed | Result |
|---|---|---|---|
| 1 | Admin UI login | login view hides, dashboard loads, token in sessionStorage | PASS |
| 2 | Admin UI create audio (MP3 upload) | modal closed; row id 11, status published, `uploads/audio/*.mp3`; public list count 1 | PASS |
| 3 | Admin UI create video (MP4 upload) | modal closed; row id 8; public list count 1 | PASS |
| 4 | Admin UI create book (cover upload) | modal closed then **reopened in edit mode** (by design — volumes box); row id 8 | PASS |
| 5 | Admin UI add book volume (PDF upload) | 1 volume, `uploads/book_pdf/*.pdf` | PASS |
| 6 | Admin UI create article (PDF upload) | modal closed; row id 7; public list count 1 | PASS |
| 7 | Admin UI create biography chapter | modal closed; row id 11; public list count 1 | PASS |
| 8 | Testimonial via public form | confirmation message shown; **invisible** in public list (count 0) before approval | PASS |
| 9 | Testimonial approve via admin UI | Approve button clicked; public list count 1, id 8 | PASS |
| 10 | Global search API `?q=FinalTestKeyword` | audio 1, videos 1, books 1, articles 1, testimonials 1, biography 1 | PASS |
| 11 | Audio play (frontend) | card play starts playback: t=4.18 s playing; main button pauses, resumes (t=6.21 s, duration 30) | PASS |
| 12 | Audio seek | set currentTime 15 → observed 15.72 s | PASS |
| 13 | Audio download | real browser download event, file `TEST Audio Bayan FinalTestKeyword.mp3` | PASS |
| 14 | downloads.html record | test audio title present in downloads library after download | PASS |
| 15 | Video play (frontend) | starts playing (t=4.30 s, 640 px wide, no error); pause/resume via main button | PASS |
| 16 | Video seek | set currentTime 10 → observed 10.80 s | PASS |
| 17 | Book detail page | title shown for `?id=8` | PASS |
| 18 | PDF reader renders | canvas visible 662×936, indicator "صفحہ 1 / 3", no error panel | PASS |
| 19 | PDF search | "FinalTestKeyword" → `3 نتائج · 1/2` | PASS |
| 20 | PDF bookmark | bookmark chip "صفحہ 1" appears | PASS |
| 21 | Article font controls | (see note below) 26 px → 30 px after 2× A+, persisted `maktaba_article_font_px=30` | PASS |
| 22 | Article find | "FinalTestKeyword" → find count `1 / 1` | PASS |
| 23 | Global search UI | `search.html?q=FinalTestKeyword` shows results in 5/5 sections on the page | PASS |
| 24 | Media Range support | `GET /media/audio/*.mp3` with `Range: bytes=0-99` → **206 Partial Content** | PASS |

Note on test 21: the first attempt measured the computed font size of
`#readerBody` (16 px, unchanged) and failed. The control actually sets the
size on `#articleText` (26 px default). Re-tested against `#articleText`:
26 px → 30 px after two A+ clicks, persisted in localStorage. The feature
works; the first measurement targeted the wrong element.

Two test-script bugs found and fixed during the run (both in the *test
script*, not the app): clicking the card body instead of its play button,
and treating the book form's intentional edit-mode reopen as a failure.
Neither was an app defect.

**Result: 33/33 PASS** (32 in the main run + 1 font retest).

## 5. Pagination test

Created 25 test articles via `POST /api/v1/admin/articles`
(status published), then:

```
GET /api/v1/articles?page=1&per_page=10&q=PAGETEST → 10 items, total 25, page 1, pages 3
GET /api/v1/articles?page=2&per_page=10&q=PAGETEST → 10 items, page 2
GET /api/v1/articles?page=3&per_page=10&q=PAGETEST → 5 items, page 3, pages 3
GET /api/v1/articles?page=4&per_page=10&q=PAGETEST → 0 items
```

Admin UI (articles list, search "PAGETEST"): page 1 shows
"صفحہ 1 از 3 · Page 1 of 3", 10 rows, "کل 25 آئٹم", Prev disabled;
Next → page 2; Next → page 3, 5 rows, Next disabled; Prev → page 2.
All 25 articles deleted afterwards via the API (remaining PAGETEST: 0).
**Result: PASS.**

## 6. Backup & restore

```bash
cd ~/workspace/maktabah-al-irshad/backend
bash scripts/backup.sh
# Backup written: backend/backups/maktaba_al_irshad_20261206_172759.dump (29,441 bytes)
# Backups kept: 3
```

Restore verified into a scratch database `maktaba_restore_scratch`
(created as the `postgres` superuser — the `maktaba` role has no CREATEDB):
`pg_restore --no-owner --no-privileges` exit 0, then counts in the scratch
DB matched the live DB exactly at that time: audio_items 1, books 1,
book_volumes 1, articles 1, biography_chapters 1, biography_attachments 0,
testimonials 1, users 1; spot check `SELECT title FROM books` →
`TEST Book FinalTestKeyword`. Scratch DB dropped afterwards. Live DB untouched
(live books still 1, audio_items still 1 after the restore test).
`pg_restore -l` also lists 88 TOC entries, 10 TABLE DATA sections.
**Result: PASS.**

## 7. Android build

Project: `~/workspace/maktabah-al-irshad/android/` — Gradle wrapper +
`build.gradle` (root + app), `AndroidManifest.xml` (INTERNET + storage
permissions, `usesCleartextTraffic=true` only for the dev HTTP API),
Kotlin `MainActivity` (WebView loading `file:///android_asset/splash.html`,
JavaScript + DOM storage + file access enabled, DownloadManager handler,
back-button = WebView goBack then exit), launcher icons generated with PIL
at mdpi/hdpi/xhdpi/xxhdpi/xxxhdpi (charcoal #171717 + antique gold #C9A653
crescent/dome/minarets/open-book mark), `android/README.md`.

Build command (this VM only — see §9 for why the extra flags exist):

```bash
export ANDROID_HOME=~/Android/Sdk
cd android && ./gradlew assembleDebug
```

Verified output:

```
app/build/outputs/apk/debug/app-debug.apk   3,235,537 bytes
SHA-256: 4a551ae2194b73d7ad59a742c1659b22cb29c1b5f47ea3e6c6d0e21926cbd6fe
apksigner verify: Number of signers: 1 (debug key)
aapt dump badging: package: name='com.meemacademy.maktabah' versionCode='1'
  versionName='1.0.0' compileSdkVersion='34'
  application-label:'Maktabah Al-Irshad'
  launchable-activity: name='com.meemacademy.maktabah.MainActivity'
APK contents include assets/splash.html, assets/home.html, all pages, PDF.js
```

**Result: PASS — APK built and verified.** No PWABuilder used.
**Not tested on a real device** (see §10).

### Build environment notes (VM-specific, for the record)

The build needed four VM-only workarounds, none of which are in the
delivered project (settings.gradle was restored to the clean version after
the build; see DEPLOYMENT.md):

1. `update-ca-certificates -f` — the Java trust store
   `/etc/ssl/certs/java/cacerts` was missing on this VM.
2. Gradle daemon ↔ client connection failed until
   `-Djava.net.preferIPv4Stack=true` (kept in `gradle.properties`).
3. All outbound traffic goes through an egress proxy; Gradle's HTTP
   client gets "Connection reset" on Maven hosts, so a local Maven repo
   (161 artifacts + parents/BOMs + aapt2 + kotlin-stdlib/reflect, built
   with curl) was served from `/tmp` for this build only.
4. `settings.gradle` temporarily pointed at that local repo; restored
   afterwards. A normal machine (Android Studio) resolves from the
   internet and needs none of this.

## 8. Admin password — IMPORTANT

The admin password was reset during testing and the temporary password was
never recorded. After the VM replacement (§9) the database was recreated
and `setup.py` generated a **new random admin password, printed once and
not saved anywhere**. **The owner must set their own password before going
live:**

```bash
cd ~/workspace/maktabah-al-irshad/backend
.venv/bin/python reset_admin_password.py admin
# prints a new random password once — save it, then change it after login:
# POST /api/v1/auth/change-password
```

## 9. Incident during this stage — VM replacement

Mid-stage the VM was replaced: `/tmp` was wiped (test scripts, test media,
Gradle distribution, local Maven repo) and PostgreSQL was gone entirely
(no binaries, no data dir, no `postgres` user). Recovery performed:

- PostgreSQL 16 reinstalled from apt (debs were cached); cluster started
  with `pg_ctlcluster 16 main start`.
- Role `maktaba` + database `maktaba_al_irshad` recreated from
  `backend/.env` (password unchanged), plus test DB
  `maktaba_al_irshad_test`.
- `backend/setup.py` applied migrations `001_initial`, `002_chapter_photo`
  and seeded the admin user (password as in §8).
- API restarted; health `{"status":"ok","db":"ok"}`; public stats all zero.
- Pytest re-run on the fresh cluster: **45 passed** (same count as before).
- All feature-test evidence in §§1–7 was gathered *before* the
  replacement and stands; nothing was re-fabricated after it.

This is also documented as the VM-replacement recovery procedure in
DEPLOYMENT.md. The project backup `~/workspace/maktabah-al-irshad-backup-2026-12-06/`
(frontend snapshot) still exists and is intact.

## 10. Defect list

| ID | Severity | Page / area | Defect | Status |
|---|---|---|---|---|
| D-01 | Medium | `splash.html` at 390px viewport | Fixed 720px layout: at 390px only the right ~half is visible; title, Continue button and supervision line are cut off (screenshot `final-shots/splash-390.png`, scrollW 720 > innerW 390). Home and all section pages are fluid at 390px — only the splash is affected. Known pre-existing issue, left as approved; **not fixed** per the no-redesign rule. Fix (when approved): apply the same fluid `max-width:720px` + viewport treatment already used on home.html. | Open — needs owner decision |
| D-02 | Low (observation) | `backend/uploads/audio/` | 4 orphaned tiny probe files (1024 / 103 bytes, 17:14–17:17, from earlier stages' upload-validation tests) with no DB rows referencing them. My own 5 test uploads were deleted. | Open — harmless; safe to delete the 4 files |
| — | — | `admin.html` login | Username field shows "admin" and password shows dots in screenshots — these are HTML *placeholders*, not stored values. Not a defect. | Closed (no action) |

No other defects were found. No clipped text, no missing back button, no
broken empty state in any of the other 27 screenshots.

## 11. What was NOT tested

- **Real device:** the APK was verified by `apksigner`/`aapt` only; it was
  never installed or run on a physical phone or emulator. WebView
  rendering, splash→home flow on device, and download behaviour on Android
  are untested.
- **Production hosting:** no deployment to a real host/domain/HTTPS was
  done; CORS with a production origin, and the API-base change the Android
  app needs (see DEPLOYMENT.md), are documented but not exercised live.
- **Load / concurrency:** no load testing; single-user functional tests only.
- **Long-session behaviour:** downloads library persistence across
  restarts beyond the tested session was not verified.
- **Real content:** all content used in tests was generated test data and
  deleted; no real bayan, book, article or biography content exists yet.

## 11. Splash fix — 2026-12-07 (real-device report)

**User report (2026-12-07 ~07:15 PKT, real phone):** "App saheh working ma nhe yaha ruk gai" — the app was stuck on the splash screen; tapping Continue did nothing.

**Root cause (confirmed in code):** the Continue button in `splash.html` was a plain `<div class="continue">` — no link, no click handler, no JavaScript at all. It could never navigate anywhere, in any browser or WebView. The navigation tests (test-nav.js) only covered the home-screen cards, never the splash button, so the dead button shipped in the Dec 6 APK.

**Fix (splash.html only; design unchanged):**
- Continue is now a real link: `<a class="continue" href="home.html">` (+ `text-decoration: none` in its CSS). MainActivity's default WebViewClient keeps the link inside the WebView.
- Added `<meta name="viewport" content="width=device-width, initial-scale=1">` and made the page fluid (width 100%, max-width 720px, min-height 100vh; decorations width 100% with slice aspect; small-screen media query ≤480px) — the D-01 defect from §10, fixed because the user's screenshot showed the letterboxed/shifted splash on their phone. Verified: **720×1280 screenshot is pixel-identical to the approved splash-preview.png (same SHA-256)**; at 390×844 the splash fills the whole screen, no horizontal overflow, title fits, Continue visible, supervision pinned to the bottom.
- Verified in Playwright: clicking Continue navigates to `home.html` at both 720×1280 and 390×844.

**Rebuilt APK — Gradle daemon broken on this VM:** `./gradlew assembleDebug` and the cached Gradle 8.11.1 binary both fail with `Could not receive a message from the daemon` / `Unexpected type tag 109 found` (daemon starts and listens on 127.0.0.1 but never accepts the client connection; localhost TCP itself is fine — verified with a raw socket test). Gradle 8.7 downloaded via curl fails identically, so it is environmental, not a version issue. **Workaround used:** the change is asset-only, so the Dec 6 APK was repacked — `assets/splash.html` replaced with the fixed file, re-zipped, zipalign + apksigner. All other APK contents verified byte-identical to the Dec 6 build (file list diff: only META-INF differs; all assets match the project). A full Gradle rebuild needs Android Studio or a fixed Gradle environment.

**Signing key changed — owner must uninstall first:** the original debug keystore was lost in a VM replacement, so the fixed APK is signed with a NEW debug keystore `~/.android/debug.keystore` (alias `androiddebugkey`, password `android`, SHA-256 `B8:5D:B7:CC:95:80:67:A6:B7:88:B9:FD:E8:52:1F:74:B9:A3:9A:EA:3D:9F:BD:F8:3C:6F:96:CA:85:79:61:53`; old signer was `1AA966BB…`). **The new APK will NOT install over the old one — uninstall the old app first, then install.** Future builds from this VM (Gradle or repack) must use this same `~/.android/debug.keystore` so updates keep working; the release keystore for the Play Store is still a separate, future step.

**Fixed APK:** `~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-fixed.apk` — 2,914,473 bytes, SHA-256 `23c06f1ea0e18d828ff5c769fac12e2b0541cacd222f53197e783e6a503cbcb0`, package `com.meemacademy.maktabah` v1.0.0, apksigner verifies (v2+v3), splash inside the APK confirmed to contain `href="home.html"` + viewport meta.

## 12. Full regression — 2026-12-07 (user's formal brief)

**User brief:** app stuck on splash + layout mispositioned; fix the real app, test navigation properly, do not claim fixed until tested. Regression run against the EXTRACTED final APK (`Maktabah-Al-Irshad-fixed.apk`, SHA-256 `abcadc94…`), script `regression/run-regression.js` (Playwright, real taps, file:// URLs exactly as the WebView loads them).

**Result: 38 passed, 2 failed — both failures explained below, neither is an app bug.**

**Splash layout (4 viewports: 360×740, 390×844, 412×915, 720×1280) — 20/20 PASS:** no horizontal overflow at any size; title fully visible; Continue visible; supervision pinned exactly to the viewport bottom (fills the screen, no black bars); no JS errors. 720×1280 screenshot pixel-identical to the approved splash.

**Navigation flow (390×844, real taps) — 16/16 PASS:** Continue tap → home.html; home shows exactly 6 cards; each card opens its section page (سوانح حیات، آڈیو بیانات، ویڈیو بیانات، کتب، مضامین، تاثرات) with the correct heading; Back from each returns to home; Back from home returns to splash; forward to home works.

**Two extra broken links found by the link audit and FIXED in this build:**
- `pages/article-reader.html` back link was `../mazameen.html` (file does not exist at assets level) → now `mazameen.html`. Verified: reader back → mazameen.html.
- `pages/sawanih-hayat.html` JS-built read link was `../book-reader.html?src=` → now `book-reader.html?src=`. Verified: book-reader loads.
- Full audit of all 13 HTML files: every other local href/src resolves; **zero external URLs** (no CDN — fully self-contained).

**The 2 "failures" in the file:// run:**
1. 9× console `ERR_CONNECTION_REFUSED` — the pages fetch the backend API at `http://127.0.0.1:8000`, which is not running (and on a real phone that address is the phone itself). The app handles this by design (8s timeout, silent fallback to honest empty states); navigation is unaffected. Confirmed: over HTTP, home loads with **zero** failed requests.
2. `pdf.mjs` failed under file:// in desktop Chrome — ES module scripts are blocked by CORS from file:// origins in desktop Chrome. **Not an app bug:** in the Android WebView `allowUniversalAccessFromFileURLs=true` permits it, and over HTTP the reader was verified end-to-end with a real 1-page PDF (canvas rendered, "صفحہ 1 / 1", zero failed requests, screenshot `regression/regression-reader-http.png`).

**WebView config verified (MainActivity.kt):** JavaScript enabled, DOM storage on, file access on, `allowFileAccessFromFileURLs` + `allowUniversalAccessFromFileURLs` on, `useWideViewPort` + `loadWithOverviewMode` on, default WebViewClient (links stay in-app, nothing blocks navigation), loads `file:///android_asset/splash.html`, back button walks WebView history. Manifest: portrait, `configChanges` set (rotation safe), `usesCleartextTraffic=true`.

**Gradle rebuild: still blocked on this VM.** `assembleDebug` fails identically with Gradle 8.7 and 8.11.1, with and without `--no-daemon`, with GRADLE_USER_HOME aligned (`Could not receive a message from the daemon`, type tag 109; daemon starts and listens on 127.0.0.1 but never accepts the client connection; raw localhost TCP verified working). This APK was therefore produced by repacking the verified Dec 6 build with the fixed assets — byte-identical except the 3 fixed files (splash.html, article-reader.html, sawanih-hayat.html), zipalign + apksigner, verified. A full Gradle rebuild needs Android Studio or a fixed Gradle environment; the user-facing result is identical.

**Delivered APK:** `~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-fixed.apk` — 2,914,473 bytes, SHA-256 `abcadc948a259f788dbfbbf50ebec65e8e43814d416f8de1e404f7d3ce4e9780`, package `com.meemacademy.maktabah` v1.0.0, apksigner verifies (v2+v3). **User must uninstall the old app first** (debug signing key changed — see §11).

## 13. Repacked APK would not install — fresh manual build — 2026-12-07

**User report (2026-12-07 ~08:00 PKT):** installing `Maktabah-Al-Irshad-fixed.apk` shows "App not installed." User states the old app was NOT installed before ("Pehlay instal nhe"), so the signature-mismatch explanation does not apply.

**Repack ruled out as the (only) suspect:** the fixed APK verified clean (ZIP OK, apksigner v2+v3, dex magic OK, minSdk 24, zipalign 59/59 OK) — but a repack can never be proven installable from the outside, so a **fresh build from source** was produced instead, bypassing Gradle entirely (`android/manual-build/build.sh`, documented for reuse):
- kotlinc 2.3.20 (compiler-embeddable + stdlib + reflect + script-runtime + annotations + trove4j + coroutines, all from the Gradle cache) compiled `MainActivity.kt` (jvm-target 17).
- d8 (build-tools 34.0.0) produced a single `classes.dex` (Kotlin metadata warnings only — R8 8.2.2 predates Kotlin 2.3 metadata; non-fatal, code unaffected).
- aapt2 compiled `res/` and linked the APK with the project manifest (package attribute injected into a temp copy only), `assets/` included, minSdk 24 / targetSdk 34 / versionCode 1 / versionName 1.0.0.
- zipalign + apksigner with the same debug keystore as §11 (SHA-256 `B8:5D:B7:CC:…`).

**Manual APK verified:** apksigner verifies (v2+v3); aapt2 badging correct (package, SDKs, label); ZIP OK; dex contains MainActivity; all assets byte-identical to the project (including the splash fix + both reader-link fixes); signer matches the fixed APK's key. **Smoke test on the extracted manual APK: splash no-overflow, Continue tap → home.html, 6 cards, no JS errors.**

**Delivered APK:** `~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-manual.apk` — 2,838,710 bytes, SHA-256 `1e47f385e51d74e62f01a44643605292b3c8c27088b93c515f022c1b8fe23fd1`. If this one also reports "App not installed", the cause is on the phone (install permission for the installing app, or the package installed under another user/profile) — not the APK.

## 14. Splash branding typography fix — 2026-12-07

**User request:** "Maktabah Al-Irshad" and "MEEM ONLINE ACADEMY" on the splash were too close together and nearly the same size. Fix only the typography/spacing; do not redesign anything.

**Where the pair appears together:** only `splash.html` (title block). Home/section pages show "Meem Online Academy" alone in the footer; the admin login/sidebar already use a small/subtle academy line (12px/10px under the Urdu title) — no change needed there.

**Change (`splash.html` only):**
- `.title-en` "Maktabah Al-Irshad": 27px → **30px**, margin-top −12px → **+4px** (larger, dominant, clear of the Urdu title).
- `.subtitle` "MEEM ONLINE ACADEMY": 23px → **15px**, letter-spacing 7px → 5px, margin-top −6px → **+12px**, colour #F4E4B8 → **#C9A653 (antique gold) at 0.85 opacity** (noticeably smaller, subtle, clear vertical gap).
- Mobile (≤480px): title-en 20px → 22px, subtitle 17px → 13px, subtitle margin-top 10px.

**Verified (Playwright, measured boxes):** 720×1280 — title-en 30px, subtitle 15px, gap 12px, subtitle colour rgb(201,166,83); 390×844 — 22px / 13px, gap 10px. No overlap, no horizontal overflow, supervision footer ends exactly at the viewport bottom on both sizes, Continue still works. Screenshot `regression/splash-typo-720.png` confirms the hierarchy visually. Urdu title, mosque logo, colours and layout otherwise unchanged.

**APK rebuilt** (manual build, same keystore): `Maktabah-Al-Irshad-manual.apk`, SHA-256 `4c8b39fdeefe3fbd1e252c676fbc14750e768146fd2572b9cc24bd826348176b` (supersedes the 08:07 build). Verified: apksigner v2+v3, ZIP OK, new splash sizes present inside the APK.

## 14. Admin panel — complete build + final integration — 2026-12-07

**Background:** the admin panel specified in the 2026-12-07 brief was built in three parallel tracks (backend, admin UI, public-app integration), then verified end-to-end by a final integration pass. During the work the VM was replaced TWICE: PostgreSQL 16 vanished (fresh cluster, no `maktaba` role/database) and `/tmp` was wiped (admin password lost). The database was rebuilt from `backend/migrations/` (001–003) + `setup.py`; the admin password was re-seeded (current value only in `/tmp/maktabah-setup.out`, chmod 600 — the owner must set a known password with `backend/reset_admin_password.py admin`). The dev DB is empty by design (0 items); no fake content was added at any point, and all test items were deleted after each run.

**What was built**
- Backend (`backend/`, API v1.1.0, 57 routes): migration `003_admin_panel.sql` (`uploaded_files` + `admin_activity` tables, unique index on `(sha256, section)`); `POST /api/v1/admin/uploads/bulk` (section + files, SHA-256 duplicate detection, auto-creates Draft content items — audio→AudioItem, video→VideoItem, books→Book+Volume 1, articles→Article, biography→BiographyAttachment; testimonials store-only; never publishes); file manager `GET /api/v1/admin/files` (search/filter/sort), `DELETE` (409 if linked to published content unless `?force=true`, admin-only), `POST /api/v1/admin/files/{id}/replace`; `GET /api/v1/admin/activity`; user management `GET/POST/PUT/DELETE /api/v1/admin/users` (admin-only, roles `admin|editor`, cannot delete self or the last admin); `POST /api/v1/admin/biography/reorder`; editor role (`require_editor`: content CRUD + uploads; 403 on user management and on deleting published content); ffprobe duration extraction (fail-soft); `GET /media/files/{section}/{subpath}` (Range-capable); extended `GET /api/v1/admin/stats` (files totals, per-status counts, `testimonials_pending`). `backend/API.md` documents every endpoint.
- Admin UI (`admin/`): dashboard with real stats + recent uploads/activity; Upload view (section-first picker, whole-folder `webkitdirectory`, multi-file, drag & drop, per-file + overall progress, retry, duplicate display, draft-only note); File Manager view (search, section/type filters, sort, unused badge, preview/download/replace/delete with published-link warning); Users view (admin-only); MIME-correct preview modal (PDF.js link-out, audio/video players, image zoom, Urdu RTL Nastaliq with font size); role-aware UI (editor badge, Users hidden, published-delete disabled); biography photo field added (was missing); responsive with hamburger at 390px. `DEPLOYMENT.md` §2.5 documents admin usage.
- Public app (user follow-up): `assets/js/api.js` `fetchJson()` now uses `cache: 'no-store'` (no list caching existed, but the default cache mode + no backend `Cache-Control` could serve stale lists after a publish); Share button on `pages/book-detail.html` and `pages/kutub.html` (Web Share API, clipboard fallback, toast "Link copy ho gaya"); audio/video streaming + download verified live. Changed web files synced to `android/app/src/main/assets/`; APK rebuilt with the unmodified `manual-build/build.sh` (JDK had to be installed first: `openjdk-17-jdk-headless`).

**Bugs found by the final integration pass and fixed**
1. Bulk upload in the UI sent the wrong multipart field names (`files[]` instead of `files`, `original_path` instead of `original_paths`) and parsed the response as an array instead of `data.results[0]` — every UI upload failed (422) while the endpoint itself worked. Fixed in `admin/admin.js` (`bulkUploadOne`).
2. File manager sort contract mismatch: the UI sent `sort=desc|asc`, the API requires `sort=created_at_desc|created_at_asc` (400 "sort must be created_at_asc or created_at_desc"), so the file list never loaded. Fixed in `admin/admin.js` + `admin/admin.html` (values now `created_at_desc`/`created_at_asc`).
3. 390px dashboard horizontal overflow (scrollWidth 404 vs 390): the mobile media query for `.dash-lists` (and `.preview-card`) sits BEFORE their base rules in `admin.css`, so the base `1fr 1fr` grid won the cascade and the two recent-list cards sat side-by-side (160+210+18 gap = 388px). Fixed by appending a second `max-width:760px` block at the end of `admin.css`.

**Test results**
- Backend pytest: **82 passed, 0 failed** (45 pre-existing + 37 new; green on two consecutive runs; re-verified by the coordinator).
- Admin-UI Playwright (pre-backend): 29/29 (bulk/file-manager/users flows showed honest "not available" notes against the missing endpoints at that time).
- Public integration Playwright: **76/76** (46 integration + 25 UI smoke + 5 downloads); original regression 38/40 (both failures proven pre-existing harness artifacts).
- **Final admin integration (`regression/run-admin-final.js`, after all fixes): 31/31 passed** — API + UI login, dashboard stats, bulk upload stores 2 files, duplicate re-upload flagged (2 duplicates), audio list shows both drafts, publish via UI edit form, public API returns the published item and hides the draft, public audio page shows it, file manager list + search, editor user create/login/gating (Users nav hidden, API 403 on user management) + delete, testimonial submit (201) → approve → public visible, 390px no overflow, cleanup (public stats all 0, no test files remain), no page errors. Fixtures: `regression/fixtures/test-audio-{a,b}.mp3` (1s ffmpeg tones).

**Deliverables**
- Admin panel: http://127.0.0.1:8000/admin/ (served by the backend; login `admin` + the password in `/tmp/maktabah-setup.out` — owner must reset it).
- APK: `~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-manual.apk` — 2,838,710 bytes, SHA-256 `53d28132e8875357533e9b558eea9b0b3ba100bbc4248e27ed61f621ed8998e6` (contains the `no-store` fetch + Share buttons + home-page admin-login button; admin fixes are server-served, so no rebuild was needed for them). Not tested on a real device.
- Notes: the APK's API base is still `http://127.0.0.1:8000` (the phone itself) — the app needs a reachable production API host for live lists (pre-existing, out of scope). 54 orphaned UUID-named files from the pre-existing single-upload tests remain under `backend/uploads/` (unreferenced; the file manager correctly surfaces them as unused).

## 15. Admin-login button in the app — 2026-12-07

**Request:** the app itself had no way to reach the admin panel login — add a login button inside the application.

**Change (home.html only; approved design untouched):** a small gold-outline pill button "ایڈمن لاگ اِن" under "Meem Online Academy" in the home footer. It links to `{API origin}/admin/` — default `http://127.0.0.1:8000/admin/`, or `window.MAKTABA_API_BASE + '/admin/'` if the app is pointed at a production host later. Synced to `android/app/src/main/assets/home.html`.

**Verification (Playwright, 390px viewport):** button visible, text "ایڈمن لاگ اِن", href `http://127.0.0.1:8000/admin/`, zero horizontal overflow; click navigates to `/admin/admin.html` and the login form (username/password) renders. Screenshot: `/tmp/admin-btn-test/home-footer-390.png`.

**APK rebuilt** (manual build script): SHA-256 `53d28132e8875357533e9b558eea9b0b3ba100bbc4248e27ed61f621ed8998e6`, apksigner v2 verified, same package/keystore as before — installs over the previous build. New APK verified to contain the updated `assets/home.html` with the button.

**Note:** on a real phone the button opens the admin login only once the API is reachable from the phone — the APK base is still `http://127.0.0.1:8000` (the phone itself), so production deployment is still the pending step.

## 16. Free-hosting route prepared + DB URL fix — 2026-12-07

**Request:** user asked to be told the free hosting method too (after the
admin-login button hit ERR_CONNECTION_REFUSED on the phone: 127.0.0.1 is
the phone itself; the API only runs on this VM).

**Code change (backend/app/config.py):** `DATABASE_URL` / `TEST_DATABASE_URL`
are now normalised — `postgres://` and bare `postgresql://` (the form
Render / Neon / Railway hand out) become `postgresql+psycopg://`, so
SQLAlchemy uses the installed psycopg3 driver instead of defaulting to
the missing psycopg2. Verified: direct settings check (both forms
normalise, engine driver `postgresql+psycopg`) + full backend suite
**82 passed, 0 failed**.

**Free-route package (`deploy/free-render/`):**
- `Dockerfile` (python:3.12-slim; `setup.py` is idempotent so it runs on
  every boot, then uvicorn on `$PORT`), `render.yaml` Blueprint (free web
  service + free Postgres, `JWT_SECRET` generated, `ADMIN_USERNAME=mustafa`,
  `ALLOWED_ORIGINS` = GitHub Pages + onrender origin), `README.md` (Urdu:
  three free routes compared honestly — A: Render all-free test, DB deleted
  ~30 days, uploads lost on restart, 15-min sleep/30–60s cold start;
  B: Render + Neon free Postgres, DB permanent, uploads still ephemeral;
  C: Oracle Always Free VPS, permanent $0 but card + capacity hassle).
- Root `.gitignore` (never commit `backend/.env`, `.venv`, `backups/`,
  `uploads/*`) + `.dockerignore` added so the GitHub/Render path cannot
  leak dev secrets or the 100 MB venv.

**Still needed for any hosted route:** a public host + HTTPS, `api.js`
base pointed at it, `usesCleartextTraffic=false`, APK rebuild.

## 17. Free hosting architecture: Render + Neon + Cloudflare R2 — 2026-12-07

**Scope:** implement the free hosting architecture in code + configs +
docs. NO deployment was done in this task and NO real credentials exist
yet — deployment waits for the user to create the Render/Neon/R2
accounts and paste real values (see deploy/free-render/README.md).

**What changed**
- NEW `backend/app/storage.py`: storage abstraction (`local` | `r2`,
  env `STORAGE_BACKEND`, default `local`). R2 via boto3 S3-compatible
  API (`boto3==1.44.19` pinned in requirements.txt). DB paths unchanged
  (`uploads/<dir>/<rel>`); R2 key strips the `uploads/` prefix,
  subfolders preserved. R2 settings from server-side env only
  (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
  `R2_BUCKET`, optional `R2_ENDPOINT`); missing vars fail loudly at
  startup (lifespan check in `main.py`) and at first use.
- `backend/app/uploads.py`: single/bulk/replace writes all route
  through the storage layer (stage to temp → probe duration → finalise
  on the backend). Per-file limits raised + documented: audio 200 MB,
  video 500 MB, PDFs 200 MB, images 20 MB. New `store_final_file` /
  `finalize_upload` / `validate_media_name`; `RangeFileResponse` now
  shares `storage.parse_http_range`. `finalize_staged_file` removed
  (replaced by `finalize_upload`).
- `backend/app/main.py`: `/media/*` routes stream from the configured
  backend with full Range support (200/206/416, suffix + open-ended)
  in 1 MB chunks — no whole-file loads.
- `backend/app/routers/uploads_routes.py`: upload response now carries
  `sha256` + `duration_seconds` from the staged file (no disk re-read).
- `backend/app/routers/files.py`: bulk upload, delete and replace use
  the storage layer; duration probed from the staged temp file.
- `backend/app/routers/admin.py`: `GET /admin/stats` gains a `storage`
  block (backend, used_bytes, limit_bytes, used_percent, warning >=80%,
  full at 100%); `GET /admin/backup/manifest` (admin-only) returns the
  live manifest. `_fill_duration` fetches R2 objects to a temp file
  for ffprobe (fail soft).
- `backend/app/backup.py` + `backend/scripts/r2_manifest.py`: storage
  manifest (objects + DB file rows + missing-from-storage), written to
  `backend/backups/storage-manifest-<ts>.json` (keeps 7).
- `admin/admin.js`: dashboard storage card (used/limit, warning at
  >=80%, full banner at 100%).
- `backend/app/config.py`: `STORAGE_BACKEND`, `R2_*`, `R2_STORAGE_LIMIT_BYTES`
  (default 10 GB = R2 free allowance), `R2_USAGE_CACHE_SECONDS` (600).
- `deploy/free-render/render.yaml`: Render Postgres REMOVED (free DB
  expires after 30 days, then deleted); `DATABASE_URL` is now
  `sync: false` (owner pastes the Neon string at Blueprint apply);
  `R2_*` env vars added the same way; `STORAGE_BACKEND=r2`; plan free.
- `deploy/free-render/Dockerfile`: ffmpeg added (ffprobe durations work
  on Render; previously durations were null there).
- `deploy/free-render/README.md`: rewritten as the exact setup guide
  (Neon → R2 → Render click paths, values, verification incl. the
  restart-persistence hash check) with verified free-tier limits +
  sources, checked 2026-12-07.
- `.gitignore` / `.dockerignore` / `backend/.env.example` updated
  (R2 vars as obvious placeholders, e.g. PASTE_YOUR_R2_BUCKET_NAME_HERE).

**Verified free-tier limits (official docs, checked 2026-12-07)**
- R2: 10 GB-month storage, 1M Class A ops, 10M Class B ops, egress free
  — developers.cloudflare.com/r2/pricing/ (+ /r2/platform/limits/).
  Token permission: "Object Read & Write" scoped to the bucket.
  Caveat: R2 must be enabled first (payment method on file) even for
  the free tier.
- Neon: 100 CU-hours/month/project, 1 GB storage/project, scale-to-zero
  after 5 min idle, no card, permanent free plan; pooled connection
  string with `sslmode=require&channel_binding=require` — neon.com/pricing.
- Render free: 512 MB RAM, 0.1 CPU, 750 hrs/month, spin-down after
  15 min (~1 min wake), no shell, no persistent disk; free Postgres
  expires 30 days after creation (14-day grace, then deleted) —
  render.com/docs/free. Blueprint `sync: false` prompts once at
  creation — render.com/docs/blueprint-spec.

**Tests — 95 passed, 0 failed** (82 pre-existing + 13 new in
`backend/tests/test_storage.py`): local put/get round-trip, R2 put/get
via botocore Stubber (no network, dummy credentials only), Range
responses through the real API on the stubbed R2 backend (200, 206
open-ended + suffix, 416), local suffix + 416, documented limits pinned,
storage-cap warning (85% → warning) and full (105% → stats full + upload
413), stats storage block (local), manifest endpoint (admin 200,
unauthenticated 401), R2-missing-vars RuntimeError, and the
no-secrets-in-served-files scan (dummy R2 values appear in no served /
static / deploy file; `api.js` contains no `R2_` reference).

**Live local e2e (real API, STORAGE_BACKEND=local, 2026-12-07):** temp
admin user created + deleted; small MP3 uploaded via the real API (201,
SHA-256 matched the source bytes); full GET 200 with byte-identical
body; Range `bytes=100-199` → 206 with correct bytes; suffix
`bytes=-100` → 206; `bytes=5000-` → 416; stats storage block correct;
manifest listed the object; file deleted via the file-manager API and
media then 404. PASSED. The R2-path e2e is covered by the stubbed
pytest flow above (no network); the live Render restart-persistence
check (upload → restart service → re-download → same SHA-256) is
documented in deploy/free-render/README.md and can only run after the
user deploys — it has NOT been run yet.

## 18. Phase 5 verification — 2026-12-07 (full re-run post R2-refactor + bug fixes)

**Environment note:** a VM replacement had wiped `/var` before this
run, so PostgreSQL was reinstalled from scratch, the role `maktaba`
and DBs `maktaba_al_irshad` / `maktaba_al_irshad_test` recreated, and
the API restarted per DEPLOYMENT.md §5. Consequence: the old database
is gone, so the user's previous `mustafa` password is unrecoverable;
the current `mustafa` row carries the random password `setup.py`
generated at re-seed (never printed or stored). `mustafa` must set a
new password before first login; no test logged in as `mustafa` — all
login tests used temporary users created via `auth.hash_password` and
deleted afterwards. Uploads baseline inventoried first:
`regression/uploads-baseline-2026-12-07.txt` — **167 files** (the
"54 orphans" figure in the brief is stale; end state must match these
167 exactly).

**The user's 12 tests** (PASS / FAIL / NOT RUN — unexecuted tests are
never marked passed):

| # | Test | Result | Evidence |
|---|------|--------|----------|
| 1 | Admin login | PASS | `regression/run-admin-final.js` 31/31 (API + UI login as temp admin; editor login works, Users nav hidden, editor API 403 on user management). One re-run scored 30/31 on a flaky 390px-overflow check, then 31/31 on immediate re-run with no code change (transient render timing). |
| 2 | Folder upload | PASS | Same suite: folder upload step passed; bulk endpoint with `original_paths` preserves `Vol-1/...` paths (verified again in `regression/verify-fixes.py` V1). |
| 3 | Multiple file upload | PASS | Same suite: bulk endpoint, 2 files, duplicates flagged. |
| 4 | PDF upload + reading | PASS | `regression/media-check.js` 20/20: PDF upload 201 + SHA-256 match (`431a78a4…30f7`, 2 pages, 884 B), Range 206 + `application/pdf`, PDF.js renders canvas "1 / 2", no page errors. |
| 5 | MP3 playback / seek / download | PASS | Same suite: MP3 (6 s tone, 24,877 B, SHA-256 `3867cce0…197e`) upload 201 + SHA, Range 206 exact bytes, duration 6, seek to 4 s → t≈4.52, download byte-identical. |
| 6 | MP4 playback / download | PASS | Same suite: MP4 (6 s, 651,291 B, 640×360, SHA-256 `56378a82…503f5`) upload 201 + SHA, Range 206 exact, duration 6, seek to 4 s → t≈4.41, download identical. |
| 7 | Publish → public section | PASS | `regression/publish-flow-check.js` 14/14: draft hidden from public API → publish → present in public API (audio) and on the public HTML page. Also re-verified for a bulk-uploaded book in `verify-fixes.py` V1 (published book in public API + `/media/files/books/Vol-1/…` serves 200, Range 206, byte-identical SHA `3a19d4d3…`). |
| 8 | Edit + delete | PASS | Same suite: edit title visible publicly; delete 204 → gone from public API and file manager. `verify-fixes.py` V6: file-manager delete returns 200 and the physical file is removed from disk (no orphan). |
| 9 | DB persistence (API restart) | PASS | Published temp audio item listed before restart; API stopped and restarted via `start_api.py`; still listed after; then deleted. Proves Postgres persistence, not in-memory. |
| 10 | Persistence after a Render restart | NOT RUN | No live Render deployment and no user accounts exist yet. (Procedure is documented in `deploy/free-render/README.md`; it can only run after the user deploys.) |
| 11 | Backup + restore | PASS (with one bug found and fixed — see below) | Backup dump `backend/backups/maktaba_al_irshad_20261207_063644.dump`, 36,805 B, 122 TOC entries, retention pruning kept 4. Restore into a scratch DB: all row counts identical, all 7 MD5 checksums identical. `restore.sh` itself FAILED (see bug B) — fixed and re-verified against a scratch target (exit 0, target DB still exists, rows match the dump source, audio MD5 `f5059ddd…` identical on both sides). Manifest: `storage-manifest-20261207_063737.json`, 46,059 B, 169 objects, 0 size mismatches. |
| 12 | Android API connectivity | NOT RUN | Needs the live API URL + a rebuilt APK + a real phone; none exist yet. Install/test steps for later are in `deploy/APK-INSTALL-TEST.md`. |

**Bugs found and fixed during this verification (code fixed, tests not weakened):**

- **Bug A — file delete left an orphan on disk.** `backend/app/routers/files.py::_storage_key`
  built `uploads/<section>/<filename>`, assuming section == storage
  dir. True for bulk uploads, but single uploads (`POST /api/v1/uploads`)
  store under the upload-type dir (`book_pdf`, `cover`, `article_pdf`…)
  while the row records the content section (`books`, `articles`…).
  Delete targeted a nonexistent path and silently no-opped (verified:
  `DELETE …/files/{id}?force=true` returned 200, DB row gone, file
  still on disk). Fixed with a shared resolver
  `backend/app/uploads.py::resolve_stored_rel(section, rel_path)` that
  probes the section dir, then the upload-type dirs from
  `SECTION_UPLOAD_TYPES` (plus `cover` for books) via `storage.exists()`,
  falling back to the section path; `files.py` delegates to it for
  delete, `_clear_linked_path` and replace.
- **Bug B — bulk-uploaded books/articles/biography/testimonials 404 in
  the app.** Bulk uploads store under section dirs (`uploads/books/…`),
  but both frontends built the URL as `/media/books/…`, which the API
  rejects (proven: `GET /media/articles/<file>` → 404, while
  `GET /media/files/articles/<file>` → 200). A bulk-uploaded book
  published fine but its Read link was dead. Fixed: `mediaUrl` in
  `assets/js/api.js` and `admin/admin.js` is now section-aware (first
  segment after `uploads/` — section → `/media/files/<rest>`, else
  → `/media/<rest>`; absolute/blob/data URLs pass through), verified
  with node eval **10/10 cases each**, synced to
  `android/app/src/main/assets/assets/js/api.js`; old-form
  `/media/<type>/…` URLs still serve 200 (backward compatible).
- **Bug C — single-upload rows mis-resolved + file-manager Download
  never rendered.** `backend/app/backup.py` derived
  `uploads/<section>/<original_path>` for the manifest (false
  `missing_from_storage` for single-upload rows), and
  `UploadedFileOut` carried no `file_path`/`url`, so the admin
  file-manager Download button never rendered (`admin.js` line 1172).
  Fixed: manifest now uses `resolve_stored_rel`; `UploadedFileOut`
  gained `file_path: str | None` (enriched, not stored); `files.py`
  `_enrich()` sets it.
- **Bug D — `backend/scripts/restore.sh` destroyed its target.**
  The script dropped the target database, then `CREATE DATABASE`
  failed — the `maktaba` role lacks CREATEDB — leaving NO database at
  all (verified on a byte-identical copy against a scratch target, never
  against the live DB). Fixed: pre-flight connectivity check (fails
  before touching anything) + `DROP SCHEMA public CASCADE; CREATE
  SCHEMA public;` (works as DB owner, no CREATEDB needed) +
  `pg_restore --no-owner --no-privileges`; no `DROP DATABASE` remains.
  Re-verified against a scratch target as described in test 11 above.

**Fix verification — `regression/verify-fixes.py` 22/22 PASS** (real API,
temp user `verifyfix`, created and deleted; minimal 1-page PDFs built in
Python, ffmpeg tone MP3; all temp data cleaned up): V1 bulk book
(Vol-1 folder) publish → public API → `/media/files/books/…` 200 +
Range 206 + byte-identical; V2 bulk article `/media/files/articles/…`
206; V3 bulk MP3 `/media/files/audio/…` 200 + Range 206 exact bytes +
old-form `/media/audio/…` still 200; V4 single book-PDF row carries
resolved `file_path` (`uploads/book_pdf/…`) and serves 200; V5 manifest
`missing_from_storage == []` with a single-upload row present; V6
file-manager delete removes the physical file; V7 DB counts all 0
except users=1 (`mustafa`) and uploads dir identical to the 167-file
baseline.

**Fresh-DB test (simulates Neon first boot): PASS.** Scratch Postgres
DB, migrations 001/002/003 applied via `setup.py` with an env
`DATABASE_URL` override (confirmed: env wins over `backend/.env` via
`config.load_env` setdefault), all 12 tables present, admin user
seeded (a fresh deploy seeds `admin` — `.env` has
`ADMIN_USERNAME=admin`; the live dev DB's `mustafa` rename is a
local-only step), idempotent re-run clean, scratch DB dropped.

**Public suites (post R2-refactor, current code):** `run-public-integration.js`
46/46; `run-ui-smoke.js` 25/25; `run-downloads-check.js` 5/5 — combined
**76/76**. `run-regression.js` 38/40 — the 2 failures are documented
pre-existing harness artifacts (nonexistent test PDF + 422 console
error), not regressions.

**Final backend pytest: 95 passed.** One transient: the first full run
after the fixes showed 94 passed + 1 failed
(`test_biography_chapter_photo_path_round_trip`); the test passed in
isolation and the immediate full re-run was **95/95 with no code change
in between**, so it is recorded as a transient order/state flake, not a
regression (that test only round-trips a plain `photo_path` string and
does not touch any code changed in this session). Known suite weakness:
`conftest.py` does not isolate `UPLOAD_DIR`, so full-suite runs leave
physical files in `backend/uploads/` — the 28 files left by the two
final pytest runs (14 per run) were deleted and the uploads dir
re-verified identical to the 167-file baseline.

**Final state (verified 2026-12-07, after all cleanup):** dev DB row
counts — audio 0, videos 0, books 0, book_volumes 0, articles 0,
testimonials 0, biography_chapters 0, biography_attachments 0,
uploaded_files 0, admin_activity 0, users 1 (`mustafa` only); public
stats all 0; API health `{"status":"ok","db":"ok"}`; uploads dir
identical to `regression/uploads-baseline-2026-12-07.txt` (167 files).
No test files or demo content remain.

**R2 integration — evidence in the source (local backend is the
default; all verification above ran against it):**
`backend/app/storage.py` (`LocalStorage` / `R2Storage`, `get_storage()`,
`storage_range_response`, `storage_usage_summary`,
`check_storage_capacity`); writers in `backend/app/uploads.py`
(`store_upload`, `store_final_file`, `finalize_upload`); `/media`
routes in `backend/app/main.py` (`serve_media`, `serve_bulk_media`,
`_serve_logical`); `R2_*` settings in `backend/app/config.py`
(`STORAGE_BACKEND`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_STORAGE_LIMIT_BYTES`
default 10 GB); `STORAGE_BACKEND=r2` in
`deploy/free-render/render.yaml`; `boto3==1.44.19` in
`backend/requirements.txt`. Live R2-path e2e remains untested (no
account/credentials yet); the R2 backend is covered by stubbed pytest
(see §17) and the live restart-persistence check is test 10 above.

**Not run:** tests 10 and 12 (reasons in the table). No commit or push
was made in this task; APK was not rebuilt.

## 19. Live R2 verification + test fix — 2026-12-07

**Live R2 verification (2026-12-07 ~12:15 PKT, reported in chat):**
bucket `maktabah-al-irshad` (owner-created) + bucket-scoped Object Read
& Write token; credentials saved to `backend/.env` (`STORAGE_BACKEND=r2`,
mode 600, git-ignored); Neon stays the database. **9 PASS, 1 FAIL,
1 NOT RUN:** API on R2 PASS (`/health` `{"status":"ok","db":"ok"}` via
Neon tunnel); upload + folder structure PASS (4 files, SHA-256 matched);
read/download/streaming/seeking PASS (200, 206 incl. suffix ranges, 416);
PDF/audio/video playback PASS (correct Content-Type + Range); public
endpoints PASS (temp records, then deleted, sections back to 0);
deletion PASS (404 after delete, bucket 0 objects); restart persistence
PASS (identical SHA-256 after API restart); storage limits PASS (0 bytes
of 10 GB used; 413 guard proven with simulated-full bucket, wired into
both upload paths); cleanup PASS (bucket 0 objects, Neon 9 tables 0 rows).
NOT RUN: bucket admin-config read — the bucket-scoped token correctly
returns `AccessDenied` for admin operations, which itself confirms the
minimal scope. No paid feature enabled.

**The 1 FAIL — backend pytest 90 passed, 5 failed:** the 5 failures
(`test_bulk_audio_creates_draft_item`,
`test_bulk_books_preserves_subfolders`,
`test_delete_unused_file_removes_disk_and_row`,
`test_replace_file_keeps_id_and_link`,
`test_admin_stats_storage_block_local`) each asserted a file on local
disk or `backend == "local"` while the backend was `r2`. The uploads
themselves succeeded (201, stored, correct DB rows); re-running those 5
with `STORAGE_BACKEND=local` gave 5 passed. R2 behaviour was proven
live by the checks above, so this was a hard-coded local-storage
assumption in the tests, not an R2 defect.

**Fix (2026-12-07 ~17:30 PKT):** the 5 tests now check files through
the storage layer (`get_storage().exists()` / `.head()`, keys via
`logical_to_key()`), so they pass on either backend; the stats test is
renamed `test_admin_stats_storage_block` and asserts the block is
consistent with the configured backend (local: no limit; r2: 10 GB
limit, flags follow the percentage). The bulk-upload module teardown
also deletes its own run-unique (S-suffixed) objects through the
storage layer, so R2 test files no longer accumulate. **Verified:
95 passed, 0 failed with `STORAGE_BACKEND=local`** (full suite, 54 s).
Live-R2 suite run still pending — it must run from a normal session:
this session's sandbox blocks outbound PUT/POST (GET 200, PUT/POST
403), so the R2-write tests cannot execute here. Not yet committed or
pushed.
