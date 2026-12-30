async function sendToActiveTab(message) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) return null;
  return chrome.tabs.sendMessage(tab.id, message);
}

const modeSelect = document.getElementById("modeSelect");
const statusEl = document.getElementById("status");

chrome.storage?.local?.get(["tareebMode"], (res) => {
  if (res?.tareebMode) modeSelect.value = res.tareebMode;
});

modeSelect.addEventListener("change", () => {
  chrome.storage?.local?.set({ tareebMode: modeSelect.value });
});

document.getElementById("translatePageBtn").addEventListener("click", async () => {
  statusEl.textContent = "⏳ جارٍ تعريب الصفحة...";
  try {
    const res = await sendToActiveTab({ action: "translate_page", mode: modeSelect.value });
    statusEl.textContent = res?.ok ? `✅ تم تعريب ${res.count} عنصر` : "تعذر تعريب الصفحة";
  } catch (err) {
    statusEl.textContent = `❌ ${err.message}`;
  }
});

document.getElementById("toggleVideoSubBtn").addEventListener("click", async () => {
  const res = await sendToActiveTab({ action: "toggle_video_overlay", mode: modeSelect.value });
  statusEl.textContent = res?.active ? "🎬 تم تفعيل شريط تعريب الفيديو" : "تم إخفاء شريط الفيديو";
});

document.getElementById("restorePageBtn").addEventListener("click", async () => {
  await sendToActiveTab({ action: "restore_page" });
  statusEl.textContent = "↩️ تمت استعادة الصفحة الأصلية";
});
