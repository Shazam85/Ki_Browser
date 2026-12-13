import 'package:flutter/material.dart';

/// Bảng màu "Khí" – cam năng lượng, xanh võ phục, vàng hào quang.
class KiColors {
  static const orange = Color(0xFFFF8A00);
  static const gold = Color(0xFFFFD54F);
  static const blue = Color(0xFF1D4ED8);
  static const navy = Color(0xFF0B1E4D);
  static const red = Color(0xFFE53935);
  static const skin = Color(0xFFFFD7B5);
  static const privatePurple = Color(0xFF7C4DFF);
}

class KiTheme {
  static ThemeData light() => _build(KiColors.orange, Brightness.light);
  static ThemeData dark() => _build(KiColors.orange, Brightness.dark);

  /// Giao diện tối tím cho InPrivate (giống Edge).
  static ThemeData private() => _build(KiColors.privatePurple, Brightness.dark);

  static ThemeData _build(Color seed, Brightness b) {
    final scheme = ColorScheme.fromSeed(
      seedColor: seed,
      brightness: b,
      secondary: KiColors.blue,
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      appBarTheme: AppBarTheme(
        backgroundColor: scheme.surface,
        foregroundColor: scheme.onSurface,
        centerTitle: false,
      ),
      snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
    );
  }

  static const kiGradient = LinearGradient(
    colors: [KiColors.orange, KiColors.gold],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );
}
