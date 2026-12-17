import 'dart:typed_data';

import 'package:archive/archive.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ki_browser/extensions/extensions.dart';

Uint8List _zip() {
  final a = Archive()..addFile(ArchiveFile.string('manifest.json', '{"name":"x","version":"1"}'));
  return Uint8List.fromList(ZipEncoder().encode(a));
}

Uint8List _crx3(Uint8List zip) {
  const header = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  final b = BytesBuilder()
    ..add('Cr24'.codeUnits)
    ..add((ByteData(4)..setUint32(0, 3, Endian.little)).buffer.asUint8List())
    ..add((ByteData(4)..setUint32(0, header.length, Endian.little)).buffer.asUint8List())
    ..add(header)
    ..add(zip);
  return b.toBytes();
}

Uint8List _crx2(Uint8List zip) {
  final b = BytesBuilder()
    ..add('Cr24'.codeUnits)
    ..add((ByteData(4)..setUint32(0, 2, Endian.little)).buffer.asUint8List())
    ..add((ByteData(4)..setUint32(0, 3, Endian.little)).buffer.asUint8List())
    ..add((ByteData(4)..setUint32(0, 2, Endian.little)).buffer.asUint8List())
    ..add([9, 9, 9, 8, 8])
    ..add(zip);
  return b.toBytes();
}

void main() {
  test('tách zip từ gói CRX3 và CRX2', () {
    final zip = _zip();
    expect(KiExtensions.crxToZip(_crx3(zip)), zip);
    expect(KiExtensions.crxToZip(_crx2(zip)), zip);
    expect(KiExtensions.crxToZip(zip), zip);
    expect(() => KiExtensions.crxToZip(Uint8List.fromList([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16])),
        throwsA(isA<KiExtensionException>()));
    final files = ZipDecoder().decodeBytes(KiExtensions.crxToZip(_crx3(zip)));
    expect(files.first.name, 'manifest.json');
  });

  test('nhận link Chrome Web Store / Edge Add-ons', () {
    const id = 'cjpalhdlnbpafiamejdnhcphjbkeiagm';
    expect(KiExtensions.parseStoreLink('https://chromewebstore.google.com/detail/ublock-origin/$id')?.id, id);
    expect(KiExtensions.parseStoreLink('https://chrome.google.com/webstore/detail/x/$id?hl=vi')?.id, id);
    final e = KiExtensions.parseStoreLink('https://microsoftedge.microsoft.com/addons/detail/x/$id');
    expect(e?.id, id);
    expect(e?.edge, isTrue);
    expect(KiExtensions.parseStoreLink(id)?.id, id);
    expect(KiExtensions.parseStoreLink('https://example.com/'), isNull);
  });
}
