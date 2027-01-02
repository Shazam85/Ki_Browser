'use strict';
// Giao diện Kii. Mọi chữ lấy từ trang web (tiêu đề, địa chỉ) chỉ được gán bằng textContent.
const $ = s => document.querySelector(s);
const send = (cmd, o = {}) => window.ipc.postMessage(JSON.stringify({ cmd, ...o }));
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter(k => k != null));
  return e;
};
let S = { tabs: [], active: 0 }, D = { favorites: [], history: [], links: [], engines: [], sources: [] };
let A = { devices: [] }, X = { items: [] };
let open = '', typing = false, sel = -1, bg = null, newsAsked = false;
const cur = () => S.tabs.find(t => t.id === S.active) || {};
const STORE = /^https:\/\/(chromewebstore\.google\.com\/detail\/|microsoftedge\.microsoft\.com\/addons\/detail\/)/;
const RECOMMENDED = [['eimadpbcbfnmbkopoojfekhnkhdbieeh', 'Dark Reader', 'Chế độ tối cho mọi trang web'], ['ndnaehgpjlnokgebbaldlmgkapkpjkkb', 'Mailtrack', 'Biết khi nào email Gmail đã được mở']];
const host = u => { try { return new URL(u).host.replace(/^www\./, ''); } catch { return u; } };
const fallback = (img, ch) => { img.onerror = () => img.replaceWith(document.createTextNode(ch)); return img; };

// ---- vùng dành cho trang web: báo cho Rust mỗi khi đổi
let last = '';
function layout() {
  const r = $('#page').getBoundingClientRect();
  const o = { x: r.left, y: r.top, w: r.width, h: r.height }, k = JSON.stringify(o);
  if (k !== last) { last = k; send('layout', o); }
}
new ResizeObserver(layout).observe($('#page'));
new ResizeObserver(layout).observe($('header'));
addEventListener('resize', layout);

function drawTabs() {
  const box = $('#tabs');
  box.replaceChildren(...S.tabs.map((t, i) => {
    const icon = t.loading ? el('div', { className: 'spin' })
      : /^(https?|data):/.test(t.icon) ? el('img', { className: 'ico', src: t.icon, onerror() { this.src = 'icon.svg'; } })
      : el('img', { className: 'ico', src: 'icon.svg' });
    const name = t.title || (t.url ? host(t.url) : t.private ? 'Tab riêng tư' : 'Tab mới');
    const x = el('button', { textContent: '✕', title: 'Đóng tab (Ctrl+W)', onclick(e) { e.stopPropagation(); send('close_tab', { id: t.id }); } });
    const d = el('div', { className: 'tab', title: name + (t.url ? '\n' + t.url : ''), draggable: true, tabIndex: 0 }, icon, el('span', { textContent: name }), x);
    d.setAttribute('role', 'tab');
    for (const c of ['private', 'pinned', 'asleep']) d.classList.toggle(c, !!t[c]);
    d.classList.toggle('on', t.id === S.active);
    d.onmousedown = e => { if (e.button === 0 && e.target !== x) send('select', { id: t.id }); if (e.button === 1) e.preventDefault(); };
    d.onkeydown = e => { if (e.key === 'Enter') send('select', { id: t.id }); };
    d.onauxclick = e => { if (e.button === 1) send('close_tab', { id: t.id }); };
    d.oncontextmenu = e => { e.preventDefault(); panel('tab', t.id); };
    d.ondragstart = e => e.dataTransfer.setData('text/kii-tab', t.id);
    d.ondragover = e => e.preventDefault();
    d.ondrop = e => { e.preventDefault(); const id = +e.dataTransfer.getData('text/kii-tab'); if (id) send('move', { id, to: i }); };
    return d;
  }), el('button', { id: 'add', textContent: '+', title: 'Tab mới (Ctrl+T)', onclick: () => send('new_tab') }));
}

function drawBar() {
  const t = cur();
  $('#back').disabled = !t.back; $('#forward').disabled = !t.forward;
  $('#reload').textContent = t.loading ? '✕' : '⟳';
  $('#reload').title = t.loading ? 'Dừng (Esc)' : 'Tải lại (F5)';
  $('#reload').disabled = !t.url;
  if (!typing) $('#url').value = t.url || '';
  const bad = /^http:/.test(t.url || '');
  $('#lock').textContent = bad ? '⚠ Không bảo mật\u00a0' : t.private ? '🕶\u00a0' : '';
  $('#lock').classList.toggle('bad', bad);
  $('#star').textContent = t.fav ? '★' : '☆'; $('#star').classList.toggle('on', !!t.fav);
  $('#star').hidden = !t.url;
  document.body.dataset.view = t.crashed ? 'sad' : t.url ? 'page' : 'home';
  $('#store').hidden = !STORE.test(t.url || '') || t.private;
  if (!t.url && D.news && !newsAsked) { newsAsked = true; send('news'); }
}

function drawHome() {
  const h = $('#home'), on = D.background && bg;
  h.style.backgroundImage = on ? `linear-gradient(#0004,#0006),url("${encodeURI(bg[0])}")` : '';
  h.classList.toggle('dark', !!on);
  $('#credit').textContent = on ? bg[1] : '';
  $('#links').replaceChildren(...D.links.map(l => {
    const img = fallback(el('img', { src: `https://www.google.com/s2/favicons?sz=64&domain=${encodeURIComponent(host(l.u))}`, alt: '' }), l.t[0] || '?');
    const b = el('div', { className: 'link', title: l.u, role: 'link', tabIndex: 0 }, el('div', { className: 't' }, img), el('div', { textContent: l.t }),
      el('button', { className: 'x', textContent: '✕', title: 'Bỏ khỏi trang chủ', onclick(e) { e.stopPropagation(); send('remove_link', { url: l.u }); } }));
    b.onclick = e => send('open', { url: l.u, new: e.ctrlKey });
    b.onkeydown = e => { if (e.key === 'Enter' && e.target === b) send('open', { url: l.u }); };
    b.onauxclick = e => { if (e.button === 1) send('open', { url: l.u, new: true }); };
    return b;
  }), el('div', { className: 'link', role: 'button', tabIndex: 0, onclick: () => panel('link'), onkeydown(e) { if (e.key === 'Enter') panel('link'); } }, el('div', { className: 't', textContent: '+' }), el('div', { textContent: 'Thêm' })));
  const o = $('#offer');
  o.hidden = !D.sources.length;
  o.replaceChildren(el('div', {}, el('b', { textContent: 'Mang dữ liệu sang Kii?' }), el('small', { textContent: 'Yêu thích từ: ' + D.sources.join(', ') + '. Chỉ đọc trên máy, không gửi đi đâu.' })),
    el('button', { textContent: 'Để sau', onclick: () => send('import_later') }), el('button', { className: 'main', textContent: 'Nhập', onclick: () => send('import') }));
  $('#news').hidden = !D.news;
}

function drawFavbar() {
  const b = $('#favbar');
  b.hidden = !D.favbar || !D.favorites.length;
  b.replaceChildren(...D.favorites.slice(0, 30).map(f => {
    const x = el('button', { textContent: f.t || host(f.u), title: f.u });
    x.onclick = e => send('open', { url: f.u, new: e.ctrlKey });
    x.onauxclick = e => { if (e.button === 1) send('open', { url: f.u, new: true }); };
    return x;
  }));
}

// ---- bảng bên phải: menu, yêu thích, lịch sử, cài đặt
const TITLES = { menu: 'Menu', favorites: 'Yêu thích', history: 'Lịch sử', settings: 'Cài đặt', account: 'Tài khoản và đồng bộ', extensions: 'Tiện ích', tab: 'Tab', link: 'Thêm vào trang chủ' };
let panelArg = 0;
function panel(name, arg) {
  if (name === open && name !== 'tab') name = '';
  open = name; panelArg = arg;
  $('#panel').classList.toggle('on', !!name);
  drawPanel();
  if (name === 'extensions') send('ext_list');
  if (!name) send('focus_page'); else $('#body').querySelector('button,input')?.focus();
  layout();
}
const row = (text, fn, key, off) => el('button', { className: 'row', disabled: !!off, onclick: fn }, el('span', { textContent: text }), key ? el('kbd', { textContent: key }) : null);
const act = (text, cmd, key, off, o) => row(text, () => { panel(''); send(cmd, o); }, key, off);
const line = () => el('hr');
function list(items, remove) {
  const box = el('div');
  const fill = q => {
    q = q.toLowerCase();
    box.replaceChildren(...items.filter(p => !q || (p.t + p.u).toLowerCase().includes(q)).slice(0, 300).map(p => el('div', { className: 'list' },
      el('button', { className: 'row', title: p.u, onclick: e => send('open', { url: p.u, new: e.ctrlKey }) }, el('span', { textContent: p.t || p.u }), el('small', { textContent: host(p.u) })),
      el('button', { className: 'x', textContent: '✕', title: 'Xóa', onclick: () => send(remove, { url: p.u }) }))));
    if (!box.children.length) box.append(el('div', { className: 'note', textContent: 'Chưa có gì ở đây.' }));
  };
  fill('');
  return [el('input', { className: 'find', placeholder: 'Tìm…', oninput() { fill(this.value); } }), box];
}
const toggle = (key, text) => el('label', { className: 'row' }, el('span', { textContent: text }), el('input', { type: 'checkbox', checked: D[key], onchange() { send('set', { key, value: this.checked }); } }));
const pick = (key, text, opts) => {
  const s = el('select', { onchange() { send('set', { key, value: key === 'sleep_min' ? +this.value : this.value }); } }, ...opts.map(([v, n]) => el('option', { value: v, textContent: n })));
  s.value = D[key];
  return el('label', { className: 'row' }, el('span', { textContent: text }), s);
};
const PANELS = {
  menu() {
    const no = !cur().url;
    return [
      act('Tab mới', 'new_tab', 'Ctrl+T'), act('Tab riêng tư', 'new_tab', 'Ctrl+Shift+N', false, { private: true }), act('Mở lại tab vừa đóng', 'reopen', 'Ctrl+Shift+T'), line(),
      row('Yêu thích', () => panel('favorites'), 'Ctrl+Shift+O'), row('Lịch sử', () => panel('history'), 'Ctrl+H'), act('Tải xuống', 'downloads', 'Ctrl+J', no), line(),
      el('div', { className: 'row' }, el('span', { textContent: 'Thu phóng' }), ...[['−', -.1], ['100%', 0], ['+', .1]].map(([t, by]) => el('button', { textContent: t, disabled: no, style: 'padding:3px 10px', onclick: () => send('zoom', { by }) }))),
      act('Tìm trong trang', 'find', 'Ctrl+F', no), act('In', 'print', 'Ctrl+P', no), act('Dịch trang sang tiếng Việt', 'translate', '', no), act('Công cụ nhà phát triển', 'dev_tools', 'F12', no), line(),
      row(A.account ? 'Tài khoản: ' + A.account.email : 'Đăng nhập và đồng bộ', () => panel('account')), row('Tiện ích', () => panel('extensions')), row('Cài đặt', () => panel('settings')),
      no ? el('div', { className: 'note', textContent: 'Các mục mờ dùng được khi đang mở một trang web.' }) : null].filter(Boolean);
  },
  account() {
    const a = A.account, err = A.error ? el('div', { className: 'note err', textContent: A.error }) : null;
    if (!a) return [err,
      el('div', { className: 'note', textContent: 'Đăng nhập Google để dùng chung Yêu thích, liên kết trang chủ, cài đặt và tab với Kii trên điện thoại và máy khác. Dữ liệu nằm trong thư mục ẩn trên Google Drive của bạn; Kii không đọc được file khác trong Drive.' }),
      el('button', { className: 'main', style: 'margin:4px 10px', disabled: A.signing_in, textContent: A.signing_in ? 'Đang chờ bạn đăng nhập…' : 'Đăng nhập bằng Google', onclick: () => send('sign_in') }),
      A.signing_in ? el('div', { className: 'note', textContent: 'Trang đăng nhập đã mở trong trình duyệt mặc định của máy.' }) : null,
      A.ready ? null : el('div', { className: 'note err', textContent: 'Bản build này chưa có mã đăng nhập Google.' })].filter(Boolean);
    const can = /^http/.test(cur().url || '') && !cur().private;
    const pic = a.picture ? fallback(el('img', { src: a.picture, alt: '', referrerPolicy: 'no-referrer' }), '') : el('i', { textContent: (a.name || a.email)[0].toUpperCase() });
    return [el('div', { className: 'who' }, pic, el('div', {}, el('b', { textContent: a.name }), el('small', { textContent: a.email }))), err,
      el('div', { className: 'note', textContent: A.syncing ? 'Đang đồng bộ…' : A.last ? 'Đồng bộ lần cuối: ' + new Date(A.last).toLocaleString('vi-VN') : 'Chưa đồng bộ' }),
      row('Đồng bộ ngay', () => send('sync_now'), '', A.syncing), row('Đăng xuất', () => send('sign_out')),
      el('h3', { textContent: 'Thiết bị khác' }),
      ...(A.devices.length ? A.devices.map(d => el('div', { className: 'box' }, el('b', { textContent: d.name }), el('small', { textContent: ' · ' + new Date(d.time).toLocaleString('vi-VN') }),
        ...d.tabs.slice(0, 30).map(t => row(t.t || host(t.u), () => send('open', { url: t.u, new: true }))),
        el('div', { className: 'acts' }, el('button', { disabled: !can, textContent: 'Gửi tab đang xem tới đây', onclick: () => send('send_tab', { to: d.id }) }))))
        : [el('div', { className: 'note', textContent: 'Chưa thấy thiết bị nào khác. Đăng nhập cùng tài khoản trên Kii ở máy kia.' })])].filter(Boolean);
  },
  extensions() {
    const p = X.pending, link = el('input', { className: 'find', placeholder: 'Dán link Chrome Web Store hoặc Edge Add-ons' });
    const get = l => send('ext_get', { link: l }), have = n => X.items.some(i => i.name.toLowerCase().includes(n.toLowerCase()));
    return [
      p ? el('div', { className: 'box' }, el('b', { textContent: 'Cài “' + p.name + '”?' }), p.access.length ? el('div', { textContent: 'Tiện ích này có thể:' }) : el('div', { textContent: 'Tiện ích này không xin quyền đặc biệt.' }),
        el('ul', {}, ...p.access.map(t => el('li', { textContent: t }))), el('div', { className: 'acts' }, el('button', { className: 'main', textContent: 'Cài', onclick: () => send('ext_install', { id: p.id }) }), el('button', { textContent: 'Không cài', onclick: () => send('ext_cancel', { id: p.id }) }))) : null,
      X.error ? el('div', { className: 'note err', textContent: X.error }) : null,
      X.busy ? el('div', { className: 'note', textContent: 'Đang tải…' }) : null,
      ...X.items.map(i => el('div', { className: 'box' }, el('b', { textContent: i.name }), el('small', { textContent: ' ' + i.version + (i.enabled ? '' : ' · đang tắt') }), el('div', { className: 'acts' },
        i.popup && i.enabled ? el('button', { textContent: 'Mở', onclick: () => send('ext_open', { id: i.id, options: false }) }) : null,
        i.options && i.enabled ? el('button', { textContent: 'Tùy chọn', onclick: () => send('ext_open', { id: i.id, options: true }) }) : null,
        el('button', { textContent: i.enabled ? 'Tắt' : 'Bật', onclick: () => send('ext_toggle', { id: i.id, on: !i.enabled }) }), el('button', { textContent: 'Gỡ', onclick: () => send('ext_remove', { id: i.id }) })))),
      el('h3', { textContent: 'Thêm tiện ích' }),
      el('form', { onsubmit(e) { e.preventDefault(); if (link.value.trim()) get(link.value); } }, link),
      row('Mở Chrome Web Store', () => send('open', { url: 'https://chromewebstore.google.com/', new: true })),
      ...RECOMMENDED.filter(r => !have(r[1])).map(([id, n, d]) => el('div', { className: 'box' }, el('b', { textContent: n }), el('small', { textContent: ' ' + d }), el('div', { className: 'acts' }, el('button', { textContent: 'Xem và cài', disabled: X.busy, onclick: () => get(id) })))),
      el('div', { className: 'note', textContent: 'Chỉ cài tiện ích bạn tin. Một số tiện ích dùng tính năng riêng của Chrome nên có thể không chạy.' })].filter(Boolean);
  },
  favorites: () => list(D.favorites, 'remove_favorite'),
  history: () => list(D.history, 'remove_history'),
  tab() {
    const t = S.tabs.find(t => t.id === panelArg);
    if (!t) return [];
    const o = { id: t.id };
    return [act(t.pinned ? 'Bỏ ghim tab' : 'Ghim tab', 'pin', '', false, o), act('Nhân đôi tab', 'duplicate', '', false, o), act('Đóng tab', 'close_tab', '', false, o), act('Đóng các tab khác', 'close_others', '', false, o), act('Mở lại tab vừa đóng', 'reopen')];
  },
  link() {
    const t = el('input', { className: 'find', placeholder: 'Tên' }), u = el('input', { className: 'find', placeholder: 'Địa chỉ, ví dụ vnexpress.net' });
    return [el('form', { onsubmit(e) { e.preventDefault(); if (u.value.trim()) { send('add_link', { title: t.value, url: u.value }); panel(''); } } }, t, u, el('button', { className: 'main', textContent: 'Thêm', style: 'margin-left:10px' }))];
  },
  settings() {
    let sure = false;
    return [
      el('h3', { textContent: 'Chung' }),
      row('Đặt Kii làm trình duyệt mặc định…', () => send('default_browser')),
      el('div', { className: 'note', textContent: 'Windows sẽ mở trang Ứng dụng mặc định, bạn chọn Kii ở đó.' }),
      row('Nhập Yêu thích từ trình duyệt khác', () => send('import')),
      pick('engine', 'Công cụ tìm kiếm', D.engines),
      pick('theme', 'Giao diện', [['system', 'Theo Windows'], ['light', 'Sáng'], ['dark', 'Tối']]),
      toggle('favbar', 'Hiện thanh Yêu thích'), toggle('background', 'Ảnh nền Bing ở trang chủ'), toggle('news', 'Tin tức ở trang chủ'),
      el('h3', { textContent: 'Bộ nhớ' }),
      pick('sleep_min', 'Cho tab ngủ sau', [[5, '5 phút'], [15, '15 phút'], [30, '30 phút'], [120, '2 giờ'], [0, 'Không bao giờ']]),
      el('h3', { textContent: 'Riêng tư' }),
      toggle('block_ads', 'Chặn quảng cáo và theo dõi'),
      row('Xóa dữ liệu duyệt web…', function () { if (!sure) { sure = true; this.firstChild.textContent = 'Bấm lần nữa để xóa hẳn (sẽ đăng xuất các trang)'; } else { sure = false; send('clear_data'); panel(''); } }),
      el('div', { className: 'note', textContent: 'Mật khẩu do WebView2 (Microsoft Edge) lưu và tự điền, mã hóa theo tài khoản Windows của bạn.' }),
      el('h3', { textContent: 'Kii ' + D.version }),
    ];
  },
};
function drawPanel() {
  if (!open) return;
  const b = $('#body'), top = b.scrollTop;
  $('#panel .head b').textContent = TITLES[open];
  b.replaceChildren(...PANELS[open]());
  b.scrollTop = top;
}

// ---- thanh địa chỉ
const url = $('#url');
const endTyping = () => { typing = false; sel = -1; $('#suggest').replaceChildren(); drawBar(); };
url.onfocus = () => url.select();
url.oninput = () => { typing = true; sel = -1; send('suggest', { q: url.value }); };
url.onblur = () => setTimeout(() => { if (document.activeElement !== url) endTyping(); }, 150);
url.onkeydown = e => {
  const r = [...$('#suggest').children];
  if (e.key === 'Escape') { endTyping(); send('focus_page'); }
  else if (r.length && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
    e.preventDefault();
    sel = (sel + (e.key === 'ArrowDown' ? 1 : r.length + 1) + (sel < 0 && e.key === 'ArrowUp' ? 0 : 0)) % (r.length + 1);
    if (sel === r.length) sel = -1;
    r.forEach((x, i) => x.classList.toggle('on', i === sel));
    if (sel >= 0) url.value = r[sel].dataset.url;
  }
};
$('#omni').onsubmit = e => { e.preventDefault(); const text = url.value; endTyping(); url.blur(); send('go', { text }); };
$('#search').onsubmit = e => { e.preventDefault(); const text = $('#q').value; $('#q').value = ''; send('go', { text }); };
$('#store button').onclick = () => { if (open !== 'extensions') panel('extensions'); send('ext_get', { link: cur().url }); };
$('#star').onclick = () => send('favorite');
$('#reload').onclick = () => send(cur().loading ? 'stop' : 'reload');
$('#revive').onclick = () => send('reload');
$('#close-panel').onclick = () => panel('');
document.querySelectorAll('[data-cmd]').forEach(b => b.onclick = () => send(b.dataset.cmd));
document.querySelectorAll('[data-panel]').forEach(b => b.onclick = () => panel(b.dataset.panel));
addEventListener('keydown', e => { if (e.key === 'Escape' && open) panel(''); });
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => e.preventDefault());

const dark = matchMedia('(prefers-color-scheme: dark)');
const theme = () => document.documentElement.dataset.theme = D.theme === 'dark' || (D.theme !== 'light' && dark.matches) ? 'dark' : 'light';
dark.onchange = theme;

// ---- Rust gọi vào
let toastTimer;
window.kii = {
  tabs(s) { const moved = s.active !== S.active; S = s; if (moved) { typing = false; $('#suggest').replaceChildren(); } drawTabs(); drawBar(); if (open === 'menu' || open === 'tab') drawPanel(); layout(); },
  data(d) { D = d; theme(); drawFavbar(); drawHome(); drawBar(); if (!['favorites', 'history'].includes(open) || !$('#body input')?.value) drawPanel(); layout(); },
  suggest(q, items) {
    if (!typing || url.value !== q) return;
    $('#suggest').replaceChildren(...items.map(p => { const b = el('button', { onmousedown(e) { e.preventDefault(); endTyping(); url.blur(); send('open', { url: p.u }); } }, el('b', { textContent: p.t || p.u }), el('i', { textContent: p.u })); b.dataset.url = p.u; b.tabIndex = -1; return b; }));
  },
  account(a) { A = a; if (open === 'account' || open === 'menu') drawPanel(); },
  exts(x) { X = x; if (open === 'extensions' && !(document.activeElement?.className === 'find' && document.activeElement.value && !x.pending)) drawPanel(); },
  received(r) { notice(`${r.from} gửi tới bạn: ${r.title}`, 'Mở', () => send('open', { url: r.url, new: true }), 60000); },
  background(u, c) { bg = [u, c]; drawHome(); },
  news(n) { if (!n.length) newsAsked = false; $('#news').replaceChildren(...n.map(x => el('button', { className: 'item', title: x.title, onclick: e => send('open', { url: x.link, new: e.ctrlKey }), onauxclick(e) { if (e.button === 1) send('open', { url: x.link, new: true }); } }, x.image ? el('img', { src: x.image, loading: 'lazy', alt: '', onerror() { this.remove(); } }) : null, el('div', { textContent: x.title }, el('small', { textContent: x.source }))))); },
  address() { url.focus(); url.select(); },
  panel(n) { panel(n); },
  toast(m) { if (cur().url) { notice(m); return; } const t = $('#toast'); t.textContent = m; t.classList.add('on'); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('on'), 4500); },
  popup(u) { notice('Đã chặn cửa sổ bật lên: ' + host(u), 'Mở', () => send('open', { url: u, new: true })); },
};
let noticeTimer;
function notice(text, label, fn, ms = 7000) {
  const n = $('#notice'), [b, x] = n.querySelectorAll('button');
  n.querySelector('span').textContent = text;
  b.hidden = !label; b.textContent = label || ''; b.onclick = () => { n.hidden = true; fn(); };
  x.onclick = () => { n.hidden = true; };
  n.hidden = false; clearTimeout(noticeTimer); noticeTimer = setTimeout(() => { n.hidden = true; }, ms);
}
send('ready');
