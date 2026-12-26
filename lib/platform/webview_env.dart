import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';

import '../adblock.dart';
import '../autofill/address_book.dart';
import '../passwords/vault.dart';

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
          'Hãy cài lại Kii bằng bộ cài đầy đủ hoặc tải WebView2 Runtime từ trang của Microsoft.';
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
  static String pwAttack = '';
  static bool pwAutofill = false;

  /// Kết quả tự nhập dấu trang từ trình duyệt khác (kiểm tra trình nhập dữ liệu).
  static String importResult = '';

  /// Số chữ bị gạch chân khi gõ thử "nguời" vào một ô nhập (kiểm tra chính tả).
  static String spellResult = '';

  /// Kết quả nạp tiện ích thử (KI_SMOKE_EXT) và dấu vết nó để lại trên trang.
  static String extResult = '';
  static String newsResult = '';
  static String addrResult = '';
  static String storeResult = '';
  static String adResult = '';
  static String selResult = '';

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
      // Lưu sẵn 1 mật khẩu cho trang này để phép thử có ý nghĩa.
      await kiVault.upsert(
          origin: 'https://example.com', username: 'fill@example.com', password: 'Fill-Test-2');
      // 1) Giả làm trang độc hại: gọi thẳng cầu nối, không có khóa -> phải bị từ chối.
      await c.evaluateJavascript(source: r'''
        window.__kiAttack = 'pending';
        window.flutter_inappwebview.callHandler('kiPwFill', {origin: 'https://example.com'})
          .then(function(r){ window.__kiAttack = r == null ? 'blocked' : 'LEAKED'; });
      ''');
      await Future<void>.delayed(const Duration(milliseconds: 800));
      pwAttack = '${await c.evaluateJavascript(source: 'window.__kiAttack')}';
      // 2) Tự điền thật: form đăng nhập mới xuất hiện -> Kii phải điền đúng mật khẩu.
      await c.evaluateJavascript(source: r'''(function(){
        var f = document.createElement('form');
        f.innerHTML = '<input id="fu" type="email"><input id="fp" type="password">';
        document.body.appendChild(f);
      })();''');
      for (var i = 0; i < 12; i++) {
        await Future<void>.delayed(const Duration(milliseconds: 250));
        final v = await c.evaluateJavascript(source: "document.getElementById('fp').value");
        if (v == 'Fill-Test-2') {
          pwAutofill = true;
          break;
        }
      }
    } catch (_) {}
    // Tự điền địa chỉ: lưu 1 hồ sơ, bấm vào ô "Họ và tên" -> menu chọn hồ sơ phải hiện;
    // gọi cầu nối không có khóa -> phải bị từ chối.
    try {
      await kiAddressBook.upsert(AddressProfile(fields: {'name': 'Nguyễn Văn Thử', 'phone': '0900000000'}));
      await c.evaluateJavascript(source: r'''(function(){
        var f = document.createElement('form');
        f.innerHTML = '<input id="an" name="ho_ten" placeholder="Họ và tên"><input name="so_dien_thoai">';
        document.body.appendChild(f);
        var an = document.getElementById('an');
        an.focus();
        an.click();
        window.__kiAddrAttack = 'pending';
        window.flutter_inappwebview.callHandler('kiAddrGet', {id: 'x'})
          .then(function(r){ window.__kiAddrAttack = r == null ? 'blocked' : 'LEAKED'; });
      })();''');
      var menu = false;
      for (var i = 0; i < 12 && !menu; i++) {
        await Future<void>.delayed(const Duration(milliseconds: 250));
        menu = await c.evaluateJavascript(source: "!!document.querySelector('[data-ki-addr-menu]')") == true;
      }
      final atk = await c.evaluateJavascript(source: 'window.__kiAddrAttack');
      addrResult = 'menu=$menu,attack=$atk';
    } catch (e) {
      addrResult = 'error=$e';
    }
    // Bôi đen chữ -> nút "Dịch / Hỏi AI" phải hiện.
    try {
      await c.evaluateJavascript(source: r'''(function(){
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        var p = document.createElement('p'); p.id = 'kisel'; p.textContent = 'Kii thử chức năng bôi đen chữ';
        document.body.appendChild(p);
        var r = document.createRange(); r.selectNodeContents(p);
        var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
        document.dispatchEvent(new MouseEvent('mouseup', {bubbles: true, button: 0}));
      })();''');
      await Future<void>.delayed(const Duration(milliseconds: 400));
      selResult = '${await c.evaluateJavascript(source: "!!document.querySelector('[data-ki-sel-bubble]')")}';
    } catch (e) {
      selResult = 'error=$e';
    }
    // Chặn quảng cáo (bộ chặn gốc của Kii): tải thử script quảng cáo của Google -> phải bị chặn.
    {
      try {
        await c.evaluateJavascript(source: r'''
          window.__kiAd = 'pending';
          var sc = document.createElement('script');
          sc.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?kii=' + Date.now();
          sc.onload = function(){ window.__kiAd = 'loaded'; };
          sc.onerror = function(){ window.__kiAd = 'blocked'; };
          document.head.appendChild(sc);
        ''');
        for (var i = 0; i < 20; i++) {
          await Future<void>.delayed(const Duration(milliseconds: 250));
          adResult = '${await c.evaluateJavascript(source: 'window.__kiAd')}';
          if (adResult != 'pending') break;
        }
      } catch (e) {
        adResult = 'error=$e';
      }
    }
    // Tiện ích thử (nếu có) đã chạy trên trang chưa?
    if (extResult.isNotEmpty) {
      try {
        final r = await c.evaluateJavascript(source: 'document.documentElement.dataset.kiExt || ""');
        extResult = '$extResult,dom=$r';
      } catch (_) {}
    }
    // Thử kiểm tra chính tả tiếng Việt: gõ chữ sai vào ô nhập, chờ gạch chân.
    try {
      await c.evaluateJavascript(source: r'''(function(){
        var t = document.createElement('textarea');
        t.id = 'kispell'; t.style.width = '400px'; t.style.height = '60px';
        document.body.appendChild(t); t.focus();
        t.value = 'Xin chào, nguời Việt đươc ';
        t.dispatchEvent(new Event('input', {bubbles: true}));
      })();''');
      for (var i = 0; i < 16; i++) {
        await Future<void>.delayed(const Duration(milliseconds: 250));
        final r = await c.evaluateJavascript(
            source: "document.querySelectorAll('[data-ki-mirror] [data-ki-bad]').length");
        spellResult = '$r';
        if (r is num && r >= 2) break;
      }
    } catch (e) {
      spellResult = 'error:$e';
    }
    // Chờ bảng tin tải xong (tối đa 25 giây) để ghi số tin của từng chuyên mục.
    for (var i = 0; i < 50 && newsResult.isEmpty; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 500));
    }
    try {
      File(f).writeAsStringSync(
          '$title|$url|$page|pw=$pwCaptured|attack=$pwAttack|autofill=$pwAutofill|import=$importResult|spell=$spellResult|ext=$extResult|news=$newsResult|addr=$addrResult|sel=$selResult|store=$storeResult|ad=$adResult');
    } catch (_) {}
  }
}
