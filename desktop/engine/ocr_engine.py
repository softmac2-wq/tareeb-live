"""Offline Screen & Game OCR Engine with Frame-Diff Change Detection."""

from __future__ import annotations

import base64
import io
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

logger = logging.getLogger("tareeb.ocr")


@dataclass
class OcrBlock:
    text: str
    confidence: float
    bbox: dict[str, int]


@dataclass
class OcrResult:
    full_text: str
    blocks: list[OcrBlock]
    width: int
    height: int
    changed: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "full_text": self.full_text,
            "blocks": [
                {"text": b.text, "confidence": b.confidence, "bbox": b.bbox}
                for b in self.blocks
            ],
            "width": self.width,
            "height": self.height,
            "changed": self.changed,
        }


class ScreenOcrEngine:
    """Performs fast local offline OCR on screenshots, game HUDs, web articles, and regions."""

    def __init__(self) -> None:
        self._last_thumb: Optional[np.ndarray] = None
        self._last_text: str = ""

    @staticmethod
    def preprocess_image(img: Image.Image, game_mode: bool = True) -> Image.Image:
        """Enhance image contrast and scale small text for sharper Tesseract recognition."""
        rgb = img.convert("RGB")
        w, h = rgb.size
        # Upscale small HUD/subtitle crops for significantly higher OCR accuracy
        if w < 900 or h < 200:
            scale = 2
            rgb = rgb.resize((w * scale, h * scale), Image.Resampling.LANCZOS)

        gray = ImageOps.grayscale(rgb)
        if game_mode:
            # Check if image is predominantly dark (common in games & video subtitles)
            arr = np.asarray(gray, dtype=np.float32)
            if float(arr.mean()) < 110.0:
                gray = ImageOps.invert(gray)

        gray = ImageOps.autocontrast(gray, cutoff=1)
        gray = ImageEnhance.Contrast(gray).enhance(1.6)
        gray = gray.filter(ImageFilter.SHARPEN)
        return gray

    def has_frame_changed(self, img: Image.Image, threshold: float = 3.5) -> bool:
        """Fast perceptual frame-diff so live screen monitoring saves CPU when screen is static."""
        thumb = np.asarray(img.convert("L").resize((96, 54)), dtype=np.float32)
        if self._last_thumb is None or self._last_thumb.shape != thumb.shape:
            self._last_thumb = thumb
            return True
        diff = float(np.mean(np.abs(thumb - self._last_thumb)))
        if diff >= threshold:
            self._last_thumb = thumb
            return True
        return False

    def reset_diff_state(self) -> None:
        self._last_thumb = None
        self._last_text = ""

    def extract_text_from_image(
        self,
        img: Image.Image,
        lang: str = "eng",
        game_mode: bool = True,
        min_confidence: float = 35.0,
    ) -> OcrResult:
        orig_w, orig_h = img.size
        processed = self.preprocess_image(img, game_mode=game_mode)
        scale_x = orig_w / max(1, processed.size[0])
        scale_y = orig_h / max(1, processed.size[1])

        custom_config = "--oem 3 --psm 6"
        data = pytesseract.image_to_data(
            processed,
            lang=lang or "eng",
            config=custom_config,
            output_type=pytesseract.Output.DICT,
        )

        # Group words into line blocks
        lines: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
        n = len(data["text"])
        for i in range(n):
            word = (data["text"][i] or "").strip()
            if not word:
                continue
            try:
                conf = float(data["conf"][i])
            except Exception:
                conf = -1.0
            if conf < min_confidence:
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(
                {
                    "word": word,
                    "conf": conf,
                    "left": int(data["left"][i] * scale_x),
                    "top": int(data["top"][i] * scale_y),
                    "width": int(data["width"][i] * scale_x),
                    "height": int(data["height"][i] * scale_y),
                }
            )

        blocks: list[OcrBlock] = []
        line_texts: list[str] = []
        for _key, words in lines.items():
            line_str = " ".join(w["word"] for w in words).strip()
            line_str = re.sub(r"\s+", " ", line_str)
            if not line_str:
                continue
            avg_conf = sum(w["conf"] for w in words) / len(words)
            left = min(w["left"] for w in words)
            top = min(w["top"] for w in words)
            right = max(w["left"] + w["width"] for w in words)
            bottom = max(w["top"] + w["height"] for w in words)
            blocks.append(
                OcrBlock(
                    text=line_str,
                    confidence=round(avg_conf, 1),
                    bbox={"x": left, "y": top, "width": max(1, right - left), "height": max(1, bottom - top)},
                )
            )
            line_texts.append(line_str)

        full_text = "\n".join(line_texts).strip()
        # Fallback to plain string extraction if structured output filtered everything
        if not full_text:
            fallback = pytesseract.image_to_string(processed, lang=lang or "eng", config=custom_config).strip()
            fallback = re.sub(r"\n{3,}", "\n\n", fallback)
            if fallback:
                full_text = fallback
                blocks.append(
                    OcrBlock(
                        text=fallback,
                        confidence=60.0,
                        bbox={"x": 0, "y": 0, "width": orig_w, "height": orig_h},
                    )
                )

        changed = full_text != self._last_text
        self._last_text = full_text
        return OcrResult(
            full_text=full_text,
            blocks=blocks,
            width=orig_w,
            height=orig_h,
            changed=changed,
        )

    def extract_from_bytes(
        self,
        image_bytes: bytes,
        lang: str = "eng",
        game_mode: bool = True,
        region: Optional[dict[str, int]] = None,
        check_diff: bool = False,
    ) -> OcrResult:
        img = Image.open(io.BytesIO(image_bytes))
        if region and region.get("width", 0) > 10 and region.get("height", 0) > 10:
            x = max(0, int(region.get("x", 0)))
            y = max(0, int(region.get("y", 0)))
            w = int(region["width"])
            h = int(region["height"])
            img = img.crop((x, y, min(img.width, x + w), min(img.height, y + h)))

        if check_diff and not self.has_frame_changed(img):
            return OcrResult(
                full_text=self._last_text,
                blocks=[],
                width=img.width,
                height=img.height,
                changed=False,
            )
        return self.extract_text_from_image(img, lang=lang, game_mode=game_mode)

    def extract_from_base64(
        self,
        b64_data: str,
        lang: str = "eng",
        game_mode: bool = True,
        region: Optional[dict[str, int]] = None,
        check_diff: bool = False,
    ) -> OcrResult:
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        raw = base64.b64decode(b64_data)
        return self.extract_from_bytes(raw, lang=lang, game_mode=game_mode, region=region, check_diff=check_diff)

    def capture_desktop_screen(self, region: Optional[dict[str, int]] = None) -> Image.Image:
        """Capture full desktop or cropped region using mss (works on Windows/macOS/Linux X11)."""
        import mss

        with mss.mss() as sct:
            if region and region.get("width", 0) > 10 and region.get("height", 0) > 10:
                monitor = {
                    "left": int(region.get("x", 0)),
                    "top": int(region.get("y", 0)),
                    "width": int(region["width"]),
                    "height": int(region["height"]),
                }
            else:
                monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            shot = sct.grab(monitor)
            return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    @staticmethod
    def is_tesseract_ready() -> tuple[bool, str]:
        try:
            ver = str(pytesseract.get_tesseract_version())
            return True, ver
        except Exception as exc:
            return False, str(exc)
