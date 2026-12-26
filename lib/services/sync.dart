import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../browser_state.dart';
import 'auth.dart';

const _fileName = 'ki_sync.json';

/// Dùng chung toàn app (khởi tạo trong main).
late final AuthService kiAuth;
late final SyncService kiSync;

/// Nơi lưu file đồng bộ trên đám mây của chính người dùng.
abstract class CloudStore {
  Future<String?> read();
  Future<void> write(String json);

  static CloudStore of(AuthService auth, {String fileName = _fileName}) =>
      auth.account!.provider == AuthProvider.google
          ? _GoogleDriveStore(auth, fileName)
          : _OneDriveStore(auth, fileName);
}

/// Google Drive – thư mục ẩn "appDataFolder": chỉ Kii đọc/ghi được, không lẫn
/// với file của bạn và Kii cũng không xem được file khác trong Drive.
class _GoogleDriveStore implements CloudStore {
  _GoogleDriveStore(this.auth, this.fileName);
  final AuthService auth;
  final String fileName;
  String? _id;

  Future<String?> _fileId(String token) async {
    if (_id != null) return _id;
    final r = await Http.send(
        'GET',
        Uri.https('www.googleapis.com', '/drive/v3/files', {
          'spaces': 'appDataFolder',
          'q': "name = '$fileName'",
          'fields': 'files(id)',
        }),
        token: token);
    if (r.status != 200) throw AuthException('Google Drive lỗi ${r.status}: ${r.body}');
    final files = (r.json as Map<String, dynamic>)['files'] as List;
    _id = files.isEmpty ? null : (files.first as Map<String, dynamic>)['id'] as String;
    return _id;
  }

  @override
  Future<String?> read() async {
    final token = await auth.accessToken();
    final id = await _fileId(token);
    if (id == null) return null;
    final r = await Http.send(
        'GET', Uri.https('www.googleapis.com', '/drive/v3/files/$id', {'alt': 'media'}),
        token: token);
    if (r.status == 404) {
      _id = null;
      return null;
    }
    if (r.status != 200) throw AuthException('Google Drive lỗi ${r.status}');
    return r.body;
  }

  @override
  Future<void> write(String json) async {
    final token = await auth.accessToken();
    final id = await _fileId(token);
    if (id != null) {
      final r = await Http.send('PATCH',
          Uri.https('www.googleapis.com', '/upload/drive/v3/files/$id', {'uploadType': 'media'}),
          token: token, body: json, contentType: 'application/json; charset=utf-8');
      if (r.status == 200) return;
      if (r.status != 404) throw AuthException('Google Drive lỗi ${r.status}: ${r.body}');
      _id = null;
    }
    const boundary = 'ki_sync_boundary_7f3a';
    final meta = jsonEncode({
      'name': fileName,
      'parents': ['appDataFolder'],
    });
    final body = '--$boundary\r\n'
        'Content-Type: application/json; charset=UTF-8\r\n\r\n$meta\r\n'
        '--$boundary\r\n'
        'Content-Type: application/json; charset=UTF-8\r\n\r\n$json\r\n'
        '--$boundary--';
    final r = await Http.send('POST',
        Uri.https('www.googleapis.com', '/upload/drive/v3/files',
            {'uploadType': 'multipart', 'fields': 'id'}),
        token: token, body: body, contentType: 'multipart/related; boundary=$boundary');
    if (r.status != 200) throw AuthException('Google Drive lỗi ${r.status}: ${r.body}');
    _id = (r.json as Map<String, dynamic>)['id'] as String?;
  }
}

/// OneDrive – thư mục "Ứng dụng/Ki" (quyền Files.ReadWrite.AppFolder).
class _OneDriveStore implements CloudStore {
  _OneDriveStore(this.auth, this.fileName);
  final AuthService auth;
  final String fileName;

  Uri get _url =>
      Uri.https('graph.microsoft.com', '/v1.0/me/drive/special/approot:/$fileName:/content');

  @override
  Future<String?> read() async {
    final r = await Http.send('GET', _url, token: await auth.accessToken());
    if (r.status == 404) return null;
    if (r.status != 200) throw AuthException('OneDrive lỗi ${r.status}: ${r.body}');
    return r.body;
  }

  @override
  Future<void> write(String json) async {
    final r = await Http.send('PUT', _url,
        token: await auth.accessToken(), body: json, contentType: 'application/json');
    if (r.status != 200 && r.status != 201) {
      throw AuthException('OneDrive lỗi ${r.status}: ${r.body}');
    }
  }
}

enum SyncStatus { off, syncing, ok, error }

/// Đồng bộ cài đặt, Yêu thích, liên kết nhanh, Bộ sưu tập, thanh bên... giữa các máy.
///
/// - Thay đổi trên máy này được đẩy lên sau vài giây.
/// - Khi mở Kii và mỗi 10 phút: tải bản trên mây về. Nếu máy này không có thay đổi
///   chưa đẩy thì lấy nguyên bản trên mây (kể cả những mục đã xóa ở máy khác);
///   nếu cả hai bên cùng thay đổi thì gộp lại (danh sách cộng dồn, cài đặt giữ của máy này).
class SyncService extends ChangeNotifier {
  SyncService(this.auth, this.state) {
    state.onSyncableChange = _markDirty;
    auth.addListener(_onAuthChanged);
  }

  final AuthService auth;
  final BrowserState state;
  SyncStatus status = SyncStatus.off;
  String? error;
  DateTime? lastSync;
  Timer? _debounce;
  Timer? _periodic;
  bool _running = false;
  bool _again = false;
  SharedPreferences? _prefs;

  Future<void> start() async {
    _prefs = await SharedPreferences.getInstance();
    final t = _prefs!.getInt('sync_time');
    if (t != null) lastSync = DateTime.fromMillisecondsSinceEpoch(t);
    _onAuthChanged();
  }

  void _onAuthChanged() {
    _periodic?.cancel();
    if (auth.signedIn) {
      _periodic = Timer.periodic(const Duration(minutes: 10), (_) => syncNow());
      syncNow();
    } else {
      status = SyncStatus.off;
      notifyListeners();
    }
  }

  /// Đồng bộ sau vài giây (gộp nhiều thay đổi liên tiếp).
  void schedule() {
    if (!auth.signedIn) return;
    _debounce?.cancel();
    _debounce = Timer(const Duration(seconds: 4), syncNow);
  }

  /// Bước đồng bộ thêm (mật khẩu) chạy sau phần cài đặt.
  Future<void> Function()? extraSync;

  void _markDirty() {
    _prefs?.setBool('sync_dirty', true);
    if (!auth.signedIn) return;
    _debounce?.cancel();
    _debounce = Timer(const Duration(seconds: 4), syncNow);
  }

  Future<void> syncNow() async {
    if (!auth.signedIn) return;
    if (_running) {
      _again = true;
      return;
    }
    _running = true;
    status = SyncStatus.syncing;
    error = null;
    notifyListeners();
    try {
      final p = _prefs ??= await SharedPreferences.getInstance();
      final store = CloudStore.of(auth);
      final account = auth.account!.email;
      // Lần đầu đồng bộ với tài khoản này (máy mới, hoặc vừa đổi tài khoản): luôn GỘP dữ liệu
      // trên máy với dữ liệu trên mây, không ghi đè dữ liệu trên máy.
      final firstForAccount = p.getString('sync_account') != account;
      final dirty = (p.getBool('sync_dirty') ?? true) || firstForAccount;
      // Đổi sang tài khoản khác -> coi như lần đầu với tài khoản đó.
      final lastSeen = p.getString('sync_account') == account ? p.getString('sync_seen') : null;

      final raw = await store.read();
      Map<String, dynamic>? remote;
      if (raw != null && raw.trim().isNotEmpty) {
        try {
          remote = jsonDecode(raw) as Map<String, dynamic>;
        } catch (_) {
          remote = null; // file hỏng -> ghi đè bằng bản của máy này
        }
      }
      final remoteStamp = remote?['updatedAt'] as String?;
      if (remote != null) state.readRemoteDevices(remote);
      // Tab đang mở thay đổi liên tục nên không đẩy ngay; chỉ gửi kèm khi đồng bộ định kỳ.
      var push = dirty || remote == null || state.tabsChangedSinceSync || state.sentChanged;

      if (remote != null && remoteStamp != lastSeen) {
        // Máy khác đã cập nhật.
        state.applySync(remote, merge: dirty, keepLocalSettings: dirty && lastSeen != null);
        if (dirty) push = true;
      }

      var seen = remoteStamp;
      if (push) {
        final data = state.exportSync();
        seen = DateTime.now().toUtc().toIso8601String();
        data['updatedAt'] = seen;
        await store.write(jsonEncode(data));
        state.markSyncPushed();
      }
      await p.setString('sync_account', account);
      if (seen != null) await p.setString('sync_seen', seen);
      await p.setBool('sync_dirty', false);
      final extra = extraSync;
      if (extra != null) await extra();
      lastSync = DateTime.now();
      await p.setInt('sync_time', lastSync!.millisecondsSinceEpoch);
      status = SyncStatus.ok;
    } catch (e) {
      status = SyncStatus.error;
      error = '$e';
      debugPrint('Kii sync: $e');
    } finally {
      _running = false;
      notifyListeners();
    }
    if (_again) {
      _again = false;
      unawaited(syncNow());
    }
  }

  @override
  void dispose() {
    _debounce?.cancel();
    _periodic?.cancel();
    auth.removeListener(_onAuthChanged);
    super.dispose();
  }
}
