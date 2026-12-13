import 'package:flutter/material.dart';

import '../theme.dart';

/// Thanh tải trang kiểu "tụ khí": dải cam → vàng phát sáng.
class KiProgressBar extends StatelessWidget {
  const KiProgressBar({super.key, required this.progress});
  final double progress;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, c) => SizedBox(
        height: 4,
        child: Stack(children: [
          Container(color: KiColors.orange.withValues(alpha: 0.15)),
          AnimatedContainer(
            duration: const Duration(milliseconds: 200),
            width: c.maxWidth * progress.clamp(0.0, 1.0),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                  colors: [KiColors.orange, KiColors.gold, Colors.white]),
              boxShadow: [
                BoxShadow(color: KiColors.gold.withValues(alpha: 0.8), blurRadius: 6),
              ],
            ),
          ),
        ]),
      ),
    );
  }
}
