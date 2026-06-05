"""NOVA —— EchoMuse AI 核心语音助手 API。

提供三个端点：
- POST /nova/chat    对话（文本输入 → 文本输出，含情感/模式/上下文）
- POST /nova/tts     文本转语音（Edge-TTS）
- POST /nova/emotion  纯情感检测
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import (
    api_key_dependency,
    rate_limit_dependency,
    sanitize_user_input,
    sanitize_llm_output,
)
from app.models.schemas import Envelope
from app.prompts.nova import (
    NOVA_SYSTEM_PROMPT,
    detect_emotion,
    detect_mode,
    assemble_context,
)
from app.services.llm import llm
from app.services.tts import synthesize, list_voices, _clean_for_tts

logger = get_logger(__name__)
router = APIRouter(
    prefix="/nova",
    tags=["nova"],
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
)


def _audio_media_type(audio: bytes) -> str:
    return "audio/wav" if audio.startswith(b"RIFF") else "audio/mpeg"


# ─────────────────────── 会话存储（内存 + TTL） ───────────────────────

from collections import defaultdict

# 每个 session 存储：{"messages": [...], "last_active": timestamp}
_session_store: dict[str, dict] = defaultdict(
    lambda: {"messages": [], "last_active": 0.0}
)
MAX_HISTORY = 8          # 保留最近 8 轮（16 条）
SESSION_TTL = 3600 * 6   # 6 小时无活动自动清理


def _cleanup_expired_sessions() -> int:
    """清理过期会话。"""
    now = time.monotonic()
    expired = [
        sid for sid, d in _session_store.items()
        if now - d["last_active"] > SESSION_TTL
    ]
    for sid in expired:
        del _session_store[sid]
    if expired:
        logger.info("会话清理 | removed=%d active=%d", len(expired), len(_session_store))
    return len(expired)


def _get_history(session_id: str) -> list[dict]:
    # 定期清理（每 50 次调用触发一次）
    _get_history._call_count = getattr(_get_history, "_call_count", 0) + 1
    if _get_history._call_count % 50 == 0:
        _cleanup_expired_sessions()

    data = _session_store.get(session_id)
    if not data:
        return []
    data["last_active"] = time.monotonic()
    return data["messages"][-MAX_HISTORY * 2:]


def _append_history(session_id: str, role: str, content: str) -> None:
    data = _session_store[session_id]
    data["messages"].append({"role": role, "content": content})
    if len(data["messages"]) > MAX_HISTORY * 2:
        data["messages"] = data["messages"][-MAX_HISTORY * 2:]
    data["last_active"] = time.monotonic()


# ─────────────────────── 端点 ───────────────────────


@router.post("/chat", response_model=Envelope)
async def nova_chat(req: dict):
    """NOVA 核心对话。

    Body:
        text: str           用户说话内容（ASR 转写后的文本）
        message: str        替代 text 参数（兼容前端）
        session_id: str     会话 ID（可选，不传自动创建）
        current_page: str   当前页面名（可选，如 "workspace"）
        project_title: str  当前项目标题（可选）
        emotion: str        前端传入的情绪（可选，"tired"/"sad"/...）
    """
    text = (req.get("text") or req.get("message") or "").strip()
    if not text:
        return Envelope(ok=False, error="text 不能为空")

    # ═══ 安全：Prompt Injection 防御 ═══
    try:
        text = sanitize_user_input(text, label="nova_chat")
    except ValueError as e:
        logger.warning("NOVA 输入被拦截 | reason=%s", str(e))
        return Envelope(ok=False, error="输入包含不安全内容，请重新表述")

    session_id = req.get("session_id", "default")
    current_page = req.get("current_page", "")
    project_title = (req.get("project_title") or "")[:200]  # 截断防止过长
    frontend_emotion = req.get("emotion")

    # 1. 情感检测
    emotion = detect_emotion(text)
    if frontend_emotion:
        emotion = {
            "primary": frontend_emotion,
            "confidence": 0.8,
            "description": {"tired": "疲惫", "sad": "低落", "anxious": "焦虑",
                            "happy": "开心", "curious": "好奇", "lonely": "孤独"}.get(
                                frontend_emotion, "平静"),
        }

    # 2. 模式判断
    now = datetime.now(timezone.utc)
    local_hour = (now.hour + 8) % 24  # UTC → CST
    mode = detect_mode(text, emotion, current_page, local_hour)

    logger.info(
        "NOVA 对话 | session=%s page=%s emotion=%s mode=%s text_len=%d",
        session_id, current_page or "-", emotion["primary"], mode, len(text),
    )

    # 3. 组装上下文消息
    context_msg = assemble_context(
        text=text,
        emotion=emotion,
        mode=mode,
        project_title=project_title,
        current_page=current_page,
        hour=local_hour,
    )

    history = _get_history(session_id)
    messages = [
        {"role": "system", "content": NOVA_SYSTEM_PROMPT},
        *history[-MAX_HISTORY * 2:],
        {"role": "user", "content": context_msg},
    ]

    # 4. 调用 DeepSeek
    t0 = time.monotonic()
    raw_reply = await llm.chat(messages, temperature=0.85, timeout=30.0)
    elapsed = time.monotonic() - t0

    # ═══ 安全：LLM 输出过滤 ═══
    reply = sanitize_llm_output(raw_reply, label="nova_reply")

    # 5. 保存对话历史（存原始文本，不存过滤后）
    _append_history(session_id, "user", text)
    _append_history(session_id, "assistant", reply)

    # 6. 清理 TTS 文本
    tts_text = _clean_for_tts(reply)

    logger.info(
        "NOVA 回复 | mode=%s emotion=%s elapsed=%.2fs reply_len=%d",
        mode, emotion["primary"], elapsed, len(reply),
    )

    return Envelope(data={
        "reply": reply,
        "tts_text": tts_text,
        "emotion": emotion,
        "mode": mode,
        "session_id": session_id,
        "elapsed_ms": int(elapsed * 1000),
        "timestamp": int(time.time() * 1000),
    })


@router.post("/tts")
async def nova_tts(req: dict):
    """将文本转为 NOVA 语音。

    Body:
        text: str    要朗读的文字
        mode: str    NOVA 模式（companion/creative/tech/casual），默认 casual
    """
    text = (req.get("text") or "").strip()
    if not text:
        return Response(content=b"", media_type="audio/mpeg")

    mode = req.get("mode", "casual")
    audio = await synthesize(text, mode)

    if not audio:
        return Envelope(ok=False, error="TTS 合成失败")

    return Response(content=audio, media_type=_audio_media_type(audio))


@router.post("/emotion", response_model=Envelope)
async def nova_emotion(req: dict):
    """纯情感检测（不对话）。"""
    text = (req.get("text") or "").strip()
    if not text:
        return Envelope(ok=False, error="text 不能为空")

    emotion = detect_emotion(text)
    now = datetime.now(timezone.utc)
    local_hour = (now.hour + 8) % 24
    mode = detect_mode(text, emotion, "", local_hour)

    return Envelope(data={
        "emotion": emotion,
        "mode": mode,
    })


@router.get("/voices", response_model=Envelope)
async def nova_voices():
    """列出可用 TTS 语音角色。"""
    return Envelope(data=list_voices())


@router.post("/clear")
async def nova_clear(req: dict):
    """清除会话历史。"""
    session_id = req.get("session_id", "default")
    _session_store.pop(session_id, None)
    logger.info("NOVA 会话已清除 | session=%s", session_id)
    return Envelope(data={"ok": True})
