import 'package:material_ui/material_ui.dart';

import '../models/translation_models.dart';
import '../services/translation_service.dart';

/// Offline Neural Model Packs Manager (ML Kit On-Device) + Desktop Companion Link.
class OfflineModelsTab extends StatefulWidget {
  const OfflineModelsTab({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<OfflineModelsTab> createState() => _OfflineModelsTabState();
}

class _OfflineModelsTabState extends State<OfflineModelsTab> {
  List<OfflinePackStatus> _packs = [];
  String? _downloadingCode;
  final TextEditingController _companionCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _companionCtrl.text = widget.translator.desktopCompanionUrl;
    _loadPacks();
  }

  Future<void> _loadPacks() async {
    final packs = await widget.translator.listOfflinePacks();
    if (mounted) setState(() => _packs = packs);
  }

  Future<void> _download(String code) async {
    setState(() => _downloadingCode = code);
    try {
      final ok = await widget.translator.downloadOfflinePack(code);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            ok
                ? '✅ تم تحميل حزمة ($code ← العربية) للعمل بدون إنترنت'
                : 'تعذر التحميل (تأكد من الاتصال بالإنترنت أو التشغيل على جهاز Android/iOS).',
          ),
        ),
      );
      await _loadPacks();
    } finally {
      if (mounted) setState(() => _downloadingCode = null);
    }
  }

  @override
  void dispose() {
    _companionCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          color: const Color(0xFF0F172A),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  '🔗 ربط مع نسخة الكمبيوتر (اختياري)',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                ),
                const SizedBox(height: 6),
                const Text(
                  'يمكنك ربط الجوال بمحرك تعريب لايف على جهازك بالشبكة المحلية لاستخدام Faster-Whisper ومحرك الذكاء الاصطناعي.',
                  style: TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _companionCtrl,
                        textDirection: TextDirection.ltr,
                        decoration: const InputDecoration(
                          isDense: true,
                          hintText: 'http://192.168.1.10:8765',
                          border: OutlineInputBorder(),
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    FilledButton(
                      onPressed: () async {
                        await widget.translator
                            .setDesktopCompanionUrl(_companionCtrl.text);
                        if (!context.mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('تم حفظ عنوان خادم الكمبيوتر')),
                        );
                      },
                      child: const Text('حفظ'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 14),
        const Text(
          'حزم الترجمة العصبية بدون إنترنت (On-Device ML Kit)',
          style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
        ),
        const SizedBox(height: 4),
        const Text(
          'بالإضافة إلى قاموس الألعاب والواجهات المدمج الذي يعمل فوراً بدون تحميل.',
          style: TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
        ),
        const SizedBox(height: 10),
        ..._packs.map(
          (pack) => Card(
            color: const Color(0xFF0F172A),
            child: ListTile(
              title: Text(pack.labelAr),
              subtitle: Text('${pack.code} → ar'),
              trailing: pack.downloaded
                  ? const Chip(
                      label: Text('جاهز أوفلاين'),
                      backgroundColor: Color(0x2210B981),
                      labelStyle: TextStyle(color: Color(0xFF6EE7B7)),
                    )
                  : FilledButton(
                      onPressed: _downloadingCode != null
                          ? null
                          : () => _download(pack.code),
                      child: _downloadingCode == pack.code
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Text('تحميل'),
                    ),
            ),
          ),
        ),
      ],
    );
  }
}
