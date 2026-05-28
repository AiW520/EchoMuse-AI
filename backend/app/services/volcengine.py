"""火山引擎语音服务 — 批量 ASR + 流式 ASR relay。

批量 ASR：匹配 oleap-fastify-demo 的 BigModel ASR 调用模式（提交 → 轮询 → 结果）。
流式 ASR：WebSocket relay 接收前端音频流，对接火山引擎实时语音识别。
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ── 常量 ──
SUBMIT_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"
STREAM_WS_URL = "wss://openspeech.bytedance.com/api/v3/asr/stream"
STATUS_SUCCESS = 20000000
STATUS_PENDING = {20000001, 20000002}
POLL_INTERVAL = 1.5  # 秒
TIMEOUT = 90  # 秒


# ── 工具函数 ──

def _generate_token(app_id: str, access_key: str, secret_key: str = "", ttl: int = 86400) -> str:
    """生成火山引擎实时 ASR WebSocket 认证 token。

    火山引擎使用 HMAC-SHA256 签名生成 token:
      token = base64({"appid", "timestamp", "nonce", "signature"})
    """
    ts = int(time.time())
    nonce = uuid.uuid4().hex
    sign_str = f"app_id={app_id}&nonce={nonce}&timestamp={ts}&ttl={ttl}"
    sig = hmac.new(
        access_key.encode("utf-8"), sign_str.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    payload = {
        "app_id": app_id,
        "nonce": nonce,
        "timestamp": ts,
        "ttl": ttl,
        "signature": sig,
    }
    if secret_key:
        payload["secret_key"] = secret_key
    import base64
    return base64.b64encode(json.dumps(payload).encode()).decode()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ═══════════════════════════════════════════════════════════════
#  批量 ASR（BigModel）— 匹配 oleap-fastify-demo 的调用模式
# ═══════════════════════════════════════════════════════════════

async def _request_json(
    client: httpx.AsyncClient,
    url: str,
    headers: dict,
    body: Optional[dict] = None,
) -> tuple[dict, dict]:
    """发送 JSON 请求并解析响应。"""
    method = "POST" if body else "GET"
    req_kwargs = {"headers": headers}
    if body:
        req_kwargs["json"] = body
    resp = await client.request(method, url, **req_kwargs)
    meta = {
        "status_code": int(resp.headers.get("x-api-status-code", "0")),
        "message": resp.headers.get("x-api-message", ""),
        "log_id": resp.headers.get("x-tt-logid", ""),
    }
    raw = {}
    try:
        raw = resp.json() if resp.text.strip() else {}
    except Exception:
        raw = {"_raw": resp.text[:500]}
    if not resp.is_success:
        raise RuntimeError(
            f"火山引擎 HTTP {resp.status_code}: {meta.get('message', resp.text[:200])}"
        )
    return raw, meta


async def _submit_task(
    client: httpx.AsyncClient,
    audio_url: str,
    audio_format: str,
    headers: dict,
    uid: str = "echomuse",
    language: str = "",
) -> str:
    """提交转写任务，返回 task_id。"""
    payload = {
        "user": {"uid": uid},
        "audio": {"url": audio_url, "format": audio_format},
        "request": {
            "model_name": "bigmodel",
            "show_utterances": True,
        },
    }
    if language:
        payload["request"]["language"] = language
    headers = {**headers, "X-Api-Sequence": "-1"}
    raw, meta = await _request_json(client, SUBMIT_URL, headers, payload)
    if meta["status_code"] != STATUS_SUCCESS:
        raise RuntimeError(f"提交失败: {meta['message']} (log={meta['log_id']})")
    # task_id 可能在多处
    task_id = raw.get("result", {}).get("task_id") or raw.get("task_id") or ""
    if not task_id:
        raise RuntimeError(f"未返回 task_id: {json.dumps(raw, ensure_ascii=False)[:300]}")
    logger.info("火山引擎 批量ASR 已提交 | task=%s", task_id)
    return task_id


async def _poll_result(
    client: httpx.AsyncClient,
    task_id: str,
    headers: dict,
) -> dict:
    """轮询转写结果直到完成或超时。"""
    started = time.monotonic()
    while True:
        raw, meta = await _request_json(client, QUERY_URL, headers, {"task_id": task_id})

        if meta["status_code"] == STATUS_SUCCESS:
            return _normalize_result(raw, task_id)

        if meta["status_code"] == 20000003:
            raise RuntimeError("火山引擎提示音频静音，请重试")

        if meta["status_code"] not in STATUS_PENDING:
            raise RuntimeError(
                f"查询失败: {meta['message']} (status={meta['status_code']})"
            )

        if time.monotonic() - started > TIMEOUT:
            raise TimeoutError(f"转写超时 ({TIMEOUT}s)")

        await asyncio.sleep(POLL_INTERVAL)


def _normalize_result(raw: dict, task_id: str) -> dict:
    """将火山引擎返回的数据标准化为统一格式。"""
    result = raw.get("result", raw)

    # 提取文本
    text = result.get("text", "")
    utterances = result.get("utterances", [])
    if utterances and not text:
        text = "".join(u.get("text", "") for u in utterances)

    return {
        "text": text,
        "source": "volcengine_batch",
        "task_id": task_id,
        "language": result.get("language", ""),
        "utterances": [
            {
                "text": u.get("text", ""),
                "start_ms": u.get("start_time", 0),
                "end_ms": u.get("end_time", 0),
            }
            for u in utterances
        ],
    }


async def transcribe_by_url(
    audio_url: str,
    audio_format: str = "wav",
    language: str = "",
) -> dict:
    """通过音频 URL 调用火山引擎批量 ASR。

    需要配置 VOLCENGINE_API_KEY 和 VOLCENGINE_RESOURCE_ID。
    """
    api_key = getattr(settings, "VOLCENGINE_API_KEY", "") or getattr(settings, "DOUBAO_API_KEY", "")
    resource_id = getattr(settings, "VOLCENGINE_RESOURCE_ID", "volc.seedasr.auc")

    if not api_key:
        raise RuntimeError("VOLCENGINE_API_KEY 未配置，请在 .env 中设置火山引擎 API Key")

    headers = {
        "Content-Type": "application/json",
        "X-Api-Key": api_key,
        "X-Api-Resource-Id": resource_id,
        "X-Api-Request-Id": uuid.uuid4().hex,
    }

    async with httpx.AsyncClient(timeout=120) as client:
        task_id = await _submit_task(client, audio_url, audio_format, headers)
        return await _poll_result(client, task_id, headers)


# ═══════════════════════════════════════════════════════════════
#  流式 ASR — WebSocket Relay
#  前端通过 WebSocket 发送音频分片，后端处理并返回结果
# ═══════════════════════════════════════════════════════════════

async def streaming_asr_relay(
    audio_chunks: AsyncGenerator[bytes, None],
    sample_rate: int = 16000,
    language: str = "zh-CN",
) -> AsyncGenerator[dict, None]:
    """流式 ASR relay：接收音频流分片，返回识别结果。

    当前实现采用“累积后批量识别”策略：
    1. 收集完整音频 → 保存为临时文件
    2. 调用批量 ASR → 流式返回部分/最终结果
    3. 若火山引擎不可用，回退到 Groq Whisper

    未来可升级为火山引擎实时 WebSocket 直连。
    """
    import tempfile
    import os
    from pathlib import Path

    # 收集所有音频分片
    buffer = bytearray()
    async for chunk in audio_chunks:
        buffer.extend(chunk)
        # 每 2 秒发一次状态心跳
        yield {
            "type": "status",
            "message": "正在听..." if len(buffer) < 48000 else "处理中...",
            "bytes_collected": len(buffer),
        }

    if not buffer:
        yield {"type": "error", "message": "未收到音频数据"}
        return

    # 保存为临时文件
    tmp = tempfile.NamedTemporaryFile(suffix=".pcm", delete=False)
    try:
        tmp.write(bytes(buffer))
        tmp.close()

        # 尝试转换为 WAV（简单添加 WAV header）以便 ASR 处理
        wav_path = _pcm_to_wav(tmp.name, sample_rate)
        try:
            # 先尝试火山引擎批量 ASR
            result = await transcribe_by_url(
                audio_url=f"file://{wav_path}",
                audio_format="wav",
                language=language,
            )
            yield {"type": "result", **result}
        except RuntimeError as e:
            logger.warning("火山引擎 ASR 不可用，回退到 Groq Whisper: %s", e)
            # 回退到现有 Whisper
            from app.services.transcribe import transcribe as groq_transcribe
            try:
                r = await groq_transcribe(wav_path, file_size=os.path.getsize(wav_path))
                yield {"type": "result", "text": r.get("text", ""), "source": "groq_whisper_fallback"}
            except Exception as e2:
                yield {"type": "error", "message": f"ASR 失败: {e2}"}
    finally:
        # 清理临时文件
        try:
            os.unlink(tmp.name)
        except Exception:
            pass
        try:
            os.unlink(tmp.name + ".wav")
        except Exception:
            pass


def _pcm_to_wav(pcm_path: str, sample_rate: int = 16000) -> str:
    """将 PCM 裸数据转换为 WAV 文件。"""
    import struct
    wav_path = pcm_path + ".wav"
    with open(pcm_path, "rb") as f:
        pcm_data = f.read()
    data_size = len(pcm_data)
    with open(wav_path, "wb") as f:
        # RIFF header
        f.write(b"RIFF")
        f.write(struct.pack("<I", data_size + 36))
        f.write(b"WAVE")
        # fmt chunk
        f.write(b"fmt ")
        f.write(struct.pack("<I", 16))  # chunk size
        f.write(struct.pack("<H", 1))   # PCM
        f.write(struct.pack("<H", 1))   # mono
        f.write(struct.pack("<I", sample_rate))
        f.write(struct.pack("<I", sample_rate * 2))  # byte rate
        f.write(struct.pack("<H", 2))   # block align
        f.write(struct.pack("<H", 16))  # bits per sample
        # data chunk
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(pcm_data)
    return wav_path


# ── 便捷检查 ──

def is_volcengine_available() -> bool:
    """检查火山引擎批量 ASR 是否已配置。"""
    return bool(
        getattr(settings, "VOLCENGINE_API_KEY", "")
        or getattr(settings, "DOUBAO_API_KEY", "")
    )


def get_volc_stream_credentials() -> dict:
    """获取火山引擎流式 ASR 凭证。"""
    return {
        "app_id": getattr(settings, "VOLC_APP_ID", ""),
        "app_key": getattr(settings, "VOLC_APP_KEY", ""),
        "asr_cluster": getattr(settings, "VOLC_ASR_CLUSTER", "volcengine_streaming_common"),
    }