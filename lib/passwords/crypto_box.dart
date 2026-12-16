import 'dart:convert';
import 'dart:isolate';
import 'dart:math';

import 'package:cryptography/cryptography.dart';

/// Mã hóa AES-256-GCM (có xác thực – sửa 1 byte là giải mã báo lỗi).
class CryptoBox {
  static final _aes = AesGcm.with256bits();

  static List<int> randomBytes(int n) {
    final r = Random.secure();
    return List<int>.generate(n, (_) => r.nextInt(256));
  }

  static Future<Map<String, String>> encrypt(String clear, List<int> key) async {
    final box = await _aes.encrypt(utf8.encode(clear),
        secretKey: SecretKey(key), nonce: _aes.newNonce());
    return {
      'n': base64Encode(box.nonce),
      'm': base64Encode(box.mac.bytes),
      'c': base64Encode(box.cipherText),
    };
  }

  /// Ném [SecretBoxAuthenticationError] nếu sai khóa hoặc dữ liệu bị sửa.
  static Future<String> decrypt(Map<String, dynamic> j, List<int> key) async {
    final box = SecretBox(
      base64Decode(j['c'] as String),
      nonce: base64Decode(j['n'] as String),
      mac: Mac(base64Decode(j['m'] as String)),
    );
    return utf8.decode(await _aes.decrypt(box, secretKey: SecretKey(key)));
  }

  static const pbkdf2Iterations = 310000; // theo khuyến nghị OWASP cho PBKDF2-SHA256

  /// Sinh khóa 256-bit từ mật khẩu đồng bộ (chạy ở isolate riêng để app không bị đứng).
  static Future<List<int>> deriveKey(String passphrase, List<int> salt,
      {int iterations = pbkdf2Iterations}) {
    return Isolate.run(() async {
      final kdf = Pbkdf2.hmacSha256(iterations: iterations, bits: 256);
      final k = await kdf.deriveKeyFromPassword(password: passphrase, nonce: salt);
      return k.extractBytes();
    });
  }
}
