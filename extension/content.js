/* Ta'reeb Live Browser Extension Content Script */

const LOCAL_ENGINE = "http://127.0.0.1:8765";
let selectionPopup = null;
let videoOverlayEl = null;
let videoObserverActive = false;

async function translateViaEngineOrWeb(texts, mode = "auto") {
  // 1. Try local Ta'reeb Live Desktop Engine (supports Online + Offline Neural MT!)
  try {
    const resp = await fetch(`${LOCAL_ENGINE}/api/translate/batch`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texts, mode, source_type: "web" }),
    });
    if (resp.ok) {
      const data = await resp.json();
      return (data.results || []).map((r) => r.translated_text);
    }
  } catch (_) {
    // Desktop engine not running; fall back to direct Google Translate if not strictly offline
  }

  if (mode === "offline") {
    return texts.map((t) => `[شغّل تطبيق تعريب لايف على الكمبيوتر للوضع بدون إنترنت] ${t}`);
  }

  const out = [];
  for (const text of texts) {
    try {
      const url = `https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ar&dt=t&q=${encodeURIComponent(text)}`;
      const r = await fetch(url);
      const data = await r.json();
      const tr = (data[0] || []).map((s) => s[0]).join("");
      out.push(tr || text);
    } catch (_) {
      out.push(text);
    }
  }
  return out;
}

async function translateCurrentPage(mode = "auto") {
  const candidates = Array.from(document.querySelectorAll("h1, h2, h3, p, li, blockquote"))
    .filter((el) => {
      if (el.closest(".tareeb-injected, #tareeb-selection-popup, #tareeb-video-bar")) return false;
      const txt = (el.innerText || "").trim();
      return txt.length >= 12 && txt.length <= 1800 && !el.dataset.tareebDone;
    })
    .slice(0, 80);

  if (!candidates.length) return { ok: true, count: 0 };

  const texts = candidates.map((el) => el.innerText.trim());
  const translated = await translateViaEngineOrWeb(texts, mode);

  candidates.forEach((el, idx) => {
    const ar = translated[idx];
    if (!ar || ar === texts[idx]) return;
    el.dataset.tareebDone = "1";
    const block = document.createElement("div");
    block.className = "tareeb-injected";
    block.dir = "rtl";
    block.textContent = ar;
    el.insertAdjacentElement("afterend", block);
  });

  return { ok: true, count: candidates.length };
}

function restorePage() {
  document.querySelectorAll(".tareeb-injected").forEach((el) => el.remove());
  document.querySelectorAll("[data-tareeb-done]").forEach((el) => delete el.dataset.tareebDone);
}

function toggleVideoOverlay(mode = "auto") {
  videoObserverActive = !videoObserverActive;
  if (!videoObserverActive) {
    if (videoOverlayEl) videoOverlayEl.remove();
    videoOverlayEl = null;
    return { active: false };
  }

  videoOverlayEl = document.createElement("div");
  videoOverlayEl.id = "tareeb-video-bar";
  videoOverlayEl.dir = "rtl";
  videoOverlayEl.textContent = "تعريب لايف متصل — جارٍ انتظار ترجمة الفيديو المباشرة...";
  document.body.appendChild(videoOverlayEl);

  // Connect to local desktop overlay WebSocket so Whisper audio captions show right over web videos!
  try {
    const ws = new WebSocket("ws://127.0.0.1:8765/ws/overlay");
    ws.onmessage = (ev) => {
      if (!videoOverlayEl) return;
      const msg = JSON.parse(ev.data);
      if (msg.type === "subtitle" && msg.arabic_text) {
        videoOverlayEl.textContent = msg.arabic_text;
      }
    };
  } catch (_) {}

  // Also watch native HTML5 video textTracks when present
  document.querySelectorAll("video").forEach((vid) => {
    Array.from(vid.textTracks || []).forEach((track) => {
      track.mode = "hidden";
      track.addEventListener("cuechange", async () => {
        if (!videoOverlayEl || !track.activeCues?.length) return;
        const cueText = Array.from(track.activeCues).map((c) => c.text).join(" ").trim();
        if (!cueText) return;
        const [ar] = await translateViaEngineOrWeb([cueText], mode);
        if (videoOverlayEl) videoOverlayEl.textContent = ar;
      });
    });
  });

  return { active: true };
}

// Instant selection translation tooltip
document.addEventListener("mouseup", async (ev) => {
  const sel = window.getSelection()?.toString().trim();
  if (!sel || sel.length < 2 || sel.length > 600) {
    if (selectionPopup && !selectionPopup.contains(ev.target)) {
      selectionPopup.remove();
      selectionPopup = null;
    }
    return;
  }
  if (/[\u0600-\u06FF]{3,}/.test(sel)) return;

  if (!selectionPopup) {
    selectionPopup = document.createElement("div");
    selectionPopup.id = "tareeb-selection-popup";
    selectionPopup.dir = "rtl";
    document.body.appendChild(selectionPopup);
  }
  selectionPopup.style.top = `${window.scrollY + ev.clientY + 14}px`;
  selectionPopup.style.left = `${Math.max(12, window.scrollX + ev.clientX - 120)}px`;
  selectionPopup.textContent = "⏳ جارٍ التعريب...";

  const [ar] = await translateViaEngineOrWeb([sel], "auto");
  if (selectionPopup) selectionPopup.textContent = ar;
});

chrome.runtime?.onMessage?.addListener((msg, _sender, sendResponse) => {
  if (msg.action === "translate_page") {
    translateCurrentPage(msg.mode).then(sendResponse);
    return true;
  }
  if (msg.action === "restore_page") {
    restorePage();
    sendResponse({ ok: true });
    return false;
  }
  if (msg.action === "toggle_video_overlay") {
    sendResponse(toggleVideoOverlay(msg.mode));
    return false;
  }
  return false;
});
