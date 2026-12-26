import 'package:flutter/material.dart';

import '../autofill/address_book.dart';
import '../theme.dart';

/// "Địa chỉ và thông tin khác" (giống edge://wallet/personalInfo).
class AddressesScreen extends StatelessWidget {
  const AddressesScreen({super.key});

  Future<void> _edit(BuildContext context, [AddressProfile? p]) async {
    final ctrls = {
      for (final k in addressFields.keys) k: TextEditingController(text: p?.get(k) ?? ''),
    };
    final ok = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(p == null ? 'Thêm thông tin' : 'Sửa thông tin'),
        content: SizedBox(
          width: 460,
          child: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              for (final e in addressFields.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: TextField(
                    controller: ctrls[e.key],
                    keyboardType: e.key == 'phone'
                        ? TextInputType.phone
                        : e.key == 'email'
                            ? TextInputType.emailAddress
                            : TextInputType.text,
                    decoration: InputDecoration(labelText: e.value, isDense: true),
                  ),
                ),
            ]),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: const Text('Hủy')),
          FilledButton(onPressed: () => Navigator.pop(d, true), child: const Text('Lưu')),
        ],
      ),
    );
    if (ok == true) {
      final fields = {
        for (final e in ctrls.entries)
          if (e.value.text.trim().isNotEmpty) e.key: e.value.text.trim(),
      };
      if (fields.isNotEmpty) {
        await kiAddressBook.upsert(AddressProfile(id: p?.id, fields: fields));
      }
    }
    for (final c in ctrls.values) {
      c.dispose();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Địa chỉ và thông tin khác')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _edit(context),
        icon: const Icon(Icons.add),
        label: const Text('Thêm'),
      ),
      body: ListenableBuilder(
        listenable: kiAddressBook,
        builder: (context, _) {
          final list = kiAddressBook.profiles;
          return ListView(padding: const EdgeInsets.only(bottom: 88), children: [
            SwitchListTile(
              title: const Text('Lưu và tự điền thông tin'),
              subtitle: const Text('Bấm vào ô Họ tên / Số điện thoại / Địa chỉ trên trang web để chọn thông tin '
                  'đã lưu. Kii hỏi lưu khi bạn gửi form có thông tin mới. Không áp dụng cho form đăng nhập.'),
              value: kiAddressBook.enabled,
              onChanged: kiAddressBook.setEnabled,
            ),
            const Divider(),
            if (list.isEmpty)
              const Padding(
                padding: EdgeInsets.all(24),
                child: Text('Chưa lưu thông tin nào.', textAlign: TextAlign.center),
              ),
            for (final p in list)
              ListTile(
                leading: const CircleAvatar(
                  backgroundColor: KiColors.orange,
                  child: Icon(Icons.person_outline, color: Colors.white),
                ),
                title: Text(p.get('name').isEmpty ? '(không tên)' : p.get('name')),
                subtitle: Text(
                  [
                    p.get('phone'),
                    p.get('email'),
                    [p.get('street'), p.get('ward'), p.get('district'), p.get('city')]
                        .where((x) => x.isNotEmpty)
                        .join(', '),
                  ].where((x) => x.isNotEmpty).join('\n'),
                ),
                isThreeLine: true,
                onTap: () => _edit(context, p),
                trailing: IconButton(
                  tooltip: 'Xóa',
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () => kiAddressBook.remove(p),
                ),
              ),
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text(
                'Thông tin được mã hóa trên máy. Khi đăng nhập Google/Microsoft, nó được đồng bộ cùng cài đặt '
                'vào thư mục riêng của Kii trên Drive/OneDrive của bạn. Kii không lưu số thẻ ngân hàng.',
                style: TextStyle(fontSize: 12),
              ),
            ),
          ]);
        },
      ),
    );
  }
}
