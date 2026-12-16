import 'dart:convert';
import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'models.dart';

enum SearchEngine {
  google('Google', 'https://www.google.com/search?q='),
  bing('Bing', 'https://www.bing.com/search?q='),
  duckduckgo('DuckDuckGo', 'https://duckduckgo.com/?q='),
  coccoc('Cốc Cốc', 'https://coccoc.com/search?query=');

  const SearchEngine(this.label, this.prefix);
  final String label;
  final String prefix;
}

/// Toàn bộ trạng thái trình duyệt: tab thường, tab InPrivate, dấu trang,
/// lịch sử, Bộ sưu tập và cài đặt.
class BrowserState extends ChangeNotifier {
  final List<BrowserTab> tabs = [];
  final List<BrowserTab> privateTabs = [];
  bool privateMode = false;
  BrowserTab? _currentNormal;
  BrowserTab? _currentPrivate;
  int _nextId = 0;

  final ValueNotifier<ThemeMode> themeMode = ValueNotifier(ThemeMode.system);
  SearchEngine searchEngine = SearchEngine.google;
  bool trackingPrevention = true;

  final List<SavedPage> bookmarks = [];
  final List<SavedPage> history = [];
  final Map<String, List<SavedPage>> collections = {};

  /// Liên kết nhanh trên trang thẻ mới (giống Edge: thêm/xóa được).
  static const defaultQuickLinks = [
    Shortcut('Google', 'https://www.google.com'),
    Shortcut('YouTube', 'https://www.youtube.com'),
    Shortcut('Facebook', 'https://www.facebook.com'),
    Shortcut('Gmail', 'https://mail.google.com'),
    Shortcut('Outlook', 'https://outlook.live.com'),
    Shortcut('Copilot', 'https://copilot.microsoft.com'),
    Shortcut('Claude', 'https://claude.ai'),
    Shortcut('Google Dịch', 'https://translate.google.com/?sl=vi&tl=en'),
    Shortcut('VnExpress', 'https://vnexpress.net'),
    Shortcut('Wikipedia', 'https://vi.wikipedia.org'),
    Shortcut('Shopee', 'https://shopee.vn'),
    Shortcut('Zalo', 'https://chat.zalo.me'),
  ];
  final List<Shortcut> quickLinks = [];

  BackgroundMode backgroundMode = BackgroundMode.bing;
  final List<String> customBackgrounds = [];
  bool sidebarVisible = true;

  SharedPreferences? _prefs;

  // ---------------------------------------------------------------- tabs
  List<BrowserTab> get activeTabs => privateMode ? privateTabs : tabs;
  List<BrowserTab> get allTabs => [...tabs, ...privateTabs];
  BrowserTab get current => privateMode ? _currentPrivate! : _currentNormal!;

  BrowserTab _createTab(bool private, {String? url, int? windowId}) {
    final tab = BrowserTab(
        id: 'tab${_nextId++}', url: url, incognito: private, windowId: windowId);
    // "Tìm trong trang" chỉ có trên Android/iOS. Trên Windows, thư viện WebView ném
    // UnimplementedError khi tạo controller này -> app tắt ngay lúc khởi động.
    if (Platform.isAndroid || Platform.isIOS) {
      try {
        tab.find = FindInteractionController(
          onFindResultReceived: (_, active, total, done) {
            tab.findStatus = total == 0 ? '0/0' : '${active + 1}/$total';
            notifyListeners();
          },
        );
      } catch (_) {
        tab.find = null;
      }
    }
    if (private) {
      privateTabs.add(tab);
      _currentPrivate = tab;
    } else {
      tabs.add(tab);
      _currentNormal = tab;
    }
    return tab;
  }

  BrowserTab newTab({bool private = false, String? url, int? windowId}) {
    final tab = _createTab(private, url: url, windowId: windowId);
    privateMode = private;
    saveTabs();
    notifyListeners();
    return tab;
  }

  void selectTab(BrowserTab t) {
    privateMode = t.incognito;
    if (t.incognito) {
      _currentPrivate = t;
    } else {
      _currentNormal = t;
    }
    notifyListeners();
  }

  void switchMode(bool private) {
    if (private && privateTabs.isEmpty) _createTab(true);
    privateMode = private;
    notifyListeners();
  }

  void closeTab(BrowserTab t) {
    final list = t.incognito ? privateTabs : tabs;
    final i = list.indexOf(t);
    if (i < 0) return;
    list.removeAt(i);
    if (list.isEmpty) {
      if (t.incognito) {
        _currentPrivate = null;
        privateMode = false;
      } else {
        _createTab(false);
      }
    } else {
      final next = list[i.clamp(0, list.length - 1)];
      if (t.incognito && _currentPrivate == t) _currentPrivate = next;
      if (!t.incognito && _currentNormal == t) _currentNormal = next;
    }
    saveTabs();
    notifyListeners();
  }

  void closeAll({required bool private}) {
    if (private) {
      privateTabs.clear();
      _currentPrivate = null;
      privateMode = false;
    } else {
      tabs.clear();
      _createTab(false);
    }
    saveTabs();
    notifyListeners();
  }

  /// Thông báo cho giao diện vẽ lại (tiến trình tải, tiêu đề...).
  void refresh() => notifyListeners();

  // ------------------------------------------------------------- omnibox
  /// Biến chữ người dùng gõ thành URL: địa chỉ web hoặc truy vấn tìm kiếm.
  String resolveInput(String raw) {
    final input = raw.trim();
    if (input.isEmpty) return 'about:blank';
    if (RegExp(r'^(https?|ftp|file)://', caseSensitive: false).hasMatch(input) ||
        input.startsWith('about:')) {
      return input;
    }
    final noSpace = !input.contains(' ');
    if (noSpace && input.startsWith('localhost')) return 'http://$input';
    if (noSpace && RegExp(r'^[^\s/]+\.[a-zA-Z]{2,}(:\d+)?(/.*)?$').hasMatch(input)) {
      return 'https://$input';
    }
    return searchEngine.prefix + Uri.encodeQueryComponent(input);
  }

  // ------------------------------------------------- bookmarks & history
  bool isBookmarked(String url) => bookmarks.any((b) => b.url == url);

  void toggleBookmark(BrowserTab t) {
    final url = t.url;
    if (url == null) return;
    if (isBookmarked(url)) {
      bookmarks.removeWhere((b) => b.url == url);
    } else {
      bookmarks.insert(0, SavedPage(title: t.title, url: url));
    }
    _saveList('bookmarks', bookmarks);
    notifyListeners();
  }

  void removeBookmark(SavedPage p) {
    bookmarks.remove(p);
    _saveList('bookmarks', bookmarks);
    notifyListeners();
  }

  void addHistory(BrowserTab t, String url, String title) {
    if (t.incognito || !url.startsWith('http')) return; // InPrivate: không lưu
    if (history.isNotEmpty && history.first.url == url) history.removeAt(0);
    history.insert(0, SavedPage(title: title, url: url));
    if (history.length > 1000) history.removeRange(1000, history.length);
    _saveList('history', history);
  }

  void removeHistory(SavedPage p) {
    history.remove(p);
    _saveList('history', history);
    notifyListeners();
  }

  // ---------------------------------------------------- Collections (Edge)
  void addToCollection(String name, BrowserTab t) {
    final url = t.url;
    if (url == null || name.trim().isEmpty) return;
    final list = collections.putIfAbsent(name.trim(), () => []);
    if (!list.any((p) => p.url == url)) list.insert(0, SavedPage(title: t.title, url: url));
    _saveCollections();
    notifyListeners();
  }

  void removeFromCollection(String name, SavedPage p) {
    collections[name]?.remove(p);
    _saveCollections();
    notifyListeners();
  }

  void deleteCollection(String name) {
    collections.remove(name);
    _saveCollections();
    notifyListeners();
  }

  // ------------------------------------------------------------ settings
  void setSearchEngine(SearchEngine e) {
    searchEngine = e;
    _prefs?.setString('engine', e.name);
    notifyListeners();
  }

  void setThemeMode(ThemeMode m) {
    themeMode.value = m;
    _prefs?.setString('theme', m.name);
  }

  void setTrackingPrevention(bool v) {
    trackingPrevention = v;
    _prefs?.setBool('tracking', v);
    notifyListeners();
  }

  // ------------------------------------------------- trang thẻ mới & thanh bên
  void addQuickLink(String name, String url) {
    final u = resolveInput(url);
    quickLinks.add(Shortcut(name.trim().isEmpty ? (Uri.tryParse(u)?.host ?? u) : name.trim(), u));
    _saveQuickLinks();
    notifyListeners();
  }

  void removeQuickLink(Shortcut sc) {
    quickLinks.remove(sc);
    _saveQuickLinks();
    notifyListeners();
  }

  void resetQuickLinks() {
    quickLinks
      ..clear()
      ..addAll(defaultQuickLinks);
    _saveQuickLinks();
    notifyListeners();
  }

  void _saveQuickLinks() =>
      _prefs?.setString('quicklinks', jsonEncode([for (final q in quickLinks) q.toJson()]));

  void setBackgroundMode(BackgroundMode m) {
    backgroundMode = m;
    _prefs?.setString('bgmode', m.name);
    notifyListeners();
  }

  void addCustomBackground(String source) {
    final v = source.trim().replaceAll('"', '');
    if (v.isEmpty || customBackgrounds.contains(v)) return;
    customBackgrounds.add(v);
    _prefs?.setStringList('bgcustom', customBackgrounds);
    notifyListeners();
  }

  void removeCustomBackground(String source) {
    customBackgrounds.remove(source);
    _prefs?.setStringList('bgcustom', customBackgrounds);
    notifyListeners();
  }

  void toggleSidebar() {
    sidebarVisible = !sidebarVisible;
    _prefs?.setBool('sidebar', sidebarVisible);
    notifyListeners();
  }

  Future<void> clearBrowsingData() async {
    history.clear();
    _saveList('history', history);
    try {
      await CookieManager.instance().deleteAllCookies();
      await WebStorageManager.instance().deleteAllData();
      await InAppWebViewController.clearAllCache();
    } catch (_) {/* nền tảng không hỗ trợ một phần – bỏ qua */}
    notifyListeners();
  }

  // --------------------------------------------------------- persistence
  Future<void> load() async {
    final p = await SharedPreferences.getInstance();
    _prefs = p;
    searchEngine = SearchEngine.values.firstWhere(
        (e) => e.name == p.getString('engine'),
        orElse: () => SearchEngine.google);
    themeMode.value = ThemeMode.values.firstWhere(
        (e) => e.name == p.getString('theme'),
        orElse: () => ThemeMode.system);
    trackingPrevention = p.getBool('tracking') ?? true;
    sidebarVisible = p.getBool('sidebar') ?? true;
    backgroundMode = BackgroundMode.values.firstWhere(
        (e) => e.name == p.getString('bgmode'),
        orElse: () => BackgroundMode.bing);
    customBackgrounds.addAll(p.getStringList('bgcustom') ?? const <String>[]);
    final ql = p.getString('quicklinks');
    if (ql != null) {
      try {
        quickLinks.addAll((jsonDecode(ql) as List)
            .map((e) => Shortcut.fromJson(e as Map<String, dynamic>)));
      } catch (_) {}
    } else {
      quickLinks.addAll(defaultQuickLinks);
    }
    bookmarks.addAll(_decodeList(p.getString('bookmarks')));
    history.addAll(_decodeList(p.getString('history')));
    final col = p.getString('collections');
    if (col != null) {
      try {
        (jsonDecode(col) as Map<String, dynamic>).forEach((k, v) {
          collections[k] = (v as List)
              .map((e) => SavedPage.fromJson(e as Map<String, dynamic>))
              .toList();
        });
      } catch (_) {}
    }
    // Khôi phục các tab thường như Chrome/Edge.
    for (final u in p.getStringList('tabs') ?? const <String>[]) {
      _createTab(false, url: u.isEmpty ? null : u);
    }
    if (tabs.isEmpty) _createTab(false);
  }

  /// Bảo đảm luôn có ít nhất một tab (dùng khi đọc dữ liệu đã lưu bị lỗi).
  void ensureTab() {
    if (tabs.isEmpty) _createTab(false);
  }

  void saveTabs() => _prefs?.setStringList('tabs', [for (final t in tabs) t.url ?? '']);

  List<SavedPage> _decodeList(String? raw) {
    if (raw == null) return [];
    try {
      return (jsonDecode(raw) as List)
          .map((e) => SavedPage.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }

  void _saveList(String key, List<SavedPage> list) =>
      _prefs?.setString(key, jsonEncode([for (final p in list) p.toJson()]));

  void _saveCollections() => _prefs?.setString(
      'collections',
      jsonEncode({
        for (final e in collections.entries) e.key: [for (final p in e.value) p.toJson()]
      }));
}
