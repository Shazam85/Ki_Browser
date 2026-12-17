import 'dart:io';
import 'dart:isolate';

import 'package:sqlite3/sqlite3.dart';

import 'browser_import.dart';

/// Một trang trong lịch sử của trình duyệt khác.
class ImportedVisit {
  ImportedVisit(this.title, this.url, this.time);
  final String title;
  final String url;
  final DateTime time;
}

/// Đọc cơ sở dữ liệu SQLite của trình duyệt khác (lịch sử Chrome/Edge/Cốc Cốc,
/// dấu trang + lịch sử Firefox). Luôn đọc trên BẢN SAO ở thư mục tạm nên không
/// ảnh hưởng – và không bị khóa bởi – trình duyệt đang mở.
class SqliteImport {
  static const maxHistory = 3000;

  /// Chép file (và file -wal/-journal đi kèm) sang thư mục tạm.
  static String _copy(String path) {
    final tmp = Directory.systemTemp.createTempSync('ki_import_');
    final name = path.split(Platform.pathSeparator).last;
    final dest = '${tmp.path}${Platform.pathSeparator}$name';
    try {
      File(path).copySync(dest);
    } on FileSystemException catch (e) {
      throw FileSystemException(
          'Trình duyệt đang khóa file dữ liệu. Hãy đóng trình duyệt đó rồi thử lại.', path, e.osError);
    }
    for (final ext in ['-wal', '-journal']) {
      final side = File('$path$ext');
      if (side.existsSync()) {
        try {
          side.copySync('$dest$ext');
        } catch (_) {}
      }
    }
    return dest;
  }

  static void _cleanup(String copy) {
    try {
      File(copy).parent.deleteSync(recursive: true);
    } catch (_) {}
  }

  static bool _web(String url) => url.startsWith('http://') || url.startsWith('https://');

  /// Lịch sử Chrome / Edge / Cốc Cốc / Brave / Opera / Vivaldi (file "History").
  static Future<List<ImportedVisit>> chromiumHistory(String historyFile) =>
      Isolate.run(() {
        final copy = _copy(historyFile);
        try {
          final db = sqlite3.open(copy);
          try {
            final rows = db.select(
                'SELECT url, title, last_visit_time FROM urls '
                'WHERE hidden = 0 AND last_visit_time > 0 '
                'ORDER BY last_visit_time DESC LIMIT ?',
                [maxHistory]);
            return [
              for (final r in rows)
                if (_web('${r['url']}'))
                  ImportedVisit('${r['title'] ?? ''}', '${r['url']}',
                      DateTime.fromMillisecondsSinceEpoch(
                          (r['last_visit_time'] as int) ~/ 1000 - 11644473600000)),
            ];
          } finally {
            db.close();
          }
        } finally {
          _cleanup(copy);
        }
      });

  /// Lịch sử Firefox (places.sqlite).
  static Future<List<ImportedVisit>> firefoxHistory(String placesFile) => Isolate.run(() {
        final copy = _copy(placesFile);
        try {
          final db = sqlite3.open(copy);
          try {
            final rows = db.select(
                'SELECT url, title, last_visit_date FROM moz_places '
                'WHERE hidden = 0 AND visit_count > 0 AND last_visit_date IS NOT NULL '
                'ORDER BY last_visit_date DESC LIMIT ?',
                [maxHistory]);
            return [
              for (final r in rows)
                if (_web('${r['url']}'))
                  ImportedVisit('${r['title'] ?? ''}', '${r['url']}',
                      DateTime.fromMillisecondsSinceEpoch((r['last_visit_date'] as int) ~/ 1000)),
            ];
          } finally {
            db.close();
          }
        } finally {
          _cleanup(copy);
        }
      });

  /// Dấu trang Firefox: thanh dấu trang, menu dấu trang, dấu trang khác, di động.
  static Future<List<ImportedBookmark>> firefoxBookmarks(String placesFile) => Isolate.run(() {
        final copy = _copy(placesFile);
        try {
          final db = sqlite3.open(copy);
          try {
            final folders = <int, ({int parent, String title, String guid})>{};
            for (final r in db.select(
                'SELECT id, parent, title, guid FROM moz_bookmarks WHERE type = 2')) {
              folders[r['id'] as int] = (
                parent: (r['parent'] as int?) ?? 0,
                title: '${r['title'] ?? ''}',
                guid: '${r['guid'] ?? ''}',
              );
            }
            const roots = {'root________', 'menu________', 'toolbar_____', 'unfiled_____', 'mobile______'};
            List<String>? path(int id) {
              final out = <String>[];
              var cur = id;
              for (var guard = 0; guard < 50; guard++) {
                final f = folders[cur];
                if (f == null) break;
                if (f.guid == 'tags________') return null; // thẻ (tags) – không phải dấu trang
                if (!roots.contains(f.guid)) out.insert(0, f.title);
                cur = f.parent;
              }
              return out;
            }

            final rows = db.select(
                'SELECT b.parent, b.title, b.dateAdded, p.url FROM moz_bookmarks b '
                'JOIN moz_places p ON p.id = b.fk WHERE b.type = 1 '
                'ORDER BY b.parent, b.position');
            final out = <ImportedBookmark>[];
            for (final r in rows) {
              final url = '${r['url']}';
              final folder = path(r['parent'] as int);
              if (folder == null || !_web(url)) continue;
              final added = r['dateAdded'] as int?;
              out.add(ImportedBookmark(
                '${r['title'] ?? ''}'.isEmpty ? url : '${r['title']}',
                url,
                folder,
                added: added == null ? null : DateTime.fromMillisecondsSinceEpoch(added ~/ 1000),
              ));
            }
            return out;
          } finally {
            db.close();
          }
        } finally {
          _cleanup(copy);
        }
      });
}
