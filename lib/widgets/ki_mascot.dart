import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme.dart';

/// "Kai" – nhân vật linh vật GỐC của trình duyệt Kii (tóc xanh dựng, băng đô đỏ,
/// võ phục xanh viền vàng, hào quang khí màu cam). Được vẽ hoàn toàn bằng code
/// nên không dùng hình ảnh có bản quyền của bên thứ ba.
class KiMascot extends StatefulWidget {
  const KiMascot({super.key, this.size = 160});
  final double size;

  @override
  State<KiMascot> createState() => _KiMascotState();
}

class _KiMascotState extends State<KiMascot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(
      vsync: this, duration: const Duration(milliseconds: 1400))
    ..repeat(reverse: true);

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => RepaintBoundary(
        child: AnimatedBuilder(
          animation: _c,
          builder: (_, __) => CustomPaint(
            size: Size.square(widget.size),
            painter: _MascotPainter(_c.value),
          ),
        ),
      );
}

class _MascotPainter extends CustomPainter {
  _MascotPainter(this.t);
  final double t; // 0..1 nhịp đập hào quang

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width;
    final c = Offset(s / 2, s / 2);

    // 1) Hào quang khí: vòng sáng + ngọn lửa xung quanh
    final auraR = s * 0.46 * (0.93 + 0.07 * t);
    canvas.drawCircle(
      c,
      auraR,
      Paint()
        ..shader = RadialGradient(colors: [
          KiColors.gold.withValues(alpha: 0.9),
          KiColors.orange.withValues(alpha: 0.55),
          KiColors.orange.withValues(alpha: 0.0),
        ], stops: const [0.25, 0.7, 1.0])
            .createShader(Rect.fromCircle(center: c, radius: auraR)),
    );
    final flames = Path();
    const n = 16;
    for (var i = 0; i < n; i++) {
      final a = i * 2 * math.pi / n + t * 0.2;
      final long = auraR * (i.isEven ? 1.0 : 0.86) * (1 + 0.04 * math.sin(t * math.pi * 2 + i));
      final p1 = c + Offset(math.cos(a - 0.14), math.sin(a - 0.14)) * auraR * 0.7;
      final tip = c + Offset(math.cos(a), math.sin(a)) * long;
      final p2 = c + Offset(math.cos(a + 0.14), math.sin(a + 0.14)) * auraR * 0.7;
      flames
        ..moveTo(p1.dx, p1.dy)
        ..lineTo(tip.dx, tip.dy)
        ..lineTo(p2.dx, p2.dy)
        ..close();
    }
    canvas.drawPath(flames, Paint()..color = KiColors.orange.withValues(alpha: 0.35));

    // 2) Thân – võ phục xanh, cổ áo vàng
    final hc = Offset(c.dx, c.dy - s * 0.04);
    final r = s * 0.19;
    final body = Path()
      ..moveTo(hc.dx - r * 1.5, c.dy + s * 0.42)
      ..quadraticBezierTo(hc.dx - r * 1.45, hc.dy + r * 0.95, hc.dx, hc.dy + r * 0.9)
      ..quadraticBezierTo(hc.dx + r * 1.45, hc.dy + r * 0.95, hc.dx + r * 1.5, c.dy + s * 0.42)
      ..close();
    canvas.drawPath(body, Paint()..color = KiColors.blue);
    final collar = Path()
      ..moveTo(hc.dx - r * 0.55, hc.dy + r * 0.95)
      ..lineTo(hc.dx, hc.dy + r * 1.7)
      ..lineTo(hc.dx + r * 0.55, hc.dy + r * 0.95);
    canvas.drawPath(
        collar,
        Paint()
          ..color = KiColors.gold
          ..style = PaintingStyle.stroke
          ..strokeWidth = r * 0.16
          ..strokeCap = StrokeCap.round);

    // 3) Đầu
    canvas.drawCircle(hc, r, Paint()..color = KiColors.skin);

    // 4) Tóc xanh dựng
    const pts = [
      [-1.05, 0.0], [-1.4, -0.55], [-0.85, -0.7], [-0.9, -1.4], [-0.35, -0.98],
      [0.0, -1.62], [0.35, -0.98], [0.9, -1.4], [0.85, -0.7], [1.4, -0.55],
      [1.05, 0.0], [0.75, -0.4], [0.25, -0.3], [0.0, -0.5], [-0.3, -0.3], [-0.75, -0.4],
    ];
    final hair = Path()..moveTo(hc.dx + pts[0][0] * r, hc.dy + pts[0][1] * r);
    for (final p in pts.skip(1)) {
      hair.lineTo(hc.dx + p[0] * r, hc.dy + p[1] * r);
    }
    hair.close();
    canvas.drawPath(hair, Paint()..color = const Color(0xFF1E3A8A));
    canvas.drawPath(
        hair,
        Paint()
          ..color = const Color(0xFF60A5FA)
          ..style = PaintingStyle.stroke
          ..strokeWidth = r * 0.05);

    // 5) Băng đô đỏ + hai dải bay
    canvas.save();
    canvas.clipPath(Path()..addOval(Rect.fromCircle(center: hc, radius: r * 1.02)));
    canvas.drawRect(Rect.fromLTWH(hc.dx - r * 1.1, hc.dy - r * 0.52, r * 2.2, r * 0.2),
        Paint()..color = KiColors.red);
    canvas.restore();
    final wave = math.sin(t * math.pi * 2) * r * 0.12;
    final tails = Path()
      ..moveTo(hc.dx + r * 0.95, hc.dy - r * 0.45)
      ..lineTo(hc.dx + r * 1.7, hc.dy - r * 0.2 + wave)
      ..lineTo(hc.dx + r * 1.55, hc.dy - r * 0.05 + wave)
      ..close()
      ..moveTo(hc.dx + r * 0.95, hc.dy - r * 0.38)
      ..lineTo(hc.dx + r * 1.5, hc.dy + r * 0.2 - wave)
      ..lineTo(hc.dx + r * 1.3, hc.dy + r * 0.3 - wave)
      ..close();
    canvas.drawPath(tails, Paint()..color = KiColors.red);

    // 6) Mặt: mày quyết tâm, mắt, nụ cười
    final ink = Paint()
      ..color = const Color(0xFF1F2937)
      ..strokeWidth = r * 0.09
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(hc + Offset(-r * 0.6, -r * 0.18), hc + Offset(-r * 0.2, -r * 0.08), ink);
    canvas.drawLine(hc + Offset(r * 0.6, -r * 0.18), hc + Offset(r * 0.2, -r * 0.08), ink);
    for (final dx in [-0.38, 0.38]) {
      final e = hc + Offset(dx * r, r * 0.15);
      canvas.drawOval(Rect.fromCenter(center: e, width: r * 0.2, height: r * 0.3),
          Paint()..color = const Color(0xFF1F2937));
      canvas.drawCircle(e + Offset(r * 0.03, -r * 0.06), r * 0.045,
          Paint()..color = Colors.white);
    }
    canvas.drawArc(
        Rect.fromCenter(center: hc + Offset(0, r * 0.45), width: r * 0.5, height: r * 0.3),
        0.2,
        math.pi - 0.4,
        false,
        Paint()
          ..color = const Color(0xFF7C2D12)
          ..style = PaintingStyle.stroke
          ..strokeWidth = r * 0.07
          ..strokeCap = StrokeCap.round);
  }

  @override
  bool shouldRepaint(_MascotPainter old) => old.t != t;
}
