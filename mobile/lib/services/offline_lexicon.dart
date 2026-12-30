// Instant zero-download offline Arabic gaming, UI, subtitle, and phrase lexicon.

class OfflineLexicon {
  static final RegExp _arabicRe = RegExp(r'[\u0600-\u06FF]');

  static const Map<String, String> phraseMap = {
    'press start': 'اضغط ابدأ',
    'press any key': 'اضغط أي مفتاح',
    'press any button': 'اضغط أي زر',
    'press any key to continue': 'اضغط أي مفتاح للمتابعة',
    'new game': 'لعبة جديدة',
    'continue': 'متابعة',
    'resume': 'استئناف',
    'resume game': 'استئناف اللعبة',
    'load game': 'تحميل لعبة',
    'save game': 'حفظ اللعبة',
    'game over': 'انتهت اللعبة',
    'you died': 'لقد مت',
    'mission failed': 'فشلت المهمة',
    'mission complete': 'اكتملت المهمة',
    'quest completed': 'اكتملت المهمة',
    'level up': 'ارتقاء المستوى',
    'victory': 'نصر',
    'defeat': 'هزيمة',
    'main menu': 'القائمة الرئيسية',
    'settings': 'الإعدادات',
    'options': 'الخيارات',
    'inventory': 'الحقيبة',
    'weapons': 'الأسلحة',
    'health': 'الصحة',
    'mana': 'السحر',
    'stamina': 'التحمل',
    'shield': 'الدرع',
    'ammo': 'الذخيرة',
    'reload': 'إعادة التلقيم',
    'low health': 'صحة منخفضة',
    'respawn': 'إعادة الظهور',
    'checkpoint': 'نقطة حفظ',
    'loading': 'جارٍ التحميل',
    'loading...': 'جارٍ التحميل...',
    'please wait': 'يرجى الانتظار',
    'single player': 'لاعب واحد',
    'multiplayer': 'متعدد اللاعبين',
    'boss fight': 'قتال الزعيم',
    'objective': 'الهدف',
    'new objective': 'هدف جديد',
    'headshot': 'إصابة بالرأس',
    'watch out': 'انتبه',
    'be careful': 'كن حذراً',
    'follow me': 'اتبعني',
    'play': 'تشغيل',
    'pause': 'إيقاف مؤقت',
    'quit': 'خروج',
    'exit': 'خروج',
    'back': 'رجوع',
    'next': 'التالي',
    'previous': 'السابق',
    'skip': 'تخطي',
    'confirm': 'تأكيد',
    'cancel': 'إلغاء',
    'hello': 'مرحباً',
    'hello everyone': 'مرحباً بالجميع',
    'hello world': 'مرحباً بالعالم',
    'welcome': 'أهلاً وسهلاً',
    'welcome back': 'أهلاً بعودتك',
    'good morning': 'صباح الخير',
    'good evening': 'مساء الخير',
    'good night': 'تصبح على خير',
    'how are you': 'كيف حالك؟',
    'thank you': 'شكراً لك',
    'thanks': 'شكراً',
    'thanks for watching': 'شكراً للمشاهدة',
    'in this video': 'في هذا الفيديو',
    'no problem': 'لا مشكلة',
    'let\'s go': 'هيا بنا',
    'what happened': 'ماذا حدث؟',
    'are you ready': 'هل أنت جاهز؟',
    'offline mode': 'وضع عدم الاتصال',
    'online mode': 'وضع الاتصال بالإنترنت',
    'artificial intelligence': 'الذكاء الاصطناعي',
    'real-time translation': 'الترجمة الفورية',
    'real-time': 'فوري',
    'full-screen': 'ملء الشاشة',
    'on-screen': 'على الشاشة',
    'built-in': 'مدمج',
  };

  static const Map<String, String> wordMap = {
    'the': '',
    'a': '',
    'an': '',
    'and': 'و',
    'or': 'أو',
    'but': 'لكن',
    'in': 'في',
    'on': 'على',
    'to': 'إلى',
    'for': 'لـ',
    'with': 'مع',
    'without': 'بدون',
    'from': 'من',
    'of': 'من',
    'this': 'هذا',
    'that': 'ذلك',
    'is': 'هو',
    'are': 'هم',
    'not': 'ليس',
    'yes': 'نعم',
    'no': 'لا',
    'new': 'جديد',
    'good': 'جيد',
    'fast': 'سريع',
    'start': 'ابدأ',
    'stop': 'توقف',
    'play': 'تشغيل',
    'watch': 'مشاهدة',
    'read': 'قراءة',
    'translate': 'ترجمة',
    'arabic': 'العربية',
    'english': 'الإنجليزية',
    'video': 'فيديو',
    'audio': 'صوت',
    'text': 'نص',
    'screen': 'شاشة',
    'article': 'مقال',
    'game': 'لعبة',
    'player': 'لاعب',
    'enemy': 'عدو',
    'weapon': 'سلاح',
    'level': 'مستوى',
    'mission': 'مهمة',
    'world': 'عالم',
    'online': 'متصل',
    'offline': 'بدون إنترنت',
    'live': 'مباشر',
    'ready': 'جاهز',
    'complete': 'مكتمل',
    'failed': 'فشل',
    'error': 'خطأ',
    'settings': 'الإعدادات',
    'menu': 'القائمة',
    'continue': 'متابعة',
  };

  static bool isMostlyArabic(String text) {
    final letters = text.runes.where((r) =>
        (r >= 0x41 && r <= 0x5A) ||
        (r >= 0x61 && r <= 0x7A) ||
        (r >= 0x0600 && r <= 0x06FF));
    if (letters.isEmpty) return false;
    final arCount = _arabicRe.allMatches(text).length;
    return (arCount / letters.length) >= 0.65;
  }

  static String? lookupExact(String text) {
    final normalized = text.trim().toLowerCase().replaceAll(RegExp(r'\s+'), ' ');
    final noPunct = normalized.replaceAll(RegExp(r'[!.?:;]+$'), '');
    return phraseMap[normalized] ?? phraseMap[noPunct];
  }

  static String translateLocal(String text) {
    final cleaned = text.trim();
    if (cleaned.isEmpty || isMostlyArabic(cleaned)) return cleaned;

    final exact = lookupExact(cleaned);
    if (exact != null) return exact;

    var working = cleaned;
    final sortedPhrases = phraseMap.entries
        .where((e) => e.key.contains(' ') || e.key.contains('-'))
        .toList()
      ..sort((a, b) => b.key.length.compareTo(a.key.length));

    for (final entry in sortedPhrases) {
      final re = RegExp(r'\b' + RegExp.escape(entry.key) + r'\b', caseSensitive: false);
      if (re.hasMatch(working)) {
        working = working.replaceAll(re, entry.value);
      }
    }

    final out = working.replaceAllMapped(RegExp(r"[A-Za-z']+"), (match) {
      final token = match.group(0)!;
      final low = token.toLowerCase();
      if (phraseMap.containsKey(low)) return phraseMap[low]!;
      if (wordMap.containsKey(low)) return wordMap[low]!;
      return token;
    });

    return out.replaceAll(RegExp(r'\s+'), ' ').trim();
  }
}
