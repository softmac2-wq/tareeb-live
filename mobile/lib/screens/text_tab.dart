import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import '../models/translation_models.dart';
import '../services/native_overlay_service.dart';
import '../services/translation_service.dart';

/// Instant Text & Clipboard Translator Tab (Online & Offline).
class TextTab extends StatefulWidget {
  const TextTab({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<TextTab> createState() => _TextTabState();
}

class _TextTabState extends State<TextTab> {
  final TextEditingController _input = TextEditingController();
  String _sourceLang = 'en';
  TranslationResult? _result;
  bool _loading = false;
  List<HistoryEntry> _history = [];

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  Future<void> _loadHistory() async {
    final items = await widget.translator.getHistory();
    if (mounted) setState(() => _history = items);
  }

  Future<void> _translate({bool pushOverlay = false}) async {
    final txt = _input.text.trim();
    if (txt.isEmpty) return;
    setState(() => _loading = true);
    try {
      final res = await widget.translator.translate(
        txt,
        sourceLang: _sourceLang,
        sourceType: 'text',
      );
      if (!mounted) return;
      setState(() => _result = res);
      if (pushOverlay) {
        await NativeOverlayService.updateOverlayText(
          arabic: res.translatedText,
          original: res.sourceText,
        );
      }
      await _loadHistory();
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        DropdownButtonFormField<String>(
          initialValue: _sourceLang,
          dropdownColor: const Color(0xFF16213A),
          decoration: const InputDecoration(
            labelText: 'اللغة المصدر',
            border: OutlineInputBorder(),
          ),
          items: const [
            DropdownMenuItem(value: 'auto', child: Text('اكتشاف تلقائي')),
            DropdownMenuItem(value: 'en', child: Text('الإنجليزية')),
            DropdownMenuItem(value: 'fr', child: Text('الفرنسية')),
            DropdownMenuItem(value: 'es', child: Text('الإسبانية')),
            DropdownMenuItem(value: 'de', child: Text('الألمانية')),
            DropdownMenuItem(value: 'ja', child: Text('اليابانية')),
            DropdownMenuItem(value: 'zh', child: Text('الصينية')),
            DropdownMenuItem(value: 'tr', child: Text('التركية')),
            DropdownMenuItem(value: 'ru', child: Text('الروسية')),
          ],
          onChanged: (v) {
            if (v != null) setState(() => _sourceLang = v);
          },
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _input,
          maxLines: 4,
          textDirection: TextDirection.ltr,
          decoration: const InputDecoration(
            hintText: 'Press any key to continue. Mission complete!',
            labelText: 'أدخل أو الصق النص المراد تعريبه',
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: FilledButton.icon(
                onPressed: _loading ? null : () => _translate(),
                icon: const Icon(Icons.bolt),
                label: const Text('عرّب الآن'),
              ),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: OutlinedButton.icon(
                onPressed: _loading ? null : () => _translate(pushOverlay: true),
                icon: const Icon(Icons.layers),
                label: const Text('عرض بالشريط العائم'),
              ),
            ),
          ],
        ),
        if (_loading) ...[
          const SizedBox(height: 16),
          const Center(child: CircularProgressIndicator()),
        ],
        if (_result != null) ...[
          const SizedBox(height: 16),
          Card(
            color: const Color(0xFF0F172A),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: Color(0x5538BDF8)),
            ),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text(
                        '${_result!.isOffline ? "بدون إنترنت" : "متصل"} • ${_result!.engine}',
                        style: const TextStyle(color: Color(0xFF38BDF8), fontSize: 12),
                      ),
                      IconButton(
                        icon: const Icon(Icons.copy, size: 20),
                        tooltip: 'نسخ',
                        onPressed: () {
                          Clipboard.setData(ClipboardData(text: _result!.translatedText));
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('تم نسخ الترجمة العربية')),
                          );
                        },
                      ),
                    ],
                  ),
                  SelectableText(
                    _result!.translatedText,
                    style: const TextStyle(fontSize: 19, fontWeight: FontWeight.bold),
                  ),
                ],
              ),
            ),
          ),
        ],
        if (_history.isNotEmpty) ...[
          const SizedBox(height: 18),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('آخر التعريبات', style: TextStyle(fontWeight: FontWeight.bold)),
              TextButton(
                onPressed: () async {
                  await widget.translator.clearHistory();
                  await _loadHistory();
                },
                child: const Text('مسح السجل'),
              ),
            ],
          ),
          ..._history.take(10).map(
                (h) => Card(
                  color: const Color(0xFF0F172A),
                  child: ListTile(
                    title: Text(h.translatedText),
                    subtitle: Text(
                      h.sourceText,
                      textDirection: TextDirection.ltr,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    trailing: Text(
                      h.isOffline ? 'أوفلاين' : 'أونلاين',
                      style: TextStyle(
                        fontSize: 11,
                        color: h.isOffline ? const Color(0xFFF59E0B) : const Color(0xFF10B981),
                      ),
                    ),
                  ),
                ),
              ),
        ],
      ],
    );
  }
}
