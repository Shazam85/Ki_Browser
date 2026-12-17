import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';

import '../adblock.dart';

/// Môi trường WebView2 dùng chung cho mọi tab trên Windows.
///
/// Mặc định WebView2 ghi dữ liệu (cookie, cache) cạnh file .exe, tức
/// `C:\Program Files\Ki` – người dùng thường không có quyền ghi vào đó nên
/// WebView2 không khởi tạo được và mọi trang web đều trắng. Ta chuyển dữ liệu
/// sang `%LOCALAPPDATA%\Ki\WebView2`.
WebViewEnvironment? kiWebViewEnvironment;

/// Thông báo lỗi nếu WebView2 không dùng được (hiện cho người dùng).
String? kiWebViewError;

bool get isMobile => Platform.isAndroid || Platform.isIOS;

Future<void> initWebViewEnvironment() async {
  if (!Platform.isWindows) return;
  try {
    final version = await WebViewEnvironment.getAvailableVersion();
    if (version == null) {
      kiWebViewError = 'Máy chưa có Microsoft Edge WebView2 Runtime. '
          'Hãy cài lại Ki bằng bộ cài đầy đủ hoặc tải WebView2 Runtime từ trang của Microsoft.';
      return;
    }
    final sep = Platform.pathSeparator;
    final base = Platform.environment['LOCALAPPDATA'] ?? Directory.systemTemp.path;
    final dir = Directory('$base${sep}Ki${sep}WebView2');
    await dir.create(recursive: true);
    kiWebViewEnvironment = await WebViewEnvironment.create(
      settings: WebViewEnvironmentSettings(userDataFolder: dir.path, language: 'vi-VN'),
    );
  } catch (e) {
    kiWebViewError = 'Không khởi tạo được WebView2: $e';
    debugPrint(kiWebViewError);
  }
}

const kiDesktopUA =
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';

/// Cấu hình WebView dùng chung cho tab và thanh bên.
InAppWebViewSettings kiWebViewSettings({
  required bool incognito,
  bool desktopMode = false,
  bool trackingPrevention = true,
}) {
  final st = InAppWebViewSettings(
    incognito: incognito,
    cacheEnabled: !incognito,
    javaScriptEnabled: true,
    // Trên Windows, tùy chọn này bắt MỌI yêu cầu mạng qua DevTools -> chậm, dễ lỗi.
    useShouldOverrideUrlLoading: isMobile,
    useOnDownloadStart: isMobile,
    mediaPlaybackRequiresUserGesture: true,
    allowsInlineMediaPlayback: true,
    allowsBackForwardNavigationGestures: true,
    isFraudulentWebsiteWarningEnabled: true,
    safeBrowsingEnabled: true,
    supportZoom: true,
    builtInZoomControls: true,
    displayZoomControls: false,
    useWideViewPort: true,
    loadWithOverviewMode: desktopMode,
    preferredContentMode:
        desktopMode ? UserPreferredContentMode.DESKTOP : UserPreferredContentMode.RECOMMENDED,
    contentBlockers: trackingPrevention && isMobile ? AdBlock.rules : <ContentBlocker>[],
  );
  if (desktopMode) st.userAgent = kiDesktopUA;
  return st;
}

/// Dùng cho bước tự kiểm tra trên máy build: khi biến môi trường KI_SMOKE_FILE
/// được đặt, ghi "tiêu đề|địa chỉ" của trang web đầu tiên tải xong vào file đó.
class SmokeTest {
  static final String? _file = Platform.environment['KI_SMOKE_FILE'];
  static bool _done = false;

  static bool get enabled => _file != null && !_done;

  /// Ghi nhận trình quản lý mật khẩu đã bắt được một lần đăng nhập (kiểm tra cầu nối JS).
  static bool pwCaptured = false;

  /// Kết quả tự nhập dấu trang từ trình duyệt khác (kiểm tra trình nhập dữ liệu).
  static String importResult = '';

  static Future<void> report(InAppWebViewController c, String title, String url) async {
    final f = _file;
    if (f == null || _done || !url.startsWith('http')) return;
    _done = true;
    var page = '';
    try {
      await Future<void>.delayed(const Duration(seconds: 2));
      final r = await c.evaluateJavascript(
          source: "JSON.stringify({t: document.title, h: location.href, "
              "b: ((document.body && document.body.innerText) || '').slice(0, 300)})");
      page = '$r';
    } catch (e) {
      page = 'js-error: $e';
    }
    // Thử trình quản lý mật khẩu: tạo form đăng nhập giả trên trang và bấm nút.
    try {
      await c.evaluateJavascript(source: r'''(function(){
        var f = document.createElement('form');
        f.innerHTML = '<input id="ku" type="email"><input id="kp" type="password"><button id="kb" type="button">Go</button>';
        document.body.appendChild(f);
        document.getElementById('ku').value = 'smoke@example.com';
        document.getElementById('kp').value = 'Smoke-Test-1';
        document.getElementById('kb').click();
      })();''');
      for (var i = 0; i < 20 && !pwCaptured; i++) {
        await Future<void>.delayed(const Duration(milliseconds: 250));
      }
    } catch (_) {}
    try {
      File(f).writeAsStringSync('$title|$url|$page|pw=$pwCaptured|import=$importResult');
    } catch (_) {}
  }
}
