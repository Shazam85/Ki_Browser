# Kii bản Rust (Windows, alpha)

Trình duyệt dùng WebView2 (nhân Chromium của Edge) gắn **trực tiếp** vào cửa sổ. Bản Flutter phải chụp hình trang
rồi vẽ lại, phức tạp và dễ lỗi hơn. Cài song song được với bản Flutter, dữ liệu để riêng ở `%LOCALAPPDATA%\KiiRust`.

## Có gì
Tab (ghim, kéo thả, nhân đôi, mở lại, tab riêng tư, tab ngủ), thanh địa chỉ có gợi ý, Yêu thích, lịch sử, trang chủ có
ảnh Bing và tin tức, chặn quảng cáo và cửa sổ tự bật, dịch trang, thu phóng, nhập Yêu thích (Chrome, Edge, Cốc Cốc,
Brave, Vivaldi, Opera, Kii cũ), khôi phục tab. Dùng sẵn của WebView2: hỏi quyền, tải xuống, tìm trong trang, in,
lưu và tự điền mật khẩu.

**Đồng bộ Google**: Yêu thích, liên kết trang chủ, cài đặt, tab đang mở, gửi tab giữa các máy; cùng file với Kii Android
(`ki_sync.json`, thư mục ẩn trong Drive). Mục bản Rust chưa hỗ trợ được giữ nguyên trên mây.

**Tiện ích** Chrome Web Store / Edge Add-ons: mở trang tiện ích rồi bấm *Cài vào Kii*. Giao diện của Kii chạy ở hồ sơ riêng
nên tiện ích không đụng được vào nó.

## Chưa có so với bản Flutter
Đồng bộ mật khẩu và địa chỉ, tài khoản Microsoft, nhóm tab, tab dọc, chia đôi màn hình, thanh bên, kiểm tra chính tả,
nhập lịch sử/mật khẩu từ trình duyệt khác, tự cập nhật. Android và iOS vẫn dùng bản Flutter.

## Build
`cargo test` rồi `cargo build --release` trên Windows. GitHub Actions: workflow **Kii Rust** (artifact `Kii-Rust-Windows`),
có bước mở trang web thật bằng chuột trên bản vừa cài; Kii sập hoặc trang không hiện thì build đỏ.
