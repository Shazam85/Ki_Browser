import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../theme.dart';
import '../widgets/ki_mascot.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Cài đặt')),
      body: ListenableBuilder(
        listenable: state,
        builder: (context, _) => ListView(children: [
          const _Header('Công cụ tìm kiếm'),
          for (final e in SearchEngine.values)
            ListTile(
              title: Text(e.label),
              trailing: e == state.searchEngine
                  ? const Icon(Icons.check_circle, color: KiColors.orange)
                  : null,
              onTap: () => state.setSearchEngine(e),
            ),
          const _Header('Giao diện'),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: SegmentedButton<ThemeMode>(
              segments: const [
                ButtonSegment(value: ThemeMode.system, label: Text('Hệ thống')),
                ButtonSegment(value: ThemeMode.light, label: Text('Sáng')),
                ButtonSegment(value: ThemeMode.dark, label: Text('Tối')),
              ],
              selected: {state.themeMode.value},
              onSelectionChanged: (v) {
                state.setThemeMode(v.first);
                state.refresh();
              },
            ),
          ),
          const _Header('Quyền riêng tư & bảo mật'),
          SwitchListTile(
            title: const Text('Ngăn chặn theo dõi'),
            subtitle: const Text('Chặn quảng cáo và trình theo dõi đã biết (áp dụng cho tab mới)'),
            value: state.trackingPrevention,
            onChanged: state.setTrackingPrevention,
          ),
          ListTile(
            leading: const Icon(Icons.delete_sweep_outlined),
            title: const Text('Xóa dữ liệu duyệt web'),
            subtitle: const Text('Lịch sử, cookie, bộ nhớ đệm, dữ liệu trang'),
            onTap: () async {
              final ok = await showDialog<bool>(
                context: context,
                builder: (ctx) => AlertDialog(
                  title: const Text('Xóa dữ liệu duyệt web?'),
                  content: const Text('Thao tác này không thể hoàn tác.'),
                  actions: [
                    TextButton(
                        onPressed: () => Navigator.pop(ctx, false),
                        child: const Text('Hủy')),
                    FilledButton(
                        onPressed: () => Navigator.pop(ctx, true),
                        child: const Text('Xóa')),
                  ],
                ),
              );
              if (ok == true) {
                await state.clearBrowsingData();
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Đã xóa dữ liệu duyệt web')));
                }
              }
            },
          ),
          const _Header('Giới thiệu'),
          ListTile(
            leading: const Icon(Icons.info_outline),
            title: const Text('Về KiBrowser & giấy phép mã nguồn mở'),
            onTap: () => showAboutDialog(
              context: context,
              applicationName: 'KiBrowser',
              applicationVersion: '1.0.0',
              applicationIcon: const KiMascot(size: 56),
              applicationLegalese:
                  'Nhân vật "Kai" là linh vật gốc của KiBrowser.\n'
                  'Xây dựng bằng Flutter và các thư viện mã nguồn mở.',
            ),
          ),
        ]),
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 20, 16, 4),
        child: Text(text,
            style: Theme.of(context)
                .textTheme
                .titleSmall
                ?.copyWith(color: KiColors.orange, fontWeight: FontWeight.bold)),
      );
}
