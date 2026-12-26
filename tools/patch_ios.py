"""Vá cấu hình iOS sau `flutter create`. Dùng: python3 tools/patch_ios.py com.tenban.kibrowser"""
import pathlib, plistlib, re, sys

bundle_id = sys.argv[1] if len(sys.argv) > 1 else "com.tenban.kibrowser"
ios = pathlib.Path(__file__).resolve().parent.parent / "ios"

p = ios / "Runner" / "Info.plist"
info = plistlib.loads(p.read_bytes())
info["CFBundleDisplayName"] = "Kii"
info["NSAppTransportSecurity"] = {"NSAllowsArbitraryLoadsInWebContent": True}
info["LSApplicationQueriesSchemes"] = ["tel", "mailto", "zalo", "momo", "https"]
# Mã hóa chỉ dùng cho HTTPS và để bảo vệ mật khẩu của chính người dùng (được miễn khai báo).
info["ITSAppUsesNonExemptEncryption"] = False
# Bắt buộc khi dùng Face ID (xác minh trước khi xem mật khẩu) – thiếu dòng này app sẽ bị đóng.
info["NSFaceIDUsageDescription"] = "Kii dùng Face ID để xác minh bạn trước khi hiện hoặc sao chép mật khẩu đã lưu."
p.write_bytes(plistlib.dumps(info))

pbx = ios / "Runner.xcodeproj" / "project.pbxproj"
src = pbx.read_text(encoding="utf-8")
ids = re.findall(r"PRODUCT_BUNDLE_IDENTIFIER = ([^;]+);", src)
main = next(i for i in ids if not i.endswith("RunnerTests"))
src = src.replace(main, bundle_id)
src = re.sub(r"IPHONEOS_DEPLOYMENT_TARGET = [\d.]+;", "IPHONEOS_DEPLOYMENT_TARGET = 15.0;", src)
pbx.write_text(src, encoding="utf-8")

podfile = ios / "Podfile"
if podfile.exists():
    pf = podfile.read_text(encoding="utf-8")
    pf = re.sub(r"#?\s*platform :ios, '[\d.]+'", "platform :ios, '15.0'", pf, count=1)
    podfile.write_text(pf, encoding="utf-8")
print("iOS OK ->", bundle_id)
