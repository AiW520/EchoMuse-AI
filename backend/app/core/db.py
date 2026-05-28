"""SQLite 持久化（aiosqlite + 原生 SQL，避免 ORM 依赖）。"""
import aiosqlite
import json
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent.parent / 'echomuse.db'

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  title TEXT,
  cover TEXT,
  summary TEXT,
  tags TEXT,
  transcript TEXT,
  analysis TEXT,
  contents TEXT,
  images TEXT,
  videos TEXT,
  ppts TEXT,
  audios TEXT,
  conversation TEXT,
  created_at INTEGER,
  updated_at INTEGER
);
"""

ADD_COLS = ['videos', 'ppts', 'audios']


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_SQL)
        # 兼容旧库：补上缺失列
        cur = await db.execute('PRAGMA table_info(projects)')
        existing = {row[1] for row in await cur.fetchall()}
        for col in ADD_COLS:
            if col not in existing:
                await db.execute(f'ALTER TABLE projects ADD COLUMN {col} TEXT')
        await db.commit()


def _row_to_project(row: aiosqlite.Row) -> dict[str, Any]:
    d = dict(row)
    json_keys = ('tags', 'transcript', 'analysis', 'contents',
                 'images', 'videos', 'ppts', 'audios', 'conversation')
    for k in json_keys:
        if d.get(k):
            try:
                d[k] = json.loads(d[k])
            except (json.JSONDecodeError, TypeError):
                d[k] = None
        else:
            d[k] = [] if k != 'analysis' else None
    return d


async def list_projects() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute('SELECT * FROM projects ORDER BY updated_at DESC')
        rows = await cur.fetchall()
        return [_row_to_project(r) for r in rows]


async def get_project(pid: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute('SELECT * FROM projects WHERE id = ?', (pid,))
        row = await cur.fetchone()
        return _row_to_project(row) if row else None


async def upsert_project(p: dict) -> dict:
    keys = ['id', 'title', 'cover', 'summary', 'tags', 'transcript',
            'analysis', 'contents', 'images', 'videos', 'ppts', 'audios',
            'conversation', 'created_at', 'updated_at']
    payload = {k: p.get(k) for k in keys}
    json_keys = ('tags', 'transcript', 'analysis', 'contents',
                 'images', 'videos', 'ppts', 'audios', 'conversation')
    for k in json_keys:
        payload[k] = json.dumps(payload[k] or ([] if k != 'analysis' else None), ensure_ascii=False)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"""INSERT OR REPLACE INTO projects ({','.join(keys)})
                VALUES ({','.join('?' for _ in keys)})""",
            tuple(payload[k] for k in keys)
        )
        await db.commit()
    return await get_project(p['id'])  # type: ignore[return-value]


async def delete_project(pid: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('DELETE FROM projects WHERE id = ?', (pid,))
        await db.commit()
