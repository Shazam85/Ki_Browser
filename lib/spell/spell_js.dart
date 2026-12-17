import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'vi_spell.dart';

/// Kiểm tra chính tả tiếng Việt khi gõ trong trang web (Windows chưa có bộ kiểm tra
/// tiếng Việt sẵn; tiếng Anh vẫn do bộ kiểm tra của Windows đảm nhiệm).
///
/// - Ô soạn thảo (Gmail, Facebook, Messenger… dùng contenteditable): gạch chân bằng
///   CSS Custom Highlight API.
/// - textarea / input: gạch chân trên một lớp "gương" trong suốt đặt chồng lên ô nhập.
/// - Chuột phải vào chữ sai: gợi ý sửa, Bỏ qua, Thêm vào từ điển.
const kiSpellJs = r'''(function(){
  if (window.__kiSpell) return; window.__kiSpell = true;
  var H = function(){ return window.flutter_inappwebview; };
  var WORD = /[A-Za-z\u00C0-\u024F\u1E00-\u1EFF\u0300-\u036F]+/g;
  var NONASCII = /[^\x00-\x7F]/;
  var known = Object.create(null);   // từ -> mảng gợi ý (sai) | null (đúng)
  var ignored = Object.create(null);
  var COLOR = '#e53935';

  var css = document.createElement('style');
  css.textContent = '::highlight(ki-spell){text-decoration:underline wavy ' + COLOR + ';text-decoration-skip-ink:none;}';
  (document.head || document.documentElement).appendChild(css);

  function editable(el){
    if (!el || el.nodeType !== 1) return null;
    if (el.tagName === 'TEXTAREA') return el;
    if (el.tagName === 'INPUT') {
      var t = (el.getAttribute('type') || 'text').toLowerCase();
      return (t === 'text' || t === 'search') ? el : null;
    }
    if (el.isContentEditable) {
      var root = el;
      while (root.parentElement && root.parentElement.isContentEditable) root = root.parentElement;
      return root;
    }
    return null;
  }
  function isField(el){ return el.tagName === 'TEXTAREA' || el.tagName === 'INPUT'; }
  function textOf(el){ return isField(el) ? el.value : (el.innerText || ''); }
  function bad(w){ var k = known[w]; return k && !ignored[w] ? k : null; }

  // ---------------------------------------------------------- kiểm tra
  var timers = new WeakMap();
  function schedule(el){
    clearTimeout(timers.get(el));
    timers.set(el, setTimeout(function(){ check(el); }, 450));
  }
  function check(el){
    if (el.spellcheck === false) return;
    var words = (textOf(el).match(WORD) || []).filter(function(w){ return NONASCII.test(w); });
    var ask = words.filter(function(w){ return !(w in known); });
    var uniq = Array.from(new Set(ask)).slice(0, 300);
    if (!uniq.length) { render(el); return; }
    try {
      H().callHandler('kiSpell', {words: uniq}).then(function(r){
        uniq.forEach(function(w){ known[w] = (r && r[w]) ? r[w] : null; });
        render(el);
      });
    } catch (e) {}
  }

  // ------------------------------------------------- vẽ gạch chân
  var ceRanges = new Map();
  function render(el){
    if (isField(el)) renderField(el); else renderCE(el);
  }
  function renderCE(el){
    if (!window.CSS || !CSS.highlights || typeof Highlight === 'undefined') return;
    var ranges = [];
    var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    var n;
    while ((n = walker.nextNode())) {
      var s = n.nodeValue, m; WORD.lastIndex = 0;
      while ((m = WORD.exec(s))) {
        if (bad(m[0])) {
          var r = document.createRange();
          r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
          ranges.push(r);
        }
      }
    }
    ceRanges.set(el, ranges);
    var all = [];
    ceRanges.forEach(function(v, k){ if (k.isConnected) all = all.concat(v); else ceRanges.delete(k); });
    CSS.highlights.set('ki-spell', new Highlight(...all));
  }

  var PROPS = ['fontFamily','fontSize','fontWeight','fontStyle','fontVariant','letterSpacing','wordSpacing',
    'lineHeight','textAlign','textIndent','textTransform','paddingTop','paddingRight','paddingBottom',
    'paddingLeft','borderTopWidth','borderRightWidth','borderBottomWidth','borderLeftWidth','boxSizing','tabSize','direction'];
  function esc(s){ return s.replace(/[&<>]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;'}[c]; }); }
  function mirror(el){
    var m = el.__kiMirror;
    if (!m) {
      m = document.createElement('div');
      m.setAttribute('aria-hidden', 'true');
      m.setAttribute('data-ki-mirror', '1');
      m.style.cssText = 'position:absolute;pointer-events:none;overflow:hidden;color:transparent;' +
        'background:transparent;z-index:2147483646;margin:0;border-style:solid;border-color:transparent;';
      document.documentElement.appendChild(m);
      el.__kiMirror = m;
      el.addEventListener('scroll', function(){ place(el); });
    }
    return m;
  }
  function place(el){
    var m = el.__kiMirror; if (!m) return;
    var cs = getComputedStyle(el), r = el.getBoundingClientRect();
    PROPS.forEach(function(p){ m.style[p] = cs[p]; });
    m.style.left = (r.left + window.scrollX) + 'px';
    m.style.top = (r.top + window.scrollY) + 'px';
    m.style.width = r.width + 'px';
    m.style.height = r.height + 'px';
    if (el.tagName === 'INPUT') {
      m.style.whiteSpace = 'pre';
      var inner = r.height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) -
        parseFloat(cs.borderTopWidth) - parseFloat(cs.borderBottomWidth);
      m.style.lineHeight = Math.max(inner, 0) + 'px';
    } else {
      m.style.whiteSpace = 'pre-wrap';
      m.style.overflowWrap = 'break-word';
    }
    m.scrollTop = el.scrollTop; m.scrollLeft = el.scrollLeft;
    m.style.display = r.width && r.height ? 'block' : 'none';
  }
  function renderField(el){
    var text = el.value, html = '', last = 0, m, any = false;
    WORD.lastIndex = 0;
    while ((m = WORD.exec(text))) {
      if (!bad(m[0])) continue;
      any = true;
      html += esc(text.slice(last, m.index)) +
        '<span data-ki-bad="1" data-s="' + m.index + '" data-e="' + (m.index + m[0].length) + '" style="' +
        'text-decoration:underline wavy ' + COLOR + ';text-decoration-skip-ink:none">' + esc(m[0]) + '</span>';
      last = m.index + m[0].length;
    }
    if (!any) { if (el.__kiMirror) el.__kiMirror.style.display = 'none'; return; }
    var mi = mirror(el);
    mi.innerHTML = html + esc(text.slice(last)) + (el.tagName === 'TEXTAREA' ? '\n ' : '');
    place(el);
  }
  function hideField(el){ if (el && el.__kiMirror) el.__kiMirror.style.display = 'none'; }

  document.addEventListener('input', function(e){
    var el = editable(e.target); if (el) schedule(el);
  }, true);
  document.addEventListener('focusin', function(e){
    var el = editable(e.target); if (el) schedule(el);
  }, true);
  document.addEventListener('focusout', function(e){
    var el = editable(e.target); if (el && isField(el)) setTimeout(function(){ hideField(el); }, 150);
  }, true);
  var raf = 0;
  function replaceAll(){
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(function(){
      var a = document.activeElement && editable(document.activeElement);
      if (a && isField(a) && a.__kiMirror && a.__kiMirror.style.display !== 'none') place(a);
    });
  }
  window.addEventListener('scroll', replaceAll, true);
  window.addEventListener('resize', replaceAll);

  // ------------------------------------------------- menu gợi ý (chuột phải)
  var menu = null;
  function closeMenu(){ if (menu) { menu.remove(); menu = null; } }
  function wordAtField(el, x, y){
    var m = el.__kiMirror; if (!m || m.style.display === 'none') return null;
    var spans = m.querySelectorAll('[data-ki-bad]');
    for (var i = 0; i < spans.length; i++) {
      var rects = spans[i].getClientRects();
      for (var j = 0; j < rects.length; j++) {
        var r = rects[j];
        if (x >= r.left && x <= r.right && y >= r.top - 2 && y <= r.bottom + 2) {
          return {word: spans[i].textContent, s: +spans[i].dataset.s, e: +spans[i].dataset.e};
        }
      }
    }
    return null;
  }
  function wordAtCE(x, y){
    var r = document.caretRangeFromPoint && document.caretRangeFromPoint(x, y);
    if (!r || r.startContainer.nodeType !== 3) return null;
    var node = r.startContainer, s = node.nodeValue, m; WORD.lastIndex = 0;
    while ((m = WORD.exec(s))) {
      if (r.startOffset >= m.index && r.startOffset <= m.index + m[0].length) {
        var range = document.createRange();
        range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
        return {word: m[0], range: range};
      }
    }
    return null;
  }
  function apply(el, hit, value){
    if (isField(el)) {
      el.focus();
      el.setRangeText(value, hit.s, hit.e, 'end');
      el.dispatchEvent(new Event('input', {bubbles: true}));
    } else {
      var sel = window.getSelection();
      sel.removeAllRanges(); sel.addRange(hit.range);
      if (!document.execCommand('insertText', false, value)) {
        hit.range.deleteContents(); hit.range.insertNode(document.createTextNode(value));
      }
    }
    schedule(el);
  }
  function showMenu(el, hit, x, y){
    closeMenu();
    var sugg = bad(hit.word) || [];
    var host = document.createElement('div');
    host.style.cssText = 'position:fixed;z-index:2147483647;left:' + x + 'px;top:' + y + 'px;';
    var root = host.attachShadow({mode: 'closed'});
    root.innerHTML = '<style>div.m{font:13px Segoe UI,Arial,sans-serif;background:#fff;color:#1f2937;' +
      'border:1px solid #d1d5db;border-radius:8px;box-shadow:0 6px 24px rgba(0,0,0,.18);padding:4px;min-width:180px}' +
      'button{display:block;width:100%;text-align:left;border:0;background:none;padding:7px 12px;' +
      'border-radius:6px;font:inherit;color:inherit;cursor:pointer}button:hover{background:#fff3e0}' +
      'button.s{font-weight:600}hr{border:0;border-top:1px solid #e5e7eb;margin:4px 0}' +
      '.h{padding:4px 12px;color:#6b7280;font-size:12px}</style><div class="m"></div>';
    var box = root.querySelector('.m');
    function item(label, cls, fn){
      var b = document.createElement('button'); b.textContent = label; if (cls) b.className = cls;
      b.addEventListener('mousedown', function(ev){ ev.preventDefault(); });
      b.addEventListener('click', function(ev){ ev.preventDefault(); closeMenu(); fn(); });
      box.appendChild(b);
    }
    var h = document.createElement('div'); h.className = 'h'; h.textContent = 'Ki – chính tả tiếng Việt';
    box.appendChild(h);
    if (!sugg.length) { var n = document.createElement('div'); n.className = 'h'; n.textContent = '(không có gợi ý)'; box.appendChild(n); }
    sugg.forEach(function(s){ item(s, 's', function(){ apply(el, hit, s); }); });
    box.appendChild(document.createElement('hr'));
    item('Bỏ qua', '', function(){ ignored[hit.word] = true; render(el); });
    item('Thêm vào từ điển', '', function(){
      known[hit.word] = null;
      try { H().callHandler('kiSpellAdd', {word: hit.word}); } catch (e) {}
      render(el);
    });
    document.documentElement.appendChild(host);
    var r = host.getBoundingClientRect();
    if (r.right > innerWidth) host.style.left = Math.max(0, innerWidth - r.width - 4) + 'px';
    if (r.bottom > innerHeight) host.style.top = Math.max(0, y - r.height) + 'px';
    menu = host;
  }
  document.addEventListener('contextmenu', function(e){
    var el = editable(e.target); if (!el) return;
    var hit = isField(el) ? wordAtField(el, e.clientX, e.clientY) : wordAtCE(e.clientX, e.clientY);
    if (!hit || !bad(hit.word)) return;   // không phải chữ sai: để menu chuột phải mặc định
    e.preventDefault();
    showMenu(el, hit, e.clientX, e.clientY);
  }, true);
  document.addEventListener('mousedown', function(e){ if (menu && !menu.contains(e.target)) closeMenu(); }, true);
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape') closeMenu(); }, true);
  window.addEventListener('scroll', closeMenu, true);
})();''';

final kiSpellScript = UserScript(
  source: kiSpellJs,
  injectionTime: UserScriptInjectionTime.AT_DOCUMENT_END,
  forMainFrameOnly: true,
);

/// Cài đặt + từ điển riêng của người dùng.
class SpellSettings {
  static SharedPreferences? _prefs;
  static bool enabled = true;
  static final Set<String> userWords = {};

  static Future<void> load() async {
    final p = _prefs = await SharedPreferences.getInstance();
    enabled = p.getBool('spell_vi') ?? true;
    userWords.addAll(p.getStringList('spell_dict') ?? const []);
  }

  static void setEnabled(bool v) {
    enabled = v;
    _prefs?.setBool('spell_vi', v);
  }

  static void addWord(String w) {
    if (userWords.add(ViSpell.normalize(w).toLowerCase())) {
      _prefs?.setStringList('spell_dict', userWords.toList());
    }
  }

  static void removeWord(String w) {
    userWords.remove(w);
    _prefs?.setStringList('spell_dict', userWords.toList());
  }

  /// Gắn cầu nối JavaScript ↔ bộ kiểm tra vào một WebView.
  static void attach(InAppWebViewController c) {
    c.addJavaScriptHandler(
      handlerName: 'kiSpell',
      callback: (args) {
        if (!enabled) return <String, List<String>>{};
        final m = args.isNotEmpty && args.first is Map ? args.first as Map : const {};
        final words = [
          for (final w in (m['words'] as List? ?? const []))
            if (!userWords.contains(ViSpell.normalize('$w').toLowerCase())) '$w',
        ];
        return ViSpell.check(words.take(300));
      },
    );
    c.addJavaScriptHandler(
      handlerName: 'kiSpellAdd',
      callback: (args) {
        final m = args.isNotEmpty && args.first is Map ? args.first as Map : const {};
        final w = '${m['word'] ?? ''}';
        if (w.isNotEmpty) addWord(w);
        return null;
      },
    );
  }
}
