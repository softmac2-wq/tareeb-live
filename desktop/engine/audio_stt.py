"""Live Video & Audio Speech-to-Text + Arabic Subtitle Generator.

Translates ANY video or audio stream into live Arabic subtitles even when the
video has zero embedded text/captions. Supports 100% offline Faster-Whisper
and optional online Whisper-compatible APIs.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import httpx

from .config import ConfigStore, get_data_dir
from .translator import ArabicTranslator

logger = logging.getLogger("tareeb.audio")


@dataclass
class SubtitleCue:
    index: int
    start: float
    end: float
    original_text: str
    arabic_text: str
    engine: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "original_text": self.original_text,
            "arabic_text": self.arabic_text,
            "engine": self.engine,
        }


def format_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hrs = ms // 3_600_000
    ms %= 3_600_000
    mins = ms // 60_000
    ms %= 60_000
    secs = ms // 1000
    ms %= 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_vtt_time(seconds: float) -> str:
    return format_srt_time(seconds).replace(",", ".")


def cues_to_srt(cues: list[SubtitleCue], bilingual: bool = False) -> str:
    parts: list[str] = []
    for i, cue in enumerate(cues, start=1):
        lines = [f"{i}", f"{format_srt_time(cue.start)} --> {format_srt_time(cue.end)}"]
        if bilingual and cue.original_text and cue.original_text != cue.arabic_text:
            lines.append(cue.arabic_text)
            lines.append(cue.original_text)
        else:
            lines.append(cue.arabic_text or cue.original_text)
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + ("\n" if parts else "")


def cues_to_vtt(cues: list[SubtitleCue], bilingual: bool = False) -> str:
    parts: list[str] = ["WEBVTT\n"]
    for cue in cues:
        lines = [f"{format_vtt_time(cue.start)} --> {format_vtt_time(cue.end)}"]
        if bilingual and cue.original_text and cue.original_text != cue.arabic_text:
            lines.append(cue.arabic_text)
            lines.append(cue.original_text)
        else:
            lines.append(cue.arabic_text or cue.original_text)
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


class AudioSttEngine:
    """Offline Faster-Whisper + Online Whisper API audio/video transcription engine."""

    def __init__(self, config_store: ConfigStore, translator: ArabicTranslator) -> None:
        self.config_store = config_store
        self.translator = translator
        self._model_lock = threading.Lock()
        self._loaded_model_name: Optional[str] = None
        self._whisper_model: Any = None
        self._models_dir = get_data_dir() / "models" / "whisper"
        self._models_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def ffmpeg_available() -> bool:
        return shutil.which("ffmpeg") is not None

    def extract_wav_16k(self, input_path: Path, output_wav: Path) -> Path:
        """Convert any video/audio file (mp4, mkv, webm, mp3, ogg, wav) into 16kHz mono WAV."""
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("FFmpeg is not installed on this machine.")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            str(output_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg audio extraction failed: {proc.stderr[-300:]}")
        return output_wav

    def _get_whisper_model(self, model_name: str):
        with self._model_lock:
            if self._whisper_model is not None and self._loaded_model_name == model_name:
                return self._whisper_model
            from faster_whisper import WhisperModel  # type: ignore

            logger.info("Loading offline Faster-Whisper model: %s", model_name)
            self._whisper_model = WhisperModel(
                model_name,
                device="cpu",
                compute_type="int8",
                download_root=str(self._models_dir),
            )
            self._loaded_model_name = model_name
            return self._whisper_model

    def _transcribe_offline_sync(
        self, wav_path: Path, model_name: str, language: Optional[str] = None
    ) -> tuple[list[dict[str, Any]], str]:
        model = self._get_whisper_model(model_name)
        lang_arg = None if language in (None, "", "auto") else language
        segments, info = model.transcribe(
            str(wav_path),
            language=lang_arg,
            vad_filter=True,
            beam_size=1,
            condition_on_previous_text=False,
        )
        out: list[dict[str, Any]] = []
        for seg in segments:
            text = (seg.text or "").strip()
            if not text:
                continue
            out.append({"start": float(seg.start), "end": float(seg.end), "text": text})
        detected = getattr(info, "language", None) or lang_arg or "en"
        return out, detected

    async def _transcribe_online_api(
        self, wav_path: Path, api_url: str, api_key: str, language: Optional[str] = None
    ) -> tuple[list[dict[str, Any]], str]:
        endpoint = api_url.rstrip("/")
        if not endpoint.endswith("/audio/transcriptions"):
            endpoint = f"{endpoint}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        data: dict[str, str] = {"model": "whisper-1", "response_format": "verbose_json"}
        if language and language != "auto":
            data["language"] = language
        async with httpx.AsyncClient(timeout=60.0) as client:
            with wav_path.open("rb") as f:
                files = {"file": (wav_path.name, f, "audio/wav")}
                resp = await client.post(endpoint, headers=headers, data=data, files=files)
                resp.raise_for_status()
                payload = resp.json()
        raw_segs = payload.get("segments") or []
        segs = [
            {
                "start": float(s.get("start", 0.0)),
                "end": float(s.get("end", 0.0)),
                "text": (s.get("text") or "").strip(),
            }
            for s in raw_segs
            if (s.get("text") or "").strip()
        ]
        if not segs and payload.get("text"):
            segs = [{"start": 0.0, "end": 5.0, "text": payload["text"].strip()}]
        return segs, payload.get("language") or language or "en"

    async def transcribe_and_translate_file(
        self,
        media_bytes: bytes,
        filename: str = "input.webm",
        source_lang: Optional[str] = None,
        mode: Optional[str] = None,
        bilingual: bool = True,
    ) -> dict[str, Any]:
        cfg = self.config_store.get()
        src = source_lang or cfg.source_lang or "auto"
        effective_mode = (mode or cfg.mode or "auto").lower()

        suffix = Path(filename).suffix or ".webm"
        with tempfile.TemporaryDirectory(prefix="tareeb_av_") as tmp:
            in_path = Path(tmp) / f"media{suffix}"
            wav_path = Path(tmp) / "audio_16k.wav"
            in_path.write_bytes(media_bytes)

            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self.extract_wav_16k, in_path, wav_path)

            stt_engine = "offline:faster-whisper"
            if (
                effective_mode != "offline"
                and cfg.stt_mode != "offline"
                and cfg.stt_api_url
                and cfg.stt_api_key
            ):
                try:
                    raw_segments, detected_lang = await self._transcribe_online_api(
                        wav_path, cfg.stt_api_url, cfg.stt_api_key, src
                    )
                    stt_engine = "online:whisper-api"
                except Exception as exc:
                    logger.warning("Online STT failed, falling back to offline Whisper: %s", exc)
                    raw_segments, detected_lang = await loop.run_in_executor(
                        None, self._transcribe_offline_sync, wav_path, cfg.whisper_model, src
                    )
            else:
                raw_segments, detected_lang = await loop.run_in_executor(
                    None, self._transcribe_offline_sync, wav_path, cfg.whisper_model, src
                )

        if not raw_segments:
            return {
                "detected_language": detected_lang,
                "stt_engine": stt_engine,
                "cues": [],
                "srt": "",
                "vtt": "WEBVTT\n",
                "full_original": "",
                "full_arabic": "",
            }

        texts = [seg["text"] for seg in raw_segments]
        translations = await self.translator.translate_batch(
            texts,
            source_lang=detected_lang,
            target_lang=cfg.target_lang,
            mode=effective_mode,
            source_type="video",
        )

        cues: list[SubtitleCue] = []
        for idx, (seg, tr) in enumerate(zip(raw_segments, translations), start=1):
            cues.append(
                SubtitleCue(
                    index=idx,
                    start=seg["start"],
                    end=seg["end"],
                    original_text=seg["text"],
                    arabic_text=tr.translated_text,
                    engine=tr.engine,
                )
            )

        return {
            "detected_language": detected_lang,
            "stt_engine": stt_engine,
            "translation_engine": translations[0].engine if translations else "",
            "cues": [c.to_dict() for c in cues],
            "srt": cues_to_srt(cues, bilingual=bilingual),
            "vtt": cues_to_vtt(cues, bilingual=bilingual),
            "full_original": " ".join(c.original_text for c in cues),
            "full_arabic": " ".join(c.arabic_text for c in cues),
        }

    def list_downloaded_whisper_models(self) -> list[str]:
        found: list[str] = []
        if not self._models_dir.exists():
            return found
        for candidate in ("tiny", "base", "small"):
            for child in self._models_dir.glob(f"*{candidate}*"):
                if child.is_dir():
                    found.append(candidate)
                    break
        return found
