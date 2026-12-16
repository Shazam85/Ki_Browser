import 'package:flutter/material.dart';

import 'browser_state.dart';
import 'screens/browser_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final state = BrowserState();
  try {
    await state.load();
  } catch (e, st) {
    // Không để lỗi đọc dữ liệu cũ làm app không mở được.
    debugPrint('KiBrowser: load() failed: $e\n$st');
    state.ensureTab();
  }
  runApp(KiBrowserApp(state: state));
}

class KiBrowserApp extends StatelessWidget {
  const KiBrowserApp({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<ThemeMode>(
      valueListenable: state.themeMode,
      builder: (context, mode, _) => MaterialApp(
        title: 'KiBrowser',
        debugShowCheckedModeBanner: false,
        theme: KiTheme.light(),
        darkTheme: KiTheme.dark(),
        themeMode: mode,
        home: BrowserScreen(state: state),
      ),
    );
  }
}
