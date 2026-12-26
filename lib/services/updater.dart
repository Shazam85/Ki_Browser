import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../version.dart';

class UpdateInfo {
  UpdateInfo(this.tag, this.version, this.pageUrl, this.downloadUrl, this.notes);
  final String tag;
  final String version;
  final String pageUrl;
  final String? downloadUrl;
  final String notes;
}

/// Kiểm tra bản Kii mới trên GitHub Releases (mỗi ngày 1 lần), giống Edge báo
/// "Có bản cập nhật". Chỉ đọc thông tin công khai, không gửi dữ liệu của bạn.
class Updater extends ChangeNotifier {
  UpdateInfo? available;
  bool _checked = false;

  static bool get enabled =>
      kiChannel == 'github' && (Platform.isWindows || Platform.isAndroid) && !isStorePackage;

  /// Bản cài từ Microsoft Store (gói MSIX nằm trong thư mục WindowsApps): Store tự cập nhật.
  static bool get isStorePackage =>
      Platform.isWindows && Platform.resolvedExecutable.toLowerCase().contains(r'\windowsapps\');

  /// So sánh "1.2.10" > "1.2.9".
  static bool isNewer(String a, String b) {
    List<int> p(String v) => [
          for (final x in v.replaceFirst(RegExp(r'^v'), '').split(RegExp(r'[.+-]')).take(3))
            int.tryParse(x) ?? 0
        ];
    final x = p(a), y = p(b);
    for (var i = 0; i < 3; i++) {
      final xi = i < x.length ? x[i] : 0, yi = i < y.length ? y[i] : 0;
      if (xi != yi) return xi > yi;
    }
    return false;
  }

  Future<void> check({bool force = false}) async {
    if (!enabled || (_checked && !force)) return;
    _checked = true;
    final prefs = await SharedPreferences.getInstance();
    final today = DateTime.now().toIso8601String().substring(0, 10);
    String? raw = prefs.getString('upd_day') == today && !force ? prefs.getString('upd_json') : null;
    if (raw == null) {
      final client = HttpClient()..connectionTimeout = const Duration(seconds: 10);
      try {
        final req = await client.getUrl(Uri.https('api.github.com', '/repos/$kiRepo/releases/latest'));
        req.headers.set('Accept', 'application/vnd.github+json');
        req.headers.set('User-Agent', 'Kii-Browser-Updater');
        final res = await req.close();
        if (res.statusCode != 200) return;
        raw = await res.transform(utf8.decoder).join();
        await prefs.setString('upd_json', raw);
        await prefs.setString('upd_day', today);
      } catch (e) {
        debugPrint('Kii update check: $e');
        return;
      } finally {
        client.close();
      }
    }
    try {
      final j = jsonDecode(raw) as Map<String, dynamic>;
      final tag = '${j['tag_name'] ?? ''}';
      if (tag.isEmpty || !isNewer(tag, kiVersion)) return;
      if (prefs.getString('upd_skip') == tag) return;
      final want = Platform.isWindows ? RegExp(r'Setup.*\.exe$') : RegExp(r'\.apk$');
      String? dl;
      for (final a in (j['assets'] as List? ?? const [])) {
        final name = '${(a as Map)['name']}';
        if (want.hasMatch(name)) dl = '${a['browser_download_url']}';
      }
      available = UpdateInfo(tag, tag.replaceFirst('v', ''), '${j['html_url']}', dl, '${j['body'] ?? ''}');
      notifyListeners();
    } catch (_) {}
  }

  /// Tiến độ tải bản cập nhật (0..1), null khi không tải.
  double? progress;
  String? error;

  /// Windows: tải bộ cài về thư mục tạm, cài im lặng rồi mở lại Kii.
  /// Android: mở trang tải APK (Android sẽ hỏi cài).
  Future<void> install() async {
    final a = available;
    if (a == null) return;
    final url = a.downloadUrl;
    if (!Platform.isWindows || url == null) {
      await launchUrl(Uri.parse(url ?? a.pageUrl), mode: LaunchMode.externalApplication);
      return;
    }
    progress = 0;
    error = null;
    notifyListeners();
    final client = HttpClient();
    try {
      final req = await client.getUrl(Uri.parse(url));
      req.headers.set('User-Agent', 'Kii-Browser-Updater');
      final res = await req.close();
      if (res.statusCode != 200) throw HttpException('HTTP ${res.statusCode}');
      final total = res.contentLength;
      final file = File('${Directory.systemTemp.path}${Platform.pathSeparator}Kii-Setup-${a.version}.exe');
      final sink = file.openWrite();
      var got = 0;
      await for (final chunk in res) {
        sink.add(chunk);
        got += chunk.length;
        if (total > 0) {
          progress = got / total;
          notifyListeners();
        }
      }
      await sink.close();
      if (total > 0 && got != total) throw const HttpException('Tải chưa đủ');
      await Process.start(file.path,
          ['/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS', '/KIUPDATE'],
          mode: ProcessStartMode.detached);
      exit(0); // bộ cài sẽ thay file rồi mở lại Kii
    } catch (e) {
      error = 'Không tải được bản cập nhật: $e';
      progress = null;
      notifyListeners();
    } finally {
      client.close();
    }
  }

  Future<void> skip() async {
    final a = available;
    if (a == null) return;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('upd_skip', a.tag);
    available = null;
    notifyListeners();
  }
}

final kiUpdater = Updater();
