import 'dart:convert';
import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'adblock.dart';
import 'autofill/address_book.dart';
import 'platform/webview_env.dart' show kiWebViewEnvironment;
import 'importers/browser_import.dart';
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
  bool showFavoritesBar = true;

  /// Bảng tin trên trang thẻ mới (giống Chrome / Edge).
  bool showNews = true;

  /// Tab ngủ: số phút không dùng trước khi tab ngủ (0 = tắt).
  int sleepMinutes = 30;
  static const sleepChoices = [0, 5, 15, 30, 60, 120];

  /// Tab dọc (cột bên trái) và trạng thái thu gọn của cột.
  bool verticalTabs = false;

  /// Nút "Dịch / Hỏi AI" khi bôi đen chữ, Alt+bấm ảnh để dịch ảnh (giống Cốc Cốc).
  bool selectionTools = true;
  bool verticalTabsCollapsed = false;

  /// Điện thoại: đặt thanh địa chỉ ở cạnh dưới để dùng một tay (giống Cốc Cốc / Chrome Android).
  /// Chỉ lưu trên máy này (không đồng bộ).
  bool addressBarBottom = false;
  void setAddressBarBottom(bool v) {
    addressBarBottom = v;
    _prefs?.setBool('addr_bottom', v);
    notifyListeners();
  }

  /// Ứng dụng thanh bên bị ẩn (theo địa chỉ).
  final Set<String> hiddenSidebarApps = {};

  /// Đồng bộ cả lịch sử (tắt mặc định, giống tùy chọn của Edge).
  bool syncHistory = false;

  /// Gọi khi dữ liệu cần đồng bộ thay đổi (SyncService gắn vào).
  VoidCallback? onSyncableChange;
  bool _applying = false;
  void _dirty() {
    if (!_applying) onSyncableChange?.call();
  }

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
    // Rời tab cũ: ghi lại lúc dùng cuối cùng (để tính thời gian ngủ).
    (privateMode ? _currentPrivate : _currentNormal)?.lastActive = DateTime.now();
    t.lastActive = DateTime.now();
    t.asleep = false;
    final g = groups[t.groupId];
    if (g != null && g.collapsed) {
      g.collapsed = false;
      _saveGroups();
    }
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

  /// Tab vừa đóng (để "Mở lại tab đã đóng", Ctrl+Shift+T). InPrivate không lưu.
  final List<({String url, String title})> closedTabs = [];

  void _rememberClosed(BrowserTab t) {
    final u = t.url;
    if (t.incognito || u == null || !u.startsWith('http')) return;
    closedTabs.add((url: u, title: t.title));
    if (closedTabs.length > 25) closedTabs.removeAt(0);
  }

  void reopenClosedTab() {
    if (closedTabs.isEmpty) return;
    final c = closedTabs.removeLast();
    newTab(url: c.url);
  }

  void duplicateTab(BrowserTab t) {
    final u = t.url;
    final list = t.incognito ? privateTabs : tabs;
    final nt = newTab(private: t.incognito, url: u);
    // đặt ngay sau tab gốc như Edge
    list.remove(nt);
    list.insert(list.indexOf(t) + 1, nt);
    nt.groupId = t.groupId; // bản sao ở cùng nhóm, nhóm vẫn liền nhau
    saveTabs();
    notifyListeners();
  }

  void setPinned(BrowserTab t, bool pinned) {
    final list = t.incognito ? privateTabs : tabs;
    t.pinned = pinned;
    if (pinned) t.groupId = null;
    list.remove(t);
    final firstUnpinned = list.indexWhere((x) => !x.pinned);
    // ghim: đặt cuối nhóm ghim; bỏ ghim: đặt đầu nhóm thường
    list.insert(firstUnpinned < 0 ? list.length : firstUnpinned, t);
    saveTabs();
    notifyListeners();
  }

  /// Kéo thả sắp xếp tab (không cho tab thường chen vào nhóm ghim và ngược lại).
  void moveTab(int from, int to) {
    final list = activeTabs;
    if (from < 0 || from >= list.length) return;
    final t = list.removeAt(from);
    var dest = to > from ? to - 1 : to;
    final pinnedCount = list.where((x) => x.pinned).length;
    dest = t.pinned ? dest.clamp(0, pinnedCount) : dest.clamp(pinnedCount, list.length);
    list.insert(dest, t);
    // Nhóm tab: thả vào giữa hai tab cùng nhóm -> vào nhóm đó; thả ra ngoài nhóm -> rời nhóm.
    if (!t.pinned) {
      final left = dest > 0 ? list[dest - 1].groupId : null;
      final right = dest + 1 < list.length ? list[dest + 1].groupId : null;
      if (left != null && left == right) {
        t.groupId = left;
      } else if (t.groupId != left && t.groupId != right) {
        t.groupId = null;
      }
    }
    saveTabs();
    notifyListeners();
  }

  // ----------------------------------------------------------- nhóm tab
  final Map<String, TabGroup> groups = {};
  int _nextGroup = 1;

  List<BrowserTab> groupTabs(String id) => [for (final t in allTabs) if (t.groupId == id) t];

  /// Tạo nhóm mới chứa [t] (giống "Thêm tab vào nhóm mới" của Chrome).
  TabGroup newGroup(BrowserTab t, {String name = ''}) {
    var id = 'g${_nextGroup++}';
    while (groups.containsKey(id)) {
      id = 'g${_nextGroup++}';
    }
    final g = TabGroup(id: id, name: name, color: (groups.length + 1) % TabGroup.colors.length);
    groups[id] = g;
    addToGroup(t, id);
    return g;
  }

  /// Đưa [t] vào nhóm [id]: tab được chuyển ra ngay sau tab cuối của nhóm.
  void addToGroup(BrowserTab t, String id) {
    if (!groups.containsKey(id)) return;
    final list = t.incognito ? privateTabs : tabs;
    t.pinned = false;
    t.groupId = null;
    final old = list.indexOf(t);
    list.remove(t);
    final last = list.lastIndexWhere((x) => x.groupId == id);
    final pinnedCount = list.where((x) => x.pinned).length;
    // Nhóm đã có tab -> đặt cuối nhóm; nhóm mới -> giữ chỗ cũ (sau các tab ghim).
    var at = last >= 0 ? last + 1 : (old < 0 ? list.length : old);
    // Không chen vào giữa một nhóm khác.
    if (last < 0 && at > 0 && at < list.length) {
      final g = list[at - 1].groupId;
      if (g != null && g == list[at].groupId) at = list.lastIndexWhere((x) => x.groupId == g) + 1;
    }
    list.insert(at.clamp(pinnedCount, list.length), t);
    t.groupId = id;
    saveTabs();
    notifyListeners();
  }

  void removeFromGroup(BrowserTab t) {
    final id = t.groupId;
    if (id == null) return;
    final list = t.incognito ? privateTabs : tabs;
    t.groupId = null;
    // đặt ngay sau nhóm để các tab trong nhóm vẫn liền nhau
    list.remove(t);
    final last = list.lastIndexWhere((x) => x.groupId == id);
    list.insert(last >= 0 ? last + 1 : list.length, t);
    saveTabs();
    notifyListeners();
  }

  void updateGroup(TabGroup g, {String? name, int? color, bool? collapsed}) {
    if (name != null) g.name = name.trim();
    if (color != null) g.color = color;
    if (collapsed != null) {
      g.collapsed = collapsed;
      // Thu gọn nhóm chứa tab đang xem -> chuyển sang tab gần nhất ngoài nhóm (giống Chrome).
      final cur = privateMode ? _currentPrivate : _currentNormal;
      if (collapsed && cur?.groupId == g.id) {
        final list = activeTabs;
        final i = list.indexOf(cur!);
        BrowserTab? other;
        for (var d = 1; d < list.length && other == null; d++) {
          for (final k in [i + d, i - d]) {
            if (k >= 0 && k < list.length && list[k].groupId != g.id) {
              other = list[k];
              break;
            }
          }
        }
        if (other != null) {
          if (other.incognito) {
            _currentPrivate = other;
          } else {
            _currentNormal = other;
          }
          other.asleep = false;
        } else {
          g.collapsed = false; // không còn tab nào khác để xem
        }
      }
    }
    _saveGroups();
    notifyListeners();
  }

  /// Tách nhóm: giữ các tab, bỏ nhóm.
  void ungroup(TabGroup g) {
    for (final t in allTabs) {
      if (t.groupId == g.id) t.groupId = null;
    }
    groups.remove(g.id);
    saveTabs();
    notifyListeners();
  }

  /// Đóng mọi tab trong nhóm.
  void closeGroup(TabGroup g) {
    for (final t in groupTabs(g.id)) {
      closeTab(t);
    }
    groups.remove(g.id);
    saveTabs();
    notifyListeners();
  }

  /// Tab mới trong nhóm (đặt cuối nhóm).
  BrowserTab newTabInGroup(TabGroup g) {
    final members = groupTabs(g.id);
    final nt = newTab(private: members.isNotEmpty && members.first.incognito);
    g.collapsed = false;
    addToGroup(nt, g.id);
    return nt;
  }

  void _saveGroups() {
    // Xóa nhóm không còn tab nào.
    final used = {for (final t in allTabs) t.groupId};
    groups.removeWhere((k, _) => !used.contains(k));
    final normalIdx = <String, String>{
      for (var i = 0; i < tabs.length; i++)
        if (tabs[i].groupId != null) '$i': tabs[i].groupId!,
    };
    final normalGroups = normalIdx.values.toSet();
    _prefs?.setString(
        'tab_groups',
        jsonEncode({
          'g': {for (final e in groups.entries) if (normalGroups.contains(e.key)) e.key: e.value.toJson()},
          'i': normalIdx,
        }));
  }

  void _loadGroups(SharedPreferences p) {
    try {
      final j = jsonDecode(p.getString('tab_groups') ?? '{}') as Map<String, dynamic>;
      (j['g'] as Map<String, dynamic>? ?? const {}).forEach((k, v) {
        groups[k] = TabGroup.fromJson(k, v as Map<String, dynamic>);
        final n = int.tryParse(k.substring(1)) ?? 0;
        if (n >= _nextGroup) _nextGroup = n + 1;
      });
      (j['i'] as Map<String, dynamic>? ?? const {}).forEach((k, v) {
        final i = int.tryParse(k) ?? -1;
        if (i >= 0 && i < tabs.length && !tabs[i].pinned && groups.containsKey(v)) tabs[i].groupId = '$v';
      });
    } catch (_) {
      groups.clear();
    }
    // Tab đang xem không được nằm trong nhóm đã thu gọn.
    final g = groups[_currentNormal?.groupId];
    if (g != null) g.collapsed = false;
    _saveGroups();
  }

  void closeOtherTabs(BrowserTab keep) {
    final list = keep.incognito ? privateTabs : tabs;
    for (final t in [...list]) {
      if (t != keep && !t.pinned) {
        _rememberClosed(t);
        list.remove(t);
      }
    }
    selectTab(keep);
    saveTabs();
    notifyListeners();
  }

  void closeTabsToRight(BrowserTab from) {
    final list = from.incognito ? privateTabs : tabs;
    final i = list.indexOf(from);
    if (i < 0) return;
    for (final t in list.sublist(i + 1)) {
      if (!t.pinned) {
        _rememberClosed(t);
        list.remove(t);
      }
    }
    if (!list.contains(current)) selectTab(from);
    saveTabs();
    notifyListeners();
  }

  void closeTab(BrowserTab t) {
    final list = t.incognito ? privateTabs : tabs;
    final i = list.indexOf(t);
    if (i < 0) return;
    _rememberClosed(t);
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
    _dirty();
    notifyListeners();
  }

  void removeBookmark(SavedPage p) {
    bookmarks.remove(p);
    _saveList('bookmarks', bookmarks);
    _dirty();
    notifyListeners();
  }

  void addHistory(BrowserTab t, String url, String title) {
    if (t.incognito || !url.startsWith('http')) return; // InPrivate: không lưu
    if (history.isNotEmpty && history.first.url == url) history.removeAt(0);
    history.insert(0, SavedPage(title: title, url: url));
    if (history.length > maxHistory) history.removeRange(maxHistory, history.length);
    _saveList('history', history);
    if (syncHistory) _dirty();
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
    _dirty();
    notifyListeners();
  }

  void setThemeMode(ThemeMode m) {
    themeMode.value = m;
    _prefs?.setString('theme', m.name);
    _dirty();
  }

  void setTrackingPrevention(bool v) {
    trackingPrevention = v;
    AdBlock.applyWindows(kiWebViewEnvironment, v);
    _prefs?.setBool('tracking', v);
    _dirty();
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

  void _saveQuickLinks() {
    _dirty();
    _prefs?.setString('quicklinks', jsonEncode([for (final q in quickLinks) q.toJson()]));
  }

  void setBackgroundMode(BackgroundMode m) {
    backgroundMode = m;
    _prefs?.setString('bgmode', m.name);
    _dirty();
    notifyListeners();
  }

  void addCustomBackground(String source) {
    final v = source.trim().replaceAll('"', '');
    if (v.isEmpty || customBackgrounds.contains(v)) return;
    customBackgrounds.add(v);
    _prefs?.setStringList('bgcustom', customBackgrounds);
    _dirty();
    notifyListeners();
  }

  void removeCustomBackground(String source) {
    customBackgrounds.remove(source);
    _prefs?.setStringList('bgcustom', customBackgrounds);
    _dirty();
    notifyListeners();
  }

  void toggleSidebar() {
    sidebarVisible = !sidebarVisible;
    _prefs?.setBool('sidebar', sidebarVisible);
    _dirty();
    notifyListeners();
  }

  void setSleepMinutes(int v) {
    sleepMinutes = v;
    _prefs?.setInt('sleep_min', v);
    _dirty();
    notifyListeners();
  }

  void setSelectionTools(bool v) {
    selectionTools = v;
    _prefs?.setBool('seltools', v);
    _dirty();
    notifyListeners();
  }

  void setVerticalTabs(bool v) {
    verticalTabs = v;
    _prefs?.setBool('vtabs', v);
    _dirty();
    notifyListeners();
  }

  void toggleVerticalTabsCollapsed() {
    verticalTabsCollapsed = !verticalTabsCollapsed;
    _prefs?.setBool('vtabs_small', verticalTabsCollapsed);
    notifyListeners();
  }

  /// Cho tab ngủ ngay (menu chuột phải) – không áp dụng cho tab đang xem.
  void sleepTab(BrowserTab t) {
    if (t == current || t.url == null) return;
    t
      ..asleep = true
      ..controller = null
      ..progress = 1;
    notifyListeners();
  }

  /// Cho các tab lâu không dùng đi ngủ. [keep]: tab đang hiện (vd hai nửa chia đôi).
  /// Trả về số tab vừa ngủ.
  int sleepIdleTabs({Set<String> keep = const {}}) {
    if (sleepMinutes <= 0) return 0;
    final limit = DateTime.now().subtract(Duration(minutes: sleepMinutes));
    var n = 0;
    for (final t in allTabs) {
      if (t.asleep || t.url == null || t == current || keep.contains(t.id)) continue;
      if (t.lastActive.isBefore(limit)) {
        t
          ..asleep = true
          ..controller = null
          ..progress = 1;
        n++;
      }
    }
    if (n > 0) notifyListeners();
    return n;
  }

  /// Dữ liệu ngoài BrowserState (vd sổ địa chỉ) thay đổi -> cần đồng bộ.
  void markSyncDirty() => _dirty();

  void setShowNews(bool v) {
    showNews = v;
    _prefs?.setBool('news', v);
    _dirty();
    notifyListeners();
  }

  void setShowFavoritesBar(bool v) {
    showFavoritesBar = v;
    _prefs?.setBool('favbar', v);
    _dirty();
    notifyListeners();
  }

  void setSidebarAppVisible(String url, bool visible) {
    if (visible) {
      hiddenSidebarApps.remove(url);
    } else {
      hiddenSidebarApps.add(url);
    }
    _prefs?.setStringList('sidebar_hidden', hiddenSidebarApps.toList());
    _dirty();
    notifyListeners();
  }

  void setSyncHistory(bool v) {
    syncHistory = v;
    _prefs?.setBool('sync_history', v);
    _dirty();
    notifyListeners();
  }

  // ------------------------------------------- nhập từ trình duyệt khác
  /// Nhập dấu trang: mục ở gốc -> Yêu thích (thanh Yêu thích), mục trong thư mục ->
  /// Bộ sưu tập cùng tên thư mục. Bỏ qua địa chỉ đã có. Trả về (Yêu thích, mục trong
  /// Bộ sưu tập, số Bộ sưu tập).
  ({int favorites, int inCollections, int collections}) importBookmarks(
      List<ImportedBookmark> items) {
    var fav = 0, inCol = 0;
    final touched = <String>{};
    for (final b in items) {
      final u = Uri.tryParse(b.url);
      if (u == null || (u.scheme != 'http' && u.scheme != 'https')) continue;
      final page = SavedPage(title: b.title.trim().isEmpty ? b.url : b.title.trim(), url: b.url, time: b.added);
      if (b.folders.isEmpty) {
        if (!bookmarks.any((x) => x.url == b.url)) {
          bookmarks.add(page);
          fav++;
        }
      } else {
        var name = b.folders.where((f) => f.trim().isNotEmpty).join(' / ');
        if (name.isEmpty) name = 'Đã nhập';
        if (name.length > 80) name = name.substring(0, 80);
        final list = collections.putIfAbsent(name, () => []);
        if (!list.any((x) => x.url == b.url)) {
          list.add(page);
          inCol++;
          touched.add(name);
        }
      }
    }
    collections.removeWhere((_, v) => v.isEmpty);
    _saveList('bookmarks', bookmarks);
    _saveCollections();
    _dirty();
    notifyListeners();
    return (favorites: fav, inCollections: inCol, collections: touched.length);
  }

  static const maxHistory = 3000;

  // ------------------------------------------- tab từ thiết bị khác
  /// Tab đang mở của các thiết bị khác cùng tài khoản: id -> {n: tên, t: thời gian, tabs}.
  final Map<String, Map<String, dynamic>> remoteDevices = {};
  String? _deviceId;
  String _lastTabsSent = '';

  String get deviceId {
    var id = _deviceId ?? _prefs?.getString('device_id');
    if (id == null) {
      id = '${DateTime.now().microsecondsSinceEpoch.toRadixString(36)}'
          '${Object().hashCode.toRadixString(36)}';
      _prefs?.setString('device_id', id);
    }
    return _deviceId = id;
  }

  static String get deviceName {
    final os = Platform.isWindows
        ? 'Windows'
        : Platform.isAndroid
            ? 'Android'
            : Platform.isIOS
                ? 'iPhone/iPad'
                : Platform.operatingSystem;
    try {
      return '$os – ${Platform.localHostname}';
    } catch (_) {
      return os;
    }
  }

  List<Map<String, String>> get _openTabsForSync => [
        for (final t in tabs)
          if (t.url != null && t.url!.startsWith('http')) {'t': t.title, 'u': t.url!},
      ];

  /// "Gửi tab tới thiết bị" (giống Chrome/Edge): tab gửi đi nằm trong mục 'sent' của file đồng bộ
  /// cho đến khi máy nhận đọc được (hoặc quá 7 ngày).
  final List<Map<String, dynamic>> _sent = [];

  /// Tab máy này vừa gửi nhưng chưa ghi lên mây thành công.
  final List<Map<String, dynamic>> _outbox = [];

  /// Tab máy khác gửi tới, chưa mở (hiện thanh thông báo).
  final List<ReceivedTab> receivedTabs = [];
  bool _sentChanged = false;

  /// Có tab gửi đi / đã nhận cần ghi lại vào file đồng bộ?
  bool get sentChanged => _sentChanged;

  void sendTabToDevice(String deviceId, BrowserTab t) {
    final u = t.url;
    if (u == null || !u.startsWith('http') || t.incognito) return;
    final e = <String, dynamic>{
      'id': '${DateTime.now().microsecondsSinceEpoch.toRadixString(36)}${t.id}',
      'to': deviceId,
      'from': deviceName,
      'u': u,
      't': t.title,
      'd': DateTime.now().millisecondsSinceEpoch,
    };
    _outbox.add(e);
    _sent.add(e);
    _sentChanged = true;
    _dirty();
  }

  /// SyncService gọi sau khi đã ghi file đồng bộ lên mây thành công.
  void markSyncPushed() {
    _outbox.clear();
    _sentChanged = false;
  }

  void dismissReceivedTab(ReceivedTab r) {
    receivedTabs.remove(r);
    notifyListeners();
  }

  void openReceivedTab(ReceivedTab r) {
    receivedTabs.remove(r);
    newTab(url: r.url);
  }

  void _readSent(Map<String, dynamic> remote) {
    final cutoff = DateTime.now().subtract(const Duration(days: 7)).millisecondsSinceEpoch;
    final seen = (_prefs?.getStringList('sent_seen') ?? const <String>[]).toSet();
    final remoteList = remote['sent'];
    final keep = <Map<String, dynamic>>[];
    var got = false;
    if (remoteList is List) {
      for (final e in remoteList) {
        if (e is! Map<String, dynamic>) continue;
        final id = '${e['id']}';
        if (((e['d'] as num?) ?? 0) < cutoff) {
          _sentChanged = true; // quá hạn -> dọn
          continue;
        }
        if (e['to'] == deviceId) {
          _sentChanged = true; // đã nhận -> xóa khỏi file
          final u = '${e['u']}';
          if (!seen.contains(id) && u.startsWith('http')) {
            seen.add(id);
            receivedTabs.add(ReceivedTab(
                id: id, url: u, title: '${e['t'] ?? u}', from: '${e['from'] ?? 'thiết bị khác'}'));
            got = true;
          }
          continue;
        }
        keep.add(e);
      }
    }
    // Gộp tab máy này vừa gửi mà chưa ghi lên mây. Tab đã ghi lên mây rồi mà nay không còn
    // trong file nghĩa là máy nhận đã lấy -> không gửi lại.
    final ids = {for (final e in keep) e['id']};
    for (final e in _outbox) {
      if (!ids.contains(e['id'])) keep.add(e);
    }
    _sent
      ..clear()
      ..addAll(keep);
    if (got) {
      final list = seen.toList();
      _prefs?.setStringList('sent_seen', list.length > 200 ? list.sublist(list.length - 200) : list);
    }
  }

  /// Tab của máy này đã đổi so với lần đồng bộ trước?
  bool get tabsChangedSinceSync => jsonEncode(_openTabsForSync) != _lastTabsSent;

  /// Đọc danh sách thiết bị trong file đồng bộ (gọi mỗi lần đồng bộ).
  void readRemoteDevices(Map<String, dynamic> remote) {
    _readSent(remote);
    final d = remote['devices'];
    remoteDevices.clear();
    if (d is Map) {
      final cutoff = DateTime.now().subtract(const Duration(days: 30)).millisecondsSinceEpoch;
      d.forEach((k, v) {
        if (k != deviceId && v is Map<String, dynamic> && ((v['t'] as num?) ?? 0) > cutoff) {
          remoteDevices['$k'] = v;
        }
      });
    }
    notifyListeners();
  }

  /// Nhập lịch sử từ trình duyệt khác; gộp với lịch sử của Kii theo thời gian.
  /// Trả về số trang mới.
  int importHistory(List<ImportedVisit> visits) {
    final known = {for (final h in history) h.url};
    var added = 0;
    for (final v in visits) {
      if (known.add(v.url)) {
        history.add(SavedPage(title: v.title.isEmpty ? v.url : v.title, url: v.url, time: v.time));
        added++;
      }
    }
    history.sort((a, b) => b.time.compareTo(a.time));
    if (history.length > maxHistory) history.removeRange(maxHistory, history.length);
    _saveList('history', history);
    if (syncHistory) _dirty();
    notifyListeners();
    return added;
  }

  /// HTML dấu trang của Kii (Yêu thích + Bộ sưu tập) để nhập vào trình duyệt khác.
  String exportBookmarksHtml() => BrowserImport.exportNetscapeHtml(
        [for (final b in bookmarks) (title: b.title, url: b.url, time: b.time)],
        {
          for (final e in collections.entries)
            e.key: [for (final b in e.value) (title: b.title, url: b.url, time: b.time)]
        },
      );

  /// Nhập MỌI thứ đọc được (Yêu thích + lịch sử) từ tất cả trình duyệt tìm thấy trên máy,
  /// chỉ bằng một lần gọi. Mật khẩu KHÔNG nằm ở đây: Chrome/Edge/Cốc Cốc mã hóa bằng
  /// App-Bound Encryption của Windows nên chỉ chính trình duyệt đó đọc được (xem màn hình Nhập dữ liệu).
  /// Trả về tóm tắt để hiển thị cho người dùng.
  Future<({int profiles, int favorites, int collections, int history, List<String> errors})>
      importEverything({void Function(String browser)? onProgress}) async {
    final profiles = BrowserImport.detect(refresh: true);
    var fav = 0, inCol = 0, hist = 0;
    final cols = <String>{};
    final errors = <String>[];
    for (final p in profiles) {
      onProgress?.call(p.label);
      if (p.hasBookmarks) {
        try {
          final r = importBookmarks(await BrowserImport.readBookmarks(p));
          fav += r.favorites;
          inCol += r.inCollections;
          if (r.collections > 0) cols.add(p.label);
        } catch (e) {
          errors.add('${p.label} (Yêu thích): $e');
        }
      }
      if (p.hasHistory) {
        try {
          hist += importHistory(await BrowserImport.readHistory(p));
        } catch (e) {
          errors.add('${p.label} (lịch sử): $e');
        }
      }
    }
    if (fav + inCol + hist > 0) dismissImportOffer();
    return (profiles: profiles.length, favorites: fav + inCol, collections: cols.length, history: hist, errors: errors);
  }

  /// Thẻ "Chuyển dữ liệu từ Chrome/Edge" trên trang thẻ mới (chỉ hiện đến khi bấm ✕ / đã nhập).
  bool get showImportOffer => !(_prefs?.getBool('import_offer_done') ?? false);

  /// Hộp hỏi nhập dữ liệu CHỈ hiện tự động một lần, ngay lần đầu mở Kii trên Windows.
  /// Sau đó người dùng vẫn nhập được bất cứ lúc nào qua Cài đặt → Nhập dữ liệu, hoặc thẻ ở trang thẻ mới.
  bool get firstRunImportPending =>
      Platform.isWindows && showImportOffer && !(_prefs?.getBool('import_dialog_shown') ?? false);
  void markImportDialogShown() => _prefs?.setBool('import_dialog_shown', true);

  void dismissImportOffer() {
    _prefs?.setBool('import_offer_done', true);
    notifyListeners();
  }

  // ------------------------------------------------------------ đồng bộ
  /// Toàn bộ dữ liệu được đồng bộ giữa các máy (không có mật khẩu, cookie).
  Map<String, dynamic> exportSync() => {
        'version': 1,
        'device': Platform.operatingSystem,
        'settings': {
          'engine': searchEngine.name,
          'theme': themeMode.value.name,
          'tracking': trackingPrevention,
          'sidebar': sidebarVisible,
          'favbar': showFavoritesBar,
          'news': showNews,
          'sleep': sleepMinutes,
          'vtabs': verticalTabs,
          'seltools': selectionTools,
          'sidebarHidden': hiddenSidebarApps.toList(),
          'bgmode': backgroundMode.name,
          'bgcustom': customBackgrounds,
        },
        'quickLinks': [for (final q in quickLinks) q.toJson()],
        'bookmarks': [for (final b in bookmarks) b.toJson()],
        'collections': {
          for (final e in collections.entries) e.key: [for (final p in e.value) p.toJson()]
        },
        if (syncHistory) 'history': [for (final h in history.take(500)) h.toJson()],
        'addresses': kiAddressBook.toSyncJson(),
        'sent': _markSent(),
        'devices': {
          ...remoteDevices,
          deviceId: {
            'n': deviceName,
            't': DateTime.now().millisecondsSinceEpoch,
            'tabs': _markTabsSent(),
          },
        },
      };

  List<Map<String, dynamic>> _markSent() => [..._sent];

  List<Map<String, String>> _markTabsSent() {
    final t = _openTabsForSync;
    _lastTabsSent = jsonEncode(t);
    return t;
  }

  /// Nhận dữ liệu từ máy khác. [merge] = máy này cũng có thay đổi chưa đẩy lên:
  /// danh sách được cộng dồn; [keepLocalSettings] giữ cài đặt của máy này.
  void applySync(Map<String, dynamic> r, {required bool merge, required bool keepLocalSettings}) {
    _applying = true;
    try {
      final st = r['settings'];
      if (st is Map<String, dynamic> && !keepLocalSettings) {
        searchEngine = SearchEngine.values.firstWhere((e) => e.name == st['engine'],
            orElse: () => searchEngine);
        themeMode.value = ThemeMode.values.firstWhere((e) => e.name == st['theme'],
            orElse: () => themeMode.value);
        trackingPrevention = st['tracking'] as bool? ?? trackingPrevention;
        sidebarVisible = st['sidebar'] as bool? ?? sidebarVisible;
        showFavoritesBar = st['favbar'] as bool? ?? showFavoritesBar;
        showNews = st['news'] as bool? ?? showNews;
        sleepMinutes = (st['sleep'] as num?)?.toInt() ?? sleepMinutes;
        verticalTabs = st['vtabs'] as bool? ?? verticalTabs;
        selectionTools = st['seltools'] as bool? ?? selectionTools;
        backgroundMode = BackgroundMode.values.firstWhere((e) => e.name == st['bgmode'],
            orElse: () => backgroundMode);
        final hidden = (st['sidebarHidden'] as List?)?.cast<String>() ?? const <String>[];
        final bgs = (st['bgcustom'] as List?)?.cast<String>() ?? const <String>[];
        if (!merge) {
          hiddenSidebarApps.clear();
          customBackgrounds.clear();
        }
        hiddenSidebarApps.addAll(hidden);
        for (final b in bgs) {
          if (!customBackgrounds.contains(b)) customBackgrounds.add(b);
        }
      }

      List<SavedPage> pages(Object? v) => v is List
          ? [for (final e in v) if (e is Map<String, dynamic>) SavedPage.fromJson(e)]
          : <SavedPage>[];
      void mergePages(List<SavedPage> local, List<SavedPage> remote) {
        if (!merge) {
          local
            ..clear()
            ..addAll(remote);
          return;
        }
        for (final p in remote) {
          if (!local.any((l) => l.url == p.url)) local.add(p);
        }
      }

      kiAddressBook.mergeFrom(r['addresses']);
      final ql = r['quickLinks'];
      if (ql is List) {
        final remote = [for (final e in ql) if (e is Map<String, dynamic>) Shortcut.fromJson(e)];
        if (!merge) quickLinks.clear();
        for (final q in remote) {
          if (!quickLinks.any((l) => l.url == q.url)) quickLinks.add(q);
        }
      }
      if (r.containsKey('bookmarks')) mergePages(bookmarks, pages(r['bookmarks']));
      if (r.containsKey('history') && syncHistory) {
        mergePages(history, pages(r['history']));
        history.sort((a, b) => b.time.compareTo(a.time));
      }
      final col = r['collections'];
      if (col is Map<String, dynamic>) {
        if (!merge) collections.clear();
        col.forEach((k, v) => mergePages(collections.putIfAbsent(k, () => []), pages(v)));
      }
      _persistAll();
    } finally {
      _applying = false;
    }
    notifyListeners();
  }

  void _persistAll() {
    final p = _prefs;
    if (p == null) return;
    p.setString('engine', searchEngine.name);
    p.setString('theme', themeMode.value.name);
    p.setBool('tracking', trackingPrevention);
    p.setBool('sidebar', sidebarVisible);
    p.setBool('favbar', showFavoritesBar);
    p.setBool('news', showNews);
    p.setInt('sleep_min', sleepMinutes);
    p.setBool('vtabs', verticalTabs);
    p.setBool('seltools', selectionTools);
    p.setStringList('sidebar_hidden', hiddenSidebarApps.toList());
    p.setString('bgmode', backgroundMode.name);
    p.setStringList('bgcustom', customBackgrounds);
    _saveQuickLinks();
    _saveList('bookmarks', bookmarks);
    _saveList('history', history);
    _saveCollections();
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
    showFavoritesBar = p.getBool('favbar') ?? true;
    showNews = p.getBool('news') ?? true;
    sleepMinutes = p.getInt('sleep_min') ?? 30;
    verticalTabs = p.getBool('vtabs') ?? false;
    selectionTools = p.getBool('seltools') ?? true;
    verticalTabsCollapsed = p.getBool('vtabs_small') ?? false;
    addressBarBottom = p.getBool('addr_bottom') ?? false;
    syncHistory = p.getBool('sync_history') ?? false;
    hiddenSidebarApps.addAll(p.getStringList('sidebar_hidden') ?? const <String>[]);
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
    // Các tab khôi phục (trừ tab đang xem) ở trạng thái ngủ: Kii mở nhanh và nhẹ máy hơn,
    // trang chỉ tải khi bạn bấm vào tab đó (giống Edge).
    for (final t in tabs) {
      if (t != _currentNormal && t.url != null) t.asleep = true;
    }
    try {
      for (final idx in (jsonDecode(p.getString('tabs_pinned_idx') ?? '[]') as List)) {
        final k = (idx as num).toInt();
        if (k >= 0 && k < tabs.length) tabs[k].pinned = true;
      }
    } catch (_) {}
    _loadGroups(p);
  }

  /// Bảo đảm luôn có ít nhất một tab (dùng khi đọc dữ liệu đã lưu bị lỗi).
  void ensureTab() {
    if (tabs.isEmpty) _createTab(false);
  }

  void saveTabs() {
    _prefs?.setStringList('tabs', [for (final t in tabs) t.url ?? '']);
    _prefs?.setString('tabs_pinned_idx',
        jsonEncode([for (var i = 0; i < tabs.length; i++) if (tabs[i].pinned) i]));
    _saveGroups();
  }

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

  void _saveCollections() {
    _dirty();
    _prefs?.setString(
      'collections',
      jsonEncode({
        for (final e in collections.entries) e.key: [for (final p in e.value) p.toJson()]
      }));
  }
}
