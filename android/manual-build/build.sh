#!/bin/bash
# Manual APK build (no Gradle) — used because the Gradle daemon is broken on this VM.
# Produces a debug APK identical in content to the Gradle build:
#   MainActivity.kt (WebView shell) + res/ + assets/ (fixed splash + pages)
# Run from android/manual-build/. Output: Maktabah-Al-Irshad-manual.apk
set -e
PROJ="$HOME/workspace/maktabah-al-irshad/android"
WORK="$PROJ/manual-build/work"
SDK="$HOME/Android/Sdk"
BT="$SDK/build-tools/34.0.0"
ANDROID_JAR="$SDK/platforms/android-34/android.jar"
KOTLIN_VER="2.3.20"
KOTLINC_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-compiler-embeddable/$KOTLIN_VER" -name "kotlin-compiler-embeddable-$KOTLIN_VER.jar" | head -1)
STDLIB_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-stdlib/$KOTLIN_VER" -name "kotlin-stdlib-$KOTLIN_VER.jar" | head -1)
# compiler runtime deps (the embeddable jar alone is not self-contained)
REFLECT_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-reflect/$KOTLIN_VER" -name "kotlin-reflect-$KOTLIN_VER.jar" | head -1)
SCRIPT_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlin/kotlin-script-runtime/$KOTLIN_VER" -name "kotlin-script-runtime-$KOTLIN_VER.jar" | head -1)
ANNOT_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains/annotations" -name "annotations-23.0.0.jar" | head -1)
TROVE_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.intellij.deps/trove4j" -name "trove4j-*.jar" | head -1)
COROUTINES_JAR=$(find "$HOME/.gradle/caches/modules-2/files-2.1/org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm" -name "kotlinx-coroutines-core-jvm-1.9.0.jar" | head -1)
KOTLINC_CP="$KOTLINC_JAR:$STDLIB_JAR:$REFLECT_JAR:$SCRIPT_JAR:$ANNOT_JAR:$TROVE_JAR:$COROUTINES_JAR"
KEYSTORE="$HOME/.android/debug.keystore"

rm -rf "$WORK"; mkdir -p "$WORK/classes" "$WORK/dex"
echo "== kotlinc $KOTLIN_VER =="
java -cp "$KOTLINC_CP" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler \
  -cp "$ANDROID_JAR:$STDLIB_JAR" -jvm-target 17 -no-stdlib \
  -d "$WORK/classes" "$PROJ/app/src/main/java/com/meemacademy/maktabah/MainActivity.kt"

echo "== d8 =="
cd "$WORK/classes" && jar cf "$WORK/classes.jar" . && cd "$WORK"
"$BT/d8" --lib "$ANDROID_JAR" --release --output "$WORK/dex" \
  "$WORK/classes.jar" "$STDLIB_JAR"

echo "== aapt2 compile + link =="
"$BT/aapt2" compile --dir "$PROJ/app/src/main/res" -o "$WORK/res.zip"
# aapt2 requires a package attribute; the project manifest omits it (AGP uses
# namespace from build.gradle), so inject it into a temp copy (project file untouched).
sed 's|<manifest xmlns:android="http://schemas.android.com/apk/res/android">|<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.meemacademy.maktabah">|' \
  "$PROJ/app/src/main/AndroidManifest.xml" > "$WORK/AndroidManifest.xml"
"$BT/aapt2" link -o "$WORK/base.apk" \
  --manifest "$WORK/AndroidManifest.xml" \
  -I "$ANDROID_JAR" "$WORK/res.zip" \
  -A "$PROJ/app/src/main/assets" \
  --min-sdk-version 24 --target-sdk-version 34 \
  --version-code 1 --version-name 1.0.0 \
  --auto-add-overlay

echo "== add dex, align, sign =="
cd "$WORK/dex" && zip -q -j "$WORK/base.apk" classes*.dex && cd "$WORK"
"$BT/zipalign" -f 4 base.apk aligned.apk
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias androiddebugkey --out Maktabah-Al-Irshad-manual.apk aligned.apk

echo "== verify =="
"$BT/apksigner" verify --verbose Maktabah-Al-Irshad-manual.apk
"$BT/aapt2" dump badging Maktabah-Al-Irshad-manual.apk | grep -E "package:|sdkVersion|targetSdkVersion|application-label"
unzip -t -q Maktabah-Al-Irshad-manual.apk && echo "ZIP OK"
ls -la Maktabah-Al-Irshad-manual.apk
sha256sum Maktabah-Al-Irshad-manual.apk
unzip -p Maktabah-Al-Irshad-manual.apk assets/splash.html | grep -c 'href="home.html"'
cp Maktabah-Al-Irshad-manual.apk "$HOME/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-manual.apk"
echo "DELIVERABLE: ~/workspace/maktabah-al-irshad/Maktabah-Al-Irshad-manual.apk"
