import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../extensions/extensions.dart';
import '../theme.dart';

/// Quản lý tiện ích Chrome / Edge (giống edge://extensions) – chỉ trên Windows.
class ExtensionsScreen extends StatefulWidget {
  const ExtensionsScreen({super.key, required this.onOpen});

  /// Mở một trang (trang cài đặt / cửa sổ của tiện ích, cửa hàng) trong tab mới.
  final ValueChanged<String> onOpen;

  @override
  State<ExtensionsScreen> createState() => _ExtensionsScreenState();
}

class _ExtensionsScreenState extends State<ExtensionsScreen> {
  final _link = TextEditingController();
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    kiExtensions.refresh();
  }

  @override
  void dispose() {
    _link.dispose();
    super.dispose();
  }

  void _toast(String m) => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(m)));

  Future<void> _run(Future<KiExtension> Function() job) async {
    setState(() => _busy = true);
    try {
      final e = await job();
      _toast('Đã cài "${e.name}". Tải lại trang để tiện ích bắt đầu chạy.');
      _link.clear();
    } catch (e) {
      _toast('$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final small = Theme.of(context).textTheme.bodySmall;
    return Scaffold(
      appBar: AppBar(title: const Text('Tiện ích')),
      body: !KiExtensions.supported
          ? const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text('Tiện ích Chrome/Edge hiện chỉ dùng được trên Kii cho Windows.',
                    textAlign: TextAlign.center),
              ),
            )
          : ListenableBuilder(
              listenable: kiExtensions,
              builder: (context, _) => ListView(padding: const EdgeInsets.only(bottom: 24), children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
                  child: Text(
                    'Cài tiện ích từ Chrome Web Store hoặc Microsoft Edge Add-ons: mở trang tiện ích, sao chép '
                    'địa chỉ rồi dán vào ô dưới. Phần lớn tiện ích chạy trên trang web (chặn quảng cáo, '
                    'chế độ tối, dịch, Mailtrack trên Gmail…) dùng được. Kii chưa có nút tiện ích trên thanh '
                    'công cụ: dùng nút "Mở" bên dưới để mở cửa sổ của tiện ích trong một tab.',
                    style: small,
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  child: Row(children: [
                    Expanded(
                      child: TextField(
                        controller: _link,
                        enabled: !_busy,
                        decoration: const InputDecoration(
                          labelText: 'Link tiện ích (Chrome Web Store / Edge Add-ons)',
                          hintText: 'https://chromewebstore.google.com/detail/…',
                          border: OutlineInputBorder(),
                          isDense: true,
                        ),
                        onSubmitted: (v) => _run(() => kiExtensions.installFromStore(v)),
                      ),
                    ),
                    const SizedBox(width: 8),
                    _busy
                        ? const SizedBox(
                            width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 2))
                        : FilledButton(
                            onPressed: () => _run(() => kiExtensions.installFromStore(_link.text)),
                            child: const Text('Cài đặt'),
                          ),
                  ]),
                ),
                Wrap(spacing: 8, children: [
                  const SizedBox(width: 8),
                  TextButton.icon(
                    icon: const Icon(Icons.storefront_outlined),
                    label: const Text('Chrome Web Store'),
                    onPressed: () {
                      Navigator.pop(context);
                      widget.onOpen('https://chromewebstore.google.com/');
                    },
                  ),
                  TextButton.icon(
                    icon: const Icon(Icons.storefront_outlined),
                    label: const Text('Edge Add-ons'),
                    onPressed: () {
                      Navigator.pop(context);
                      widget.onOpen('https://microsoftedge.microsoft.com/addons');
                    },
                  ),
                  TextButton.icon(
                    icon: const Icon(Icons.folder_open),
                    label: const Text('Nạp thư mục đã giải nén'),
                    onPressed: _busy
                        ? null
                        : () async {
                            final uri = await FilePicker.pickDirectory(
                                dialogTitle: 'Chọn thư mục tiện ích (có file manifest.json)');
                            if (uri == null) return;
                            await _run(() => kiExtensions.addFolder(uri.toFilePath()));
                          },
                  ),
                ]),
                const Divider(),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 4, 16, 4),
                  child: Text('Đề xuất', style: Theme.of(context).textTheme.titleSmall),
                ),
                for (final r in kiRecommendedExtensions)
                  ListTile(
                    leading: const Icon(Icons.extension_outlined, color: KiColors.orange),
                    title: Text(r.name),
                    subtitle: Text(r.desc),
                    trailing: kiExtensions.items.any((e) => e.name.toLowerCase().startsWith(r.name.toLowerCase()))
                        ? const Icon(Icons.check_circle, color: Colors.green)
                        : OutlinedButton(
                            onPressed: _busy ? null : () => _run(() => kiExtensions.installFromStore(kiStoreLink(r.id))),
                            child: const Text('Cài'),
                          ),
                  ),
                const Divider(),
                if (kiExtensions.items.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(24),
                    child: Text('Chưa cài tiện ích nào.', textAlign: TextAlign.center),
                  ),
                for (final e in kiExtensions.items)
                  Card(
                    margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                    child: Column(children: [
                      SwitchListTile(
                        secondary: const Icon(Icons.extension, color: KiColors.orange),
                        title: Text(e.name),
                        subtitle: Text([if (e.version.isNotEmpty) 'Phiên bản ${e.version}', e.id].join(' · '),
                            style: small),
                        value: e.enabled,
                        onChanged: (v) => kiExtensions.setEnabled(e, v).catchError((Object err) => _toast('$err')),
                      ),
                      Row(mainAxisAlignment: MainAxisAlignment.end, children: [
                        if (e.popupUrl != null)
                          TextButton(
                            onPressed: () {
                              Navigator.pop(context);
                              widget.onOpen(e.popupUrl!);
                            },
                            child: const Text('Mở'),
                          ),
                        if (e.optionsUrl != null)
                          TextButton(
                            onPressed: () {
                              Navigator.pop(context);
                              widget.onOpen(e.optionsUrl!);
                            },
                            child: const Text('Cài đặt tiện ích'),
                          ),
                        TextButton(
                          onPressed: () async {
                            final ok = await showDialog<bool>(
                              context: context,
                              builder: (d) => AlertDialog(
                                title: Text('Gỡ "${e.name}"?'),
                                actions: [
                                  TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
                                  FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Gỡ')),
                                ],
                              ),
                            );
                            if (ok == true) {
                              await kiExtensions.remove(e).catchError((Object err) => _toast('$err'));
                            }
                          },
                          child: const Text('Gỡ', style: TextStyle(color: KiColors.red)),
                        ),
                        const SizedBox(width: 8),
                      ]),
                    ]),
                  ),
              ]),
            ),
    );
  }
}
