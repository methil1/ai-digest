import hashlib
import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "digest.db"

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS sent_items (
    url_hash TEXT PRIMARY KEY,
    title    TEXT,
    source   TEXT,
    sent_at  TEXT DEFAULT (datetime('now', 'localtime'))
);
"""

async def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(CREATE_TABLES)
        await db.commit()

def url_hash(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()

async def is_sent(url: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT 1 FROM sent_items WHERE url_hash = ?", (url_hash(url),)
        ) as cur:
            return await cur.fetchone() is not None

async def mark_sent(url: str, title: str, source: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO sent_items (url_hash, title, source) VALUES (?, ?, ?)",
            (url_hash(url), title, source),
        )
        await db.commit()
