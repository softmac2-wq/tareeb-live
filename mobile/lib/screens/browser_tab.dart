import 'dart:convert';
import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../services/translation_service.dart';

/// Smart Translated Mobile Browser for Articles, Websites, and Web Videos.
class BrowserTab extends StatefulWidget {
  const BrowserTab({super.key, required this.translator});

  final TareebTranslationService translator;

  @override
  State<BrowserTab> createState() => _BrowserTabState();
}

class _BrowserTabState extends State<BrowserTab> {
  final TextEditingController _urlController =
      TextEditingController(text: 'https://en.wikipedia.org/wiki/Artificial_intelligence');
  WebViewController? _webController;
  bool _translatingPage = false;
  String _status = 'افتح أي مقال أو موقع واضغط «عرّب الصفحة»';

  @override
  void initState() {
    super.initState();
    if (Platform.isAndroid || Platform.isIOS) {
      _webController = WebViewController()
        ..setJavaScriptMode(JavaScriptMode.unrestricted)
        ..loadRequest(Uri.parse(_urlController.text));
    }
  }

  void _navigate() {
    var url = _urlController.text.trim();
    if (url.isEmpty) return;
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      url = 'https://$url';
      _urlController.text = url;
    }
    _webController?.loadRequest(Uri.parse(url));
  }

  Future<void> _translateCurrentWebPage() async {
    final controller = _webController;
    if (controller == null) return;
    setState(() {
      _translatingPage = true;
      _status = '⏳ جارٍ استخراج فقرات الصفحة وتعريبها...';
    });

    try {
      const extractJs = '''
        (function() {
          const nodes = Array.from(document.querySelectorAll('h1,h2,h3,p,li'))
            .filter(el => !el.classList.contains('tareeb-ar-node') && (el.innerText || '').trim().length >= 16)
            .slice(0, 35);
          return JSON.stringify(nodes.map((el, i) => {
            el.setAttribute('data-tareeb-idx', String(i));
            return el.innerText.trim().slice(0, 500);
          }));
        })();
      ''';

      final rawResult = await controller.runJavaScriptReturningResult(extractJs);
      var jsonStr = rawResult.toString();
      if (jsonStr.startsWith('"') && jsonStr.endsWith('"')) {
        jsonStr = jsonDecode(jsonStr) as String;
      }
      final list = (jsonDecode(jsonStr) as List<dynamic>).map((e) => e.toString()).toList();
      if (list.isEmpty) {
        setState(() => _status = 'لم يُعثر على فقرات قابلة للتعريب.');
        return;
      }

      final translatedMap = <String, String>{};
      for (var i = 0; i < list.length; i++) {
        final tr = await widget.translator.translate(
          list[i],
          sourceLang: 'auto',
          sourceType: 'article',
          saveHistory: false,
        );
        translatedMap['$i'] = tr.translatedText;
      }

      final payload = jsonEncode(translatedMap);
      final injectJs = '''
        (function(map) {
          document.querySelectorAll('.tareeb-ar-node').forEach(n => n.remove());
          Object.keys(map).forEach(k => {
            const el = document.querySelector('[data-tareeb-idx="' + k + '"]');
            if (!el) return;
            const div = document.createElement('div');
            div.className = 'tareeb-ar-node';
            div.dir = 'rtl';
            div.style.cssText = 'margin:6px 0 12px;padding:10px 12px;background:#0b1020;color:#fff;border-right:4px solid #38bdf8;border-radius:8px;font-size:15px;line-height:1.6;text-align:right;';
            div.textContent = map[k];
            el.insertAdjacentElement('afterend', div);
          });
        })($payload);
      ''';

      await controller.runJavaScript(injectJs);
      setState(() => _status = '✅ تم تعريب ${list.length} فقرة داخل الصفحة');
    } catch (e) {
      setState(() => _status = 'تعذر التعريب: $e');
    } finally {
      if (mounted) setState(() => _translatingPage = false);
    }
  }

  @override
  void dispose() {
    _urlController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 10, 12, 6),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _urlController,
                  textDirection: TextDirection.ltr,
                  decoration: const InputDecoration(
                    isDense: true,
                    hintText: 'https://...',
                    border: OutlineInputBorder(),
                  ),
                  onSubmitted: (_) => _navigate(),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: _navigate,
                icon: const Icon(Icons.arrow_forward),
                tooltip: 'انتقال',
              ),
              const SizedBox(width: 6),
              FilledButton.icon(
                onPressed: _translatingPage ? null : _translateCurrentWebPage,
                icon: const Icon(Icons.translate, size: 18),
                label: const Text('عرّب'),
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  _status,
                  style: const TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
                ),
              ),
            ],
          ),
        ),
        Expanded(
          child: _webController != null
              ? WebViewWidget(controller: _webController!)
              : const Center(
                  child: Text('المتصفح المدمج يعمل على أجهزة Android و iOS.'),
                ),
        ),
      ],
    );
  }
}
