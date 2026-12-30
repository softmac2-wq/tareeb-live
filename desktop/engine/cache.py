"""SQLite translation cache and history storage for Ta'reeb Live."""

from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Optional

from .config import get_data_dir


class TranslationCache:
    """Thread-safe LRU + SQLite persistent translation cache and history store."""

    def __init__(self, db_path: Optional[Path] = None, memory_limit: int = 2000) -> None:
        self.db_path = db_path or (get_data_dir() / "tareeb_cache.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._memory_limit = memory_limit
        self._memory: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS translations (
                    cache_key TEXT PRIMARY KEY,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    engine TEXT NOT NULL,
                    is_offline INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_type TEXT NOT NULL,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    engine TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_history_created ON history(created_at DESC)")
            conn.commit()

    @staticmethod
    def make_key(text: str, source_lang: str, target_lang: str, mode_bucket: str) -> str:
        raw = f"{mode_bucket}|{source_lang.lower()}|{target_lang.lower()}|{text.strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, text: str, source_lang: str, target_lang: str, mode_bucket: str) -> Optional[dict[str, Any]]:
        key = self.make_key(text, source_lang, target_lang, mode_bucket)
        with self._lock:
            if key in self._memory:
                self._memory.move_to_end(key)
                return dict(self._memory[key])

        with self._connect() as conn:
            row = conn.execute(
                "SELECT source_text, translated_text, source_lang, target_lang, engine, is_offline "
                "FROM translations WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if not row:
                return None
            item = {
                "source_text": row["source_text"],
                "translated_text": row["translated_text"],
                "source_lang": row["source_lang"],
                "target_lang": row["target_lang"],
                "engine": row["engine"],
                "is_offline": bool(row["is_offline"]),
                "cached": True,
            }

        with self._lock:
            self._memory[key] = item
            if len(self._memory) > self._memory_limit:
                self._memory.popitem(last=False)
        return dict(item)

    def put(
        self,
        text: str,
        translated_text: str,
        source_lang: str,
        target_lang: str,
        engine: str,
        is_offline: bool,
        mode_bucket: str,
    ) -> None:
        key = self.make_key(text, source_lang, target_lang, mode_bucket)
        now = time.time()
        item = {
            "source_text": text,
            "translated_text": translated_text,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "engine": engine,
            "is_offline": is_offline,
            "cached": False,
        }
        with self._lock:
            self._memory[key] = item
            self._memory.move_to_end(key)
            if len(self._memory) > self._memory_limit:
                self._memory.popitem(last=False)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO translations (cache_key, source_text, translated_text, source_lang, target_lang, engine, is_offline, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    translated_text=excluded.translated_text,
                    engine=excluded.engine,
                    is_offline=excluded.is_offline,
                    updated_at=excluded.updated_at
                """,
                (key, text, translated_text, source_lang, target_lang, engine, int(is_offline), now),
            )
            conn.commit()

    def add_history(
        self,
        source_type: str,
        source_text: str,
        translated_text: str,
        source_lang: str,
        target_lang: str,
        engine: str,
        mode: str,
    ) -> int:
        now = time.time()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO history (source_type, source_text, translated_text, source_lang, target_lang, engine, mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (source_type, source_text, translated_text, source_lang, target_lang, engine, mode, now),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def get_history(self, limit: int = 50, source_type: Optional[str] = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if source_type:
                rows = conn.execute(
                    "SELECT * FROM history WHERE source_type = ? ORDER BY created_at DESC LIMIT ?",
                    (source_type, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM history ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def clear_history(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history")
            conn.commit()

    def stats(self) -> dict[str, int]:
        with self._connect() as conn:
            cached = conn.execute("SELECT COUNT(*) FROM translations").fetchone()[0]
            history = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
            return {"cached_entries": int(cached), "history_entries": int(history)}
