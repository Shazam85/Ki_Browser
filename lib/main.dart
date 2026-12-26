import 'package:flutter/material.dart';

import 'dart:io' show Platform;

import 'autofill/address_book.dart';
import 'adblock.dart';
import 'browser_state.dart';
import 'extensions/extensions.dart';
import 'importers/browser_import.dart';
import 'passwords/password_sync.dart';
import 'passwords/vault.dart';
import 'platform/webview_env.dart';
import 'screens/browser_screen.dart';
import 'services/auth.dart';
import 'services/news.dart';
import 'services/updater.dart';
import 'spell/spell_js.dart';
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
    debugPrint('Kii: load() failed: $e\n$st');
    state.ensureTab();
  }
  // Bước tự kiểm tra trên máy build: thử tìm và nhập dấu trang từ trình duyệt khác.
  if (Platform.environment['KI_SMOKE_FILE'] != null) {
    try {
      final profiles = BrowserImport.detect();
      var n = 0, h = 0;
      final errors = <String>[];
      for (final p in profiles) {
        try {
          final r = state.importBookmarks(await BrowserImport.readBookmarks(p));
          n += r.favorites + r.inCollections;
          h += state.importHistory(await BrowserImport.readHistory(p));
        } catch (e) {
          errors.add('${p.browser}: $e');
        }
      }
      SmokeTest.importResult = 'profiles=${profiles.length},items=$n,history=$h'
          '${errors.isEmpty ? '' : ',errors=${errors.join(';')}'}';
    } catch (e) {
      SmokeTest.importResult = 'error:$e';
    }
  }
  await SpellSettings.load();
  // Windows: bật bộ chặn quảng cáo gốc theo cài đặt "Ngăn chặn theo dõi" (mặc định bật).
  await AdBlock.applyWindows(kiWebViewEnvironment, state.trackingPrevention);
  // Bước tự kiểm tra: tải các tiện ích đề xuất thật từ Chrome Web Store (mã đúng? WebView2 nạp được?).
  if (Platform.environment['KI_SMOKE_STORE'] != null) {
    final out = <String>[];
    for (final r in kiRecommendedExtensions) {
      try {
        final e = await kiExtensions.installFromStore(kiStoreLink(r.id));
        out.add('${r.id.substring(0, 6)}=${e.name}');
      } catch (e) {
        out.add('${r.id.substring(0, 6)}=ERR:${'$e'.replaceAll('|', '/')}');
      }
    }
    SmokeTest.storeResult = out.join(';');
  }
  // Bước tự kiểm tra: nạp một tiện ích thử trước khi mở trang.
  final smokeExt = Platform.environment['KI_SMOKE_EXT'];
  if (smokeExt != null) {
    try {
      final e = await kiExtensions.addFolder(smokeExt);
      SmokeTest.extResult = 'added=${e.name}';
    } catch (e) {
      SmokeTest.extResult = 'error=$e';
    }
  }
  if (Platform.environment['KI_SMOKE_FILE'] != null) {
    // Tải song song, không chặn lúc mở app.
    Future.wait([for (final c in newsCategories) News.load(c)]).then((all) {
      SmokeTest.newsResult = [
        for (var i = 0; i < all.length; i++)
          '${newsCategories[i].key}:${all[i].length}/${all[i].where((x) => x.image != null).length}img',
      ].join(',');
    });
  }
  kiAuth = AuthService();
  await kiAuth.load();
  kiSync = SyncService(kiAuth, state);
  // Trình quản lý mật khẩu (mã hóa trên máy) + đồng bộ mã hóa đầu-cuối.
  await kiAddressBook.load();
  kiAddressBook.onChanged = state.markSyncDirty;
  kiVault = PasswordVault();
  await kiVault.load();
  kiPwSync = PasswordSync(kiAuth, kiVault);
  try {
    await kiPwSync.load();
  } catch (e) {
    debugPrint('Kii pw sync load: $e');
  }
  kiSync.extraSync = kiPwSync.sync;
  kiVault.onChanged = kiSync.schedule;
  // Đồng bộ chạy nền, không chặn lúc mở app.
  kiSync.start().catchError((Object e) => debugPrint('Kii sync start: $e'));
  // "Kii.exe https://..." hoặc mở bằng Kii từ liên kết -> mở trong tab mới.
  final urls = args.where((a) => !a.startsWith('-')).toList();
  if (urls.isNotEmpty) {
    state.newTab(url: state.resolveInput(urls.first));
  }
  runApp(KiBrowserApp(state: state));
  // Kiểm tra bản mới sau khi đã mở xong, không làm chậm lúc khởi động.
  Future<void>.delayed(const Duration(seconds: 8), () => kiUpdater.check());
}

class KiBrowserApp extends StatelessWidget {
  const KiBrowserApp({super.key, required this.state});
  final BrowserState state;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<ThemeMode>(
      valueListenable: state.themeMode,
      builder: (context, mode, _) => MaterialApp(
        title: 'Kii',
        debugShowCheckedModeBanner: false,
        theme: KiTheme.light(),
        darkTheme: KiTheme.dark(),
        themeMode: mode,
        home: BrowserScreen(state: state),
      ),
    );
  }
}
