import 'package:material_ui/material_ui.dart';
import 'package:image_picker/image_picker.dart';

import '../services/native_overlay_service.dart';
import '../services/ocr_service.dart';
import '../services/translation_service.dart';

/// Screen & Game Floating Overlay + On-Device Offline OCR Translator Tab.
class ScreenOcrTab extends StatefulWidget {
  const ScreenOcrTab({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<ScreenOcrTab> createState() => _ScreenOcrTabState();
}

class _ScreenOcrTabState extends State<ScreenOcrTab> {
  final MobileOcrService _ocr = MobileOcrService();
  bool _hasOverlayPerm = false;
  bool _overlayActive = false;
  bool _busy = false;
  String _extractedText = '';
  String _arabicText = '';
  String _engineUsed = '';

  @override
  void initState() {
    super.initState();
    _refreshOverlayStatus();
  }

  Future<void> _refreshOverlayStatus() async {
    final perm = await NativeOverlayService.hasOverlayPermission();
    final running = await NativeOverlayService.isOverlayRunning();
    if (!mounted) return;
    setState(() {
      _hasOverlayPerm = perm;
      _overlayActive = running;
    });
  }

  Future<void> _toggleFloatingOverlay() async {
    if (!NativeOverlayService.supportsSystemOverlay) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'على iPhone/iPad استخدم المتصفح المدمج أو وضع صورة داخل صورة (PiP) نظراً لقيود نظام iOS على النوافذ فوق التطبيقات.',
          ),
        ),
      );
      return;
    }

    if (!_hasOverlayPerm) {
      await NativeOverlayService.requestOverlayPermission();
      await Future.delayed(const Duration(seconds: 1));
      await _refreshOverlayStatus();
      return;
    }

    if (_overlayActive) {
      await NativeOverlayService.hideOverlay();
      setState(() => _overlayActive = false);
    } else {
      final ok = await NativeOverlayService.showOverlay(
        arabic: _arabicText.isNotEmpty
            ? _arabicText
            : 'تعريب لايف نشط فوق الألعاب والفيديو — اسحب لتحريك الشريط',
        original: _extractedText,
      );
      setState(() => _overlayActive = ok);
    }
  }

  Future<void> _scanImage(ImageSource source) async {
    setState(() => _busy = true);
    try {
      final rawText = await _ocr.pickAndRecognizeText(source: source);
      if (rawText == null || rawText.isEmpty) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('لم يتم اكتشاف نص واضح في الصورة.')),
        );
        return;
      }

      final tr = await widget.translator.translate(
        rawText,
        sourceLang: 'en',
        sourceType: 'screen',
      );
      if (!mounted) return;
      setState(() {
        _extractedText = rawText;
        _arabicText = tr.translatedText;
        _engineUsed = '${tr.isOffline ? "بدون إنترنت" : "متصل"} • ${tr.engine}';
      });

      if (_overlayActive) {
        await NativeOverlayService.updateOverlayText(
          arabic: tr.translatedText,
          original: rawText,
        );
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('تعذر قراءة النص: $e')),
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // Floating Overlay Control Card
        Card(
          color: const Color(0xFF0F172A),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
            side: const BorderSide(color: Color(0x4438BDF8)),
          ),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Row(
                  children: [
                    Icon(Icons.layers, color: Color(0xFF38BDF8)),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'الشريط العائم فوق الألعاب والتطبيقات',
                        style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Text(
                  NativeOverlayService.supportsSystemOverlay
                      ? (_hasOverlayPerm
                          ? 'إذن العرض فوق التطبيقات مفعّل. يمكنك تشغيل الشريط العائم أثناء اللعب أو متابعة الفيديوهات.'
                          : 'يلزم منح إذن «العرض فوق التطبيقات الأخرى» لعرض الترجمة فوق الألعاب والفيديوهات على أندرويد.')
                      : 'على iOS يعمل التعريب داخل المتصفح المدمج والتقاط الصور والكاميرا بدون إنترنت.',
                  style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _toggleFloatingOverlay,
                    style: FilledButton.styleFrom(
                      backgroundColor: _overlayActive
                          ? const Color(0xFFEF4444)
                          : const Color(0xFF0284C7),
                      padding: const EdgeInsets.symmetric(vertical: 12),
                    ),
                    icon: Icon(_overlayActive ? Icons.visibility_off : Icons.picture_in_picture_alt),
                    label: Text(
                      !_hasOverlayPerm && NativeOverlayService.supportsSystemOverlay
                          ? 'منح إذن الشريط العائم'
                          : (_overlayActive ? 'إخفاء الشريط العائم' : 'تشغيل الشريط العائم فوق الشاشة'),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        // On-Device OCR Card
        Card(
          color: const Color(0xFF0F172A),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'تعريب الشاشة ولقطات الألعاب (OCR محلي بدون إنترنت)',
                  style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _busy ? null : () => _scanImage(ImageSource.gallery),
                        icon: const Icon(Icons.photo_library),
                        label: const Text('لقطة شاشة / صورة'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: _busy ? null : () => _scanImage(ImageSource.camera),
                        icon: const Icon(Icons.camera_alt),
                        label: const Text('كاميرا فورية'),
                      ),
                    ),
                  ],
                ),
                if (_busy) ...[
                  const SizedBox(height: 16),
                  const Center(child: CircularProgressIndicator()),
                ],
                if (_arabicText.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: const Color(0xFF0B1222),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0x5538BDF8)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _engineUsed,
                          style: const TextStyle(fontSize: 11, color: Color(0xFF38BDF8)),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          _arabicText,
                          style: const TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                        ),
                        const Divider(height: 20),
                        Text(
                          _extractedText,
                          textDirection: TextDirection.ltr,
                          style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
                        ),
                      ],
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}
