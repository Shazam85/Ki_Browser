import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';

/// Hộp chỉnh nhóm tab (giống bong bóng nhóm của Chrome): tên, màu, tab mới, tách nhóm, đóng nhóm.
Future<void> showTabGroupEditor(BuildContext context, BrowserState s, TabGroup g) async {
  final name = TextEditingController(text: g.name);
  var color = g.color;
  final action = await showDialog<String>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setD) => AlertDialog(
        title: const Text('Nhóm tab'),
        content: SizedBox(
          width: 340,
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            TextField(
              controller: name,
              autofocus: true,
              maxLength: 40,
              decoration: const InputDecoration(labelText: 'Đặt tên nhóm', hintText: 'Ví dụ: Công việc'),
              onSubmitted: (_) => Navigator.pop(ctx, 'ok'),
            ),
            const SizedBox(height: 4),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (var i = 0; i < TabGroup.colors.length; i++)
                Tooltip(
                  message: TabGroup.colorNames[i],
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: () => setD(() => color = i),
                    child: CircleAvatar(
                      radius: 14,
                      backgroundColor: Color(TabGroup.colors[i]),
                      child: color == i ? const Icon(Icons.check, size: 16, color: Colors.white) : null,
                    ),
                  ),
                ),
            ]),
            const SizedBox(height: 12),
            Text('${s.groupTabs(g.id).length} tab trong nhóm', style: Theme.of(ctx).textTheme.bodySmall),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, 'new'), child: const Text('Tab mới trong nhóm')),
          TextButton(onPressed: () => Navigator.pop(ctx, 'ungroup'), child: const Text('Tách nhóm')),
          TextButton(onPressed: () => Navigator.pop(ctx, 'close'), child: const Text('Đóng nhóm')),
          FilledButton(onPressed: () => Navigator.pop(ctx, 'ok'), child: const Text('Xong')),
        ],
      ),
    ),
  );
  // Đóng hộp thoại bằng cách bấm ra ngoài cũng giữ tên / màu đã chọn.
  if (!s.groups.containsKey(g.id)) return;
  s.updateGroup(g, name: name.text, color: color);
  switch (action) {
    case 'new':
      s.newTabInGroup(g);
    case 'ungroup':
      s.ungroup(g);
    case 'close':
      s.closeGroup(g);
  }
}

/// Tên nhóm hiển thị (nhóm chưa đặt tên thì để trống như Chrome, chỉ hiện chấm màu).
String tabGroupLabel(TabGroup g) => g.name.isEmpty ? '' : g.name;

/// Nhãn nhóm trên thanh tab: bấm = thu gọn / mở rộng, chuột phải hoặc nhấn giữ = chỉnh nhóm.
class TabGroupChip extends StatelessWidget {
  const TabGroupChip({super.key, required this.state, required this.group, this.vertical = false, this.small = false});
  final BrowserState state;
  final TabGroup group;
  final bool vertical;
  final bool small;

  @override
  Widget build(BuildContext context) {
    final c = Color(group.argb);
    final count = state.groupTabs(group.id).length;
    final label = tabGroupLabel(group);
    final text = Text(
      group.collapsed && count > 0 ? (label.isEmpty ? '$count' : '$label  $count') : label,
      maxLines: 1,
      overflow: TextOverflow.ellipsis,
      style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600),
    );
    final pill = Container(
      constraints: BoxConstraints(minWidth: label.isEmpty && !group.collapsed ? 14 : 24, maxWidth: vertical ? 200 : 140),
      height: vertical ? 22 : 22,
      padding: EdgeInsets.symmetric(horizontal: label.isEmpty && !group.collapsed ? 0 : 8),
      decoration: BoxDecoration(color: c, borderRadius: BorderRadius.circular(8)),
      alignment: Alignment.center,
      child: small ? null : text,
    );
    return GestureDetector(
      onSecondaryTap: () => showTabGroupEditor(context, state, group),
      onLongPress: () => showTabGroupEditor(context, state, group),
      child: Tooltip(
        message: '${label.isEmpty ? 'Nhóm không tên' : label} – bấm để ${group.collapsed ? 'mở rộng' : 'thu gọn'}, '
            'chuột phải để đổi tên / màu',
        waitDuration: const Duration(milliseconds: 600),
        child: InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: () => state.updateGroup(group, collapsed: !group.collapsed),
          child: Padding(
            padding: vertical ? const EdgeInsets.fromLTRB(6, 6, 6, 2) : const EdgeInsets.fromLTRB(4, 6, 4, 6),
            child: vertical && !small
                ? Row(children: [
                    pill,
                    const Spacer(),
                    Icon(group.collapsed ? Icons.expand_more : Icons.expand_less, size: 16),
                  ])
                : pill,
          ),
        ),
      ),
    );
  }
}

/// Các mục nhóm tab / gửi tab cho menu chuột phải của tab.
List<PopupMenuEntry<String>> tabGroupMenuItems(BrowserState s, BrowserTab t) => [
      const PopupMenuDivider(),
      const PopupMenuItem(value: 'grp_new', child: Text('Thêm tab vào nhóm mới')),
      for (final g in s.groups.values)
        if (g.id != t.groupId && s.groupTabs(g.id).any((x) => x.incognito == t.incognito))
          PopupMenuItem(
            value: 'grp:${g.id}',
            child: Row(children: [
              CircleAvatar(radius: 6, backgroundColor: Color(g.argb)),
              const SizedBox(width: 8),
              Flexible(
                child: Text('Thêm vào nhóm "${g.name.isEmpty ? 'không tên' : g.name}"',
                    overflow: TextOverflow.ellipsis),
              ),
            ]),
          ),
      if (t.groupId != null) const PopupMenuItem(value: 'grp_out', child: Text('Xóa khỏi nhóm')),
      if (canSendTab(s, t)) const PopupMenuItem(value: 'send', child: Text('Gửi tab tới thiết bị của bạn…')),
    ];

/// Xử lý mục đã chọn từ [tabGroupMenuItems]. Trả về true nếu đã xử lý.
bool handleTabGroupMenu(BuildContext context, BrowserState s, BrowserTab t, String? v) {
  if (v == null) return false;
  if (v == 'grp_new') {
    final g = s.newGroup(t);
    showTabGroupEditor(context, s, g);
    return true;
  }
  if (v.startsWith('grp:')) {
    s.addToGroup(t, v.substring(4));
    return true;
  }
  if (v == 'grp_out') {
    s.removeFromGroup(t);
    return true;
  }
  if (v == 'send') {
    showSendTabSheet(context, s, t);
    return true;
  }
  return false;
}

bool canSendTab(BrowserState s, BrowserTab t) =>
    !t.incognito && (t.url?.startsWith('http') ?? false) && s.remoteDevices.isNotEmpty;

/// Chọn thiết bị để gửi tab (thiết bị đã đồng bộ trong 30 ngày qua với cùng tài khoản).
Future<void> showSendTabSheet(BuildContext context, BrowserState s, BrowserTab t) async {
  if (s.remoteDevices.isEmpty) {
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Chưa có thiết bị khác. Đăng nhập cùng tài khoản trên máy kia và bật đồng bộ.')));
    return;
  }
  final id = await showModalBottomSheet<String>(
    context: context,
    showDragHandle: true,
    builder: (ctx) => SafeArea(
      child: ListView(shrinkWrap: true, children: [
        ListTile(
          title: const Text('Gửi tab tới thiết bị'),
          subtitle: Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis),
        ),
        for (final d in s.remoteDevices.entries)
          ListTile(
            leading: Icon(_deviceIcon('${d.value['n']}')),
            title: Text('${d.value['n'] ?? 'Thiết bị'}'),
            subtitle: Text('Đồng bộ lần cuối: ${_ago((d.value['t'] as num?)?.toInt() ?? 0)}'),
            onTap: () => Navigator.pop(ctx, d.key),
          ),
      ]),
    ),
  );
  if (id == null || !context.mounted) return;
  s.sendTabToDevice(id, t);
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text('Đã gửi tới ${s.remoteDevices[id]?['n'] ?? 'thiết bị'}. '
          'Máy kia sẽ thấy tab ở lần đồng bộ tới (khi mở Kii, hoặc tối đa 10 phút).')));
}

IconData _deviceIcon(String n) => n.startsWith('Windows')
    ? Icons.laptop_windows
    : n.startsWith('iPhone')
        ? Icons.phone_iphone
        : Icons.phone_android;

String _ago(int ms) {
  final d = DateTime.now().difference(DateTime.fromMillisecondsSinceEpoch(ms));
  if (d.inMinutes < 1) return 'vừa xong';
  if (d.inHours < 1) return '${d.inMinutes} phút trước';
  if (d.inDays < 1) return '${d.inHours} giờ trước';
  return '${d.inDays} ngày trước';
}

/// Thanh "Tab gửi từ thiết bị khác" (hiện ở trên trang).
class ReceivedTabsBar extends StatelessWidget {
  const ReceivedTabsBar({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    if (state.receivedTabs.isEmpty) return const SizedBox.shrink();
    final r = state.receivedTabs.first;
    final more = state.receivedTabs.length - 1;
    return Material(
      color: Theme.of(context).colorScheme.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
        child: Row(children: [
          const Icon(Icons.devices, color: KiColors.orange),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Tab từ ${r.from}: ${r.title}${more > 0 ? '  (+$more tab nữa)' : ''}',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          TextButton(onPressed: () => state.dismissReceivedTab(r), child: const Text('Bỏ qua')),
          FilledButton(onPressed: () => state.openReceivedTab(r), child: const Text('Mở')),
        ]),
      ),
    );
  }
}
