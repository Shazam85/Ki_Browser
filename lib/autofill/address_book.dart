import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../passwords/crypto_box.dart';

/// Các loại ô Kii biết điền (khớp với `fieldType()` trong script trang).
const addressFields = <String, String>{
  'name': 'Họ và tên',
  'email': 'Email',
  'phone': 'Số điện thoại',
  'org': 'Công ty / tổ chức',
  'street': 'Địa chỉ (số nhà, đường)',
  'street2': 'Địa chỉ dòng 2',
  'ward': 'Phường / Xã',
  'district': 'Quận / Huyện',
  'city': 'Tỉnh / Thành phố',
  'zip': 'Mã bưu chính',
  'country': 'Quốc gia',
};

/// Một hồ sơ địa chỉ / thông tin liên hệ (giống "Địa chỉ và thông tin khác" của Edge).
class AddressProfile {
  AddressProfile({String? id, Map<String, String>? fields, int? updated, this.deleted = false})
      : id = id ?? List.generate(12, (_) => Random.secure().nextInt(16).toRadixString(16)).join(),
        fields = fields ?? {},
        updated = updated ?? DateTime.now().millisecondsSinceEpoch;

  final String id;
  final Map<String, String> fields;
  int updated;
  bool deleted;

  String get(String k) => fields[k] ?? '';

  /// Tên + tên riêng theo kiểu Việt Nam: "Nguyễn Văn An" -> họ "Nguyễn", tên "Văn An".
  String get familyName => get('name').trim().split(RegExp(r'\s+')).first;
  String get givenName {
    final p = get('name').trim().split(RegExp(r'\s+'));
    return p.length > 1 ? p.sublist(1).join(' ') : '';
  }

  /// Dòng tóm tắt hiện trong menu tự điền.
  String get label => [
        get('name'),
        get('phone'),
        [get('street'), get('district'), get('city')].where((x) => x.isNotEmpty).join(', '),
      ].where((x) => x.isNotEmpty).join(' · ');

  Map<String, String> fillValues() => {
        ...fields,
        'given': givenName,
        'family': familyName,
      };

  Map<String, dynamic> toJson() => {'id': id, 'f': fields, 't': updated, if (deleted) 'd': true};

  factory AddressProfile.fromJson(Map<String, dynamic> j) => AddressProfile(
        id: j['id'] as String?,
        fields: {
          for (final e in ((j['f'] as Map?) ?? const {}).entries)
            if (addressFields.containsKey('${e.key}')) '${e.key}': '${e.value}',
        },
        updated: (j['t'] as num?)?.toInt(),
        deleted: j['d'] as bool? ?? false,
      );
}

/// Sổ địa chỉ: lưu mã hóa AES-256-GCM trên máy, đồng bộ cùng cài đặt khi đăng nhập.
class AddressBook extends ChangeNotifier {
  final _secure = const FlutterSecureStorage();
  SharedPreferences? _prefs;
  List<int>? _key;
  final List<AddressProfile> _all = [];

  bool enabled = true;
  VoidCallback? onChanged;

  List<AddressProfile> get profiles => [for (final p in _all) if (!p.deleted) p];
  List<AddressProfile> get rawProfiles => List.unmodifiable(_all);

  Future<void> load() async {
    final p = _prefs = await SharedPreferences.getInstance();
    enabled = p.getBool('addr_on') ?? true;
    try {
      var k = await _secure.read(key: 'ki_addr_key');
      if (k == null) {
        k = base64Encode(CryptoBox.randomBytes(32));
        await _secure.write(key: 'ki_addr_key', value: k);
        await p.remove('ki_addr'); // khóa mới: bản cũ (nếu có) không đọc được nữa
      }
      _key = base64Decode(k);
      final raw = p.getString('ki_addr');
      if (raw != null) {
        final list = jsonDecode(await CryptoBox.decrypt(jsonDecode(raw) as Map<String, dynamic>, _key!)) as List;
        _all
          ..clear()
          ..addAll([for (final e in list) AddressProfile.fromJson(e as Map<String, dynamic>)]);
      }
    } catch (e) {
      debugPrint('Kii address book: $e');
    }
    notifyListeners();
  }

  Future<void> _save({bool sync = true}) async {
    final k = _key, p = _prefs;
    if (k == null || p == null) return;
    await p.setString('ki_addr', jsonEncode(await CryptoBox.encrypt(jsonEncode([for (final a in _all) a.toJson()]), k)));
    if (sync) onChanged?.call();
    notifyListeners();
  }

  void setEnabled(bool v) {
    enabled = v;
    _prefs?.setBool('addr_on', v);
    notifyListeners();
  }

  AddressProfile? byId(String id) {
    for (final a in profiles) {
      if (a.id == id) return a;
    }
    return null;
  }

  Future<void> upsert(AddressProfile a) async {
    a.updated = DateTime.now().millisecondsSinceEpoch;
    final i = _all.indexWhere((x) => x.id == a.id);
    if (i >= 0) {
      _all[i] = a;
    } else {
      _all.add(a);
    }
    await _save();
  }

  Future<void> remove(AddressProfile a) async {
    a
      ..deleted = true
      ..fields.clear()
      ..updated = DateTime.now().millisecondsSinceEpoch;
    await _save();
  }

  /// Đã có hồ sơ giống (cùng tên và cùng SĐT hoặc địa chỉ) chưa?
  bool hasSimilar(Map<String, String> f) {
    String n(String? x) => (x ?? '').trim().toLowerCase().replaceAll(RegExp(r'\s+'), ' ');
    for (final a in profiles) {
      final sameName = n(a.get('name')) == n(f['name']) && n(f['name']).isNotEmpty;
      final samePhone = n(a.get('phone')).replaceAll(RegExp(r'\D'), '') ==
              n(f['phone']).replaceAll(RegExp(r'\D'), '') &&
          n(f['phone']).isNotEmpty;
      final sameStreet = n(a.get('street')) == n(f['street']) && n(f['street']).isNotEmpty;
      if ((sameName && (samePhone || sameStreet || n(f['phone']).isEmpty)) || (samePhone && sameStreet)) return true;
    }
    return false;
  }

  // ------------------------------------------------------------ đồng bộ
  List<Map<String, dynamic>> toSyncJson() => [for (final a in _all) a.toJson()];

  /// Gộp từ máy khác theo id, bản sửa sau cùng thắng.
  Future<void> mergeFrom(Object? list) async {
    if (list is! List) return;
    var changed = false;
    for (final e in list) {
      if (e is! Map<String, dynamic>) continue;
      final r = AddressProfile.fromJson(e);
      final i = _all.indexWhere((x) => x.id == r.id);
      if (i < 0) {
        _all.add(r);
        changed = true;
      } else if (r.updated > _all[i].updated) {
        _all[i] = r;
        changed = true;
      }
    }
    if (changed) await _save(sync: false);
  }
}

final kiAddressBook = AddressBook();
