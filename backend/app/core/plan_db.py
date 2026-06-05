"""定时任务数据库操作（aiosqlite + 原生 SQL）。"""
from __future__ import annotations

import aiosqlite
import json
import time
from pathlib import Path
from typing import Any, Optional, List

from app.core.logging import get_logger

logger = get_logger(__name__)

DB_PATH = Path(__file__).resolve().parent.parent.parent / 'echomuse.db'

CREATE_PLANS_SQL = """
CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    time TEXT NOT NULL,
    plan_type TEXT NOT NULL DEFAULT 'custom',
    target TEXT DEFAULT '',
    content_requirement TEXT DEFAULT '',
    difficulty TEXT DEFAULT 'normal',
    voice_type TEXT DEFAULT 'zh-CN-XiaoxiaoNeural',
    status TEXT DEFAULT 'active',
    tag TEXT DEFAULT '',
    paused_until INTEGER DEFAULT 0,
    last_pushed_at INTEGER,
    push_count INTEGER DEFAULT 0,
    confirm_message TEXT DEFAULT '',
    created_at INTEGER,
    updated_at INTEGER
);
"""

CREATE_PUSH_HISTORY_SQL = """
CREATE TABLE IF NOT EXISTS push_history (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    pushed_at INTEGER NOT NULL,
    content_text TEXT DEFAULT '',
    tts_path TEXT DEFAULT '',
    listened INTEGER DEFAULT 0,
    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE
);
"""

CREATE_USER_STATE_SQL = """
CREATE TABLE IF NOT EXISTS user_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at INTEGER
);
"""

CREATE_INDEXES_SQL = [
    "CREATE INDEX IF NOT EXISTS idx_plans_status ON plans(status);",
    "CREATE INDEX IF NOT EXISTS idx_plans_time ON plans(time);",
    "CREATE INDEX IF NOT EXISTS idx_push_history_plan ON push_history(plan_id);",
    "CREATE INDEX IF NOT EXISTS idx_push_history_date ON push_history(pushed_at);",
]


async def init_plan_db() -> None:
    """初始化定时任务相关表。"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        await db.execute(CREATE_PLANS_SQL)
        await db.execute(CREATE_PUSH_HISTORY_SQL)
        await db.execute(CREATE_USER_STATE_SQL)
        # 向下兼容：为已有 plans 表添加 paused_until 列
        try:
            await db.execute("ALTER TABLE plans ADD COLUMN paused_until INTEGER DEFAULT 0")
        except Exception:
            pass  # 列已存在，忽略
        for idx_sql in CREATE_INDEXES_SQL:
            await db.execute(idx_sql)
        await db.commit()
    logger.info("定时任务数据库表初始化完成")


def _row_to_dict(row: aiosqlite.Row, convert_keys: Optional[List[str]] = None) -> dict:
    """将 row 转为 dict，可选转换 JSON 字段。"""
    d = dict(row)
    if convert_keys:
        for k in convert_keys:
            if d.get(k):
                try:
                    d[k] = json.loads(d[k])
                except (json.JSONDecodeError, TypeError):
                    d[k] = None
    return d


# ── Plans CRUD ──

async def list_active_plans() -> List[dict]:
    """获取所有运行中的定时任务。"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM plans WHERE status = 'active' ORDER BY time ASC"
        )
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]


async def list_all_plans() -> List[dict]:
    """获取所有定时任务。"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM plans ORDER BY time ASC")
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]


async def get_plan(plan_id: str) -> Optional[dict]:
    """获取单个定时任务。"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,))
        row = await cur.fetchone()
        return _row_to_dict(row) if row else None


async def create_plan(plan: dict) -> dict:
    """创建定时任务。"""
    now = int(time.time())
    plan.setdefault("created_at", now)
    plan.setdefault("updated_at", now)
    plan.setdefault("push_count", 0)
    plan.setdefault("status", "active")
    plan.setdefault("tag", "")
    plan.setdefault("paused_until", 0)
    plan.setdefault("confirm_message", "")

    keys = [
        "id", "time", "plan_type", "target", "content_requirement",
        "difficulty", "voice_type", "status", "tag", "paused_until",
        "last_pushed_at", "push_count", "confirm_message",
        "created_at", "updated_at",
    ]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT INTO plans ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",
            tuple(plan.get(k) for k in keys),
        )
        await db.commit()
    return await get_plan(plan["id"])


async def update_plan(plan_id: str, updates: dict) -> Optional[dict]:
    """更新定时任务。"""
    updates["updated_at"] = int(time.time())
    set_clauses = [f"{k} = ?" for k in updates.keys()]
    values = list(updates.values()) + [plan_id]

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"UPDATE plans SET {', '.join(set_clauses)} WHERE id = ?",
            tuple(values),
        )
        await db.commit()
    return await get_plan(plan_id)


async def delete_plan(plan_id: str) -> bool:
    """删除定时任务。"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        cur = await db.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        await db.commit()
        return cur.rowcount > 0


async def get_plans_by_time(time_str: str) -> List[dict]:
    """获取指定时间点的所有活跃任务。"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM plans WHERE time = ? AND status = 'active'",
            (time_str,),
        )
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]


# ── Push History ──

async def add_push_history(history: dict) -> dict:
    """添加推送历史记录。"""
    keys = ["id", "plan_id", "pushed_at", "content_text", "tts_path", "listened"]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT INTO push_history ({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",
            tuple(history.get(k, "") for k in keys),
        )
        await db.commit()
    return history


async def get_push_history(plan_id: str, limit: int = 30) -> List[dict]:
    """获取指定任务的推送历史。"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM push_history WHERE plan_id = ? ORDER BY pushed_at DESC LIMIT ?",
            (plan_id, limit),
        )
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]


async def get_recent_push_texts(plan_id: str, days: int = 3) -> List[str]:
    """获取最近 N 天的推送文本（用于去重题目）。"""
    cutoff = int(time.time()) - days * 86400
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT content_text FROM push_history WHERE plan_id = ? AND pushed_at >= ? ORDER BY pushed_at DESC",
            (plan_id, cutoff),
        )
        rows = await cur.fetchall()
        return [r[0] for r in rows if r[0]]


async def get_weekly_push_counts(plan_id: str = None) -> dict:
    """获取本周推送统计。"""
    import datetime
    now = datetime.datetime.now()
    week_start = now - datetime.timedelta(days=now.weekday())
    week_start_ts = int(week_start.replace(hour=0, minute=0, second=0).timestamp())

    async with aiosqlite.connect(DB_PATH) as db:
        if plan_id:
            cur = await db.execute(
                "SELECT COUNT(*) FROM push_history WHERE plan_id = ? AND pushed_at >= ?",
                (plan_id, week_start_ts),
            )
        else:
            cur = await db.execute(
                "SELECT COUNT(*) FROM push_history WHERE pushed_at >= ?",
                (week_start_ts,),
            )
        row = await cur.fetchone()
        total = row[0] if row else 0

        # 按类型统计
        cur = await db.execute(
            """SELECT p.plan_type, COUNT(*) as cnt
               FROM push_history h
               JOIN plans p ON h.plan_id = p.id
               WHERE h.pushed_at >= ?
               GROUP BY p.plan_type""",
            (week_start_ts,),
        )
        by_type = {row[0]: row[1] for row in await cur.fetchall()}

    return {
        "total_pushes": total,
        "by_type": by_type,
        "week_start_ts": week_start_ts,
    }


# ── User State (用于场景联动：存储用户位置、偏好等) ──

async def get_user_state(key: str) -> Optional[str]:
    """获取用户状态值。"""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT value FROM user_state WHERE key = ?", (key,))
        row = await cur.fetchone()
        return row[0] if row else None


async def set_user_state(key: str, value: str) -> None:
    """设置用户状态值。"""
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO user_state (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, now),
        )
        await db.commit()


async def get_user_location() -> dict | None:
    """获取用户最近位置。"""
    loc_str = await get_user_state("last_location")
    if not loc_str:
        return None
    try:
        lat, lng = loc_str.split(",")
        return {"lat": float(lat), "lng": float(lng)}
    except (ValueError, TypeError):
        return None


async def set_user_location(lat: float, lng: float) -> None:
    """存储用户最近位置。"""
    await set_user_state("last_location", f"{lat},{lng}")


# ── 自动恢复 + 今日时间线 ──

async def get_plans_to_auto_resume() -> List[dict]:
    """查询暂停截止时间已到的任务（需自动恢复为 active）。"""
    now = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM plans WHERE status = 'paused' AND paused_until > 0 AND paused_until <= ?",
            (now,),
        )
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]


async def get_today_push_history() -> List[dict]:
    """获取今日所有推送历史（用于晚间总结和前端时间线）。"""
    import datetime
    now = datetime.datetime.now()
    today_start = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """SELECT h.*, p.plan_type, p.target
               FROM push_history h
               JOIN plans p ON h.plan_id = p.id
               WHERE h.pushed_at >= ?
               ORDER BY h.pushed_at ASC""",
            (today_start,),
        )
        rows = await cur.fetchall()
        return [_row_to_dict(r) for r in rows]