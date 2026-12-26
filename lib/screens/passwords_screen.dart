import 'dart:convert';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../passwords/guard.dart';
import '../passwords/password_sync.dart';
import '../passwords/vault.dart';
import '../services/sync.dart';
import '../theme.dart';

/// Trình quản lý mật khẩu (giống chrome://password-manager và Cốc Cốc).
class PasswordsScreen extends StatefulWidget {
  const PasswordsScreen({super.key});

  @override
  State<PasswordsScreen> createState() => _PasswordsScreenState();
}

class _PasswordsScreenState extends State<PasswordsScreen> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _toast(String m) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  Future<void> _copy(String text, String what, {bool secret = false}) async {
    if (secret && !await PasswordGuard.verify(context, 'Xác minh để sao chép mật khẩu')) return;
    await Clipboard.setData(ClipboardData(text: text));
    _toast('Đã sao chép $what');
  }

  Future<void> _edit({PasswordEntry? e}) async {
    if (e != null && !await PasswordGuard.verify(context, 'Xác minh để sửa mật khẩu')) return;
    if (!mounted) return;
    final site = TextEditingController(text: e?.origin ?? 'https://');
    final user = TextEditingController(text: e?.username ?? '');
    final pass = TextEditingController(text: e?.password ?? '');
    final note = TextEditingController(text: e?.note ?? '');
    var hide = true;
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => StatefulBuilder(
        builder: (d, setD) => AlertDialog(
          title: Text(e == null ? 'Thêm mật khẩu' : 'Sửa mật khẩu'),
          content: SizedBox(
            width: 420,
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              TextField(
                  controller: site,
                  decoration: const InputDecoration(labelText: 'Trang web (vd https://facebook.com)')),
              TextField(
                  controller: user,
                  decoration: const InputDecoration(labelText: 'Tên người dùng / email')),
              TextField(
                controller: pass,
                obscureText: hide,
                decoration: InputDecoration(
                  labelText: 'Mật khẩu',
                  suffixIcon: Row(mainAxisSize: MainAxisSize.min, children: [
                    IconButton(
                      tooltip: 'Tạo mật khẩu mạnh',
                      icon: const Icon(Icons.auto_fix_high),
                      onPressed: () => setD(() {
                        pass.text = PasswordVault.generate();
                        hide = false;
                      }),
                    ),
                    IconButton(
                      icon: Icon(hide ? Icons.visibility : Icons.visibility_off),
                      onPressed: () => setD(() => hide = !hide),
                    ),
                  ]),
                ),
              ),
              TextField(
                  controller: note,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Ghi chú (không bắt buộc)')),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
            FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Lưu')),
          ],
        ),
      ),
    );
    final origin = originOf(site.text);
    if (ok == true) {
      if (origin == null || pass.text.isEmpty) {
        _toast('Cần địa chỉ trang (https://…) và mật khẩu');
      } else if (e == null) {
        await kiVault.upsert(
            origin: origin, username: user.text.trim(), password: pass.text, note: note.text);
      } else {
        await kiVault.update(e,
            origin: origin, username: user.text.trim(), password: pass.text, note: note.text);
      }
    }
    for (final c in [site, user, pass, note]) {
      c.dispose();
    }
  }

  Future<void> _details(PasswordEntry e) async {
    var shown = false;
    await showDialog(
      context: context,
      builder: (d) => StatefulBuilder(
        builder: (d, setD) => AlertDialog(
          title: Row(children: [
            _Favicon(e.origin),
            const SizedBox(width: 10),
            Expanded(child: Text(e.host, overflow: TextOverflow.ellipsis)),
          ]),
          content: SizedBox(
            width: 420,
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Tên người dùng'),
                subtitle: SelectableText(e.username.isEmpty ? '(không có)' : e.username),
                trailing: IconButton(
                    tooltip: 'Sao chép',
                    icon: const Icon(Icons.copy),
                    onPressed: () => _copy(e.username, 'tên người dùng')),
              ),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Mật khẩu'),
                subtitle: Text(shown ? e.password : '•' * 10,
                    style: const TextStyle(fontFamily: 'monospace')),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  IconButton(
                    tooltip: shown ? 'Ẩn' : 'Hiện mật khẩu',
                    icon: Icon(shown ? Icons.visibility_off : Icons.visibility),
                    onPressed: () async {
                      if (!shown && !await PasswordGuard.verify(context, 'Xác minh để xem mật khẩu')) {
                        return;
                      }
                      setD(() => shown = !shown);
                    },
                  ),
                  IconButton(
                      tooltip: 'Sao chép',
                      icon: const Icon(Icons.copy),
                      onPressed: () => _copy(e.password, 'mật khẩu', secret: true)),
                ]),
              ),
              if (e.note.isNotEmpty)
                ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Ghi chú'),
                    subtitle: Text(e.note)),
              ListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                title: Text(e.origin, style: Theme.of(d).textTheme.bodySmall),
              ),
            ]),
          ),
          actions: [
            TextButton.icon(
              icon: const Icon(Icons.delete_outline, color: KiColors.red),
              label: const Text('Xóa', style: TextStyle(color: KiColors.red)),
              onPressed: () async {
                Navigator.pop(d);
                await kiVault.remove(e);
                _toast('Đã xóa mật khẩu cho ${e.host}');
              },
            ),
            TextButton(
                onPressed: () {
                  Navigator.pop(d);
                  _edit(e: e);
                },
                child: const Text('Sửa')),
            FilledButton(onPressed: () => Navigator.pop(d), child: const Text('Xong')),
          ],
        ),
      ),
    );
  }

  Future<void> _import() => importPasswordsCsv(context);

  Future<void> _export() async {
    if (!await PasswordGuard.verify(context, 'Xác minh để xuất mật khẩu')) return;
    if (!mounted) return;
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        icon: const Icon(Icons.warning_amber, color: KiColors.orange),
        title: const Text('Xuất mật khẩu?'),
        content: const Text('File CSV chứa mật khẩu ở dạng chữ thường, ai mở được file đều đọc '
            'được. Hãy xóa file sau khi nhập vào trình duyệt khác.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Xuất')),
        ],
      ),
    );
    if (go != true) return;
    try {
      final uri = await FilePicker.saveFile(
        fileName: 'Kii Passwords.csv',
        bytes: Uint8List.fromList(utf8.encode('\uFEFF${kiVault.exportCsv()}')),
        mimeType: 'text/csv',
        dialogTitle: 'Lưu file mật khẩu',
      );
      if (uri != null) _toast('Đã xuất ${kiVault.passwords.length} mật khẩu');
    } catch (e) {
      _toast('Không xuất được: $e');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Trình quản lý mật khẩu'),
        actions: [
          IconButton(
              tooltip: 'Kiểm tra mật khẩu',
              icon: const Icon(Icons.health_and_safety_outlined),
              onPressed: () => Navigator.of(context)
                  .push(MaterialPageRoute(builder: (_) => const PasswordCheckupScreen()))),
          PopupMenuButton<int>(
            onSelected: (v) => v == 0 ? _import() : _export(),
            itemBuilder: (_) => const [
              PopupMenuItem(value: 0, child: Text('Nhập mật khẩu từ file CSV')),
              PopupMenuItem(value: 1, child: Text('Xuất mật khẩu ra file CSV')),
            ],
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _edit(),
        icon: const Icon(Icons.add),
        label: const Text('Thêm'),
      ),
      body: ListenableBuilder(
        listenable: Listenable.merge([kiVault, kiPwSync, _search]),
        builder: (context, _) {
          final q = _search.text.trim().toLowerCase();
          final list = kiVault.passwords
              .where((e) => q.isEmpty || e.host.contains(q) || e.username.toLowerCase().contains(q))
              .toList();
          final blocked = kiVault.blockedSites;
          return ListView(padding: const EdgeInsets.only(bottom: 88), children: [
            if (kiVault.loadError != null)
              ListTile(
                  leading: const Icon(Icons.error, color: KiColors.red),
                  title: Text(kiVault.loadError!)),
            _SyncTile(),
            SwitchListTile(
              title: const Text('Đề nghị lưu mật khẩu'),
              subtitle: const Text('Hỏi lưu khi bạn đăng nhập vào trang web'),
              value: kiVault.offerToSave,
              onChanged: kiVault.setOfferToSave,
            ),
            SwitchListTile(
              title: const Text('Tự động điền'),
              subtitle: const Text('Điền sẵn tên và mật khẩu đã lưu trên trang đăng nhập'),
              value: kiVault.autoFill,
              onChanged: kiVault.setAutoFill,
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
              child: TextField(
                controller: _search,
                decoration: InputDecoration(
                  prefixIcon: const Icon(Icons.search),
                  hintText: 'Tìm mật khẩu (${kiVault.passwords.length})',
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(24)),
                  isDense: true,
                ),
              ),
            ),
            if (list.isEmpty)
              const Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'Chưa có mật khẩu nào. Khi bạn đăng nhập một trang web, Kii sẽ hỏi lưu.\n'
                  'Hoặc dùng ⋮ → "Nhập mật khẩu từ file CSV" để chuyển từ Chrome / Cốc Cốc / Edge.',
                  textAlign: TextAlign.center,
                ),
              ),
            for (final e in list)
              ListTile(
                leading: _Favicon(e.origin),
                title: Text(e.host),
                subtitle: Text(e.username.isEmpty ? '(không có tên người dùng)' : e.username),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => _details(e),
              ),
            if (blocked.isNotEmpty) ...[
              const Divider(),
              const Padding(
                padding: EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: Text('Không bao giờ lưu cho các trang',
                    style: TextStyle(fontWeight: FontWeight.bold)),
              ),
              for (final b in blocked)
                ListTile(
                  dense: true,
                  leading: _Favicon(b.origin),
                  title: Text(b.host),
                  trailing: IconButton(
                    tooltip: 'Bỏ khỏi danh sách',
                    icon: const Icon(Icons.close),
                    onPressed: () => kiVault.remove(b),
                  ),
                ),
            ],
          ]);
        },
      ),
    );
  }
}

class _Favicon extends StatelessWidget {
  const _Favicon(this.origin);
  final String origin;

  @override
  Widget build(BuildContext context) {
    final host = Uri.tryParse(origin)?.host ?? '';
    return Image.network('https://www.google.com/s2/favicons?domain=$host&sz=32',
        width: 22,
        height: 22,
        errorBuilder: (_, __, ___) => const Icon(Icons.key, size: 22, color: KiColors.orange));
  }
}

/// Chọn file CSV mật khẩu (xuất từ Chrome, Edge, Cốc Cốc, Firefox...) và nhập vào Kii.
/// Trả về số mật khẩu đã nhập, hoặc null nếu hủy / lỗi.
Future<int?> importPasswordsCsv(BuildContext context) async {
  void toast(String m) =>
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(content: Text(m)));
  try {
    final f = await FilePicker.pickFile(
        dialogTitle: 'Chọn file mật khẩu .csv (xuất từ Chrome, Cốc Cốc, Edge, Firefox...)',
        type: FileType.custom,
        allowedExtensions: const ['csv']);
    if (f == null) return null;
    final text = utf8.decode(await f.readAsBytes(), allowMalformed: true);
    final n = await kiVault.importCsv(text);
    toast('Đã nhập $n mật khẩu. Nhớ xóa file CSV vì nó chứa mật khẩu dạng chữ thường.');
    return n;
  } catch (e) {
    toast('Không nhập được: $e');
    return null;
  }
}

/// Dòng trạng thái đồng bộ mật khẩu + bật/tắt.
class _SyncTile extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final signedIn = kiAuth.signedIn;
    final s = kiPwSync;
    final (icon, text, color) = switch (s.state) {
      _ when !signedIn => (Icons.cloud_off, 'Đăng nhập Google/Microsoft để đồng bộ mật khẩu', null),
      PwSyncState.off => (Icons.cloud_off, 'Đồng bộ mật khẩu đang tắt', null),
      PwSyncState.needsPassphrase =>
        (Icons.lock_clock, 'Cần nhập mật khẩu đồng bộ để tiếp tục', KiColors.orange),
      PwSyncState.syncing => (Icons.sync, 'Đang đồng bộ mật khẩu…', KiColors.orange),
      PwSyncState.ok => (Icons.verified_user, 'Đã đồng bộ, mã hóa đầu-cuối', Colors.green),
      PwSyncState.error => (Icons.sync_problem, 'Lỗi đồng bộ: ${s.error}', KiColors.red),
    };
    return ListTile(
      leading: Icon(icon, color: color),
      title: Text(text),
      subtitle: const Text('Chỉ bạn mở được bằng mật khẩu đồng bộ – Google/Microsoft cũng không đọc được'),
      trailing: signedIn
          ? TextButton(
              onPressed: () => showPasswordSyncSetup(context),
              child: Text(s.enabled ? 'Quản lý' : 'Bật'))
          : null,
    );
  }
}

/// Bật / mở khóa / đổi / tắt đồng bộ mật khẩu.
Future<void> showPasswordSyncSetup(BuildContext context) async {
  final s = kiPwSync;
  void toast(String m) => ScaffoldMessenger.maybeOf(context)?.showSnackBar(SnackBar(content: Text(m)));

  if (s.enabled && s.state != PwSyncState.needsPassphrase) {
    final act = await showDialog<int>(
      context: context,
      builder: (d) => SimpleDialog(title: const Text('Đồng bộ mật khẩu'), children: [
        SimpleDialogOption(onPressed: () => Navigator.pop(d, 0), child: const Text('Đồng bộ ngay')),
        SimpleDialogOption(
            onPressed: () => Navigator.pop(d, 1), child: const Text('Đổi mật khẩu đồng bộ')),
        SimpleDialogOption(
            onPressed: () => Navigator.pop(d, 2),
            child: const Text('Tắt đồng bộ mật khẩu trên máy này')),
      ]),
    );
    if (act == 0) await kiSync.syncNow();
    if (act == 2) await s.disable();
    if (act != 1 || !context.mounted) return;
    final p = await _askPassphrase(context, create: true);
    if (p == null) return;
    toast('Đang mã hóa lại…');
    await s.enableWithNewPassphrase(p);
    toast('Đã đổi mật khẩu đồng bộ. Các máy khác sẽ cần nhập mật khẩu mới.');
    return;
  }

  bool exists;
  try {
    exists = await s.remoteExists();
  } catch (e) {
    toast('Không kết nối được: $e');
    return;
  }
  if (!context.mounted) return;
  final p = await _askPassphrase(context, create: !exists);
  if (p == null) return;
  toast('Đang tạo khóa mã hóa (vài giây)…');
  try {
    if (exists) {
      final ok = await s.enableWithExistingPassphrase(p);
      toast(ok ? 'Đã bật đồng bộ mật khẩu' : 'Sai mật khẩu đồng bộ');
    } else {
      await s.enableWithNewPassphrase(p);
      toast('Đã bật đồng bộ mật khẩu');
    }
  } catch (e) {
    toast('Lỗi: $e');
  }
}

Future<String?> _askPassphrase(BuildContext context, {required bool create}) async {
  final a = TextEditingController();
  final b = TextEditingController();
  String? err;
  final r = await showDialog<String>(
    context: context,
    builder: (d) => StatefulBuilder(
      builder: (d, setD) => AlertDialog(
        icon: const Icon(Icons.enhanced_encryption, color: KiColors.orange),
        title: Text(create ? 'Đặt mật khẩu đồng bộ' : 'Nhập mật khẩu đồng bộ'),
        content: SizedBox(
          width: 420,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Text(
              create
                  ? 'Mật khẩu này dùng để mã hóa mật khẩu của bạn trước khi gửi lên '
                      'Drive/OneDrive. Nhập lại nó trên máy khác để mở. KHÔNG nên trùng mật khẩu '
                      'Gmail/Microsoft. Nếu quên, bản trên mây không khôi phục được '
                      '(mật khẩu trên máy này vẫn còn).'
                  : 'Mật khẩu của bạn đã được đồng bộ từ máy khác. Nhập mật khẩu đồng bộ '
                      'đã đặt ở máy đó.',
              style: Theme.of(d).textTheme.bodySmall,
            ),
            TextField(
                controller: a,
                obscureText: true,
                autofocus: true,
                decoration: const InputDecoration(labelText: 'Mật khẩu đồng bộ')),
            if (create)
              TextField(
                  controller: b,
                  obscureText: true,
                  decoration: const InputDecoration(labelText: 'Nhập lại')),
            if (err != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(err!, style: const TextStyle(color: KiColors.red)),
              ),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d), child: const Text('Hủy')),
          FilledButton(
            onPressed: () {
              if (a.text.length < 8) {
                setD(() => err = 'Tối thiểu 8 ký tự');
              } else if (create && a.text != b.text) {
                setD(() => err = 'Hai lần nhập không khớp');
              } else {
                Navigator.pop(d, a.text);
              }
            },
            child: const Text('OK'),
          ),
        ],
      ),
    ),
  );
  a.dispose();
  b.dispose();
  return r;
}

/// "Kiểm tra mật khẩu" (giống Password Checkup của Chrome).
class PasswordCheckupScreen extends StatefulWidget {
  const PasswordCheckupScreen({super.key});

  @override
  State<PasswordCheckupScreen> createState() => _PasswordCheckupScreenState();
}

class _PasswordCheckupScreenState extends State<PasswordCheckupScreen> {
  Map<String, int>? _breached; // id -> số lần lộ
  bool _checking = false;
  String? _error;

  Future<void> _checkBreaches() async {
    setState(() {
      _checking = true;
      _error = null;
    });
    final res = <String, int>{};
    final cache = <String, int>{};
    try {
      for (final e in kiVault.passwords) {
        final n = cache[e.password] ??= await PasswordVault.breachCount(e.password);
        if (n > 0) res[e.id] = n;
      }
    } catch (e) {
      _error = 'Không kiểm tra được: $e';
    }
    if (mounted) {
      setState(() {
        _breached = res;
        _checking = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final all = kiVault.passwords;
    final reused = kiVault.reusedIds();
    final weak = all.where((e) => PasswordVault.isWeak(e.password)).toList();
    final breached = _breached;
    Widget section(String title, IconData icon, Color color, List<PasswordEntry> items,
        String Function(PasswordEntry) sub) {
      return ExpansionTile(
        leading: Icon(icon, color: items.isEmpty ? Colors.green : color),
        title: Text('$title: ${items.length}'),
        children: [
          for (final e in items)
            ListTile(
              dense: true,
              leading: _Favicon(e.origin),
              title: Text(e.host),
              subtitle: Text(sub(e)),
            ),
        ],
      );
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Kiểm tra mật khẩu')),
      body: ListView(children: [
        ListTile(
          leading: const Icon(Icons.travel_explore),
          title: const Text('Mật khẩu bị lộ trong các vụ rò rỉ dữ liệu'),
          subtitle: Text(_error ??
              (breached == null
                  ? 'Dùng dịch vụ Have I Been Pwned: chỉ gửi 5 ký tự đầu của mã băm, '
                      'mật khẩu không rời khỏi máy.'
                  : 'Đã kiểm tra ${all.length} mật khẩu')),
          trailing: _checking
              ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2))
              : FilledButton(onPressed: _checkBreaches, child: const Text('Kiểm tra')),
        ),
        if (breached != null)
          section('Bị lộ', Icons.gpp_bad, KiColors.red,
              all.where((e) => breached.containsKey(e.id)).toList(),
              (e) => '${e.username} – lộ ${breached[e.id]} lần, nên đổi ngay'),
        section('Dùng lại ở nhiều trang', Icons.content_copy, KiColors.orange,
            all.where((e) => reused.contains(e.id)).toList(), (e) => e.username),
        section('Mật khẩu yếu', Icons.lock_open, KiColors.orange, weak,
            (e) => '${e.username} – nên dài ≥ 12 ký tự, có chữ hoa, số, ký hiệu'),
      ]),
    );
  }
}
