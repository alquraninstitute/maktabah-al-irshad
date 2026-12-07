# Maktabah Al-Irshad — Android app (WebView wrapper)

Bare WebView shell around the approved HTML app. No redesign, no new
screens: it loads the bundled pages from `app/src/main/assets/`,
starting at `splash.html` → `home.html`.

- Package: `com.meemacademy.maktabah`
- Version: 1.0.0 (versionCode 1)
- minSdk 24 (Android 7.0) · targetSdk 34 · compileSdk 34
- Language: Kotlin, no AndroidX dependency (plain `Activity` + `WebView`)
- Launcher icon: charcoal `#171717` + antique gold `#C9A653` crescent /
  dome / minarets / open-book mark (generated, `res/mipmap-*`)

## What is bundled

`app/src/main/assets/` is a copy of the user-facing HTML:

- `splash.html`, `home.html`, `search.html`, `downloads.html`
- `pages/` (all 9 section/detail/reader pages)
- `assets/` (api.js, downloads-store.js, vendored PDF.js)
- `smoke-bg.png`, `NotoNastaliqUrdu.ttf`

NOT bundled: `admin/` (the admin panel is served by the backend at
`/admin/` — it needs the live API and is not part of the user app) and
`backend/` (server code is never shipped in the APK).

## Open in Android Studio

1. Android Studio **Ladybug (2024.2) or newer** (AGP 8.5.2, Gradle 8.7,
   JDK 17 — all three are fixed by the wrapper + `gradle.properties`).
2. SDK: API 34 platform + build-tools 34.0.0 (or newer) installed via
   SDK Manager. Set `ANDROID_HOME` (or `ANDROID_SDK_ROOT`) to the SDK
   dir, e.g. `~/Android/Sdk`.
3. Open the `android/` folder (not the project root) as the project.
4. Let Gradle sync, then **Run ▶** (or Build → Build App Bundle(s) /
   APK(s) → Build APK(s)).

## Build from the command line

```bash
export ANDROID_HOME=~/Android/Sdk
export ANDROID_SDK_ROOT=~/Android/Sdk
cd android
./gradlew assembleDebug        # → app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleRelease      # release APK (unsigned; sign it before distribution)
./gradlew bundleRelease        # AAB for Play Store (sign before upload)
```

The Gradle wrapper (`gradlew`) downloads Gradle 8.7 on first run if it
is not already cached. No PWABuilder is involved.

## Verify the APK

```bash
ls -la app/build/outputs/apk/debug/app-debug.apk
apksigner verify --verbose app/build/outputs/apk/debug/app-debug.apk
aapt dump badging app/build/outputs/apk/debug/app-debug.apk | grep -E "package:|application-label"
```

## IMPORTANT — the API address (read before testing on a phone)

The bundled pages fetch content from `window.MAKTABA_API_BASE`
(`assets/js/api.js`, default `http://127.0.0.1:8000`). On a real
phone `127.0.0.1` is the phone itself, so every list will show its
honest empty state until the base is pointed at a reachable API:

- **Android emulator:** `http://10.0.2.2:8000` (emulator → host loopback)
- **Production:** the hosted API origin over HTTPS, e.g.
  `https://api.example.com` — then also set
  `android:usesCleartextTraffic="false"` in `AndroidManifest.xml`.

Change the one default line in `assets/js/api.js` (in `app/src/main/assets/`
and in the project root) at deploy time. Until then the app opens and
navigates correctly but shows no content — that is expected, not a bug.

## Permissions

- `INTERNET` — API + media.
- `WRITE_EXTERNAL_STORAGE` (≤ API 28) / `READ_MEDIA_AUDIO|VIDEO` —
  downloads via `DownloadManager` (audio/video/PDF).
- `usesCleartextTraffic=true` — needed only while the API is plain HTTP
  (dev/emulator). Remove it for the HTTPS production build.
