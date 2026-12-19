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
  bool canGoBack = false;
  bool canGoForward = false;
  bool desktopMode = false;

  /// Tab ghim (giống Edge/Chrome): luôn ở đầu, chỉ hiện biểu tượng, không có nút đóng.
  bool pinned = false;

  /// Tab ngủ (giống Sleeping tabs của Edge): WebView đã được giải phóng để tiết kiệm
  /// bộ nhớ; bấm vào tab thì tải lại trang [url].
  bool asleep = false;
  DateTime lastActive = DateTime.now();
  Uint8List? thumbnail;
  String findStatus = '';
  InAppWebViewController? controller;
  FindInteractionController? find;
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
