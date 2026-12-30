"""Configuration management for Ta'reeb Live."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field


def get_data_dir() -> Path:
    custom = os.environ.get("TAREEB_DATA_DIR")
    if custom:
        path = Path(custom)
    else:
        path = Path.home() / ".tareeb_live"
    path.mkdir(parents=True, exist_ok=True)
    return path


class OverlayConfig(BaseModel):
    font_size: int = Field(default=24, ge=12, le=64)
    opacity: float = Field(default=0.86, ge=0.1, le=1.0)
    show_original: bool = True
    click_through: bool = True
    position: Literal["bottom", "top", "floating"] = "bottom"
    text_color: str = "#FFFFFF"
    bg_color: str = "#0B1020"
    accent_color: str = "#38BDF8"


class ScreenRegion(BaseModel):
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0


class AppConfig(BaseModel):
    mode: Literal["auto", "online", "offline"] = "auto"
    source_lang: str = "auto"
    target_lang: str = "ar"
    online_provider: Literal["google", "mymemory", "libretranslate", "openai_compatible"] = "google"
    libretranslate_url: str = "https://libretranslate.com/translate"
    custom_api_url: str = ""
    custom_api_key: str = ""
    custom_model: str = "gpt-4o-mini"
    whisper_model: Literal["tiny", "base", "small"] = "tiny"
    stt_mode: Literal["auto", "offline", "online"] = "auto"
    stt_api_url: str = ""
    stt_api_key: str = ""
    ocr_lang: str = "eng"
    ocr_interval_ms: int = Field(default=800, ge=250, le=5000)
    gaming_glossary_enabled: bool = True
    clipboard_watch_enabled: bool = False
    overlay: OverlayConfig = Field(default_factory=OverlayConfig)
    screen_region: ScreenRegion = Field(default_factory=ScreenRegion)


class ConfigStore:
    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.path = config_path or (get_data_dir() / "config.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._config = self._load()

    def _load(self) -> AppConfig:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                return AppConfig.model_validate(data)
            except Exception:
                return AppConfig()
        return AppConfig()

    def get(self) -> AppConfig:
        return self._config

    def update(self, patch: dict) -> AppConfig:
        current = self._config.model_dump()
        for key, value in patch.items():
            if key in ("overlay", "screen_region") and isinstance(value, dict) and isinstance(current.get(key), dict):
                current[key].update(value)
            elif key in current:
                current[key] = value
        self._config = AppConfig.model_validate(current)
        self.save()
        return self._config

    def save(self) -> None:
        self.path.write_text(
            json.dumps(self._config.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
