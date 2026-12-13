import 'package:flutter_inappwebview/flutter_inappwebview.dart';

/// "Ngăn chặn theo dõi" kiểu Edge: chặn các tên miền quảng cáo/theo dõi phổ biến.
/// Có thể mở rộng bằng danh sách EasyList/EasyPrivacy (giấy phép GPLv3/CC BY-SA).
class AdBlock {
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
  ];

  static final List<ContentBlocker> rules = [
    for (final h in _hosts)
      ContentBlocker(
        trigger: ContentBlockerTrigger(urlFilter: '.*${RegExp.escape(h)}.*'),
        action: ContentBlockerAction(type: ContentBlockerActionType.BLOCK),
      ),
  ];
}
