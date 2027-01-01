#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)"
trap 'rm -rf -- "$OUT"' EXIT
mapfile -t FILES < <(find "$ROOT/app/src/main/java/com/iknow/kostcore/core" -maxdepth 1 -name '*.java' -print | sort)
if command -v javac >/dev/null 2>&1; then
  COMPILER=(javac --release 17)
else
  COMPILER=(java -m jdk.compiler/com.sun.tools.javac.Main -source 17 -target 17)
fi
"${COMPILER[@]}" -encoding UTF-8 -d "$OUT" "${FILES[@]}" "$ROOT/tests/CoreTest.java"
java -cp "$OUT" com.iknow.kostcore.core.CoreTest
