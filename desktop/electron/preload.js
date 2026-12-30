const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("tareebDesktop", {
  toggleOverlay: () => ipcRenderer.invoke("tareeb:toggle-overlay"),
  toggleClickThrough: () => ipcRenderer.invoke("tareeb:toggle-click-through"),
});
