import 'dart:convert';
import 'dart:io' show Platform;
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:url_launcher/url_launcher.dart';

import '../adblock.dart';
import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/ki_progress_bar.dart';
import 'library_screen.dart';
import 'new_tab_page.dart';
import 'reader_screen.dart';
import 'settings_screen.dart';
import 'tab_switcher.dart';

const _desktopUA =
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';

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

  @override
  void initState() {
    super.initState();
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
    _syncOmnibox();
  }

  @override
  void dispose() {
    s.removeListener(_onStateChanged);
    _omnibox.dispose();
    _omniFocus.dispose();
    _findText.dispose();
    _tts.stop();
    super.dispose();
  }

  void _onStateChanged() {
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

  void _goHome(BrowserTab t) {
    t
      ..url = null
      ..controller = null
      ..title = 'Tab mới'
      ..progress = 1
      ..canGoBack = false
      ..canGoForward = false
      ..thumbnail = null;
    _finding = false;
    s.saveTabs();
    s.refresh();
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

  /// Gọi API có thể chưa hỗ trợ trên một số nền tảng (vd Windows) mà không làm crash app.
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

  void _openMenu(BrowserTab t) {
    final onPage = t.url != null;
    final items = <_MenuItem>[
      _MenuItem(Icons.add_box_outlined, 'Tab mới', () => s.newTab()),
      _MenuItem(Icons.privacy_tip_outlined, 'Tab InPrivate', () => s.newTab(private: true)),
      _MenuItem(
          onPage && s.isBookmarked(t.url!) ? Icons.star : Icons.star_border,
          'Dấu trang',
          onPage ? () => s.toggleBookmark(t) : null),
      _MenuItem(Icons.bookmarks_outlined, 'Yêu thích', () => _openLibrary(0)),
      _MenuItem(Icons.history, 'Lịch sử', () => _openLibrary(1)),
      _MenuItem(Icons.collections_bookmark_outlined, 'Bộ sưu tập', () => _openLibrary(2)),
      _MenuItem(Icons.library_add_outlined, 'Thêm vào\nbộ sưu tập',
          onPage ? () => _addToCollection(t) : null),
      _MenuItem(Icons.find_in_page_outlined, 'Tìm trong trang',
          onPage && t.find != null ? () => setState(() => _finding = true) : null),
      _MenuItem(_speaking ? Icons.stop_circle_outlined : Icons.record_voice_over_outlined,
          _speaking ? 'Dừng đọc' : 'Đọc to', onPage ? () => _readAloud(t) : null),
      _MenuItem(Icons.chrome_reader_mode_outlined, 'Trình đọc',
          onPage ? () => _openReader(t) : null),
      _MenuItem(t.desktopMode ? Icons.phone_android : Icons.desktop_windows_outlined,
          t.desktopMode ? 'Trang di động' : 'Trang máy tính',
          onPage ? () => _toggleDesktop(t) : null),
      _MenuItem(Icons.link, 'Sao chép\nliên kết', onPage
          ? () {
              Clipboard.setData(ClipboardData(text: t.url!));
              _toast('Đã sao chép liên kết');
            }
          : null),
      _MenuItem(Icons.settings_outlined, 'Cài đặt', () {
        Navigator.of(context).push(
            MaterialPageRoute(builder: (_) => SettingsScreen(state: s)));
      }),
    ];
    showModalBottomSheet(
      context: context,
      showDragHandle: true,
      builder: (ctx) => SafeArea(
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
    );
  }

  // --------------------------------------------------------------- webview
  InAppWebViewSettings _settingsFor(BrowserTab t) => InAppWebViewSettings(
        incognito: t.incognito,
        cacheEnabled: !t.incognito,
        javaScriptEnabled: true,
        useShouldOverrideUrlLoading: true,
        useOnDownloadStart: true,
        mediaPlaybackRequiresUserGesture: true,
        allowsInlineMediaPlayback: true,
        allowsBackForwardNavigationGestures: true,
        isFraudulentWebsiteWarningEnabled: true,
        safeBrowsingEnabled: true,
        supportZoom: true,
        builtInZoomControls: true,
        displayZoomControls: false,
        useWideViewPort: true,
        loadWithOverviewMode: t.desktopMode,
        preferredContentMode: t.desktopMode
            ? UserPreferredContentMode.DESKTOP
            : UserPreferredContentMode.RECOMMENDED,
        userAgent: t.desktopMode ? _desktopUA : '',
        // Content blocker chỉ có trên Android/iOS (WebView2 trên Windows bỏ qua).
        contentBlockers: s.trackingPrevention && (Platform.isAndroid || Platform.isIOS)
            ? AdBlock.rules
            : <ContentBlocker>[],
      );

  Widget _tabBody(BrowserTab t) {
    if (t.url == null) {
      return NewTabPage(state: s, incognito: t.incognito, onOpen: _open);
    }
    return InAppWebView(
      initialUrlRequest: URLRequest(url: WebUri(t.url!)),
      initialSettings: _settingsFor(t),
      findInteractionController: t.find,
      onWebViewCreated: (c) => t.controller = c,
      onLoadStart: (c, url) {
        if (url != null) t.url = url.toString();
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
        t.canGoBack = await c.canGoBack();
        t.canGoForward = await c.canGoForward();
        final title = await c.getTitle();
        if (title != null && title.isNotEmpty) t.title = title;
        if (url != null) s.addHistory(t, url.toString(), t.title);
        try {
          t.thumbnail = await c.takeScreenshot(
              screenshotConfiguration: ScreenshotConfiguration(
                  compressFormat: CompressFormat.JPEG, quality: 30));
        } catch (_) {}
        s.saveTabs();
        s.refresh();
      },
      onReceivedError: (c, request, error) {
        if (request.isForMainFrame ?? true) {
          t.progress = 1;
          s.refresh();
        }
      },
      shouldOverrideUrlLoading: (c, action) async {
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
      },
      onDownloadStartRequest: (c, req) async {
        _toast('Đang tải xuống: ${req.suggestedFilename ?? req.url.toString()}');
        try {
          await launchUrl(req.url, mode: LaunchMode.externalApplication);
        } catch (_) {}
      },
    );
  }

  // -------------------------------------------------------------------- UI
  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: s,
      builder: (context, _) {
        final tab = s.current;
        final all = s.allTabs;
        return PopScope(
          canPop: false,
          onPopInvokedWithResult: (didPop, _) {
            if (!didPop) _handleBack();
          },
          child: Theme(
            data: tab.incognito ? KiTheme.private() : Theme.of(context),
            child: Builder(builder: (context) {
              final scheme = Theme.of(context).colorScheme;
              return Scaffold(
                body: SafeArea(
                  bottom: false,
                  child: Column(children: [
                    _topBar(tab, scheme),
                    if (tab.url != null && tab.progress < 1)
                      KiProgressBar(progress: tab.progress),
                    if (_finding && tab.url != null) _findBar(tab),
                    Expanded(
                      child: IndexedStack(
                        index: math.max(0, all.indexOf(tab)),
                        children: [
                          for (final t in all)
                            KeyedSubtree(key: ValueKey(t.id), child: _tabBody(t)),
                        ],
                      ),
                    ),
                    _bottomBar(tab, scheme),
                  ]),
                ),
              );
            }),
          ),
        );
      },
    );
  }

  Widget _topBar(BrowserTab tab, ColorScheme scheme) {
    final url = tab.url;
    final secure = url?.startsWith('https://') ?? false;
    final bookmarked = url != null && s.isBookmarked(url);
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 6, 4, 6),
      child: Row(children: [
        IconButton(
            tooltip: 'Trang chủ',
            icon: const Icon(Icons.home_outlined),
            onPressed: () => _goHome(tab)),
        Expanded(
          child: Container(
            height: 44,
            decoration: BoxDecoration(
              color: scheme.surfaceContainerHighest,
              borderRadius: BorderRadius.circular(22),
              border: Border.all(
                  color: _omniFocus.hasFocus ? KiColors.orange : Colors.transparent,
                  width: 2),
            ),
            child: Row(children: [
              const SizedBox(width: 12),
              Icon(
                tab.incognito
                    ? Icons.privacy_tip
                    : (url == null
                        ? Icons.search
                        : (secure ? Icons.lock : Icons.info_outline)),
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
                IconButton(icon: const Icon(Icons.close), onPressed: _omnibox.clear)
              else if (url != null)
                IconButton(
                  tooltip: 'Thêm vào Yêu thích',
                  icon: Icon(bookmarked ? Icons.star : Icons.star_border,
                      color: bookmarked ? KiColors.gold : null),
                  onPressed: () => s.toggleBookmark(tab),
                ),
            ]),
          ),
        ),
        IconButton(
          tooltip: tab.progress < 1 ? 'Dừng' : 'Tải lại',
          icon: Icon(tab.progress < 1 ? Icons.close : Icons.refresh),
          onPressed: url == null
              ? null
              : () {
                  if (tab.progress < 1) {
                    tab.controller?.stopLoading();
                  } else {
                    tab.controller?.reload();
                  }
                },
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
                onChanged: (v) {
                  if (v.isEmpty) {
                    _safe(() => t.find?.clearMatches());
                    t.findStatus = '';
                    s.refresh();
                  } else {
                    _safe(() => t.find?.findAll(find: v));
                  }
                },
              ),
            ),
            Text(t.findStatus),
            IconButton(
                icon: const Icon(Icons.keyboard_arrow_up),
                onPressed: () => _safe(() => t.find?.findNext(forward: false))),
            IconButton(
                icon: const Icon(Icons.keyboard_arrow_down),
                onPressed: () => _safe(() => t.find?.findNext(forward: true))),
            IconButton(
              icon: const Icon(Icons.close),
              onPressed: () {
                _safe(() => t.find?.clearMatches());
                t.findStatus = '';
                _findText.clear();
                setState(() => _finding = false);
              },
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
                onPressed: () => _openMenu(tab)),
          ]),
        ),
      ),
    );
  }
}

class _MenuItem {
  _MenuItem(this.icon, this.label, this.onTap);
  final IconData icon;
  final String label;
  final VoidCallback? onTap;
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
