// Data models for Ta'reeb Live mobile application.

enum ConnectionMode {
  auto,
  online,
  offline;

  String get labelAr {
    switch (this) {
      case ConnectionMode.auto:
        return 'تلقائي ذكي';
      case ConnectionMode.online:
        return 'متصل';
      case ConnectionMode.offline:
        return 'بدون إنترنت';
    }
  }

  static ConnectionMode fromString(String? raw) {
    switch (raw) {
      case 'online':
        return ConnectionMode.online;
      case 'offline':
        return ConnectionMode.offline;
      default:
        return ConnectionMode.auto;
    }
  }
}

class TranslationResult {
  const TranslationResult({
    required this.sourceText,
    required this.translatedText,
    required this.sourceLang,
    required this.engine,
    required this.isOffline,
    this.cached = false,
  });

  final String sourceText;
  final String translatedText;
  final String sourceLang;
  final String engine;
  final bool isOffline;
  final bool cached;
}

class HistoryEntry {
  const HistoryEntry({
    required this.sourceType,
    required this.sourceText,
    required this.translatedText,
    required this.engine,
    required this.isOffline,
    required this.timestampMs,
  });

  final String sourceType;
  final String sourceText;
  final String translatedText;
  final String engine;
  final bool isOffline;
  final int timestampMs;

  Map<String, dynamic> toJson() => {
        'sourceType': sourceType,
        'sourceText': sourceText,
        'translatedText': translatedText,
        'engine': engine,
        'isOffline': isOffline,
        'timestampMs': timestampMs,
      };

  factory HistoryEntry.fromJson(Map<String, dynamic> map) => HistoryEntry(
        sourceType: (map['sourceType'] ?? 'text') as String,
        sourceText: (map['sourceText'] ?? '') as String,
        translatedText: (map['translatedText'] ?? '') as String,
        engine: (map['engine'] ?? '') as String,
        isOffline: (map['isOffline'] ?? false) as bool,
        timestampMs: (map['timestampMs'] ?? 0) as int,
      );
}

class OfflinePackStatus {
  const OfflinePackStatus({
    required this.code,
    required this.labelAr,
    required this.downloaded,
  });

  final String code;
  final String labelAr;
  final bool downloaded;
}
