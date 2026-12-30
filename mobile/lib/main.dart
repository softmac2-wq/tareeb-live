import 'package:material_ui/material_ui.dart';

import 'screens/home_shell.dart';
import 'services/translation_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final translator = TareebTranslationService();
  await translator.init();
  runApp(TareebLiveApp(translator: translator));
}

class TareebLiveApp extends StatelessWidget {
  const TareebLiveApp({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'تعريب لايف — Ta\'reeb Live',
      debugShowCheckedModeBanner: false,
      locale: const Locale('ar'),
      supportedLocales: const [Locale('ar'), Locale('en')],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      theme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        colorSchemeSeed: const Color(0xFF0EA5E9),
        scaffoldBackgroundColor: const Color(0xFF070B14),
      ),
      home: HomeShell(translator: translator),
    );
  }
}
