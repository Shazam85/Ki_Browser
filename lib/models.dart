import 'dart:typed_data';

import 'package:flutter_inappwebview/flutter_inappwebview.dart';

/// Một tab trình duyệt. [url] == null nghĩa là đang ở Trang tab mới.
class BrowserTab {
  BrowserTab({required this.id, this.url, this.incognito = false, this.windowId});

  final String id;
  final bool incognito;

  /// Khi trang mở cửa sổ mới (target=_blank, popup đăng nhập) trên Windows,
  /// WebView của tab mới phải gắn vào yêu cầu đó qua [windowId].
  int? windowId;
  String? url;
  String title = 'Tab mới';
  double progress = 1;

  /// Lỗi tải trang chính (mất mạng, DNS…); hiện trang báo lỗi thay vì trắng. null = không lỗi.
  String? loadError;

  /// Đã tải xong thành công ít nhất một lần cho điều hướng hiện tại. Dùng để KHÔNG hiện
  /// trang lỗi khi một điều hướng bị hủy giữa chừng (vd trang tự chuyển hướng) rồi sau đó
  /// điều hướng thay thế lại tải thành công.
  bool loadedOk = false;
  bool canGoBack = false;
  bool canGoForward = false;
  bool desktopMode = false;

  /// Tab ghim (giống Edge/Chrome): luôn ở đầu, chỉ hiện biểu tượng, không có nút đóng.
  bool pinned = false;

  /// Nhóm tab (giống Chrome/Edge): id của [TabGroup], null = không thuộc nhóm nào.
  String? groupId;

  /// Tab ngủ (giống Sleeping tabs của Edge): WebView đã được giải phóng để tiết kiệm
  /// bộ nhớ; bấm vào tab thì tải lại trang [url].
  bool asleep = false;
  DateTime lastActive = DateTime.now();
  Uint8List? thumbnail;
  String findStatus = '';
  InAppWebViewController? controller;
  FindInteractionController? find;
}

/// Nhóm tab: tên, màu, thu gọn. Các tab cùng nhóm luôn nằm liền nhau.
class TabGroup {
  TabGroup({required this.id, this.name = '', this.color = 1, this.collapsed = false});

  final String id;
  String name;
  int color;
  bool collapsed;

  /// 8 màu giống Chrome: xám, xanh dương, đỏ, vàng, xanh lá, hồng, tím, xanh ngọc.
  static const colors = [
    0xFF5F6368, 0xFF1A73E8, 0xFFD93025, 0xFFF9AB00,
    0xFF1E8E3E, 0xFFD01884, 0xFF9334E6, 0xFF007B83,
  ];
  static const colorNames = ['Xám', 'Xanh dương', 'Đỏ', 'Vàng', 'Xanh lá', 'Hồng', 'Tím', 'Xanh ngọc'];

  int get argb => colors[color.clamp(0, colors.length - 1)];

  Map<String, dynamic> toJson() => {'n': name, 'c': color, 'x': collapsed};
  factory TabGroup.fromJson(String id, Map<String, dynamic> j) => TabGroup(
        id: id,
        name: j['n'] as String? ?? '',
        color: (j['c'] as num?)?.toInt() ?? 1,
        collapsed: j['x'] as bool? ?? false,
      );
}

/// Tab do thiết bị khác gửi sang (tính năng "Gửi tab tới thiết bị").
class ReceivedTab {
  const ReceivedTab({required this.id, required this.url, required this.title, required this.from});
  final String id;
  final String url;
  final String title;
  final String from;
}

/// Dùng chung cho dấu trang, lịch sử và Bộ sưu tập.
class SavedPage {
  SavedPage({required this.title, required this.url, DateTime? time})
      : time = time ?? DateTime.now();

  final String title;
  final String url;
  final DateTime time;

  Map<String, dynamic> toJson() =>
      {'t': title, 'u': url, 'd': time.millisecondsSinceEpoch};

  factory SavedPage.fromJson(Map<String, dynamic> j) => SavedPage(
        title: j['t'] as String? ?? '',
        url: j['u'] as String? ?? '',
        time: DateTime.fromMillisecondsSinceEpoch((j['d'] as num?)?.toInt() ?? 0),
      );
}

class Shortcut {
  const Shortcut(this.name, this.url);
  final String name;
  final String url;

  Map<String, dynamic> toJson() => {'n': name, 'u': url};
  factory Shortcut.fromJson(Map<String, dynamic> j) =>
      Shortcut(j['n'] as String? ?? '', j['u'] as String? ?? '');
}

/// Nguồn ảnh nền trang thẻ mới.
enum BackgroundMode { bing, custom, none }
