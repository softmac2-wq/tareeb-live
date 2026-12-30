# تعريب لايف — Ta'reeb Live 🌍🎬🎮

تطبيق تعريب فوري شامل بنسختين (**نسخة للكمبيوتر** + **نسخة للجوال Android و iOS** + **إضافة للمتصفح**)، يدعم **وضع الاتصال بالإنترنت** و**وضع العمل بدون إنترنت 100%**.

## 📥 روابط التنزيل المباشرة (كل نسخة منفصلة)

| المنصة | الملف | الوصف |
| :--- | :--- | :--- |
| **أندرويد (Android)** | [`tareeb-live-android-arm64.apk`](https://github.com/softmac2-wq/tareeb-live/releases/latest/download/tareeb-live-android-arm64.apk) | النسخة الخفيفة لمعظم الجوالات الحديثة (64-bit) |
| **أندرويد قديم (32-bit)** | [`tareeb-live-android-armeabi-v7a.apk`](https://github.com/softmac2-wq/tareeb-live/releases/latest/download/tareeb-live-android-armeabi-v7a.apk) | للأجهزة الأقدم (32-bit) |
| **الكمبيوتر (Win/Mac/Linux)** | [`tareeb-live-desktop.zip`](https://github.com/softmac2-wq/tareeb-live/releases/latest/download/tareeb-live-desktop.zip) | المحرك + الواجهة العربية + الشريط العائم + غلاف Electron |
| **إضافة المتصفح (Chrome/Edge/Brave)** | [`tareeb-live-extension.zip`](https://github.com/softmac2-wq/tareeb-live/releases/latest/download/tareeb-live-extension.zip) | إضافة Manifest V3 جاهزة للتثبيت الفوري |
| **آيفون (iOS)** | [صفحة الإصدارات / Actions](https://github.com/softmac2-wq/tareeb-live/releases/latest) | ملف `.ipa` غير موقّع يُبنى تلقائياً عبر GitHub Actions (macOS) |

---

## ✨ المميزات الرئيسية

1. **تعريب أي فيديو أو صوت مباشرة — حتى بدون أي نص أو ملف ترجمة**
   - **على الكمبيوتر:** يستمع لصوت أي فيديو/تبويب/ميكروفون أو يحلل ملفات الفيديو (`mp4`, `mkv`, `webm`, `mp3`, `wav`) باستخدام **FFmpeg + Faster-Whisper (أوفلاين محلي)** أو Whisper API، ويولّد ترجمة عربية فورية متزامنة مع تصدير ملفات `.srt` و `.vtt` (عربي فقط أو مزدوج).
   - **على الجوال (Android & iOS):** تعريب صوتي مباشر لحظي مع دعم التعرف المحلي على الجهاز (`onDevice`) في وضع عدم الاتصال، وإرسال الترجمة مباشرة للشريط العائم فوق التطبيقات.
2. **تعريب الشاشة والألعاب (Screen & Game OCR)**
   - **على الكمبيوتر:** التقاط شاشة/نافذة لعبة مباشرة مع كاشف تغيّر الإطارات (Frame-Diff) لتقليل استهلاك المعالج، ومحرك **Tesseract OCR المحلي** مع تحسين تلقائي للخلفيات الداكنة في الألعاب، وقاموس فوري لمصطلحات الألعاب، وشريط عائم شفاف فوق الألعاب (`Electron` مع اختصارات `Ctrl+Shift+T` و `Ctrl+Shift+G` للـ Click-Through).
   - **على أندرويد:** خدمة أمامية أصلية (`FloatingOverlayService` عبر `TYPE_APPLICATION_OVERLAY`) تعرض شريطاً عائماً قابلاً للسحب فوق الألعاب والفيديوهات، مع **Google ML Kit On-Device OCR** لقراءة لقطات الشاشة والكاميرا بدون إنترنت.
3. **تعريب المقالات وصفحات الإنترنت والفيديوهات أونلاين**
   - **قارئ مقالات عربي مدمج** في نسخة الكمبيوتر.
   - **متصفح معرّب مدمج** في نسخة الجوال (Android & iOS) يعرّب فقرات أي مقال بنقرة واحدة.
   - **إضافة متصفح جاهزة (`extension/`)** لـ Chrome / Edge / Brave تعرّب الصفحات والنصوص المحددة وفيديوهات HTML5 مباشرة.
4. **وضع متصل بالإنترنت + وضع بدون إنترنت + وضع تلقائي ذكي**
   - **تلقائي ذكي (`Auto`):** يستخدم المحركات السحابية عند توفر الإنترنت ويتحوّل تلقائياً للأوفلاين عند انقطاعه بدون توقف.
   - **متصل (`Online`):** Google Translate، احتياطي MyMemory، LibreTranslate، ودعم مفاتيح ذكاء اصطناعي مخصصة (OpenAI / Gemini / Groq / DeepSeek / Ollama).
   - **بدون إنترنت (`Offline`):**
     - الكمبيوتر: **Argos Translate Neural MT** + **Faster-Whisper** + **Tesseract OCR** + قاموس ألعاب وواجهات مدمج يعمل فوراً بدون تحميل.
     - الجوال: **Google ML Kit On-Device Translation** + **ML Kit On-Device OCR** + قاموس ألعاب وواجهات مدمج.

---

## 📁 هيكل المشروع

```text
tareeb-live/
├── desktop/               # نسخة الكمبيوتر (Windows / macOS / Linux)
│   ├── engine/            # المحرك الأساسي (FastAPI + WebSockets + Whisper + Tesseract + Argos + SQLite)
│   ├── ui/                # واجهة التحكم العربية (RTL) + الشريط العائم الشفاف
│   ├── electron/          # غلاف Electron للتطبيق المكتبي والشريط العائم فوق الألعاب + بناء exe/dmg/AppImage
│   ├── overlay_native.py  # شريط عائم مستقل خفيف (Tkinter) بدون الحاجة لـ Electron
│   ├── run_desktop.py     # مشغّل نسخة الكمبيوتر
│   └── tests/             # اختبارات آلية شاملة (pytest)
├── extension/             # إضافة المتصفح (Chrome / Edge Manifest V3)
└── mobile/                # نسخة الجوال (Flutter — Android & iOS)
    ├── lib/               # واجهة RTL عربية + محرك متصل/أوفلاين + OCR + متصفح معرّب + صوت مباشر
    ├── android/           # كود Kotlin أصلي للشريط العائم فوق التطبيقات والألعاب (FloatingOverlayService)
    ├── ios/               # إعدادات Swift و Info.plist لأجهزة iPhone / iPad
    └── test/              # اختبارات الوحدة والواجهات (flutter test)
```

---

## 🚀 التشغيل والبناء

### 1) نسخة الكمبيوتر (Windows / macOS / Linux)

```bash
cd desktop
python3 -m venv .venv
source .venv/bin/activate   # على ويندوز: .venv\Scripts\activate
pip install -r requirements.txt
python run_desktop.py --open-browser
```

- لتشغيل الشريط العائم المستقل مباشرة: `python run_desktop.py --open-browser --native-overlay`
- لتشغيل أو بناء تطبيق Electron المكتبي (Windows `.exe` / macOS `.dmg` / Linux `.AppImage`):
  ```bash
  cd desktop/electron
  npm install
  npm start        # تشغيل مباشر
  npm run build:win   # بناء نسخة ويندوز
  npm run build:mac   # بناء نسخة ماك
  npm run build:linux # بناء نسخة لينكس
  ```

### 2) إضافة المتصفح (Chrome / Edge / Brave)

1. افتح `chrome://extensions` أو `edge://extensions`.
2. فعّل **وضع المطوّر (Developer mode)**.
3. اضغط **تحميل إضافة غير مضغوطة (Load unpacked)** واختر المجلد `tareeb-live/extension`.

### 3) نسخة الجوال (Android & iOS)

```bash
cd mobile
flutter pub get
flutter build apk --release   # لبناء ملف APK لأندرويد
flutter build ios --release   # لبناء نسخة iOS (على macOS + Xcode)
```

---

## 🧪 تشغيل الاختبارات

```bash
# اختبارات نسخة الكمبيوتر
cd desktop && PYTHONPATH=. .venv/bin/pytest -v

# اختبارات وتحليل نسخة الجوال
cd mobile && flutter analyze && flutter test
```
