"""Adapt only the pinned CI checkout into an isolated demo APK."""
import json
from pathlib import Path


def replace_once(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"Expected exactly one match in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


brand = Path("packaging/android/tasia-brand.json")
data = json.loads(brand.read_text(encoding="utf-8"))
if data.get("android_package") != "org.tasiaviewer.android":
    raise SystemExit("Unexpected Android package")
data["android_package"] = "org.tasiaviewer.android.waterfixture"
data["app_name"] = "Tasia Water Fixture Offline"
brand.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

manifest = Path("packaging/android/app/src/main/AndroidManifest.xml")
replace_once(
    manifest,
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android">',
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
    'xmlns:tools="http://schemas.android.com/tools">',
)
replace_once(
    manifest,
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.INTERNET" tools:node="remove" />',
)

entry = Path("crates/aurora-viewer/src/android.rs")
replace_once(
    entry,
    "pub fn android_main(app: AndroidApp) {\n",
    'pub fn android_main(app: AndroidApp) {\n'
    '    // The isolated diagnostic starts the synthetic in-process demo, never login.\n'
    '    // SAFETY: this diagnostic sets the variable at the entry point, before\n'
    '    // any viewer thread is started; no viewer code mutates it afterwards.\n'
    '    unsafe {\n'
    '        std::env::set_var("AURORA_DEMO", "1");\n'
    '        std::env::set_var("AURORA_DEMO_WATER", "medium:shore");\n'
    '    }\n',
)

client = Path("crates/aurora-net/src/lib.rs")
replace_once(
    client,
    "        rt.spawn(async move {\n            while let Some(cmd) = cmd_rx.recv().await {",
    "        rt.spawn(async move {\n            let _shared = shared;\n"
    "            while let Some(cmd) = cmd_rx.recv().await {",
)
replace_once(
    client,
    "                    NetCommand::Login(req) => {\n"
    "                        session::run_session(&shared, *req, &mut cmd_rx).await;\n"
    "                    }",
    "                    NetCommand::Login(_) => {\n"
    '                        log::warn!("Offline diagnostic refuses grid login");\n'
    "                    }",
)
