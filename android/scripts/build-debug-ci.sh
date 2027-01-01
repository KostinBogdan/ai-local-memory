#!/usr/bin/env bash
# No network, Gradle, or SDK download/acceptance here. Requires SDK tools preinstalled and licensed by the host.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[[ -n "$SDK" ]] || { echo "Android SDK is not configured" >&2; exit 1; }
BT="$SDK/build-tools/35.0.0"
ANDROID="$SDK/platforms/android-35/android.jar"
for p in "$BT/aapt2" "$BT/d8" "$BT/zipalign" "$BT/apksigner" "$ANDROID"; do
  [[ -e "$p" ]] || { echo "Required preinstalled SDK component missing: $p" >&2; exit 1; }
done
for c in javac java jar keytool zip sha256sum; do command -v "$c" >/dev/null || { echo "Missing tool: $c" >&2; exit 1; }; done
java -version
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
mkdir -p "$WORK/generated" "$WORK/classes" "$WORK/dex" "$ROOT/out"
# AGP namespace normally generates package; aapt2 receives a manifest copy with its equivalent package.
sed 's/<manifest xmlns:android=/<manifest package="com.iknow.kostcore" xmlns:android=/' "$ROOT/app/src/main/AndroidManifest.xml" > "$WORK/AndroidManifest.xml"
"$BT/aapt2" compile --dir "$ROOT/app/src/main/res" -o "$WORK/res.zip"
"$BT/aapt2" link -I "$ANDROID" --manifest "$WORK/AndroidManifest.xml" --java "$WORK/generated" --min-sdk-version 26 --target-sdk-version 35 --version-code 1 --version-name '0.1.0-alpha' -o "$WORK/base.apk" "$WORK/res.zip"
mapfile -t SOURCES < <(find "$ROOT/app/src/main/java" "$WORK/generated" -name '*.java' -print | sort)
# Java 8 bytecode against Android public API; D8 desugars lambdas for min SDK 26.
javac -encoding UTF-8 -source 8 -target 8 -bootclasspath "$ANDROID" -d "$WORK/classes" "${SOURCES[@]}"
jar cf "$WORK/classes.jar" -C "$WORK/classes" .
"$BT/d8" --min-api 26 --lib "$ANDROID" --output "$WORK/dex" "$WORK/classes.jar"
cp "$WORK/base.apk" "$WORK/unsigned.apk"
(cd "$WORK/dex" && zip -q "$WORK/unsigned.apk" classes*.dex)
"$BT/zipalign" -f -p 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"
# Ephemeral debug key created on this runner. Not a production key; not uploaded.
keytool -genkeypair -keystore "$WORK/debug.jks" -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Android Debug,O=Android,C=US' >/dev/null 2>&1
"$BT/apksigner" sign --ks "$WORK/debug.jks" --ks-key-alias androiddebugkey --ks-pass pass:android --key-pass pass:android --out "$ROOT/out/IKNOW-KOSTCORE-Android-0.1.0-alpha-debug.apk" "$WORK/aligned.apk"
APK="$ROOT/out/IKNOW-KOSTCORE-Android-0.1.0-alpha-debug.apk"
"$BT/apksigner" verify --verbose --print-certs "$APK" | tee "$ROOT/out/signature-check.txt"
"$BT/zipalign" -c -p 4 "$APK"
"$BT/aapt2" dump badging "$APK" | tee "$ROOT/out/badging.txt"
"$BT/aapt2" dump permissions "$APK" | tee "$ROOT/out/permissions.txt"
if grep -E 'uses-permission:' "$ROOT/out/permissions.txt"; then
  echo 'Unexpected app permissions; build rejected.' >&2; exit 1
fi
(cd "$ROOT/out" && sha256sum "$(basename "$APK")" > SHA256SUMS)
echo "Debug APK verified: $APK"
