"""Web Article & Webpage Arabic Reader Translator."""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

import httpx
from bs4 import BeautifulSoup

from .translator import ArabicTranslator

logger = logging.getLogger("tareeb.article")


class ArticleTranslator:
    """Fetches and translates web articles or raw HTML/text into clean RTL Arabic."""

    def __init__(self, translator: ArabicTranslator) -> None:
        self.translator = translator

    @staticmethod
    def extract_readable_blocks(html: str) -> tuple[str, list[dict[str, str]]]:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "aside", "iframe", "form"]):
            tag.decompose()

        title_tag = soup.find("h1") or soup.find("title")
        title = re.sub(r"\s+", " ", title_tag.get_text(" ", strip=True)) if title_tag else ""

        root = soup.find("article") or soup.find("main") or soup.body or soup
        blocks: list[dict[str, str]] = []
        seen: set[str] = {title} if title else set()

        for el in root.find_all(["h1", "h2", "h3", "p", "li", "blockquote"]):
            text = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
            if len(text) < 15 or text in seen:
                continue
            seen.add(text)
            blocks.append({"tag": el.name, "original": text})
            if len(blocks) >= 60:
                break

        if not blocks:
            raw_text = re.sub(r"\s+", " ", root.get_text(" ", strip=True))
            for chunk in [c.strip() for c in re.split(r"(?<=[.!?])\s+", raw_text) if len(c.strip()) >= 15][:40]:
                blocks.append({"tag": "p", "original": chunk})

        return title, blocks

    async def translate_url(
        self,
        url: str,
        mode: Optional[str] = None,
        source_lang: Optional[str] = None,
    ) -> dict[str, Any]:
        if not url.startswith(("http://", "https://")):
            url = f"https://{url}"

        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; TareebLive/1.0)"},
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html = resp.text

        return await self.translate_html(html, url=url, mode=mode, source_lang=source_lang)

    async def translate_html(
        self,
        html: str,
        url: str = "",
        mode: Optional[str] = None,
        source_lang: Optional[str] = None,
    ) -> dict[str, Any]:
        title, blocks = self.extract_readable_blocks(html)
        all_inputs = ([title] if title else []) + [b["original"] for b in blocks]
        results = await self.translator.translate_batch(
            all_inputs,
            source_lang=source_lang,
            mode=mode,
            source_type="article",
            concurrency=6,
        )

        translated_title = ""
        offset = 0
        if title:
            translated_title = results[0].translated_text if results else title
            offset = 1

        translated_blocks = []
        engine_used = results[0].engine if results else ""
        for blk, tr in zip(blocks, results[offset:]):
            translated_blocks.append(
                {
                    "tag": blk["tag"],
                    "original": blk["original"],
                    "arabic": tr.translated_text,
                    "engine": tr.engine,
                }
            )

        return {
            "url": url,
            "original_title": title,
            "arabic_title": translated_title,
            "blocks": translated_blocks,
            "block_count": len(translated_blocks),
            "engine": engine_used,
        }
