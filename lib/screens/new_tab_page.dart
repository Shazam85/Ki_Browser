import 'dart:io';

import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../importers/browser_import.dart';
import '../models.dart';
import '../platform/webview_env.dart';
import '../services/backgrounds.dart';
import '../services/news.dart';
import '../theme.dart';
import '../widgets/ki_mascot.dart';
import 'import_screen.dart';

const _quotes = [
  'Mỗi ngày luyện tập một chút, sức mạnh sẽ vượt giới hạn!',
  'Tập trung khí, lướt web nhanh như chớp.',
  'Đối thủ mạnh nhất là chính mình của ngày hôm qua.',
  'Ngã xuống bảy lần, đứng dậy tám lần.',
  'Ăn no, ngủ kỹ, rồi chiến tiếp!',
];

/// Trang thẻ mới kiểu Microsoft Edge: ảnh nền đổi mỗi lần mở tab, ô tìm kiếm,
/// liên kết nhanh (thêm / xóa được).
class NewTabPage extends StatefulWidget {
  const NewTabPage({
    super.key,
    required this.state,
    required this.incognito,
    required this.onOpen,
  });

  final BrowserState state;
  final bool incognito;
  final ValueChanged<String> onOpen;

  @override
  State<NewTabPage> createState() => _NewTabPageState();
}

class _NewTabPageState extends State<NewTabPage> {
  BrowserState get s => widget.state;
  BgImage? _bg;

  @override
  void initState() {
    super.initState();
    _pickBackground();
  }

  List<BgImage> _pool() => switch (s.backgroundMode) {
        BackgroundMode.bing => Backgrounds.bing,
        BackgroundMode.custom => [for (final c in s.customBackgrounds) BgImage(c)],
        BackgroundMode.none => const <BgImage>[],
      };

  Future<void> _pickBackground() async {
    if (widget.incognito || s.backgroundMode == BackgroundMode.none) {
      setState(() => _bg = null);
      return;
    }
    if (s.backgroundMode == BackgroundMode.bing) await Backgrounds.ensureBing();
    if (!mounted) return;
    setState(() => _bg = Backgrounds.pick(_pool()));
  }

  Widget _image(BgImage bg) {
    Widget fallback(BuildContext c, Object e, StackTrace? st) => const SizedBox.shrink();
    return bg.isFile
        ? Image.file(File(bg.source), fit: BoxFit.cover, errorBuilder: fallback)
        : Image.network(bg.source, fit: BoxFit.cover, errorBuilder: fallback);
  }

  Future<void> _backgroundSheet() async {
    await showModalBottomSheet(
      context: context,
      showDragHandle: true,
      builder: (ctx) => ListenableBuilder(
        listenable: s,
        builder: (ctx, _) => SafeArea(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            for (final m in BackgroundMode.values)
              ListTile(
                leading: Icon(switch (m) {
                  BackgroundMode.bing => Icons.landscape_outlined,
                  BackgroundMode.custom => Icons.photo_library_outlined,
                  BackgroundMode.none => Icons.gradient,
                }),
                title: Text(switch (m) {
                  BackgroundMode.bing => 'Ảnh của ngày (Bing) – đổi mỗi tab mới',
                  BackgroundMode.custom => 'Ảnh của tôi (${s.customBackgrounds.length})',
                  BackgroundMode.none => 'Không ảnh – màu Kii',
                }),
                trailing: s.backgroundMode == m
                    ? const Icon(Icons.check_circle, color: KiColors.orange)
                    : null,
                onTap: () {
                  s.setBackgroundMode(m);
                  _pickBackground();
                },
              ),
            ListTile(
              leading: const Icon(Icons.add_photo_alternate_outlined),
              title: const Text('Thêm ảnh nền của tôi'),
              subtitle: const Text('Dán đường dẫn ảnh (https://…) hoặc đường dẫn file trên máy'),
              onTap: () async {
                final v = await _ask(ctx, 'Thêm ảnh nền', 'Đường dẫn ảnh');
                if (v != null && v.trim().isNotEmpty) {
                  s.addCustomBackground(v);
                  s.setBackgroundMode(BackgroundMode.custom);
                  _pickBackground();
                }
              },
            ),
          ]),
        ),
      ),
    );
  }

  Future<String?> _ask(BuildContext ctx, String title, String label) async {
    final c = TextEditingController();
    final v = await showDialog<String>(
      context: ctx,
      builder: (d) => AlertDialog(
        title: Text(title),
        content: TextField(
          controller: c,
          autofocus: true,
          decoration: InputDecoration(labelText: label),
          onSubmitted: (x) => Navigator.pop(d, x),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, c.text), child: const Text('OK')),
        ],
      ),
    );
    c.dispose();
    return v;
  }

  Future<void> _addQuickLink() async {
    final name = TextEditingController();
    final url = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: const Text('Thêm liên kết nhanh'),
        content: Column(mainAxisSize: MainAxisSize.min, children: [
          TextField(controller: name, decoration: const InputDecoration(labelText: 'Tên')),
          TextField(
            controller: url,
            autofocus: true,
            decoration: const InputDecoration(labelText: 'Địa chỉ (vd: zingmp3.vn)'),
            onSubmitted: (_) => Navigator.pop(d, true),
          ),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Thêm')),
        ],
      ),
    );
    if (ok == true && url.text.trim().isNotEmpty) s.addQuickLink(name.text, url.text);
    name.dispose();
    url.dispose();
  }

  void _quickLinkMenu(Shortcut sc) {
    showModalBottomSheet(
      context: context,
      builder: (ctx) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          ListTile(title: Text(sc.name), subtitle: Text(sc.url)),
          ListTile(
            leading: const Icon(Icons.delete_outline),
            title: const Text('Xóa liên kết này'),
            onTap: () {
              Navigator.pop(ctx);
              s.removeQuickLink(sc);
            },
          ),
        ]),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final bg = _bg;
    final hasImage = bg != null;
    final fg = hasImage || dark || widget.incognito ? Colors.white : const Color(0xFF1F2937);
    final quote = _quotes[DateTime.now().day % _quotes.length];

    return Stack(fit: StackFit.expand, children: [
      // Nền mặc định: màu Kii như hiện tại.
      DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: widget.incognito
                ? const [Color(0xFF2A1B4D), Color(0xFF121212)]
                : dark
                    ? const [KiColors.navy, Color(0xFF0A0A0A)]
                    : const [Color(0xFFFFF3E0), Color(0xFFE3F2FD)],
          ),
        ),
      ),
      if (bg != null) _image(bg),
      if (hasImage)
        const DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0x66000000), Color(0x22000000), Color(0x88000000)],
            ),
          ),
        ),
      LayoutBuilder(builder: (context, box) {
        final wide = box.maxWidth >= 700;
        return ListView(
          padding: EdgeInsets.fromLTRB(24, wide ? box.maxHeight * 0.12 : 24, 24, 48),
          children: [
            if (!hasImage) ...[
              Center(child: KiMascot(size: wide ? 120 : 140)),
              const SizedBox(height: 8),
            ],
            ShaderMask(
              shaderCallback: (r) => KiTheme.kiGradient.createShader(r),
              child: Text(
                widget.incognito ? 'InPrivate' : 'Kii',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.displaySmall?.copyWith(
                    fontWeight: FontWeight.w900, color: Colors.white, letterSpacing: 1),
              ),
            ),
            const SizedBox(height: 6),
            Text(
              widget.incognito
                  ? 'Lịch sử, cookie và dữ liệu trang sẽ không được lưu sau khi bạn đóng mọi tab InPrivate.'
                  : quote,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: fg),
            ),
            const SizedBox(height: 24),
            Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 640),
                child: _SearchBox(
                  hint: 'Tìm với ${s.searchEngine.label} hoặc nhập địa chỉ',
                  onSubmit: widget.onOpen,
                ),
              ),
            ),
            const SizedBox(height: 20),
            if (!widget.incognito && s.showImportOffer && BrowserImport.detect().isNotEmpty)
              Center(child: _ImportOffer(state: s)),
            const SizedBox(height: 8),
            if (!widget.incognito)
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 760),
                  child: Wrap(
                    alignment: WrapAlignment.center,
                    spacing: 10,
                    runSpacing: 12,
                    children: [
                      for (final sc in s.quickLinks)
                        _QuickLinkTile(
                          shortcut: sc,
                          onImage: hasImage,
                          onTap: () => widget.onOpen(sc.url),
                          onMenu: () => _quickLinkMenu(sc),
                        ),
                      _AddTile(onImage: hasImage, onTap: _addQuickLink),
                    ],
                  ),
                ),
              ),
            if (!widget.incognito && s.showNews) ...[
              const SizedBox(height: 32),
              Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 1100),
                  child: _NewsFeed(onOpen: widget.onOpen, onHide: () => s.setShowNews(false)),
                ),
              ),
            ],
          ],
        );
      }),
      if (!widget.incognito)
        Positioned(
          top: 8,
          right: 8,
          child: Row(children: [
            if (s.backgroundMode != BackgroundMode.none)
              IconButton(
                tooltip: 'Ảnh khác',
                color: fg,
                icon: const Icon(Icons.shuffle),
                onPressed: _pickBackground,
              ),
            IconButton(
              tooltip: 'Tùy chỉnh trang thẻ mới',
              color: fg,
              icon: const Icon(Icons.tune),
              onPressed: _backgroundSheet,
            ),
          ]),
        ),
      if (bg?.credit != null)
        Positioned(
          left: 12,
          bottom: 8,
          right: 12,
          child: Text(
            bg!.credit!,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(color: Colors.white70, fontSize: 11),
          ),
        ),
    ]);
  }
}

/// Bảng tin (giống "Khám phá" của Chrome và tin tức trên trang thẻ mới của Edge).
class _NewsFeed extends StatefulWidget {
  const _NewsFeed({required this.onOpen, required this.onHide});
  final ValueChanged<String> onOpen;
  final VoidCallback onHide;

  @override
  State<_NewsFeed> createState() => _NewsFeedState();
}

class _NewsFeedState extends State<_NewsFeed> {
  var _cat = newsCategories.first;
  late Future<List<NewsItem>> _items = News.load(_cat);
  int _show = 12;

  void _pick(NewsCategory c, {bool refresh = false}) => setState(() {
        _cat = c;
        _show = 12;
        _items = News.load(c, refresh: refresh);
      });

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.surface.withValues(alpha: 0.94),
      borderRadius: BorderRadius.circular(16),
      clipBehavior: Clip.antiAlias,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            const Icon(Icons.newspaper, color: KiColors.orange),
            const SizedBox(width: 8),
            Text('Tin tức', style: Theme.of(context).textTheme.titleMedium),
            const Spacer(),
            IconButton(
              tooltip: 'Làm mới',
              icon: const Icon(Icons.refresh),
              onPressed: () => _pick(_cat, refresh: true),
            ),
            IconButton(
              tooltip: 'Ẩn tin tức (bật lại trong Cài đặt)',
              icon: const Icon(Icons.visibility_off_outlined),
              onPressed: widget.onHide,
            ),
          ]),
          SizedBox(
            height: 40,
            child: ListView(scrollDirection: Axis.horizontal, children: [
              for (final c in newsCategories)
                Padding(
                  padding: const EdgeInsets.only(right: 6),
                  child: ChoiceChip(
                    label: Text(c.label),
                    selected: c == _cat,
                    onSelected: (_) => _pick(c),
                  ),
                ),
            ]),
          ),
          const SizedBox(height: 8),
          FutureBuilder<List<NewsItem>>(
            future: _items,
            builder: (context, snap) {
              if (snap.connectionState != ConnectionState.done) {
                return const Padding(
                  padding: EdgeInsets.all(32),
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              final items = snap.data ?? const <NewsItem>[];
              if (items.isEmpty) {
                return Padding(
                  padding: const EdgeInsets.all(24),
                  child: Column(children: [
                    const Text('Chưa tải được tin. Kiểm tra kết nối mạng.'),
                    TextButton(onPressed: () => _pick(_cat, refresh: true), child: const Text('Thử lại')),
                  ]),
                );
              }
              return LayoutBuilder(builder: (context, box) {
                final cols = box.maxWidth >= 900 ? 4 : box.maxWidth >= 620 ? 3 : box.maxWidth >= 400 ? 2 : 1;
                const gap = 10.0;
                final w = (box.maxWidth - gap * (cols - 1)) / cols;
                final shown = items.take(_show).toList();
                return Column(children: [
                  Wrap(spacing: gap, runSpacing: gap, children: [
                    for (var i = 0; i < shown.length; i++)
                      SizedBox(
                        // Tin đầu tiên to gấp đôi, như bảng tin của Edge.
                        width: i == 0 && cols >= 3 ? w * 2 + gap : w,
                        child: _NewsCard(item: shown[i], big: i == 0 && cols >= 3, onOpen: widget.onOpen),
                      ),
                  ]),
                  if (_show < items.length)
                    TextButton.icon(
                      icon: const Icon(Icons.expand_more),
                      label: const Text('Xem thêm tin'),
                      onPressed: () => setState(() => _show += 12),
                    ),
                ]);
              });
            },
          ),
        ]),
      ),
    );
  }
}

class _NewsCard extends StatelessWidget {
  const _NewsCard({required this.item, required this.big, required this.onOpen});
  final NewsItem item;
  final bool big;
  final ValueChanged<String> onOpen;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final img = item.image;
    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      color: scheme.surfaceContainerLow,
      child: InkWell(
        onTap: () => onOpen(item.link),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          AspectRatio(
            aspectRatio: big ? 2.1 : 16 / 9,
            child: img == null
                ? Container(
                    color: scheme.surfaceContainerHighest,
                    child: const Icon(Icons.article_outlined, size: 40, color: KiColors.orange),
                  )
                : Image.network(img,
                    fit: BoxFit.cover,
                    errorBuilder: (_, __, ___) => Container(color: scheme.surfaceContainerHighest)),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 8, 10, 10),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(item.title,
                  maxLines: 3,
                  overflow: TextOverflow.ellipsis,
                  style: (big ? Theme.of(context).textTheme.titleMedium : Theme.of(context).textTheme.bodyMedium)
                      ?.copyWith(fontWeight: FontWeight.w600)),
              const SizedBox(height: 6),
              Text(
                [item.source, News.ago(item.time)].where((x) => x.isNotEmpty).join(' · '),
                style: Theme.of(context).textTheme.labelSmall?.copyWith(color: scheme.onSurfaceVariant),
              ),
            ]),
          ),
        ]),
      ),
    );
  }
}

/// Thẻ "Chuyển dữ liệu sang Kii" (giống lời mời nhập dữ liệu của Edge lần đầu chạy).
class _ImportOffer extends StatelessWidget {
  const _ImportOffer({required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    final names = {for (final p in BrowserImport.detect()) p.browser}.join(', ');
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 640),
      child: Card(
        color: Theme.of(context).colorScheme.surface.withValues(alpha: 0.92),
        child: ListTile(
          leading: const Icon(Icons.move_down, color: KiColors.orange),
          title: const Text('Chuyển dữ liệu sang Kii bằng một chạm'),
          subtitle: Text('Yêu thích và lịch sử từ: $names'),
          trailing: Row(mainAxisSize: MainAxisSize.min, children: [
            FilledButton(
              onPressed: () => runOneTapImport(context, state),
              child: const Text('Nhập tất cả'),
            ),
            IconButton(
              tooltip: 'Tùy chọn nhập',
              icon: const Icon(Icons.tune),
              onPressed: () => Navigator.of(context)
                  .push(MaterialPageRoute(builder: (_) => ImportScreen(state: state))),
            ),
            IconButton(
              tooltip: 'Ẩn',
              icon: const Icon(Icons.close),
              onPressed: state.dismissImportOffer,
            ),
          ]),
        ),
      ),
    );
  }
}

class _SearchBox extends StatefulWidget {
  const _SearchBox({required this.hint, required this.onSubmit});
  final String hint;
  final ValueChanged<String> onSubmit;

  @override
  State<_SearchBox> createState() => _SearchBoxState();
}

class _SearchBoxState extends State<_SearchBox> {
  final _c = TextEditingController();

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(color: KiColors.orange.withValues(alpha: 0.35), blurRadius: 16),
        ],
      ),
      child: TextField(
        controller: _c,
        textInputAction: TextInputAction.search,
        // Gạch chân lỗi chính tả (Việt/Anh theo bàn phím) trên Android/iOS.
        autocorrect: isMobile,
        spellCheckConfiguration: isMobile ? const SpellCheckConfiguration() : null,
        decoration: InputDecoration(
          filled: true,
          fillColor: Theme.of(context).colorScheme.surface,
          prefixIcon: const Icon(Icons.search, color: KiColors.orange),
          hintText: widget.hint,
          contentPadding: const EdgeInsets.symmetric(vertical: 16),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(28),
            borderSide: BorderSide.none,
          ),
        ),
        onSubmitted: (v) {
          widget.onSubmit(v);
          _c.clear();
        },
      ),
    );
  }
}

class _TileFrame extends StatelessWidget {
  const _TileFrame({required this.onImage, required this.child, required this.label});
  final bool onImage;
  final Widget child;
  final String label;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return SizedBox(
      width: 84,
      child: Column(children: [
        Container(
          width: 52,
          height: 52,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: onImage
                ? Colors.white.withValues(alpha: 0.85)
                : scheme.surface.withValues(alpha: 0.9),
            borderRadius: BorderRadius.circular(14),
            boxShadow: const [BoxShadow(color: Color(0x22000000), blurRadius: 6)],
          ),
          child: child,
        ),
        const SizedBox(height: 6),
        Text(label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.labelSmall?.copyWith(
                color: onImage ? Colors.white : null,
                shadows: onImage ? const [Shadow(blurRadius: 4)] : null)),
      ]),
    );
  }
}

class _QuickLinkTile extends StatelessWidget {
  const _QuickLinkTile({
    required this.shortcut,
    required this.onImage,
    required this.onTap,
    required this.onMenu,
  });
  final Shortcut shortcut;
  final bool onImage;
  final VoidCallback onTap;
  final VoidCallback onMenu;

  static const _palette = [
    KiColors.orange, KiColors.blue, KiColors.red, Color(0xFF16A34A),
    Color(0xFF9333EA), Color(0xFF0891B2), Color(0xFFCA8A04), Color(0xFFDB2777),
  ];

  @override
  Widget build(BuildContext context) {
    final color = _palette[shortcut.name.hashCode.abs() % _palette.length];
    final host = Uri.tryParse(shortcut.url)?.host ?? '';
    final letter = Text(shortcut.name.isEmpty ? '?' : shortcut.name[0].toUpperCase(),
        style: TextStyle(color: color, fontWeight: FontWeight.bold, fontSize: 22));
    return Tooltip(
      message: '${shortcut.name}\n(chuột phải / nhấn giữ để xóa)',
      waitDuration: const Duration(milliseconds: 800),
      child: InkWell(
        onTap: onTap,
        onLongPress: onMenu,
        onSecondaryTap: onMenu,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(4),
          child: _TileFrame(
            onImage: onImage,
            label: shortcut.name,
            child: host.isEmpty
                ? letter
                : Image.network(
                    'https://www.google.com/s2/favicons?domain=$host&sz=64',
                    width: 28,
                    height: 28,
                    errorBuilder: (_, __, ___) => letter,
                  ),
          ),
        ),
      ),
    );
  }
}

class _AddTile extends StatelessWidget {
  const _AddTile({required this.onImage, required this.onTap});
  final bool onImage;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(4),
          child: _TileFrame(
            onImage: onImage,
            label: 'Thêm',
            child: const Icon(Icons.add, color: KiColors.orange, size: 28),
          ),
        ),
      );
}
