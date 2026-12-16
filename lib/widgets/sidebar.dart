import 'package:flutter/material.dart';
import 'package:flutter_inappwebview/flutter_inappwebview.dart';

import '../platform/webview_env.dart';
import '../theme.dart';

/// Một ứng dụng web ghim trên thanh bên (giống sidebar của Cốc Cốc / Edge).
class SidebarApp {
  const SidebarApp(this.name, this.url, this.icon, this.color);
  final String name;
  final String url;
  final IconData icon;
  final Color color;
}

const sidebarApps = [
  SidebarApp('Google Dịch (Việt → Anh)',
      'https://translate.google.com/?sl=vi&tl=en&op=translate', Icons.translate, Color(0xFF4285F4)),
  SidebarApp('Copilot', 'https://copilot.microsoft.com/', Icons.auto_awesome, Color(0xFF0EA5E9)),
  SidebarApp('Claude', 'https://claude.ai/new', Icons.psychology_alt_outlined, Color(0xFFD97757)),
  SidebarApp('Gmail', 'https://mail.google.com/', Icons.mail_outline, Color(0xFFEA4335)),
  SidebarApp('Mailtrack', 'https://mailtrack.io/', Icons.mark_email_read_outlined, Color(0xFF16A34A)),
  SidebarApp('Messenger', 'https://www.messenger.com/', Icons.chat_bubble_outline, Color(0xFF7C3AED)),
  SidebarApp('Zalo', 'https://chat.zalo.me/', Icons.forum_outlined, Color(0xFF0068FF)),
  SidebarApp('YouTube', 'https://www.youtube.com/', Icons.smart_display_outlined, Color(0xFFFF0000)),
];

/// Nội dung web của một ứng dụng thanh bên. Giữ nguyên trạng thái đăng nhập
/// vì dùng chung môi trường WebView với các tab.
class SidebarWebView extends StatelessWidget {
  const SidebarWebView({super.key, required this.app});
  final SidebarApp app;

  @override
  Widget build(BuildContext context) {
    return InAppWebView(
      webViewEnvironment: kiWebViewEnvironment,
      initialUrlRequest: URLRequest(url: WebUri(app.url)),
      initialSettings: kiWebViewSettings(incognito: false, trackingPrevention: false),
    );
  }
}

/// Thanh bên trên máy tính: cột biểu tượng + bảng web có thể đóng/mở.
class DesktopSidebar extends StatefulWidget {
  const DesktopSidebar({super.key, required this.onOpenInTab, required this.apps, this.onHide});
  final ValueChanged<String> onOpenInTab;
  final List<SidebarApp> apps;
  final VoidCallback? onHide;

  @override
  State<DesktopSidebar> createState() => _DesktopSidebarState();
}

class _DesktopSidebarState extends State<DesktopSidebar> {
  SidebarApp? _active;
  final List<SidebarApp> _opened = []; // các app đã mở -> giữ trạng thái

  void _toggle(SidebarApp app) {
    setState(() {
      if (_active == app) {
        _active = null;
      } else {
        _active = app;
        if (!_opened.contains(app)) _opened.add(app);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final active = _active;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      if (_opened.isNotEmpty)
        Offstage(
          offstage: active == null,
          child: Container(
            width: 400,
            decoration: BoxDecoration(
              color: scheme.surface,
              border: Border(left: BorderSide(color: scheme.outlineVariant)),
            ),
            child: Column(children: [
              Container(
                height: 40,
                padding: const EdgeInsets.only(left: 12),
                color: scheme.surfaceContainer,
                child: Row(children: [
                  if (active != null) Icon(active.icon, size: 18, color: active.color),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(active?.name ?? '',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: Theme.of(context).textTheme.titleSmall),
                  ),
                  IconButton(
                    tooltip: 'Mở trong tab',
                    iconSize: 18,
                    icon: const Icon(Icons.open_in_new),
                    onPressed: active == null ? null : () => widget.onOpenInTab(active.url),
                  ),
                  IconButton(
                    tooltip: 'Thu gọn',
                    iconSize: 18,
                    icon: const Icon(Icons.close),
                    onPressed: () => setState(() => _active = null),
                  ),
                ]),
              ),
              Expanded(
                child: IndexedStack(
                  index: active == null ? 0 : _opened.indexOf(active),
                  children: [
                    for (final a in _opened)
                      KeyedSubtree(key: ValueKey(a.url), child: SidebarWebView(app: a)),
                  ],
                ),
              ),
            ]),
          ),
        ),
      Container(
        width: 52,
        decoration: BoxDecoration(
          color: scheme.surfaceContainer,
          border: Border(left: BorderSide(color: scheme.outlineVariant)),
        ),
        child: Column(children: [
          const SizedBox(height: 6),
          for (final app in widget.apps)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 3),
              child: Tooltip(
                message: app.name,
                preferBelow: false,
                child: InkWell(
                  borderRadius: BorderRadius.circular(10),
                  onTap: () => _toggle(app),
                  child: Container(
                    width: 40,
                    height: 40,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(10),
                      color: _active == app ? app.color.withValues(alpha: 0.18) : null,
                      border: _active == app
                          ? Border.all(color: app.color.withValues(alpha: 0.6))
                          : null,
                    ),
                    child: Icon(app.icon, color: app.color, size: 22),
                  ),
                ),
              ),
            ),
          const Spacer(),
          if (widget.onHide != null)
            IconButton(
              tooltip: 'Ẩn thanh bên',
              icon: const Icon(Icons.keyboard_double_arrow_right, color: KiColors.orange),
              onPressed: widget.onHide,
            ),
          const SizedBox(height: 6),
        ]),
      ),
    ]);
  }
}

/// Thanh bên trên điện thoại: danh sách app, mở dạng bảng trượt từ dưới lên.
Future<void> showMobileSidebar(
    BuildContext context, ValueChanged<String> onOpenInTab, List<SidebarApp> apps) {
  return showModalBottomSheet(
    context: context,
    showDragHandle: true,
    builder: (ctx) => SafeArea(
      child: GridView.count(
        crossAxisCount: 4,
        shrinkWrap: true,
        padding: const EdgeInsets.fromLTRB(8, 0, 8, 16),
        children: [
          for (final app in apps)
            InkWell(
              borderRadius: BorderRadius.circular(12),
              onTap: () {
                Navigator.pop(ctx);
                showModalBottomSheet(
                  context: context,
                  isScrollControlled: true,
                  useSafeArea: true,
                  builder: (c2) => SizedBox(
                    height: MediaQuery.of(c2).size.height * 0.85,
                    child: Column(children: [
                      ListTile(
                        leading: Icon(app.icon, color: app.color),
                        title: Text(app.name),
                        trailing: IconButton(
                          tooltip: 'Mở trong tab',
                          icon: const Icon(Icons.open_in_new),
                          onPressed: () {
                            Navigator.pop(c2);
                            onOpenInTab(app.url);
                          },
                        ),
                      ),
                      Expanded(child: SidebarWebView(app: app)),
                    ]),
                  ),
                );
              },
              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                Icon(app.icon, color: app.color),
                const SizedBox(height: 6),
                Text(app.name.split(' (').first,
                    textAlign: TextAlign.center,
                    maxLines: 2,
                    style: Theme.of(ctx).textTheme.labelSmall),
              ]),
            ),
        ],
      ),
    ),
  );
}
