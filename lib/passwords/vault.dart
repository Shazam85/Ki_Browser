import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:crypto/crypto.dart' show sha1;
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'crypto_box.dart';

/// Một mật khẩu đã lưu (hoặc một trang "Không bao giờ lưu" khi [blocked]).
class PasswordEntry {
  PasswordEntry({
    String? id,
    required this.origin,
    this.username = '',
    this.password = '',
    this.note = '',
    this.blocked = false,
    this.deleted = false,
    int? created,
    int? updated,
    this.lastUsed = 0,
  })  : id = id ?? _newId(),
        created = created ?? DateTime.now().millisecondsSinceEpoch,
        updated = updated ?? DateTime.now().millisecondsSinceEpoch;

  final String id;
  String origin; // https://accounts.google.com
  String username;
  String password;
  String note;
  bool blocked;
  bool deleted; // "bia mộ" để việc xóa được đồng bộ sang máy khác
  final int created;
  int updated;
  int lastUsed;

  String get host => Uri.tryParse(origin)?.host ?? origin;

  void touch() => updated = DateTime.now().millisecondsSinceEpoch;

  Map<String, dynamic> toJson() => {
        'id': id,
        'o': origin,
        'u': username,
        'p': password,
        if (note.isNotEmpty) 'n': note,
        if (blocked) 'b': true,
        if (deleted) 'd': true,
        'c': created,
        't': updated,
        'l': lastUsed,
      };

  factory PasswordEntry.fromJson(Map<String, dynamic> j) => PasswordEntry(
        id: j['id'] as String?,
        origin: j['o'] as String? ?? '',
        username: j['u'] as String? ?? '',
        password: j['p'] as String? ?? '',
        note: j['n'] as String? ?? '',
        blocked: j['b'] as bool? ?? false,
        deleted: j['d'] as bool? ?? false,
        created: (j['c'] as num?)?.toInt(),
        updated: (j['t'] as num?)?.toInt(),
        lastUsed: (j['l'] as num?)?.toInt() ?? 0,
      );

  static String _newId() {
    final r = Random.secure();
    return List.generate(16, (_) => r.nextInt(256).toRadixString(16).padLeft(2, '0')).join();
  }
}

/// Chuẩn hóa địa chỉ trang về "origin" (giao thức + tên miền + cổng).
String? originOf(String url) {
  final u = Uri.tryParse(url.trim());
  if (u == null || !u.hasScheme || u.host.isEmpty) return null;
  if (u.scheme != 'https' && u.scheme != 'http') return null;
  return u.origin;
}

/// Trình quản lý mật khẩu của Kii – giống Chrome / Cốc Cốc:
/// mật khẩu được mã hóa AES-256-GCM, khóa giữ trong kho bảo mật của hệ điều hành.
class PasswordVault extends ChangeNotifier {
  final _secure = const FlutterSecureStorage();
  SharedPreferences? _prefs;
  List<int>? _key;
  bool loaded = false;
  String? loadError;

  final List<PasswordEntry> _all = [];

  /// Đề nghị lưu mật khẩu khi đăng nhập.
  bool offerToSave = true;

  /// Tự điền tên đăng nhập và mật khẩu khi mở trang đăng nhập.
  bool autoFill = true;

  /// Gọi khi dữ liệu thay đổi (để đồng bộ).
  VoidCallback? onChanged;

  List<PasswordEntry> get passwords =>
      _all.where((e) => !e.deleted && !e.blocked).toList()
        ..sort((a, b) => a.host.compareTo(b.host) != 0
            ? a.host.compareTo(b.host)
            : a.username.compareTo(b.username));

  List<PasswordEntry> get blockedSites =>
      _all.where((e) => !e.deleted && e.blocked).toList();

  /// Toàn bộ, kể cả mục đã xóa (dùng cho đồng bộ).
  List<PasswordEntry> get rawEntries => List.unmodifiable(_all);

  Future<void> load() async {
    try {
      final p = _prefs = await SharedPreferences.getInstance();
      offerToSave = p.getBool('pw_offer') ?? true;
      autoFill = p.getBool('pw_autofill') ?? true;
      var k = await _secure.read(key: 'ki_vault_key');
      final raw = p.getString('ki_vault');
      if (k == null) {
        if (raw != null) {
          // Mất khóa (vd. cài lại Windows) -> không giải mã được; giữ lại bản cũ.
          await p.setString('ki_vault_unreadable', raw);
          await p.remove('ki_vault');
        }
        k = base64Encode(CryptoBox.randomBytes(32));
        await _secure.write(key: 'ki_vault_key', value: k);
      }
      _key = base64Decode(k);
      if (p.getString('ki_vault') case final String data) {
        final list = jsonDecode(await CryptoBox.decrypt(
            jsonDecode(data) as Map<String, dynamic>, _key!)) as List;
        _all
          ..clear()
          ..addAll(list.map((e) => PasswordEntry.fromJson(e as Map<String, dynamic>)));
      }
    } catch (e) {
      loadError = 'Không mở được kho mật khẩu: $e';
      debugPrint(loadError);
    }
    loaded = true;
    notifyListeners();
  }

  Future<void> _save({bool sync = true}) async {
    final k = _key;
    final p = _prefs;
    if (k == null || p == null) return;
    final enc = await CryptoBox.encrypt(jsonEncode([for (final e in _all) e.toJson()]), k);
    await p.setString('ki_vault', jsonEncode(enc));
    if (sync) onChanged?.call();
    notifyListeners();
  }

  void setOfferToSave(bool v) {
    offerToSave = v;
    _prefs?.setBool('pw_offer', v);
    notifyListeners();
  }

  void setAutoFill(bool v) {
    autoFill = v;
    _prefs?.setBool('pw_autofill', v);
    notifyListeners();
  }

  // ------------------------------------------------------------ truy vấn
  List<PasswordEntry> forOrigin(String origin) {
    final host = Uri.tryParse(origin)?.host ?? '';
    String bare(String h) => h.startsWith('www.') ? h.substring(4) : h;
    return passwords
        .where((e) => e.origin == origin || (e.host.isNotEmpty && bare(e.host) == bare(host) &&
            Uri.tryParse(e.origin)?.scheme == Uri.tryParse(origin)?.scheme))
        .toList()
      ..sort((a, b) => b.lastUsed.compareTo(a.lastUsed));
  }

  bool isBlocked(String origin) => blockedSites.any((e) => e.origin == origin);

  PasswordEntry? find(String origin, String username) {
    for (final e in passwords) {
      if (e.origin == origin && e.username == username) return e;
    }
    return null;
  }

  // ------------------------------------------------------------ sửa đổi
  Future<void> upsert({
    required String origin,
    required String username,
    required String password,
    String? note,
  }) async {
    final e = find(origin, username);
    if (e != null) {
      e
        ..password = password
        ..note = note ?? e.note
        ..lastUsed = DateTime.now().millisecondsSinceEpoch
        ..touch();
    } else {
      _all.add(PasswordEntry(
          origin: origin,
          username: username,
          password: password,
          note: note ?? '',
          lastUsed: DateTime.now().millisecondsSinceEpoch));
    }
    await _save();
  }

  Future<void> update(PasswordEntry e,
      {String? origin, String? username, String? password, String? note}) async {
    e
      ..origin = origin ?? e.origin
      ..username = username ?? e.username
      ..password = password ?? e.password
      ..note = note ?? e.note
      ..touch();
    await _save();
  }

  Future<void> remove(PasswordEntry e) async {
    e
      ..deleted = true
      ..password = ''
      ..touch();
    await _save();
  }

  Future<void> block(String origin) async {
    if (isBlocked(origin)) return;
    _all.add(PasswordEntry(origin: origin, blocked: true));
    await _save();
  }

  /// Ghi nhận vừa dùng (để ưu tiên tài khoản dùng gần nhất) – không cần đồng bộ ngay.
  void markUsed(PasswordEntry e) {
    e.lastUsed = DateTime.now().millisecondsSinceEpoch;
    _save(sync: false);
  }

  /// Gộp dữ liệu từ máy khác: theo id, bản sửa sau cùng thắng. Trả về true nếu có thay đổi.
  Future<bool> mergeFrom(List<PasswordEntry> remote) async {
    var changed = false;
    final byId = {for (final e in _all) e.id: e};
    for (final r in remote) {
      final l = byId[r.id];
      if (l == null) {
        _all.add(r);
        byId[r.id] = r;
        changed = true;
      } else if (r.updated > l.updated) {
        _all[_all.indexOf(l)] = r;
        byId[r.id] = r;
        changed = true;
      }
    }
    // Cùng trang + cùng tên đăng nhập nhưng khác id (lưu ở 2 máy) -> giữ bản mới hơn.
    final seen = <String, PasswordEntry>{};
    for (final e in [..._all]..sort((a, b) => b.updated.compareTo(a.updated))) {
      if (e.deleted) continue;
      final key = '${e.blocked}|${e.origin}|${e.username}';
      if (seen.containsKey(key)) {
        e
          ..deleted = true
          ..password = ''
          ..touch();
        changed = true;
      } else {
        seen[key] = e;
      }
    }
    if (changed) await _save(sync: false);
    return changed;
  }

  // -------------------------------------------------- nhập / xuất CSV
  /// Định dạng CSV của Chrome / Cốc Cốc / Edge: name,url,username,password,note
  String exportCsv() {
    String q(String s) =>
        RegExp(r'[",\r\n]').hasMatch(s) ? '"${s.replaceAll('"', '""')}"' : s;
    final b = StringBuffer('name,url,username,password,note\r\n');
    for (final e in passwords) {
      b.write('${q(e.host)},${q(e.origin)},${q(e.username)},${q(e.password)},${q(e.note)}\r\n');
    }
    return b.toString();
  }

  /// Nhập từ CSV của Chrome, Cốc Cốc, Edge, Firefox, Bitwarden... Trả về số mục đã thêm/cập nhật.
  Future<int> importCsv(String text) async {
    final rows = parseCsv(text.startsWith('﻿') ? text.substring(1) : text);
    if (rows.isEmpty) return 0;
    final head = [for (final h in rows.first) h.trim().toLowerCase()];
    int col(List<String> names) {
      for (final n in names) {
        final i = head.indexOf(n);
        if (i >= 0) return i;
      }
      return -1;
    }

    final cu = col(['url', 'origin', 'login_uri', 'website', 'origin_url']);
    final cn = col(['username', 'login_username', 'user', 'email', 'login']);
    final cp = col(['password', 'login_password']);
    final cnote = col(['note', 'notes', 'extra']);
    if (cu < 0 || cp < 0) {
      throw const FormatException('Không thấy cột "url" và "password" trong file CSV.');
    }
    var count = 0;
    for (final r in rows.skip(1)) {
      String at(int i) => i >= 0 && i < r.length ? r[i] : '';
      final origin = originOf(at(cu));
      final pass = at(cp);
      if (origin == null || pass.isEmpty) continue;
      final user = at(cn);
      final e = find(origin, user);
      if (e != null) {
        if (e.password != pass) {
          e
            ..password = pass
            ..touch();
          count++;
        }
      } else {
        _all.add(PasswordEntry(origin: origin, username: user, password: pass, note: at(cnote)));
        count++;
      }
    }
    if (count > 0) await _save();
    return count;
  }

  static List<List<String>> parseCsv(String s) {
    final rows = <List<String>>[];
    var row = <String>[];
    final f = StringBuffer();
    var quoted = false;
    for (var i = 0; i < s.length; i++) {
      final c = s[i];
      if (quoted) {
        if (c == '"') {
          if (i + 1 < s.length && s[i + 1] == '"') {
            f.write('"');
            i++;
          } else {
            quoted = false;
          }
        } else {
          f.write(c);
        }
      } else if (c == '"') {
        quoted = true;
      } else if (c == ',') {
        row.add(f.toString());
        f.clear();
      } else if (c == '\n' || c == '\r') {
        if (c == '\r' && i + 1 < s.length && s[i + 1] == '\n') i++;
        row.add(f.toString());
        f.clear();
        if (row.any((x) => x.isNotEmpty)) rows.add(row);
        row = <String>[];
      } else {
        f.write(c);
      }
    }
    row.add(f.toString());
    if (row.any((x) => x.isNotEmpty)) rows.add(row);
    return rows;
  }

  // ------------------------------------------------ kiểm tra mật khẩu
  static bool isWeak(String p) {
    if (p.length < 8) return true;
    var classes = 0;
    if (RegExp(r'[a-z]').hasMatch(p)) classes++;
    if (RegExp(r'[A-Z]').hasMatch(p)) classes++;
    if (RegExp(r'[0-9]').hasMatch(p)) classes++;
    if (RegExp(r'[^a-zA-Z0-9]').hasMatch(p)) classes++;
    return classes < 2 || (p.length < 12 && classes < 3);
  }

  /// Các mật khẩu dùng lại ở nhiều trang.
  Set<String> reusedIds() {
    final byPw = <String, List<PasswordEntry>>{};
    for (final e in passwords) {
      byPw.putIfAbsent(e.password, () => []).add(e);
    }
    return {
      for (final l in byPw.values)
        if (l.length > 1) ...l.map((e) => e.id)
    };
  }

  /// Kiểm tra rò rỉ qua Have I Been Pwned (k-anonymity): chỉ gửi 5 ký tự đầu của
  /// mã SHA-1, mật khẩu không bao giờ rời khỏi máy.
  static Future<int> breachCount(String password) async {
    final h = sha1.convert(utf8.encode(password)).toString().toUpperCase();
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 15);
    try {
      final req = await client.getUrl(
          Uri.https('api.pwnedpasswords.com', '/range/${h.substring(0, 5)}'));
      req.headers.set('Add-Padding', 'true');
      final res = await req.close();
      final body = await res.transform(utf8.decoder).join();
      if (res.statusCode != 200) throw HttpException('HTTP ${res.statusCode}');
      final suffix = h.substring(5);
      for (final line in const LineSplitter().convert(body)) {
        final parts = line.split(':');
        if (parts.length == 2 && parts[0] == suffix) return int.tryParse(parts[1].trim()) ?? 0;
      }
      return 0;
    } finally {
      client.close();
    }
  }

  /// Tạo mật khẩu mạnh (giống "Đề xuất mật khẩu mạnh" của Chrome).
  static String generate({int length = 16}) {
    const lower = 'abcdefghijkmnopqrstuvwxyz';
    const upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
    const digits = '23456789';
    const symbols = '-_.!@#%';
    final r = Random.secure();
    final all = lower + upper + digits + symbols;
    final chars = [
      lower[r.nextInt(lower.length)],
      upper[r.nextInt(upper.length)],
      digits[r.nextInt(digits.length)],
      symbols[r.nextInt(symbols.length)],
      for (var i = 4; i < length; i++) all[r.nextInt(all.length)],
    ]..shuffle(r);
    return chars.join();
  }
}

late final PasswordVault kiVault;
