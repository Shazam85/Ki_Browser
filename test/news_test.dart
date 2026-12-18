import 'package:flutter_test/flutter_test.dart';
import 'package:ki_browser/services/news.dart';

const vnexpress = '''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Tin mới nhất - VnExpress RSS</title>
<item>
<title>Giá vàng tăng mạnh &amp; lập kỷ lục</title>
<description><![CDATA[<a href="https://vnexpress.net/gia-vang-1.html"><img src="https://i1-kinhdoanh.vnecdn.net/anh.jpg?w=1200&amp;h=0"></a></br>Giá vàng miếng hôm nay...]]></description>
<pubDate>Thu, 17 Dec 2026 14:05:00 +0700</pubDate>
<link>https://vnexpress.net/gia-vang-1.html</link>
<guid>https://vnexpress.net/gia-vang-1.html</guid>
</item>
<item><title><![CDATA[Đội tuyển Việt Nam thắng 2-0]]></title>
<link><![CDATA[https://vnexpress.net/bong-da-2.html]]></link>
<enclosure type="image/jpeg" length="1200" url="https://i1-thethao.vnecdn.net/b.jpg"/>
<pubDate>Thu, 17 Dec 2026 13:00:00 +0700</pubDate></item>
</channel></rss>''';

const google = '''<rss version="2.0"><channel>
<item><title>Thủ tướng chỉ đạo về giá điện - Báo Chính phủ</title>
<link>https://news.google.com/rss/articles/CBMiabc?oc=5</link>
<pubDate>Thu, 17 Dec 2026 07:00:00 GMT</pubDate>
<description>&lt;a href="https://news.google.com/x"&gt;Thủ tướng...&lt;/a&gt;</description>
<source url="https://baochinhphu.vn">Báo Chính phủ</source></item>
</channel></rss>''';

void main() {
  test('đọc RSS VnExpress: tiêu đề, ảnh, thời gian', () {
    final r = News.parseRss(vnexpress, 'VnExpress');
    expect(r.length, 2);
    expect(r[0].title, 'Giá vàng tăng mạnh & lập kỷ lục');
    expect(r[0].link, 'https://vnexpress.net/gia-vang-1.html');
    expect(r[0].image, 'https://i1-kinhdoanh.vnecdn.net/anh.jpg?w=1200&h=0');
    expect(r[0].time!.toUtc(), DateTime.utc(2026, 12, 17, 7, 5));
    expect(r[1].title, 'Đội tuyển Việt Nam thắng 2-0');
    expect(r[1].link, 'https://vnexpress.net/bong-da-2.html');
    expect(r[1].image, 'https://i1-thethao.vnecdn.net/b.jpg');
  });

  test('đọc Google News: tách tên báo khỏi tiêu đề', () {
    final r = News.parseRss(google, 'Google News');
    expect(r.single.title, 'Thủ tướng chỉ đạo về giá điện');
    expect(r.single.source, 'Báo Chính phủ');
    expect(r.single.time!.toUtc(), DateTime.utc(2026, 12, 17, 7, 0));
  });
}
