import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:archive/archive_io.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../platform/webview_env.dart';

/// Một tiện ích (extension) đã cài.
class KiExtension {
  KiExtension(this.id, this.name, this.enabled, {this.folder});
  final String id;
  final String name;
  final bool enabled;
  final String? folder;

  Map<String, dynamic>? _manifest;
  Map<String, dynamic>? get manifest {
    final f = folder;
    if (_manifest != null || f == null) return _manifest;
    try {
      return _manifest = jsonDecode(
              File('$f${Platform.pathSeparator}manifest.json').readAsStringSync().replaceFirst('\uFEFF', ''))
          as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  String? _page(String? p) => p == null || p.isEmpty ? null : 'chrome-extension://$id/$p';

  /// Trang cửa sổ bật lên (khi bấm biểu tượng tiện ích trên Chrome).
  String? get popupUrl {
    final m = manifest;
    final action = (m?['action'] ?? m?['browser_action'] ?? m?['page_action']);
    return _page(action is Map ? action['default_popup'] as String? : null);
  }

  /// Trang cài đặt của tiện ích.
  String? get optionsUrl {
    final m = manifest;
    final ui = m?['options_ui'];
    return _page(ui is Map ? ui['page'] as String? : m?['options_page'] as String?);
  }

  String get version => '${manifest?['version'] ?? ''}';
}

/// Cài tiện ích Chrome / Edge cho Kii trên Windows (WebView2 hỗ trợ tiện ích; plugin
/// đã được vá trong third_party/flutter_inappwebview_windows).
class KiExtensions extends ChangeNotifier {
  List<KiExtension> items = [];
  SharedPreferences? _prefs;

  static bool get supported => Platform.isWindows && kiWebViewEnvironment != null;

  MethodChannel get _ch =>
      MethodChannel('com.pichillilorenzo/flutter_webview_environment_${kiWebViewEnvironment!.id}');

  Map<String, String> get _folders {
    final raw = _prefs?.getString('ext_folders');
    if (raw == null) return {};
    try {
      return (jsonDecode(raw) as Map).map((k, v) => MapEntry('$k', '$v'));
    } catch (_) {
      return {};
    }
  }

  Future<void> _saveFolder(String id, String? folder) async {
    final f = _folders;
    if (folder == null) {
      f.remove(id);
    } else {
      f[id] = folder;
    }
    await _prefs?.setString('ext_folders', jsonEncode(f));
  }

  static String get extensionsDir {
    final sep = Platform.pathSeparator;
    final base = Platform.environment['LOCALAPPDATA'] ?? Directory.systemTemp.path;
    return '$base${sep}Ki${sep}Extensions';
  }

  Future<void> refresh() async {
    if (!supported) return;
    _prefs ??= await SharedPreferences.getInstance();
    try {
      final list = await _ch.invokeMethod<List<dynamic>>('kiGetBrowserExtensions') ?? const [];
      final folders = _folders;
      items = [
        for (final e in list)
          if (e is Map)
            KiExtension('${e['id']}', '${e['name']}', e['enabled'] == true, folder: folders['${e['id']}']),
      ];
    } catch (e) {
      debugPrint('Kii extensions: $e');
    }
    notifyListeners();
  }

  /// Nạp tiện ích từ một thư mục đã giải nén (có manifest.json).
  Future<KiExtension> addFolder(String folder) async {
    if (!supported) throw const KiExtensionException('Tiện ích chỉ hỗ trợ trên Windows.');
    if (!File('$folder${Platform.pathSeparator}manifest.json').existsSync()) {
      throw const KiExtensionException('Thư mục này không có file manifest.json của tiện ích.');
    }
    _prefs ??= await SharedPreferences.getInstance();
    try {
      final r = await _ch.invokeMethod<Map<dynamic, dynamic>>('kiAddBrowserExtension', {'path': folder});
      final ext = KiExtension('${r?['id']}', '${r?['name']}', r?['enabled'] == true, folder: folder);
      await _saveFolder(ext.id, folder);
      await refresh();
      return ext;
    } on PlatformException catch (e) {
      throw KiExtensionException('WebView2 không nạp được tiện ích (${e.message}). '
          'Tiện ích có thể dùng tính năng WebView2 chưa hỗ trợ.');
    }
  }

  /// Mã tiện ích (32 chữ a–p) trong link Chrome Web Store / Edge Add-ons, hoặc chính mã đó.
  static ({String id, bool edge})? parseStoreLink(String input) {
    final s = input.trim();
    final m = RegExp(r'(?:^|[/?=])([a-p]{32})(?:$|[/?#&])').firstMatch(s) ??
        RegExp(r'^([a-p]{32})$').firstMatch(s);
    if (m == null) return null;
    return (id: m.group(1)!, edge: s.contains('microsoftedge.microsoft.com'));
  }

  /// Tải tiện ích từ Chrome Web Store hoặc Edge Add-ons rồi cài.
  Future<KiExtension> installFromStore(String link) async {
    final p = parseStoreLink(link);
    if (p == null) {
      throw const KiExtensionException('Không nhận ra link tiện ích. Hãy dán link dạng '
          'https://chromewebstore.google.com/detail/ten/<mã 32 chữ>');
    }
    final url = p.edge
        ? Uri.parse('https://edge.microsoft.com/extensionwebstorebase/v1/crx?response=redirect'
            '&x=id%3D${p.id}%26installsource%3Dondemand%26uc')
        : Uri.parse('https://clients2.google.com/service/update2/crx?response=redirect'
            '&prodversion=131.0&acceptformat=crx2,crx3&x=id%3D${p.id}%26uc');
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 20);
    final Uint8List crx;
    try {
      final req = await client.getUrl(url);
      req.headers.set('User-Agent', kiDesktopUA);
      final res = await req.close();
      if (res.statusCode != 200) {
        throw KiExtensionException('Cửa hàng trả về lỗi ${res.statusCode} – tiện ích có thể không còn hoặc bị giới hạn vùng.');
      }
      final b = BytesBuilder(copy: false);
      await for (final c in res) {
        b.add(c);
      }
      crx = b.takeBytes();
    } finally {
      client.close();
    }
    final dir = '${extensionsDir}${Platform.pathSeparator}${p.id}';
    await unpackCrx(crx, dir);
    return addFolder(dir);
  }

  /// Giải nén gói .crx (CRX2/CRX3 = phần đầu + file zip) vào [dir].
  static Future<void> unpackCrx(Uint8List crx, String dir) async {
    final zip = crxToZip(crx);
    final target = Directory(dir);
    if (target.existsSync()) target.deleteSync(recursive: true);
    target.createSync(recursive: true);
    await extractArchiveToDisk(ZipDecoder().decodeBytes(zip), dir);
    // Thư mục bắt đầu bằng "_" (vd _metadata chữ ký của cửa hàng) bị cấm khi nạp tiện ích.
    for (final e in target.listSync()) {
      final name = e.path.split(Platform.pathSeparator).last;
      if (name.startsWith('_') && name != '_locales') e.deleteSync(recursive: true);
    }
    if (!File('$dir${Platform.pathSeparator}manifest.json').existsSync()) {
      throw const KiExtensionException('Gói tiện ích không có manifest.json.');
    }
  }

  /// Bỏ phần đầu CRX, trả về dữ liệu zip.
  static Uint8List crxToZip(Uint8List crx) {
    if (crx.length > 4 && crx[0] == 0x50 && crx[1] == 0x4B) return crx; // đã là zip
    if (crx.length < 16 || ascii.decode(crx.sublist(0, 4), allowInvalid: true) != 'Cr24') {
      throw const KiExtensionException('File tải về không phải gói tiện ích (.crx).');
    }
    final bd = ByteData.sublistView(crx);
    final version = bd.getUint32(4, Endian.little);
    final int offset;
    if (version == 3) {
      offset = 12 + bd.getUint32(8, Endian.little);
    } else if (version == 2) {
      offset = 16 + bd.getUint32(8, Endian.little) + bd.getUint32(12, Endian.little);
    } else {
      throw KiExtensionException('Định dạng CRX $version chưa hỗ trợ.');
    }
    if (offset >= crx.length) throw const KiExtensionException('Gói tiện ích bị hỏng.');
    return Uint8List.sublistView(crx, offset);
  }

  Future<void> setEnabled(KiExtension e, bool enabled) async {
    await _ch.invokeMethod('kiEnableBrowserExtension', {'id': e.id, 'enabled': enabled});
    await refresh();
  }

  Future<void> remove(KiExtension e) async {
    await _ch.invokeMethod('kiRemoveBrowserExtension', {'id': e.id});
    final f = e.folder;
    // Chỉ xóa thư mục do Kii tải về (không đụng thư mục bạn tự chọn).
    if (f != null && f.startsWith(extensionsDir)) {
      try {
        Directory(f).deleteSync(recursive: true);
      } catch (_) {}
    }
    await _saveFolder(e.id, null);
    await refresh();
  }
}

class KiExtensionException implements Exception {
  const KiExtensionException(this.message);
  final String message;
  @override
  String toString() => message;
}

final kiExtensions = KiExtensions();

/// Tiện ích đề xuất (cài một chạm từ Chrome Web Store).
const kiRecommendedExtensions = [
  (id: 'ddkjiahejlhfcafbddmgiahcphecmpfh', name: 'uBlock Origin Lite', desc: 'Chặn quảng cáo và trình theo dõi'),
  (id: 'eimadpbcbfnmbkopoojfekhnkhdbieeh', name: 'Dark Reader', desc: 'Chế độ tối cho mọi trang web'),
  (id: 'ndnaehgpjlnokgebbaldlmgkapkpjkkb', name: 'Mailtrack', desc: 'Biết khi nào email Gmail đã được mở'),
];

String kiStoreLink(String id) => 'https://chromewebstore.google.com/detail/$id';
