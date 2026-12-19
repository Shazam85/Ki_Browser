# Ki 🔥 – trình duyệt mã nguồn mở phong cách anime võ thuật

Trình duyệt di động (Android + iOS) viết bằng **Flutter**, gộp các tính năng quen thuộc của
Chrome và Edge, giao diện "khí năng lượng" cam–xanh với linh vật gốc **Kai**.

| Tính năng | Lấy cảm hứng từ |
|---|---|
| Thanh địa chỉ kiêm ô tìm kiếm (Google / Bing / DuckDuckGo / Cốc Cốc) | Chrome |
| Lưới tab có ảnh xem trước, vuốt để đóng, khôi phục tab khi mở lại | Chrome |
| Trang thẻ mới: ảnh nền Bing đổi mỗi tab, ảnh nền riêng, liên kết nhanh thêm/xóa được | Edge |
| Thanh tab ngang, thanh Yêu thích, phím tắt Ctrl+T/W/L/F/D/H, Ctrl+Tab, F5 (máy tính) | Chrome / Edge |
| **Thanh bên**: Google Dịch Việt→Anh, Copilot, Claude, Gmail, Mailtrack, Messenger, Zalo | Cốc Cốc / Edge |
| **Dịch cả trang** sang tiếng Anh / tiếng Việt (Google Dịch) | Chrome |
| **Nhập dữ liệu**: Yêu thích tự động từ Chrome/Edge/Cốc Cốc/Brave/Opera/Vivaldi (Windows), file HTML (mọi trình duyệt), mật khẩu CSV – xem `HUONG_DAN_NHAP_DU_LIEU.md` | Edge |
| **Trình quản lý mật khẩu**: lưu, tự điền, đồng bộ mã hóa đầu-cuối, kiểm tra rò rỉ | Chrome / Cốc Cốc |
| **Đăng nhập Google / Microsoft**: đồng bộ Yêu thích, cài đặt, tab đang mở giữa các thiết bị | Chrome / Edge |
| **Kiểm tra chính tả tiếng Việt** khi gõ trên Windows (gạch đỏ, chuột phải để sửa) | Cốc Cốc |
| **Tự cập nhật**: báo và cài bản mới từ GitHub Releases | Chrome / Edge |
| **Tin tức trên trang thẻ mới** theo chuyên mục (VnExpress, Tuổi Trẻ, Thanh Niên, Google News) | Chrome / Edge |
| **Tab dọc**, **chia đôi màn hình**, **tab ngủ**, ghim / kéo thả tab, mở lại tab đã đóng | Edge |
| **Tự điền địa chỉ và thông tin** (họ tên, SĐT, email, địa chỉ VN) | Chrome / Edge |
| **Tiện ích Chrome / Edge** (Windows): cài từ Chrome Web Store / Edge Add-ons, bật/tắt, gỡ – Menu → Tiện ích | Chrome / Edge |
| **Microsoft Store**: gói MSIX tự đóng gói – xem `HUONG_DAN_MICROSOFT_STORE.md` | Edge |
| Kiểm tra chính tả khi gõ (bộ kiểm tra của Windows / bàn phím điện thoại) | Cả hai |
| Tab **InPrivate** giao diện tím, không lưu lịch sử/cookie | Edge (Ẩn danh của Chrome) |
| **Bộ sưu tập** (Collections) | Edge |
| **Đọc to** (Text-to-Speech, tự nhận tiếng Việt) | Edge |
| **Trình đọc chân thực** (cỡ chữ, nền sáng/sepia/tối) | Edge |
| **Ngăn chặn theo dõi** (chặn quảng cáo/tracker) | Edge |
| Yêu thích, Lịch sử, Tìm trong trang, Trang cho máy tính, Sao chép liên kết | Cả hai |
| Chế độ sáng/tối, xóa dữ liệu duyệt web, cảnh báo trang lừa đảo (Safe Browsing) | Cả hai |
| Mở `tel:`, `mailto:`, `zalo:`, `momo:`… bằng app tương ứng; tải tệp | Cả hai |

> Vì sao không phải "Chromium nguyên bản"? Trên iOS, Apple **bắt buộc** mọi trình duyệt dùng
> WebKit (Chrome, Edge trên iPhone cũng vậy). Dùng `flutter_inappwebview` giúp một mã nguồn
> chạy được cả hai nền tảng: WebKit trên iOS, Android System WebView (Chromium) trên Android.

## Công cụ soạn thảo và rà soát văn bản (thư mục `cong_cu_van_thu/`)

Chương trình Python độc lập, chạy trên máy: soạn thảo văn bản `.docx` đúng thể thức theo **Nghị định 30/2020/NĐ-CP**
(văn bản hành chính) và **Hướng dẫn 05-HD/VPTW năm 2026** (văn bản của Đảng); rà soát và tự sửa tệp Word, Excel.
Xem `cong_cu_van_thu/README.md`.

## Cấu trúc

```
lib/
  main.dart                 khởi động app, theme
  theme.dart                bảng màu "Khí"
  browser_state.dart        tab, InPrivate, dấu trang, lịch sử, bộ sưu tập, cài đặt
  models.dart, adblock.dart
  screens/browser_screen.dart   màn hình chính (omnibox, WebView, thanh dưới, menu)
  screens/new_tab_page.dart     trang tab mới
  screens/tab_switcher.dart     quản lý tab
  screens/library_screen.dart   Yêu thích / Lịch sử / Bộ sưu tập
  screens/reader_screen.dart    Trình đọc
  screens/settings_screen.dart  Cài đặt
  widgets/ki_mascot.dart        linh vật Kai vẽ bằng code (có hoạt ảnh hào quang)
  widgets/ki_progress_bar.dart  thanh "tụ khí" khi tải trang
```

## Chạy thử

Cần: Flutter 3.27 trở lên, Android Studio (Android), máy Mac + Xcode 16 (iOS).

```bash
cd ki_browser
flutter create . --org com.tenban --project-name ki_browser --platforms=android,ios
flutter pub get
flutter run
```

### Cấu hình nền tảng (bắt buộc, làm 1 lần sau `flutter create`)

**Android – `android/app/src/main/AndroidManifest.xml`**, thêm trên thẻ `<application>`:

```xml
<uses-permission android:name="android.permission.INTERNET"/>
<queries>
  <intent><action android:name="android.intent.action.VIEW"/><data android:scheme="https"/></intent>
  <intent><action android:name="android.intent.action.DIAL"/></intent>
  <intent><action android:name="android.intent.action.SENDTO"/><data android:scheme="mailto"/></intent>
  <intent><action android:name="android.intent.action.TTS_SERVICE"/></intent>
</queries>
```
và trong `android/app/build.gradle(.kts)` đặt `minSdk = 21` (hoặc cao hơn).

**iOS – `ios/Runner/Info.plist`**, thêm:

```xml
<key>NSAppTransportSecurity</key>
<dict><key>NSAllowsArbitraryLoadsInWebContent</key><true/></dict>
<key>LSApplicationQueriesSchemes</key>
<array><string>tel</string><string>mailto</string><string>zalo</string><string>momo</string></array>
```
và trong `ios/Podfile` đặt `platform :ios, '13.0'`.

**Icon & màn hình khởi động:** chụp linh vật Kai (hoặc thuê họa sĩ vẽ bản 1024×1024) rồi dùng
gói `flutter_launcher_icons` để sinh icon cho cả hai nền tảng.

## Mở rộng gợi ý
- Ki Pro (mua trong ứng dụng): thêm linh vật/skin, bộ chặn quảng cáo EasyList đầy đủ – dùng gói `in_app_purchase`.
- Đăng nhập Microsoft / Google để đồng bộ dấu trang, cài đặt, mật khẩu: cần tự đăng ký
  ứng dụng OAuth (Google Cloud Console, Microsoft Entra) và nơi lưu (Google Drive appData /
  OneDrive) – mật khẩu phải được mã hóa trước khi đồng bộ.
- Gợi ý tìm kiếm khi gõ, trình quản lý tải xuống riêng (`flutter_downloader`).

## Tiện ích (Windows)

Menu → **Tiện ích**, hoặc mở trang tiện ích trên Chrome Web Store / Edge Add-ons rồi bấm **Cài vào Ki**
trên thanh công cụ. Tiện ích chạy trên trang web (chặn quảng cáo, chế độ tối, dịch, Mailtrack…) dùng được.
WebView2 chưa hiển thị nút tiện ích trên thanh công cụ, nên cửa sổ của tiện ích mở bằng nút **Mở** trong
trang Tiện ích. Một số tiện ích dùng API mà WebView2 chưa hỗ trợ sẽ không chạy hết chức năng.
Ki dùng bản vá của plugin WebView2 ở `third_party/flutter_inappwebview_windows` (xem `KI_PATCHES.md`).

## Giấy phép
Mã nguồn của bạn: chọn MIT/Apache-2.0 tùy ý. Các thư viện dùng: flutter_inappwebview (Apache-2.0),
shared_preferences, url_launcher (BSD-3), flutter_tts (MIT) – đều cho phép dùng thương mại;
màn hình "Về Ki" đã hiển thị danh sách giấy phép theo yêu cầu.

Xem **HUONG_DAN_PHAT_HANH.md** để đưa app lên App Store / Google Play và nhận tiền.

## Bộ cài Windows (.exe) & build tự động
- `.github/workflows/build.yml` – GitHub Actions build **Ki-Setup.exe** (Inno Setup, kèm WebView2 offline),
  bản portable `.zip` và **APK demo** Android.
- `windows_installer/Ki.iss` – script Inno Setup.
- `codemagic.yaml` – build iOS và gửi TestFlight không cần máy Mac.
- `tools/patch_android.py`, `tools/patch_ios.py` – vá cấu hình sau `flutter create`.
- `assets/icon/` – icon linh vật Kai (PNG 1024, ICO cho Windows).

👉 Người mới bắt đầu: đọc **HUONG_DAN_TUNG_BUOC.md**.

## Phát hành bản mới (cho người phát triển)

1. Sửa dòng `version:` trong `pubspec.yaml` (vd `1.2.0+3`; số sau dấu `+` tự tăng trên GitHub).
2. Đẩy lên `main`, chờ **Actions → Build Ki** xanh (có bước tự kiểm tra cài đặt, mở web, mật khẩu,
   nhập dữ liệu, chính tả).
3. Phát hành – chọn **một** trong hai cách:
   - **Cách A (dễ nhất, cả trên điện thoại):** trang repo → **Releases** → **Draft a new release** →
     **Choose a tag** → gõ `v1.2.0` → **Create new tag: v1.2.0 on publish** → Target: `main` →
     Release title `Ki 1.2.0` → **Publish release**.
   - **Cách B (máy tính):** **Actions** → bấm **Build Ki** ở cột trái → nút **Run workflow** (góc phải) →
     Branch `main` → tick **Phát hành bản này** → **Run workflow**.
4. Khoảng 15 phút sau, trang **Releases** có đủ `Ki-Setup-1.2.0.exe`, bản portable, APK và `SHA256SUMS.txt`.
   Ki đã cài trên Windows/Android tự báo **"Đã có Ki 1.2.0"** trong vòng một ngày.
5. Google Play: tải `Ki-1.2.0-GooglePlay.aab` (chỉ có khi đã thêm khóa ký `KEYSTORE_BASE64`…) lên Play Console.
   iOS: chạy Codemagic.
