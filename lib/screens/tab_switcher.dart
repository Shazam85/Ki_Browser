import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/ki_mascot.dart';
import '../widgets/tab_tools.dart';

/// Lưới tab (Chrome) + chuyển đổi Tab / InPrivate (Edge).
class TabSwitcher extends StatelessWidget {
  const TabSwitcher({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: state,
      builder: (context, _) {
        final private = state.privateMode;
        final list = state.activeTabs;
        return Theme(
          data: private ? KiTheme.private() : Theme.of(context),
          child: Builder(
            builder: (context) => Scaffold(
              appBar: AppBar(
                title: SegmentedButton<bool>(
                  segments: const [
                    ButtonSegment(value: false, label: Text('Tab'), icon: Icon(Icons.tab)),
                    ButtonSegment(
                        value: true,
                        label: Text('InPrivate'),
                        icon: Icon(Icons.privacy_tip_outlined)),
                  ],
                  selected: {private},
                  showSelectedIcon: false,
                  onSelectionChanged: (v) => state.switchMode(v.first),
                ),
                actions: [
                  IconButton(
                    tooltip: 'Đóng tất cả',
                    icon: const Icon(Icons.clear_all),
                    onPressed: list.isEmpty ? null : () => state.closeAll(private: private),
                  ),
                ],
              ),
              body: GridView.builder(
                padding: const EdgeInsets.all(12),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 2,
                  childAspectRatio: 0.72,
                  mainAxisSpacing: 12,
                  crossAxisSpacing: 12,
                ),
                itemCount: list.length,
                itemBuilder: (context, i) {
                  final t = list[i];
                  return _TabCard(
                    tab: t,
                    group: state.groups[t.groupId],
                    onLongPress: () => _tabActions(context, t),
                    selected: identical(t, state.current),
                    onTap: () {
                      state.selectTab(t);
                      Navigator.pop(context);
                    },
                    onClose: () => state.closeTab(t),
                  );
                },
              ),
              floatingActionButton: FloatingActionButton.extended(
                backgroundColor: private ? KiColors.privatePurple : KiColors.orange,
                foregroundColor: Colors.white,
                onPressed: () {
                  state.newTab(private: private);
                  Navigator.pop(context);
                },
                icon: const Icon(Icons.add),
                label: Text(private ? 'InPrivate mới' : 'Tab mới'),
              ),
            ),
          ),
        );
      },
    );
  }
}

extension on TabSwitcher {
  /// Nhấn giữ thẻ tab: nhóm tab, gửi tab (điện thoại).
  Future<void> _tabActions(BuildContext context, BrowserTab t) async {
    final s = state;
    final v = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (ctx) => SafeArea(
        child: ListView(shrinkWrap: true, children: [
          ListTile(title: Text(t.title, maxLines: 1, overflow: TextOverflow.ellipsis)),
          ListTile(
            leading: const Icon(Icons.add_box_outlined),
            title: const Text('Thêm tab vào nhóm mới'),
            onTap: () => Navigator.pop(ctx, 'grp_new'),
          ),
          for (final g in s.groups.values)
            if (g.id != t.groupId && s.groupTabs(g.id).any((x) => x.incognito == t.incognito))
              ListTile(
                leading: CircleAvatar(radius: 8, backgroundColor: Color(g.argb)),
                title: Text('Thêm vào nhóm "${g.name.isEmpty ? 'không tên' : g.name}"'),
                onTap: () => Navigator.pop(ctx, 'grp:${g.id}'),
              ),
          if (t.groupId != null) ...[
            ListTile(
              leading: const Icon(Icons.edit_outlined),
              title: const Text('Đổi tên / màu nhóm'),
              onTap: () => Navigator.pop(ctx, 'grp_edit'),
            ),
            ListTile(
              leading: const Icon(Icons.remove_circle_outline),
              title: const Text('Xóa khỏi nhóm'),
              onTap: () => Navigator.pop(ctx, 'grp_out'),
            ),
          ],
          if (canSendTab(s, t))
            ListTile(
              leading: const Icon(Icons.send_to_mobile_outlined),
              title: const Text('Gửi tab tới thiết bị của bạn'),
              onTap: () => Navigator.pop(ctx, 'send'),
            ),
        ]),
      ),
    );
    if (!context.mounted) return;
    if (v == 'grp_edit') {
      final g = s.groups[t.groupId];
      if (g != null) await showTabGroupEditor(context, s, g);
      return;
    }
    handleTabGroupMenu(context, s, t, v);
  }
}

class _TabCard extends StatelessWidget {
  const _TabCard({
    required this.tab,
    required this.group,
    required this.onLongPress,
    required this.selected,
    required this.onTap,
    required this.onClose,
  });

  final BrowserTab tab;
  final TabGroup? group;
  final VoidCallback onLongPress;
  final bool selected;
  final VoidCallback onTap;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Dismissible(
      key: ValueKey('card-${tab.id}'),
      onDismissed: (_) => onClose(),
      child: GestureDetector(
        onTap: onTap,
        onLongPress: onLongPress,
        child: Container(
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(
            color: scheme.surfaceContainerHigh,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
                color: selected ? KiColors.orange : Colors.transparent, width: 3),
          ),
          child: Column(children: [
            if (group != null)
              Container(
                width: double.infinity,
                color: Color(group!.argb),
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                child: Text(group!.name.isEmpty ? 'Nhóm' : group!.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w600)),
              ),
            Padding(
              padding: const EdgeInsets.only(left: 10),
              child: Row(children: [
                Expanded(
                  child: Text(tab.title,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: Theme.of(context).textTheme.labelMedium),
                ),
                IconButton(
                    visualDensity: VisualDensity.compact,
                    icon: const Icon(Icons.close, size: 18),
                    onPressed: onClose),
              ]),
            ),
            Expanded(
              child: SizedBox(
                width: double.infinity,
                child: tab.thumbnail != null
                    ? Image.memory(tab.thumbnail!, fit: BoxFit.cover, alignment: Alignment.topCenter)
                    : const Center(child: KiMascot(size: 90)),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}
