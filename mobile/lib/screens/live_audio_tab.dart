import 'package:material_ui/material_ui.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../models/translation_models.dart';
import '../services/native_overlay_service.dart';
import '../services/translation_service.dart';

/// Live Video & Audio Speech-to-Arabic Subtitle Screen (works even if video has no text).
class LiveAudioTab extends StatefulWidget {
  const LiveAudioTab({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<LiveAudioTab> createState() => _LiveAudioTabState();
}

class _LiveAudioTabState extends State<LiveAudioTab> {
  final SpeechToText _speech = SpeechToText();
  bool _speechAvailable = false;
  bool _listening = false;
  bool _pushToOverlay = true;
  String _selectedLocale = 'en_US';
  String _liveOriginal = 'اضغط «بدء التعريب المباشر» لالتقاط صوت أي فيديو أو حديث وتحويله لترجمة عربية فورية';
  String _liveArabic = 'تعريب الفيديو والصوت المباشر جاهز';
  String _engineLabel = 'جاهز';
  final List<Map<String, String>> _liveFeed = [];

  @override
  void initState() {
    super.initState();
    _initSpeech();
  }

  Future<void> _initSpeech() async {
    try {
      final available = await _speech.initialize(
        onStatus: (status) {
          if (!mounted) return;
          if (status == 'done' || status == 'notListening') {
            setState(() => _listening = false);
          }
        },
        onError: (_) {
          if (mounted) setState(() => _listening = false);
        },
      );
      if (mounted) setState(() => _speechAvailable = available);
    } catch (_) {
      if (mounted) setState(() => _speechAvailable = false);
    }
  }

  Future<void> _toggleListening() async {
    if (_listening) {
      await _speech.stop();
      setState(() => _listening = false);
      return;
    }

    if (!_speechAvailable) {
      await _initSpeech();
      if (!_speechAvailable) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('خدمة التعرف على الصوت غير متاحة على هذا الجهاز أو تحتاج إذن الميكروفون.'),
          ),
        );
        return;
      }
    }

    setState(() {
      _listening = true;
      _engineLabel = '🔴 يستمع الآن...';
    });

    await _speech.listen(
      listenOptions: SpeechListenOptions(
        localeId: _selectedLocale,
        onDevice: widget.translator.mode == ConnectionMode.offline,
        partialResults: true,
        listenMode: ListenMode.dictation,
      ),
      onResult: (res) async {
        final spoken = res.recognizedWords.trim();
        if (spoken.isEmpty) return;
        setState(() => _liveOriginal = spoken);

        final translated = await widget.translator.translate(
          spoken,
          sourceLang: _selectedLocale.split('_').first,
          sourceType: 'video',
          saveHistory: res.finalResult,
        );
        if (!mounted) return;
        setState(() {
          _liveArabic = translated.translatedText;
          _engineLabel = '${translated.isOffline ? "بدون إنترنت" : "متصل"} • ${translated.engine}';
          if (res.finalResult) {
            _liveFeed.insert(0, {
              'orig': spoken,
              'ar': translated.translatedText,
            });
            if (_liveFeed.length > 25) _liveFeed.removeLast();
          }
        });

        if (_pushToOverlay) {
          await NativeOverlayService.updateOverlayText(
            arabic: translated.translatedText,
            original: spoken,
          );
        }
      },
    );
  }

  @override
  void dispose() {
    _speech.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // Live Subtitle Stage
        Container(
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              colors: [Color(0xFF0E1B34), Color(0xFF13264A)],
              begin: Alignment.topRight,
              end: Alignment.bottomLeft,
            ),
            borderRadius: BorderRadius.circular(18),
            border: Border.all(
              color: _listening ? const Color(0xFFEF4444) : const Color(0xFF38BDF8),
              width: 1.3,
            ),
          ),
          child: Column(
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                decoration: BoxDecoration(
                  color: const Color(0x2838BDF8),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: Text(
                  _engineLabel,
                  style: const TextStyle(color: Color(0xFF38BDF8), fontSize: 12),
                ),
              ),
              const SizedBox(height: 14),
              Text(
                _liveArabic,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                  color: Colors.white,
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 10),
              Text(
                _liveOriginal,
                textDirection: TextDirection.ltr,
                textAlign: TextAlign.center,
                style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),

        // Controls Card
        Card(
          color: const Color(0xFF0F172A),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: _selectedLocale,
                  dropdownColor: const Color(0xFF16213A),
                  decoration: const InputDecoration(
                    labelText: 'لغة الصوت في الفيديو',
                    border: OutlineInputBorder(),
                  ),
                  items: const [
                    DropdownMenuItem(value: 'en_US', child: Text('الإنجليزية (English)')),
                    DropdownMenuItem(value: 'fr_FR', child: Text('الفرنسية (Français)')),
                    DropdownMenuItem(value: 'es_ES', child: Text('الإسبانية (Español)')),
                    DropdownMenuItem(value: 'de_DE', child: Text('الألمانية (Deutsch)')),
                    DropdownMenuItem(value: 'ja_JP', child: Text('اليابانية (日本語)')),
                    DropdownMenuItem(value: 'tr_TR', child: Text('التركية (Türkçe)')),
                  ],
                  onChanged: (v) {
                    if (v != null) setState(() => _selectedLocale = v);
                  },
                ),
                const SizedBox(height: 10),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('إرسال الترجمة للشريط العائم فوق التطبيقات'),
                  subtitle: const Text(
                    'يعرض الترجمة فوق اليوتيوب أو أي مشغل فيديو أثناء التشغيل',
                    style: TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
                  ),
                  value: _pushToOverlay,
                  onChanged: (v) => setState(() => _pushToOverlay = v),
                ),
                const SizedBox(height: 10),
                FilledButton.icon(
                  onPressed: _toggleListening,
                  style: FilledButton.styleFrom(
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    backgroundColor:
                        _listening ? const Color(0xFFEF4444) : const Color(0xFF2563EB),
                  ),
                  icon: Icon(_listening ? Icons.stop_circle : Icons.mic),
                  label: Text(
                    _listening ? 'إيقاف التعريب المباشر' : 'بدء التعريب الصوتي المباشر للفيديو',
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        if (_liveFeed.isNotEmpty) ...[
          const Text(
            'سجل الترجمة الحية',
            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
          ),
          const SizedBox(height: 8),
          ..._liveFeed.map(
            (item) => Card(
              color: const Color(0xFF0F172A),
              margin: const EdgeInsets.only(bottom: 8),
              child: ListTile(
                title: Text(item['ar'] ?? '', style: const TextStyle(fontWeight: FontWeight.bold)),
                subtitle: Text(
                  item['orig'] ?? '',
                  textDirection: TextDirection.ltr,
                  style: const TextStyle(color: Color(0xFF94A3B8)),
                ),
              ),
            ),
          ),
        ],
      ],
    );
  }
}
