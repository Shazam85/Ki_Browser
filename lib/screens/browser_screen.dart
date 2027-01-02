import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform;
import 'dart:math' as math;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:url_launcher/url_launcher.dart';

import '../browser_state.dart';
import '../models.dart';
import '../autofill/address_book.dart';
import '../passwords/vault.dart';
import '../passwords/web_integration.dart';
import '../platform/web_keyboard.dart';
import '../platform/webview_env.dart';
import '../features/select_js.dart';
import '../features/site_permissions.dart';
import '../services/updater.dart';
import '../spell/spell_js.dart';
import '../theme.dart';
import '../widgets/account_panel.dart';
import '../widgets/ki_progress_bar.dart';
import '../widgets/sidebar.dart';
import '../widgets/tab_tools.dart';
import 'library_screen.dart';
import '../extensions/extensions.dart';
import 'extensions_screen.dart';
import 'addresses_screen.dart';
import 'import_screen.dart';
import 'new_tab_page.dart';
import 'passwords_screen.dart';
import 'reader_screen.dart';
import 'settings_screen.dart';
import 'tab_switcher.dart';

/// Lấy nội dung chính của trang cho "Trình đọc" và "Đọc to".
const _extractJs = r'''(function(){
  var root = document.querySelector('article') || document.querySelector('main') || document.body;
  var parts = [];
  root.querySelectorAll('h1,h2,h3,p,li,blockquote').forEach(function(e){
    var s = (e.innerText || '').trim(); if (s.length > 1) parts.push(s);
  });
  if (parts.length < 3) parts = [(root.innerText || '').trim()];
  return JSON.stringify({title: document.title, text: parts.join('\n\n')});
})();''';

/// "Tìm trong trang" bằng JavaScript – dùng trên Windows, nơi thư viện WebView
/// chưa có FindInteractionController. Trả về số kết quả.
const _findJs = r'''(function(q, back){
  if (!q) { if (window.getSelection) window.getSelection().removeAllRanges(); return 0; }
  var ok = window.find(q, false, back, true, false, false, false);
  var text = ((document.body && document.body.innerText) || '').toLowerCase();
  var ql = q.toLowerCase(), n = 0, i = 0;
  while ((i = text.indexOf(ql, i)) !== -1) { n++; i += ql.length; }
  return ok ? n : 0;
})(__Q__, __B__);''';

String _favicon(String url) {
  final host = Uri.tryParse(url)?.host ?? '';
  return 'https://www.google.com/s2/favicons?domain=$host&sz=32';
}

class BrowserScreen extends StatefulWidget {
  const BrowserScreen({super.key, required this.state});
  final BrowserState state;

  @override
  State<BrowserScreen> createState() => _BrowserScreenState();
}

class _BrowserScreenState extends State<BrowserScreen> {
  BrowserState get s => widget.state;
  final _omnibox = TextEditingController();
  final _omniFocus = FocusNode();
  final _findText = TextEditingController();
  final _tts = FlutterTts();
  bool _finding = false;
  bool _speaking = false;
  PendingSave? _pendingSave;
  ({String tabId, Map<String, String> fields})? _pendingAddr;
  final Map<String, PasswordBridge> _bridges = {};

  // Chia đôi màn hình (giống Split screen của Edge): hai tab hiện cạnh nhau.
  String? _splitLeft, _splitRight;
  double _splitRatio = 0.5;
  Timer? _sleepTimer;

  // Giữ nguyên WebView của từng tab khi giao diện đổi bố cục (rộng/hẹp).
  final Map<String, GlobalKey> _tabKeys = {};
  final _sidebarKey = GlobalKey();

  @override
  void initState() {
    super.initState();
    HardwareKeyboard.instance.addHandler(_onKey);
    WebKeyboard.onShortcut = (k) {
      if (!mounted || !(ModalRoute.of(context)?.isCurrent ?? true)) return;
      for (final b in _shortcuts.entries) {
        final a = b.key;
        if (a is SingleActivator && a.trigger == k.trigger && a.control && !a.alt && a.shift == k.shift) {
          b.value();
          return;
        }
      }
    };
    _omniFocus.addListener(() {
      if (_omniFocus.hasFocus) {
        _omnibox.selection =
            TextSelection(baseOffset: 0, extentOffset: _omnibox.text.length);
      } else {
        _syncOmnibox();
      }
      setState(() {});
    });
    _tts.setCompletionHandler(() {
      if (mounted) setState(() => _speaking = false);
    });
    s.addListener(_onStateChanged);
    // Tab ngủ: mỗi phút cho các tab lâu không dùng đi ngủ (trừ hai nửa đang chia đôi).
    _sleepTimer = Timer.periodic(const Duration(minutes: 1), (_) {
      s.sleepIdleTabs(keep: {if (_splitLeft != null) _splitLeft!, if (_splitRight != null) _splitRight!});
    });
    _syncOmnibox();
    // Lần đầu mở Kii trên Windows: hỏi có nhập dữ liệu từ trình duyệt đã cài không.
    if (s.firstRunImportPending) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) maybeShowFirstRunImport(context, s);
      });
    }
  }

  @override
  void dispose() {
    HardwareKeyboard.instance.removeHandler(_onKey);
    WebKeyboard.onShortcut = null;
    s.removeListener(_onStateChanged);
    _sleepTimer?.cancel();
    _omnibox.dispose();
    _omniFocus.dispose();
    _findText.dispose();
    _tts.stop();
    super.dispose();
  }

  BrowserTab? _tabById(String? id) {
    if (id == null) return null;
    for (final t in s.allTabs) {
      if (t.id == id) return t;
    }
    return null;
  }

  /// Hai tab đang chia đôi (null nếu không chia đôi hoặc đã chọn tab khác).
  (BrowserTab, BrowserTab)? get _split {
    final l = _tabById(_splitLeft), r = _tabById(_splitRight);
    if (l == null || r == null) return null;
    final c = s.current;
    return (c == l || c == r) ? (l, r) : null;
  }

  /// Bật chia đôi: tab hiện tại ở bên trái, [right] (hoặc một tab mới) ở bên phải.
  void _startSplit([BrowserTab? right]) {
    final left = s.current;
    if (right == left) return;
    final r = right ?? s.newTab(private: left.incognito);
    setState(() {
      _splitLeft = left.id;
      _splitRight = r.id;
      _splitRatio = 0.5;
    });
    s.selectTab(right == null ? r : left);
  }

  void _exitSplit() => setState(() {
        _splitLeft = null;
        _splitRight = null;
      });

  void _onStateChanged() {
    WebKeyboard.setTitle(s.current.url == null ? '' : s.current.title);
    // Chọn một tab không thuộc cặp chia đôi -> thoát chia đôi (giống Edge).
    if (_splitLeft != null && _split == null && mounted) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted && _split == null) _exitSplit();
      });
    }
    if (!_omniFocus.hasFocus) _syncOmnibox();
  }

  void _syncOmnibox() {
    final text = s.current.url ?? '';
    if (_omnibox.text != text) _omnibox.text = text;
  }

  // -------------------------------------------------------------- actions
  void _open(String input) {
    final url = s.resolveInput(input);
    final tab = s.current;
    _omniFocus.unfocus();
    if (tab.url != null && tab.controller != null) {
      tab.controller!.loadUrl(urlRequest: URLRequest(url: WebUri(url)));
    } else {
      tab.url = url; // Trang tab mới -> tạo WebView
      s.refresh();
    }
  }

  void _openInNewTab(String url) => s.newTab(private: s.privateMode, url: url);

  /// Mở [url] bên cạnh trang đang xem: máy tính -> chia đôi màn hình (trang bên trái,
  /// [url] bên phải, giống thanh bên Copilot của Edge); điện thoại -> tab mới.
  void _openBeside(String url) {
    final left = s.current;
    if (MediaQuery.sizeOf(context).width < 900) {
      _openInNewTab(url);
      return;
    }
    final r = s.newTab(private: left.incognito, url: url);
    setState(() {
      _splitLeft = left.id;
      _splitRight = r.id;
      _splitRatio = 0.55;
    });
  }

  /// Google Dịch cho đoạn chữ: tiếng Việt -> tiếng Anh, ngôn ngữ khác -> tiếng Việt.
  void _translateText(String text) {
    final vi = RegExp(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]', caseSensitive: false)
        .hasMatch(text);
    _openBeside(Uri.https('translate.google.com', '/', {
      'sl': 'auto',
      'tl': vi ? 'en' : 'vi',
      'text': text,
      'op': 'translate',
    }).toString());
  }

  /// Dịch / tìm chữ trong ảnh bằng Google Lens (Alt + bấm vào ảnh).
  void _lensImage(String src) =>
      _openBeside(Uri.https('lens.google.com', '/uploadbyurl', {'url': src}).toString());

  static const _ais = [
    ('Copilot', 'https://copilot.microsoft.com/', Icons.auto_awesome),
    ('ChatGPT', 'https://chatgpt.com/', Icons.chat_outlined),
    ('Gemini', 'https://gemini.google.com/app', Icons.diamond_outlined),
    ('Claude', 'https://claude.ai/new', Icons.psychology_alt_outlined),
  ];

  /// "Hỏi AI về trang này" (giống Hỏi AI của Cốc Cốc, Copilot của Edge): chép câu hỏi kèm nội dung
  /// trang (hoặc đoạn đã bôi đen) vào bộ nhớ tạm rồi mở trợ lý AI bên cạnh để dán (Ctrl+V).
  Future<void> _askAi({String? selection}) async {
    final t = s.current;
    final ai = await showDialog<(String, String, IconData)>(
      context: context,
      builder: (d) => SimpleDialog(
        title: Text(selection == null ? 'Hỏi AI về trang này' : 'Hỏi AI về đoạn đã chọn'),
        children: [
          for (final a in _ais)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(d, a),
              child: Row(children: [Icon(a.$3, color: KiColors.orange), const SizedBox(width: 12), Text(a.$1)]),
            ),
        ],
      ),
    );
    if (ai == null) return;
    final url = t.url ?? '';
    final youtube = RegExp(r'^https://(www\.|m\.)?(youtube\.com/watch|youtu\.be/)').hasMatch(url);
    String prompt;
    if (selection != null) {
      prompt = 'Giải thích và tóm tắt bằng tiếng Việt đoạn sau (trích từ $url):\n\n$selection';
    } else if (youtube) {
      prompt = 'Tóm tắt bằng tiếng Việt các ý chính của video YouTube này: $url';
    } else {
      final a = await _extractArticle(t);
      var body = a?.text.trim() ?? '';
      if (body.length > 12000) body = '${body.substring(0, 12000)}…';
      prompt = 'Tóm tắt bằng tiếng Việt các ý chính của trang web sau, rồi chờ câu hỏi tiếp theo của tôi.\n'
          'Tiêu đề: ${a?.title ?? t.title}\nĐịa chỉ: $url\n\nNội dung:\n$body';
    }
    await Clipboard.setData(ClipboardData(text: prompt));
    _openBeside(ai.$2);
    _toast('Đã chép câu hỏi kèm nội dung. Bấm vào ô chat của ${ai.$1} rồi nhấn Ctrl+V (hoặc giữ để Dán).');
  }

  void _goHome(BrowserTab t) {
    t
      ..url = null
      ..controller = null
      ..windowId = null
      ..title = 'Tab mới'
      ..progress = 1
      ..canGoBack = false
      ..canGoForward = false
      ..thumbnail = null;
    _finding = false;
    s.saveTabs();
    s.refresh();
  }

  void _reload(BrowserTab t) {
    if (t.url == null) return;
    if (t.progress < 1) {
      t.controller?.stopLoading();
    } else {
      t.controller?.reload();
    }
  }

  Future<void> _handleBack() async {
    final t = s.current;
    if (t.canGoBack && t.controller != null) {
      await t.controller!.goBack();
    } else if (t.url != null) {
      _goHome(t);
    } else {
      if (Platform.isAndroid) await SystemNavigator.pop();
    }
  }

  void _cycleTab(int delta) {
    final list = s.activeTabs;
    if (list.length < 2) return;
    final i = list.indexOf(s.current);
    s.selectTab(list[(i + delta) % list.length]);
  }

  /// Gọi API có thể chưa hỗ trợ trên một số nền tảng mà không làm crash app.
  void _safe(Future<void>? Function() call) {
    try {
      call()?.catchError((Object _) {});
    } catch (_) {}
  }

  void _toast(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(msg)));
  }

  /// Dịch cả trang bằng Google Dịch (mở bản dịch trong tab mới).
  void _translatePage(BrowserTab t, String to) {
    final url = t.url;
    if (url == null) {
      _openInNewTab('https://translate.google.com/?sl=vi&tl=en&op=translate');
      return;
    }
    _openInNewTab('https://translate.google.com/translate?sl=auto&tl=$to&u=${Uri.encodeComponent(url)}');
  }

  // ------------------------------------------------------------ find
  void _startFind() {
    if (s.current.url == null) return;
    setState(() => _finding = true);
  }

  Future<void> _find(BrowserTab t, String q, {bool backwards = false, bool next = false}) async {
    final native = t.find;
    if (native != null) {
      if (q.isEmpty) {
        _safe(() => native.clearMatches());
        t.findStatus = '';
        s.refresh();
      } else if (next) {
        _safe(() => native.findNext(forward: !backwards));
      } else {
        _safe(() => native.findAll(find: q));
      }
      return;
    }
    final c = t.controller;
    if (c == null) return;
    try {
      final js = _findJs
          .replaceAll('__Q__', jsonEncode(q))
          .replaceAll('__B__', backwards ? 'true' : 'false');
      final r = await c.evaluateJavascript(source: js);
      final n = r is num ? r.toInt() : int.tryParse('$r') ?? 0;
      t.findStatus = q.isEmpty ? '' : (n == 0 ? 'Không thấy' : '$n kết quả');
    } catch (_) {
      t.findStatus = '';
    }
    s.refresh();
  }

  void _closeFind(BrowserTab t) {
    _find(t, '');
    t.findStatus = '';
    _findText.clear();
    setState(() => _finding = false);
  }

  // ------------------------------------------------------- page tools
  Future<void> _toggleDesktop(BrowserTab t) async {
    t.desktopMode = !t.desktopMode;
    await t.controller?.setSettings(settings: _settingsFor(t));
    await t.controller?.reload();
    s.refresh();
  }

  Future<({String title, String text})?> _extractArticle(BrowserTab t) async {
    final c = t.controller;
    if (c == null) return null;
    try {
      final r = await c.evaluateJavascript(source: _extractJs);
      if (r is! String) return null;
      final m = jsonDecode(r) as Map<String, dynamic>;
      return (title: (m['title'] ?? '') as String, text: (m['text'] ?? '') as String);
    } catch (_) {
      return null;
    }
  }

  Future<void> _readAloud(BrowserTab t) async {
    if (_speaking) {
      await _tts.stop();
      setState(() => _speaking = false);
      return;
    }
    final a = await _extractArticle(t);
    if (a == null || a.text.trim().isEmpty) {
      _toast('Không tìm thấy nội dung để đọc');
      return;
    }
    final vi = RegExp(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]',
            caseSensitive: false)
        .hasMatch(a.text);
    try {
      await _tts.setLanguage(vi ? 'vi-VN' : 'en-US');
    } catch (_) {/* máy không có giọng đọc này – dùng giọng mặc định */}
    setState(() => _speaking = true);
    final text = a.text.length > 3900 ? a.text.substring(0, 3900) : a.text;
    await _tts.speak(text);
  }

  Future<void> _openReader(BrowserTab t) async {
    final a = await _extractArticle(t);
    if (!mounted) return;
    if (a == null || a.text.trim().isEmpty) {
      _toast('Trang này không hỗ trợ chế độ đọc');
      return;
    }
    Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ReaderScreen(title: a.title, text: a.text)));
  }

  Future<void> _openLibrary(int initialTab) async {
    final url = await Navigator.of(context).push<String>(MaterialPageRoute(
        builder: (_) => LibraryScreen(state: s, initialTab: initialTab)));
    if (url != null) _open(url);
  }

  void _openPasswords() => Navigator.of(context)
      .push(MaterialPageRoute(builder: (_) => const PasswordsScreen()));

  PasswordBridge _bridgeFor(BrowserTab t) =>
      _bridges.putIfAbsent(
          t.id,
          () => PasswordBridge(
                tabId: t.id,
                onAskSave: _askSave,
                onAskAddress: (f) {
                  if (mounted) setState(() => _pendingAddr = (tabId: t.id, fields: f));
                },
                onManageAddresses: _openAddresses,
                onTranslate: _translateText,
                onAskAi: (text) => _askAi(selection: text),
                onImage: _lensImage,
              ));

  void _openAddresses() => Navigator.of(context)
      .push(MaterialPageRoute(builder: (_) => const AddressesScreen()));

  /// Thanh "Lưu thông tin để tự điền?" (giống Edge hỏi lưu địa chỉ).
  Widget _addrBar(Map<String, String> f, ColorScheme scheme) {
    final label = [f['name'], f['phone'], f['street'], f['city']].whereType<String>().join(' · ');
    return Material(
      color: scheme.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        child: Wrap(crossAxisAlignment: WrapCrossAlignment.center, spacing: 8, children: [
          const Icon(Icons.contact_mail_outlined, color: KiColors.orange),
          const Text('Lưu thông tin này để tự điền lần sau?', style: TextStyle(fontWeight: FontWeight.w600)),
          Text(label, maxLines: 1, overflow: TextOverflow.ellipsis),
          TextButton(onPressed: () => setState(() => _pendingAddr = null), child: const Text('Không')),
          FilledButton(
            onPressed: () async {
              setState(() => _pendingAddr = null);
              await kiAddressBook.upsert(AddressProfile(fields: Map.of(f)));
              _toast('Đã lưu thông tin. Lần sau bấm vào ô nhập để chọn điền.');
            },
            child: const Text('Lưu'),
          ),
        ]),
      ),
    );
  }

  void _askSave(PendingSave p) {
    if (mounted) setState(() => _pendingSave = p);
  }

  Future<void> _answerSave(PendingSave p, {required bool save, bool never = false}) async {
    setState(() => _pendingSave = null);
    if (never) {
      await kiVault.block(p.origin);
      _toast('Kii sẽ không hỏi lưu mật khẩu cho ${Uri.parse(p.origin).host} nữa');
    } else if (save) {
      await kiVault.upsert(origin: p.origin, username: p.username, password: p.password);
      _toast(p.existing == null ? 'Đã lưu mật khẩu' : 'Đã cập nhật mật khẩu');
    }
  }

  Future<void> _suggestPassword(BrowserTab t) async {
    final c = t.controller;
    if (c == null) return;
    final pass = PasswordVault.generate();
    final n = await PasswordBridge.fillNew(c, pass);
    await Clipboard.setData(ClipboardData(text: pass));
    if (n == 0) {
      _toast('Trang này không có ô mật khẩu – đã sao chép mật khẩu mạnh để bạn dán');
      return;
    }
    final origin = originOf(t.url ?? '');
    if (origin != null) {
      _askSave(PendingSave(t.id, origin, '', pass));
    }
    _toast('Đã điền mật khẩu mạnh và sao chép vào bộ nhớ tạm');
  }

  /// Thanh "Đã có Kii x.y.z" (giống Edge báo cập nhật).
  Widget _updateBar(ColorScheme scheme) => ListenableBuilder(
        listenable: kiUpdater,
        builder: (context, _) {
          final u = kiUpdater.available;
          if (u == null) return const SizedBox.shrink();
          final p = kiUpdater.progress;
          return Material(
            color: scheme.tertiaryContainer,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: Row(children: [
                const Icon(Icons.system_update_alt, color: KiColors.orange),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    kiUpdater.error ??
                        (p != null
                            ? 'Đang tải Kii ${u.version}… ${(p * 100).round()}%'
                            : 'Đã có Kii ${u.version}. Cập nhật để có tính năng và bản vá bảo mật mới.'),
                  ),
                ),
                if (p != null)
                  SizedBox(width: 120, child: LinearProgressIndicator(value: p))
                else ...[
                  TextButton(
                    onPressed: () => launchUrl(Uri.parse(u.pageUrl),
                        mode: LaunchMode.externalApplication),
                    child: const Text('Có gì mới'),
                  ),
                  TextButton(onPressed: kiUpdater.skip, child: const Text('Bỏ qua bản này')),
                  FilledButton(onPressed: kiUpdater.install, child: const Text('Cập nhật')),
                ],
              ]),
            ),
          );
        },
      );

  Widget _saveBar(PendingSave p, ColorScheme scheme) {
    final host = Uri.tryParse(p.origin)?.host ?? p.origin;
    final update = p.existing != null;
    return Material(
      color: scheme.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        child: Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 8,
          children: [
            const Icon(Icons.key, color: KiColors.orange),
            Text(update ? 'Cập nhật mật khẩu cho ${p.username} trên $host?' : 'Lưu mật khẩu cho $host?',
                style: const TextStyle(fontWeight: FontWeight.w600)),
            if (!update)
              ActionChip(
                avatar: const Icon(Icons.edit, size: 16),
                label: Text(p.username.isEmpty ? '(thêm tên người dùng)' : p.username),
                onPressed: () async {
                  final c = TextEditingController(text: p.username);
                  final v = await showDialog<String>(
                    context: context,
                    builder: (d) => AlertDialog(
                      title: const Text('Tên người dùng'),
                      content: TextField(controller: c, autofocus: true),
                      actions: [
                        FilledButton(onPressed: () => Navigator.pop(d, c.text), child: const Text('OK')),
                      ],
                    ),
                  );
                  c.dispose();
                  if (v != null) setState(() => p.username = v.trim());
                },
              ),
            Text('•' * math.min(p.password.length, 12)),
            if (!update)
              TextButton(
                  onPressed: () => _answerSave(p, save: false, never: true),
                  child: const Text('Không bao giờ')),
            TextButton(
                onPressed: () => _answerSave(p, save: false), child: const Text('Để sau')),
            FilledButton(
                onPressed: () => _answerSave(p, save: true),
                child: Text(update ? 'Cập nhật' : 'Lưu')),
          ],
        ),
      ),
    );
  }

  /// Biểu tượng chìa khóa trong ô địa chỉ khi trang có mật khẩu đã lưu.
  Widget _keyButton(BrowserTab tab) => ListenableBuilder(
        listenable: kiVault,
        builder: (context, _) {
          final origin = originOf(tab.url ?? '');
          final list = origin == null ? const <PasswordEntry>[] : kiVault.forOrigin(origin);
          if (list.isEmpty) return const SizedBox.shrink();
          return PopupMenuButton<int>(
            tooltip: 'Mật khẩu đã lưu cho trang này',
            icon: const Icon(Icons.key, size: 18, color: KiColors.orange),
            onSelected: (i) {
              if (i == -1) {
                _openPasswords();
              } else if (tab.controller != null) {
                PasswordBridge.fill(tab.controller!, list[i]);
              }
            },
            itemBuilder: (_) => [
              for (var i = 0; i < list.length; i++)
                PopupMenuItem(
                  value: i,
                  child: ListTile(
                    dense: true,
                    leading: const Icon(Icons.person_outline),
                    title: Text(list[i].username.isEmpty ? '(không tên)' : list[i].username),
                    subtitle: const Text('Bấm để điền'),
                  ),
                ),
              const PopupMenuDivider(),
              const PopupMenuItem(value: -1, child: Text('Quản lý mật khẩu')),
            ],
          );
        },
      );

  /// Đang xem trang một tiện ích trên Chrome Web Store / Edge Add-ons?
  static bool _isStoreDetail(String? url) {
    if (url == null) return false;
    final host = Uri.tryParse(url)?.host ?? '';
    final store = host == 'chromewebstore.google.com' ||
        host == 'chrome.google.com' ||
        host == 'microsoftedge.microsoft.com';
    return store && url.contains('/detail/') && KiExtensions.parseStoreLink(url) != null;
  }

  /// Menu chuột phải trên tab (giống Edge).
  Future<void> _tabMenu(BrowserTab t, Offset pos) async {
    final list = s.activeTabs;
    final i = list.indexOf(t);
    final v = await showMenu<String>(
      context: context,
      position: RelativeRect.fromLTRB(pos.dx, pos.dy, pos.dx, pos.dy),
      items: [
        const PopupMenuItem(value: 'new', child: Text('Tab mới bên phải')),
        if (t.url != null) const PopupMenuItem(value: 'reload', child: Text('Tải lại')),
        const PopupMenuItem(value: 'dup', child: Text('Nhân bản tab')),
        PopupMenuItem(value: 'pin', child: Text(t.pinned ? 'Bỏ ghim tab' : 'Ghim tab')),
        if (t != s.current && MediaQuery.sizeOf(context).width >= 900)
          const PopupMenuItem(value: 'split', child: Text('Xem cạnh tab hiện tại (chia đôi)')),
        if (t != s.current && t.url != null && !t.asleep)
          const PopupMenuItem(value: 'sleep', child: Text('Cho tab ngủ ngay')),
        const PopupMenuDivider(),
        if (!t.pinned) const PopupMenuItem(value: 'close', child: Text('Đóng tab   (Ctrl+W)')),
        if (list.length > 1) const PopupMenuItem(value: 'others', child: Text('Đóng các tab khác')),
        if (i >= 0 && i < list.length - 1)
          const PopupMenuItem(value: 'right', child: Text('Đóng các tab bên phải')),
        if (s.closedTabs.isNotEmpty)
          const PopupMenuItem(value: 'reopen', child: Text('Mở lại tab đã đóng   (Ctrl+Shift+T)')),
        if (!t.pinned || canSendTab(s, t)) ...tabGroupMenuItems(s, t),
      ],
    );
    if (!mounted) return;
    if (handleTabGroupMenu(context, s, t, v)) return;
    switch (v) {
      case 'new':
        final nt = s.newTab(private: t.incognito);
        s.moveTab(s.activeTabs.indexOf(nt), i + 1);
      case 'reload':
        t.controller?.reload();
      case 'dup':
        s.duplicateTab(t);
      case 'pin':
        s.setPinned(t, !t.pinned);
      case 'split':
        _startSplit(t);
      case 'sleep':
        s.sleepTab(t);
      case 'close':
        s.closeTab(t);
      case 'others':
        s.closeOtherTabs(t);
      case 'right':
        s.closeTabsToRight(t);
      case 'reopen':
        s.reopenClosedTab();
    }
  }

  /// In trang (hộp thoại in của Edge WebView2 / hệ điều hành).
  Future<void> _print(BrowserTab t) async {
    try {
      await t.controller?.evaluateJavascript(source: 'window.print();');
    } catch (_) {
      _toast('Trang này không in được');
    }
  }

  /// Chụp phần trang đang hiển thị và lưu thành ảnh PNG (giống "Chụp web" của Edge).
  Future<void> _capture(BrowserTab t) async {
    final c = t.controller;
    if (c == null) return;
    try {
      final png = await c.takeScreenshot(
          screenshotConfiguration: ScreenshotConfiguration(compressFormat: CompressFormat.PNG));
      if (png == null) throw 'no image';
      final now = DateTime.now();
      String two(int x) => x.toString().padLeft(2, '0');
      final uri = await FilePicker.saveFile(
        fileName: 'Kii chụp ${now.year}-${two(now.month)}-${two(now.day)} ${two(now.hour)}${two(now.minute)}${two(now.second)}.png',
        bytes: png,
        mimeType: 'image/png',
        dialogTitle: 'Lưu ảnh chụp trang',
      );
      if (uri != null) _toast('Đã lưu ảnh chụp trang');
    } catch (e) {
      _toast('Không chụp được trang này');
    }
  }

  void _selectTabNumber(int n) {
    final list = s.activeTabs;
    if (list.isEmpty) return;
    s.selectTab(n >= 9 || n > list.length ? list.last : list[n - 1]);
  }

  void _openSettings() => Navigator.of(context)
      .push(MaterialPageRoute(builder: (_) => SettingsScreen(state: s)));

  Future<void> _addToCollection(BrowserTab t) async {
    final ctrl = TextEditingController();
    final name = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Thêm vào Bộ sưu tập'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          for (final c in s.collections.keys)
            ListTile(
              leading: const Icon(Icons.collections_bookmark_outlined),
              title: Text(c),
              onTap: () => Navigator.pop(ctx, c),
            ),
          TextField(
            controller: ctrl,
            decoration: const InputDecoration(labelText: 'Bộ sưu tập mới'),
            onSubmitted: (v) => Navigator.pop(ctx, v),
          ),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Hủy')),
          FilledButton(
              onPressed: () => Navigator.pop(ctx, ctrl.text), child: const Text('Lưu')),
        ],
      ),
    );
    ctrl.dispose();
    if (name != null && name.trim().isNotEmpty) {
      s.addToCollection(name, t);
      _toast('Đã thêm vào "$name"');
    }
  }

  // ---------------------------------------------------------------- menu
  List<_MenuItem> _menuItems(BrowserTab t, {required bool wide}) {
    final onPage = t.url != null;
    return [
      _MenuItem(Icons.add_box_outlined, 'Tab mới', () => s.newTab(), 'Ctrl+T'),
      _MenuItem(Icons.privacy_tip_outlined, 'Tab InPrivate', () => s.newTab(private: true),
          'Ctrl+Shift+N'),
      _MenuItem(
          onPage && s.isBookmarked(t.url!) ? Icons.star : Icons.star_border,
          'Dấu trang',
          onPage ? () => s.toggleBookmark(t) : null,
          'Ctrl+D'),
      _MenuItem(Icons.bookmarks_outlined, 'Yêu thích', () => _openLibrary(0)),
      _MenuItem(Icons.history, 'Lịch sử', () => _openLibrary(1), 'Ctrl+H'),
      _MenuItem(Icons.collections_bookmark_outlined, 'Bộ sưu tập', () => _openLibrary(2)),
      _MenuItem(Icons.devices_other, 'Tab từ\nthiết bị khác', () => _openLibrary(3)),
      if (s.closedTabs.isNotEmpty)
        _MenuItem(Icons.restore_page_outlined, 'Mở lại tab\nđã đóng', s.reopenClosedTab, 'Ctrl+Shift+T'),
      if (wide)
        _MenuItem(_split == null ? Icons.vertical_split : Icons.close_fullscreen,
            _split == null ? 'Chia đôi\nmàn hình' : 'Thoát\nchia đôi', () {
          if (_split == null) {
            _startSplit();
          } else {
            _exitSplit();
          }
        }),
      if (wide)
        _MenuItem(Icons.view_sidebar_outlined, s.verticalTabs ? 'Tab ngang' : 'Tab dọc',
            () => s.setVerticalTabs(!s.verticalTabs)),
      _MenuItem(Icons.print_outlined, 'In', onPage ? () => _print(t) : null, 'Ctrl+P'),
      _MenuItem(Icons.screenshot_monitor_outlined, 'Chụp\ntrang web', onPage ? () => _capture(t) : null,
          'Ctrl+Shift+S'),
      _MenuItem(Icons.library_add_outlined, 'Thêm vào\nbộ sưu tập',
          onPage ? () => _addToCollection(t) : null),
      _MenuItem(Icons.auto_awesome, 'Hỏi AI\nvề trang này', onPage ? () => _askAi() : null),
      if (s.remoteDevices.isNotEmpty)
        _MenuItem(Icons.send_to_mobile_outlined, 'Gửi tab\ntới thiết bị',
            canSendTab(s, t) ? () => showSendTabSheet(context, s, t) : null),
      _MenuItem(Icons.translate, 'Dịch trang\nsang tiếng Anh', () => _translatePage(t, 'en')),
      _MenuItem(Icons.g_translate, 'Dịch trang\nsang tiếng Việt',
          onPage ? () => _translatePage(t, 'vi') : null),
      if (!wide)
        _MenuItem(Icons.view_sidebar_outlined, 'Thanh bên\n(AI, Dịch, Mail)',
            () => showMobileSidebar(context, _openInNewTab,
                [for (final a in sidebarApps) if (!s.hiddenSidebarApps.contains(a.url)) a])),
      _MenuItem(Icons.find_in_page_outlined, 'Tìm trong trang',
          onPage ? _startFind : null, 'Ctrl+F'),
      _MenuItem(_speaking ? Icons.stop_circle_outlined : Icons.record_voice_over_outlined,
          _speaking ? 'Dừng đọc' : 'Đọc to', onPage ? () => _readAloud(t) : null),
      _MenuItem(Icons.chrome_reader_mode_outlined, 'Trình đọc',
          onPage ? () => _openReader(t) : null),
      if (!wide)
        _MenuItem(t.desktopMode ? Icons.phone_android : Icons.desktop_windows_outlined,
            t.desktopMode ? 'Trang di động' : 'Trang máy tính',
            onPage ? () => _toggleDesktop(t) : null),
      _MenuItem(Icons.link, 'Sao chép\nliên kết', onPage
          ? () {
              Clipboard.setData(ClipboardData(text: t.url!));
              _toast('Đã sao chép liên kết');
            }
          : null),
      if (!wide)
        _MenuItem(Icons.account_circle_outlined, 'Tài khoản\n& đồng bộ',
            () => showAccountDialog(context, s)),
      _MenuItem(Icons.key_outlined, 'Mật khẩu', _openPasswords),
      if (wide && KiExtensions.supported)
        _MenuItem(Icons.extension_outlined, 'Tiện ích', () => Navigator.of(context).push(
            MaterialPageRoute(builder: (_) => ExtensionsScreen(onOpen: _openInNewTab)))),
      _MenuItem(Icons.move_down, 'Nhập dữ liệu\ntừ Chrome/Edge', () => Navigator.of(context)
          .push(MaterialPageRoute(builder: (_) => ImportScreen(state: s)))),
      _MenuItem(Icons.password, 'Đề xuất\nmật khẩu mạnh',
          onPage ? () => _suggestPassword(t) : null),
      _MenuItem(Icons.settings_outlined, 'Cài đặt', _openSettings),
    ];
  }

  void _openMobileMenu(BrowserTab t) {
    final items = _menuItems(t, wide: false);
    showModalBottomSheet(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (ctx) => SafeArea(
        child: ConstrainedBox(
          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(ctx).height * 0.7),
          child: GridView.count(
          crossAxisCount: 4,
          shrinkWrap: true,
          padding: const EdgeInsets.fromLTRB(8, 0, 8, 16),
          childAspectRatio: 0.95,
          children: [
            for (final it in items)
              InkWell(
                borderRadius: BorderRadius.circular(12),
                onTap: it.onTap == null
                    ? null
                    : () {
                        Navigator.pop(ctx);
                        it.onTap!();
                      },
                child: Opacity(
                  opacity: it.onTap == null ? 0.35 : 1,
                  child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                    Icon(it.icon, color: KiColors.orange),
                    const SizedBox(height: 6),
                    Text(it.label,
                        textAlign: TextAlign.center,
                        style: Theme.of(ctx).textTheme.labelSmall),
                  ]),
                ),
              ),
          ],
        ),
        ),
      ),
    );
  }

  Widget _desktopMenuButton(BrowserTab t) => IconButton(
        tooltip: 'Cài đặt và hơn thế nữa (Alt+F)',
        icon: const Icon(Icons.more_horiz),
        onPressed: () => _openDesktopMenu(t),
      );

  /// Menu công cụ trên máy tính: danh sách cuộn được, luôn có thanh cuộn khi vượt quá chiều cao
  /// màn hình (trước đây menu dài bị cắt mất các mục cuối như "Cài đặt").
  Future<void> _openDesktopMenu(BrowserTab t) async {
    final items = _menuItems(t, wide: true);
    final scheme = Theme.of(context).colorScheme;
    final controller = ScrollController();
    final chosen = await showDialog<int>(
      context: context,
      barrierColor: Colors.transparent,
      builder: (ctx) {
        final maxH = MediaQuery.sizeOf(ctx).height * 0.82;
        return Stack(children: [
          Positioned(
            top: 48,
            right: 8,
            child: Material(
              elevation: 8,
              borderRadius: BorderRadius.circular(10),
              clipBehavior: Clip.antiAlias,
              color: scheme.surface,
              child: ConstrainedBox(
                constraints: BoxConstraints(maxWidth: 320, maxHeight: maxH),
                child: Scrollbar(
                  controller: controller,
                  thumbVisibility: true,
                  child: ListView(
                    controller: controller,
                    padding: const EdgeInsets.symmetric(vertical: 6),
                    shrinkWrap: true,
                    children: [
                      for (var i = 0; i < items.length; i++)
                        _desktopMenuRow(ctx, items[i], i, scheme),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ]);
      },
    );
    controller.dispose();
    if (chosen != null) items[chosen].onTap?.call();
  }

  Widget _desktopMenuRow(BuildContext ctx, _MenuItem it, int i, ColorScheme scheme) {
    final enabled = it.onTap != null;
    return InkWell(
      onTap: enabled ? () => Navigator.pop(ctx, i) : null,
      child: Opacity(
        opacity: enabled ? 1 : 0.38,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Row(children: [
            Icon(it.icon, size: 20, color: KiColors.orange),
            const SizedBox(width: 12),
            Expanded(child: Text(it.label.replaceAll('\n', ' '))),
            if (it.shortcut != null)
              Text(it.shortcut!, style: TextStyle(color: Theme.of(ctx).hintColor, fontSize: 12)),
          ]),
        ),
      ),
    );
  }

  // --------------------------------------------------------------- webview
  InAppWebViewSettings _settingsFor(BrowserTab t) => kiWebViewSettings(
        incognito: t.incognito,
        desktopMode: t.desktopMode,
        trackingPrevention: s.trackingPrevention,
      );

  Widget _tabBody(BrowserTab t) {
    if (t.url == null && t.windowId == null) {
      return NewTabPage(state: s, incognito: t.incognito, onOpen: _open);
    }
    if (t.asleep) {
      // WebView đã giải phóng; tab được đánh thức khi bạn chọn nó (BrowserState.selectTab).
      return GestureDetector(
        onTap: () => s.selectTab(t),
        child: ColoredBox(
          color: Theme.of(context).colorScheme.surfaceContainerLow,
          child: const Center(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              Icon(Icons.bedtime_outlined, size: 48, color: KiColors.orange),
              SizedBox(height: 8),
              Text('Tab đang ngủ để tiết kiệm bộ nhớ – bấm để mở lại'),
            ]),
          ),
        ),
      );
    }
    final popup = t.windowId != null;
    final webView = InAppWebView(
      webViewEnvironment: kiWebViewEnvironment,
      windowId: t.windowId,
      initialUrlRequest: popup ? null : URLRequest(url: WebUri(t.url!)),
      initialSettings: _settingsFor(t),
      findInteractionController: t.find,
      // Chính tả tiếng Việt: Windows chưa có sẵn; Android/iOS dùng bàn phím của máy.
      initialUserScripts: kiPasswordScripts(_bridgeFor(t),
          extra: !isMobile && SpellSettings.enabled ? kiSpellJs : '',
          keyedExtra: s.selectionTools ? kiSelectJs : ''),
      onWebViewCreated: (c) {
        t.controller = c;
        _bridgeFor(t).attach(c);
        if (!isMobile) SpellSettings.attach(c);
        t.windowId = null; // chỉ dùng một lần lúc tạo
      },
      onLoadStart: (c, url) {
        if (url != null) t.url = url.toString();
        t.loadError = null;
        t.loadedOk = false;
        t.progress = 0.05;
        s.refresh();
      },
      onProgressChanged: (c, p) {
        t.progress = p / 100;
        s.refresh();
      },
      onTitleChanged: (c, title) {
        t.title = (title == null || title.isEmpty) ? (t.url ?? '') : title;
        s.refresh();
      },
      onUpdateVisitedHistory: (c, url, isReload) async {
        if (url == null) return;
        t.url = url.toString();
        t.canGoBack = await c.canGoBack();
        t.canGoForward = await c.canGoForward();
        s.refresh();
      },
      onLoadStop: (c, url) async {
        t.progress = 1;
        // Tải xong thành công -> gỡ mọi trang lỗi còn sót (vd từ điều hướng bị hủy trước đó).
        t.loadedOk = true;
        t.loadError = null;
        t.canGoBack = await c.canGoBack();
        t.canGoForward = await c.canGoForward();
        var title = await c.getTitle();
        if (title == null || title.isEmpty) {
          // WebView2 đôi khi chưa có tiêu đề lúc này -> hỏi thẳng trang.
          try {
            final r = await c.evaluateJavascript(source: 'document.title');
            if (r is String) title = r;
          } catch (_) {}
        }
        if (title != null && title.isNotEmpty) t.title = title;
        if (url != null) {
          s.addHistory(t, url.toString(), t.title);
          if (SmokeTest.enabled) SmokeTest.report(c, t.title, url.toString());
        }
        if (isMobile) {
          try {
            t.thumbnail = await c.takeScreenshot(
                screenshotConfiguration: ScreenshotConfiguration(
                    compressFormat: CompressFormat.JPEG, quality: 30));
          } catch (_) {}
        }
        s.saveTabs();
        s.refresh();
      },
      onReceivedError: (c, request, error) {
        // CHỈ hiện trang lỗi khi: đúng khung chính, không phải bị hủy/dừng, và điều hướng này
        // chưa từng tải thành công. Nhờ vậy trang tự chuyển hướng (điều hướng cũ bị hủy) không
        // bị che bằng trang lỗi.
        final mainFrame = request.isForMainFrame ?? false;
        final t2 = error.type;
        final cancelled = t2 == WebResourceErrorType.CANCELLED ||
            t2 == WebResourceErrorType.USER_CANCELLED_AUTHENTICATION;
        if (mainFrame && !cancelled && !t.loadedOk) {
          t.progress = 1;
          t.loadError = error.description;
          s.refresh();
        }
      },
      // Liên kết target=_blank / cửa sổ bật lên (vd đăng nhập Google, Microsoft)
      // -> mở trong tab mới, vẫn giữ liên kết với trang gốc.
      onCreateWindow: (c, action) async {
        s.newTab(
          private: t.incognito,
          url: action.request.url?.toString() ?? 'about:blank',
          windowId: action.windowId,
        );
        return true;
      },
      onCloseWindow: (c) => s.closeTab(t),
      // Windows: PHẢI luôn trả lời, nếu không plugin nhận null (xem KI_PATCHES.md mục 5).
      onPermissionRequest: isMobile
          ? null
          : (c, req) => SitePermissions.ask(context, req,
              visible: t == s.current, remember: !t.incognito),
      shouldOverrideUrlLoading: isMobile
          ? (c, action) async {
              final uri = action.request.url;
              if (uri == null) return NavigationActionPolicy.ALLOW;
              const web = {'http', 'https', 'about', 'data', 'javascript', 'blob', 'file'};
              if (!web.contains(uri.scheme)) {
                // tel:, mailto:, intent:, zalo:, momo:… -> mở bằng ứng dụng tương ứng
                try {
                  await launchUrl(uri, mode: LaunchMode.externalApplication);
                } catch (_) {}
                return NavigationActionPolicy.CANCEL;
              }
              return NavigationActionPolicy.ALLOW;
            }
          : null,
      onDownloadStartRequest: isMobile
          ? (c, req) async {
              _toast('Đang tải xuống: ${req.suggestedFilename ?? req.url.toString()}');
              try {
                await launchUrl(req.url, mode: LaunchMode.externalApplication);
              } catch (_) {}
            }
          : null, // Windows: dùng trình tải xuống có sẵn của Edge WebView2
    );
    if (t.loadError == null) return webView;
    // Trang chính tải lỗi -> hiện thông báo kèm nút thử lại thay vì màn hình trắng.
    return Stack(children: [webView, _loadErrorView(t)]);
  }

  Widget _loadErrorView(BrowserTab t) {
    final scheme = Theme.of(context).colorScheme;
    return Positioned.fill(
      child: ColoredBox(
        color: scheme.surface,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                const Icon(Icons.wifi_off, size: 56, color: KiColors.orange),
                const SizedBox(height: 16),
                Text('Không mở được trang này',
                    style: Theme.of(context).textTheme.titleLarge, textAlign: TextAlign.center),
                const SizedBox(height: 8),
                Text(t.url ?? '',
                    style: Theme.of(context).textTheme.bodySmall, textAlign: TextAlign.center),
                const SizedBox(height: 8),
                Text(
                  'Kiểm tra kết nối mạng rồi thử lại. Nếu vừa cài Kii và mọi trang đều không mở được, '
                  'có thể máy thiếu Microsoft Edge WebView2 Runtime (cài lại Kii bằng bộ cài đầy đủ).\n\n'
                  'Chi tiết: ${t.loadError}',
                  style: Theme.of(context).textTheme.bodySmall,
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 20),
                Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  FilledButton.icon(
                    icon: const Icon(Icons.refresh),
                    label: const Text('Thử lại'),
                    onPressed: () {
                      t.loadError = null;
                      s.refresh();
                      t.controller?.reload();
                    },
                  ),
                  const SizedBox(width: 12),
                  OutlinedButton(
                    onPressed: () => _goHome(t),
                    child: const Text('Về trang chủ'),
                  ),
                ]),
              ]),
            ),
          ),
        ),
      ),
    );
  }

  Widget _keyed(BrowserTab t) =>
      KeyedSubtree(key: _tabKeys.putIfAbsent(t.id, () => GlobalKey()), child: _tabBody(t));

  Widget _tabStack(BrowserTab tab) {
    final all = s.allTabs;
    final ids = {for (final t in all) t.id};
    _tabKeys.removeWhere((id, _) => !ids.contains(id));
    final split = _split;
    if (split != null) return _splitView(split.$1, split.$2);
    return IndexedStack(
      index: math.max(0, all.indexOf(tab)),
      children: [for (final t in all) _keyed(t)],
    );
  }

  /// Hai tab cạnh nhau; các tab khác vẫn được giữ (ẩn) để không phải tải lại.
  Widget _splitView(BrowserTab l, BrowserTab r) {
    final others = [for (final t in s.allTabs) if (t != l && t != r) t];
    return Stack(fit: StackFit.expand, children: [
      if (others.isNotEmpty) Offstage(child: IndexedStack(children: [for (final t in others) _keyed(t)])),
      LayoutBuilder(builder: (context, box) {
        const gap = 6.0;
        final lw = (box.maxWidth - gap) * _splitRatio;
        return Row(children: [
          SizedBox(width: lw, child: _splitPane(l, left: true)),
          MouseRegion(
            cursor: SystemMouseCursors.resizeColumn,
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onHorizontalDragUpdate: (d) => setState(() {
                _splitRatio = (_splitRatio + d.delta.dx / (box.maxWidth - gap)).clamp(0.2, 0.8);
              }),
              onDoubleTap: () => setState(() => _splitRatio = 0.5),
              child: Container(
                width: gap,
                color: Theme.of(context).colorScheme.outlineVariant,
                child: const Center(child: Icon(Icons.drag_indicator, size: 12)),
              ),
            ),
          ),
          Expanded(child: _splitPane(r, left: false)),
        ]);
      }),
    ]);
  }

  Widget _splitPane(BrowserTab t, {required bool left}) {
    final scheme = Theme.of(context).colorScheme;
    final active = s.current == t;
    return Column(children: [
      Container(
        height: 28,
        padding: const EdgeInsets.symmetric(horizontal: 8),
        decoration: BoxDecoration(
          color: active ? KiColors.orange.withValues(alpha: 0.16) : scheme.surfaceContainer,
          border: Border(bottom: BorderSide(color: active ? KiColors.orange : scheme.outlineVariant, width: 2)),
        ),
        child: Row(children: [
          Expanded(
            child: GestureDetector(
              onTap: () => s.selectTab(t),
              child: Text(t.title,
                  maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.labelMedium),
            ),
          ),
          IconButton(
            tooltip: 'Đổi bên',
            iconSize: 16,
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.swap_horiz),
            onPressed: () => setState(() {
              final x = _splitLeft;
              _splitLeft = _splitRight;
              _splitRight = x;
            }),
          ),
          IconButton(
            tooltip: 'Thoát chia đôi (giữ tab này)',
            iconSize: 16,
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.close_fullscreen),
            onPressed: () {
              s.selectTab(t);
              _exitSplit();
            },
          ),
        ]),
      ),
      Expanded(
        child: Listener(
          // Bấm vào nửa nào thì nửa đó là tab đang dùng (thanh địa chỉ, phím tắt...).
          onPointerDown: (_) {
            if (s.current != t) s.selectTab(t);
          },
          child: _keyed(t),
        ),
      ),
    ]);
  }

  // ---------------------------------------------------------------- tab dọc
  Widget _verticalTabs(BrowserTab current, ColorScheme scheme) {
    final list = s.activeTabs;
    final small = s.verticalTabsCollapsed;
    return Container(
      width: small ? 52 : 250,
      decoration: BoxDecoration(
        color: current.incognito ? const Color(0xFF1E1433) : scheme.surfaceContainerHighest,
        border: Border(right: BorderSide(color: scheme.outlineVariant)),
      ),
      child: Column(children: [
        const SizedBox(height: 4),
        Wrap(alignment: WrapAlignment.center, children: [
          IconButton(
            tooltip: small ? 'Mở rộng' : 'Thu gọn',
            iconSize: 18,
            icon: Icon(small ? Icons.keyboard_double_arrow_right : Icons.keyboard_double_arrow_left),
            onPressed: s.toggleVerticalTabsCollapsed,
          ),
          if (!small) ...[
            IconButton(
              tooltip: s.privateMode ? 'Về tab thường' : 'Các tab InPrivate',
              iconSize: 18,
              icon: Icon(s.privateMode ? Icons.privacy_tip : Icons.privacy_tip_outlined,
                  color: s.privateMode ? KiColors.privatePurple : null),
              onPressed: () => s.switchMode(!s.privateMode),
            ),
            IconButton(
              tooltip: 'Tắt tab dọc',
              iconSize: 18,
              icon: const Icon(Icons.view_week_outlined),
              onPressed: () => s.setVerticalTabs(false),
            ),
          ],
        ]),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
          child: small
              ? IconButton(
                  tooltip: 'Tab mới (Ctrl+T)',
                  icon: const Icon(Icons.add),
                  onPressed: () => s.newTab(private: s.privateMode))
              : OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(34)),
                  icon: const Icon(Icons.add, size: 18),
                  label: const Text('Tab mới'),
                  onPressed: () => s.newTab(private: s.privateMode),
                ),
        ),
        Expanded(
          child: ReorderableListView(
            buildDefaultDragHandles: false,
            padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
            onReorder: s.moveTab,
            proxyDecorator: (child, _, __) => Material(elevation: 4, child: child),
            children: [
              for (var i = 0; i < list.length; i++)
                ReorderableDragStartListener(
                  key: ValueKey('vtab-${list[i].id}'),
                  index: i,
                  child: _groupedVerticalTile(list, i, current, small, scheme),
                ),
            ],
          ),
        ),
      ]),
    );
  }

  Widget _groupedVerticalTile(List<BrowserTab> list, int i, BrowserTab current, bool small, ColorScheme scheme) {
    final t = list[i];
    final g = s.groups[t.groupId];
    final tile = _verticalTile(t, t == current, small, scheme);
    if (g == null) return tile;
    final first = i == 0 || list[i - 1].groupId != g.id;
    final header = first ? TabGroupChip(state: s, group: g, vertical: true, small: small) : null;
    if (g.collapsed) return header ?? const SizedBox(height: 0);
    return Column(mainAxisSize: MainAxisSize.min, children: [
      if (header != null) header,
      Container(
        padding: const EdgeInsets.only(left: 3),
        decoration: BoxDecoration(border: Border(left: BorderSide(color: Color(g.argb), width: 3))),
        child: tile,
      ),
    ]);
  }

  Widget _verticalTile(BrowserTab t, bool selected, bool small, ColorScheme scheme) {
    final loading = t.url != null && t.progress < 1;
    final icon = loading
        ? const SizedBox(
            width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: KiColors.orange))
        : t.url == null
            ? const Icon(Icons.auto_awesome, size: 16, color: KiColors.orange)
            : Image.network(_favicon(t.url!),
                width: 16, height: 16, errorBuilder: (_, __, ___) => const Icon(Icons.public, size: 16));
    return Listener(
      onPointerDown: (e) {
        if (e.buttons == kMiddleMouseButton && !t.pinned) s.closeTab(t);
        if (e.buttons == kSecondaryMouseButton) _tabMenu(t, e.position);
      },
      child: Tooltip(
        message: '${t.title}\n${t.url ?? ''}',
        waitDuration: const Duration(milliseconds: 700),
        child: InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: () => s.selectTab(t),
          child: Container(
            height: 36,
            margin: const EdgeInsets.symmetric(vertical: 1),
            padding: const EdgeInsets.symmetric(horizontal: 10),
            decoration: BoxDecoration(
              color: selected ? scheme.surface : Colors.transparent,
              borderRadius: BorderRadius.circular(8),
              border: selected ? Border.all(color: KiColors.orange.withValues(alpha: 0.5)) : null,
            ),
            child: Opacity(
              opacity: t.asleep ? 0.55 : 1,
              child: Row(children: [
                icon,
                if (!small) ...[
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(t.title,
                        maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.bodySmall),
                  ),
                  if (t.pinned) const Icon(Icons.push_pin, size: 14),
                  if (t.asleep) const Icon(Icons.bedtime_outlined, size: 14),
                  if (!t.pinned)
                    InkWell(
                      borderRadius: BorderRadius.circular(10),
                      onTap: () => s.closeTab(t),
                      child: const Padding(padding: EdgeInsets.all(4), child: Icon(Icons.close, size: 14)),
                    ),
                ],
              ]),
            ),
          ),
        ),
      ),
    );
  }

  // -------------------------------------------------------------------- UI
  /// Phím tắt của cả cửa sổ. Không dùng CallbackShortcuts vì nó chỉ chạy khi có widget đang giữ
  /// tiêu điểm: sau khi bấm vào chỗ trống hoặc đóng trang web thì Ctrl+L, Ctrl+T… mất tác dụng.
  bool _onKey(KeyEvent e) {
    if (e is KeyUpEvent || !mounted || !(ModalRoute.of(context)?.isCurrent ?? true)) return false;
    for (final b in _shortcuts.entries) {
      if (b.key.accepts(e, HardwareKeyboard.instance)) {
        b.value();
        return true;
      }
    }
    return false;
  }

  Map<ShortcutActivator, VoidCallback> get _shortcuts => {
        const SingleActivator(LogicalKeyboardKey.keyT, control: true, shift: true): s.reopenClosedTab,
        const SingleActivator(LogicalKeyboardKey.keyP, control: true): () => _print(s.current),
        const SingleActivator(LogicalKeyboardKey.keyS, control: true, shift: true): () =>
            _capture(s.current),
        for (var n = 1; n <= 9; n++)
          SingleActivator(LogicalKeyboardKey(0x00000000030 + n), control: true): () => _selectTabNumber(n),
        const SingleActivator(LogicalKeyboardKey.keyT, control: true): () =>
            s.newTab(private: s.privateMode),
        const SingleActivator(LogicalKeyboardKey.keyN, control: true, shift: true): () =>
            s.newTab(private: true),
        const SingleActivator(LogicalKeyboardKey.keyW, control: true): () =>
            s.closeTab(s.current),
        const SingleActivator(LogicalKeyboardKey.keyL, control: true): () =>
            _omniFocus.requestFocus(),
        const SingleActivator(LogicalKeyboardKey.keyF, control: true): _startFind,
        const SingleActivator(LogicalKeyboardKey.keyD, control: true): () =>
            s.toggleBookmark(s.current),
        const SingleActivator(LogicalKeyboardKey.keyH, control: true): () => _openLibrary(1),
        const SingleActivator(LogicalKeyboardKey.keyR, control: true): () => _reload(s.current),
        const SingleActivator(LogicalKeyboardKey.f5): () => _reload(s.current),
        const SingleActivator(LogicalKeyboardKey.tab, control: true): () => _cycleTab(1),
        const SingleActivator(LogicalKeyboardKey.tab, control: true, shift: true): () =>
            _cycleTab(-1),
        const SingleActivator(LogicalKeyboardKey.arrowLeft, alt: true): () =>
            s.current.controller?.goBack(),
        const SingleActivator(LogicalKeyboardKey.arrowRight, alt: true): () =>
            s.current.controller?.goForward(),
        const SingleActivator(LogicalKeyboardKey.escape): () {
          if (_finding) _closeFind(s.current);
        },
      };

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: s,
      builder: (context, _) {
        final tab = s.current;
        final wide = MediaQuery.sizeOf(context).width >= 900;
        return PopScope(
          canPop: false,
          onPopInvokedWithResult: (didPop, _) {
            if (!didPop) _handleBack();
          },
          child: Theme(
            data: tab.incognito ? KiTheme.private() : Theme.of(context),
            child: Builder(builder: (context) {
              final scheme = Theme.of(context).colorScheme;
              return Focus(
                autofocus: true,
                child: Scaffold(
                  body: SafeArea(
                    bottom: false,
                    child: wide ? _desktopLayout(tab, scheme) : _mobileLayout(tab, scheme),
                  ),
                ),
              );
            }),
          ),
        );
      },
    );
  }

  Widget? _errorBanner() {
    final e = kiWebViewError;
    if (e == null) return null;
    return Material(
      color: KiColors.red,
      child: Padding(
        padding: const EdgeInsets.all(8),
        child: Row(children: [
          const Icon(Icons.error_outline, color: Colors.white),
          const SizedBox(width: 8),
          Expanded(child: Text(e, style: const TextStyle(color: Colors.white))),
        ]),
      ),
    );
  }

  Widget _mobileLayout(BrowserTab tab, ColorScheme scheme) {
    final banner = _errorBanner();
    return Column(children: [
      if (banner != null) banner,
      // Thanh địa chỉ ở trên (mặc định) hoặc sát thanh điều hướng dưới (Cài đặt → Giao diện).
      if (!s.addressBarBottom) _mobileTopBar(tab, scheme),
      _updateBar(scheme),
      ReceivedTabsBar(state: s),
      if (_pendingSave?.tabId == tab.id) _saveBar(_pendingSave!, scheme),
      if (_pendingAddr?.tabId == tab.id) _addrBar(_pendingAddr!.fields, scheme),
      if (!s.addressBarBottom && tab.url != null && tab.progress < 1) KiProgressBar(progress: tab.progress),
      if (_finding && tab.url != null) _findBar(tab),
      Expanded(key: const ValueKey('body'), child: _tabStack(tab)),
      if (s.addressBarBottom) ...[
        if (tab.url != null && tab.progress < 1) KiProgressBar(progress: tab.progress),
        Material(color: scheme.surfaceContainer, child: _mobileTopBar(tab, scheme)),
      ],
      _bottomBar(tab, scheme),
    ]);
  }

  Widget _desktopLayout(BrowserTab tab, ColorScheme scheme) {
    if (!s.verticalTabs) return _desktopColumn(tab, scheme);
    return Row(children: [
      _verticalTabs(tab, scheme),
      Expanded(child: _desktopColumn(tab, scheme)),
    ]);
  }

  Widget _desktopColumn(BrowserTab tab, ColorScheme scheme) {
    final banner = _errorBanner();
    return Column(children: [
      if (!s.verticalTabs) _tabStrip(tab, scheme),
      _desktopToolbar(tab, scheme),
      _updateBar(scheme),
      ReceivedTabsBar(state: s),
      if (_pendingSave?.tabId == tab.id) _saveBar(_pendingSave!, scheme),
      if (_pendingAddr?.tabId == tab.id) _addrBar(_pendingAddr!.fields, scheme),
      if (s.showFavoritesBar && s.bookmarks.isNotEmpty && !tab.incognito) _favoritesBar(scheme),
      if (banner != null) banner,
      SizedBox(
        height: 2,
        child: tab.url != null && tab.progress < 1
            ? LinearProgressIndicator(value: tab.progress, color: KiColors.orange, minHeight: 2)
            : null,
      ),
      if (_finding && tab.url != null) _findBar(tab),
      Expanded(
        key: const ValueKey('body'),
        child: Row(children: [
          Expanded(child: _tabStack(tab)),
          if (s.sidebarVisible)
            DesktopSidebar(
              key: _sidebarKey,
              apps: [for (final a in sidebarApps) if (!s.hiddenSidebarApps.contains(a.url)) a],
              onOpenInTab: _openInNewTab,
              onHide: s.toggleSidebar,
            ),
        ]),
      ),
    ]);
  }

  // ---------------------------------------------------- desktop widgets
  Widget _tabStrip(BrowserTab current, ColorScheme scheme) {
    final list = s.activeTabs;
    return Container(
      height: 40,
      color: current.incognito ? const Color(0xFF1E1433) : scheme.surfaceContainerHighest,
      child: Row(children: [
        const SizedBox(width: 4),
        IconButton(
          tooltip: s.privateMode ? 'Về tab thường' : 'Các tab InPrivate',
          iconSize: 18,
          icon: Icon(s.privateMode ? Icons.privacy_tip : Icons.privacy_tip_outlined,
              color: s.privateMode ? KiColors.privatePurple : null),
          onPressed: () => s.switchMode(!s.privateMode),
        ),
        IconButton(
          tooltip: 'Bật tab dọc',
          iconSize: 18,
          icon: const Icon(Icons.vertical_split_outlined),
          onPressed: () => s.setVerticalTabs(true),
        ),
        Expanded(
          child: LayoutBuilder(builder: (context, box) {
            final pinned = list.where((t) => t.pinned).length;
            // Tab trong nhóm đã thu gọn không chiếm chỗ; mỗi nhãn nhóm chiếm ~90px.
            final hidden = list.where((t) => s.groups[t.groupId]?.collapsed ?? false).length;
            final labels = {for (final t in list) if (t.groupId != null) t.groupId}.length;
            final w = ((box.maxWidth - 44 - pinned * 46 - labels * 90) /
                    math.max(1, list.length - pinned - hidden))
                .clamp(60.0, 240.0)
                .toDouble();
            return Row(children: [
              Flexible(
                child: ReorderableListView(
                  scrollDirection: Axis.horizontal,
                  buildDefaultDragHandles: false,
                  shrinkWrap: true,
                  padding: const EdgeInsets.only(top: 6),
                  onReorder: s.moveTab,
                  proxyDecorator: (child, _, __) => Material(elevation: 4, child: child),
                  children: [
                    for (var i = 0; i < list.length; i++)
                      ReorderableDragStartListener(
                        key: ValueKey('chip-${list[i].id}'),
                        index: i,
                        child: _groupedChip(list, i, current, w, scheme),
                      ),
                  ],
                ),
              ),
              IconButton(
                tooltip: 'Tab mới (Ctrl+T)',
                iconSize: 20,
                icon: const Icon(Icons.add),
                onPressed: () => s.newTab(private: s.privateMode),
              ),
            ]);
          }),
        ),
      ]),
    );
  }

  /// Tab trên thanh ngang kèm nhãn nhóm (ở tab đầu của nhóm) và gạch màu nhóm bên dưới.
  Widget _groupedChip(List<BrowserTab> list, int i, BrowserTab current, double w, ColorScheme scheme) {
    final t = list[i];
    final g = s.groups[t.groupId];
    final chip = _tabChip(t, t == current, t.pinned ? 44 : w, scheme);
    if (g == null) return chip;
    final first = i == 0 || list[i - 1].groupId != g.id;
    if (g.collapsed) {
      return first ? TabGroupChip(state: s, group: g) : const SizedBox(width: 0, height: 34);
    }
    final c = Color(g.argb);
    return Row(mainAxisSize: MainAxisSize.min, children: [
      if (first) TabGroupChip(state: s, group: g),
      SizedBox(
        height: 34,
        child: Column(children: [
          Expanded(child: chip),
          Container(width: w + 2, height: 3, color: c),
        ]),
      ),
    ]);
  }

  Widget _tabChip(BrowserTab t, bool selected, double width, ColorScheme scheme) {
    final loading = t.url != null && t.progress < 1;
    return Listener(
      onPointerDown: (e) {
        if (e.buttons == kMiddleMouseButton && !t.pinned) s.closeTab(t);
        if (e.buttons == kSecondaryMouseButton) _tabMenu(t, e.position);
      },
      child: Tooltip(
        message: '${t.title}\n${t.url ?? ''}',
        waitDuration: const Duration(milliseconds: 700),
        child: InkWell(
          onTap: () => s.selectTab(t),
          child: Container(
            width: width,
            margin: const EdgeInsets.only(right: 2),
            padding: EdgeInsets.only(left: t.pinned ? 14 : 10),
            decoration: BoxDecoration(
              color: selected ? scheme.surface : Colors.transparent,
              borderRadius: const BorderRadius.vertical(top: Radius.circular(8)),
            ),
            child: Opacity(
              opacity: t.asleep ? 0.55 : 1,
              child: Row(children: [
              if (loading)
                const SizedBox(
                    width: 14,
                    height: 14,
                    child: CircularProgressIndicator(strokeWidth: 2, color: KiColors.orange))
              else if (t.url == null)
                const Icon(Icons.auto_awesome, size: 16, color: KiColors.orange)
              else
                Image.network(_favicon(t.url!),
                    width: 16,
                    height: 16,
                    errorBuilder: (_, __, ___) => const Icon(Icons.public, size: 16)),
              if (!t.pinned) ...[
                const SizedBox(width: 8),
                Expanded(
                  child: Text(t.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.bodySmall),
                ),
              ],
              if (width > 90 && !t.pinned)
                InkWell(
                  borderRadius: BorderRadius.circular(10),
                  onTap: () => s.closeTab(t),
                  child: const Padding(
                    padding: EdgeInsets.all(4),
                    child: Icon(Icons.close, size: 14),
                  ),
                ),
              const SizedBox(width: 4),
            ]),
            ),
          ),
        ),
      ),
    );
  }

  Widget _desktopToolbar(BrowserTab tab, ColorScheme scheme) {
    final onPage = tab.url != null;
    return Material(
      color: scheme.surface,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        child: Row(children: [
          IconButton(
              tooltip: 'Quay lại (Alt+←)',
              icon: const Icon(Icons.arrow_back),
              onPressed: tab.canGoBack ? () => tab.controller?.goBack() : null),
          IconButton(
              tooltip: 'Tiến (Alt+→)',
              icon: const Icon(Icons.arrow_forward),
              onPressed: tab.canGoForward ? () => tab.controller?.goForward() : null),
          IconButton(
              tooltip: tab.progress < 1 ? 'Dừng' : 'Tải lại (F5)',
              icon: Icon(onPage && tab.progress < 1 ? Icons.close : Icons.refresh),
              onPressed: onPage ? () => _reload(tab) : null),
          IconButton(
              tooltip: 'Trang chủ',
              icon: const Icon(Icons.home_outlined),
              onPressed: () => _goHome(tab)),
          Expanded(child: _omniboxField(tab, scheme, height: 38)),
          if (KiExtensions.supported && _isStoreDetail(tab.url))
            Padding(
              padding: const EdgeInsets.only(left: 6),
              child: FilledButton.tonalIcon(
                icon: const Icon(Icons.extension, size: 18),
                label: const Text('Cài vào Kii'),
                onPressed: () async {
                  _toast('Đang tải tiện ích…');
                  try {
                    final e = await kiExtensions.installFromStore(tab.url!);
                    _toast('Đã cài "${e.name}". Tải lại các trang để tiện ích chạy.');
                  } catch (err) {
                    _toast('$err');
                  }
                },
              ),
            ),
          PopupMenuButton<String>(
            tooltip: 'Dịch trang (Google Dịch)',
            icon: const Icon(Icons.translate),
            onSelected: (to) => _translatePage(tab, to),
            itemBuilder: (_) => const [
              PopupMenuItem(value: 'en', child: Text('Dịch trang sang tiếng Anh')),
              PopupMenuItem(value: 'vi', child: Text('Dịch trang sang tiếng Việt')),
            ],
          ),
          IconButton(
              tooltip: _speaking ? 'Dừng đọc' : 'Đọc to',
              icon: Icon(_speaking ? Icons.stop_circle_outlined : Icons.record_voice_over_outlined),
              onPressed: onPage ? () => _readAloud(tab) : null),
          IconButton(
              tooltip: 'Bộ sưu tập',
              icon: const Icon(Icons.collections_bookmark_outlined),
              onPressed: () => _openLibrary(2)),
          IconButton(
              tooltip: s.sidebarVisible ? 'Ẩn thanh bên' : 'Hiện thanh bên (AI, Dịch, Mail)',
              icon: Icon(s.sidebarVisible ? Icons.view_sidebar : Icons.view_sidebar_outlined,
                  color: s.sidebarVisible ? KiColors.orange : null),
              onPressed: s.toggleSidebar),
          ProfileButton(state: s),
          _desktopMenuButton(tab),
        ]),
      ),
    );
  }

  Widget _favoritesBar(ColorScheme scheme) => Container(
        height: 32,
        color: scheme.surface,
        padding: const EdgeInsets.symmetric(horizontal: 8),
        child: ListView(
          scrollDirection: Axis.horizontal,
          children: [
            for (final b in s.bookmarks.take(30))
              TextButton.icon(
                style: TextButton.styleFrom(
                  foregroundColor: scheme.onSurface,
                  padding: const EdgeInsets.symmetric(horizontal: 8),
                  textStyle: const TextStyle(fontSize: 12),
                ),
                onPressed: () => _open(b.url),
                icon: Image.network(_favicon(b.url),
                    width: 14,
                    height: 14,
                    errorBuilder: (_, __, ___) => const Icon(Icons.public, size: 14)),
                label: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 160),
                  child: Text(b.title.isEmpty ? b.url : b.title,
                      maxLines: 1, overflow: TextOverflow.ellipsis),
                ),
              ),
          ],
        ),
      );

  // ----------------------------------------------------- shared widgets
  Widget _omniboxField(BrowserTab tab, ColorScheme scheme, {double height = 44}) {
    final url = tab.url;
    final secure = url?.startsWith('https://') ?? false;
    final bookmarked = url != null && s.isBookmarked(url);
    return Container(
      height: height,
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(height / 2),
        border: Border.all(
            color: _omniFocus.hasFocus ? KiColors.orange : Colors.transparent, width: 2),
      ),
      child: Row(children: [
        const SizedBox(width: 12),
        Icon(
          tab.incognito
              ? Icons.privacy_tip
              : (url == null ? Icons.search : (secure ? Icons.lock : Icons.info_outline)),
          size: 18,
          color: tab.incognito
              ? KiColors.privatePurple
              : (secure ? Colors.green : scheme.onSurfaceVariant),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: TextField(
            controller: _omnibox,
            focusNode: _omniFocus,
            keyboardType: TextInputType.url,
            textInputAction: TextInputAction.go,
            autocorrect: false,
            maxLines: 1,
            decoration: InputDecoration(
              border: InputBorder.none,
              isDense: true,
              hintText: tab.incognito
                  ? 'Tìm kiếm InPrivate…'
                  : 'Tìm với ${s.searchEngine.label} hoặc nhập địa chỉ',
            ),
            onSubmitted: _open,
          ),
        ),
        if (_omniFocus.hasFocus)
          IconButton(
              iconSize: 18, icon: const Icon(Icons.close), onPressed: _omnibox.clear)
        else if (url != null) ...[
          _keyButton(tab),
          IconButton(
            tooltip: 'Thêm vào Yêu thích (Ctrl+D)',
            iconSize: 20,
            icon: Icon(bookmarked ? Icons.star : Icons.star_border,
                color: bookmarked ? KiColors.gold : null),
            onPressed: () => s.toggleBookmark(tab),
          ),
        ],
      ]),
    );
  }

  Widget _mobileTopBar(BrowserTab tab, ColorScheme scheme) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 6, 4, 6),
      child: Row(children: [
        IconButton(
            tooltip: 'Trang chủ',
            icon: const Icon(Icons.home_outlined),
            onPressed: () => _goHome(tab)),
        Expanded(child: _omniboxField(tab, scheme)),
        IconButton(
          tooltip: tab.progress < 1 ? 'Dừng' : 'Tải lại',
          icon: Icon(tab.url != null && tab.progress < 1 ? Icons.close : Icons.refresh),
          onPressed: tab.url == null ? null : () => _reload(tab),
        ),
      ]),
    );
  }

  Widget _findBar(BrowserTab t) => Material(
        elevation: 2,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 8),
          child: Row(children: [
            const Icon(Icons.search),
            const SizedBox(width: 8),
            Expanded(
              child: TextField(
                controller: _findText,
                autofocus: true,
                decoration: const InputDecoration(
                    hintText: 'Tìm trong trang', border: InputBorder.none),
                onChanged: (v) => _find(t, v),
                onSubmitted: (v) => _find(t, v, next: true),
              ),
            ),
            Text(t.findStatus),
            IconButton(
                tooltip: 'Kết quả trước',
                icon: const Icon(Icons.keyboard_arrow_up),
                onPressed: () => _find(t, _findText.text, backwards: true, next: true)),
            IconButton(
                tooltip: 'Kết quả sau',
                icon: const Icon(Icons.keyboard_arrow_down),
                onPressed: () => _find(t, _findText.text, next: true)),
            IconButton(
              tooltip: 'Đóng (Esc)',
              icon: const Icon(Icons.close),
              onPressed: () => _closeFind(t),
            ),
          ]),
        ),
      );

  Widget _bottomBar(BrowserTab tab, ColorScheme scheme) {
    return Material(
      color: scheme.surfaceContainer,
      child: SafeArea(
        top: false,
        child: SizedBox(
          height: 58,
          child: Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
            IconButton(
                tooltip: 'Quay lại',
                icon: const Icon(Icons.arrow_back),
                onPressed: tab.canGoBack ? () => tab.controller?.goBack() : null),
            IconButton(
                tooltip: 'Tiến',
                icon: const Icon(Icons.arrow_forward),
                onPressed: tab.canGoForward ? () => tab.controller?.goForward() : null),
            _KiOrbButton(onPressed: () => s.newTab(private: tab.incognito)),
            IconButton(
              tooltip: 'Các tab',
              icon: _TabCountIcon(count: s.activeTabs.length, color: scheme.onSurface),
              onPressed: () => Navigator.of(context)
                  .push(MaterialPageRoute(builder: (_) => TabSwitcher(state: s))),
            ),
            IconButton(
                tooltip: 'Menu',
                icon: const Icon(Icons.more_horiz),
                onPressed: () => _openMobileMenu(tab)),
          ]),
        ),
      ),
    );
  }
}

class _MenuItem {
  _MenuItem(this.icon, this.label, this.onTap, [this.shortcut]);
  final IconData icon;
  final String label;
  final VoidCallback? onTap;
  final String? shortcut;
}

/// Nút "+" hình quả cầu năng lượng phát sáng.
class _KiOrbButton extends StatelessWidget {
  const _KiOrbButton({required this.onPressed});
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: 'Tab mới',
      child: GestureDetector(
        onTap: onPressed,
        child: Container(
          width: 46,
          height: 46,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: const RadialGradient(
                colors: [Colors.white, KiColors.gold, KiColors.orange],
                stops: [0.0, 0.35, 1.0]),
            boxShadow: [
              BoxShadow(
                  color: KiColors.orange.withValues(alpha: 0.6),
                  blurRadius: 14,
                  spreadRadius: 1),
            ],
          ),
          child: const Icon(Icons.add, color: Colors.white, size: 28),
        ),
      ),
    );
  }
}

class _TabCountIcon extends StatelessWidget {
  const _TabCountIcon({required this.count, required this.color});
  final int count;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
        width: 24,
        height: 24,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          border: Border.all(color: color, width: 2),
          borderRadius: BorderRadius.circular(6),
        ),
        child: Text(count > 99 ? ':D' : '$count',
            style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: color)),
      );
}
