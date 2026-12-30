import 'package:material_ui/material_ui.dart';

import '../models/translation_models.dart';
import '../services/translation_service.dart';
import 'browser_tab.dart';
import 'live_audio_tab.dart';
import 'offline_models_tab.dart';
import 'screen_ocr_tab.dart';
import 'text_tab.dart';

/// Main RTL Arabic Navigation Shell with Online / Offline / Auto Switcher.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  Future<void> _changeMode(ConnectionMode mode) async {
    await widget.translator.setMode(mode);
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      LiveAudioTab(translator: widget.translator),
      ScreenOcrTab(translator: widget.translator),
      BrowserTab(translator: widget.translator),
      TextTab(translator: widget.translator),
      OfflineModelsTab(translator: widget.translator),
    ];

    return Directionality(
      textDirection: TextDirection.rtl,
      child: Scaffold(
        backgroundColor: const Color(0xFF070B14),
        appBar: AppBar(
          backgroundColor: const Color(0xFF0F172A),
          title: const Row(
            children: [
              CircleAvatar(
                radius: 15,
                backgroundColor: Color(0xFF2563EB),
                child: Text(
                  'ع',
                  style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                ),
              ),
              SizedBox(width: 10),
              Text(
                'تعريب لايف',
                style: TextStyle(fontWeight: FontWeight.w800),
              ),
            ],
          ),
          bottom: PreferredSize(
            preferredSize: const Size.fromHeight(50),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(12, 0, 12, 10),
              child: SegmentedButton<ConnectionMode>(
                segments: const [
                  ButtonSegment(
                    value: ConnectionMode.auto,
                    label: Text('تلقائي'),
                    icon: Icon(Icons.auto_awesome, size: 16),
                  ),
                  ButtonSegment(
                    value: ConnectionMode.online,
                    label: Text('متصل'),
                    icon: Icon(Icons.cloud_done, size: 16),
                  ),
                  ButtonSegment(
                    value: ConnectionMode.offline,
                    label: Text('بدون إنترنت'),
                    icon: Icon(Icons.offline_bolt, size: 16),
                  ),
                ],
                selected: {widget.translator.mode},
                onSelectionChanged: (s) => _changeMode(s.first),
              ),
            ),
          ),
        ),
        body: IndexedStack(index: _index, children: pages),
        bottomNavigationBar: NavigationBar(
          backgroundColor: const Color(0xFF0F172A),
          selectedIndex: _index,
          onDestinationSelected: (i) => setState(() => _index = i),
          destinations: const [
            NavigationDestination(icon: Icon(Icons.graphic_eq), label: 'فيديو/صوت'),
            NavigationDestination(icon: Icon(Icons.sports_esports), label: 'شاشة/ألعاب'),
            NavigationDestination(icon: Icon(Icons.public), label: 'متصفح'),
            NavigationDestination(icon: Icon(Icons.translate), label: 'نصوص'),
            NavigationDestination(icon: Icon(Icons.download_for_offline), label: 'أوفلاين'),
          ],
        ),
      ),
    );
  }
}
