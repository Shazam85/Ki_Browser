import 'package:flutter_test/flutter_test.dart';
import 'package:ki_browser/spell/vi_spell.dart';

void main() {
  test('không báo nhầm câu tiếng Việt đúng', () {
    const text = 'Người Việt Nam được quyền tự do ngôn luận. Quốc gia khuyến khích '
        'nghiên cứu khoa học; giờ này gì cũng nghiêng về quỳnh hoa, khuya rồi, thuở ấy '
        'hoà bình, hòa thuận, quýt ngọt, chuyện nghĩa tình, nhường nhịn, ĐƯỜNG PHỐ, '
        'Thành phố Hồ Chí Minh, Bắc Kạn, xoong nồi, boong tàu, quân đội, quê hương, '
        'luỹ tre, thuỷ triều, khoắng, ngoằn ngoèo, oẳn tù tì, giếng nước, gìn giữ.';
    final words = RegExp(r'[^\W\d_]+', unicode: true).allMatches(text).map((m) => m[0]!);
    final bad = [for (final w in words) if (ViSpell.isMisspelled(w)) w];
    expect(bad, isEmpty);
  });

  test('bỏ qua từ không dấu (có thể là tiếng Anh)', () {
    for (final w in ['hello', 'world', 'browser', 'nguoi', 'Ki']) {
      expect(ViSpell.isMisspelled(w), isFalse, reason: w);
    }
  });

  test('bắt lỗi gõ thường gặp', () {
    for (final w in ['nguời', 'đươc', 'ngườì', 'ghà', 'kà', 'cưỡì', 'thuổc', 'đuờng', 'tiêt', 'ngìa']) {
      expect(ViSpell.isMisspelled(w), isTrue, reason: w);
    }
  });

  test('gợi ý sửa đúng từ', () {
    expect(ViSpell.suggest('đươc'), contains('được'));
    expect(ViSpell.suggest('nguời'), contains('người'));
    expect(ViSpell.suggest('tiêt'), anyOf(contains('tiết'), contains('tiệt')));
    expect(ViSpell.suggest('Đuờng'), contains('Đường'));
    expect(ViSpell.suggest('ghà'), contains('gà'));
  });

  test('chuẩn hóa Unicode tổ hợp (NFD)', () {
    // "người" dạng tổ hợp: n g u+móc o+móc+huyền i
    const nfd = 'ngu\u031Bo\u031B\u0300i';
    expect(ViSpell.normalize(nfd), 'người');
    expect(ViSpell.isMisspelled(nfd), isFalse);
    expect(ViSpell.normalize('Vie\u0323\u0302t'), 'Việt');
  });

  test('check() cho cầu nối JavaScript', () {
    final r = ViSpell.check(['người', 'nguời', 'hello', 'nguời']);
    expect(r.keys, ['nguời']);
    expect(r['nguời'], contains('người'));
  });
}
