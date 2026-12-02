#!/usr/bin/env python3
"""Adapt the source checkout's existing ABI filter and native-library guard."""

import pathlib
import sys

if len(sys.argv) != 2 or sys.argv[1] not in ("arm64-v8a", "x86_64"):
    raise SystemExit("Expected ABI: arm64-v8a or x86_64")

path = pathlib.Path("packaging/android/app/build.gradle.kts")
text = path.read_text(encoding="utf-8")
old = "arm64-v8a"
if text.count(old) != 3:
    raise SystemExit("Android Gradle ABI configuration changed; inspect it before building")
path.write_text(text.replace(old, sys.argv[1]), encoding="utf-8")
