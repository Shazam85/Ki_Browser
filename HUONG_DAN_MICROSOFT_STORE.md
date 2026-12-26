# Đưa Kii lên Microsoft Store

Bản trên Microsoft Store được **Microsoft ký số**, nên người dùng cài **không còn cảnh báo**
"Windows đã bảo vệ máy tính của bạn". Store cũng tự cập nhật Kii (bản Store tắt chức năng tự cập nhật
từ GitHub). GitHub tự đóng gói file `.msix` cho Store mỗi lần build.

## 1. Tạo tài khoản nhà phát triển (một lần)
1. Vào <https://storedeveloper.microsoft.com> → **Get started** → chọn **Individual** (cá nhân).
   Tài khoản cá nhân hiện được miễn phí. Tài khoản Company cần giấy tờ doanh nghiệp.
2. Đăng nhập tài khoản Microsoft, điền thông tin, xác minh danh tính theo hướng dẫn (có thể mất vài ngày).

## 2. Đặt tên app và lấy mã định danh
1. Vào <https://partner.microsoft.com/dashboard> → **Apps and games** → **New product** → **MSIX or PWA app**.
2. Đặt tên **Kii** (nếu đã có người dùng, chọn tên khác, ví dụ *Kii Browser*) → **Reserve product name**.
3. Mở **Product management → Product identity**, ghi lại 3 giá trị:
   - `Package/Identity/Name` (vd `12345TenBan.Kii`)
   - `Package/Identity/Publisher` (vd `CN=1A2B3C4D-....`)
   - `Package/Properties/PublisherDisplayName` (tên nhà phát hành)

## 3. Đưa mã vào GitHub (không phải bí mật)
Repo → **Settings → Secrets and variables → Actions → tab Variables → New repository variable**:

| Name | Value |
|---|---|
| `MSIX_IDENTITY_NAME` | Package/Identity/Name |
| `MSIX_PUBLISHER` | Package/Identity/Publisher (cả phần `CN=…`) |
| `MSIX_PUBLISHER_NAME` | PublisherDisplayName |

Chạy lại **Actions → Build Kii**. Trong artifact **Kii-Windows** sẽ có `Kii-1.1.0-MicrosoftStore.msix`.
(Khi chưa có 3 biến trên, file có đuôi `-chi-de-kiem-tra` chỉ để thử, **không nộp được**.)

## 4. Nộp lên Store
Trong Partner Center → app Kii → **Start your submission**:
1. **Pricing and availability:** Free (miễn phí), chọn thị trường (Việt Nam / tất cả).
2. **Properties:** Category *Productivity* hoặc *Utilities*; Privacy policy URL: link tới `PRIVACY_POLICY.md`
   (đã điền tên và email của bạn, ví dụ `https://github.com/<bạn>/ki_browser/blob/main/PRIVACY_POLICY.md`).
3. **Age ratings:** trả lời bảng câu hỏi (trình duyệt web → có truy cập Internet không giới hạn).
4. **Packages:** kéo thả file `Kii-x.y.z-MicrosoftStore.msix`.
5. **Store listings (Tiếng Việt + English):** mô tả, ít nhất 1 ảnh chụp màn hình (1366×768 trở lên),
   logo 300×300 (dùng `assets/icon/app_icon_store_1024.png`).
6. **Submission options:** ở mục *Restricted capabilities*, Store sẽ hỏi lý do dùng `runFullTrust`:
   ghi *"Kii is a desktop web browser built with Flutter and Microsoft Edge WebView2; it needs full trust
   to run the browser engine."*
7. **Submit to the Store** → Microsoft duyệt (thường 1–3 ngày làm việc).

## 5. Phát hành bản mới
Đổi `version:` trong `pubspec.yaml` → build → tải `.msix` mới → Partner Center → **Update** → thay package → Submit.
Số phiên bản phải lớn hơn bản trước.
