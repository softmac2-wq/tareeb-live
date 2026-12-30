"""Unified Online / Offline / Auto-Hybrid Arabic Translation Engine."""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from .cache import TranslationCache
from .config import AppConfig, ConfigStore
from .offline_lexicon import is_mostly_arabic, lookup_exact_glossary, translate_with_offline_lexicon

logger = logging.getLogger("tareeb.translator")


@dataclass
class TranslationResult:
    source_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    engine: str
    is_offline: bool
    cached: bool = False
    mode_used: str = "auto"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_text": self.source_text,
            "translated_text": self.translated_text,
            "source_lang": self.source_lang,
            "target_lang": self.target_lang,
            "engine": self.engine,
            "is_offline": self.is_offline,
            "cached": self.cached,
            "mode_used": self.mode_used,
        }


class ArabicTranslator:
    """Multi-provider online + offline neural (Argos) + local lexicon Arabic translator."""

    def __init__(self, config_store: ConfigStore, cache: TranslationCache) -> None:
        self.config_store = config_store
        self.cache = cache
        self._argos_available: Optional[bool] = None
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=5.0),
            headers={"User-Agent": "TareebLive/1.0"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    def _get_argos_installed_pairs(self) -> list[tuple[str, str]]:
        try:
            import argostranslate.translate as argos_translate  # type: ignore

            langs = argos_translate.get_installed_languages()
            pairs: list[tuple[str, str]] = []
            for src in langs:
                for tr in src.translations_from:
                    pairs.append((src.code, tr.to_lang.code))
            return pairs
        except Exception:
            return []

    def _translate_argos_sync(self, text: str, source_lang: str, target_lang: str) -> Optional[str]:
        try:
            import argostranslate.translate as argos_translate  # type: ignore

            installed = argos_translate.get_installed_languages()
            if not installed:
                return None

            src_code = "en" if source_lang in ("auto", "", None) else source_lang.split("-")[0].lower()
            tgt_code = target_lang.split("-")[0].lower()

            src_lang = next((l for l in installed if l.code == src_code), None)
            tgt_lang = next((l for l in installed if l.code == tgt_code), None)
            if not src_lang or not tgt_lang:
                return None
            translation = src_lang.get_translation(tgt_lang)
            if not translation:
                return None
            translated = translation.translate(text)
            if translated and translated.strip():
                return translated.strip()
        except Exception as exc:
            logger.debug("Argos offline translation error: %s", exc)
        return None

    async def _translate_google_online(
        self, text: str, source_lang: str, target_lang: str
    ) -> tuple[str, str]:
        sl = "auto" if source_lang in ("", "auto", None) else source_lang
        url = "https://translate.googleapis.com/translate_a/single"
        params = {
            "client": "gtx",
            "sl": sl,
            "tl": target_lang,
            "dt": "t",
            "q": text,
        }
        resp = await self._client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        segments = data[0] if isinstance(data, list) and data else []
        translated = "".join(seg[0] for seg in segments if isinstance(seg, list) and seg and seg[0])
        detected = data[2] if isinstance(data, list) and len(data) > 2 and isinstance(data[2], str) else sl
        if not translated.strip():
            raise ValueError("Empty response from Google Translate")
        return translated.strip(), detected

    async def _translate_mymemory_online(
        self, text: str, source_lang: str, target_lang: str
    ) -> tuple[str, str]:
        sl = "en" if source_lang in ("", "auto", None) else source_lang
        url = "https://api.mymemory.translated.net/get"
        params = {"q": text[:490], "langpair": f"{sl}|{target_lang}"}
        resp = await self._client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        translated = data.get("responseData", {}).get("translatedText", "")
        if not translated.strip():
            raise ValueError("Empty response from MyMemory")
        return translated.strip(), sl

    async def _translate_libre_online(
        self, text: str, source_lang: str, target_lang: str, cfg: AppConfig
    ) -> tuple[str, str]:
        sl = "auto" if source_lang in ("", "auto", None) else source_lang
        payload = {"q": text, "source": sl, "target": target_lang, "format": "text"}
        resp = await self._client.post(cfg.libretranslate_url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        translated = data.get("translatedText", "")
        if not translated.strip():
            raise ValueError("Empty response from LibreTranslate")
        return translated.strip(), sl

    async def _translate_openai_compatible(
        self, text: str, source_lang: str, target_lang: str, cfg: AppConfig
    ) -> tuple[str, str]:
        if not cfg.custom_api_url or not cfg.custom_api_key:
            raise ValueError("Custom OpenAI-compatible API URL or API key not configured")
        endpoint = cfg.custom_api_url.rstrip("/")
        if not endpoint.endswith("/chat/completions"):
            endpoint = f"{endpoint}/chat/completions"

        system_prompt = (
            "You are Ta'reeb Live, an expert Arabic localization engine for movies, live videos, "
            "video games, articles, and apps. Translate the user's text into natural, clear, idiomatic "
            "Modern Standard Arabic. Preserve meaning, tone, and gaming/tech terms naturally. "
            "Output ONLY the Arabic translation with no explanations or quotes."
        )
        headers = {
            "Authorization": f"Bearer {cfg.custom_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": cfg.custom_model or "gpt-4o-mini",
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text},
            ],
        }
        resp = await self._client.post(endpoint, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        return content, source_lang or "auto"

    async def _try_online_providers(
        self, text: str, source_lang: str, target_lang: str, cfg: AppConfig
    ) -> tuple[str, str, str]:
        order: list[str] = [cfg.online_provider]
        for fallback in ("google", "mymemory"):
            if fallback not in order:
                order.append(fallback)

        last_err: Optional[Exception] = None
        for provider in order:
            try:
                if provider == "openai_compatible":
                    tr, det = await self._translate_openai_compatible(text, source_lang, target_lang, cfg)
                    return tr, det, "online:llm"
                if provider == "libretranslate":
                    tr, det = await self._translate_libre_online(text, source_lang, target_lang, cfg)
                    return tr, det, "online:libretranslate"
                if provider == "mymemory":
                    tr, det = await self._translate_mymemory_online(text, source_lang, target_lang)
                    return tr, det, "online:mymemory"
                tr, det = await self._translate_google_online(text, source_lang, target_lang)
                return tr, det, "online:google"
            except Exception as exc:
                last_err = exc
                logger.warning("Online provider %s failed: %s", provider, exc)

        raise RuntimeError(f"All online translation providers failed: {last_err}")

    async def _translate_offline(
        self, text: str, source_lang: str, target_lang: str, cfg: AppConfig
    ) -> tuple[str, str, str]:
        # 1. Exact gaming/UI/subtitle glossary match (fastest & highest precision for HUDs)
        if cfg.gaming_glossary_enabled and target_lang.startswith("ar"):
            exact = lookup_exact_glossary(text)
            if exact:
                return exact, source_lang or "en", "offline:glossary"

        # 2. Neural offline translation via Argos Translate (OpenNMT/CTranslate2)
        loop = asyncio.get_running_loop()
        argos_out = await loop.run_in_executor(
            None, self._translate_argos_sync, text, source_lang, target_lang
        )
        if argos_out:
            return argos_out, ("en" if source_lang == "auto" else source_lang), "offline:argos_neural"

        # 3. Built-in zero-download offline lexicon fallback
        lex_out, _coverage = translate_with_offline_lexicon(text)
        return lex_out, ("en" if source_lang == "auto" else source_lang), "offline:lexicon"

    async def translate(
        self,
        text: str,
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
        mode: Optional[str] = None,
        source_type: str = "text",
        record_history: bool = False,
    ) -> TranslationResult:
        cfg = self.config_store.get()
        cleaned = re.sub(r"\s+", " ", text or "").strip()
        src = source_lang or cfg.source_lang or "auto"
        tgt = target_lang or cfg.target_lang or "ar"
        effective_mode = (mode or cfg.mode or "auto").lower()

        if not cleaned:
            return TranslationResult(
                source_text="",
                translated_text="",
                source_lang=src,
                target_lang=tgt,
                engine="noop",
                is_offline=True,
                cached=False,
                mode_used=effective_mode,
            )

        # Already Arabic? Return directly without roundtrip
        if tgt.startswith("ar") and is_mostly_arabic(cleaned):
            return TranslationResult(
                source_text=cleaned,
                translated_text=cleaned,
                source_lang="ar",
                target_lang=tgt,
                engine="passthrough:arabic",
                is_offline=True,
                cached=False,
                mode_used=effective_mode,
            )

        # Check fast gaming glossary first for short HUD tokens in any mode
        if cfg.gaming_glossary_enabled and tgt.startswith("ar") and len(cleaned) <= 45:
            exact = lookup_exact_glossary(cleaned)
            if exact:
                res = TranslationResult(
                    source_text=cleaned,
                    translated_text=exact,
                    source_lang="en" if src == "auto" else src,
                    target_lang=tgt,
                    engine="glossary:instant",
                    is_offline=True,
                    cached=False,
                    mode_used=effective_mode,
                )
                if record_history:
                    self.cache.add_history(
                        source_type, cleaned, exact, res.source_lang, tgt, res.engine, effective_mode
                    )
                return res

        # Check persistent cache
        cache_bucket = "offline" if effective_mode == "offline" else "online"
        cached = self.cache.get(cleaned, src, tgt, cache_bucket)
        if cached:
            res = TranslationResult(
                source_text=cleaned,
                translated_text=cached["translated_text"],
                source_lang=cached["source_lang"],
                target_lang=cached["target_lang"],
                engine=cached["engine"],
                is_offline=cached["is_offline"],
                cached=True,
                mode_used=effective_mode,
            )
            if record_history:
                self.cache.add_history(
                    source_type, cleaned, res.translated_text, res.source_lang, tgt, f"{res.engine}(cache)", effective_mode
                )
            return res

        # Execute translation according to requested mode
        if effective_mode == "offline":
            translated, detected, engine_name = await self._translate_offline(cleaned, src, tgt, cfg)
            is_offline = True
        elif effective_mode == "online":
            try:
                translated, detected, engine_name = await self._try_online_providers(cleaned, src, tgt, cfg)
                is_offline = False
            except Exception:
                # Never hard-crash a user mid-game or mid-video; annotate degraded offline fallback
                translated, detected, engine_name = await self._translate_offline(cleaned, src, tgt, cfg)
                engine_name = f"fallback:{engine_name}"
                is_offline = True
        else:  # auto-hybrid
            try:
                translated, detected, engine_name = await self._try_online_providers(cleaned, src, tgt, cfg)
                is_offline = False
            except Exception:
                translated, detected, engine_name = await self._translate_offline(cleaned, src, tgt, cfg)
                is_offline = True

        self.cache.put(
            cleaned,
            translated,
            detected,
            tgt,
            engine_name,
            is_offline,
            "offline" if is_offline else "online",
        )
        if record_history:
            self.cache.add_history(
                source_type, cleaned, translated, detected, tgt, engine_name, effective_mode
            )

        return TranslationResult(
            source_text=cleaned,
            translated_text=translated,
            source_lang=detected,
            target_lang=tgt,
            engine=engine_name,
            is_offline=is_offline,
            cached=False,
            mode_used=effective_mode,
        )

    async def translate_batch(
        self,
        texts: list[str],
        source_lang: Optional[str] = None,
        target_lang: Optional[str] = None,
        mode: Optional[str] = None,
        source_type: str = "batch",
        concurrency: int = 5,
    ) -> list[TranslationResult]:
        sem = asyncio.Semaphore(concurrency)

        async def _one(item: str) -> TranslationResult:
            async with sem:
                return await self.translate(
                    item,
                    source_lang=source_lang,
                    target_lang=target_lang,
                    mode=mode,
                    source_type=source_type,
                    record_history=False,
                )

        return list(await asyncio.gather(*(_one(t) for t in texts)))

    async def check_online_connectivity(self) -> bool:
        try:
            resp = await self._client.get("https://translate.googleapis.com/generate_204", timeout=3.0)
            return resp.status_code < 500
        except Exception:
            return False
