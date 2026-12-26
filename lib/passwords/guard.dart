import 'package:flutter/material.dart';
import 'package:local_auth/local_auth.dart';

/// Xác minh chủ máy trước khi hiện / sao chép / xuất mật khẩu
/// (Windows Hello, mã PIN, vân tay, khuôn mặt) – giống Chrome và Cốc Cốc.
class PasswordGuard {
  static final _auth = LocalAuthentication();
  static DateTime _okUntil = DateTime.fromMillisecondsSinceEpoch(0);

  static Future<bool> verify(BuildContext context, String reason) async {
    if (DateTime.now().isBefore(_okUntil)) return true;
    var supported = false;
    try {
      supported = await _auth.isDeviceSupported();
    } catch (_) {}
    if (supported) {
      try {
        final ok = await _auth.authenticate(localizedReason: reason);
        if (ok) _okUntil = DateTime.now().add(const Duration(minutes: 1));
        return ok;
      } catch (_) {
        // Lỗi nền tảng -> rơi xuống hộp thoại xác nhận bên dưới.
      }
    }
    if (!context.mounted) return false;
    // Máy chưa bật Windows Hello / khóa màn hình: chỉ hỏi xác nhận và nhắc bật.
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        icon: const Icon(Icons.lock_outline),
        title: const Text('Xác nhận'),
        content: Text('$reason\n\nMáy này chưa bật Windows Hello / khóa màn hình nên Kii '
            'không thể xác minh bạn. Nên bật để bảo vệ mật khẩu đã lưu '
            '(Windows: Cài đặt → Tài khoản → Tùy chọn đăng nhập).'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Tiếp tục')),
        ],
      ),
    );
    if (ok == true) _okUntil = DateTime.now().add(const Duration(minutes: 1));
    return ok == true;
  }
}
