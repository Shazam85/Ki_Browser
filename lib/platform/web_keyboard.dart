import 'dart:io' show Platform;

import 'package:flutter/gestures.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

import 'webview_env.dart';

/// Windows: WebView2 là một cửa sổ riêng và giữ luôn bàn phím sau khi bấm vào trang web.
/// Không trả lại thì chữ gõ ở thanh địa chỉ rơi vào trang web, phím tắt của Kii mất tác dụng.
///
/// - bấm ra ngoài trang web, hoặc một ô nhập của Kii được chọn -> lấy lại bàn phím;
/// - phím tắt bấm khi đang ở trong trang -> plugin gửi qua kênh `kii/keys` (KI_PATCHES.md mục 8).
class WebKeyboard {
  static void Function(SingleActivator key)? onShortcut;
  static String _title = '';

  static MethodChannel? get _env {
    final e = kiWebViewEnvironment;
    return e == null ? null : MethodChannel('com.pichillilorenzo/flutter_webview_environment_${e.id}');
  }

  static void init() {
    if (!Platform.isWindows) return;
    const MethodChannel('kii/keys').setMethodCallHandler((call) async {
      final a = call.arguments as Map;
      final vk = a['vk'] as int;
      final key = vk == 9
          ? LogicalKeyboardKey.tab
          // Chữ cái: mã phím ảo là chữ hoa, LogicalKeyboardKey dùng chữ thường. Chữ số trùng nhau.
          : LogicalKeyboardKey(vk >= 0x41 && vk <= 0x5A ? vk + 32 : vk);
      onShortcut?.call(SingleActivator(key, control: true, shift: a['shift'] == true));
    });
    GestureBinding.instance.pointerRouter.addGlobalRoute((e) {
      if (e is! PointerDownEvent) return;
      final hit = HitTestResult();
      WidgetsBinding.instance.hitTestInView(hit, e.position, e.viewId);
      if (!hit.path.any((h) => h.target is TextureBox)) focusKii();
    });
    FocusManager.instance.addListener(() {
      final c = FocusManager.instance.primaryFocus?.context;
      if (c?.findAncestorStateOfType<EditableTextState>() != null || c?.widget is EditableText) focusKii();
    });
  }

  static void focusKii() => _call('kiFocusFlutter');

  /// Tên cửa sổ trên thanh tác vụ: "Tiêu đề trang – Kii".
  static void setTitle(String page) {
    final t = page.isEmpty ? 'Kii' : '$page – Kii';
    if (!Platform.isWindows || t == _title) return;
    _title = t;
    _call('kiSetTitle', t);
  }

  static void _call(String m, [Object? a]) =>
      _env?.invokeMethod(m, a).catchError((Object e) => debugPrint('Kii $m: $e'));
}
