import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';

/// "Ngăn chặn theo dõi" kiểu Edge: chặn các tên miền quảng cáo/theo dõi phổ biến.
/// Android/iOS: content blocker của WebView. Windows: bộ chặn gốc trong plugin WebView2 đã vá
/// (third_party/flutter_inappwebview_windows/windows/ki_adblock.h) – chặn cả tên miền con.
/// Có thể mở rộng bằng danh sách EasyList/EasyPrivacy (giấy phép GPLv3/CC BY-SA).
class AdBlock {
  static const hosts = _hosts;
  static const _hosts = [
    'doubleclick.net',
    'googlesyndication.com',
    'googleadservices.com',
    'google-analytics.com',
    'adservice.google.com',
    'scorecardresearch.com',
    'adnxs.com',
    'taboola.com',
    'outbrain.com',
    'criteo.com',
    'amazon-adsystem.com',
    'ads-twitter.com',
    'hotjar.com',
    'moatads.com',
    'pubmatic.com',
    'rubiconproject.com',
    'googletagservices.com',
    'criteo.net',
    'casalemedia.com',
    'openx.net',
    'adform.net',
    'smartadserver.com',
    'teads.tv',
    'quantserve.com',
    'mgid.com',
    'popads.net',
    'propellerads.com',
    'yieldmo.com',
    'sharethrough.com',
    // Mạng quảng cáo phổ biến tại Việt Nam
    'admicro.vn',
    'eclick.vn',
    'yomedia.vn',
    'ambientplatform.vn',
    'adtimaserver.vn',
  ];

  /// Bật/tắt bộ chặn gốc trên Windows (gọi khi mở Kii và khi đổi cài đặt).
  static Future<void> applyWindows(WebViewEnvironment? env, bool enabled) async {
    if (!Platform.isWindows || env == null) return;
    try {
      await MethodChannel('com.pichillilorenzo/flutter_webview_environment_${env.id}')
          .invokeMethod('kiSetAdBlock', {'enabled': enabled, 'hosts': _hosts});
    } catch (e) {
      debugPrint('Kii adblock: $e');
    }
  }

  static final List<ContentBlocker> rules = [
    for (final h in _hosts)
      ContentBlocker(
        trigger: ContentBlockerTrigger(urlFilter: '.*${RegExp.escape(h)}.*'),
        action: ContentBlockerAction(type: ContentBlockerActionType.BLOCK),
      ),
  ];
}
