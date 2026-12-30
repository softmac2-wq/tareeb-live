const { app, BrowserWindow, globalShortcut, ipcMain, screen } = require("electron");
const path = require("path");
const { spawn } = require("child_process");
const http = require("http");

const ENGINE_HOST = "127.0.0.1";
const ENGINE_PORT = 8765;
const ENGINE_URL = `http://${ENGINE_HOST}:${ENGINE_PORT}`;

let mainWindow = null;
let overlayWindow = null;
let engineProc = null;
let clickThrough = false;

function findPythonBinary() {
  const desktopRoot = path.resolve(__dirname, "..");
  const venvUnix = path.join(desktopRoot, ".venv", "bin", "python3");
  const venvWin = path.join(desktopRoot, ".venv", "Scripts", "python.exe");
  const fs = require("fs");
  if (fs.existsSync(venvUnix)) return venvUnix;
  if (fs.existsSync(venvWin)) return venvWin;
  return process.platform === "win32" ? "python" : "python3";
}

function startPythonEngine() {
  const desktopRoot = path.resolve(__dirname, "..");
  const py = findPythonBinary();
  engineProc = spawn(py, ["run_desktop.py", "--host", ENGINE_HOST, "--port", String(ENGINE_PORT)], {
    cwd: desktopRoot,
    stdio: "pipe",
  });
  engineProc.stderr.on("data", (d) => process.stderr.write(`[engine] ${d}`));
}

function waitForEngine(timeoutMs = 20000) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const ping = () => {
      http
        .get(`${ENGINE_URL}/api/config`, (res) => {
          if (res.statusCode === 200) return resolve();
          retry();
        })
        .on("error", retry);
    };
    const retry = () => {
      if (Date.now() - start > timeoutMs) {
        return reject(new Error("Timed out waiting for Ta'reeb Live Python engine."));
      }
      setTimeout(ping, 400);
    };
    ping();
  });
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 960,
    minHeight: 640,
    backgroundColor: "#070b14",
    title: "تعريب لايف — Ta'reeb Live",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  mainWindow.loadURL(ENGINE_URL);
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

function createOverlayWindow() {
  if (overlayWindow && !overlayWindow.isDestroyed()) {
    if (overlayWindow.isVisible()) overlayWindow.hide();
    else overlayWindow.showInactive();
    return;
  }

  const display = screen.getPrimaryDisplay();
  const { width, height } = display.workAreaSize;
  const winW = Math.min(920, Math.round(width * 0.72));
  const winH = 128;

  overlayWindow = new BrowserWindow({
    width: winW,
    height: winH,
    x: Math.round((width - winW) / 2),
    y: height - winH - 36,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: true,
    hasShadow: false,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  overlayWindow.setAlwaysOnTop(true, "screen-saver");
  overlayWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  overlayWindow.loadURL(`${ENGINE_URL}/overlay`);
  overlayWindow.on("closed", () => {
    overlayWindow = null;
  });
}

function toggleClickThrough() {
  if (!overlayWindow || overlayWindow.isDestroyed()) return;
  clickThrough = !clickThrough;
  overlayWindow.setIgnoreMouseEvents(clickThrough, { forward: true });
}

ipcMain.handle("tareeb:toggle-overlay", () => {
  createOverlayWindow();
  return true;
});

ipcMain.handle("tareeb:toggle-click-through", () => {
  toggleClickThrough();
  return clickThrough;
});

app.whenReady().then(async () => {
  startPythonEngine();
  try {
    await waitForEngine();
  } catch (err) {
    console.error(err);
  }
  createMainWindow();

  globalShortcut.register("CommandOrControl+Shift+T", () => createOverlayWindow());
  globalShortcut.register("CommandOrControl+Shift+G", () => toggleClickThrough());

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createMainWindow();
  });
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
  if (engineProc) {
    engineProc.kill();
    engineProc = null;
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
