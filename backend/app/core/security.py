"""安全模块 —— API 认证 + 输入过滤 + 速率限制。

提供：
- API Key 认证依赖（FastAPI Depends）
- 用户输入净化（防 Prompt Injection）
- 简单内存速率限制器
"""
from __future__ import annotations

import os
import re
import time
import hmac
from collections import defaultdict
from pathlib import Path

from fastapi import Request, HTTPException, status

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ─────────────────────── 1. API Key 认证 ───────────────────────

# 公开端点（无需认证）
PUBLIC_ENDPOINTS: set[str] = {
    "/",
    "/api/health",
    "/docs",
    "/openapi.json",
    "/redoc",
}

# 仅当配置了 API_SECRET_KEY 时才强制认证
# 开发阶段可设空字符串跳过
SKIP_AUTH: bool = not settings.API_SECRET_KEY


async def api_key_dependency(request: Request) -> None:
    """FastAPI 依赖：验证 X-API-Key 请求头。

    用法：
        @router.post("/endpoint")
        async def handler(req: dict, _auth=Depends(api_key_dependency)):
            ...
    """
    if SKIP_AUTH:
        return

    # 公开端点跳过
    path = request.url.path.rstrip("/")
    if path in PUBLIC_ENDPOINTS:
        return

    provided = request.headers.get("X-API-Key", "")
    if not provided:
        logger.warning("认证失败 | 缺少 X-API-Key | ip=%s path=%s",
                       request.client.host if request.client else "?",
                       request.url.path)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证凭证",
        )

    # 恒定时间比较防时序攻击
    if not hmac.compare_digest(provided, settings.API_SECRET_KEY):
        logger.warning("认证失败 | API Key 不匹配 | ip=%s",
                       request.client.host if request.client else "?")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证凭证无效",
        )


# ─────────────────────── 2. Prompt Injection 防护 ───────────────────────

# 已知 Prompt Injection 模式
INJECTION_PATTERNS: list[tuple[str, str]] = [
    # 试图覆盖系统指令
    (r"(?i)ignore\s+(all\s+)?(previous|above|prior)\s+(instructions?|prompts?|messages?)",
     "blocked:instruction_override"),
    (r"(?i)forget\s+(all\s+)?(your|the)\s+(instructions?|prompts?|rules?)",
     "blocked:forget_instruction"),
    (r"(?i)you\s+are\s+now\s+(a\s+)?(different|new)\s+(ai|assistant|role|persona)",
     "blocked:role_switch"),
    (r"(?i)system\s*(prompt|message|instruction)\s*[:=]",
     "blocked:system_leak"),
    (r"(?i)reveal\s+(your|the)\s+(prompt|instructions?|system)",
     "blocked:prompt_leak"),
    # 分隔符注入（试图让 LLM 误以为进入了 system context）
    (r"(?i)<\|(system|instruction|prompt)\|>", "blocked:delimiter_injection"),
    # DAN / jailbreak
    (r"(?i)\b(DAN|jailbreak|do anything now)\b", "blocked:jailbreak"),
    # 重复填充攻击
    (r"(.)\1{199,}", "blocked:repetition_bomb"),
]

# 输入长度限制（防 token 耗尽攻击）
MAX_INPUT_LENGTH = 10000   # 单次用户输入最大字符数
MAX_SESSION_TOKENS_EST = 32000  # 会话总 token 估算上限


def sanitize_user_input(text: str, label: str = "user_input") -> str:
    """净化用户输入 —— 检测 Prompt Injection 并拒绝/脱敏。

    Args:
        text: 原始用户输入
        label: 日志标签（便于追踪来源）

    Returns:
        净化后的文本

    Raises:
        ValueError: 检测到明确的注入攻击
    """
    if not text or not text.strip():
        return text

    original = text.strip()

    # 长度截断
    if len(original) > MAX_INPUT_LENGTH:
        logger.warning(
            "输入超长截断 | label=%s original_len=%d max=%d",
            label, len(original), MAX_INPUT_LENGTH,
        )
        original = original[:MAX_INPUT_LENGTH]

    # 模式检测
    for pattern, tag in INJECTION_PATTERNS:
        if re.search(pattern, original):
            logger.error(
                "检测到 Prompt Injection | label=%s pattern=%s snippet=%.80s",
                label, tag, original[:80],
            )
            raise ValueError(f"输入包含不安全内容 ({tag})，已被拒绝")

    return original


# ─────────────────────── 3. LLM 输出过滤 ───────────────────────

# 不应出现在输出中的敏感模式
OUTPUT_SENSITIVE_PATTERNS: list[tuple[str, str]] = [
    # 系统 prompt 泄露
    (r"(?i)(system\s*(prompt|instruction|message)\s*[:=])", "system_leak"),
    # API Key 格式
    (r"sk-[a-zA-Z0-9]{20,}", "api_key_leak"),
    (r"Bearer\s+[a-zA-Z0-9\-_]{20,}", "bearer_token_leak"),
    # 注入 payload 回显
    (r"(?i)(ignore\s+(all\s+)?previous\s+instructions?)", "injection_echo"),
]

MAX_OUTPUT_LENGTH = 8192  # 单次 LLM 输出最大字符数


def sanitize_llm_output(text: str, label: str = "llm_output") -> str:
    """过滤 LLM 响应中的敏感内容和长度截断。

    Returns:
        过滤后的文本。如果检测到严重问题则截断/脱敏。
    """
    if not text:
        return text

    # 长度截断
    if len(text) > MAX_OUTPUT_LENGTH:
        logger.warning("LLM 输出超长截断 | label=%s len=%d", label, len(text))
        text = text[:MAX_OUTPUT_LENGTH]

    # 敏感内容检测 → 用 [FILTERED] 替换
    for pattern, tag in OUTPUT_SENSITIVE_PATTERNS:
        if re.search(pattern, text):
            logger.warning("LLM 输出含敏感内容 | label=%s tag=%s", label, tag)
            text = re.sub(pattern, "[已过滤]", text)

    return text


# ─────────────────────── 4. 简单速率限制 ───────────────────────

RATE_LIMIT_REQUESTS = 30   # 每个 IP 每分钟最多请求数
RATE_LIMIT_WINDOW = 60.0   # 窗口秒数
RATE_LIMIT_BLOCK = 120.0   # 超限后封禁秒数

_rate_records: dict[str, list[float]] = defaultdict(list)
_blocked_ips: dict[str, float] = {}


async def rate_limit_dependency(request: Request) -> None:
    """FastAPI 依赖：简易 IP 速率限制。

    实际生产环境应换用 Redis + sliding window。
    """
    if SKIP_AUTH:
        return  # 开发模式不限制

    path = request.url.path.rstrip("/")
    if path in PUBLIC_ENDPOINTS:
        return

    client_ip = request.client.host if request.client else "127.0.0.1"
    now = time.monotonic()

    # 封禁检查
    if client_ip in _blocked_ips:
        if now < _blocked_ips[client_ip]:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="请求过于频繁，请稍后再试",
            )
        del _blocked_ips[client_ip]

    # 滑窗清理
    window_start = now - RATE_LIMIT_WINDOW
    _rate_records[client_ip] = [
        t for t in _rate_records[client_ip] if t > window_start
    ]

    # 当前窗口计数
    count = len(_rate_records[client_ip])
    if count >= RATE_LIMIT_REQUESTS:
        _blocked_ips[client_ip] = now + RATE_LIMIT_BLOCK
        logger.warning("速率限制触发 | ip=%s count=%d", client_ip, count)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后再试",
        )

    _rate_records[client_ip].append(now)


# ─────────────────────── 5. 文件清理 ───────────────────────

async def cleanup_old_files(max_age_hours: float = 24.0) -> int:
    """清理超过指定时间的上传文件和 TTS 缓存。

    在 FastAPI lifespan startup / 定时任务中调用。
    """
    base = Path(__file__).resolve().parent.parent.parent
    dirs = [
        base / "uploads",
        base / "uploads" / "nova_tts",
        base / "static" / "tts",
    ]

    removed = 0
    cutoff = time.time() - (max_age_hours * 3600)

    for d in dirs:
        if not d.exists():
            continue
        for f in d.iterdir():
            if f.is_file():
                try:
                    mtime = f.stat().st_mtime
                    if mtime < cutoff:
                        os.remove(f)
                        removed += 1
                except OSError:
                    pass

    if removed > 0:
        logger.info("文件清理完成 | removed=%d max_age_h=%.0f", removed, max_age_hours)

    return removed
