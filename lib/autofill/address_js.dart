/// Script tự điền địa chỉ / thông tin trong trang (chạy chung với script mật khẩu,
/// dùng chung khóa bí mật __KI_KEY__ của tab).
///
/// - Nhận diện ô theo `autocomplete` chuẩn HTML, rồi theo tên/nhãn tiếng Việt và tiếng Anh.
/// - Bấm vào ô địa chỉ -> menu chọn hồ sơ -> điền cả form.
/// - Gửi form có thông tin liên hệ (không phải form đăng nhập) -> Kii hỏi lưu.
const kiAddressJs = r'''(function(){
  if (window.__kiAddr) return; window.__kiAddr = true;
  var KEY = '__KI_KEY__';
  var H = function(){ return window.flutter_inappwebview; };
  function call(name, data){
    data = data || {}; data.k = KEY;
    try { return H().callHandler(name, data); } catch (e) { return Promise.resolve(null); }
  }
  function vis(e){ return !!(e && (e.offsetWidth || e.offsetHeight || e.getClientRects().length)); }
  function norm(s){
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\u0111/g, 'd');
  }
  function labelOf(el){
    var t = '';
    if (el.labels && el.labels.length) t += ' ' + el.labels[0].innerText;
    t += ' ' + (el.getAttribute('aria-label') || '');
    return t;
  }
  var AC = {
    'name': 'name', 'given-name': 'given', 'family-name': 'family', 'additional-name': 'name',
    'email': 'email', 'tel': 'phone', 'tel-national': 'phone', 'organization': 'org',
    'street-address': 'street', 'address-line1': 'street', 'address-line2': 'street2',
    'address-level1': 'city', 'address-level2': 'district', 'address-level3': 'ward',
    'postal-code': 'zip', 'country': 'country', 'country-name': 'country'
  };
  var RULES = [
    ['email', /e.?mail|thu dien tu/],
    ['phone', /phone|mobile|\btel\b|sdt|so.?dien.?thoai|dien.?thoai|di.?dong|hotline/],
    ['zip', /zip|postal|post.?code|ma.?buu/],
    ['ward', /ward|phuong|\bxa\b|phuong.?xa/],
    ['district', /district|quan.?huyen|\bquan\b|huyen/],
    ['city', /city|province|tinh|thanh.?pho/],
    ['country', /country|quoc.?gia/],
    ['org', /company|organi[sz]ation|cong.?ty|to.?chuc|don.?vi/],
    ['street2', /address.?2|address.?line.?2|line.?2|dia.?chi.?2/],
    ['street', /address|dia.?chi|street|so.?nha|\bduong\b/],
    ['given', /first.?name|given.?name/],
    ['family', /last.?name|surname|family.?name/],
    ['name', /ho.?ten|ho.?va.?ten|full.?name|your.?name|\bname\b|nguoi.?nhan/],
    ['family', /\bho\b/],
    ['given', /\bten\b/]
  ];
  function fieldType(el){
    if (!el || (el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA')) return null;
    var ty = (el.getAttribute('type') || 'text').toLowerCase();
    if (el.tagName === 'INPUT' && ['text', 'email', 'tel', 'search'].indexOf(ty) < 0) return null;
    if (el.readOnly || el.disabled) return null;
    var ac = (el.getAttribute('autocomplete') || '').toLowerCase().split(/\s+/);
    for (var i = 0; i < ac.length; i++) if (AC[ac[i]]) return AC[ac[i]];
    if (ty === 'email') return 'email';
    if (ty === 'tel') return 'phone';
    var s = norm((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '') + ' ' + labelOf(el));
    s = s.replace(/[_\-\[\]\.]+/g, ' ');
    if (/user|login|search|tim kiem|captcha|otp|coupon|giam gia|voucher|password|mat khau|card|the ngan hang|cvv/.test(s)) return null;
    for (var j = 0; j < RULES.length; j++) if (RULES[j][1].test(s)) return RULES[j][0];
    return null;
  }
  function scopeOf(el){ return el.form || document; }
  function hasPassword(scope){ return !!scope.querySelector('input[type=password]'); }
  function fields(scope){
    return Array.prototype.filter.call(scope.querySelectorAll('input, textarea'), function(e){
      return vis(e) && fieldType(e);
    });
  }
  function setVal(el, v){
    var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  }
  function fill(scope, values, focused){
    var n = 0, list = fields(scope);
    var types = list.map(fieldType);
    // Chỉ có ô "Họ" hoặc chỉ có ô "Tên" (không đủ cặp) -> điền họ tên đầy đủ.
    var hasG = types.indexOf('given') >= 0, hasF = types.indexOf('family') >= 0;
    list.forEach(function(el, i){
      var t = types[i];
      if ((t === 'given' && !hasF) || (t === 'family' && !hasG)) t = 'name';
      var v = values[t];
      if (v && (!el.value || el === focused)) { setVal(el, v); n++; }
    });
    return n;
  }
  window.__kiAddrFill = function(values){ return fill(document, values, null); };
  window.__kiAddrType = fieldType;

  // ------------------------------------------------------ menu chọn hồ sơ
  var menu = null;
  function closeMenu(){ if (menu) { menu.remove(); menu = null; } }
  function showMenu(el, list){
    closeMenu();
    var r = el.getBoundingClientRect();
    var host = document.createElement('div');
    host.setAttribute('data-ki-addr-menu', '1');
    host.style.cssText = 'position:fixed;z-index:2147483647;left:' + r.left + 'px;top:' + (r.bottom + 2) + 'px;';
    var root = host.attachShadow({mode: 'closed'});
    root.innerHTML = '<style>div.m{font:13px Segoe UI,Arial,sans-serif;background:#fff;color:#1f2937;' +
      'border:1px solid #d1d5db;border-radius:8px;box-shadow:0 6px 24px rgba(0,0,0,.18);padding:4px;' +
      'min-width:240px;max-width:420px}button{display:block;width:100%;text-align:left;border:0;background:none;' +
      'padding:8px 12px;border-radius:6px;font:inherit;color:inherit;cursor:pointer;white-space:nowrap;' +
      'overflow:hidden;text-overflow:ellipsis}button:hover{background:#fff3e0}.h{padding:4px 12px;color:#6b7280;' +
      'font-size:12px}hr{border:0;border-top:1px solid #e5e7eb;margin:4px 0}</style><div class="m"></div>';
    var box = root.querySelector('.m');
    var h = document.createElement('div'); h.className = 'h'; h.textContent = 'Kii – điền thông tin đã lưu';
    box.appendChild(h);
    list.forEach(function(p){
      var b = document.createElement('button'); b.textContent = p.label;
      b.addEventListener('mousedown', function(ev){ ev.preventDefault(); });
      b.addEventListener('click', function(ev){
        ev.preventDefault(); closeMenu();
        call('kiAddrGet', {id: p.id}).then(function(v){ if (v) fill(scopeOf(el), v, el); });
      });
      box.appendChild(b);
    });
    box.appendChild(document.createElement('hr'));
    var m = document.createElement('button'); m.textContent = 'Quản lý địa chỉ…';
    m.addEventListener('mousedown', function(ev){ ev.preventDefault(); });
    m.addEventListener('click', function(ev){ ev.preventDefault(); closeMenu(); call('kiAddrManage', {}); });
    box.appendChild(m);
    document.documentElement.appendChild(host);
    menu = host;
  }
  function maybeMenu(el){
    if (!fieldType(el) || hasPassword(scopeOf(el))) return;
    call('kiAddrList', {}).then(function(list){
      if (list && list.length && document.activeElement === el) showMenu(el, list);
    });
  }
  document.addEventListener('focusin', function(e){ maybeMenu(e.target); }, true);
  // Bấm vào ô (kể cả ô đang được chọn sẵn) cũng mở menu, giống Edge.
  document.addEventListener('click', function(e){ if (!menu) maybeMenu(e.target); }, true);
  document.addEventListener('mousedown', function(e){
    if (menu && e.target !== menu) closeMenu();
  }, true);
  document.addEventListener('keydown', function(e){
    if (e.key === 'Escape') closeMenu();
    else if (menu && e.key !== 'Tab' && e.key !== 'Shift') closeMenu();   // đang gõ -> ẩn menu
  }, true);
  window.addEventListener('scroll', closeMenu, true);

  // ------------------------------------------------------ hỏi lưu khi gửi form
  var lastSent = '';
  function capture(scope){
    if (!scope || hasPassword(scope)) return;
    var out = {}, n = 0;
    fields(scope).forEach(function(el){
      var t = fieldType(el), v = (el.value || '').trim();
      if (v && !out[t]) { out[t] = v; n++; }
    });
    if (!out.name && out.family && out.given) out.name = out.family + ' ' + out.given;
    else if (!out.name && (out.given || out.family)) out.name = [out.given, out.family].filter(Boolean).join(' ');
    delete out.given; delete out.family;
    if (!(out.name || out.street) || n < 2) return;
    var sig = JSON.stringify(out);
    if (sig === lastSent) return;
    lastSent = sig;
    call('kiAddrCapture', {fields: out});
  }
  document.addEventListener('submit', function(e){ capture(e.target); }, true);
  document.addEventListener('click', function(e){
    var b = e.target && e.target.closest && e.target.closest('button, input[type=submit], [role=button]');
    if (b) { var sc = b.form || b.closest('form') || document; setTimeout(function(){ capture(sc); }, 0); }
  }, true);
})();''';
