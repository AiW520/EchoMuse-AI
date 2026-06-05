"""语音合成 TTS API。

提供统一的语音合成接口，支持多种场景的文字转语音功能。
"""
from __future__ import annotations

import datetime
import asyncio
import time
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.security import api_key_dependency, rate_limit_dependency
from app.core.logging import get_logger
from app.models.schemas import Envelope
from app.services.tts import synthesize, list_voices, _clean_for_tts

logger = get_logger(__name__)

router = APIRouter(
    prefix="/tts",
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
    tags=["tts"],
)

# 音频文件存储目录
AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "tts"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class TTSRequest(BaseModel):
    """语音合成请求参数。"""
    text: str
    voice: str = "gentle"
    rate: float = 0.8
    pitch: float = 1.0
    context: str = "general"


class TTSResponse(BaseModel):
    """语音合成响应。"""
    url: str
    text: str
    duration: int


def _audio_suffix(audio_data: bytes) -> str:
    if audio_data.startswith(b"RIFF"):
        return ".wav"
    return ".mp3"


@router.post("", response_model=Envelope)
async def synthesize_tts(req: TTSRequest):
    """
    合成语音 —— 直接返回 base64 音频数据，跳过文件 I/O。
    """
    t0 = time.monotonic()

    clean_text = _clean_for_tts(req.text)
    if not clean_text:
        return Envelope(ok=False, error="无效的文本内容", data=None)

    logger.info(f"TTS 请求 | context={req.context} voice={req.voice} len={len(clean_text)}")

    audio_data = await synthesize(clean_text, req.voice, req.rate, req.pitch)

    if not audio_data:
        logger.warning("TTS 合成失败，返回空音频")
        return Envelope(ok=False, error="语音合成失败", data=None)

    # 返回 base64 音频数据，跳过文件 I/O
    import base64
    audio_base64 = base64.b64encode(audio_data).decode('ascii')
    suffix = _audio_suffix(audio_data)
    mime = "audio/wav" if suffix == ".wav" else "audio/mpeg"

    elapsed = int((time.monotonic() - t0) * 1000)
    logger.info(f"TTS 完成 | size={len(audio_data)} bytes elapsed={elapsed}ms")

    # 异步保存到文件（用于缓存复用，不阻塞响应）
    asyncio.create_task(_save_tts_cache(audio_data, suffix))

    return Envelope(data={
        "audio_base64": audio_base64,
        "mime_type": mime,
        "text": req.text,
        "duration": len(audio_data) // 1200,
    }, elapsed_ms=elapsed)


@router.get("/voices", response_model=Envelope)
async def get_voices():
    """获取可用音色列表。"""
    voices = list_voices()
    return Envelope(data={"voices": voices})


@router.post("/speak", response_model=Envelope)
async def speak_text(req: TTSRequest):
    """直接播报 —— 返回 base64 音频，无文件 I/O。"""
    t0 = time.monotonic()
    clean_text = _clean_for_tts(req.text)
    if not clean_text:
        return Envelope(ok=False, error="无效的文本内容", data=None)

    logger.info(f"Speak 请求 | context={req.context} len={len(clean_text)}")

    audio_data = await synthesize(clean_text, req.voice, req.rate, req.pitch)
    if not audio_data:
        return Envelope(ok=False, error="语音合成失败", data=None)

    import base64
    audio_base64 = base64.b64encode(audio_data).decode('ascii')
    suffix = _audio_suffix(audio_data)
    mime = "audio/wav" if suffix == ".wav" else "audio/mpeg"
    elapsed = int((time.monotonic() - t0) * 1000)

    asyncio.create_task(_save_tts_cache(audio_data, suffix))

    return Envelope(data={
        "audio_base64": audio_base64,
        "mime_type": mime,
        "text": req.text,
    }, elapsed_ms=elapsed)


async def _save_tts_cache(audio_data: bytes, suffix: str) -> None:
    """异步保存 TTS 缓存文件（不阻塞响应）。"""
    try:
        file_id = f"tts_{uuid.uuid4().hex[:12]}_{int(time.time())}"
        file_path = AUDIO_DIR / f"{file_id}{suffix}"
        await asyncio.to_thread(file_path.write_bytes, audio_data)
    except Exception:
        pass
