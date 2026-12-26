import 'dart:convert';

import 'package:cryptography/cryptography.dart' show SecretBoxAuthenticationError;
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../services/auth.dart';
import '../services/sync.dart';
import 'crypto_box.dart';
import 'vault.dart';

const _pwFile = 'ki_passwords.json';

enum PwSyncState { off, needsPassphrase, syncing, ok, error }

/// Đồng bộ mật khẩu MÃ HÓA ĐẦU-CUỐI (giống "Mã hóa bằng cụm mật khẩu đồng bộ" của Chrome):
/// file trên Drive/OneDrive chỉ chứa dữ liệu đã mã hóa AES-256-GCM bằng khóa sinh ra từ
/// "mật khẩu đồng bộ" của bạn. Google/Microsoft và bất kỳ ai lấy được file đều không đọc được.
class PasswordSync extends ChangeNotifier {
  PasswordSync(this.auth, this.vault);

  final AuthService auth;
  final PasswordVault vault;
  final _secure = const FlutterSecureStorage();
  SharedPreferences? _prefs;

  bool enabled = false;
  PwSyncState state = PwSyncState.off;
  String? error;
  DateTime? lastSync;
  List<int>? _key;
  String? _salt;

  Future<void> load() async {
    final p = _prefs = await SharedPreferences.getInstance();
    enabled = p.getBool('pw_sync_on') ?? false;
    try {
      final k = await _secure.read(key: 'ki_pw_sync_key');
      _key = k == null ? null : base64Decode(k);
      _salt = await _secure.read(key: 'ki_pw_sync_salt');
    } catch (_) {}
    if (enabled && _key == null) state = PwSyncState.needsPassphrase;
    if (enabled && _key != null) state = PwSyncState.ok;
    if (!enabled) state = PwSyncState.off;
  }

  CloudStore get _store => CloudStore.of(auth, fileName: _pwFile);

  /// Trên mây đã có bản mật khẩu (tạo từ máy khác) chưa?
  Future<bool> remoteExists() async => (await _store.read()) != null;

  /// Bật lần đầu: đặt mật khẩu đồng bộ mới và tải kho mật khẩu lên.
  Future<void> enableWithNewPassphrase(String passphrase) async {
    final salt = CryptoBox.randomBytes(16);
    final key = await CryptoBox.deriveKey(passphrase, salt);
    // Gộp bản cũ trên mây (nếu đổi mật khẩu đồng bộ và vẫn mở được bằng khóa cũ).
    if (_key != null) {
      try {
        final old = await _readRemote(_key!);
        if (old != null) await vault.mergeFrom(old);
      } catch (_) {}
    }
    await _setKey(key, base64Encode(salt));
    await _upload();
    await _setEnabled(true);
    state = PwSyncState.ok;
    lastSync = DateTime.now();
    notifyListeners();
  }

  /// Bật trên máy thứ hai: nhập đúng mật khẩu đồng bộ đã đặt ở máy đầu.
  /// Trả về false nếu sai mật khẩu.
  Future<bool> enableWithExistingPassphrase(String passphrase) async {
    final raw = await _store.read();
    if (raw == null) {
      await enableWithNewPassphrase(passphrase);
      return true;
    }
    final j = jsonDecode(raw) as Map<String, dynamic>;
    final salt = base64Decode(j['s'] as String);
    final key = await CryptoBox.deriveKey(passphrase, salt,
        iterations: (j['i'] as num?)?.toInt() ?? CryptoBox.pbkdf2Iterations);
    try {
      await CryptoBox.decrypt(j, key);
    } on SecretBoxAuthenticationError {
      return false;
    }
    await _setKey(key, j['s'] as String);
    await _setEnabled(true);
    await sync();
    return true;
  }

  Future<void> disable() async {
    await _setEnabled(false);
    _key = null;
    _salt = null;
    await _secure.delete(key: 'ki_pw_sync_key');
    await _secure.delete(key: 'ki_pw_sync_salt');
    state = PwSyncState.off;
    notifyListeners();
  }

  Future<void> _setEnabled(bool v) async {
    enabled = v;
    await _prefs?.setBool('pw_sync_on', v);
    await _prefs?.setString('pw_sync_account', auth.account?.email ?? '');
  }

  Future<void> _setKey(List<int> key, String salt) async {
    _key = key;
    _salt = salt;
    await _secure.write(key: 'ki_pw_sync_key', value: base64Encode(key));
    await _secure.write(key: 'ki_pw_sync_salt', value: salt);
  }

  Future<List<PasswordEntry>?> _readRemote(List<int> key) async {
    final raw = await _store.read();
    if (raw == null) return null;
    final j = jsonDecode(raw) as Map<String, dynamic>;
    final list = jsonDecode(await CryptoBox.decrypt(j, key)) as List;
    return [for (final e in list) PasswordEntry.fromJson(e as Map<String, dynamic>)];
  }

  String _canonical(List<PasswordEntry> l) =>
      jsonEncode([for (final e in [...l]..sort((a, b) => a.id.compareTo(b.id))) e.toJson()]);

  Future<void> _upload() async {
    final enc = await CryptoBox.encrypt(_canonical(vault.rawEntries), _key!);
    await _store.write(jsonEncode({
      'v': 1,
      'kdf': 'pbkdf2-sha256',
      'i': CryptoBox.pbkdf2Iterations,
      's': _salt,
      ...enc,
      'updatedAt': DateTime.now().toUtc().toIso8601String(),
    }));
  }

  /// Chạy trong mỗi lần đồng bộ của SyncService. Không ném lỗi ra ngoài.
  Future<void> sync() async {
    if (!enabled || !auth.signedIn) return;
    if (_prefs?.getString('pw_sync_account') != auth.account!.email) {
      await disable(); // đã đổi sang tài khoản khác
      return;
    }
    final key = _key;
    if (key == null) {
      state = PwSyncState.needsPassphrase;
      notifyListeners();
      return;
    }
    state = PwSyncState.syncing;
    error = null;
    notifyListeners();
    try {
      final raw = await _store.read();
      if (raw == null) {
        await _upload();
      } else {
        final j = jsonDecode(raw) as Map<String, dynamic>;
        if (j['s'] != _salt) {
          // Mật khẩu đồng bộ đã được đổi trên máy khác.
          state = PwSyncState.needsPassphrase;
          notifyListeners();
          return;
        }
        final list = jsonDecode(await CryptoBox.decrypt(j, key)) as List;
        final remote = [for (final e in list) PasswordEntry.fromJson(e as Map<String, dynamic>)];
        await vault.mergeFrom(remote);
        if (_canonical(vault.rawEntries) != _canonical(remote)) await _upload();
      }
      state = PwSyncState.ok;
      lastSync = DateTime.now();
    } on SecretBoxAuthenticationError {
      state = PwSyncState.needsPassphrase;
    } catch (e) {
      state = PwSyncState.error;
      error = '$e';
      debugPrint('Kii password sync: $e');
    }
    notifyListeners();
  }
}

late final PasswordSync kiPwSync;
