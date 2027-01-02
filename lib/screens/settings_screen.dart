import 'dart:io' show Platform;

import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../browser_state.dart';
import '../models.dart';
import '../features/site_permissions.dart';
import '../platform/webview_env.dart';
import '../widgets/account_panel.dart';
import 'addresses_screen.dart';
import 'import_screen.dart';
import 'passwords_screen.dart';
import '../widgets/sidebar.dart';
import '../services/updater.dart';
import '../spell/spell_js.dart';
import '../theme.dart';
import '../version.dart';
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
          const _Header('Tài khoản & đồng bộ'),
          AccountPanel(state: state),
          ListTile(
            leading: const Icon(Icons.open_in_browser, color: KiColors.orange),
            title: const Text('Đặt Kii làm trình duyệt mặc định'),
            subtitle: const Text('Để các liên kết ở ứng dụng khác mở bằng Kii'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => _setDefaultBrowser(context),
          ),
          ListTile(
            leading: const Icon(Icons.move_down, color: KiColors.orange),
            title: const Text('Nhập dữ liệu từ trình duyệt khác'),
            subtitle: const Text('Yêu thích và mật khẩu từ Chrome, Edge, Cốc Cốc, Firefox, Brave, Opera'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => ImportScreen(state: state))),
          ),
          ListTile(
            leading: const Icon(Icons.contact_mail_outlined, color: KiColors.orange),
            title: const Text('Địa chỉ và thông tin khác'),
            subtitle: const Text('Họ tên, số điện thoại, email, địa chỉ để tự điền vào form'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => const AddressesScreen())),
          ),
          ListTile(
            leading: const Icon(Icons.key, color: KiColors.orange),
            title: const Text('Trình quản lý mật khẩu'),
            subtitle: const Text('Mật khẩu đã lưu, tự điền, đồng bộ mã hóa, nhập/xuất từ Chrome & Cốc Cốc'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => const PasswordsScreen())),
          ),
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
          const _Header('Trang thẻ mới'),
          for (final m in BackgroundMode.values)
            ListTile(
              leading: Icon(switch (m) {
                BackgroundMode.bing => Icons.landscape_outlined,
                BackgroundMode.custom => Icons.photo_library_outlined,
                BackgroundMode.none => Icons.gradient,
              }),
              title: Text(switch (m) {
                BackgroundMode.bing => 'Ảnh nền: Ảnh của ngày (Bing), đổi mỗi tab mới',
                BackgroundMode.custom => 'Ảnh nền: Ảnh của tôi',
                BackgroundMode.none => 'Không ảnh nền (màu Kii)',
              }),
              trailing: state.backgroundMode == m
                  ? const Icon(Icons.check_circle, color: KiColors.orange)
                  : null,
              onTap: () => state.setBackgroundMode(m),
            ),
          for (final c in state.customBackgrounds)
            ListTile(
              dense: true,
              contentPadding: const EdgeInsets.only(left: 56, right: 8),
              title: Text(c, maxLines: 1, overflow: TextOverflow.ellipsis),
              trailing: IconButton(
                icon: const Icon(Icons.delete_outline),
                onPressed: () => state.removeCustomBackground(c),
              ),
            ),
          ListTile(
            leading: const Icon(Icons.add_photo_alternate_outlined),
            title: const Text('Thêm ảnh nền của tôi'),
            subtitle: const Text(
                'Dán đường dẫn ảnh (https://…) hoặc đường dẫn file trên máy, vd C:\\Anh\\nen.jpg'),
            onTap: () async {
              final c = TextEditingController();
              final v = await showDialog<String>(
                context: context,
                builder: (d) => AlertDialog(
                  title: const Text('Thêm ảnh nền'),
                  content: TextField(
                      controller: c,
                      autofocus: true,
                      decoration: const InputDecoration(labelText: 'Đường dẫn ảnh')),
                  actions: [
                    TextButton(onPressed: () => Navigator.pop(d), child: const Text('Hủy')),
                    FilledButton(
                        onPressed: () => Navigator.pop(d, c.text), child: const Text('Thêm')),
                  ],
                ),
              );
              c.dispose();
              if (v != null && v.trim().isNotEmpty) {
                state.addCustomBackground(v);
                state.setBackgroundMode(BackgroundMode.custom);
              }
            },
          ),
          ListTile(
            leading: const Icon(Icons.restart_alt),
            title: const Text('Khôi phục liên kết nhanh mặc định'),
            subtitle: Text('Đang có ${state.quickLinks.length} liên kết'),
            onTap: state.resetQuickLinks,
          ),
          const _Header('Thanh bên & tiện ích'),
          SwitchListTile(
            title: const Text('Hiện thanh bên (máy tính)'),
            subtitle: const Text('Google Dịch Việt→Anh, Copilot, Claude, Gmail, Mailtrack, Messenger, Zalo'),
            value: state.sidebarVisible,
            onChanged: (_) => state.toggleSidebar(),
          ),
          ListTile(
            leading: const Icon(Icons.bedtime_outlined),
            title: const Text('Tab ngủ (tiết kiệm bộ nhớ)'),
            subtitle: const Text('Tab không dùng trong thời gian này sẽ ngủ; bấm vào tab để mở lại'),
            trailing: DropdownButton<int>(
              value: BrowserState.sleepChoices.contains(state.sleepMinutes) ? state.sleepMinutes : 30,
              onChanged: (v) => state.setSleepMinutes(v ?? 30),
              items: [
                for (final m in BrowserState.sleepChoices)
                  DropdownMenuItem(
                    value: m,
                    child: Text(m == 0 ? 'Tắt' : m < 60 ? '$m phút' : '${m ~/ 60} giờ'),
                  ),
              ],
            ),
          ),
          if (!isMobile)
            SwitchListTile(
              title: const Text('Tab dọc (máy tính)'),
              subtitle: const Text('Danh sách tab ở cột bên trái, giống Edge'),
              value: state.verticalTabs,
              onChanged: state.setVerticalTabs,
            ),
          if (isMobile)
            SwitchListTile(
              title: const Text('Thanh địa chỉ ở cạnh dưới'),
              subtitle: const Text('Dễ bấm bằng một tay, giống Cốc Cốc / Chrome trên điện thoại'),
              value: state.addressBarBottom,
              onChanged: state.setAddressBarBottom,
            ),
          SwitchListTile(
            title: const Text('Nút "Dịch / Hỏi AI" khi bôi đen chữ'),
            subtitle: Text(isMobile
                ? 'Áp dụng cho tab mở sau khi đổi'
                : 'Giữ Alt và bấm vào ảnh để dịch chữ trong ảnh (Google Lens). Áp dụng cho tab mở sau khi đổi'),
            value: state.selectionTools,
            onChanged: state.setSelectionTools,
          ),
          SwitchListTile(
            title: const Text('Hiện tin tức trên trang thẻ mới'),
            subtitle: const Text('VnExpress, Tuổi Trẻ, Thanh Niên, Google News – theo chuyên mục'),
            value: state.showNews,
            onChanged: state.setShowNews,
          ),
          SwitchListTile(
            title: const Text('Hiện thanh Yêu thích (máy tính)'),
            subtitle: const Text('Thanh dưới ô địa chỉ, chứa các trang đã gắn sao'),
            value: state.showFavoritesBar,
            onChanged: state.setShowFavoritesBar,
          ),
          for (final app in sidebarApps)
            CheckboxListTile(
              dense: true,
              secondary: Icon(app.icon, color: app.color),
              title: Text('Thanh bên: ${app.name}'),
              value: !state.hiddenSidebarApps.contains(app.url),
              onChanged: (v) => state.setSidebarAppVisible(app.url, v ?? true),
            ),
          if (isMobile)
            const ListTile(
              leading: Icon(Icons.spellcheck),
              title: Text('Kiểm tra chính tả khi gõ'),
              subtitle: Text('Dùng bộ kiểm tra chính tả của bàn phím (Gboard / bàn phím iOS). '
                  'Thêm cả tiếng Việt và tiếng Anh trong cài đặt bàn phím để được gạch chân lỗi.'),
            )
          else ...[
            StatefulBuilder(
              builder: (context, setS) => SwitchListTile(
                secondary: const Icon(Icons.spellcheck),
                title: const Text('Kiểm tra chính tả tiếng Việt khi gõ'),
                subtitle: const Text('Gạch đỏ chữ gõ sai trong ô nhập của trang web; chuột phải vào chữ '
                    'để chọn từ đúng. Tiếng Anh do bộ kiểm tra của Windows đảm nhiệm. '
                    'Áp dụng cho tab mở sau khi đổi.'),
                value: SpellSettings.enabled,
                onChanged: (v) => setS(() => SpellSettings.setEnabled(v)),
              ),
            ),
            if (SpellSettings.userWords.isNotEmpty)
              StatefulBuilder(
                builder: (context, setS) => ExpansionTile(
                  leading: const Icon(Icons.menu_book_outlined),
                  title: Text('Từ điển của tôi (${SpellSettings.userWords.length} từ)'),
                  children: [
                    for (final w in SpellSettings.userWords.toList()..sort())
                      ListTile(
                        dense: true,
                        title: Text(w),
                        trailing: IconButton(
                          icon: const Icon(Icons.close),
                          onPressed: () => setS(() => SpellSettings.removeWord(w)),
                        ),
                      ),
                  ],
                ),
              ),
          ],
          const _Header('Quyền riêng tư & bảo mật'),
          SwitchListTile(
            title: const Text('Ngăn chặn theo dõi'),
            subtitle: Text(isMobile
                ? 'Chặn quảng cáo và trình theo dõi đã biết (áp dụng cho tab mới)'
                : 'Chặn quảng cáo và trình theo dõi đã biết, kể cả mạng quảng cáo Việt Nam (áp dụng ngay)'),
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
          if (Platform.isWindows)
            ListTile(
              leading: const Icon(Icons.privacy_tip_outlined),
              title: const Text('Quyền đã cấp cho trang web'),
              subtitle: const Text('Xóa mọi lựa chọn Cho phép / Chặn; trang sẽ hỏi lại từ đầu'),
              onTap: () async {
                await SitePermissions.clear();
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Đã xóa quyền của các trang web')));
                }
              },
            ),
          const _Header('Giới thiệu'),
          if (Updater.enabled)
            ListenableBuilder(
              listenable: kiUpdater,
              builder: (context, _) => ListTile(
                leading: const Icon(Icons.system_update_alt),
                title: Text('Phiên bản $kiVersion (build $kiBuild)'),
                subtitle: Text(kiUpdater.available == null
                    ? 'Bấm để kiểm tra bản mới'
                    : 'Đã có bản ${kiUpdater.available!.version} – xem thanh thông báo phía trên'),
                onTap: () async {
                  await kiUpdater.check(force: true);
                  if (context.mounted && kiUpdater.available == null) {
                    ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Bạn đang dùng bản Kii mới nhất')));
                  }
                },
              ),
            ),
          ListTile(
            leading: const Icon(Icons.info_outline),
            title: const Text('Về Kii & giấy phép mã nguồn mở'),
            onTap: () => showAboutDialog(
              context: context,
              applicationName: 'Kii',
              applicationVersion: '$kiVersion (build $kiBuild)',
              applicationIcon: const KiMascot(size: 56),
              applicationLegalese:
                  'Nhân vật "Kai" là linh vật gốc của trình duyệt Kii.\n'
                  'Xây dựng bằng Flutter và các thư viện mã nguồn mở.',
            ),
          ),
        ]),
      ),
    );
  }
}

/// Mở đúng nơi để đặt Kii làm trình duyệt mặc định. Windows 10/11 không cho app tự đặt:
/// bộ cài đã đăng ký Kii là trình duyệt (xem windows_installer/Kii.iss), ở đây ta mở trang
/// "Ứng dụng mặc định" của Windows để người dùng chọn Kii cho http/https.
Future<void> _setDefaultBrowser(BuildContext context) async {
  final isWindows = Platform.isWindows;
  final isAndroid = Platform.isAndroid;
  final steps = isWindows
      ? 'Cửa sổ "Ứng dụng mặc định" của Windows sẽ mở.\n\n'
          '1. Gõ "Kii" vào ô tìm ứng dụng (hoặc kéo tìm Kii trong danh sách) rồi bấm vào Kii.\n'
          '2. Ở mục "Trình duyệt web" (và các dòng http, https), chọn Kii.\n\n'
          'Nếu chưa thấy Kii: hãy cài Kii bằng bộ cài Kii-Setup (không phải bản Portable) rồi thử lại.'
      : isAndroid
          ? 'Trên Android: mở Cài đặt của máy → Ứng dụng → Ứng dụng mặc định → '
              'Ứng dụng trình duyệt → chọn Kii.'
          : 'Trên iPhone/iPad: mở Cài đặt của máy → kéo xuống tìm Kii → "Ứng dụng trình duyệt mặc định" → chọn Kii.';
  final go = await showDialog<bool>(
    context: context,
    builder: (d) => AlertDialog(
      icon: const Icon(Icons.open_in_browser, color: KiColors.orange, size: 36),
      title: const Text('Đặt Kii làm trình duyệt mặc định'),
      content: Text(steps),
      actions: [
        TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Đóng')),
        if (isWindows)
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Mở cài đặt Windows')),
      ],
    ),
  );
  if (go != true || !isWindows) return;
  try {
    await launchUrl(Uri.parse('ms-settings:defaultapps'));
  } catch (_) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('Không mở được Cài đặt tự động. Hãy mở Cài đặt của máy và chọn Kii làm trình duyệt mặc định.')));
    }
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
