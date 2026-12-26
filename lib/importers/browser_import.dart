import 'dart:convert';
import 'dart:io';

import 'sqlite_import.dart';
export 'sqlite_import.dart' show ImportedVisit, SqliteImport;

/// Một dấu trang đọc được từ trình duyệt khác.
class ImportedBookmark {
  ImportedBookmark(this.title, this.url, this.folders, {this.added});
  final String title;
  final String url;

  /// Đường dẫn thư mục (không tính thư mục gốc như "Thanh dấu trang").
  /// Rỗng = dấu trang nằm ngay ở gốc -> vào "Yêu thích" của Kii.
  final List<String> folders;
  final DateTime? added;
}

/// Một hồ sơ (profile) trình duyệt tìm thấy trên máy.
class BrowserProfile {
  BrowserProfile(this.browser, this.profileName, this.dir, {this.firefox = false});
  final String browser;
  final String profileName;
  final String dir;

  /// Firefox lưu dấu trang + lịch sử trong places.sqlite; các trình duyệt
  /// nhân Chromium dùng file "Bookmarks" (JSON) và "History" (SQLite).
  final bool firefox;

  String _f(String name) => '$dir${Platform.pathSeparator}$name';
  String get bookmarksFile => firefox ? _f('places.sqlite') : _f('Bookmarks');
  String get historyFile => firefox ? _f('places.sqlite') : _f('History');
  bool get hasBookmarks => File(bookmarksFile).existsSync();
  bool get hasHistory => File(historyFile).existsSync();

  /// Khóa duy nhất cho mỗi hồ sơ.
  String get id => dir;

  String get label => profileName.isEmpty ? browser : '$browser – $profileName';
}

class BrowserImport {
  // ------------------------------------------------- Chromium "Bookmarks"
  /// Đọc file `Bookmarks` (JSON) của Chrome, Edge, Cốc Cốc, Brave, Opera, Vivaldi.
  static List<ImportedBookmark> parseChromiumBookmarks(String json) {
    final out = <ImportedBookmark>[];
    final root = jsonDecode(json.startsWith('\uFEFF') ? json.substring(1) : json);
    if (root is! Map || root['roots'] is! Map) {
      throw const FormatException('Không phải file Bookmarks của trình duyệt Chromium');
    }
    void walk(Map node, List<String> path) {
      final type = node['type'];
      if (type == 'url') {
        final url = '${node['url'] ?? ''}';
        if (url.isEmpty) return;
        out.add(ImportedBookmark('${node['name'] ?? url}', url, List.of(path),
            added: _chromeTime(node['date_added'])));
      } else if (node['children'] is List) {
        for (final c in node['children'] as List) {
          if (c is Map) {
            walk(c, c['type'] == 'folder' ? [...path, '${c['name'] ?? ''}'] : path);
          }
        }
      }
    }

    // Thứ tự giống Chrome: thanh dấu trang, dấu trang khác, dấu trang di động.
    final roots = root['roots'] as Map;
    for (final k in ['bookmark_bar', 'other', 'synced', ...roots.keys.map((e) => '$e')]) {
      final r = roots[k];
      if (r is Map && r['children'] is List) {
        walk(r, const []);
        roots.remove(k); // không đọc 2 lần
      }
    }
    return out;
  }

  /// Chrome lưu thời gian = micro giây tính từ 1/1/1601.
  static DateTime? _chromeTime(Object? v) {
    final us = int.tryParse('${v ?? ''}');
    if (us == null || us == 0) return null;
    return DateTime.fromMillisecondsSinceEpoch(us ~/ 1000 - 11644473600000);
  }

  // ------------------------------------------------- file HTML dấu trang
  /// Đọc file HTML dấu trang (định dạng Netscape) – mọi trình duyệt đều xuất được:
  /// Chrome, Edge, Cốc Cốc, Firefox, Safari, Opera...
  static List<ImportedBookmark> parseNetscapeHtml(String html) {
    final out = <ImportedBookmark>[];
    final stack = <String?>[]; // null = thư mục gốc (không tính vào đường dẫn)
    String? pendingFolder;
    var pendingIsRoot = false;
    var depth = 0;
    final re = RegExp(
      r'<H3([^>]*)>(.*?)</H3>|<A\s([^>]*)>(.*?)</A>|<DL[^>]*>|</DL>',
      caseSensitive: false,
      dotAll: true,
    );
    for (final m in re.allMatches(html)) {
      final tag = m.group(0)!;
      if (m.group(2) != null) {
        final attrs = m.group(1)!.toUpperCase();
        pendingFolder = _text(m.group(2)!);
        // Thư mục đặc biệt: Thanh dấu trang / Dấu trang khác (Chrome, Edge, Firefox).
        pendingIsRoot = depth <= 1 &&
            (attrs.contains('PERSONAL_TOOLBAR_FOLDER') || attrs.contains('UNFILED_BOOKMARKS_FOLDER'));
      } else if (m.group(4) != null) {
        final href = RegExp(r'HREF\s*=\s*"([^"]*)"', caseSensitive: false).firstMatch(m.group(3)!);
        if (href == null) continue;
        final url = _entities(href.group(1)!);
        final add = RegExp(r'ADD_DATE\s*=\s*"(\d+)"', caseSensitive: false).firstMatch(m.group(3)!);
        final secs = add == null ? null : int.tryParse(add.group(1)!);
        out.add(ImportedBookmark(
          _text(m.group(4)!).isEmpty ? url : _text(m.group(4)!),
          url,
          [for (final f in stack) if (f != null) f],
          added: secs == null ? null : DateTime.fromMillisecondsSinceEpoch(secs * 1000),
        ));
      } else if (tag.startsWith('</')) {
        if (stack.isNotEmpty) stack.removeLast();
        depth--;
      } else {
        // <DL>: mở nội dung của thư mục vừa đọc tên (thẻ DL đầu tiên là gốc).
        depth++;
        if (depth > 1) stack.add(pendingIsRoot ? null : pendingFolder);
        pendingFolder = null;
        pendingIsRoot = false;
      }
    }
    return out;
  }

  static String _text(String s) => _entities(s.replaceAll(RegExp(r'<[^>]*>'), '')).trim();

  static String _entities(String s) => s
      .replaceAllMapped(RegExp(r'&#(x?)([0-9a-fA-F]+);'), (m) {
        final code = int.tryParse(m.group(2)!, radix: m.group(1)!.isEmpty ? 10 : 16);
        return code == null ? m.group(0)! : String.fromCharCode(code);
      })
      .replaceAll('&lt;', '<')
      .replaceAll('&gt;', '>')
      .replaceAll('&quot;', '"')
      .replaceAll('&#39;', "'")
      .replaceAll('&nbsp;', ' ')
      .replaceAll('&amp;', '&');

  /// Xuất Yêu thích của Kii ra HTML (nhập được vào mọi trình duyệt khác).
  static String exportNetscapeHtml(
      List<({String title, String url, DateTime time})> favorites,
      Map<String, List<({String title, String url, DateTime time})>> folders) {
    String esc(String s) => s
        .replaceAll('&', '&amp;')
        .replaceAll('<', '&lt;')
        .replaceAll('>', '&gt;')
        .replaceAll('"', '&quot;');
    String item(({String title, String url, DateTime time}) b) =>
        '<DT><A HREF="${esc(b.url)}" ADD_DATE="${b.time.millisecondsSinceEpoch ~/ 1000}">'
        '${esc(b.title)}</A>\n';
    final sb = StringBuffer('<!DOCTYPE NETSCAPE-Bookmark-file-1>\n'
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">\n'
        '<TITLE>Bookmarks</TITLE>\n<H1>Bookmarks</H1>\n<DL><p>\n'
        '<DT><H3 PERSONAL_TOOLBAR_FOLDER="true">Thanh Yêu thích</H3>\n<DL><p>\n');
    favorites.forEach((b) => sb.write(item(b)));
    sb.write('</DL><p>\n');
    folders.forEach((name, list) {
      sb.write('<DT><H3>${esc(name)}</H3>\n<DL><p>\n');
      list.forEach((b) => sb.write(item(b)));
      sb.write('</DL><p>\n');
    });
    sb.write('</DL><p>\n');
    return sb.toString();
  }

  // ------------------------------------------------- tìm trình duyệt trên máy
  static List<BrowserProfile>? _cache;

  /// Tìm Chrome, Edge, Cốc Cốc, Brave, Opera, Vivaldi trên Windows (đọc trực tiếp
  /// file dấu trang, kể cả khi trình duyệt đó đang mở).
  static List<BrowserProfile> detect({bool refresh = false}) {
    if (!Platform.isWindows) return const [];
    if (_cache != null && !refresh) return _cache!;
    final local = Platform.environment['LOCALAPPDATA'] ?? '';
    final roaming = Platform.environment['APPDATA'] ?? '';
    final sep = Platform.pathSeparator;
    String j(List<String> p) => p.join(sep);
    final found = <BrowserProfile>[];

    void chromium(String browser, String userData) {
      final dir = Directory(userData);
      if (!dir.existsSync()) return;
      final names = <String, String>{};
      try {
        final ls = jsonDecode(File(j([userData, 'Local State'])).readAsStringSync());
        final cache = (ls as Map)['profile']?['info_cache'];
        if (cache is Map) {
          cache.forEach((k, v) => names['$k'] = v is Map ? '${v['name'] ?? k}' : '$k');
        }
      } catch (_) {}
      final dirs = <String>{...names.keys};
      try {
        for (final e in dir.listSync().whereType<Directory>()) {
          final n = e.path.split(sep).last;
          if (n == 'Default' || n.startsWith('Profile ')) dirs.add(n);
        }
      } catch (_) {}
      final sorted = dirs.toList()..sort((a, b) => a == 'Default' ? -1 : (b == 'Default' ? 1 : a.compareTo(b)));
      for (final d in sorted) {
        final p = BrowserProfile(browser, sorted.length > 1 ? (names[d] ?? d) : '', j([userData, d]));
        if (p.hasBookmarks || p.hasHistory) found.add(p);
      }
    }

    chromium('Google Chrome', j([local, 'Google', 'Chrome', 'User Data']));
    chromium('Microsoft Edge', j([local, 'Microsoft', 'Edge', 'User Data']));
    chromium('Cốc Cốc', j([local, 'CocCoc', 'Browser', 'User Data']));
    chromium('Brave', j([local, 'BraveSoftware', 'Brave-Browser', 'User Data']));
    chromium('Vivaldi', j([local, 'Vivaldi', 'User Data']));
    chromium('Chromium', j([local, 'Chromium', 'User Data']));
    for (final opera in [('Opera', 'Opera Stable'), ('Opera GX', 'Opera GX Stable')]) {
      final p = BrowserProfile(opera.$1, '', j([roaming, 'Opera Software', opera.$2]));
      if (p.hasBookmarks || p.hasHistory) found.add(p);
    }
    // Firefox: mỗi thư mục trong Profiles có places.sqlite là một hồ sơ.
    final ff = Directory(j([roaming, 'Mozilla', 'Firefox', 'Profiles']));
    if (ff.existsSync()) {
      final dirs = ff.listSync().whereType<Directory>()
          .where((d) => File(j([d.path, 'places.sqlite'])).existsSync())
          .toList();
      for (final d in dirs) {
        final raw = d.path.split(sep).last; // vd "abcd1234.default-release"
        final name = raw.contains('.') ? raw.substring(raw.indexOf('.') + 1) : raw;
        found.add(BrowserProfile('Firefox', dirs.length > 1 ? name : '', d.path, firefox: true));
      }
    }
    return _cache = found;
  }

  /// Dấu trang của một hồ sơ (Chromium: đọc JSON; Firefox: đọc places.sqlite).
  static Future<List<ImportedBookmark>> readBookmarks(BrowserProfile p) async {
    if (!p.hasBookmarks) return const [];
    if (p.firefox) return SqliteImport.firefoxBookmarks(p.bookmarksFile);
    return parseChromiumBookmarks(await File(p.bookmarksFile).readAsString());
  }

  /// Lịch sử của một hồ sơ (tối đa [SqliteImport.maxHistory] trang gần nhất).
  static Future<List<ImportedVisit>> readHistory(BrowserProfile p) async {
    if (!p.hasHistory) return const [];
    return p.firefox
        ? SqliteImport.firefoxHistory(p.historyFile)
        : SqliteImport.chromiumHistory(p.historyFile);
  }
}
