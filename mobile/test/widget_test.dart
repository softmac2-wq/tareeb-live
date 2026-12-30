import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:tareeb_live/main.dart';
import 'package:tareeb_live/models/translation_models.dart';
import 'package:tareeb_live/services/offline_lexicon.dart';
import 'package:tareeb_live/services/translation_service.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('OfflineLexicon', () {
    test('detects Arabic text accurately', () {
      expect(OfflineLexicon.isMostlyArabic('مرحباً بك في تعريب لايف'), isTrue);
      expect(OfflineLexicon.isMostlyArabic('Press Start to Continue'), isFalse);
    });

    test('translates gaming HUD and subtitle phrases offline', () {
      expect(OfflineLexicon.translateLocal('Game Over'), 'انتهت اللعبة');
      expect(OfflineLexicon.translateLocal('Press any key to continue'),
          'اضغط أي مفتاح للمتابعة');
      expect(OfflineLexicon.translateLocal('Mission complete!'), 'اكتملت المهمة');
      expect(OfflineLexicon.translateLocal('Hello everyone'), 'مرحباً بالجميع');
    });
  });

  group('TareebTranslationService', () {
    test('translates offline and records history', () async {
      final service = TareebTranslationService();
      await service.init();
      await service.setMode(ConnectionMode.offline);

      final res = await service.translate('Level Up', sourceLang: 'en');
      expect(res.translatedText, 'ارتقاء المستوى');
      expect(res.isOffline, isTrue);

      final history = await service.getHistory();
      expect(history, isNotEmpty);
      expect(history.first.translatedText, 'ارتقاء المستوى');
    });

    test('passes through existing Arabic text without distortion', () async {
      final service = TareebTranslationService();
      await service.init();
      final res = await service.translate('هذا نص عربي جاهز');
      expect(res.translatedText, 'هذا نص عربي جاهز');
      expect(res.engine, 'passthrough:arabic');
    });
  });

  testWidgets('TareebLiveApp renders RTL UI and switches Online/Offline modes',
      (WidgetTester tester) async {
    final translator = TareebTranslationService();
    await translator.init();

    await tester.pumpWidget(TareebLiveApp(translator: translator));
    await tester.pumpAndSettle();

    expect(find.text('تعريب لايف'), findsOneWidget);
    expect(find.text('تلقائي'), findsOneWidget);
    expect(find.text('متصل'), findsOneWidget);
    expect(find.text('بدون إنترنت'), findsOneWidget);

    // Switch to Offline mode
    await tester.tap(find.text('بدون إنترنت'));
    await tester.pumpAndSettle();
    expect(translator.mode, ConnectionMode.offline);

    // Navigate to Instant Text tab and translate offline
    await tester.tap(find.text('نصوص'));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField).first, 'Victory');
    await tester.tap(find.text('عرّب الآن'));
    await tester.pumpAndSettle();

    expect(find.text('نصر'), findsWidgets);
  });
}
