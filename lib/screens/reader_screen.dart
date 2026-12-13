import 'package:flutter/material.dart';

/// Trình đọc chân thực (kiểu Immersive Reader của Edge).
class ReaderScreen extends StatefulWidget {
  const ReaderScreen({super.key, required this.title, required this.text});
  final String title;
  final String text;

  @override
  State<ReaderScreen> createState() => _ReaderScreenState();
}

class _ReaderScreenState extends State<ReaderScreen> {
  double _size = 19;
  int _theme = 0;
  static const _bg = [Color(0xFFFFFFFF), Color(0xFFF6EBD9), Color(0xFF121212)];
  static const _fg = [Color(0xFF1F2937), Color(0xFF4B3621), Color(0xFFE5E7EB)];

  @override
  Widget build(BuildContext context) {
    final fg = _fg[_theme];
    return Scaffold(
      backgroundColor: _bg[_theme],
      appBar: AppBar(
        backgroundColor: _bg[_theme],
        foregroundColor: fg,
        title: const Text('Trình đọc'),
        actions: [
          IconButton(
              tooltip: 'Chữ nhỏ',
              icon: const Icon(Icons.text_decrease),
              onPressed: () => setState(() => _size = (_size - 2).clamp(12, 40))),
          IconButton(
              tooltip: 'Chữ lớn',
              icon: const Icon(Icons.text_increase),
              onPressed: () => setState(() => _size = (_size + 2).clamp(12, 40))),
          IconButton(
              tooltip: 'Màu nền',
              icon: const Icon(Icons.palette_outlined),
              onPressed: () => setState(() => _theme = (_theme + 1) % 3)),
        ],
      ),
      body: SelectionArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 40),
          children: [
            Text(widget.title,
                style: TextStyle(
                    fontSize: _size + 8, fontWeight: FontWeight.bold, color: fg)),
            const SizedBox(height: 16),
            Text(widget.text,
                style: TextStyle(fontSize: _size, height: 1.6, color: fg)),
          ],
        ),
      ),
    );
  }
}
