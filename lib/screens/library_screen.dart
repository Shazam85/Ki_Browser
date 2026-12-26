import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';

/// Yêu thích • Lịch sử • Bộ sưu tập. Trả về URL được chọn qua Navigator.pop.
class LibraryScreen extends StatelessWidget {
  const LibraryScreen({super.key, required this.state, this.initialTab = 0});
  final BrowserState state;
  final int initialTab;

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 4,
      initialIndex: initialTab,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Thư viện'),
          bottom: const TabBar(
            indicatorColor: KiColors.orange,
            tabs: [
              Tab(icon: Icon(Icons.star_border), text: 'Yêu thích'),
              Tab(icon: Icon(Icons.history), text: 'Lịch sử'),
              Tab(icon: Icon(Icons.collections_bookmark_outlined), text: 'Bộ sưu tập'),
              Tab(icon: Icon(Icons.devices_other), text: 'Thiết bị khác'),
            ],
          ),
        ),
        body: ListenableBuilder(
          listenable: state,
          builder: (context, _) => TabBarView(children: [
            _PageList(
              pages: state.bookmarks,
              empty: 'Chưa có trang yêu thích. Nhấn ☆ trên thanh địa chỉ để thêm.',
              onDelete: state.removeBookmark,
            ),
            _PageList(
              pages: state.history,
              empty: 'Lịch sử trống.',
              onDelete: state.removeHistory,
              showTime: true,
            ),
            _Collections(state: state),
            _OtherDevices(state: state),
          ]),
        ),
      ),
    );
  }
}

class _PageList extends StatelessWidget {
  const _PageList({
    required this.pages,
    required this.empty,
    required this.onDelete,
    this.showTime = false,
  });

  final List<SavedPage> pages;
  final String empty;
  final ValueChanged<SavedPage> onDelete;
  final bool showTime;

  @override
  Widget build(BuildContext context) {
    if (pages.isEmpty) {
      return Center(
          child: Padding(
              padding: const EdgeInsets.all(32),
              child: Text(empty, textAlign: TextAlign.center)));
    }
    return ListView.builder(
      itemCount: pages.length,
      itemBuilder: (context, i) => _PageTile(
        page: pages[i],
        subtitle: showTime ? _fmt(pages[i].time) : null,
        onDelete: () => onDelete(pages[i]),
      ),
    );
  }

  static String _fmt(DateTime d) =>
      '${d.day.toString().padLeft(2, '0')}/${d.month.toString().padLeft(2, '0')} '
      '${d.hour.toString().padLeft(2, '0')}:${d.minute.toString().padLeft(2, '0')}';
}

class _PageTile extends StatelessWidget {
  const _PageTile({required this.page, required this.onDelete, this.subtitle});
  final SavedPage page;
  final VoidCallback onDelete;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    final host = Uri.tryParse(page.url)?.host ?? page.url;
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: KiColors.orange.withValues(alpha: 0.15),
        child: Text(host.isEmpty ? '?' : host.replaceFirst('www.', '')[0].toUpperCase(),
            style: const TextStyle(color: KiColors.orange, fontWeight: FontWeight.bold)),
      ),
      title: Text(page.title.isEmpty ? page.url : page.title,
          maxLines: 1, overflow: TextOverflow.ellipsis),
      subtitle: Text(subtitle == null ? host : '$subtitle • $host',
          maxLines: 1, overflow: TextOverflow.ellipsis),
      trailing: IconButton(icon: const Icon(Icons.delete_outline), onPressed: onDelete),
      onTap: () => Navigator.pop(context, page.url),
    );
  }
}

class _Collections extends StatelessWidget {
  const _Collections({required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    final names = state.collections.keys.toList();
    if (names.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(32),
          child: Text(
            'Bộ sưu tập giúp bạn gom các trang theo chủ đề (mua sắm, học tập, du lịch…).\n'
            'Mở menu ⋯ → "Thêm vào bộ sưu tập".',
            textAlign: TextAlign.center,
          ),
        ),
      );
    }
    return ListView(children: [
      for (final name in names)
        ExpansionTile(
          leading: const Icon(Icons.collections_bookmark, color: KiColors.orange),
          title: Text(name),
          subtitle: Text('${state.collections[name]!.length} mục'),
          trailing: IconButton(
            icon: const Icon(Icons.delete_outline),
            onPressed: () => state.deleteCollection(name),
          ),
          children: [
            for (final p in state.collections[name]!)
              _PageTile(page: p, onDelete: () => state.removeFromCollection(name, p)),
          ],
        ),
    ]);
  }
}


/// "Tab từ thiết bị khác" (giống Chrome): tab đang mở trên máy khác cùng tài khoản.
class _OtherDevices extends StatelessWidget {
  const _OtherDevices({required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    final devices = state.remoteDevices.entries.toList()
      ..sort((a, b) => ((b.value['t'] as num?) ?? 0).compareTo((a.value['t'] as num?) ?? 0));
    if (devices.isEmpty) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'Đăng nhập cùng tài khoản Google/Microsoft trên máy khác để thấy các tab đang mở ở đó.\n'
            'Tab được cập nhật mỗi khi Kii đồng bộ (khoảng 10 phút một lần).',
            textAlign: TextAlign.center,
          ),
        ),
      );
    }
    return ListView(children: [
      for (final d in devices) ...[
        ListTile(
          leading: Icon(
            '${d.value['n']}'.startsWith('Windows') ? Icons.laptop_windows : Icons.phone_android,
            color: KiColors.orange,
          ),
          title: Text('${d.value['n'] ?? 'Thiết bị'}', style: const TextStyle(fontWeight: FontWeight.bold)),
          subtitle: Text('Cập nhật ${_when((d.value['t'] as num?)?.toInt() ?? 0)}'),
        ),
        for (final t in (d.value['tabs'] as List? ?? const []))
          if (t is Map)
            ListTile(
              dense: true,
              contentPadding: const EdgeInsets.only(left: 56, right: 16),
              title: Text('${t['t'] ?? t['u']}', maxLines: 1, overflow: TextOverflow.ellipsis),
              subtitle: Text('${t['u']}', maxLines: 1, overflow: TextOverflow.ellipsis),
              onTap: () => Navigator.of(context).pop('${t['u']}'),
            ),
        const Divider(),
      ],
    ]);
  }

  static String _when(int ms) {
    final d = DateTime.now().difference(DateTime.fromMillisecondsSinceEpoch(ms));
    if (d.inMinutes < 1) return 'vừa xong';
    if (d.inHours < 1) return '${d.inMinutes} phút trước';
    if (d.inDays < 1) return '${d.inHours} giờ trước';
    return '${d.inDays} ngày trước';
  }
}
