/// Kiểm tra chính tả tiếng Việt theo luật ghép vần (âm đầu + vần + thanh).
///
/// Không cần từ điển: một âm tiết tiếng Việt hợp lệ khi phần âm đầu, phần vần
/// thuộc danh sách chuẩn, đúng quy tắc c/k/q, g/gh, ng/ngh và vần kết thúc bằng
/// c, ch, p, t chỉ đi với thanh sắc hoặc nặng. Bắt được lỗi gõ phổ biến như
/// "nguời", "đươc", "ngườì", "ghà", "kà".
class ViSpell {
  // Nguyên âm có dấu thanh: mỗi chuỗi = [không dấu, sắc, huyền, hỏi, ngã, nặng].
  static const _toneTable = [
    'aáàảãạ', 'ăắằẳẵặ', 'âấầẩẫậ', 'eéèẻẽẹ', 'êếềểễệ', 'iíìỉĩị',
    'oóòỏõọ', 'ôốồổỗộ', 'ơớờởỡợ', 'uúùủũụ', 'ưứừửữự', 'yýỳỷỹỵ',
  ];

  /// ký tự có dấu thanh -> (nguyên âm gốc, thanh 0..5)
  static final Map<String, (String, int)> _decompose = {
    for (final row in _toneTable)
      for (var t = 0; t < 6; t++) row[t]: (row[0], t),
  };

  static final Map<String, List<String>> _toned = {
    for (final row in _toneTable) row[0]: [for (var t = 0; t < 6; t++) row[t]],
  };

  static const _onsets = [
    'ngh', 'ng', 'nh', 'ch', 'gh', 'gi', 'kh', 'ph', 'qu', 'th', 'tr',
    'b', 'c', 'd', 'đ', 'g', 'h', 'k', 'l', 'm', 'n', 'p', 'r', 's', 't', 'v', 'x', '',
  ];

  static final Set<String> _rimes = {
    // a ă â
    'a', 'ac', 'ach', 'ai', 'am', 'an', 'ang', 'anh', 'ao', 'ap', 'at', 'au', 'ay',
    'ăc', 'ăm', 'ăn', 'ăng', 'ăp', 'ăt',
    'âc', 'âm', 'ân', 'âng', 'âp', 'ât', 'âu', 'ây',
    // e ê
    'e', 'ec', 'em', 'en', 'eng', 'eo', 'ep', 'et',
    'ê', 'êch', 'êm', 'ên', 'ênh', 'êp', 'êt', 'êu',
    // i iê
    'i', 'ia', 'ich', 'im', 'in', 'inh', 'ip', 'it', 'iu',
    'iêc', 'iêm', 'iên', 'iêng', 'iêp', 'iêt', 'iêu',
    // o oa oă oe
    'o', 'oc', 'oi', 'om', 'on', 'ong', 'op', 'ot', 'ooc', 'oong',
    'oa', 'oac', 'oach', 'oai', 'oam', 'oan', 'oang', 'oanh', 'oao', 'oap', 'oat', 'oay',
    'oăc', 'oăm', 'oăn', 'oăng', 'oăt',
    'oe', 'oen', 'oeo', 'oet',
    // ô ơ
    'ô', 'ôc', 'ôi', 'ôm', 'ôn', 'ông', 'ôp', 'ôt',
    'ơ', 'ơi', 'ơm', 'ơn', 'ơp', 'ơt',
    // u uâ uê uô uơ uy
    'u', 'ua', 'uc', 'ui', 'um', 'un', 'ung', 'up', 'ut',
    'uân', 'uâng', 'uât', 'uây', 'uê', 'uêch', 'uênh', 'uơ',
    'uôc', 'uôi', 'uôm', 'uôn', 'uông', 'uôt',
    'uy', 'uya', 'uych', 'uyên', 'uyêt', 'uyn', 'uynh', 'uyp', 'uyt', 'uyu',
    // ư ươ
    'ư', 'ưa', 'ưc', 'ưi', 'ưm', 'ưn', 'ưng', 'ưt', 'ưu',
    'ươc', 'ươi', 'ươm', 'ươn', 'ương', 'ươp', 'ươt', 'ươu',
    // y yê
    'y', 'yêm', 'yên', 'yêng', 'yêt', 'yêu',
  };

  /// Sau "qu", chữ u đã là âm đệm: quả = qu + a, quốc = qu + ôc,
  /// quỳnh = qu + (u)ynh, quân = qu + (u)ân, quê = qu + (u)ê.
  static final Set<String> _quRimes = {
    for (final r in _rimes)
      if (!r.startsWith('u') && !r.startsWith('ư') && !r.startsWith('o')) r,
    for (final r in _rimes)
      if (r.startsWith('u') && r.length > 1) r.substring(1),
  };

  static const _front = ['i', 'e', 'ê', 'y'];

  /// Chữ có dấu tiếng Việt (để biết từ này là tiếng Việt).
  static final _viChars = RegExp(r'[ăâđêôơưáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]',
      caseSensitive: false);

  /// Ghép dấu kết hợp (Unicode tổ hợp / NFD: "u" + U+031B + U+0300) thành ký tự dựng sẵn.
  static String normalize(String s) {
    if (!s.runes.any((r) => r >= 0x300 && r <= 0x36F)) return s;
    const tones = {0x301: 1, 0x300: 2, 0x309: 3, 0x303: 4, 0x323: 5};
    const quality = {
      0x302: {'a': 'â', 'e': 'ê', 'o': 'ô'}, // mũ
      0x306: {'a': 'ă'}, // trăng
      0x31B: {'o': 'ơ', 'u': 'ư'}, // móc
    };
    final out = StringBuffer();
    final runes = s.runes.toList();
    for (var i = 0; i < runes.length; i++) {
      final c = String.fromCharCode(runes[i]);
      var j = i + 1;
      final marks = <int>[];
      while (j < runes.length && runes[j] >= 0x300 && runes[j] <= 0x36F) {
        marks.add(runes[j]);
        j++;
      }
      if (marks.isEmpty) {
        out.write(c);
        continue;
      }
      final upper = c != c.toLowerCase();
      var base = c.toLowerCase();
      var tone = 0;
      final rest = <int>[];
      for (final m in marks) {
        final q = quality[m]?[base];
        if (q != null) {
          base = q;
        } else if (tones.containsKey(m) && _toned.containsKey(base) && tone == 0) {
          tone = tones[m]!;
        } else {
          rest.add(m);
        }
      }
      var r = tone == 0 ? base : _toned[base]![tone];
      if (upper) r = r.toUpperCase();
      out.write(r);
      out.write(String.fromCharCodes(rest));
      i = j - 1;
    }
    return out.toString();
  }

  /// Tách thanh: "người" -> ("ngươi", 2). Trả về null nếu có từ 2 dấu thanh trở lên.
  static (String, int)? _split(String w) {
    final b = StringBuffer();
    var tone = 0;
    for (final ch in w.split('')) {
      final d = _decompose[ch];
      if (d == null) {
        b.write(ch);
      } else {
        if (d.$2 != 0) {
          if (tone != 0) return null;
          tone = d.$2;
        }
        b.write(d.$1);
      }
    }
    return (b.toString(), tone);
  }

  static bool _validBase(String base, int tone) {
    for (final on in _onsets) {
      if (!base.startsWith(on)) continue;
      final rime = base.substring(on.length);
      if (rime.isEmpty) continue;
      if (on == 'qu') {
        if (!_quRimes.contains(rime)) continue;
      } else if (!_rimes.contains(rime)) {
        continue;
      }
      final first = rime[0];
      final front = _front.contains(first);
      // c/k: k trước i e ê y; c trước các âm khác. gh, ngh chỉ trước i e ê.
      if (on == 'k' && !front) continue;
      if (on == 'c' && front) continue;
      if ((on == 'gh' || on == 'ngh') && !(front && first != 'y')) continue;
      if (on == 'g' && (first == 'e' || first == 'ê')) continue;
      if (on == 'ng' && front) continue; // phải viết "ngh" trước i, e, ê
      if (on == 'gi' && first == 'i') continue;
      // Vần kết thúc bằng c, ch, p, t chỉ mang thanh sắc (1) hoặc nặng (5).
      if (RegExp(r'(c|ch|p|t)$').hasMatch(rime) && tone != 1 && tone != 5) continue;
      return true;
    }
    return false;
  }

  /// Âm tiết (một từ, không có khoảng trắng) có hợp lệ không.
  static bool isValidSyllable(String word) {
    final w = normalize(word).toLowerCase();
    if (w.isEmpty) return true;
    final sp = _split(w);
    if (sp == null) return false;
    return _validBase(sp.$1, sp.$2);
  }

  /// Chỉ kiểm tra từ có dấu tiếng Việt (từ không dấu có thể là tiếng Anh, tên riêng...).
  static bool isMisspelled(String word) {
    final w = normalize(word);
    // Âm tiết dài nhất: "nghiêng" (7 chữ). Chữ cái đơn ("chữ ă") bỏ qua.
    if (w.length < 2 || w.length > 8 || !_viChars.hasMatch(w)) return false;
    if (_allow.contains(w.toLowerCase())) return false;
    if (RegExp(r'[0-9fjwz]', caseSensitive: false).hasMatch(w)) return true;
    return !isValidSyllable(w);
  }

  /// Tên riêng hợp lệ nhưng không theo luật chung.
  static const _allow = {'kạn'};

  /// Gợi ý sửa (tối đa [max]), giữ kiểu chữ hoa/thường của từ gốc.
  static List<String> suggest(String word, {int max = 5}) {
    final w = normalize(word).toLowerCase();
    final seen = <String>{};
    final out = <String>[];
    void tryAdd(String c) {
      if (out.length >= max || c.isEmpty || c == w) return;
      final sp = _split(c);
      if (sp == null || !_validBase(sp.$1, sp.$2)) return;
      final key = '${sp.$1}|${sp.$2}';
      if (seen.add(key)) out.add(c);
    }

    final sp = _split(w);
    final base = sp?.$1 ?? _split(_stripTones(w))!.$1;
    final tone = sp?.$2 ?? 0;

    String place(String b, int t) {
      // Đặt dấu theo kiểu thường gặp: vần có nguyên âm đôi/ba -> dấu ở nguyên âm có mũ/móc,
      // hoặc nguyên âm thứ 2 nếu có phụ âm cuối, ngược lại nguyên âm đầu.
      if (t == 0) return b;
      final idx = [for (var i = 0; i < b.length; i++) if (_toned.containsKey(b[i])) i];
      if (idx.isEmpty) return b;
      var pos = idx.lastWhere((i) => 'ăâêôơư'.contains(b[i]), orElse: () => -1);
      if (pos < 0) {
        final hasCoda = idx.last < b.length - 1;
        pos = idx.length >= 2 && (hasCoda || idx.length == 3) ? idx[1] : idx.first;
        // "qu", "gi": u/i thuộc âm đầu
        if ((b.startsWith('qu') || b.startsWith('gi')) && pos == idx.first && idx.length > 1) {
          pos = idx[1];
        }
      }
      return b.substring(0, pos) + _toned[b[pos]]![t] + b.substring(pos + 1);
    }

    // 1. Đổi dấu thanh (vd "đươc" -> "được", "đước").
    for (final t in [tone, 5, 1, 2, 3, 4, 0]) {
      tryAdd(place(base, t));
    }
    // 2. Đổi dấu mũ/móc/trăng của một chữ (u->ư, o->ơ, a->â, d->đ...).
    const variants = {
      'a': 'ăâ', 'ă': 'aâ', 'â': 'aă', 'e': 'ê', 'ê': 'e', 'o': 'ôơ', 'ô': 'oơ', 'ơ': 'oô',
      'u': 'ư', 'ư': 'u', 'd': 'đ', 'đ': 'd', 'i': 'y', 'y': 'i',
    };
    for (var i = 0; i < base.length; i++) {
      for (final v in (variants[base[i]] ?? '').split('')) {
        if (v.isEmpty) continue;
        final b = base.substring(0, i) + v + base.substring(i + 1);
        for (final t in [tone, 5, 1]) {
          tryAdd(place(b, t));
        }
      }
    }
    // 3. Bỏ / đảo / thêm một chữ.
    for (var i = 0; i < base.length; i++) {
      tryAdd(place(base.substring(0, i) + base.substring(i + 1), tone));
      if (i + 1 < base.length) {
        tryAdd(place(base.substring(0, i) + base[i + 1] + base[i] + base.substring(i + 2), tone));
      }
    }
    const letters = 'aăâeêioôơuưyhgnctm';
    for (var i = 0; i <= base.length; i++) {
      for (final l in letters.split('')) {
        tryAdd(place(base.substring(0, i) + l + base.substring(i), tone));
      }
    }
    return [for (final s in out) _matchCase(word, s)];
  }

  static String _stripTones(String w) =>
      w.split('').map((c) => _decompose[c]?.$1 ?? c).join();

  static String _matchCase(String original, String s) {
    if (original.isNotEmpty && original == original.toUpperCase() && original.length > 1) {
      return s.toUpperCase();
    }
    if (original.isNotEmpty && original[0] != original[0].toLowerCase()) {
      return s[0].toUpperCase() + s.substring(1);
    }
    return s;
  }

  /// Dùng cho cầu nối JavaScript: nhận danh sách từ, trả về {từ sai: [gợi ý]}.
  static Map<String, List<String>> check(Iterable<String> words) => {
        for (final w in words.toSet())
          if (isMisspelled(w)) w: suggest(w),
      };
}
