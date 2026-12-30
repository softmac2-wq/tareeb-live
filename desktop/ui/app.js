/* Ta'reeb Live Desktop UI Controller */

const state = {
  config: null,
  currentMode: "auto",
  videoCues: [],
  videoSrt: "",
  videoVtt: "",
  audioStream: null,
  audioRecorder: null,
  audioWs: null,
  audioActive: false,
  screenStream: null,
  screenWs: null,
  screenTimer: null,
};

const $ = (id) => document.getElementById(id);

function wsOrigin() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}`;
}

async function api(path, options = {}) {
  const resp = await fetch(path, options);
  if (!resp.ok) {
    const errText = await resp.text();
    throw new Error(errText || `HTTP ${resp.status}`);
  }
  return resp.json();
}

/* ---------- Navigation ---------- */
document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    $(`tab-${tab}`).classList.add("active");
    if (tab === "models") loadModels();
    if (tab === "settings") loadHistory();
  });
});

/* ---------- Mode Switcher (Online / Offline / Auto) ---------- */
document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const mode = btn.dataset.mode;
    await setMode(mode);
  });
});

async function setMode(mode) {
  state.currentMode = mode;
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
  await api("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode }),
  });
  await refreshHealth();
}

/* ---------- Open Floating Overlay ---------- */
$("openOverlayBtn").addEventListener("click", () => {
  if (window.tareebDesktop && window.tareebDesktop.toggleOverlay) {
    window.tareebDesktop.toggleOverlay();
  } else {
    window.open("/overlay", "TareebOverlay", "width=860,height=160,menubar=no,toolbar=no,location=no,status=no");
  }
});

/* ---------- Health & Config Init ---------- */
async function refreshHealth() {
  try {
    const data = await api("/api/health");
    const netEl = $("stNetwork");
    if (data.mode === "offline") {
      netEl.textContent = "📴 وضع بدون إنترنت (محلي 100%)";
      netEl.className = "pill warn";
    } else if (data.online_reachable) {
      netEl.textContent = data.mode === "auto" ? "🌐 متصل (وضع تلقائي ذكي)" : "🌐 متصل بالإنترنت";
      netEl.className = "pill ok";
    } else {
      netEl.textContent = "⚠️ لا يوجد إنترنت — تم التحويل للأوفلاين";
      netEl.className = "pill warn";
    }

    const ocrOk = data.models?.tesseract?.ready;
    $("stOcr").textContent = ocrOk ? `📷 OCR جاهز (${data.models.tesseract.version})` : "📷 OCR غير متاح";
    $("stOcr").className = ocrOk ? "pill ok" : "pill warn";

    const ffOk = data.models?.ffmpeg?.ready;
    const whCount = data.models?.whisper?.installed_models?.length || 0;
    $("stAudio").textContent = ffOk ? `🎙️ FFmpeg جاهز • Whisper (${whCount})` : "🎙️ FFmpeg مفقود";
    $("stAudio").className = ffOk ? "pill ok" : "pill warn";

    const argosCount = data.models?.argos_nmt?.installed_pairs?.length || 0;
    $("stOffline").textContent = `📦 حزم أوفلاين: ${argosCount} + قاموس مدمج`;
    $("stOffline").className = "pill ok";

    $("stOverlays").textContent = `🪟 شرائط عائمة: ${data.overlay_clients}`;
  } catch (err) {
    $("stNetwork").textContent = "❌ تعذر الاتصال بالمحرك";
  }
}

async function loadConfig() {
  const cfg = await api("/api/config");
  state.config = cfg;
  state.currentMode = cfg.mode || "auto";
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === state.currentMode);
  });

  $("sourceLangSelect").value = cfg.source_lang || "auto";
  $("overlayFontSize").value = cfg.overlay?.font_size || 24;
  $("fontSizeVal").textContent = $("overlayFontSize").value;
  const op = Math.round((cfg.overlay?.opacity ?? 0.86) * 100);
  $("overlayOpacity").value = op;
  $("opacityVal").textContent = op;
  $("overlayShowOriginal").checked = cfg.overlay?.show_original !== false;
  $("gamingGlossaryCheck").checked = cfg.gaming_glossary_enabled !== false;
  $("onlineProviderSelect").value = cfg.online_provider || "google";
  $("customApiUrl").value = cfg.custom_api_url || "";
  $("customApiKey").value = cfg.custom_api_key || "";
  $("customModel").value = cfg.custom_model || "gpt-4o-mini";
}

/* ---------- TAB 1: LIVE AUDIO & VIDEO SUBTITLING ---------- */
async function startLiveAudio(sourceKind) {
  stopLiveAudio();
  try {
    let stream;
    if (sourceKind === "tab") {
      const displayStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
      const audioTracks = displayStream.getAudioTracks();
      if (!audioTracks.length) {
        displayStream.getTracks().forEach((t) => t.stop());
        alert("يرجى تفعيل خيار «مشاركة صوت التبويب / Share audio» عند اختيار نافذة الفيديو.");
        return;
      }
      stream = new MediaStream(audioTracks);
      displayStream.getVideoTracks().forEach((t) => t.stop());
    } else {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    }

    state.audioStream = stream;
    state.audioActive = true;
    const ws = new WebSocket(`${wsOrigin()}/ws/live-audio`);
    state.audioWs = ws;

    ws.onopen = () => {
      $("liveAudioBadge").textContent = sourceKind === "tab" ? "🔴 تعريب مباشر لصوت الفيديو/التبويب" : "🔴 تعريب مباشر للميكروفون";
      $("stopLiveAudioBtn").classList.remove("hidden");
      recordNextChunk();
    };

    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "subtitle") {
        $("liveAudioArabic").textContent = msg.arabic_text || "";
        $("liveAudioOriginal").textContent = msg.original_text || "";
      } else if (msg.type === "error") {
        $("liveAudioBadge").textContent = `⚠️ ${msg.detail}`;
      }
    };

    ws.onclose = () => {
      if (state.audioActive) stopLiveAudio();
    };
  } catch (err) {
    alert(`تعذر بدء التقاط الصوت: ${err.message}`);
  }
}

function recordNextChunk() {
  if (!state.audioActive || !state.audioStream || !state.audioWs || state.audioWs.readyState !== WebSocket.OPEN) {
    return;
  }
  const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
  const rec = new MediaRecorder(state.audioStream, { mimeType: mime });
  const chunks = [];
  rec.ondataavailable = (e) => {
    if (e.data && e.data.size > 0) chunks.push(e.data);
  };
  rec.onstop = async () => {
    if (chunks.length && state.audioWs && state.audioWs.readyState === WebSocket.OPEN) {
      const blob = new Blob(chunks, { type: mime });
      const buf = await blob.arrayBuffer();
      state.audioWs.send(buf);
    }
    if (state.audioActive) recordNextChunk();
  };
  state.audioRecorder = rec;
  rec.start();
  setTimeout(() => {
    if (rec.state === "recording") rec.stop();
  }, 4000);
}

function stopLiveAudio() {
  state.audioActive = false;
  if (state.audioRecorder && state.audioRecorder.state === "recording") {
    try { state.audioRecorder.stop(); } catch (_) {}
  }
  if (state.audioStream) {
    state.audioStream.getTracks().forEach((t) => t.stop());
    state.audioStream = null;
  }
  if (state.audioWs) {
    try { state.audioWs.close(); } catch (_) {}
    state.audioWs = null;
  }
  $("stopLiveAudioBtn").classList.add("hidden");
  $("liveAudioBadge").textContent = "تم إيقاف الاستماع المباشر";
}

$("startLiveMicBtn").addEventListener("click", () => startLiveAudio("mic"));
$("startLiveTabAudioBtn").addEventListener("click", () => startLiveAudio("tab"));
$("stopLiveAudioBtn").addEventListener("click", stopLiveAudio);

// File upload video/audio transcription -> Arabic subtitles
$("videoFileInput").addEventListener("change", (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const url = URL.createObjectURL(file);
  $("videoPlayer").src = url;
});

$("processVideoBtn").addEventListener("click", async () => {
  const file = $("videoFileInput").files?.[0];
  if (!file) {
    alert("اختر ملف فيديو أو صوت أولاً.");
    return;
  }
  const btn = $("processVideoBtn");
  btn.disabled = true;
  $("videoStatusText").textContent = "⏳ جارٍ استخراج الصوت وتحويله لترجمة عربية...";
  try {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("mode", state.currentMode);
    fd.append("bilingual", $("videoBilingualCheck").checked ? "true" : "false");
    const res = await api("/api/video/translate", { method: "POST", body: fd });
    state.videoCues = res.cues || [];
    state.videoSrt = res.srt || "";
    state.videoVtt = res.vtt || "";
    $("downloadSrtBtn").disabled = !state.videoSrt;
    $("downloadVttBtn").disabled = !state.videoVtt;
    $("videoStatusText").textContent = `✅ تم استخراج ${state.videoCues.length} سطر ترجمة (${res.stt_engine})`;
    renderVideoCues();
  } catch (err) {
    $("videoStatusText").textContent = `❌ خطأ: ${err.message}`;
  } finally {
    btn.disabled = false;
  }
});

function renderVideoCues() {
  const list = $("videoCuesList");
  list.innerHTML = "";
  if (!state.videoCues.length) {
    list.innerHTML = `<div class="empty-state">لم يُكتشف كلام مسموع في الملف.</div>`;
    return;
  }
  state.videoCues.forEach((cue, idx) => {
    const div = document.createElement("div");
    div.className = "cue-item";
    div.dataset.idx = idx;
    div.innerHTML = `
      <span class="cue-time">${cue.start.toFixed(1)}s → ${cue.end.toFixed(1)}s</span>
      <div class="cue-ar">${escapeHtml(cue.arabic_text)}</div>
      <div class="cue-orig">${escapeHtml(cue.original_text)}</div>
    `;
    div.addEventListener("click", () => {
      $("videoPlayer").currentTime = cue.start;
      $("videoPlayer").play();
    });
    list.appendChild(div);
  });
}

$("videoPlayer").addEventListener("timeupdate", () => {
  const t = $("videoPlayer").currentTime;
  const overlay = $("videoArOverlay");
  const activeIdx = state.videoCues.findIndex((c) => t >= c.start && t <= c.end + 0.3);
  document.querySelectorAll(".cue-item").forEach((el, i) => el.classList.toggle("active", i === activeIdx));
  if (activeIdx >= 0) {
    const cue = state.videoCues[activeIdx];
    overlay.textContent = cue.arabic_text;
    overlay.classList.remove("hidden");
  } else {
    overlay.classList.add("hidden");
  }
});

function downloadTextFile(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
}

$("downloadSrtBtn").addEventListener("click", () => downloadTextFile("tareeb_arabic.srt", state.videoSrt));
$("downloadVttBtn").addEventListener("click", () => downloadTextFile("tareeb_arabic.vtt", state.videoVtt));

/* ---------- TAB 2: SCREEN & GAME OCR ---------- */
async function startScreenCapture() {
  stopScreenCapture();
  try {
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
    state.screenStream = stream;
    const video = $("screenVideo");
    video.srcObject = stream;
    $("regionHint").classList.add("hidden");
    $("stopScreenCaptureBtn").classList.remove("hidden");

    const ws = new WebSocket(`${wsOrigin()}/ws/live-screen`);
    state.screenWs = ws;
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "subtitle") {
        $("ocrArabicOutput").textContent = msg.arabic_text || "";
        $("ocrOriginalOutput").textContent = msg.original_text || "";
        $("ocrEngineBadge").textContent = msg.engine || "OCR";
      }
    };

    const canvas = $("screenCanvas");
    const ctx = canvas.getContext("2d");
    state.screenTimer = setInterval(() => {
      if (!video.videoWidth || !ws || ws.readyState !== WebSocket.OPEN) return;
      canvas.width = Math.min(video.videoWidth, 1280);
      canvas.height = Math.round((canvas.width / video.videoWidth) * video.videoHeight);
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const b64 = canvas.toDataURL("image/jpeg", 0.8);
      ws.send(JSON.stringify({
        image_base64: b64,
        mode: state.currentMode,
        game_mode: $("gameModeCheck").checked,
        check_diff: true,
      }));
    }, 1000);

    stream.getVideoTracks()[0].onended = stopScreenCapture;
  } catch (err) {
    alert(`تعذر بدء التقاط الشاشة: ${err.message}`);
  }
}

function stopScreenCapture() {
  if (state.screenTimer) {
    clearInterval(state.screenTimer);
    state.screenTimer = null;
  }
  if (state.screenStream) {
    state.screenStream.getTracks().forEach((t) => t.stop());
    state.screenStream = null;
  }
  if (state.screenWs) {
    try { state.screenWs.close(); } catch (_) {}
    state.screenWs = null;
  }
  $("screenVideo").srcObject = null;
  $("stopScreenCaptureBtn").classList.add("hidden");
  $("regionHint").classList.remove("hidden");
}

$("startScreenCaptureBtn").addEventListener("click", startScreenCapture);
$("stopScreenCaptureBtn").addEventListener("click", stopScreenCapture);

$("ocrUploadBtn").addEventListener("click", async () => {
  const file = $("ocrImageInput").files?.[0];
  if (!file) {
    alert("اختر صورة أولاً.");
    return;
  }
  await runOcrOnFile(file);
});

async function runOcrOnFile(file) {
  $("ocrArabicOutput").textContent = "⏳ جارٍ قراءة النص وتعريبه...";
  const fd = new FormData();
  fd.append("file", file);
  fd.append("mode", state.currentMode);
  fd.append("game_mode", $("gameModeCheck").checked ? "true" : "false");
  fd.append("push_overlay", "true");
  try {
    const res = await api("/api/ocr/image", { method: "POST", body: fd });
    $("ocrArabicOutput").textContent = res.translation?.translated_text || "لم يتم العثور على نص واضح في الصورة";
    $("ocrOriginalOutput").textContent = res.ocr?.full_text || "—";
    $("ocrEngineBadge").textContent = res.translation?.engine || "OCR";
  } catch (err) {
    $("ocrArabicOutput").textContent = `❌ ${err.message}`;
  }
}

$("desktopSnapBtn").addEventListener("click", async () => {
  $("ocrArabicOutput").textContent = "⏳ جارٍ التقاط الشاشة...";
  try {
    const res = await api("/api/ocr/screen-once", { method: "POST" });
    $("ocrArabicOutput").textContent = res.translation?.translated_text || "لا يوجد نص";
    $("ocrOriginalOutput").textContent = res.ocr?.full_text || "—";
    $("ocrEngineBadge").textContent = res.translation?.engine || "OCR";
  } catch (err) {
    $("ocrArabicOutput").textContent = `⚠️ ${err.message}`;
  }
});

// Allow pasting a screenshot anywhere via Ctrl+V
document.addEventListener("paste", (e) => {
  const items = e.clipboardData?.items || [];
  for (const item of items) {
    if (item.type.startsWith("image/")) {
      const file = item.getAsFile();
      if (file) {
        document.querySelector('[data-tab="screen"]').click();
        runOcrOnFile(file);
      }
      break;
    }
  }
});

/* ---------- TAB 3: ARTICLE & WEB READER ---------- */
$("translateArticleBtn").addEventListener("click", async () => {
  const url = $("articleUrlInput").value.trim();
  if (!url) return;
  $("articleStatusText").textContent = "⏳ جارٍ جلب المقال وتعريبه...";
  $("articleReader").innerHTML = `<div class="empty-state">جارٍ تعريب فقرات المقال...</div>`;
  try {
    const res = await api("/api/article/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, mode: state.currentMode }),
    });
    const showOrig = $("articleBilingualCheck").checked;
    let html = "";
    if (res.arabic_title) {
      html += `<div class="article-block"><h2>${escapeHtml(res.arabic_title)}</h2>${showOrig ? `<div class="orig">${escapeHtml(res.original_title)}</div>` : ""}</div>`;
    }
    (res.blocks || []).forEach((b) => {
      html += `<div class="article-block"><div class="ar">${escapeHtml(b.arabic)}</div>${showOrig ? `<div class="orig">${escapeHtml(b.original)}</div>` : ""}</div>`;
    });
    $("articleReader").innerHTML = html || `<div class="empty-state">لم يتم العثور على فقرات نصية قابلة للتعريب.</div>`;
    $("articleStatusText").textContent = `✅ تم تعريب ${res.block_count} فقرة (${res.engine})`;
  } catch (err) {
    $("articleStatusText").textContent = `❌ ${err.message}`;
    $("articleReader").innerHTML = `<div class="empty-state">تعذر جلب الرابط: ${escapeHtml(err.message)}</div>`;
  }
});

/* ---------- TAB 4: INSTANT TEXT ---------- */
async function runTextTranslation(pushOverlay = false) {
  const text = $("sourceTextInput").value.trim();
  if (!text) return;
  $("targetTextOutput").value = "⏳ جارٍ التعريب...";
  try {
    const res = await api("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        source_lang: $("sourceLangSelect").value,
        mode: state.currentMode,
        source_type: "text",
        record_history: true,
        push_overlay: pushOverlay,
      }),
    });
    $("targetTextOutput").value = res.translated_text || "";
    $("textEngineBadge").textContent = `${res.is_offline ? "أوفلاين" : "أونلاين"} • ${res.engine}`;
  } catch (err) {
    $("targetTextOutput").value = `خطأ: ${err.message}`;
  }
}

$("translateTextBtn").addEventListener("click", () => runTextTranslation(false));
$("translateAndOverlayBtn").addEventListener("click", () => runTextTranslation(true));
$("clearTextBtn").addEventListener("click", () => {
  $("sourceTextInput").value = "";
  $("targetTextOutput").value = "";
});
$("copyArabicBtn").addEventListener("click", () => {
  navigator.clipboard?.writeText($("targetTextOutput").value || "");
});
$("speakArabicBtn").addEventListener("click", () => {
  const txt = $("targetTextOutput").value;
  if (txt && window.speechSynthesis) {
    const u = new SpeechSynthesisUtterance(txt);
    u.lang = "ar-SA";
    speechSynthesis.speak(u);
  }
});

/* ---------- TAB 5: OFFLINE MODELS ---------- */
async function loadModels() {
  const data = await api("/api/models");
  const argosList = $("argosModelsList");
  argosList.innerHTML = "";
  (data.argos_nmt?.recommended_packs || []).forEach((pack) => {
    const row = document.createElement("div");
    row.className = "model-row";
    row.innerHTML = `
      <div>
        <strong>${escapeHtml(pack.label)}</strong>
        <div class="muted">${pack.from} → ${pack.to}</div>
      </div>
      <div>
        ${pack.installed
          ? `<span class="pill ok">✅ مثبّت محلياً</span>`
          : `<button class="btn btn-primary install-argos-btn" data-from="${pack.from}">⬇️ تحميل للأوفلاين</button>`}
      </div>
    `;
    argosList.appendChild(row);
  });

  argosList.querySelectorAll(".install-argos-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "⏳ جارٍ التحميل...";
      const res = await api("/api/models/argos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ from_code: btn.dataset.from, to_code: "ar" }),
      });
      if (!res.ok) alert(res.detail);
      await loadModels();
      await refreshHealth();
    });
  });

  const whList = $("whisperModelsList");
  whList.innerHTML = "";
  (data.whisper?.available_models || []).forEach((m) => {
    const row = document.createElement("div");
    row.className = "model-row";
    row.innerHTML = `
      <div><strong>${escapeHtml(m.label)}</strong></div>
      <div>
        ${m.installed
          ? `<span class="pill ok">✅ جاهز محلياً</span>`
          : `<button class="btn btn-accent install-wh-btn" data-model="${m.id}">⬇️ تحميل</button>`}
      </div>
    `;
    whList.appendChild(row);
  });

  whList.querySelectorAll(".install-wh-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "⏳ جارٍ التحميل...";
      const res = await api("/api/models/whisper", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ whisper_model: btn.dataset.model }),
      });
      if (!res.ok) alert(res.detail);
      await loadModels();
      await refreshHealth();
    });
  });

  $("localToolsSummary").textContent = `Tesseract OCR: ${data.tesseract?.ready ? "جاهز (" + data.tesseract.version + ")" : "غير مثبت"} | FFmpeg: ${data.ffmpeg?.ready ? "جاهز" : "غير مثبت"} | القاموس المدمج: نشط دائماً بدون إنترنت`;
}

$("refreshModelsBtn").addEventListener("click", loadModels);

/* ---------- TAB 6: SETTINGS & HISTORY ---------- */
$("overlayFontSize").addEventListener("input", (e) => { $("fontSizeVal").textContent = e.target.value; });
$("overlayOpacity").addEventListener("input", (e) => { $("opacityVal").textContent = e.target.value; });

$("saveSettingsBtn").addEventListener("click", async () => {
  await api("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      online_provider: $("onlineProviderSelect").value,
      custom_api_url: $("customApiUrl").value.trim(),
      custom_api_key: $("customApiKey").value.trim(),
      custom_model: $("customModel").value.trim(),
      gaming_glossary_enabled: $("gamingGlossaryCheck").checked,
      overlay: {
        font_size: Number($("overlayFontSize").value),
        opacity: Number($("overlayOpacity").value) / 100,
        show_original: $("overlayShowOriginal").checked,
      },
    }),
  });
  $("settingsSavedMsg").textContent = "✅ تم حفظ الإعدادات وتحديث الشريط العائم";
  setTimeout(() => ($("settingsSavedMsg").textContent = ""), 3000);
});

async function loadHistory() {
  const data = await api("/api/history?limit=40");
  const list = $("historyList");
  list.innerHTML = "";
  if (!data.items?.length) {
    list.innerHTML = `<div class="empty-state">لا يوجد سجل تعريب بعد.</div>`;
    return;
  }
  data.items.forEach((item) => {
    const div = document.createElement("div");
    div.className = "history-item";
    div.innerHTML = `
      <div style="display:flex;justify-content:space-between;gap:8px;font-size:0.76rem;color:#94a3b8;">
        <span>${escapeHtml(item.source_type)} • ${escapeHtml(item.engine)}</span>
        <span>${escapeHtml(item.mode)}</span>
      </div>
      <div style="font-weight:700;margin-top:4px;">${escapeHtml(item.translated_text)}</div>
      <div style="font-size:0.8rem;color:#94a3b8;direction:ltr;text-align:left;margin-top:2px;">${escapeHtml(item.source_text)}</div>
    `;
    list.appendChild(div);
  });
}

$("refreshHistoryBtn").addEventListener("click", loadHistory);
$("clearHistoryBtn").addEventListener("click", async () => {
  await api("/api/history", { method: "DELETE" });
  await loadHistory();
});

function escapeHtml(str) {
  return String(str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// Init
(async function init() {
  await loadConfig();
  await refreshHealth();
  setInterval(refreshHealth, 15000);
})();
