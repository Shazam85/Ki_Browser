import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_web_auth_2/flutter_web_auth_2.dart';
import 'package:url_launcher/url_launcher.dart';

/// Nhà cung cấp tài khoản.
enum AuthProvider {
  google('Google'),
  microsoft('Microsoft');

  const AuthProvider(this.label);
  final String label;
}

/// Mã ứng dụng OAuth – KHÔNG ghi vào mã nguồn. Truyền lúc build:
///   flutter build windows --dart-define=KI_GOOGLE_CLIENT_ID=... (xem HUONG_DAN_DANG_NHAP.md)
class OAuthConfig {
  static const googleClientId = String.fromEnvironment('KI_GOOGLE_CLIENT_ID');
  // Với loại "Ứng dụng máy tính", Google vẫn cấp "client secret" nhưng tự
  // Google ghi rõ nó không phải bí mật thật. Vẫn để trong GitHub Secrets.
  static const googleClientSecret = String.fromEnvironment('KI_GOOGLE_CLIENT_SECRET');
  static const microsoftClientId = String.fromEnvironment('KI_MS_CLIENT_ID');

  /// iPhone/iPad: Google cấp riêng mã ứng dụng loại "iOS" (không có secret).
  static const googleIosClientId = String.fromEnvironment('KI_GOOGLE_IOS_CLIENT_ID');

  /// Bundle ID của app iOS (dùng cho địa chỉ quay về msauth.<bundle>://auth của Microsoft).
  static const iosBundleId =
      String.fromEnvironment('KI_IOS_BUNDLE_ID', defaultValue: 'com.tenban.kibrowser');

  static String get googleId => Platform.isIOS ? googleIosClientId : googleClientId;

  static bool configured(AuthProvider p) => switch (p) {
        AuthProvider.google => googleId.isNotEmpty,
        AuthProvider.microsoft => microsoftClientId.isNotEmpty,
      };

  /// iOS dùng ASWebAuthenticationSession (cửa sổ đăng nhập an toàn của Apple),
  /// các nền tảng khác dùng trình duyệt hệ thống + địa chỉ loopback.
  static bool get platformSupported => true;
}

class Account {
  Account({
    required this.provider,
    required this.email,
    required this.name,
    this.picture,
  });

  final AuthProvider provider;
  final String email;
  final String name;
  final String? picture;

  Map<String, dynamic> toJson() =>
      {'p': provider.name, 'e': email, 'n': name, 'pic': picture};

  factory Account.fromJson(Map<String, dynamic> j) => Account(
        provider: AuthProvider.values.byName(j['p'] as String),
        email: j['e'] as String? ?? '',
        name: j['n'] as String? ?? '',
        picture: j['pic'] as String?,
      );
}

class AuthException implements Exception {
  AuthException(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Đăng nhập OAuth 2.0 (Authorization Code + PKCE) bằng trình duyệt hệ thống
/// và địa chỉ "loopback" (http://127.0.0.1:cổng) – cách Google và Microsoft
/// khuyến nghị cho ứng dụng cài trên máy. Token được lưu mã hóa
/// (Windows Credential/DPAPI, Android Keystore).
class AuthService extends ChangeNotifier {
  final _store = const FlutterSecureStorage();
  Account? account;
  String? _accessToken;
  DateTime _expiry = DateTime.fromMillisecondsSinceEpoch(0);
  String? _refreshToken;
  HttpServer? _pending;

  bool get signedIn => account != null;

  static const _scopesGoogle =
      'openid email profile https://www.googleapis.com/auth/drive.appdata';
  static const _scopesMs = 'openid profile email offline_access User.Read Files.ReadWrite.AppFolder';

  Future<void> load() async {
    try {
      final a = await _store.read(key: 'ki_account');
      _refreshToken = await _store.read(key: 'ki_refresh');
      if (a != null && _refreshToken != null) {
        account = Account.fromJson(jsonDecode(a) as Map<String, dynamic>);
      }
    } catch (e) {
      debugPrint('Kii auth load: $e');
    }
  }

  // ------------------------------------------------------------ sign in
  Future<Account> signIn(AuthProvider p) async {
    if (!OAuthConfig.configured(p)) {
      throw AuthException('Bản Kii này chưa được cấu hình mã ứng dụng ${p.label}. '
          'Xem HUONG_DAN_DANG_NHAP.md để tạo và thêm vào GitHub Secrets.');
    }
    if (!OAuthConfig.platformSupported) {
      throw AuthException('Đăng nhập trên iPhone/iPad sẽ có ở bản sau.');
    }
    await _pending?.close(force: true);
    if (Platform.isIOS) return _signInIOS(p);

    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    _pending = server;
    final port = server.port;
    // Microsoft yêu cầu "localhost"; trình duyệt có thể thử IPv6 trước -> nghe cả ::1.
    HttpServer? server6;
    try {
      server6 = await HttpServer.bind(InternetAddress.loopbackIPv6, port);
    } catch (_) {}

    final redirect = p == AuthProvider.google
        ? 'http://127.0.0.1:$port'
        : 'http://localhost:$port';
    final verifier = _randomString(64);
    final challenge = base64UrlEncode(sha256.convert(ascii.encode(verifier)).bytes)
        .replaceAll('=', '');
    final state = _randomString(24);

    final authUrl = p == AuthProvider.google
        ? Uri.https('accounts.google.com', '/o/oauth2/v2/auth', {
            'client_id': OAuthConfig.googleClientId,
            'redirect_uri': redirect,
            'response_type': 'code',
            'scope': _scopesGoogle,
            'code_challenge': challenge,
            'code_challenge_method': 'S256',
            'state': state,
            'access_type': 'offline',
            'prompt': 'consent select_account',
          })
        : Uri.https('login.microsoftonline.com', '/common/oauth2/v2.0/authorize', {
            'client_id': OAuthConfig.microsoftClientId,
            'redirect_uri': redirect,
            'response_type': 'code',
            'response_mode': 'query',
            'scope': _scopesMs,
            'code_challenge': challenge,
            'code_challenge_method': 'S256',
            'state': state,
            'prompt': 'select_account',
          });

    final completer = Completer<Map<String, String>>();
    void handle(HttpRequest req) {
      final q = req.uri.queryParameters;
      if (!q.containsKey('code') && !q.containsKey('error')) {
        req.response
          ..statusCode = 404
          ..close();
        return;
      }
      final ok = q['state'] == state && q.containsKey('code');
      req.response
        ..headers.contentType = ContentType.html
        ..write(_resultPage(ok))
        ..close();
      if (!completer.isCompleted) completer.complete(q);
    }

    server.listen(handle);
    server6?.listen(handle);

    try {
      if (!await launchUrl(authUrl, mode: LaunchMode.externalApplication)) {
        throw AuthException('Không mở được trình duyệt để đăng nhập.');
      }
      final q = await completer.future.timeout(const Duration(minutes: 5),
          onTimeout: () => throw AuthException('Hết thời gian chờ đăng nhập (5 phút).'));
      if (q['error'] != null) {
        throw AuthException('Đăng nhập bị hủy hoặc lỗi: ${q['error_description'] ?? q['error']}');
      }
      if (q['state'] != state) throw AuthException('Phản hồi đăng nhập không hợp lệ.');

      final tok = await _tokenRequest(p, {
        'grant_type': 'authorization_code',
        'code': q['code']!,
        'redirect_uri': redirect,
        'code_verifier': verifier,
      });
      _saveTokens(tok);
      account = await _fetchProfile(p);
      await _store.write(key: 'ki_account', value: jsonEncode(account!.toJson()));
      notifyListeners();
      return account!;
    } finally {
      await server.close(force: true);
      await server6?.close(force: true);
      _pending = null;
    }
  }

  /// iPhone/iPad: ASWebAuthenticationSession. Địa chỉ quay về:
  /// - Google:    com.googleusercontent.apps.<mã>:/oauthredirect
  /// - Microsoft: msauth.<bundle id>://auth
  Future<Account> _signInIOS(AuthProvider p) async {
    final verifier = _randomString(64);
    final challenge = base64UrlEncode(sha256.convert(ascii.encode(verifier)).bytes)
        .replaceAll('=', '');
    final state = _randomString(24);
    late final String scheme, redirect;
    late final Uri authUrl;
    if (p == AuthProvider.google) {
      final prefix = OAuthConfig.googleIosClientId.replaceAll('.apps.googleusercontent.com', '');
      scheme = 'com.googleusercontent.apps.$prefix';
      redirect = '$scheme:/oauthredirect';
      authUrl = Uri.https('accounts.google.com', '/o/oauth2/v2/auth', {
        'client_id': OAuthConfig.googleIosClientId,
        'redirect_uri': redirect,
        'response_type': 'code',
        'scope': _scopesGoogle,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
        'state': state,
        'access_type': 'offline',
        'prompt': 'consent select_account',
      });
    } else {
      scheme = 'msauth.${OAuthConfig.iosBundleId}';
      redirect = '$scheme://auth';
      authUrl = Uri.https('login.microsoftonline.com', '/common/oauth2/v2.0/authorize', {
        'client_id': OAuthConfig.microsoftClientId,
        'redirect_uri': redirect,
        'response_type': 'code',
        'response_mode': 'query',
        'scope': _scopesMs,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
        'state': state,
        'prompt': 'select_account',
      });
    }
    final String result;
    try {
      result = await FlutterWebAuth2.authenticate(url: authUrl.toString(), callbackUrlScheme: scheme);
    } catch (e) {
      throw AuthException('Đăng nhập bị hủy hoặc lỗi: $e');
    }
    final q = Uri.parse(result).queryParameters;
    if (q['error'] != null) {
      throw AuthException('Đăng nhập bị hủy hoặc lỗi: ${q['error_description'] ?? q['error']}');
    }
    if (q['state'] != state || q['code'] == null) {
      throw AuthException('Phản hồi đăng nhập không hợp lệ.');
    }
    final tok = await _tokenRequest(p, {
      'grant_type': 'authorization_code',
      'code': q['code']!,
      'redirect_uri': redirect,
      'code_verifier': verifier,
    });
    _saveTokens(tok);
    account = await _fetchProfile(p);
    await _store.write(key: 'ki_account', value: jsonEncode(account!.toJson()));
    notifyListeners();
    return account!;
  }

  Future<void> signOut() async {
    account = null;
    _accessToken = null;
    _refreshToken = null;
    await _store.delete(key: 'ki_account');
    await _store.delete(key: 'ki_refresh');
    notifyListeners();
  }

  /// Token truy cập còn hạn (tự làm mới khi cần).
  Future<String> accessToken() async {
    final a = account;
    if (a == null) throw AuthException('Chưa đăng nhập.');
    if (_accessToken != null && DateTime.now().isBefore(_expiry)) return _accessToken!;
    final rt = _refreshToken;
    if (rt == null) throw AuthException('Phiên đăng nhập đã hết, hãy đăng nhập lại.');
    final tok = await _tokenRequest(a.provider, {
      'grant_type': 'refresh_token',
      'refresh_token': rt,
      if (a.provider == AuthProvider.microsoft) 'scope': _scopesMs,
    });
    _saveTokens(tok);
    return _accessToken!;
  }

  void _saveTokens(Map<String, dynamic> tok) {
    _accessToken = tok['access_token'] as String?;
    final secs = (tok['expires_in'] as num?)?.toInt() ?? 3600;
    _expiry = DateTime.now().add(Duration(seconds: secs - 120));
    final rt = tok['refresh_token'] as String?;
    if (rt != null) {
      _refreshToken = rt;
      _store.write(key: 'ki_refresh', value: rt);
    }
  }

  Future<Map<String, dynamic>> _tokenRequest(AuthProvider p, Map<String, String> body) async {
    final url = p == AuthProvider.google
        ? Uri.https('oauth2.googleapis.com', '/token')
        : Uri.https('login.microsoftonline.com', '/common/oauth2/v2.0/token');
    final form = {
      ...body,
      'client_id': p == AuthProvider.google ? OAuthConfig.googleId : OAuthConfig.microsoftClientId,
      // Mã loại iOS không có secret; mã "Ứng dụng máy tính" (Windows/Android) có.
      if (p == AuthProvider.google && !Platform.isIOS && OAuthConfig.googleClientSecret.isNotEmpty)
        'client_secret': OAuthConfig.googleClientSecret,
    };
    final r = await Http.send('POST', url,
        body: Uri(queryParameters: form).query,
        contentType: 'application/x-www-form-urlencoded');
    final j = r.json;
    if (r.status != 200 || j is! Map<String, dynamic> || j['access_token'] == null) {
      if (body['grant_type'] == 'refresh_token' && r.status == 400) {
        await signOut(); // refresh token bị thu hồi / hết hạn
        throw AuthException('Phiên đăng nhập đã hết hạn, hãy đăng nhập lại.');
      }
      throw AuthException('Không lấy được token (${r.status}): ${r.body}');
    }
    return j;
  }

  Future<Account> _fetchProfile(AuthProvider p) async {
    final token = _accessToken!;
    if (p == AuthProvider.google) {
      final r = await Http.send(
          'GET', Uri.https('openidconnect.googleapis.com', '/v1/userinfo'),
          token: token);
      final j = r.json as Map<String, dynamic>;
      return Account(
        provider: p,
        email: j['email'] as String? ?? '',
        name: j['name'] as String? ?? (j['email'] as String? ?? 'Google'),
        picture: j['picture'] as String?,
      );
    }
    final r = await Http.send('GET', Uri.https('graph.microsoft.com', '/v1.0/me'), token: token);
    final j = r.json as Map<String, dynamic>;
    return Account(
      provider: p,
      email: (j['mail'] ?? j['userPrincipalName'] ?? '') as String,
      name: (j['displayName'] ?? 'Microsoft') as String,
    );
  }

  static String _randomString(int n) {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~';
    final r = Random.secure();
    return List.generate(n, (_) => chars[r.nextInt(chars.length)]).join();
  }

  static String _resultPage(bool ok) => '''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Kii</title><body style="font-family:Segoe UI,Arial;background:#0b1e4d;color:#fff;
display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
<div style="text-align:center"><div style="font-size:64px">${ok ? '✅' : '⚠️'}</div>
<h2>${ok ? 'Đăng nhập Kii thành công' : 'Đăng nhập chưa thành công'}</h2>
<p>Bạn có thể đóng trang này và quay lại Kii.</p></div></body></html>''';
}

/// Gọi HTTP đơn giản bằng dart:io (không cần thêm thư viện).
class HttpResult {
  HttpResult(this.status, this.body);
  final int status;
  final String body;
  dynamic get json {
    try {
      return jsonDecode(body);
    } catch (_) {
      return null;
    }
  }
}

class Http {
  static Future<HttpResult> send(
    String method,
    Uri url, {
    String? token,
    String? body,
    List<int>? bytes,
    String? contentType,
  }) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 20);
    try {
      final req = await client.openUrl(method, url);
      if (token != null) req.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
      if (contentType != null) req.headers.set(HttpHeaders.contentTypeHeader, contentType);
      final data = bytes ?? (body == null ? null : utf8.encode(body));
      if (data != null) {
        req.contentLength = data.length;
        req.add(data);
      } else if (method != 'GET') {
        req.contentLength = 0;
      }
      final res = await req.close().timeout(const Duration(seconds: 60));
      final text = await res.transform(utf8.decoder).join();
      return HttpResult(res.statusCode, text);
    } finally {
      client.close();
    }
  }
}
