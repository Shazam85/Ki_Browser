import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:shared_preferences/shared_preferences.dart';

import '../platform/webview_env.dart' show kiDesktopUA;

/// Một bài báo trên trang thẻ mới (giống bảng tin của Chrome / Edge).
class NewsItem {
  NewsItem({required this.title, required this.link, required this.source, this.image, this.time});
  final String title;
  final String link;
  final String source;
  final String? image;
  final DateTime? time;

  Map<String, dynamic> toJson() =>
      {'t': title, 'l': link, 's': source, 'i': image, 'd': time?.millisecondsSinceEpoch};

  factory NewsItem.fromJson(Map<String, dynamic> j) => NewsItem(
        title: j['t'] as String? ?? '',
        link: j['l'] as String? ?? '',
        source: j['s'] as String? ?? '',
        image: j['i'] as String?,
        time: j['d'] == null ? null : DateTime.fromMillisecondsSinceEpoch((j['d'] as num).toInt()),
      );
}

/// Chuyên mục tin và các nguồn RSS công khai của báo.
class NewsCategory {
  const NewsCategory(this.key, this.label, this.feeds);
  final String key;
  final String label;
  final List<(String source, String url)> feeds;
}

const newsCategories = [
  NewsCategory('top', 'Nổi bật', [
    ('VnExpress', 'https://vnexpress.net/rss/tin-moi-nhat.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/tin-moi-nhat.rss'),
    ('Thanh Niên', 'https://thanhnien.vn/rss/home.rss'),
  ]),
  NewsCategory('world', 'Thế giới', [
    ('VnExpress', 'https://vnexpress.net/rss/the-gioi.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/the-gioi.rss'),
  ]),
  NewsCategory('business', 'Kinh doanh', [
    ('VnExpress', 'https://vnexpress.net/rss/kinh-doanh.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/kinh-doanh.rss'),
  ]),
  NewsCategory('tech', 'Công nghệ', [
    ('VnExpress', 'https://vnexpress.net/rss/so-hoa.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/cong-nghe.rss'),
  ]),
  NewsCategory('sport', 'Thể thao', [
    ('VnExpress', 'https://vnexpress.net/rss/the-thao.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/the-thao.rss'),
  ]),
  NewsCategory('fun', 'Giải trí', [
    ('VnExpress', 'https://vnexpress.net/rss/giai-tri.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/giai-tri.rss'),
  ]),
  NewsCategory('health', 'Sức khỏe', [
    ('VnExpress', 'https://vnexpress.net/rss/suc-khoe.rss'),
    ('Tuổi Trẻ', 'https://tuoitre.vn/rss/suc-khoe.rss'),
  ]),
  NewsCategory('google', 'Google News', [
    ('Google News', 'https://news.google.com/rss?hl=vi&gl=VN&ceid=VN:vi'),
  ]),
];

class News {
  static final Map<String, Future<List<NewsItem>>> _loading = {};

  /// Tin của một chuyên mục (bộ nhớ đệm 30 phút; mất mạng thì dùng bản cũ).
  static Future<List<NewsItem>> load(NewsCategory c, {bool refresh = false}) {
    if (refresh) _loading.remove(c.key);
    return _loading[c.key] ??= _load(c, refresh).whenComplete(() {
      // cho phép tải lại sau 30 phút khi trang thẻ mới mở lại
      Timer(const Duration(minutes: 30), () => _loading.remove(c.key));
    });
  }

  static Future<List<NewsItem>> _load(NewsCategory c, bool refresh) async {
    final p = await SharedPreferences.getInstance();
    final key = 'news_${c.key}';
    final cached = p.getString(key);
    final at = p.getInt('${key}_at') ?? 0;
    final fresh = DateTime.now().millisecondsSinceEpoch - at < 30 * 60 * 1000;
    if (cached != null && fresh && !refresh) return _decode(cached);

    final results = await Future.wait([
      for (final f in c.feeds) _fetch(f.$2).then((x) => parseRss(x, f.$1)).catchError((_) => <NewsItem>[]),
    ]);
    // Trộn xen kẽ các nguồn, bỏ tin trùng, mới nhất trước.
    final seen = <String>{};
    final mixed = <NewsItem>[];
    final maxLen = results.fold<int>(0, (m, l) => l.length > m ? l.length : m);
    for (var i = 0; i < maxLen; i++) {
      for (final l in results) {
        if (i < l.length && seen.add(l[i].title.toLowerCase())) mixed.add(l[i]);
      }
    }
    if (mixed.isEmpty) return cached == null ? const [] : _decode(cached);
    final out = mixed.take(60).toList();
    await p.setString(key, jsonEncode([for (final n in out) n.toJson()]));
    await p.setInt('${key}_at', DateTime.now().millisecondsSinceEpoch);
    return out;
  }

  static List<NewsItem> _decode(String raw) {
    try {
      return [for (final e in jsonDecode(raw) as List) NewsItem.fromJson(e as Map<String, dynamic>)];
    } catch (_) {
      return const [];
    }
  }

  static Future<String> _fetch(String url) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 10);
    try {
      final req = await client.getUrl(Uri.parse(url));
      req.headers.set('User-Agent', kiDesktopUA);
      final res = await req.close().timeout(const Duration(seconds: 15));
      if (res.statusCode != 200) throw HttpException('HTTP ${res.statusCode}');
      return await res.transform(utf8.decoder).join();
    } finally {
      client.close();
    }
  }

  // --------------------------------------------------------------- RSS
  static final _item = RegExp(r'<item[\s>](.*?)</item>', dotAll: true, caseSensitive: false);

  static String? _tag(String s, String tag) {
    final m = RegExp('<$tag(?:\\s[^>]*)?>(.*?)</$tag>', dotAll: true, caseSensitive: false).firstMatch(s);
    return m == null ? null : _cdata(m.group(1)!);
  }

  static String _cdata(String s) {
    final m = RegExp(r'^\s*<!\[CDATA\[(.*?)\]\]>\s*$', dotAll: true).firstMatch(s);
    return (m?.group(1) ?? s).trim();
  }

  static String _text(String s) => _entities(s.replaceAll(RegExp(r'<[^>]*>'), ' '))
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();

  static String _entities(String s) => s
      .replaceAllMapped(RegExp(r'&#(x?)([0-9a-fA-F]+);'), (m) {
        final c = int.tryParse(m.group(2)!, radix: m.group(1)!.isEmpty ? 10 : 16);
        return c == null ? m.group(0)! : String.fromCharCode(c);
      })
      .replaceAll('&lt;', '<')
      .replaceAll('&gt;', '>')
      .replaceAll('&quot;', '"')
      .replaceAll('&#39;', "'")
      .replaceAll('&apos;', "'")
      .replaceAll('&nbsp;', ' ')
      .replaceAll('&amp;', '&');

  /// Đọc RSS 2.0 (VnExpress, Tuổi Trẻ, Thanh Niên, Google News...).
  static List<NewsItem> parseRss(String xml, String source) {
    final out = <NewsItem>[];
    for (final m in _item.allMatches(xml)) {
      final it = m.group(1)!;
      final title = _text(_tag(it, 'title') ?? '');
      var link = _entities(_text(_tag(it, 'link') ?? ''));
      if (title.isEmpty || !link.startsWith('http')) continue;
      final desc = _tag(it, 'description') ?? '';
      final rawDesc = _entities(desc);
      String? img = RegExp(r'''<(?:media:content|media:thumbnail|enclosure)[^>]*url=["']([^"']+)["']''',
                  caseSensitive: false)
              .firstMatch(it)
              ?.group(1) ??
          RegExp(r'''<img[^>]*src=["']([^"']+)["']''', caseSensitive: false).firstMatch(rawDesc)?.group(1);
      if (img != null) img = _entities(img);
      if (img != null && !img.startsWith('http')) img = null;
      // Google News: "Tiêu đề - Tên báo" -> tách tên báo
      var src = source;
      var t = title;
      final gsrc = _tag(it, 'source');
      if (gsrc != null && gsrc.isNotEmpty) {
        src = _text(gsrc);
        final suffix = ' - $src';
        if (t.endsWith(suffix)) t = t.substring(0, t.length - suffix.length);
      }
      out.add(NewsItem(title: t, link: link, source: src, image: img, time: _date(_tag(it, 'pubDate'))));
    }
    return out;
  }

  static const _months = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
  };

  /// "Thu, 17 Dec 2026 14:05:00 +0700" -> DateTime
  static DateTime? _date(String? s) {
    if (s == null) return null;
    final m = RegExp(r'(\d{1,2})\s+(\w{3})\w*\s+(\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([+-]\d{4}|GMT|UTC|Z)?')
        .firstMatch(s);
    if (m == null) return DateTime.tryParse(s);
    final mon = _months[m.group(2)!.toLowerCase()];
    if (mon == null) return null;
    var dt = DateTime.utc(int.parse(m.group(3)!), mon, int.parse(m.group(1)!), int.parse(m.group(4)!),
        int.parse(m.group(5)!), int.tryParse(m.group(6) ?? '0') ?? 0);
    final tz = m.group(7);
    if (tz != null && (tz.startsWith('+') || tz.startsWith('-'))) {
      final sign = tz.startsWith('-') ? -1 : 1;
      final off = Duration(hours: int.parse(tz.substring(1, 3)), minutes: int.parse(tz.substring(3, 5)));
      dt = sign > 0 ? dt.subtract(off) : dt.add(off);
    }
    return dt.toLocal();
  }

  static String ago(DateTime? t) {
    if (t == null) return '';
    final d = DateTime.now().difference(t);
    if (d.inMinutes < 1) return 'vừa xong';
    if (d.inHours < 1) return '${d.inMinutes} phút trước';
    if (d.inDays < 1) return '${d.inHours} giờ trước';
    return '${d.inDays} ngày trước';
  }
}
