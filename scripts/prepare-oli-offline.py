"""Make the pinned source checkout an isolated, network-free Oli probe."""
from pathlib import Path


def replace_once(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"Expected exactly one match in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


root = Path("packaging/android/app")
replace_once(
    root / "build.gradle.kts",
    'applicationId = "org.tasiaviewer.android"',
    'applicationId = "org.tasiaviewer.android.oliofflineprobe"',
)
replace_once(
    root / "src/main/AndroidManifest.xml",
    '    <uses-permission android:name="android.permission.INTERNET" />\n',
    '    <uses-permission android:name="android.permission.INTERNET" tools:node="remove" />\n',
)
replace_once(
    root / "src/main/AndroidManifest.xml",
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android">',
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
    'xmlns:tools="http://schemas.android.com/tools">',
)
replace_once(
    root / "src/main/AndroidManifest.xml",
    'android:label="Tasia Viewer"',
    'android:label="Tasia Oli Offline Probe"',
)
replace_once(
    Path("crates/aurora-viewer/src/viewer.rs"),
    'if std::env::var_os("AURORA_ANDROID_GLES_PROBE").as_deref() == Some(std::ffi::OsStr::new("1")) {',
    "if true {",
)
