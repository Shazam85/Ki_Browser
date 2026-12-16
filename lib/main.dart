import 'package:flutter/material.dart';

import 'browser_state.dart';
import 'platform/webview_env.dart';
import 'screens/browser_screen.dart';
import 'services/auth.dart';
import 'services/sync.dart';
import 'theme.dart';

Future<void> main(List<String> args) async {
  WidgetsFlutterBinding.ensureInitialized();
  // Phải tạo môi trường WebView2 TRƯỚC khi có WebView nào được dựng.
  await initWebViewEnvironment();
  final state = BrowserState();
  try {
    await state.load();
  } catch (e, st) {
    // Không để lỗi đọc dữ liệu cũ làm app không mở được.
    debugPrint('Ki: load() failed: $e\n$st');
    state.ensureTab();
  }
  kiAuth = AuthService();
  await kiAuth.load();
  kiSync = SyncService(kiAuth, state);
  // Đồng bộ chạy nền, không chặn lúc mở app.
  kiSync.start().catchError((Object e) => debugPrint('Ki sync start: $e'));
  // "Ki.exe https://..." hoặc mở bằng Ki từ liên kết -> mở trong tab mới.
  final urls = args.where((a) => !a.startsWith('-')).toList();
  if (urls.isNotEmpty) {
    state.newTab(url: state.resolveInput(urls.first));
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
        title: 'Ki',
        debugShowCheckedModeBanner: false,
        theme: KiTheme.light(),
        darkTheme: KiTheme.dark(),
        themeMode: mode,
        home: BrowserScreen(state: state),
      ),
    );
  }
}
