import 'dart:convert';
import 'dart:io' show Platform;
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../browser_state.dart';
import '../importers/browser_import.dart';
import '../theme.dart';
import 'passwords_screen.dart';

/// Nơi xuất mật khẩu trong từng trình duyệt (dán vào ô địa chỉ của trình duyệt đó).
const _passwordExport = [
  ('Google Chrome', 'chrome://password-manager/settings', 'Xuất mật khẩu → Tải tệp xuống'),
  ('Microsoft Edge', 'edge://wallet/passwords',
      'Cài đặt (⚙) → Xuất mật khẩu. Bản Edge cũ: edge://settings/passwords → ⋯ → Xuất mật khẩu'),
  ('Cốc Cốc', 'coccoc://password-manager/settings',
      'Xuất mật khẩu → Tải tệp xuống. Nếu không mở được: ⋮ → Cài đặt → Tự động điền → Mật khẩu'),
  ('Brave', 'brave://password-manager/settings', 'Xuất mật khẩu → Tải tệp xuống'),
  ('Opera', 'opera://settings/passwords', '⋯ cạnh "Mật khẩu đã lưu" → Xuất mật khẩu'),
  ('Firefox', 'about:logins', '⋯ (góc phải) → Xuất mật khẩu'),
];

/// Cách xuất file HTML dấu trang ở từng trình duyệt.
const _bookmarkExport = [
  ('Chrome, Cốc Cốc, Brave', 'Ctrl+Shift+O → ⋮ (góc phải) → Xuất dấu trang'),
  ('Microsoft Edge', 'Ctrl+Shift+O → ⋯ → Xuất mục yêu thích'),
  ('Firefox', 'Ctrl+Shift+O → Nhập và sao lưu → Xuất dấu trang ra HTML'),
  ('Safari (Mac)', 'Tệp → Xuất → Dấu trang'),
  ('Chrome / Edge trên điện thoại', 'Bật đồng bộ trên máy tính rồi xuất từ máy tính'),
];

/// Nhập dữ liệu từ trình duyệt khác (giống edge://settings/importData).
class ImportScreen extends StatefulWidget {
  const ImportScreen({super.key, required this.state});
  final BrowserState state;

  @override
  State<ImportScreen> createState() => _ImportScreenState();
}

class _ImportScreenState extends State<ImportScreen> {
  BrowserState get s => widget.state;
  late List<BrowserProfile> _profiles;
  final Map<String, int> _counts = {};
  final Map<String, String> _done = {};
  final Map<String, String> _errors = {};
  final Set<String> _busy = {};

  @override
  void initState() {
    super.initState();
    _scan();
  }

  void _scan() {
    _profiles = BrowserImport.detect(refresh: true);
    _counts.clear();
    _errors.clear();
    for (final p in _profiles) {
      BrowserImport.readBookmarks(p).then((l) {
        if (mounted) setState(() => _counts[p.id] = l.length);
      }).catchError((Object e) {
        if (mounted) setState(() => _errors[p.id] = 'Không đọc được dấu trang: $e');
      });
    }
  }

  String _profileSubtitle(BrowserProfile p) {
    final err = _errors[p.id];
    if (err != null) return err;
    final done = _done[p.id];
    if (done != null) return done;
    final n = _counts[p.id];
    return [
      if (p.hasBookmarks) n == null ? 'Đang đọc dấu trang…' : '$n dấu trang',
      if (p.hasHistory) 'có lịch sử duyệt web',
    ].join(' · ');
  }

  Future<void> _askImport(BrowserProfile p) async {
    var fav = p.hasBookmarks, hist = p.hasHistory;
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => StatefulBuilder(
        builder: (d, setD) => AlertDialog(
          title: Text('Nhập từ ${p.label}'),
          content: Column(mainAxisSize: MainAxisSize.min, children: [
            CheckboxListTile(
              value: fav,
              onChanged: p.hasBookmarks ? (v) => setD(() => fav = v ?? false) : null,
              title: const Text('Yêu thích / dấu trang'),
              subtitle: const Text('Thư mục thành Bộ sưu tập'),
            ),
            CheckboxListTile(
              value: hist,
              onChanged: p.hasHistory ? (v) => setD(() => hist = v ?? false) : null,
              title: const Text('Lịch sử duyệt web'),
              subtitle: const Text('${SqliteImport.maxHistory} trang gần nhất'),
            ),
            const ListTile(
              dense: true,
              leading: Icon(Icons.key_outlined),
              title: Text('Mật khẩu: dùng mục "Nhập mật khẩu" bên dưới (file CSV)'),
            ),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
            FilledButton(
                onPressed: fav || hist ? () => Navigator.pop(d, true) : null,
                child: const Text('Nhập')),
          ],
        ),
      ),
    );
    if (go == true) await _importProfile(p, bookmarks: fav, history: hist);
  }

  void _toast(String m) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  String _summary(({int favorites, int inCollections, int collections}) r) {
    if (r.favorites + r.inCollections == 0) return 'Không có mục mới (đã có sẵn trong Kii)';
    final parts = [
      if (r.favorites > 0) '${r.favorites} Yêu thích',
      if (r.inCollections > 0) '${r.inCollections} trang trong ${r.collections} Bộ sưu tập',
    ];
    return 'Đã nhập ${parts.join(', ')}';
  }

  Future<void> _importProfile(BrowserProfile p,
      {bool bookmarks = true, bool history = true}) async {
    setState(() => _busy.add(p.id));
    final parts = <String>[];
    final errs = <String>[];
    if (bookmarks && p.hasBookmarks) {
      try {
        parts.add(_summary(s.importBookmarks(await BrowserImport.readBookmarks(p))));
      } catch (e) {
        errs.add('Dấu trang: $e');
      }
    }
    if (history && p.hasHistory) {
      try {
        final n = s.importHistory(await BrowserImport.readHistory(p));
        parts.add('$n trang lịch sử');
      } catch (e) {
        errs.add('Lịch sử: $e');
      }
    }
    if (!mounted) return;
    setState(() {
      _busy.remove(p.id);
      if (parts.isNotEmpty) _done[p.id] = parts.join(' · ');
      if (errs.isNotEmpty) _errors[p.id] = errs.join('\n');
    });
    if (parts.isNotEmpty) s.dismissImportOffer();
  }

  Future<void> _importFile() async {
    try {
      final f = await FilePicker.pickFile(
        dialogTitle: 'Chọn file dấu trang (.html) hoặc file Bookmarks của Chrome/Edge',
      );
      if (f == null) return;
      final text = utf8.decode(await f.readAsBytes(), allowMalformed: true);
      final t = text.trimLeft();
      final items = t.startsWith('{')
          ? BrowserImport.parseChromiumBookmarks(t)
          : BrowserImport.parseNetscapeHtml(text);
      if (items.isEmpty) {
        _toast('Không tìm thấy dấu trang nào trong file này');
        return;
      }
      final r = s.importBookmarks(items);
      s.dismissImportOffer();
      _toast(_summary(r));
    } catch (e) {
      _toast('Không nhập được: $e');
    }
  }

  Future<void> _exportHtml() async {
    try {
      final uri = await FilePicker.saveFile(
        fileName: 'Kii Yeu thich.html',
        bytes: Uint8List.fromList(utf8.encode(s.exportBookmarksHtml())),
        mimeType: 'text/html',
        dialogTitle: 'Lưu Yêu thích của Kii',
      );
      if (uri != null) _toast('Đã xuất Yêu thích và Bộ sưu tập ra file HTML');
    } catch (e) {
      _toast('Không xuất được: $e');
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final small = theme.textTheme.bodySmall;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Nhập dữ liệu trình duyệt'),
        actions: [
          if (Platform.isWindows)
            IconButton(
                tooltip: 'Tìm lại',
                icon: const Icon(Icons.refresh),
                onPressed: () => setState(_scan)),
        ],
      ),
      body: ListView(padding: const EdgeInsets.only(bottom: 24), children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Text(
            'Chuyển Yêu thích (dấu trang) và mật khẩu từ Chrome, Edge, Cốc Cốc, Firefox… sang Kii. '
            'Dấu trang ở thanh dấu trang / gốc vào Yêu thích; mỗi thư mục trở thành một Bộ sưu tập '
            'cùng tên. Mục đã có trong Kii được bỏ qua, nên nhập lại nhiều lần cũng không bị trùng.',
            style: small,
          ),
        ),

        // ------------------------------------------------ tự tìm trên máy
        if (Platform.isWindows) ...[
          if (_profiles.isNotEmpty)
            Card(
              margin: const EdgeInsets.fromLTRB(12, 8, 12, 4),
              color: KiColors.orange.withValues(alpha: 0.12),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    const Icon(Icons.auto_awesome, color: KiColors.orange),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text('Nhập tất cả bằng một chạm',
                          style: Theme.of(context).textTheme.titleMedium),
                    ),
                  ]),
                  const SizedBox(height: 6),
                  Text(
                    'Nhập Yêu thích và lịch sử từ tất cả ${_profiles.length} hồ sơ trình duyệt tìm thấy. '
                    'Mật khẩu làm ở bước riêng bên dưới (Chrome/Edge/Cốc Cốc mã hóa, cần xuất CSV).',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  const SizedBox(height: 10),
                  Align(
                    alignment: Alignment.centerRight,
                    child: FilledButton.icon(
                      icon: const Icon(Icons.download_done),
                      label: const Text('Nhập tất cả'),
                      onPressed: () async {
                        await runOneTapImport(context, s, offerPasswords: false);
                        if (mounted) setState(_scan);
                      },
                    ),
                  ),
                ]),
              ),
            ),
          const _Header('Nhập riêng từng trình duyệt'),
          if (_profiles.isEmpty)
            const ListTile(
              leading: Icon(Icons.search_off),
              title: Text('Không tìm thấy Chrome, Edge, Cốc Cốc, Firefox, Brave, Opera, Vivaldi'),
              subtitle: Text('Dùng "Nhập từ file" bên dưới.'),
            ),
          for (final p in _profiles)
            Card(
              margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: ListTile(
                leading: _BrowserIcon(p.browser),
                title: Text(p.label),
                subtitle: Text(_profileSubtitle(p)),
                trailing: _busy.contains(p.id)
                    ? const SizedBox(
                        width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2))
                    : _done.containsKey(p.id)
                        ? const Icon(Icons.check_circle, color: Colors.green)
                        : FilledButton.tonal(
                            onPressed: () => _askImport(p),
                            child: const Text('Nhập…'),
                          ),
              ),
            ),
          if (_profiles.length > 1)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
              child: OutlinedButton.icon(
                icon: const Icon(Icons.download_done),
                label: const Text('Nhập Yêu thích và lịch sử từ tất cả'),
                onPressed: () async {
                  for (final p in _profiles) {
                    if (!_done.containsKey(p.id)) await _importProfile(p);
                  }
                },
              ),
            ),
        ],

        // ------------------------------------------------ từ file
        const _Header('Nhập Yêu thích từ file'),
        ListTile(
          leading: const Icon(Icons.upload_file, color: KiColors.orange),
          title: const Text('Chọn file dấu trang'),
          subtitle: const Text('File .html xuất từ mọi trình duyệt, hoặc file "Bookmarks" '
              'chép từ thư mục hồ sơ Chrome/Edge/Cốc Cốc'),
          onTap: _importFile,
        ),
        ExpansionTile(
          leading: const Icon(Icons.help_outline),
          title: const Text('Cách xuất file dấu trang'),
          children: [
            for (final b in _bookmarkExport)
              ListTile(dense: true, title: Text(b.$1), subtitle: Text(b.$2)),
          ],
        ),

        // ------------------------------------------------ mật khẩu
        const _Header('Nhập mật khẩu'),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 4),
          child: Text(
            'Chrome, Edge và Cốc Cốc khóa mật khẩu bằng khóa riêng của chúng nên trình duyệt khác '
            'không đọc thẳng được. Cách an toàn (Chrome cũng dùng): xuất file CSV từ trình duyệt cũ '
            'rồi chọn file đó ở đây.\n'
            '1. Bấm 📋 để sao chép địa chỉ, dán vào ô địa chỉ của trình duyệt cũ rồi Enter.\n'
            '2. Làm theo hướng dẫn để xuất file .csv (thường phải nhập mã PIN Windows).\n'
            '3. Bấm "Chọn file CSV mật khẩu". Xong thì XÓA file CSV.',
            style: small,
          ),
        ),
        for (final b in _passwordExport)
          ListTile(
            dense: true,
            leading: _BrowserIcon(b.$1),
            title: Text(b.$1),
            subtitle: Text('${b.$2}\n${b.$3}'),
            isThreeLine: true,
            trailing: IconButton(
              tooltip: 'Sao chép địa chỉ',
              icon: const Icon(Icons.copy),
              onPressed: () {
                Clipboard.setData(ClipboardData(text: b.$2));
                _toast('Đã sao chép ${b.$2} – dán vào ô địa chỉ của ${b.$1}');
              },
            ),
          ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: FilledButton.icon(
            icon: const Icon(Icons.key),
            label: const Text('Chọn file CSV mật khẩu'),
            onPressed: () async {
              final n = await importPasswordsCsv(context);
              if (n != null && n > 0) s.dismissImportOffer();
            },
          ),
        ),

        // ------------------------------------------------ xuất từ Kii
        const _Header('Chuyển từ Kii sang trình duyệt khác'),
        ListTile(
          leading: const Icon(Icons.ios_share),
          title: const Text('Xuất Yêu thích ra file HTML'),
          subtitle: Text('${s.bookmarks.length} Yêu thích, ${s.collections.length} Bộ sưu tập – '
              'nhập được vào Chrome, Edge, Cốc Cốc, Firefox'),
          onTap: _exportHtml,
        ),
        ListTile(
          leading: const Icon(Icons.key_outlined),
          title: const Text('Xuất mật khẩu ra file CSV'),
          subtitle: const Text('Trong Trình quản lý mật khẩu → ⋮ → Xuất'),
          onTap: () => Navigator.of(context)
              .push(MaterialPageRoute(builder: (_) => const PasswordsScreen())),
        ),
      ]),
    );
  }
}

/// Lần đầu mở Kii trên Windows: quét offline xem máy đã cài trình duyệt nào, rồi HỎI có mang
/// Yêu thích + lịch sử sang Kii không. Chỉ hiện một lần; sau đó nhập qua Cài đặt → Nhập dữ liệu.
Future<void> maybeShowFirstRunImport(BuildContext context, BrowserState state) async {
  if (!state.firstRunImportPending) return;
  state.markImportDialogShown(); // đánh dấu đã hỏi, không hỏi lại ở lần mở sau
  final profiles = BrowserImport.detect(refresh: true);
  if (profiles.isEmpty) return; // máy chưa cài trình duyệt nào khác -> không làm phiền
  if (!context.mounted) return;
  final names = {for (final p in profiles) p.browser}.toList();
  final choice = await showDialog<String>(
    context: context,
    builder: (d) => AlertDialog(
      icon: const Icon(Icons.move_down, color: KiColors.orange, size: 40),
      title: const Text('Mang dữ liệu sang Kii?'),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Kii thấy trên máy đã cài: ${names.join(', ')}.'),
        const SizedBox(height: 10),
        const Text('Bạn có muốn mang Yêu thích và lịch sử duyệt web sang Kii không? '
            'Mọi thứ chép ngay trên máy (offline), không gửi đi đâu.'),
        const SizedBox(height: 8),
        Text('Mật khẩu làm ở bước riêng (Chrome/Edge/Cốc Cốc mã hóa, cần xuất file).',
            style: Theme.of(d).textTheme.bodySmall),
      ]),
      actionsOverflowButtonSpacing: 6,
      actions: [
        TextButton(onPressed: () => Navigator.pop(d, 'later'), child: const Text('Để sau')),
        TextButton(onPressed: () => Navigator.pop(d, 'choose'), child: const Text('Chọn trình duyệt…')),
        FilledButton(onPressed: () => Navigator.pop(d, 'all'), child: const Text('Mang tất cả sang')),
      ],
    ),
  );
  if (!context.mounted) return;
  if (choice == 'all') {
    await runOneTapImport(context, state);
  } else if (choice == 'choose') {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => ImportScreen(state: state)));
  }
  // 'later' / đóng hộp: không làm gì; thẻ ở trang thẻ mới và Cài đặt → Nhập dữ liệu vẫn còn.
}

/// Nhập tất cả bằng một chạm: tìm mọi trình duyệt và nhập Yêu thích + lịch sử.
/// Trả về true nếu đã nhập được gì đó. Dùng chung cho trang thẻ mới và màn hình Nhập dữ liệu.
Future<bool> runOneTapImport(BuildContext context, BrowserState state,
    {bool offerPasswords = true}) async {
  if (!Platform.isWindows) return false;
  final messenger = ScaffoldMessenger.maybeOf(context);
  final nav = Navigator.of(context);
  final progress = ValueNotifier<String>('Đang tìm trình duyệt…');
  // Hộp tiến trình (không cho tắt giữa chừng).
  showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (d) => AlertDialog(
      content: Row(children: [
        const SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2)),
        const SizedBox(width: 16),
        Expanded(
          child: ValueListenableBuilder<String>(
            valueListenable: progress,
            builder: (_, v, __) => Text(v, maxLines: 2, overflow: TextOverflow.ellipsis),
          ),
        ),
      ]),
    ),
  );
  ({int profiles, int favorites, int collections, int history, List<String> errors}) r;
  try {
    r = await state.importEverything(
        onProgress: (b) => progress.value = 'Đang nhập từ $b…');
  } catch (e) {
    if (nav.canPop()) nav.pop();
    messenger?.showSnackBar(SnackBar(content: Text('Không nhập được: $e')));
    return false;
  }
  if (nav.canPop()) nav.pop(); // đóng hộp tiến trình
  if (!context.mounted) return r.favorites + r.history > 0;

  if (r.profiles == 0) {
    messenger?.showSnackBar(const SnackBar(
        content: Text('Không tìm thấy trình duyệt nào khác trên máy này.')));
    return false;
  }
  final lines = <String>[
    r.favorites > 0 ? '• ${r.favorites} Yêu thích' : '• Không có Yêu thích mới',
    r.history > 0 ? '• ${r.history} trang lịch sử' : '• Không có lịch sử mới',
  ];
  await showDialog<void>(
    context: context,
    builder: (d) => AlertDialog(
      icon: const Icon(Icons.check_circle, color: Colors.green, size: 40),
      title: const Text('Đã nhập xong'),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('Từ ${r.profiles} hồ sơ trình duyệt:'),
        const SizedBox(height: 8),
        for (final l in lines) Text(l),
        if (r.errors.isNotEmpty) ...[
          const SizedBox(height: 8),
          Text(r.errors.join('\n'),
              style: TextStyle(color: Theme.of(d).colorScheme.error, fontSize: 12)),
        ],
        const SizedBox(height: 12),
        const Divider(),
        const Text('Mật khẩu', style: TextStyle(fontWeight: FontWeight.bold)),
        const SizedBox(height: 4),
        const Text(
          'Chrome, Edge và Cốc Cốc mã hóa mật khẩu nên Kii không thể tự đọc (giống lý do bạn phải '
          'nhập mã PIN khi xuất). Bấm "Nhập mật khẩu" để làm bước còn lại: xuất file CSV rồi chọn nó.',
          style: TextStyle(fontSize: 13),
        ),
      ]),
      actions: [
        if (offerPasswords)
          TextButton(
            onPressed: () {
              Navigator.pop(d);
              nav.push(MaterialPageRoute(builder: (_) => ImportScreen(state: state)));
            },
            child: const Text('Nhập mật khẩu'),
          ),
        FilledButton(onPressed: () => Navigator.pop(d), child: const Text('Xong')),
      ],
    ),
  );
  return r.favorites + r.history > 0;
}

class _Header extends StatelessWidget {
  const _Header(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 20, 16, 6),
        child: Text(text,
            style: Theme.of(context)
                .textTheme
                .titleSmall
                ?.copyWith(color: KiColors.orange, fontWeight: FontWeight.bold)),
      );
}

/// Biểu tượng trình duyệt lấy từ trang chủ của nó (không kèm logo trong mã nguồn).
class _BrowserIcon extends StatelessWidget {
  const _BrowserIcon(this.browser);
  final String browser;

  static const _sites = {
    'Google Chrome': 'google.com/chrome',
    'Microsoft Edge': 'microsoft.com/edge',
    'Cốc Cốc': 'coccoc.com',
    'Brave': 'brave.com',
    'Vivaldi': 'vivaldi.com',
    'Chromium': 'chromium.org',
    'Opera': 'opera.com',
    'Opera GX': 'opera.com',
    'Firefox': 'firefox.com',
  };

  @override
  Widget build(BuildContext context) {
    final site = _sites[browser];
    const fallback = Icon(Icons.public, color: KiColors.orange);
    if (site == null) return fallback;
    return Image.network('https://www.google.com/s2/favicons?domain=$site&sz=64',
        width: 28, height: 28, errorBuilder: (_, __, ___) => fallback);
  }
}
