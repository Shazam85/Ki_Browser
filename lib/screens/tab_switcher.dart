import 'package:flutter/material.dart';

import '../browser_state.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/ki_mascot.dart';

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

class _TabCard extends StatelessWidget {
  const _TabCard({
    required this.tab,
    required this.selected,
    required this.onTap,
    required this.onClose,
  });

  final BrowserTab tab;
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
        child: Container(
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(
            color: scheme.surfaceContainerHigh,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
                color: selected ? KiColors.orange : Colors.transparent, width: 3),
          ),
          child: Column(children: [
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
