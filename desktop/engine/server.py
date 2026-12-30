"""Ta'reeb Live FastAPI + WebSocket Desktop Server."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .article_translator import ArticleTranslator
from .audio_stt import AudioSttEngine
from .cache import TranslationCache
from .config import ConfigStore
from .model_manager import OfflineModelManager
from .ocr_engine import ScreenOcrEngine
from .translator import ArabicTranslator

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("tareeb.server")


class OverlayHub:
    """Broadcasts live Arabic captions and OCR translations to all connected overlays."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._last_payload: dict[str, Any] = {
            "type": "subtitle",
            "source_type": "system",
            "original_text": "Ta'reeb Live Ready",
            "arabic_text": "تعريب لايف جاهز للعمل المباشر",
            "engine": "system",
            "is_offline": True,
            "timestamp": time.time(),
        }

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)
        await ws.send_json(self._last_payload)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        payload.setdefault("timestamp", time.time())
        self._last_payload = payload
        stale: list[WebSocket] = []
        for ws in list(self._clients):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._clients.discard(ws)

    @property
    def client_count(self) -> int:
        return len(self._clients)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=0, max_length=25000)
    source_lang: Optional[str] = None
    target_lang: Optional[str] = None
    mode: Optional[str] = None
    source_type: str = "text"
    record_history: bool = True
    push_overlay: bool = False


class BatchTranslateRequest(BaseModel):
    texts: list[str] = Field(..., max_length=200)
    source_lang: Optional[str] = None
    target_lang: Optional[str] = None
    mode: Optional[str] = None
    source_type: str = "web"


class OcrBase64Request(BaseModel):
    image_base64: str
    lang: Optional[str] = None
    mode: Optional[str] = None
    game_mode: bool = True
    region: Optional[dict[str, int]] = None
    push_overlay: bool = True


class ArticleRequest(BaseModel):
    url: Optional[str] = None
    html: Optional[str] = None
    mode: Optional[str] = None
    source_lang: Optional[str] = None


class ModelInstallRequest(BaseModel):
    from_code: str = "en"
    to_code: str = "ar"
    whisper_model: str = "tiny"


def create_app(
    config_path: Optional[Path] = None,
    db_path: Optional[Path] = None,
    ui_dir: Optional[Path] = None,
) -> FastAPI:
    config_store = ConfigStore(config_path=config_path)
    cache = TranslationCache(db_path=db_path)
    translator = ArabicTranslator(config_store=config_store, cache=cache)
    ocr_engine = ScreenOcrEngine()
    audio_engine = AudioSttEngine(config_store=config_store, translator=translator)
    article_translator = ArticleTranslator(translator=translator)
    model_manager = OfflineModelManager(audio_engine=audio_engine)
    overlay_hub = OverlayHub()

    resolved_ui_dir = ui_dir or (Path(__file__).resolve().parent.parent / "ui")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        await translator.close()

    app = FastAPI(title="Ta'reeb Live — تعريب لايف", version=__version__, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.config_store = config_store
    app.state.cache = cache
    app.state.translator = translator
    app.state.ocr_engine = ocr_engine
    app.state.audio_engine = audio_engine
    app.state.overlay_hub = overlay_hub

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        cfg = config_store.get()
        online_ok = await translator.check_online_connectivity() if cfg.mode != "offline" else False
        return {
            "status": "ok",
            "version": __version__,
            "mode": cfg.mode,
            "online_reachable": online_ok,
            "overlay_clients": overlay_hub.client_count,
            "cache": cache.stats(),
            "models": model_manager.get_status(),
        }

    @app.get("/api/config")
    async def get_config() -> dict[str, Any]:
        return config_store.get().model_dump()

    @app.post("/api/config")
    async def update_config(patch: dict[str, Any]) -> dict[str, Any]:
        updated = config_store.update(patch)
        await overlay_hub.broadcast({"type": "config", "overlay": updated.overlay.model_dump()})
        return updated.model_dump()

    @app.post("/api/translate")
    async def translate_text(req: TranslateRequest) -> dict[str, Any]:
        res = await translator.translate(
            req.text,
            source_lang=req.source_lang,
            target_lang=req.target_lang,
            mode=req.mode,
            source_type=req.source_type,
            record_history=req.record_history,
        )
        data = res.to_dict()
        if req.push_overlay and res.translated_text:
            await overlay_hub.broadcast(
                {
                    "type": "subtitle",
                    "source_type": req.source_type,
                    "original_text": res.source_text,
                    "arabic_text": res.translated_text,
                    "engine": res.engine,
                    "is_offline": res.is_offline,
                }
            )
        return data

    @app.post("/api/translate/batch")
    async def translate_batch(req: BatchTranslateRequest) -> dict[str, Any]:
        results = await translator.translate_batch(
            req.texts,
            source_lang=req.source_lang,
            target_lang=req.target_lang,
            mode=req.mode,
            source_type=req.source_type,
        )
        return {
            "count": len(results),
            "results": [r.to_dict() for r in results],
        }

    @app.post("/api/ocr/image")
    async def ocr_upload(
        file: UploadFile = File(...),
        lang: Optional[str] = Form(None),
        mode: Optional[str] = Form(None),
        game_mode: bool = Form(True),
        push_overlay: bool = Form(True),
    ) -> dict[str, Any]:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Empty image upload")
        cfg = config_store.get()
        loop = asyncio.get_running_loop()
        ocr_res = await loop.run_in_executor(
            None,
            ocr_engine.extract_from_bytes,
            raw,
            lang or cfg.ocr_lang,
            game_mode,
            None,
            False,
        )
        translated_blocks = []
        if ocr_res.blocks:
            block_trs = await translator.translate_batch(
                [b.text for b in ocr_res.blocks],
                mode=mode,
                source_type="screen",
            )
            for blk, tr in zip(ocr_res.blocks, block_trs):
                translated_blocks.append(
                    {
                        "original": blk.text,
                        "arabic": tr.translated_text,
                        "confidence": blk.confidence,
                        "bbox": blk.bbox,
                        "engine": tr.engine,
                    }
                )
        full_tr = await translator.translate(
            ocr_res.full_text,
            mode=mode,
            source_type="screen",
            record_history=bool(ocr_res.full_text),
        )
        if push_overlay and full_tr.translated_text:
            await overlay_hub.broadcast(
                {
                    "type": "subtitle",
                    "source_type": "screen",
                    "original_text": ocr_res.full_text,
                    "arabic_text": full_tr.translated_text,
                    "engine": full_tr.engine,
                    "is_offline": full_tr.is_offline,
                }
            )
        return {
            "ocr": ocr_res.to_dict(),
            "translation": full_tr.to_dict(),
            "blocks": translated_blocks,
        }

    @app.post("/api/ocr/base64")
    async def ocr_base64(req: OcrBase64Request) -> dict[str, Any]:
        cfg = config_store.get()
        loop = asyncio.get_running_loop()
        try:
            ocr_res = await loop.run_in_executor(
                None,
                ocr_engine.extract_from_base64,
                req.image_base64,
                req.lang or cfg.ocr_lang,
                req.game_mode,
                req.region,
                False,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid image data: {exc}") from exc

        full_tr = await translator.translate(
            ocr_res.full_text,
            mode=req.mode,
            source_type="screen",
            record_history=bool(ocr_res.full_text),
        )
        if req.push_overlay and full_tr.translated_text:
            await overlay_hub.broadcast(
                {
                    "type": "subtitle",
                    "source_type": "screen",
                    "original_text": ocr_res.full_text,
                    "arabic_text": full_tr.translated_text,
                    "engine": full_tr.engine,
                    "is_offline": full_tr.is_offline,
                }
            )
        return {
            "ocr": ocr_res.to_dict(),
            "translation": full_tr.to_dict(),
        }

    @app.post("/api/ocr/screen-once")
    async def ocr_screen_once(region: Optional[dict[str, int]] = None, mode: Optional[str] = None) -> dict[str, Any]:
        cfg = config_store.get()
        eff_region = region or cfg.screen_region.model_dump()
        loop = asyncio.get_running_loop()
        try:
            img = await loop.run_in_executor(None, ocr_engine.capture_desktop_screen, eff_region)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Desktop screen capture unavailable in current display session: {exc}",
            ) from exc

        ocr_res = await loop.run_in_executor(None, ocr_engine.extract_text_from_image, img, cfg.ocr_lang, True)
        full_tr = await translator.translate(
            ocr_res.full_text, mode=mode, source_type="screen", record_history=bool(ocr_res.full_text)
        )
        if full_tr.translated_text:
            await overlay_hub.broadcast(
                {
                    "type": "subtitle",
                    "source_type": "screen",
                    "original_text": ocr_res.full_text,
                    "arabic_text": full_tr.translated_text,
                    "engine": full_tr.engine,
                    "is_offline": full_tr.is_offline,
                }
            )
        return {"ocr": ocr_res.to_dict(), "translation": full_tr.to_dict()}

    @app.post("/api/video/translate")
    async def translate_video_or_audio(
        file: UploadFile = File(...),
        source_lang: Optional[str] = Form(None),
        mode: Optional[str] = Form(None),
        bilingual: bool = Form(True),
    ) -> dict[str, Any]:
        raw = await file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="Empty media upload")
        try:
            result = await audio_engine.transcribe_and_translate_file(
                media_bytes=raw,
                filename=file.filename or "video.mp4",
                source_lang=source_lang,
                mode=mode,
                bilingual=bilingual,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        if result.get("full_arabic"):
            cache.add_history(
                "video",
                result["full_original"][:500],
                result["full_arabic"][:500],
                result.get("detected_language", "auto"),
                config_store.get().target_lang,
                f"{result.get('stt_engine')} + {result.get('translation_engine')}",
                mode or config_store.get().mode,
            )
            await overlay_hub.broadcast(
                {
                    "type": "subtitle",
                    "source_type": "video",
                    "original_text": result["cues"][-1]["original_text"] if result["cues"] else "",
                    "arabic_text": result["cues"][-1]["arabic_text"] if result["cues"] else "",
                    "engine": result.get("translation_engine", "video"),
                    "is_offline": "offline" in str(result.get("translation_engine", "")),
                }
            )
        return result

    @app.post("/api/article/translate")
    async def translate_article(req: ArticleRequest) -> dict[str, Any]:
        if not req.url and not req.html:
            raise HTTPException(status_code=400, detail="Provide either url or html")
        try:
            if req.html:
                return await article_translator.translate_html(
                    req.html, url=req.url or "", mode=req.mode, source_lang=req.source_lang
                )
            return await article_translator.translate_url(
                req.url or "", mode=req.mode, source_lang=req.source_lang
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Article translation failed: {exc}") from exc

    @app.get("/api/models")
    async def get_models() -> dict[str, Any]:
        return model_manager.get_status()

    @app.post("/api/models/argos")
    async def install_argos(req: ModelInstallRequest) -> dict[str, Any]:
        return await model_manager.install_argos_pair(req.from_code, req.to_code)

    @app.post("/api/models/whisper")
    async def install_whisper(req: ModelInstallRequest) -> dict[str, Any]:
        return await model_manager.install_whisper_model(req.whisper_model)

    @app.get("/api/history")
    async def get_history(limit: int = 50, source_type: Optional[str] = None) -> dict[str, Any]:
        return {"items": cache.get_history(limit=limit, source_type=source_type)}

    @app.delete("/api/history")
    async def clear_history() -> dict[str, Any]:
        cache.clear_history()
        return {"ok": True}

    @app.websocket("/ws/overlay")
    async def ws_overlay(ws: WebSocket) -> None:
        await overlay_hub.connect(ws)
        try:
            while True:
                msg = await ws.receive_text()
                if msg == "ping":
                    await ws.send_json({"type": "pong", "timestamp": time.time()})
        except WebSocketDisconnect:
            overlay_hub.disconnect(ws)

    @app.websocket("/ws/live-screen")
    async def ws_live_screen(ws: WebSocket) -> None:
        await ws.accept()
        ocr_engine.reset_diff_state()
        try:
            while True:
                raw = await ws.receive_text()
                payload = json.loads(raw)
                img_b64 = payload.get("image_base64", "")
                if not img_b64:
                    continue
                cfg = config_store.get()
                loop = asyncio.get_running_loop()
                ocr_res = await loop.run_in_executor(
                    None,
                    ocr_engine.extract_from_base64,
                    img_b64,
                    payload.get("lang") or cfg.ocr_lang,
                    bool(payload.get("game_mode", True)),
                    payload.get("region"),
                    bool(payload.get("check_diff", True)),
                )
                if not ocr_res.changed or not ocr_res.full_text:
                    await ws.send_json({"type": "unchanged", "changed": False})
                    continue

                tr = await translator.translate(
                    ocr_res.full_text,
                    mode=payload.get("mode") or cfg.mode,
                    source_type="screen",
                    record_history=False,
                )
                out = {
                    "type": "subtitle",
                    "source_type": "screen",
                    "changed": True,
                    "original_text": ocr_res.full_text,
                    "arabic_text": tr.translated_text,
                    "engine": tr.engine,
                    "is_offline": tr.is_offline,
                    "blocks": [b.text for b in ocr_res.blocks],
                }
                await ws.send_json(out)
                await overlay_hub.broadcast(out)
        except WebSocketDisconnect:
            pass

    @app.websocket("/ws/live-audio")
    async def ws_live_audio(ws: WebSocket) -> None:
        await ws.accept()
        try:
            while True:
                audio_bytes = await ws.receive_bytes()
                if len(audio_bytes) < 400:
                    continue
                try:
                    result = await audio_engine.transcribe_and_translate_file(
                        media_bytes=audio_bytes,
                        filename="chunk.webm",
                        bilingual=True,
                    )
                    if result.get("full_arabic"):
                        out = {
                            "type": "subtitle",
                            "source_type": "video",
                            "original_text": result["full_original"],
                            "arabic_text": result["full_arabic"],
                            "engine": f"{result.get('stt_engine')} + {result.get('translation_engine')}",
                            "is_offline": "offline" in str(result.get("translation_engine", "")),
                        }
                        await ws.send_json(out)
                        await overlay_hub.broadcast(out)
                    else:
                        await ws.send_json({"type": "silence"})
                except Exception as exc:
                    await ws.send_json({"type": "error", "detail": str(exc)})
        except WebSocketDisconnect:
            pass

    if resolved_ui_dir.exists():
        @app.get("/overlay", response_class=HTMLResponse)
        async def overlay_page():
            ov = resolved_ui_dir / "overlay.html"
            if ov.exists():
                return FileResponse(ov)
            return HTMLResponse("<h1>Overlay UI missing</h1>", status_code=404)

        app.mount("/", StaticFiles(directory=str(resolved_ui_dir), html=True), name="ui")

    return app


app = create_app()
