import 'package:flutter_test/flutter_test.dart';
import 'package:ki_browser/browser_state.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<BrowserState> _state(List<String> urls) async {
  SharedPreferences.setMockInitialValues({'tabs': urls, 'device_id': 'may-a'});
  final s = BrowserState();
  await s.load();
  return s;
}

List<String?> _groupsOf(BrowserState s) => [for (final t in s.tabs) t.groupId];

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('nhóm tab: tạo, thêm, các tab trong nhóm luôn liền nhau', () async {
    final s = await _state(['https://a.vn/', 'https://b.vn/', 'https://c.vn/', 'https://d.vn/']);
    final g = s.newGroup(s.tabs[0], name: 'Công việc');
    s.addToGroup(s.tabs.firstWhere((t) => t.url == 'https://c.vn/'), g.id);
    expect([for (final t in s.tabs) t.url], ['https://a.vn/', 'https://c.vn/', 'https://b.vn/', 'https://d.vn/']);
    expect(_groupsOf(s), [g.id, g.id, null, null]);

    // Nhóm mới từ tab nằm giữa nhóm khác không được chen vào giữa nhóm đó.
    s.addToGroup(s.tabs[3], g.id); // d -> cuối nhóm
    final g2 = s.newGroup(s.tabs[1]); // c (giữa nhóm g) -> ra sau nhóm g
    final ids = _groupsOf(s);
    expect(ids.where((x) => x == g.id).length, 2);
    final firstG = ids.indexOf(g.id), lastG = ids.lastIndexOf(g.id);
    expect(lastG - firstG, 1, reason: 'nhóm g phải liền nhau: $ids');
    expect(ids.contains(g2.id), isTrue);
  });

  test('nhóm tab: kéo ra ngoài thì rời nhóm, kéo vào giữa thì vào nhóm', () async {
    final s = await _state(['https://a.vn/', 'https://b.vn/', 'https://c.vn/', 'https://d.vn/']);
    final g = s.newGroup(s.tabs[0]);
    s.addToGroup(s.tabs[1], g.id); // [a b] c d
    s.moveTab(0, 4); // a ra cuối
    expect(s.tabs.last.url, 'https://a.vn/');
    expect(s.tabs.last.groupId, isNull);
    s.addToGroup(s.tabs.last, g.id); // [b a] c d
    s.moveTab(3, 1); // d vào giữa b và a
    expect(s.tabs[1].url, 'https://d.vn/');
    expect(s.tabs[1].groupId, g.id);
  });

  test('nhóm tab: thu gọn chuyển tab đang xem ra ngoài nhóm; lưu và mở lại', () async {
    final s = await _state(['https://a.vn/', 'https://b.vn/', 'https://c.vn/']);
    final g = s.newGroup(s.tabs[0], name: 'Đọc sau');
    s.updateGroup(g, color: 4);
    s.selectTab(s.tabs[0]);
    s.updateGroup(g, collapsed: true);
    expect(g.collapsed, isTrue);
    expect(s.current.groupId, isNull);
    // Chọn lại tab trong nhóm -> nhóm tự mở rộng.
    s.selectTab(s.tabs[0]);
    expect(g.collapsed, isFalse);

    final p = await SharedPreferences.getInstance();
    final s2 = BrowserState();
    await s2.load();
    expect(p.getString('tab_groups'), contains('Đọc sau'));
    expect(s2.tabs[0].groupId, g.id);
    expect(s2.groups[g.id]!.name, 'Đọc sau');
    expect(s2.groups[g.id]!.color, 4);
  });

  test('nhóm tab: ghim tab thì rời nhóm; tách nhóm giữ tab; đóng nhóm đóng tab', () async {
    final s = await _state(['https://a.vn/', 'https://b.vn/', 'https://c.vn/']);
    final g = s.newGroup(s.tabs[0]);
    s.addToGroup(s.tabs[1], g.id);
    s.setPinned(s.tabs[0], true);
    expect(s.tabs[0].groupId, isNull);
    s.ungroup(g);
    expect(s.groups, isEmpty);
    expect(s.tabs.length, 3);
    final g2 = s.newGroup(s.tabs[1]);
    s.addToGroup(s.tabs[2], g2.id);
    s.closeGroup(g2);
    expect(s.tabs.length, 1);
    expect(s.groups, isEmpty);
  });

  test('gửi tab: máy A gửi, máy B nhận đúng một lần, rồi mục gửi được dọn', () async {
    final a = await _state(['https://kii.vn/bai-viet']);
    a.readRemoteDevices({
      'devices': {
        'may-b': {'n': 'Android – Pixel', 't': DateTime.now().millisecondsSinceEpoch, 'tabs': []},
      },
    });
    expect(a.remoteDevices.keys, ['may-b']);
    a.sendTabToDevice('may-b', a.tabs[0]);
    expect(a.sentChanged, isTrue);
    final file = a.exportSync();
    expect((file['sent'] as List).single['to'], 'may-b');
    a.markSyncPushed(); // đã ghi lên mây
    expect(a.sentChanged, isFalse);

    SharedPreferences.setMockInitialValues({'tabs': <String>[], 'device_id': 'may-b'});
    final b = BrowserState();
    await b.load();
    b.readRemoteDevices(file);
    expect(b.receivedTabs.single.url, 'https://kii.vn/bai-viet');
    expect(b.sentChanged, isTrue, reason: 'máy nhận phải ghi lại file để xóa mục đã nhận');
    final after = b.exportSync();
    expect(after['sent'], isEmpty);
    // Đọc lại file cũ (máy nhận chưa kịp ghi): không hiện lại tab đã nhận.
    b.dismissReceivedTab(b.receivedTabs.single);
    b.readRemoteDevices(file);
    expect(b.receivedTabs, isEmpty);

    // Máy A đọc file mới (máy B đã lấy tab): không được ghi lại tab đã gửi.
    a.readRemoteDevices(after);
    expect(a.exportSync()['sent'], isEmpty);
  });

  test('gửi tab: ghi lên mây thất bại thì lần sau vẫn gửi', () async {
    final a = await _state(['https://kii.vn/x']);
    a.sendTabToDevice('may-b', a.tabs[0]);
    a.exportSync(); // ghi lỗi -> không gọi markSyncPushed
    a.readRemoteDevices({'sent': []});
    expect((a.exportSync()['sent'] as List).length, 1);
  });

  test('gửi tab: không gửi tab InPrivate hoặc trang không phải web', () async {
    final s = await _state(['']);
    s.sendTabToDevice('may-b', s.tabs[0]);
    expect(s.sentChanged, isFalse);
  });
}
