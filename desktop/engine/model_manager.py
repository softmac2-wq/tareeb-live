"""Offline Model Manager for Argos Translate NMT, Faster-Whisper, and Tesseract."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .audio_stt import AudioSttEngine
from .ocr_engine import ScreenOcrEngine

logger = logging.getLogger("tareeb.models")

RECOMMENDED_ARGOS_PAIRS = [
    {"from": "en", "to": "ar", "label": "الإنجليزية ← العربية (الأساسية)"},
    {"from": "fr", "to": "ar", "label": "الفرنسية ← العربية"},
    {"from": "es", "to": "ar", "label": "الإسبانية ← العربية"},
    {"from": "de", "to": "ar", "label": "الألمانية ← العربية"},
    {"from": "tr", "to": "ar", "label": "التركية ← العربية"},
    {"from": "ru", "to": "ar", "label": "الروسية ← العربية"},
    {"from": "ja", "to": "ar", "label": "اليابانية ← العربية"},
    {"from": "zh", "to": "ar", "label": "الصينية ← العربية"},
]


class OfflineModelManager:
    """Checks and downloads local offline models for zero-internet operation."""

    def __init__(self, audio_engine: AudioSttEngine) -> None:
        self.audio_engine = audio_engine
        self._install_jobs: dict[str, dict[str, Any]] = {}

    def get_installed_argos_pairs(self) -> list[dict[str, str]]:
        try:
            import argostranslate.translate as argos_translate  # type: ignore

            langs = argos_translate.get_installed_languages()
            pairs = []
            for src in langs:
                for tr in src.translations_from:
                    pairs.append({"from": src.code, "to": tr.to_lang.code})
            return pairs
        except Exception:
            return []

    def get_status(self) -> dict[str, Any]:
        tess_ok, tess_ver = ScreenOcrEngine.is_tesseract_ready()
        installed_pairs = self.get_installed_argos_pairs()
        installed_set = {(p["from"], p["to"]) for p in installed_pairs}
        whisper_models = self.audio_engine.list_downloaded_whisper_models()

        argos_packs = []
        for pack in RECOMMENDED_ARGOS_PAIRS:
            argos_packs.append(
                {
                    **pack,
                    "installed": (pack["from"], pack["to"]) in installed_set,
                }
            )

        return {
            "tesseract": {"ready": tess_ok, "version": tess_ver},
            "ffmpeg": {"ready": self.audio_engine.ffmpeg_available()},
            "whisper": {
                "installed_models": whisper_models,
                "available_models": [
                    {"id": "tiny", "label": "Whisper Tiny (~75MB) — سريع جداً للفيديو المباشر", "installed": "tiny" in whisper_models},
                    {"id": "base", "label": "Whisper Base (~145MB) — دقة متوازنة", "installed": "base" in whisper_models},
                    {"id": "small", "label": "Whisper Small (~480MB) — دقة عالية", "installed": "small" in whisper_models},
                ],
            },
            "argos_nmt": {
                "installed_pairs": installed_pairs,
                "recommended_packs": argos_packs,
            },
            "lexicon_fallback": {
                "ready": True,
                "description": "قاموس تعريب فوري للألعاب والواجهات والنصوص يعمل بدون تحميل",
            },
            "jobs": self._install_jobs,
        }

    def _install_argos_sync(self, from_code: str, to_code: str) -> str:
        import argostranslate.package as argos_package  # type: ignore

        argos_package.update_package_index()
        available = argos_package.get_available_packages()
        pkg = next(
            (p for p in available if p.from_code == from_code and p.to_code == to_code),
            None,
        )
        if not pkg:
            raise ValueError(f"Offline Argos package {from_code}->{to_code} not found in index.")
        download_path = pkg.download()
        argos_package.install_from_path(download_path)
        return f"Installed {from_code}->{to_code}"

    async def install_argos_pair(self, from_code: str, to_code: str = "ar") -> dict[str, Any]:
        job_id = f"argos:{from_code}->{to_code}"
        self._install_jobs[job_id] = {"status": "downloading", "detail": "جارٍ تحميل حزمة الترجمة..."}
        loop = asyncio.get_running_loop()
        try:
            msg = await loop.run_in_executor(None, self._install_argos_sync, from_code, to_code)
            self._install_jobs[job_id] = {"status": "ready", "detail": msg}
            return {"ok": True, "job_id": job_id, "detail": msg}
        except Exception as exc:
            self._install_jobs[job_id] = {"status": "error", "detail": str(exc)}
            return {"ok": False, "job_id": job_id, "detail": str(exc)}

    async def install_whisper_model(self, model_name: str = "tiny") -> dict[str, Any]:
        if model_name not in ("tiny", "base", "small"):
            return {"ok": False, "detail": "Unsupported whisper model"}
        job_id = f"whisper:{model_name}"
        self._install_jobs[job_id] = {"status": "downloading", "detail": f"جارٍ تحميل نموذج الصوت {model_name}..."}
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self.audio_engine._get_whisper_model, model_name)
            self._install_jobs[job_id] = {"status": "ready", "detail": f"Whisper {model_name} ready"}
            return {"ok": True, "job_id": job_id, "detail": f"Whisper {model_name} ready"}
        except Exception as exc:
            self._install_jobs[job_id] = {"status": "error", "detail": str(exc)}
            return {"ok": False, "job_id": job_id, "detail": str(exc)}
