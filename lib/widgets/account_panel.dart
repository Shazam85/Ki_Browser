import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../passwords/password_sync.dart';
import '../screens/passwords_screen.dart';
import '../services/auth.dart';
import '../services/sync.dart';
import '../theme.dart';

String _ago(DateTime t) {
  final d = DateTime.now().difference(t);
  if (d.inMinutes < 1) return 'vừa xong';
  if (d.inHours < 1) return '${d.inMinutes} phút trước';
  if (d.inDays < 1) return '${d.inHours} giờ trước';
  return '${t.day}/${t.month}/${t.year}';
}

/// Ảnh đại diện tài khoản (hoặc chữ cái đầu / biểu tượng khi chưa đăng nhập).
class AccountAvatar extends StatelessWidget {
  const AccountAvatar({super.key, this.radius = 14});
  final double radius;

  @override
  Widget build(BuildContext context) {
    final a = kiAuth.account;
    if (a == null) {
      return CircleAvatar(
        radius: radius,
        backgroundColor: Theme.of(context).colorScheme.surfaceContainerHighest,
        child: Icon(Icons.person_outline, size: radius * 1.3),
      );
    }
    final pic = a.picture;
    final src = a.name.isNotEmpty ? a.name : a.email;
    final letter = src.isEmpty ? '?' : src.substring(0, 1).toUpperCase();
    return CircleAvatar(
      radius: radius,
      backgroundColor: a.provider == AuthProvider.google ? KiColors.red : KiColors.blue,
      foregroundImage: pic == null ? null : NetworkImage(pic),
      onForegroundImageError: pic == null ? null : (_, __) {},
      child: Text(letter,
          style: TextStyle(color: Colors.white, fontSize: radius, fontWeight: FontWeight.bold)),
    );
  }
}

/// Nút hồ sơ trên thanh công cụ (giống Edge/Chrome).
class ProfileButton extends StatelessWidget {
  const ProfileButton({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: Listenable.merge([kiAuth, kiSync]),
      builder: (context, _) {
        final a = kiAuth.account;
        final syncing = kiSync.status == SyncStatus.syncing;
        final err = kiSync.status == SyncStatus.error;
        return IconButton(
          tooltip: a == null ? 'Đăng nhập để đồng bộ' : '${a.name}\n${a.email}',
          onPressed: () => showAccountDialog(context, state),
          icon: Stack(clipBehavior: Clip.none, children: [
            const AccountAvatar(),
            if (syncing || err)
              Positioned(
                right: -3,
                bottom: -3,
                child: Icon(err ? Icons.error : Icons.sync,
                    size: 13, color: err ? KiColors.red : KiColors.orange),
              ),
          ]),
        );
      },
    );
  }
}

Future<void> showAccountDialog(BuildContext context, BrowserState state) => showDialog(
      context: context,
      builder: (ctx) => Dialog(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(8),
            child: AccountPanel(state: state),
          ),
        ),
      ),
    );

/// Đăng nhập Google / Microsoft và trạng thái đồng bộ.
class AccountPanel extends StatefulWidget {
  const AccountPanel({super.key, required this.state});
  final BrowserState state;

  @override
  State<AccountPanel> createState() => _AccountPanelState();
}

class _AccountPanelState extends State<AccountPanel> {
  AuthProvider? _busy;

  Future<void> _signIn(AuthProvider p) async {
    setState(() => _busy = p);
    try {
      await kiAuth.signIn(p);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(content: Text('$e')));
        showDialog(
          context: context,
          builder: (d) => AlertDialog(
            title: const Text('Chưa đăng nhập được'),
            content: Text('$e'),
            actions: [TextButton(onPressed: () => Navigator.pop(d), child: const Text('OK'))],
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _signOut() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: const Text('Đăng xuất?'),
        content: const Text(
            'Kii ngừng đồng bộ. Dữ liệu trên máy này và bản lưu trên Drive/OneDrive vẫn được giữ nguyên.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Đăng xuất')),
        ],
      ),
    );
    if (ok == true) await kiAuth.signOut();
  }

  Widget _providerButton(AuthProvider p) {
    final configured = OAuthConfig.configured(p);
    final busy = _busy == p;
    final color = p == AuthProvider.google ? KiColors.red : KiColors.blue;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: OutlinedButton.icon(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size.fromHeight(46),
          foregroundColor: color,
        ),
        onPressed: _busy != null ? null : () => _signIn(p),
        icon: busy
            ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
            : Icon(p == AuthProvider.google ? Icons.g_mobiledata : Icons.window, size: 26),
        label: Text(busy
            ? 'Đang chờ bạn đăng nhập trong trình duyệt…'
            : 'Đăng nhập bằng ${p == AuthProvider.google ? 'Google (Gmail)' : 'Microsoft (Outlook/Hotmail)'}'
                '${configured ? '' : ' – chưa cấu hình'}'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListenableBuilder(
      listenable: Listenable.merge([kiAuth, kiSync, widget.state]),
      builder: (context, _) {
        final a = kiAuth.account;
        if (a == null) {
          return Padding(
            padding: const EdgeInsets.all(12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [
                const AccountAvatar(radius: 22),
                const SizedBox(width: 12),
                Expanded(child: Text('Đăng nhập Kii', style: theme.textTheme.titleMedium)),
              ]),
              const SizedBox(height: 10),
              Text(
                'Đồng bộ Yêu thích, thanh Yêu thích, liên kết nhanh, Bộ sưu tập, thanh bên, '
                'ảnh nền, cài đặt và mật khẩu (mã hóa đầu-cuối) giữa các máy. Dữ liệu được lưu trong thư mục riêng của Kii '
                'trên Google Drive hoặc OneDrive của chính bạn.',
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 12),
              _providerButton(AuthProvider.google),
              _providerButton(AuthProvider.microsoft),
              if (!OAuthConfig.configured(AuthProvider.google) ||
                  !OAuthConfig.configured(AuthProvider.microsoft))
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(
                    '"Chưa cấu hình": cần tạo mã ứng dụng miễn phí tại Google Cloud / Microsoft '
                    'Entra rồi thêm vào GitHub Secrets – xem HUONG_DAN_DANG_NHAP.md.',
                    style: theme.textTheme.bodySmall?.copyWith(color: theme.hintColor),
                  ),
                ),
            ]),
          );
        }

        final st = kiSync.status;
        final statusText = switch (st) {
          SyncStatus.syncing => 'Đang đồng bộ…',
          SyncStatus.error => 'Lỗi đồng bộ: ${kiSync.error}',
          SyncStatus.ok => 'Đã đồng bộ ${kiSync.lastSync == null ? '' : _ago(kiSync.lastSync!)}',
          SyncStatus.off => 'Đồng bộ đang tắt',
        };
        return Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              const AccountAvatar(radius: 24),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(a.name, style: theme.textTheme.titleMedium),
                  Text(a.email, style: theme.textTheme.bodySmall),
                  Text('Tài khoản ${a.provider.label}',
                      style: theme.textTheme.labelSmall?.copyWith(color: theme.hintColor)),
                ]),
              ),
            ]),
            const SizedBox(height: 12),
            Row(children: [
              Icon(
                switch (st) {
                  SyncStatus.syncing => Icons.sync,
                  SyncStatus.error => Icons.sync_problem,
                  _ => Icons.cloud_done_outlined,
                },
                color: st == SyncStatus.error ? KiColors.red : Colors.green,
                size: 20,
              ),
              const SizedBox(width: 8),
              Expanded(child: Text(statusText, style: theme.textTheme.bodySmall)),
            ]),
            ListenableBuilder(
              listenable: kiPwSync,
              builder: (context, _) => ListTile(
                contentPadding: EdgeInsets.zero,
                leading: Icon(Icons.key,
                    color: kiPwSync.state == PwSyncState.needsPassphrase
                        ? KiColors.orange
                        : (kiPwSync.enabled ? Colors.green : null)),
                title: const Text('Đồng bộ mật khẩu (mã hóa đầu-cuối)'),
                subtitle: Text(switch (kiPwSync.state) {
                  PwSyncState.off => 'Đang tắt – bấm để bật',
                  PwSyncState.needsPassphrase => 'Cần nhập mật khẩu đồng bộ',
                  PwSyncState.syncing => 'Đang đồng bộ…',
                  PwSyncState.ok => 'Đang bật',
                  PwSyncState.error => 'Lỗi: ${kiPwSync.error}',
                }),
                onTap: () => showPasswordSyncSetup(context),
              ),
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Đồng bộ cả lịch sử duyệt web'),
              subtitle: const Text('500 trang gần nhất. Tab InPrivate không bao giờ được lưu.'),
              value: widget.state.syncHistory,
              onChanged: widget.state.setSyncHistory,
            ),
            Row(children: [
              Expanded(
                child: FilledButton.icon(
                  onPressed: st == SyncStatus.syncing ? null : kiSync.syncNow,
                  icon: const Icon(Icons.sync),
                  label: const Text('Đồng bộ ngay'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: _signOut,
                  icon: const Icon(Icons.logout),
                  label: const Text('Đăng xuất'),
                ),
              ),
            ]),
          ]),
        );
      },
    );
  }
}
