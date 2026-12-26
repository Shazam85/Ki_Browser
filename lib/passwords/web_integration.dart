import 'dart:collection';
import 'dart:convert';
import 'dart:math';

import 'package:flutter_inappwebview/flutter_inappwebview.dart';

import '../platform/webview_env.dart' show SmokeTest;
import '../autofill/address_book.dart';
import '../autofill/address_js.dart';
import 'vault.dart';

/// Script chạy trong mọi trang (khung chính):
/// - bắt lúc bạn bấm Đăng nhập / Enter / gửi form -> gửi tên + mật khẩu về Kii để hỏi lưu;
/// - khi trang có ô mật khẩu (kể cả xuất hiện sau, ở trang SPA) -> hỏi Kii có mật khẩu
///   đã lưu cho đúng trang này không rồi tự điền.
const _js = r'''(function(){
  if (window.__kiPw) return; window.__kiPw = true;
  // Khóa bí mật của tab, chỉ script của Kii ở khung chính biết: iframe (quảng cáo của bên
  // thứ ba...) không thể xin mật khẩu từ Kii.
  var KEY = '__KI_KEY__';
  var H = function(){ return window.flutter_inappwebview; };
  function vis(e){ return !!(e && (e.offsetWidth || e.offsetHeight || e.getClientRects().length)); }
  function pwFields(){ return Array.prototype.filter.call(document.querySelectorAll('input[type=password]'), vis); }
  function isUserInput(i){
    var t = (i.getAttribute('type') || 'text').toLowerCase();
    return (t === 'text' || t === 'email' || t === 'tel') && vis(i);
  }
  function userFieldFor(pw){
    var scope = pw.form || document, best = null;
    var inputs = scope.querySelectorAll('input');
    for (var i = 0; i < inputs.length; i++) {
      if (inputs[i] === pw) break;
      if (isUserInput(inputs[i])) best = inputs[i];
    }
    return best;
  }
  function lonelyUserField(){
    return document.querySelector('input[autocomplete~=username], input[type=email], input[name*=user i], input[name*=email i], input[name*=login i], input[id*=user i], input[id*=email i], input[id*=login i], input[id=identifierId]');
  }
  var lastUser = '', sentAt = 0;
  function send(name, data){ data.k = KEY; try { H().callHandler(name, data); } catch(e) {} }
  function capture(){
    var pws = pwFields().filter(function(p){ return p.value; });
    if (!pws.length) {
      var u = lonelyUserField();
      if (u && vis(u) && u.value) { lastUser = u.value; send('kiPwUser', {origin: location.origin, username: u.value}); }
      return;
    }
    var now = Date.now(); if (now - sentAt < 800) return; sentAt = now;
    var pw = pws[pws.length - 1];      // form đổi mật khẩu: lấy ô cuối (mật khẩu mới)
    var uf = userFieldFor(pws[0]);
    var user = (uf && uf.value) || lastUser || '';
    send('kiPwCapture', {origin: location.origin, username: user, password: pw.value});
  }
  document.addEventListener('submit', capture, true);
  document.addEventListener('click', function(e){
    var t = e.target; var b = t && t.closest && t.closest('button, input[type=submit], input[type=button], [role=button]');
    if (b) setTimeout(capture, 0);
  }, true);
  document.addEventListener('keydown', function(e){
    if (e.key === 'Enter' && e.target && e.target.tagName === 'INPUT') setTimeout(capture, 0);
  }, true);
  window.addEventListener('pagehide', capture, true);

  function setVal(el, v){
    var d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
    el.focus(); d.set.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  }
  window.__kiFill = function(user, pass, force){
    var done = false, pws = pwFields();
    pws.forEach(function(pw){
      if ((pw.getAttribute('autocomplete') || '') === 'new-password' && !force) return;
      if (pass && (force || !pw.value)) { setVal(pw, pass); done = true; }
      var u = userFieldFor(pw);
      if (u && user && (force || !u.value)) setVal(u, user);
    });
    if (!pws.length && user) {
      var u = lonelyUserField();
      if (u && vis(u) && (force || !u.value)) { setVal(u, user); done = true; }
    }
    return done;
  };
  window.__kiFillNew = function(pass){
    var pws = pwFields();
    pws.forEach(function(pw){ setVal(pw, pass); });
    return pws.length;
  };
  var lastN = 0, timer = 0;
  function ask(){
    var lu = lonelyUserField();
    var n = pwFields().length * 10 + (lu && vis(lu) ? 1 : 0);
    if (n === lastN) return;   // chỉ hỏi khi xuất hiện ô đăng nhập mới
    lastN = n;
    if (!n) return;
    try {
      H().callHandler('kiPwFill', {k: KEY}).then(function(c){
        if (c && c.u !== undefined) window.__kiFill(c.u, c.p, false);
      });
    } catch(e) { lastN = 0; }
  }
  function later(){ clearTimeout(timer); timer = setTimeout(ask, 300); }
  later();
  new MutationObserver(later).observe(document.documentElement, {childList: true, subtree: true});
  window.addEventListener('flutterInAppWebViewPlatformReady', later);
})();''';

/// Script của Kii cho một tab: trình quản lý mật khẩu (gắn khóa bí mật của tab) + [extra].
///
/// Gộp thành MỘT script vì flutter_inappwebview_windows 0.6 chỉ chạy script "cuối trang"
/// đầu tiên (các script dùng chung một cờ đã-chạy).
UnmodifiableListView<UserScript> kiPasswordScripts(PasswordBridge bridge,
        {String extra = '', String keyedExtra = ''}) =>
    UnmodifiableListView<UserScript>([
      UserScript(
        // Mật khẩu + tự điền địa chỉ dùng chung khóa bí mật của tab.
        source: '${'$_js\n$kiAddressJs\n$keyedExtra'.replaceAll('__KI_KEY__', bridge.key)}\n$extra',
        injectionTime: UserScriptInjectionTime.AT_DOCUMENT_END,
        forMainFrameOnly: true,
      ),
    ]);

/// Yêu cầu lưu đang chờ người dùng trả lời (thanh "Lưu mật khẩu?").
class PendingSave {
  PendingSave(this.tabId, this.origin, this.username, this.password, {this.existing});
  final String tabId;
  final String origin;
  String username;
  final String password;
  final PasswordEntry? existing; // khác null -> "Cập nhật mật khẩu?"
}

/// Gắn trình quản lý mật khẩu vào một WebView.
class PasswordBridge {
  PasswordBridge({
    required this.tabId,
    required this.onAskSave,
    this.onAskAddress,
    this.onManageAddresses,
    this.onTranslate,
    this.onAskAi,
    this.onImage,
  })
      : key = List.generate(24, (_) => _rnd.nextInt(16).toRadixString(16)).join();

  static final _rnd = Random.secure();
  final String tabId;

  /// Khóa bí mật của tab (xem script ở trên).
  final String key;
  final void Function(PendingSave) onAskSave;

  /// Trang vừa gửi form có thông tin liên hệ chưa lưu -> hỏi "Lưu thông tin?".
  final void Function(Map<String, String> fields)? onAskAddress;
  final void Function()? onManageAddresses;

  /// Công cụ bôi đen / ảnh (select_js.dart).
  final void Function(String text)? onTranslate;
  final void Function(String text)? onAskAi;
  final void Function(String imageUrl)? onImage;
  String _pendingUser = '';
  String _pendingUserOrigin = '';
  String _lastKey = '';

  static bool _allowed(String origin) =>
      origin.startsWith('https://') ||
      origin.startsWith('http://localhost') ||
      origin.startsWith('http://127.0.0.1');

  /// Đối số từ JavaScript nếu đúng khóa bí mật, ngược lại null (bỏ qua lời gọi).
  Map? _args(List<dynamic> args) {
    final m = args.isNotEmpty && args.first is Map ? args.first as Map : null;
    return m != null && m['k'] == key ? m : null;
  }

  /// Origin THẬT của trang (lấy từ WebView), không tin giá trị do trang gửi lên.
  static Future<String> _origin(InAppWebViewController c) async {
    try {
      return originOf('${await c.getUrl()}') ?? '';
    } catch (_) {
      return '';
    }
  }

  void attach(InAppWebViewController c) {
    // ------------------------------------------------ bôi đen: Dịch / Hỏi AI; Alt+bấm ảnh: Lens
    for (final (name, cb) in [('kiTranslate', onTranslate), ('kiAskAi', onAskAi)]) {
      c.addJavaScriptHandler(
        handlerName: name,
        callback: (args) {
          final m = _args(args);
          final t = '${m?['text'] ?? ''}'.trim();
          if (m != null && t.isNotEmpty) cb?.call(t.length > 5000 ? t.substring(0, 5000) : t);
          return null;
        },
      );
    }
    c.addJavaScriptHandler(
      handlerName: 'kiImage',
      callback: (args) {
        final m = _args(args);
        final src = '${m?['src'] ?? ''}';
        if (m != null && (src.startsWith('https://') || src.startsWith('http://'))) onImage?.call(src);
        return null;
      },
    );

    // ------------------------------------------------ tự điền địa chỉ / thông tin
    c.addJavaScriptHandler(
      handlerName: 'kiAddrList',
      callback: (args) async {
        if (_args(args) == null || !kiAddressBook.enabled) return const [];
        if (!_allowed(await _origin(c))) return const [];
        return [for (final p in kiAddressBook.profiles) {'id': p.id, 'label': p.label}];
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiAddrGet',
      callback: (args) async {
        final m = _args(args);
        if (m == null || !kiAddressBook.enabled || !_allowed(await _origin(c))) return null;
        return kiAddressBook.byId('${m['id']}')?.fillValues();
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiAddrCapture',
      callback: (args) async {
        final m = _args(args);
        if (m == null || !kiAddressBook.enabled || !_allowed(await _origin(c))) return null;
        final raw = m['fields'];
        if (raw is! Map) return null;
        final f = <String, String>{
          for (final e in raw.entries)
            if (addressFields.containsKey('${e.key}') && '${e.value}'.trim().isNotEmpty)
              '${e.key}': '${e.value}'.trim(),
        };
        if (f.length >= 2 && !kiAddressBook.hasSimilar(f)) onAskAddress?.call(f);
        return null;
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiAddrManage',
      callback: (args) {
        if (_args(args) != null) onManageAddresses?.call();
        return null;
      },
    );

    c.addJavaScriptHandler(
      handlerName: 'kiPwUser',
      callback: (args) async {
        final m = _args(args);
        if (m == null) return null;
        _pendingUser = '${m['username'] ?? ''}';
        _pendingUserOrigin = await _origin(c);
        return null;
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiPwCapture',
      callback: (args) async {
        final m = _args(args);
        if (m == null) return null;
        final origin = await _origin(c);
        var user = '${m['username'] ?? ''}';
        final pass = '${m['password'] ?? ''}';
        if (pass.isEmpty || !_allowed(origin) || !kiVault.offerToSave) return null;
        if (user == 'smoke@example.com') SmokeTest.pwCaptured = true;
        // Đăng nhập 2 bước (Google, Microsoft): tên ở trang trước, mật khẩu ở trang sau.
        if (user.isEmpty && _pendingUser.isNotEmpty && _sameSite(_pendingUserOrigin, origin)) {
          user = _pendingUser;
        }
        final key = '$origin|$user|$pass';
        if (key == _lastKey) return null;
        _lastKey = key;
        if (kiVault.isBlocked(origin)) return null;
        final existing = kiVault.find(origin, user);
        if (existing != null && existing.password == pass) {
          kiVault.markUsed(existing);
          return null;
        }
        onAskSave(PendingSave(tabId, origin, user, pass, existing: existing));
        return null;
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiPwFill',
      callback: (args) async {
        if (_args(args) == null) return null;
        final origin = await _origin(c);
        if (!kiVault.autoFill || !_allowed(origin)) return null;
        final list = kiVault.forOrigin(origin);
        if (list.isEmpty) return null;
        final e = list.first; // tài khoản dùng gần nhất
        kiVault.markUsed(e);
        return {'u': e.username, 'p': e.password};
      },
    );
  }

  static bool _sameSite(String a, String b) {
    String base(String o) {
      final parts = (Uri.tryParse(o)?.host ?? '').split('.');
      return parts.length >= 2 ? parts.sublist(parts.length - 2).join('.') : parts.join('.');
    }

    return base(a) == base(b);
  }

  /// Điền một tài khoản cụ thể (chọn từ biểu tượng chìa khóa).
  static Future<void> fill(InAppWebViewController c, PasswordEntry e) async {
    kiVault.markUsed(e);
    await c.evaluateJavascript(
        source: 'window.__kiFill && window.__kiFill(${jsonEncode(e.username)}, '
            '${jsonEncode(e.password)}, true);');
  }

  /// Điền mật khẩu mạnh vừa tạo vào các ô mật khẩu (form đăng ký / đổi mật khẩu).
  static Future<int> fillNew(InAppWebViewController c, String pass) async {
    final r = await c.evaluateJavascript(
        source: 'window.__kiFillNew ? window.__kiFillNew(${jsonEncode(pass)}) : 0;');
    return r is num ? r.toInt() : 0;
  }
}
