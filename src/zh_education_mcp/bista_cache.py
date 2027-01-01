"""Ein Cache-Eintrag pro BISTA-URL. SQLite ist optional und enthält keine Tool-Eingaben."""

from __future__ import annotations

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .config import settings
from .constants import CACHE_TTL, JULY_TTL, MAX_CACHE_AGE
from .logging_setup import log

# Nur die beiden Grenzen des Monats Juli interessieren. Beide liegen in der
# Schweizer Sommerzeit, auch auf Systemen ohne installierte IANA-Datenbank.
_CEST = timezone(timedelta(hours=2))


@dataclass(frozen=True)
class Snapshot:
    rows: list[dict]
    checked: float
    etag: str | None
    modified: str | None

    def fresh(self, now: float) -> bool:
        start = datetime.fromtimestamp(self.checked, _CEST)
        current = datetime.fromtimestamp(now, _CEST)
        if current.month == 7 and start.month != 7:
            return False
        ttl = JULY_TTL if start.month == 7 else CACHE_TTL
        return 0 <= now - self.checked < ttl

    def usable(self, now: float) -> bool:
        return 0 <= now - self.checked < MAX_CACHE_AGE

    def validators(self) -> dict[str, str]:
        if self.etag:
            return {"If-None-Match": self.etag}
        if self.modified:
            return {"If-Modified-Since": self.modified}
        return {}


@dataclass
class Slot:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    snapshot: Snapshot | None = None
    retry_at: float = 0.0


def _query(sql: str, values: tuple) -> tuple | None:
    directory = settings.bista_cache_dir
    if directory is None:
        return None
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(directory / "bista-v1.sqlite3", timeout=1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS datasets (
                url TEXT PRIMARY KEY, checked REAL, etag TEXT, modified TEXT,
                csv TEXT, retry_at REAL NOT NULL DEFAULT 0)""")
            return db.execute(sql, values).fetchone()
    except (OSError, sqlite3.Error) as exc:
        log.warning("disk_cache_unavailable", error_type=type(exc).__name__)
        return None


async def read(url: str) -> tuple | None:
    return await asyncio.to_thread(
        _query, "SELECT checked, etag, modified, csv, retry_at FROM datasets WHERE url=?", (url,)
    )


async def write(url: str, snapshot: Snapshot, text: str | None, previous: float | None) -> None:
    # Ein 304 schreibt nur Metadaten und bestätigt genau die geprüfte Version.
    meta = (snapshot.checked, snapshot.etag, snapshot.modified)
    if text is None:
        await asyncio.to_thread(
            _query,
            """UPDATE datasets SET checked=?, etag=?, modified=?, retry_at=0
                       WHERE url=? AND checked=?""",
            (*meta, url, previous),
        )
    else:
        await asyncio.to_thread(
            _query,
            "INSERT OR REPLACE INTO datasets(checked,etag,modified,url,csv) VALUES(?,?,?,?,?)",
            (*meta, url, text),
        )


async def pause(url: str, until: float) -> None:
    await asyncio.to_thread(
        _query,
        """INSERT INTO datasets(url,retry_at) VALUES(?,?)
                   ON CONFLICT(url) DO UPDATE SET retry_at=max(retry_at,excluded.retry_at)""",
        (url, until),
    )


async def discard(url: str) -> None:
    await asyncio.to_thread(_query, "DELETE FROM datasets WHERE url=?", (url,))
