"""Vá cấu hình Android sau `flutter create`. Dùng: python3 tools/patch_android.py com.tenban.kibrowser"""
import pathlib, re, sys

app_id = sys.argv[1] if len(sys.argv) > 1 else "com.tenban.kibrowser"
root = pathlib.Path(__file__).resolve().parent.parent / "android" / "app"

m = root / "src" / "main" / "AndroidManifest.xml"
xml = m.read_text(encoding="utf-8")
xml = re.sub(r'android:label="[^"]*"', 'android:label="Kii"', xml, count=1)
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
# Ký bản phát hành bằng khóa của bạn khi có android/key.properties (tạo từ GitHub Secrets).
key_props = root.parent / "key.properties"
kts = root / "build.gradle.kts"
if key_props.exists() and kts.exists():
    src = kts.read_text(encoding="utf-8")
    if "keystoreProperties" not in src:
        src = "import java.io.FileInputStream\nimport java.util.Properties\n\n" + src
        src = re.sub(r"(plugins\s*\{.*?\n\})", r"""\1

val keystoreProperties = Properties()
val keystorePropertiesFile = rootProject.file("key.properties")
if (keystorePropertiesFile.exists()) {
    keystoreProperties.load(FileInputStream(keystorePropertiesFile))
}""", src, count=1, flags=re.S)
        src = re.sub(r"(\n\s*buildTypes\s*\{)", r"""
    signingConfigs {
        create("release") {
            keyAlias = keystoreProperties["keyAlias"] as String
            keyPassword = keystoreProperties["keyPassword"] as String
            storeFile = file(keystoreProperties["storeFile"] as String)
            storePassword = keystoreProperties["storePassword"] as String
        }
    }
\1""", src, count=1)
        src = src.replace('signingConfig = signingConfigs.getByName("debug")',
                          'signingConfig = signingConfigs.getByName("release")')
        kts.write_text(src, encoding="utf-8")
        print("Ký bản phát hành: bật")

# local_auth (xác minh vân tay / khóa màn hình trước khi xem mật khẩu) cần FragmentActivity.
for act in list((root / "src" / "main").rglob("MainActivity.kt")) + list((root / "src" / "main").rglob("MainActivity.java")):
    code = act.read_text(encoding="utf-8")
    code = re.sub(r"\bFlutterActivity\b", "FlutterFragmentActivity", code)
    act.write_text(code, encoding="utf-8")
    print("FragmentActivity:", act.name)
print("Android OK ->", app_id)
