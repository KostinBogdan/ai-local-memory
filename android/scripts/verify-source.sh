#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)"
trap 'rm -rf -- "$OUT"' EXIT
mapfile -t FILES < <(find "$ROOT/app/src/main/java" -name '*.java' -print | sort)
if command -v javac >/dev/null 2>&1; then COMPILER=(javac); else COMPILER=(java -m jdk.compiler/com.sun.tools.javac.Main); fi
"${COMPILER[@]}" -encoding UTF-8 -d "$OUT" "$ROOT/tests/ParseJava.java"
java -cp "$OUT" ParseJava "${FILES[@]}"
python3 - "$ROOT" <<'PY'
from pathlib import Path
import sys, xml.etree.ElementTree as ET
root=Path(sys.argv[1])
files=list((root/"app/src/main").rglob("*.xml"))
for p in files: ET.parse(p)
manifest=ET.parse(root/"app/src/main/AndroidManifest.xml").getroot()
assert not manifest.findall("uses-permission")
ns="{http://schemas.android.com/apk/res/android}"
app=manifest.find("application")
assert app.get(ns+"allowBackup")=="false" and app.get(ns+"usesCleartextTraffic")=="false"
assert len(app.findall("activity"))==1
assert not any(n.tag in ("service","receiver","provider") for n in app)
activity=(root/"app/src/main/java/com/iknow/kostcore/MainActivity.java").read_text()
for expected in ("ACTION_OPEN_DOCUMENT","ACTION_CREATE_DOCUMENT","ACTION_IMAGE_CAPTURE","pendingRequest","AtomicFile","setOnApplyWindowInsetsListener"):
 assert expected in activity,expected
for forbidden in ("takePersistableUriPermission","getExternalStorageDirectory","MediaRecorder","BluetoothAdapter","android.permission.INTERNET","HttpURLConnection","java.net.Socket"):
 assert forbidden not in activity,forbidden
print(f"PASS {len(files)} XML resources, permission-free manifest, no service/receiver/provider, explicit Android intents")
PY
bash -n "$ROOT/scripts/build-debug-ci.sh" "$ROOT/scripts/test-core.sh" "$ROOT/scripts/verify-source.sh"
