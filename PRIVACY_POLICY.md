# Chính sách quyền riêng tư – Kii

Cập nhật: 26/12/2026 · Áp dụng cho Kii trên Windows, Android và iOS.

Kii ("ứng dụng") do **[Họ tên / tên đơn vị của bạn]** phát triển. Kii **không có máy chủ riêng**:
nhà phát triển không nhận, không lưu và không bán bất kỳ dữ liệu nào của bạn.

## 1. Dữ liệu chỉ lưu trên thiết bị của bạn
Lịch sử duyệt web, Yêu thích, Bộ sưu tập, tab đang mở, liên kết nhanh, ảnh nền, cài đặt, cookie và bộ
nhớ đệm của trang web. Địa chỉ và thông tin tự điền (họ tên, email, số điện thoại, địa chỉ) bạn chọn lưu
cũng được mã hóa trên máy. Mật khẩu đã lưu được **mã hóa AES-256-GCM**, khóa nằm trong kho bảo mật của hệ
điều hành (Windows Credential Manager, Android Keystore, iOS Keychain).
Tab InPrivate không lưu lịch sử, cookie hay bộ nhớ đệm. Bạn xóa được mọi dữ liệu trong
Cài đặt → Xóa dữ liệu duyệt web, và trong Trình quản lý mật khẩu.

## 2. Đồng bộ (chỉ khi bạn đăng nhập – không bắt buộc)
Khi bạn chọn **Đăng nhập bằng Google hoặc Microsoft**:
- Kii nhận **tên, email, ảnh đại diện** để hiển thị tài khoản trên máy của bạn.
- Kii lưu file đồng bộ vào **chính tài khoản đám mây của bạn**: thư mục dữ liệu ứng dụng ẩn của Google
  Drive (quyền `drive.appdata`), hoặc thư mục `Ứng dụng/Kii` trên OneDrive (quyền
  `Files.ReadWrite.AppFolder`). Kii không đọc được các file khác của bạn.
- Dữ liệu đồng bộ: Yêu thích, Bộ sưu tập, liên kết nhanh, cài đặt, danh sách tab đang mở, địa chỉ và
  thông tin tự điền, và lịch sử nếu bạn bật "Đồng bộ cả lịch sử".
- **Mật khẩu** chỉ được đồng bộ khi bạn đặt "mật khẩu đồng bộ". Chúng được **mã hóa đầu-cuối** trên
  máy trước khi gửi đi, nên Google, Microsoft và nhà phát triển đều **không đọc được**.
- Dữ liệu được gửi qua HTTPS thẳng từ thiết bị đến Google/Microsoft, không qua máy chủ nào khác.
- Đăng xuất là ngừng đồng bộ. Bạn có thể xóa bản trên mây, xem `HUONG_DAN_DANG_NHAP.md`, hoặc thu hồi
  quyền tại myaccount.google.com/permissions và account.live.com/consent/Manage.

**Google API Services User Data Policy:** Kii sử dụng và chuyển thông tin nhận từ Google API tuân theo
[Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy),
bao gồm các yêu cầu Limited Use. Dữ liệu Google chỉ dùng để đồng bộ giữa các thiết bị của chính bạn,
không dùng cho quảng cáo, không chuyển cho bên thứ ba, và không ai đọc được.

## 3. Kết nối Kii tự thực hiện
| Dịch vụ | Khi nào | Gửi gì |
|---|---|---|
| Trang web, công cụ tìm kiếm bạn chọn | Khi bạn duyệt web | Như mọi trình duyệt |
| Bing (ảnh nền trang thẻ mới) | Mỗi ngày 1 lần nếu dùng ảnh Bing | Không có dữ liệu cá nhân |
| Google (biểu tượng trang `s2/favicons`) | Hiện liên kết nhanh, tab, Yêu thích | Tên miền của trang |
| Báo VnExpress, Tuổi Trẻ, Thanh Niên, Google News (tin tức trang thẻ mới) | Khi hiện bảng tin | Không có dữ liệu cá nhân |
| Google Dịch, Google Lens | Chỉ khi bạn bấm **Dịch** (đoạn bôi đen / cả trang) hoặc giữ Alt + bấm ảnh | Đoạn chữ / địa chỉ trang / địa chỉ ảnh bạn chọn |
| Trợ lý AI (Copilot, ChatGPT, Gemini, Claude) | Chỉ khi bạn chọn **Hỏi AI** | Kii chỉ chép câu hỏi + nội dung trang vào bộ nhớ tạm và mở trang AI; nội dung chỉ được gửi khi **bạn tự dán và gửi** |
| Chrome Web Store / Edge Add-ons | Khi bạn cài tiện ích | Mã tiện ích |
| GitHub (kiểm tra bản mới) | Mỗi ngày 1 lần, chỉ bản tải từ GitHub | Không có dữ liệu cá nhân |
| Have I Been Pwned | Chỉ khi bạn bấm "Kiểm tra mật khẩu" | 5 ký tự đầu của mã băm SHA-1; mật khẩu không rời máy |

## 4. Quyền của ứng dụng
Internet (duyệt web). Vân tay / khuôn mặt / Windows Hello chỉ để xác minh bạn trước khi hiện mật khẩu;
Kii không nhận dữ liệu sinh trắc học. Micro/camera chỉ dùng khi trang web xin và bạn cho phép.

## 5. Trẻ em
Kii không dành riêng cho trẻ dưới 13 tuổi và không cố ý thu thập dữ liệu của trẻ em.

## 6. Thay đổi và liên hệ
Khi chính sách thay đổi, ngày cập nhật ở đầu trang sẽ được sửa.
Liên hệ: **[email hỗ trợ của bạn]**.
