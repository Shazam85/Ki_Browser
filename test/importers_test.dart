import 'package:flutter_test/flutter_test.dart';
import 'package:ki_browser/importers/browser_import.dart';
import 'package:ki_browser/passwords/vault.dart';

const chromeJson = '''
{
  "checksum": "x",
  "roots": {
    "bookmark_bar": {
      "children": [
        {"date_added": "13350000000000000", "name": "VnExpress", "type": "url", "url": "https://vnexpress.net/"},
        {"children": [
          {"name": "GitHub", "type": "url", "url": "https://github.com/"},
          {"children": [{"name": "Dart", "type": "url", "url": "https://dart.dev/"}], "name": "Học", "type": "folder"}
        ], "name": "Công việc", "type": "folder"}
      ],
      "name": "Thanh dấu trang", "type": "folder"
    },
    "other": {"children": [{"name": "Zing", "type": "url", "url": "https://zingnews.vn/"}], "name": "Dấu trang khác", "type": "folder"},
    "synced": {"children": [], "name": "Dấu trang di động", "type": "folder"}
  },
  "version": 1
}
''';

// Định dạng Chrome/Edge xuất ra (Netscape)
const chromeHtml = '''<!DOCTYPE NETSCAPE-Bookmark-file-1>
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
    <DT><H3 ADD_DATE="1700000000" PERSONAL_TOOLBAR_FOLDER="true">Thanh dấu trang</H3>
    <DL><p>
        <DT><A HREF="https://vnexpress.net/" ADD_DATE="1700000001">VnExpress</A>
        <DT><H3 ADD_DATE="1700000002">Mua sắm &amp; Giải trí</H3>
        <DL><p>
            <DT><A HREF="https://shopee.vn/?a=1&amp;b=2" ADD_DATE="1700000003">Shopee &#8211; Sale</A>
        </DL><p>
    </DL><p>
    <DT><A HREF="https://tuoitre.vn/">Tuổi Trẻ</A>
</DL><p>
''';

// Định dạng Firefox xuất ra
const firefoxHtml = '''<!DOCTYPE NETSCAPE-Bookmark-file-1>
<meta http-equiv="Content-Type" content="text/html; charset=UTF-8">
<title>Bookmarks</title>
<h1>Bookmarks Menu</h1>
<dl><p>
    <dt><a href="https://www.mozilla.org/" add_date="1700000000">Mozilla</a>
    <dt><h3 add_date="1" last_modified="2" personal_toolbar_folder="true">Bookmarks Toolbar</h3>
    <dl><p>
        <dt><a href="https://dantri.com.vn/">Dân Trí</a>
    </dl><p>
    <dt><h3 add_date="1" unfiled_bookmarks_folder="true">Other Bookmarks</h3>
    <dl><p>
        <dt><h3>Tin tức</h3>
        <dl><p>
            <dt><a href="https://thanhnien.vn/">Thanh Niên</a>
        </dl><p>
    </dl><p>
</dl>
''';

void main() {
  test('đọc file Bookmarks của Chrome/Edge/Cốc Cốc', () {
    final r = BrowserImport.parseChromiumBookmarks(chromeJson);
    expect(r.map((e) => e.url), [
      'https://vnexpress.net/',
      'https://github.com/',
      'https://dart.dev/',
      'https://zingnews.vn/',
    ]);
    expect(r[0].folders, isEmpty);
    expect(r[1].folders, ['Công việc']);
    expect(r[2].folders, ['Công việc', 'Học']);
    expect(r[3].folders, isEmpty);
    expect(r[0].added!.year, greaterThan(2020));
  });

  test('đọc file HTML dấu trang của Chrome/Edge', () {
    final r = BrowserImport.parseNetscapeHtml(chromeHtml);
    expect(r.length, 3);
    expect(r[0].title, 'VnExpress');
    expect(r[0].folders, isEmpty);
    expect(r[1].url, 'https://shopee.vn/?a=1&b=2');
    expect(r[1].title, 'Shopee – Sale');
    expect(r[1].folders, ['Mua sắm & Giải trí']);
    expect(r[2].title, 'Tuổi Trẻ');
    expect(r[2].folders, isEmpty);
  });

  test('đọc file HTML dấu trang của Firefox', () {
    final r = BrowserImport.parseNetscapeHtml(firefoxHtml);
    expect(r.map((e) => e.title), ['Mozilla', 'Dân Trí', 'Thanh Niên']);
    expect(r[1].folders, isEmpty);
    expect(r[2].folders, ['Tin tức']);
  });

  test('xuất HTML của Ki đọc lại được', () {
    final t = DateTime(2025);
    final html = BrowserImport.exportNetscapeHtml(
      [(title: 'A & B', url: 'https://a.vn/?x=1&y=2', time: t)],
      {'Thư mục': [(title: 'C', url: 'https://c.vn/', time: t)]},
    );
    final r = BrowserImport.parseNetscapeHtml(html);
    expect(r.length, 2);
    expect(r[0].title, 'A & B');
    expect(r[0].url, 'https://a.vn/?x=1&y=2');
    expect(r[0].folders, isEmpty);
    expect(r[1].folders, ['Thư mục']);
  });

  test('đọc CSV mật khẩu (Chrome có dấu phẩy, ngoặc kép, xuống dòng)', () {
    final rows = PasswordVault.parseCsv(
        'name,url,username,password,note\r\n'
        'fb,https://www.facebook.com/,a@b.vn,"p,a""ss",\r\n'
        'g,https://accounts.google.com/,x,"dòng1\ndòng2",ghi chú\r\n');
    expect(rows.length, 3);
    expect(rows[1][3], 'p,a"ss');
    expect(rows[2][3], 'dòng1\ndòng2');
    expect(rows[2][4], 'ghi chú');
  });

  test('origin của trang', () {
    expect(originOf('https://www.facebook.com/login?x=1'), 'https://www.facebook.com');
    expect(originOf('chrome://settings'), isNull);
    expect(originOf('android://abc@com.app/'), isNull);
  });
}
