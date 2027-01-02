# Thay đổi của Kii so với flutter_inappwebview_windows 0.6.0 (Apache-2.0)

Mã gốc: https://github.com/pichillilorenzo/flutter_inappwebview (tác giả Lorenzo Pichilli).
Các chỗ sửa đều có ghi chú `[Kii]`:

1. `windows/webview_environment/webview_environment.cpp` – bật `AreBrowserExtensionsEnabled`
   cho môi trường WebView2 (cho phép tiện ích Chrome/Edge).
2. `windows/webview_environment/webview_environment_channel_delegate.cpp` – thêm các lệnh
   `kiAddBrowserExtension`, `kiGetBrowserExtensions`, `kiRemoveBrowserExtension`,
   `kiEnableBrowserExtension` (ICoreWebView2Profile7 / ICoreWebView2BrowserExtension).
4. `windows/ki_adblock.h` (mới) + `windows/in_app_webview/in_app_webview.cpp` – bộ chặn quảng cáo gốc: mỗi yêu
   cầu mạng có tên miền (hoặc tên miền cha) trong danh sách bị trả 403 ngay; danh sách gửi từ Dart qua lệnh
   `kiSetAdBlock` (`webview_environment_channel_delegate.cpp`).
3. `windows/in_app_webview/user_content_controller.cpp` – sửa lỗi: cờ "đã chạy" của user script
   AT_DOCUMENT_END lấy địa chỉ biến tạm nên mọi script dùng chung một cờ và chỉ script đầu tiên
   được chạy; nay dùng địa chỉ của chính đối tượng script.

5. `windows/in_app_webview/webview_channel_delegate.cpp` – **lỗi làm sập Kii**: trang web xin quyền mà Dart
   trả null thì bản gốc đọc qua con trỏ null (0xC0000005). Nay coi như từ chối. Sửa luôn `getTitle` trả nhầm địa chỉ.
6. `in_app_webview.cpp`, `user_content_controller.cpp`, `cookie_manager.cpp` – bọc mọi hàm gọi lại đọc JSON bằng
   try/catch; hàm gọi lại đến sau khi tab đã đóng thì dừng (`kiAlive_`).
7. `custom_platform_view/*` – không dùng khung hình đã giải phóng khi đóng tab; kiểm tra null khi tạo bộ chụp;
   bật bảo vệ đa luồng D3D11; dùng WARP khi card màn hình không tạo được thiết bị.
8. `in_app_webview.cpp` (AcceleratorKeyPressed) + `webview_environment_channel_delegate.cpp` (`kiFocusFlutter`,
   `kiSetTitle`) – WebView2 giữ bàn phím sau khi bấm vào trang nên không gõ được thanh địa chỉ; nay trả lại bàn phím
   và chuyển phím tắt về Kii. Tên cửa sổ là tiêu đề trang.
