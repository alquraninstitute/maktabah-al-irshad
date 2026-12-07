# Maktabah Al-Irshad — APK Install & Test Guide (for the owner)

Simple steps, no developer knowledge needed. Do this **after** the live
server (Render + Neon + R2) is running and you have received the new APK.
If the live server is not running yet, the app will show a connection
error when you tap Admin Login — **that is expected, not a bug**.

## Install the APK on your Android phone

1. **Download the APK** on your phone (from the chat link I send you).
2. **Tap the downloaded file.** Your phone may ask: *"Allow install from
   this browser?"* — tap **Allow** (or turn on "Install unknown apps"
   for your browser when asked).
3. If **Play Protect** shows a warning, tap **Install anyway**.
4. The app installs **over the previous version** — you do **not** need
   to uninstall the old app first (the signing key is unchanged).
5. Tap **Open**, or find **Maktabah Al-Irshad** in your apps.

## Test the app (takes about 5 minutes)

1. **Splash screen** — the gold mosque screen appears. Tap **Continue**.
2. **Home screen** — you should see the title مکتبۃ الارشاد and **six
   cards** in this order: سوانح حیات، آڈیو بیانات، ویڈیو بیانات، کتب،
   مضامین، تاثرات. Scroll down and check the **"ایڈمن لاگ اِن"** button
   at the bottom, under "Meem Online Academy".
3. **Open each section** — tap every card once. Each section should open
   and show its content (or an honest "nothing yet" message if that
   section is still empty).
4. **Admin Login** — go back home, tap **"ایڈمن لاگ اِن"**. After
   deployment it must open the **live login page** (username + password).
   Log in with your admin username and password.
   - **Before deployment** you will see "Web page not available" instead.
     That is normal — the server is not live yet.
5. **Audio** — open آڈیو بیانات, play a bayan. Check: it plays, you can
   move the seek bar to the middle and it keeps playing from there, and
   the download button saves the file.
6. **Video** — open ویڈیو بیانات, play a video and check it plays.
7. **Books** — open کتب, open a book, check Read works and Download
   saves the PDF. The Share button should copy the book link.
8. **Published content** — anything you publish from the Admin Panel
   must appear in the matching section of the app **immediately** (open
   the section again — no reinstall needed). If it does not appear, tell
   me which section and which title.

## If something does not work

- **"Web page not available" on Admin Login:** the live server is not
  running yet, or your internet is off. Check your internet first.
- **A section shows nothing:** the section may simply be empty — add
  content from the Admin Panel first.
- **First opening is slow:** the free server sleeps when nobody uses it;
  the first open can take up to a minute. Wait, then try again.
- **App will not install ("App not installed"):** tell me — do not
  uninstall anything first.

## What you do NOT need

- No computer, no Android Studio, no cable.
- No uninstall before installing a new version.
- Never share your admin password with anyone, and never type it
  anywhere except the Admin Login page.
