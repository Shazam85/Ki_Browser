"""Vá cấu hình Android sau `flutter create`. Dùng: python3 tools/patch_android.py com.tenban.kibrowser"""
import pathlib, re, sys

app_id = sys.argv[1] if len(sys.argv) > 1 else "com.tenban.kibrowser"
root = pathlib.Path(__file__).resolve().parent.parent / "android" / "app"

m = root / "src" / "main" / "AndroidManifest.xml"
xml = m.read_text(encoding="utf-8")
xml = re.sub(r'android:label="[^"]*"', 'android:label="Ki"', xml, count=1)
if "android.permission.INTERNET" not in xml:
    extra = '''    <uses-permission android:name="android.permission.INTERNET"/>
    <queries>
        <intent><action android:name="android.intent.action.VIEW"/><data android:scheme="https"/></intent>
        <intent><action android:name="android.intent.action.DIAL"/></intent>
        <intent><action android:name="android.intent.action.SENDTO"/><data android:scheme="mailto"/></intent>
        <intent><action android:name="android.intent.action.TTS_SERVICE"/></intent>
    </queries>
'''
    xml = xml.replace("<application", extra + "    <application", 1)
m.write_text(xml, encoding="utf-8")

for name in ("build.gradle.kts", "build.gradle"):
    g = root / name
    if g.exists():
        src = g.read_text(encoding="utf-8")
        src = re.sub(r'applicationId\s*=?\s*"[^"]+"',
                     f'applicationId = "{app_id}"' if name.endswith("kts") else f'applicationId "{app_id}"',
                     src, count=1)
        g.write_text(src, encoding="utf-8")
# local_auth (xác minh vân tay / khóa màn hình trước khi xem mật khẩu) cần FragmentActivity.
for act in list((root / "src" / "main").rglob("MainActivity.kt")) + list((root / "src" / "main").rglob("MainActivity.java")):
    code = act.read_text(encoding="utf-8")
    code = re.sub(r"\bFlutterActivity\b", "FlutterFragmentActivity", code)
    act.write_text(code, encoding="utf-8")
    print("FragmentActivity:", act.name)
print("Android OK ->", app_id)
