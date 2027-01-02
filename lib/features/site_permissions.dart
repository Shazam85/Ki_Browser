import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../platform/web_keyboard.dart';

/// Hỏi người dùng khi trang web xin quyền (vị trí, micrô, camera, thông báo…) trên Windows.
/// Câu trả lời được nhớ theo từng trang; xóa ở Cài đặt → "Quyền đã cấp cho trang web".
class SitePermissions {
  static const _key = 'site_permissions';
  static bool _asking = false;

  static String? _label(PermissionResourceType r) => switch (r.toNativeValue()) {
        1 => 'dùng micrô',
        2 => 'dùng camera',
        3 => 'biết vị trí của bạn',
        4 => 'gửi thông báo',
        6 => 'đọc bộ nhớ tạm (clipboard)',
        7 => 'tải xuống nhiều tệp',
        8 => 'đọc và sửa tệp trên máy',
        10 => 'xem phông chữ trên máy',
        11 => 'dùng thiết bị MIDI',
        12 => 'quản lý cửa sổ trên màn hình',
        _ => null,
      };

  static Map<String, dynamic> _read(SharedPreferences p) {
    try {
      return jsonDecode(p.getString(_key) ?? '{}') as Map<String, dynamic>;
    } catch (_) {
      return {};
    }
  }

  static Future<void> clear() async => (await SharedPreferences.getInstance()).remove(_key);

  /// Luôn trả lời (không bao giờ null); không chắc thì từ chối.
  static Future<PermissionResponse> ask(BuildContext context, PermissionRequest req,
      {required bool visible, required bool remember}) async {
    PermissionResponse answer(PermissionResponseAction a) =>
        PermissionResponse(action: a);
    final deny = answer(PermissionResponseAction.DENY);
    if (req.resources.isEmpty) return deny;
    final native = req.resources.first.toNativeValue();
    // Tự phát media, cảm biến: theo mặc định của Chromium, không hỏi.
    if (native == 5 || native == 9) return answer(PermissionResponseAction.PROMPT);
    final label = _label(req.resources.first);
    if (label == null) return deny;
    final site = req.origin.host.isEmpty ? req.origin.toString() : req.origin.host;
    final id = '${req.origin.scheme}://$site:${req.origin.port}|$native';
    final prefs = await SharedPreferences.getInstance();
    final saved = _read(prefs)[id];
    if (saved is bool) {
      return saved ? answer(PermissionResponseAction.GRANT) : deny;
    }
    if (!visible || _asking || !context.mounted) return deny;
    _asking = true;
    WebKeyboard.focusKii(); // để Esc / Enter dùng được trong hộp thoại
    try {
      final ok = await showDialog<bool>(
        context: context,
        builder: (d) => AlertDialog(
          icon: const Icon(Icons.privacy_tip_outlined),
          title: Text('$site muốn $label'),
          content: const Text('Chỉ cho phép nếu bạn tin trang này.'),
          actions: [
            TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Chặn')),
            FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Cho phép')),
          ],
        ),
      );
      if (ok != null && remember) {
        await prefs.setString(_key, jsonEncode(_read(prefs)..[id] = ok));
      }
      return ok == true ? answer(PermissionResponseAction.GRANT) : deny;
    } finally {
      _asking = false;
    }
  }
}
