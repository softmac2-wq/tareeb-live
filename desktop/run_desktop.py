"""Launch Ta'reeb Live Desktop Engine + Web UI (+ optional native floating overlay)."""

from __future__ import annotations

import argparse
import subprocess
import sys
import webbrowser
from pathlib import Path

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Ta'reeb Live — تعريب لايف (نسخة الكمبيوتر)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--open-browser", action="store_true", help="Open control panel in browser")
    parser.add_argument("--native-overlay", action="store_true", help="Launch Tkinter floating overlay window")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if args.open_browser:
        webbrowser.open(url)

    if args.native_overlay:
        overlay_script = Path(__file__).resolve().parent / "overlay_native.py"
        subprocess.Popen([sys.executable, str(overlay_script), f"ws://{args.host}:{args.port}/ws/overlay"])

    uvicorn.run("engine.server:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
