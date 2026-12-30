import 'dart:convert';
import 'dart:io';

import 'package:google_mlkit_translation/google_mlkit_translation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../models/translation_models.dart';
import 'offline_lexicon.dart';

/// Unified Online / Offline (ML Kit On-Device + Lexicon) / Auto-Hybrid
/// Arabic translation engine for Android & iOS.
class TareebTranslationService {
  TareebTranslationService({http.Client? httpClient})
      : _http = httpClient ?? http.Client();

  final http.Client _http;
  final Map<String, TranslationResult> _memCache = {};

  static const String _prefModeKey = 'tareeb_mode';
  static const String _prefDesktopUrlKey = 'tareeb_desktop_url';
  static const String _prefHistoryKey = 'tareeb_history';

  static const Map<String, TranslateLanguage> supportedMlKitSources = {
    'en': TranslateLanguage.english,
    'fr': TranslateLanguage.french,
    'es': TranslateLanguage.spanish,
    'de': TranslateLanguage.german,
    'tr': TranslateLanguage.turkish,
    'ru': TranslateLanguage.russian,
    'ja': TranslateLanguage.japanese,
    'zh': TranslateLanguage.chinese,
  };

  static const Map<String, String> sourceLabelsAr = {
    'en': 'الإنجليزية ← العربية',
    'fr': 'الفرنسية ← العربية',
    'es': 'الإسبانية ← العربية',
    'de': 'الألمانية ← العربية',
    'tr': 'التركية ← العربية',
    'ru': 'الروسية ← العربية',
    'ja': 'اليابانية ← العربية',
    'zh': 'الصينية ← العربية',
  };

  ConnectionMode mode = ConnectionMode.auto;
  String desktopCompanionUrl = '';

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    mode = ConnectionMode.fromString(prefs.getString(_prefModeKey));
    desktopCompanionUrl = prefs.getString(_prefDesktopUrlKey) ?? '';
  }

  Future<void> setMode(ConnectionMode newMode) async {
    mode = newMode;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefModeKey, newMode.name);
  }

  Future<void> setDesktopCompanionUrl(String url) async {
    desktopCompanionUrl = url.trim();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_prefDesktopUrlKey, desktopCompanionUrl);
  }

  Future<TranslationResult> translate(
    String text, {
    String sourceLang = 'en',
    ConnectionMode? overrideMode,
    String sourceType = 'text',
    bool saveHistory = true,
  }) async {
    final cleaned = text.trim().replaceAll(RegExp(r'\s+'), ' ');
    final effectiveMode = overrideMode ?? mode;

    if (cleaned.isEmpty) {
      return const TranslationResult(
        sourceText: '',
        translatedText: '',
        sourceLang: 'auto',
        engine: 'noop',
        isOffline: true,
      );
    }

    if (OfflineLexicon.isMostlyArabic(cleaned)) {
      return TranslationResult(
        sourceText: cleaned,
        translatedText: cleaned,
        sourceLang: 'ar',
        engine: 'passthrough:arabic',
        isOffline: true,
      );
    }

    // Ultra-fast gaming/HUD glossary match
    if (cleaned.length <= 45) {
      final exact = OfflineLexicon.lookupExact(cleaned);
      if (exact != null) {
        final res = TranslationResult(
          sourceText: cleaned,
          translatedText: exact,
          sourceLang: sourceLang,
          engine: 'glossary:instant',
          isOffline: true,
        );
        if (saveHistory) await _appendHistory(sourceType, res);
        return res;
      }
    }

    final cacheKey = '${effectiveMode.name}|$sourceLang|$cleaned';
    if (_memCache.containsKey(cacheKey)) {
      final prev = _memCache[cacheKey]!;
      return TranslationResult(
        sourceText: prev.sourceText,
        translatedText: prev.translatedText,
        sourceLang: prev.sourceLang,
        engine: prev.engine,
        isOffline: prev.isOffline,
        cached: true,
      );
    }

    TranslationResult result;
    if (effectiveMode == ConnectionMode.offline) {
      result = await _translateOffline(cleaned, sourceLang);
    } else if (effectiveMode == ConnectionMode.online) {
      try {
        result = await _translateOnline(cleaned, sourceLang);
      } catch (_) {
        result = await _translateOffline(cleaned, sourceLang, isFallback: true);
      }
    } else {
      try {
        result = await _translateOnline(cleaned, sourceLang);
      } catch (_) {
        result = await _translateOffline(cleaned, sourceLang);
      }
    }

    _memCache[cacheKey] = result;
    if (saveHistory) await _appendHistory(sourceType, result);
    return result;
  }

  Future<TranslationResult> _translateOnline(
      String text, String sourceLang) async {
    // 1. Optional Desktop Companion Engine on local Wi-Fi
    if (desktopCompanionUrl.isNotEmpty) {
      try {
        final uri = Uri.parse(
            '${desktopCompanionUrl.replaceAll(RegExp(r'/+$'), '')}/api/translate');
        final resp = await _http
            .post(
              uri,
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({
                'text': text,
                'source_lang': sourceLang,
                'target_lang': 'ar',
                'mode': 'online',
              }),
            )
            .timeout(const Duration(seconds: 6));
        if (resp.statusCode == 200) {
          final data = jsonDecode(resp.body) as Map<String, dynamic>;
          final tr = (data['translated_text'] ?? '').toString().trim();
          if (tr.isNotEmpty) {
            return TranslationResult(
              sourceText: text,
              translatedText: tr,
              sourceLang: (data['source_lang'] ?? sourceLang).toString(),
              engine: 'companion:${data['engine'] ?? 'desktop'}',
              isOffline: false,
            );
          }
        }
      } catch (_) {
        // Fall through to public cloud endpoints
      }
    }

    // 2. Google Translate endpoint
    try {
      final sl = sourceLang.isEmpty ? 'auto' : sourceLang;
      final uri = Uri.https('translate.googleapis.com', '/translate_a/single', {
        'client': 'gtx',
        'sl': sl,
        'tl': 'ar',
        'dt': 't',
        'q': text,
      });
      final resp = await _http.get(uri).timeout(const Duration(seconds: 8));
      if (resp.statusCode == 200) {
        final data = jsonDecode(resp.body) as List<dynamic>;
        final segs = data.isNotEmpty && data[0] is List ? data[0] as List : [];
        final buffer = StringBuffer();
        for (final seg in segs) {
          if (seg is List && seg.isNotEmpty && seg[0] != null) {
            buffer.write(seg[0].toString());
          }
        }
        final out = buffer.toString().trim();
        if (out.isNotEmpty) {
          return TranslationResult(
            sourceText: text,
            translatedText: out,
            sourceLang: data.length > 2 && data[2] is String
                ? data[2] as String
                : sl,
            engine: 'online:google',
            isOffline: false,
          );
        }
      }
    } catch (_) {
      // Try MyMemory fallback
    }

    // 3. MyMemory API fallback
    final sl = sourceLang == 'auto' || sourceLang.isEmpty ? 'en' : sourceLang;
    final uri = Uri.https('api.mymemory.translated.net', '/get', {
      'q': text.length > 480 ? text.substring(0, 480) : text,
      'langpair': '$sl|ar',
    });
    final resp = await _http.get(uri).timeout(const Duration(seconds: 8));
    if (resp.statusCode == 200) {
      final data = jsonDecode(resp.body) as Map<String, dynamic>;
      final out =
          (data['responseData']?['translatedText'] ?? '').toString().trim();
      if (out.isNotEmpty) {
        return TranslationResult(
          sourceText: text,
          translatedText: out,
          sourceLang: sl,
          engine: 'online:mymemory',
          isOffline: false,
        );
      }
    }
    throw const SocketException('Online translation unavailable');
  }

  Future<TranslationResult> _translateOffline(
    String text,
    String sourceLang, {
    bool isFallback = false,
  }) async {
    final code = sourceLang == 'auto' ? 'en' : sourceLang;
    final mlSource = supportedMlKitSources[code] ?? TranslateLanguage.english;

    // Try Google ML Kit On-Device Neural Translation (Android & iOS)
    if (Platform.isAndroid || Platform.isIOS) {
      try {
        final modelManager = OnDeviceTranslatorModelManager();
        final arReady = await modelManager
            .isModelDownloaded(TranslateLanguage.arabic.bcpCode);
        final srcReady =
            await modelManager.isModelDownloaded(mlSource.bcpCode);
        if (arReady && srcReady) {
          final translator = OnDeviceTranslator(
            sourceLanguage: mlSource,
            targetLanguage: TranslateLanguage.arabic,
          );
          try {
            final translated = await translator.translateText(text);
            if (translated.trim().isNotEmpty) {
              return TranslationResult(
                sourceText: text,
                translatedText: translated.trim(),
                sourceLang: code,
                engine: isFallback
                    ? 'fallback:offline_mlkit'
                    : 'offline:mlkit_neural',
                isOffline: true,
              );
            }
          } finally {
            await translator.close();
          }
        }
      } catch (_) {
        // Fall through to bundled lexicon
      }
    }

    final local = OfflineLexicon.translateLocal(text);
    return TranslationResult(
      sourceText: text,
      translatedText: local,
      sourceLang: code,
      engine: isFallback ? 'fallback:offline_lexicon' : 'offline:lexicon',
      isOffline: true,
    );
  }

  Future<List<OfflinePackStatus>> listOfflinePacks() async {
    final results = <OfflinePackStatus>[];
    if (!(Platform.isAndroid || Platform.isIOS)) {
      for (final entry in sourceLabelsAr.entries) {
        results.add(OfflinePackStatus(
          code: entry.key,
          labelAr: entry.value,
          downloaded: false,
        ));
      }
      return results;
    }

    final manager = OnDeviceTranslatorModelManager();
    final arDownloaded =
        await manager.isModelDownloaded(TranslateLanguage.arabic.bcpCode);
    for (final entry in supportedMlKitSources.entries) {
      final srcDownloaded =
          await manager.isModelDownloaded(entry.value.bcpCode);
      results.add(OfflinePackStatus(
        code: entry.key,
        labelAr: sourceLabelsAr[entry.key] ?? entry.key,
        downloaded: arDownloaded && srcDownloaded,
      ));
    }
    return results;
  }

  Future<bool> downloadOfflinePack(String sourceCode) async {
    if (!(Platform.isAndroid || Platform.isIOS)) return false;
    final mlSource =
        supportedMlKitSources[sourceCode] ?? TranslateLanguage.english;
    final manager = OnDeviceTranslatorModelManager();
    final okAr =
        await manager.downloadModel(TranslateLanguage.arabic.bcpCode);
    final okSrc = await manager.downloadModel(mlSource.bcpCode);
    return okAr && okSrc;
  }

  Future<void> _appendHistory(String sourceType, TranslationResult res) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final existingRaw = prefs.getStringList(_prefHistoryKey) ?? <String>[];
      final entry = HistoryEntry(
        sourceType: sourceType,
        sourceText: res.sourceText,
        translatedText: res.translatedText,
        engine: res.engine,
        isOffline: res.isOffline,
        timestampMs: DateTime.now().millisecondsSinceEpoch,
      );
      final updated = [jsonEncode(entry.toJson()), ...existingRaw];
      if (updated.length > 50) updated.removeRange(50, updated.length);
      await prefs.setStringList(_prefHistoryKey, updated);
    } catch (_) {}
  }

  Future<List<HistoryEntry>> getHistory() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getStringList(_prefHistoryKey) ?? <String>[];
    return raw
        .map((e) {
          try {
            return HistoryEntry.fromJson(jsonDecode(e) as Map<String, dynamic>);
          } catch (_) {
            return null;
          }
        })
        .whereType<HistoryEntry>()
        .toList();
  }

  Future<void> clearHistory() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_prefHistoryKey);
  }
}
