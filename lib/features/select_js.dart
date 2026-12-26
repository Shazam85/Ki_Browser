/// Công cụ khi bôi đen chữ (giống Cốc Cốc / Edge): nút nhỏ "Dịch", "Hỏi AI" cạnh đoạn đã chọn.
/// Giữ Alt + bấm vào ảnh: tìm / dịch chữ trong ảnh bằng Google Lens (giống "Dịch hình ảnh" của Cốc Cốc).
/// Chạy chung script trang với mật khẩu (dùng khóa bí mật __KI_KEY__ của tab).
const kiSelectJs = r'''(function(){
  if (window.__kiSel) return; window.__kiSel = true;
  var KEY = '__KI_KEY__';
  var H = function(){ return window.flutter_inappwebview; };
  function call(name, data){
    data = data || {}; data.k = KEY;
    try { return H().callHandler(name, data); } catch (e) { return Promise.resolve(null); }
  }
  function editable(el){
    return !!el && (el.isContentEditable || el.tagName === 'INPUT' || el.tagName === 'TEXTAREA');
  }
  var bubble = null;
  function close(){ if (bubble) { bubble.remove(); bubble = null; } }
  function show(rect, text){
    close();
    var host = document.createElement('div');
    host.setAttribute('data-ki-sel-bubble', '1');
    var top = rect.bottom + 6;
    if (top > innerHeight - 50) top = Math.max(4, rect.top - 44);
    host.style.cssText = 'position:fixed;z-index:2147483647;left:' + Math.max(4, Math.min(rect.left, innerWidth - 220)) +
      'px;top:' + top + 'px;';
    var root = host.attachShadow({mode: 'closed'});
    root.innerHTML = '<style>div{display:flex;gap:2px;font:13px Segoe UI,Arial,sans-serif;background:#1f2937;' +
      'border-radius:18px;padding:3px;box-shadow:0 4px 16px rgba(0,0,0,.3)}button{border:0;background:none;' +
      'color:#fff;padding:6px 12px;border-radius:15px;font:inherit;cursor:pointer}button:hover{background:#ff8a00}' +
      '</style><div></div>';
    var box = root.querySelector('div');
    function item(label, handler){
      var b = document.createElement('button'); b.textContent = label;
      b.addEventListener('mousedown', function(ev){ ev.preventDefault(); ev.stopPropagation(); });
      b.addEventListener('click', function(ev){ ev.preventDefault(); ev.stopPropagation(); close(); call(handler, {text: text}); });
      box.appendChild(b);
    }
    item('Dịch', 'kiTranslate');
    item('Hỏi AI', 'kiAskAi');
    document.documentElement.appendChild(host);
    bubble = host;
  }
  document.addEventListener('mouseup', function(e){
    if (e.button !== 0 || (bubble && e.composedPath && e.composedPath().indexOf(bubble) >= 0)) return;
    setTimeout(function(){
      var sel = window.getSelection();
      var t = sel ? String(sel).trim() : '';
      if (t.length < 2 || t.length > 5000 || editable(document.activeElement) || !sel.rangeCount) { close(); return; }
      var r = sel.getRangeAt(0).getBoundingClientRect();
      if (!r.width && !r.height) return;
      show(r, t);
    }, 10);
  }, true);
  document.addEventListener('mousedown', function(e){
    if (bubble && !(e.composedPath && e.composedPath().indexOf(bubble) >= 0)) close();
  }, true);
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape') close(); }, true);
  window.addEventListener('scroll', close, true);

  document.addEventListener('click', function(e){
    if (!e.altKey) return;
    var img = e.target && e.target.closest && e.target.closest('img');
    if (!img) return;
    var src = img.currentSrc || img.src || '';
    if (!/^https?:/i.test(src)) return;
    e.preventDefault(); e.stopPropagation();
    call('kiImage', {src: src});
  }, true);
})();''';
