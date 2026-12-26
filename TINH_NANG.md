# Tính năng của Kii so với Edge, Chrome, Cốc Cốc

Cập nhật: 26/12/2026. Cột "Kiểm tra tự động" cho biết tính năng có được bước tự kiểm tra trên máy build
Windows của GitHub chạy thật mỗi lần build hay không (xem `.github/workflows/build.yml`, bước "Thử cài và mở Kii").
"Đã build" nghĩa là mã biên dịch được nhưng chưa có phép thử tự động bấm vào giao diện – hãy dùng thử.

Nguồn tham khảo tính năng mới của các trình duyệt: blog Cốc Cốc (Hỏi AI 4/2026, thẻ dọc 5/2026, dịch hình ảnh
6/2026, tóm tắt video YouTube 7/2026), blog Microsoft Edge 5/2026, blog Google Chrome 2/2026 và 4/2026.

## Duyệt web cơ bản

| Tính năng | Kii | Edge | Chrome | Cốc Cốc | Kiểm tra tự động |
|---|---|---|---|---|---|
| Lõi Chromium (Windows: Edge WebView2; Android: Chromium WebView; iOS: WebKit) | ✅ | ✅ | ✅ | ✅ | ✅ mở trang thật |
| Thanh tab, ghim tab, kéo thả, mở lại tab đã đóng (Ctrl+Shift+T) | ✅ | ✅ | ✅ | ✅ | Đã build |
| Tab dọc | ✅ | ✅ | ✅ (4/2026) | ✅ (5/2026) | Đã build |
| Chia đôi màn hình | ✅ | ✅ | ✅ (2/2026) | – | Đã build |
| **Nhóm tab**: tên, 8 màu, thu gọn/mở rộng, kéo vào/ra nhóm; nhớ khi mở lại Kii | ✅ (thanh ngang, tab dọc, lưới tab điện thoại) | ✅ | ✅ | – | ✅ kiểm thử đơn vị |
| **Thanh địa chỉ ở cạnh dưới** (điện thoại, Cài đặt → Giao diện) | ✅ | ✅ (Android) | ✅ (Android) | ✅ | Đã build |
| Tab ngủ (tiết kiệm RAM) | ✅ | ✅ | ✅ (Memory Saver) | – | Đã build |
| InPrivate / ẩn danh | ✅ | ✅ | ✅ | ✅ | Đã build |
| Tìm trong trang, in (Ctrl+P), chụp trang web (Ctrl+Shift+S) | ✅ | ✅ | ✅ | ✅ | Đã build |
| Trình đọc, đọc to | ✅ | ✅ | ✅ | ✅ | Đã build |
| Trang thẻ mới: ảnh nền Bing, liên kết nhanh, **tin tức** theo chuyên mục | ✅ | ✅ | ✅ | ✅ | ✅ tải tin thật |
| Thanh bên: Google Dịch, Copilot, Claude, Gmail, Mailtrack, Messenger, Zalo | ✅ | ✅ | ✅ (Side panel) | ✅ | Đã build |
| Tự cập nhật (bản tải từ GitHub) | ✅ | ✅ | ✅ | ✅ | ✅ cài đè khi đang mở |

## Tài khoản, mật khẩu, dữ liệu

| Tính năng | Kii | Edge | Chrome | Cốc Cốc | Kiểm tra tự động |
|---|---|---|---|---|---|
| Đăng nhập Google / Microsoft, đồng bộ Yêu thích, cài đặt, tab, địa chỉ | ✅ (cần mã ứng dụng – `HUONG_DAN_DANG_NHAP.md`) | ✅ | ✅ | ✅ | Chưa (cần tài khoản thật) |
| Trình quản lý mật khẩu: lưu, tự điền, kiểm tra rò rỉ | ✅ | ✅ | ✅ | ✅ | ✅ bắt + tự điền + chặn giả mạo |
| Đồng bộ mật khẩu mã hóa đầu-cuối | ✅ | ✅ | ✅ (tùy chọn) | ✅ | Chưa (cần tài khoản thật) |
| **Gửi tab tới thiết bị** của bạn (chuột phải tab / Menu → Gửi tab) | ✅ (máy nhận thấy ở lần đồng bộ tới, tối đa 10 phút) | ✅ | ✅ | – | ✅ kiểm thử đơn vị; chưa thử với tài khoản thật |
| Tự điền địa chỉ / thông tin liên hệ | ✅ | ✅ | ✅ | ✅ | ✅ menu + chặn giả mạo |
| Nhập Yêu thích, lịch sử từ Chrome, Edge, Cốc Cốc, Firefox, Brave, Opera, Vivaldi | ✅ | ✅ | ✅ | ✅ | ✅ hồ sơ thử Cốc Cốc + Firefox |
| Nhập/xuất mật khẩu CSV | ✅ | ✅ | ✅ | ✅ | ✅ kiểm thử đơn vị |

## Tiện ích và công cụ thông minh

| Tính năng | Kii | Edge | Chrome | Cốc Cốc | Kiểm tra tự động |
|---|---|---|---|---|---|
| Cài tiện ích từ Chrome Web Store / Edge Add-ons (Windows) | ✅ | ✅ | ✅ | ✅ | ✅ tiện ích thử chạy trên trang |
| Tiện ích đề xuất 1 chạm: Dark Reader, Mailtrack | ✅ | – | – | – | ✅ tải thật từ Chrome Web Store |
| Chặn quảng cáo, trình theo dõi (kể cả mạng quảng cáo Việt Nam) | ✅ có sẵn (Windows: bộ chặn gốc trong WebView2) | ✅ | ✅ (tiện ích) | ✅ | ✅ script quảng cáo thử bị chặn |
| **Hỏi AI về trang này** / tóm tắt video YouTube (Copilot, ChatGPT, Gemini, Claude) | ✅ chép nội dung + mở AI bên cạnh | ✅ Copilot | ✅ Gemini | ✅ Hỏi AI | Đã build |
| Bôi đen → **Dịch** / **Hỏi AI** | ✅ | ✅ | ✅ | ✅ | ✅ nút hiện khi bôi đen |
| **Dịch hình ảnh** (giữ Alt + bấm ảnh → Google Lens) | ✅ | ✅ | ✅ (Lens) | ✅ (6/2026) | Đã build |
| Dịch cả trang | ✅ (Google Dịch) | ✅ | ✅ | ✅ | Đã build |
| Kiểm tra chính tả tiếng Việt khi gõ (Windows) | ✅ | – | – | ✅ | ✅ gạch chân chữ sai |

## Chưa có (cần bạn quyết định)

| Tính năng | Có ở | Vì sao chưa làm |
|---|---|---|
| Tải video/nhạc từ YouTube, Facebook, TikTok ("Tải nhanh") | Cốc Cốc | **Bạn đã quyết định không làm** (26/12/2026): điều khoản YouTube cấm, rủi ro bị gỡ khỏi Store |
| Bộ gõ tiếng Việt tích hợp (Telex/VNI trong trình duyệt) | Cốc Cốc (bản cũ) | Đa số người dùng đã có Unikey/EVKey/bàn phím điện thoại; hai bộ gõ chạy cùng lúc dễ gõ sai |
| Xem video nổi (Picture-in-Picture) từ menu | Edge, Opera | WebView2 chỉ cho bật khi người dùng bấm trong trang; lệnh từ menu bị từ chối |
| VPN miễn phí | Opera | Cần máy chủ VPN riêng (chi phí vận hành) |
| Đồng bộ tiện ích giữa các máy | Chrome, Edge | Có thể làm sau |
| Tự điền mật khẩu trong khung nhúng (iframe) | Chrome, Edge | Chờ thư viện WebView bản 6.2 chính thức (đã thống nhất) |
