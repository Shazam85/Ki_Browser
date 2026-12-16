import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:shared_preferences/shared_preferences.dart';

/// Ảnh nền trang thẻ mới (giống Microsoft Edge: ảnh Bing thay đổi mỗi tab mới).
class BgImage {
  const BgImage(this.source, {this.credit});
  final String source; // URL http(s) hoặc đường dẫn file trên máy
  final String? credit;
  bool get isFile => !source.startsWith('http');
}

class Backgrounds {
  static final _rnd = Random();
  static List<BgImage> _bing = [];
  static Future<void>? _loading;

  static List<BgImage> get bing => _bing;

  /// Tải danh sách 8 ảnh Bing gần nhất (lưu cache 1 ngày).
  static Future<void> ensureBing() => _loading ??= _loadBing();

  static Future<void> _loadBing() async {
    final p = await SharedPreferences.getInstance();
    final today = DateTime.now().toIso8601String().substring(0, 10);
    String? raw = p.getString('bing_day') == today ? p.getString('bing_json') : null;
    if (raw == null) {
      try {
        final client = HttpClient()..connectionTimeout = const Duration(seconds: 8);
        final req = await client.getUrl(Uri.parse(
            'https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=8&mkt=vi-VN'));
        final res = await req.close();
        if (res.statusCode == 200) {
          raw = await res.transform(utf8.decoder).join();
          await p.setString('bing_json', raw);
          await p.setString('bing_day', today);
        }
        client.close();
      } catch (_) {
        raw = p.getString('bing_json'); // không có mạng: dùng cache cũ
      }
    }
    if (raw == null) return;
    try {
      final images = (jsonDecode(raw) as Map<String, dynamic>)['images'] as List;
      _bing = [
        for (final i in images)
          BgImage('https://www.bing.com${(i as Map<String, dynamic>)['url']}',
              credit: i['copyright'] as String?),
      ];
    } catch (_) {}
  }

  static BgImage? pick(List<BgImage> pool) =>
      pool.isEmpty ? null : pool[_rnd.nextInt(pool.length)];
}
