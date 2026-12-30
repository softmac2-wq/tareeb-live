"""Comprehensive end-to-end tests for Ta'reeb Live Desktop Engine."""

from __future__ import annotations

import base64
import io
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from engine.audio_stt import AudioSttEngine, SubtitleCue, cues_to_srt, cues_to_vtt
from engine.cache import TranslationCache
from engine.config import ConfigStore
from engine.offline_lexicon import is_mostly_arabic, translate_with_offline_lexicon
from engine.server import create_app
from engine.translator import ArabicTranslator


def _make_text_png(text: str, dark_bg: bool = False) -> bytes:
    bg = (15, 20, 35) if dark_bg else (255, 255, 255)
    fg = (255, 255, 255) if dark_bg else (10, 10, 10)
    img = Image.new("RGB", (680, 140), color=bg)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 38)
    except Exception:
        font = ImageFont.load_default()
    draw.text((28, 44), text, fill=fg, font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "cache.db",
    )
    with TestClient(app) as tc:
        yield tc


def test_offline_lexicon_and_arabic_detection():
    assert is_mostly_arabic("مرحباً بكم في تعريب لايف") is True
    assert is_mostly_arabic("Press Start to Play") is False

    tr, cov = translate_with_offline_lexicon("Press any key to continue")
    assert tr == "اضغط أي مفتاح للمتابعة"
    assert cov == 1.0

    tr2, _ = translate_with_offline_lexicon("Mission complete")
    assert tr2 == "اكتملت المهمة"


def test_health_and_config_endpoints(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["models"]["tesseract"]["ready"] is True
    assert data["models"]["ffmpeg"]["ready"] is True

    r_upd = client.post("/api/config", json={"mode": "offline", "overlay": {"font_size": 28}})
    assert r_upd.status_code == 200
    cfg = r_upd.json()
    assert cfg["mode"] == "offline"
    assert cfg["overlay"]["font_size"] == 28


def test_offline_and_online_translation_and_history(client: TestClient):
    # Strictly offline mode
    r_off = client.post(
        "/api/translate",
        json={"text": "Game Over", "mode": "offline", "source_type": "game"},
    )
    assert r_off.status_code == 200
    d_off = r_off.json()
    assert d_off["translated_text"] == "انتهت اللعبة"
    assert d_off["is_offline"] is True

    # Arabic passthrough
    r_ar = client.post(
        "/api/translate",
        json={"text": "هذا نص عربي بالفعل", "mode": "offline"},
    )
    assert r_ar.status_code == 200
    assert r_ar.json()["translated_text"] == "هذا نص عربي بالفعل"
    assert r_ar.json()["engine"] == "passthrough:arabic"

    # Batch translation
    r_batch = client.post(
        "/api/translate/batch",
        json={"texts": ["New Game", "Settings", "Health"], "mode": "offline"},
    )
    assert r_batch.status_code == 200
    results = r_batch.json()["results"]
    assert [x["translated_text"] for x in results] == ["لعبة جديدة", "الإعدادات", "الصحة"]

    # History recorded and clearable
    hist = client.get("/api/history").json()["items"]
    assert len(hist) >= 1
    assert client.delete("/api/history").json()["ok"] is True
    assert client.get("/api/history").json()["items"] == []


def test_real_tesseract_ocr_light_and_dark_game_hud(client: TestClient):
    # Light article/text image
    png_light = _make_text_png("PRESS START", dark_bg=False)
    r = client.post(
        "/api/ocr/image",
        files={"file": ("light.png", png_light, "image/png")},
        data={"mode": "offline", "game_mode": "false", "push_overlay": "false"},
    )
    assert r.status_code == 200
    body = r.json()
    assert "PRESS" in body["ocr"]["full_text"].upper()
    assert "ابدأ" in body["translation"]["translated_text"]

    # Dark gaming HUD image (tests dark-background inversion preprocessing)
    png_dark = _make_text_png("GAME OVER", dark_bg=True)
    b64 = base64.b64encode(png_dark).decode("ascii")
    r2 = client.post(
        "/api/ocr/base64",
        json={"image_base64": f"data:image/png;base64,{b64}", "mode": "offline", "game_mode": True},
    )
    assert r2.status_code == 200
    body2 = r2.json()
    assert "GAME" in body2["ocr"]["full_text"].upper()
    assert "اللعبة" in body2["translation"]["translated_text"]


def test_article_html_translation(client: TestClient):
    sample_html = """
    <html><body><article>
      <h1>Artificial Intelligence</h1>
      <p>Hello everyone! In this video we explore real-time translation and machine learning.</p>
      <p>Offline mode works without internet connection on your computer and phone.</p>
    </article></body></html>
    """
    r = client.post("/api/article/translate", json={"html": sample_html, "mode": "offline"})
    assert r.status_code == 200
    data = r.json()
    assert data["arabic_title"] == "الذكاء الاصطناعي"
    assert data["block_count"] == 2
    assert any("الترجمة الفورية" in b["arabic"] for b in data["blocks"])


def test_srt_vtt_and_ffmpeg_video_audio_extraction(tmp_path: Path):
    cues = [
        SubtitleCue(index=1, start=0.5, end=3.25, original_text="Hello everyone", arabic_text="مرحباً بالجميع"),
        SubtitleCue(index=2, start=3.5, end=6.0, original_text="Thanks for watching", arabic_text="شكراً للمشاهدة"),
    ]
    srt = cues_to_srt(cues, bilingual=True)
    vtt = cues_to_vtt(cues, bilingual=False)
    assert "00:00:00,500 --> 00:00:03,250" in srt
    assert "مرحباً بالجميع" in srt
    assert "Hello everyone" in srt
    assert vtt.startswith("WEBVTT")
    assert "00:00:03.500 --> 00:00:06.000" in vtt

    # Generate a real MP4 video with audio tone and NO subtitles using ffmpeg, then verify extraction
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    mp4_path = tmp_path / "no_subs_video.mp4"
    wav_path = tmp_path / "extracted.wav"
    subprocess.run(
        [
            ffmpeg, "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(mp4_path),
        ],
        check=True,
        capture_output=True,
    )
    store = ConfigStore(config_path=tmp_path / "c.json")
    cache = TranslationCache(db_path=tmp_path / "d.db")
    engine = AudioSttEngine(store, ArabicTranslator(store, cache))
    out_wav = engine.extract_wav_16k(mp4_path, wav_path)
    assert out_wav.exists() and out_wav.stat().st_size > 1000


def test_websockets_overlay_and_live_screen(client: TestClient):
    with client.websocket_connect("/ws/overlay") as ov_ws:
        initial = ov_ws.receive_json()
        assert initial["type"] == "subtitle"

        # Trigger translation with push_overlay=True and verify overlay receives it live
        r = client.post(
            "/api/translate",
            json={"text": "Victory", "mode": "offline", "push_overlay": True},
        )
        assert r.status_code == 200
        pushed = ov_ws.receive_json()
        assert pushed["arabic_text"] == "نصر"

    # Test /ws/live-screen frame diff + OCR
    png = _make_text_png("LEVEL UP", dark_bg=True)
    b64 = base64.b64encode(png).decode("ascii")
    with client.websocket_connect("/ws/live-screen") as scr_ws:
        scr_ws.send_json({"image_base64": b64, "mode": "offline", "game_mode": True, "check_diff": True})
        first = scr_ws.receive_json()
        assert first["type"] == "subtitle"
        assert "المستوى" in first["arabic_text"]

        # Sending identical frame again should short-circuit via frame-diff
        scr_ws.send_json({"image_base64": b64, "mode": "offline", "game_mode": True, "check_diff": True})
        second = scr_ws.receive_json()
        assert second["type"] == "unchanged"


def test_ui_and_overlay_routes_served(client: TestClient):
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "تعريب لايف" in r_index.text

    r_ov = client.get("/overlay")
    assert r_ov.status_code == 200
    assert "ws/overlay" in r_ov.text
