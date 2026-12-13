import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/ki_mascot.dart';

const _quotes = [
  'Mỗi ngày luyện tập một chút, sức mạnh sẽ vượt giới hạn!',
  'Tập trung khí, lướt web nhanh như chớp.',
  'Đối thủ mạnh nhất là chính mình của ngày hôm qua.',
  'Ngã xuống bảy lần, đứng dậy tám lần.',
  'Ăn no, ngủ kỹ, rồi chiến tiếp!',
];

/// Trang tab mới: linh vật, ô tìm kiếm, lối tắt (giống Chrome/Edge NTP).
class NewTabPage extends StatelessWidget {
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
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final quote = _quotes[DateTime.now().day % _quotes.length];
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: incognito
              ? const [Color(0xFF2A1B4D), Color(0xFF121212)]
              : dark
                  ? const [KiColors.navy, Color(0xFF0A0A0A)]
                  : const [Color(0xFFFFF3E0), Color(0xFFE3F2FD)],
        ),
      ),
      child: ListView(
        padding: const EdgeInsets.fromLTRB(24, 24, 24, 32),
        children: [
          const Center(child: KiMascot(size: 160)),
          const SizedBox(height: 8),
          ShaderMask(
            shaderCallback: (r) => KiTheme.kiGradient.createShader(r),
            child: Text(
              incognito ? 'InPrivate' : 'KiBrowser',
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                  fontWeight: FontWeight.w900, color: Colors.white, letterSpacing: 1),
            ),
          ),
          const SizedBox(height: 6),
          Text(
            incognito
                ? 'Lịch sử, cookie và dữ liệu trang sẽ không được lưu sau khi bạn đóng mọi tab InPrivate.'
                : quote,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
          const SizedBox(height: 24),
          _SearchBox(
            hint: 'Tìm với ${state.searchEngine.label} hoặc nhập địa chỉ',
            onSubmit: onOpen,
          ),
          const SizedBox(height: 28),
          if (!incognito)
            Wrap(
              alignment: WrapAlignment.center,
              spacing: 12,
              runSpacing: 16,
              children: [
                for (final sc in state.shortcuts)
                  _ShortcutTile(shortcut: sc, onTap: () => onOpen(sc.url)),
              ],
            ),
        ],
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
        keyboardType: TextInputType.url,
        autocorrect: false,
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

class _ShortcutTile extends StatelessWidget {
  const _ShortcutTile({required this.shortcut, required this.onTap});
  final Shortcut shortcut;
  final VoidCallback onTap;

  static const _palette = [
    KiColors.orange, KiColors.blue, KiColors.red, Color(0xFF16A34A),
    Color(0xFF9333EA), Color(0xFF0891B2), Color(0xFFCA8A04), Color(0xFFDB2777),
  ];

  @override
  Widget build(BuildContext context) {
    final color = _palette[shortcut.name.hashCode.abs() % _palette.length];
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: SizedBox(
        width: 72,
        child: Column(children: [
          CircleAvatar(
            radius: 24,
            backgroundColor: color.withValues(alpha: 0.15),
            child: Text(shortcut.name[0],
                style: TextStyle(
                    color: color, fontWeight: FontWeight.bold, fontSize: 20)),
          ),
          const SizedBox(height: 6),
          Text(shortcut.name,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Theme.of(context).textTheme.labelSmall),
        ]),
      ),
    );
  }
}
