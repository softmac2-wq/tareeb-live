"""Standalone Native Floating Always-On-Top RTL Arabic Subtitle Overlay (Tkinter).

Works on Windows, macOS, and Linux desktop sessions without requiring Electron.
Connects to ws://127.0.0.1:8765/ws/overlay and renders live Arabic subtitles
over full-screen videos, browsers, and borderless-windowed games.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import tkinter as tk


def run_native_overlay(ws_url: str = "ws://127.0.0.1:8765/ws/overlay") -> None:
    root = tk.Tk()
    root.title("تعريب لايف — الشريط العائم")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    try:
        root.attributes("-alpha", 0.88)
    except Exception:
        pass

    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    win_w = min(920, int(screen_w * 0.72))
    win_h = 112
    x = (screen_w - win_w) // 2
    y = screen_h - win_h - 64
    root.geometry(f"{win_w}x{win_h}+{x}+{y}")
    root.configure(bg="#0B1020")

    frame = tk.Frame(root, bg="#0B1020", highlightbackground="#38BDF8", highlightthickness=1, padx=18, pady=10)
    frame.pack(fill=tk.BOTH, expand=True)

    arabic_var = tk.StringVar(value="تعريب لايف جاهز — الترجمة الفورية ستظهر هنا")
    orig_var = tk.StringVar(value="Ta'reeb Live Floating Overlay")
    meta_var = tk.StringVar(value="وضع مباشر • اسحب للتحريك • Esc للإغلاق")

    arabic_lbl = tk.Label(
        frame,
        textvariable=arabic_var,
        fg="#FFFFFF",
        bg="#0B1020",
        font=("Segoe UI", 20, "bold"),
        wraplength=win_w - 48,
        justify=tk.RIGHT,
    )
    arabic_lbl.pack(fill=tk.X, anchor="e")

    orig_lbl = tk.Label(
        frame,
        textvariable=orig_var,
        fg="#94A3B8",
        bg="#0B1020",
        font=("Segoe UI", 11),
        wraplength=win_w - 48,
        justify=tk.CENTER,
    )
    orig_lbl.pack(fill=tk.X)

    meta_lbl = tk.Label(
        frame,
        textvariable=meta_var,
        fg="#38BDF8",
        bg="#0B1020",
        font=("Segoe UI", 9),
    )
    meta_lbl.pack(anchor="w")

    drag_state = {"x": 0, "y": 0}

    def start_drag(event):
        drag_state["x"] = event.x
        drag_state["y"] = event.y

    def do_drag(event):
        nx = root.winfo_x() + (event.x - drag_state["x"])
        ny = root.winfo_y() + (event.y - drag_state["y"])
        root.geometry(f"+{nx}+{ny}")

    for widget in (frame, arabic_lbl, orig_lbl, meta_lbl):
        widget.bind("<Button-1>", start_drag)
        widget.bind("<B1-Motion>", do_drag)
    root.bind("<Escape>", lambda _e: root.destroy())

    async def ws_loop():
        import websockets

        while True:
            try:
                async with websockets.connect(ws_url) as ws:
                    async for raw in ws:
                        data = json.loads(raw)
                        if data.get("type") == "subtitle":
                            ar = data.get("arabic_text", "")
                            orig = data.get("original_text", "")
                            eng = data.get("engine", "")
                            offline = "بدون إنترنت" if data.get("is_offline") else "متصل"
                            root.after(0, arabic_var.set, ar)
                            root.after(0, orig_var.set, orig[:160])
                            root.after(0, meta_var.set, f"{offline} • {eng}")
            except Exception:
                await asyncio.sleep(2.0)

    t = threading.Thread(target=lambda: asyncio.run(ws_loop()), daemon=True)
    t.start()
    root.mainloop()


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8765/ws/overlay"
    run_native_overlay(url)
