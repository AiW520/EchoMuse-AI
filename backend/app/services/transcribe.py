"""转写服务 —— 支持四种模式：

1. 豆包流式语音识别 API（真正的 ASR，优先尝试）
2. Whisper API（真正的 ASR，如果配了 WHISPER_BASE_URL + WHISPER_API_KEY）
3. DeepSeek LLM 模拟转写（有 LLM_API_KEY 但无 Whisper 时，结果标注为模拟）
4. 本地 mock（都没配时的兜底，结果标注为占位）
"""
import hashlib
import mimetypes
import os
import time
import uuid
from pathlib import Path
from typing import Optional, Dict, Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.services.doubao_asr_client import (
    transcribe_file,
    FullClientRequest,
    AudioConfig,
)

logger = get_logger(__name__)

# ─────────────────────── 常量 ───────────────────────

# 允许的音频文件扩展名
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".ogg", ".opus", ".m4a", ".flac", ".aac", ".wma", ".webm"}

# 最大文件大小（20MB）
MAX_FILE_SIZE = 20 * 1024 * 1024

# MIME 类型映射
EXT_TO_MIME = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".wma": "audio/x-ms-wma",
    ".webm": "audio/webm",
}


def _guess_mime(file_path: str) -> str:
    """根据扩展名推断 MIME，回退到 mimetypes 库，最终回退 audio/wav。"""
    ext = Path(file_path).suffix.lower()
    if ext in EXT_TO_MIME:
        return EXT_TO_MIME[ext]
    guess, _ = mimetypes.guess_type(file_path)
    return guess or "audio/wav"


def _validate_audio(file_path: str, file_size: int) -> None:
    """校验音频：文件扩展名 + 大小限制。"""
    ext = Path(file_path).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"不支持的音频格式「{ext}」。支持的格式：{' '.join(sorted(ALLOWED_EXTENSIONS))}"
        )
    if file_size > MAX_FILE_SIZE:
        raise ValueError(
            f"文件过大（{file_size / 1024 / 1024:.1f}MB），上限 20MB"
        )


# ─────────────────────── 豆包 ASR API ───────────────────────

async def doubao_asr_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    """调用豆包流式语音识别 API（优先尝试）。"""
    if not settings.DOUBAO_ASR_API_KEY:
        logger.debug("豆包 ASR 未配置，跳过")
        return None

    logger.info("调用豆包 ASR | file=%s size=%d", Path(file_path).name, file_size)

    try:
        # 检测 WAV 文件以获取正确的采样率等信息
        import wave
        sample_rate = 16000
        bits_per_sample = 16
        channels = 1

        is_wav = file_path.lower().endswith(".wav")
        if is_wav:
            try:
                with wave.open(file_path, "rb") as wav_file:
                    sample_rate = wav_file.getframerate()
                    bits_per_sample = wav_file.getsampwidth() * 8
                    channels = wav_file.getnchannels()
            except Exception as e:
                logger.warning(f"读取 WAV 头失败，使用默认值: {e}")

        # 构建配置
        config = FullClientRequest(
            audio=AudioConfig(
                format="wav" if is_wav else "pcm",
                rate=sample_rate,
                bits=bits_per_sample,
                channel=channels,
            )
        )

        # 调用豆包 ASR
        result = await transcribe_file(
            file_path,
            config=config,
            sample_rate=sample_rate,
            bits_per_sample=bits_per_sample,
            channels=channels,
        )

        now = int(time.time() * 1000)
        segments = []

        if result.utterances:
            for utter in result.utterances:
                segments.append({
                    'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                    'start': (utter.start_time or 0) / 1000.0,
                    'end': (utter.end_time or 0) / 1000.0,
                    'text': utter.text.strip(),
                    'confidence': 0.95,
                })
        else:
            text = result.text.strip()
            if text:
                segments.append({
                    'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                    'start': 0.0,
                    'end': max(1.0, len(text) * 0.15),
                    'text': text,
                    'confidence': 0.95,
                })

        result_dict = {
            'segments': segments,
            'text': result.text.strip(),
            'source': 'doubao_asr',
            'model': 'doubao_asr_2.0',
            'file_size': file_size,
        }

        logger.info(
            "豆包 ASR 转写成功 | segments=%d chars=%d",
            len(segments),
            len(result.text),
        )
        return result_dict

    except Exception as e:
        logger.error(f"豆包 ASR 转写失败: {e}", exc_info=True)
        return None


# ─────────────────────── Whisper API ───────────────────────

async def whisper_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    """调用 OpenAI 兼容的 Whisper 端点做真正的语音识别。"""
    if not settings.WHISPER_BASE_URL or not settings.WHISPER_API_KEY:
        logger.debug("Whisper 未配置，跳过")
        return None

    url = f'{settings.WHISPER_BASE_URL.rstrip("/")}/v1/audio/transcriptions'
    headers = {'Authorization': f'Bearer {settings.WHISPER_API_KEY}'}
    mime = _guess_mime(file_path)
    filename = Path(file_path).name

    logger.info("调用 Whisper ASR | file=%s size=%d mime=%s model=%s", filename, file_size, mime, settings.WHISPER_MODEL)

    try:
        async with httpx.AsyncClient(timeout=120.0) as cli:
            with open(file_path, 'rb') as f:
                files = {'file': (filename, f, mime)}
                data = {
                    'model': settings.WHISPER_MODEL,
                    'language': 'zh',
                    'response_format': 'verbose_json',
                }
                r = await cli.post(url, headers=headers, files=files, data=data)
                r.raise_for_status()
                body = r.json()

        text = body.get('text', '')
        segments_raw = body.get('segments', [])
        now = int(time.time() * 1000)

        if segments_raw:
            segments = [{
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': s.get('start', 0),
                'end': s.get('end', 0),
                'text': s.get('text', '').strip(),
                'confidence': round(s.get('confidence', 0.85) or 0.85, 4),
            } for s in segments_raw if s.get('text', '').strip()]
        else:
            segments = [{
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': 0.0,
                'end': max(1.0, len(text) * 0.15),
                'text': text.strip(),
                'confidence': 0.85,
            }] if text.strip() else []

        result = {
            'segments': segments,
            'text': text.strip(),
            'source': 'whisper',
            'model': settings.WHISPER_MODEL,
            'file_size': file_size,
        }
        logger.info(
            "Whisper 转写成功 | segments=%d chars=%d",
            len(segments),
            len(text),
        )
        return result

    except httpx.HTTPStatusError as e:
        logger.error("Whisper API HTTP 错误 | status=%d body=%s", e.response.status_code, e.response.text[:500])
        return None
    except Exception:
        logger.exception("Whisper 转写失败")
        return None


# ─────────────────────── DeepSeek LLM 模拟 ───────────────────────

async def llm_simulated_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    """用 DeepSeek 生成模拟转写文本（基于文件信息推断内容）。

    ⚠️ 这不是真正的 ASR，结果会标注 source='llm_simulated'。
    仅在没有 Whisper API 时使用，且前端会显示警示标识。
    """
    if not settings.LLM_API_KEY:
        logger.debug("LLM 未配置，跳过模拟转写")
        return None

    duration_est = max(1, file_size // 32000)
    logger.info("LLM 模拟转写 | file=%s size=%d dur_est=%ds", Path(file_path).name, file_size, duration_est)

    url = f'{settings.LLM_BASE_URL.rstrip("/")}/v1/chat/completions'
    headers = {
        'Authorization': f'Bearer {settings.LLM_API_KEY}',
        'Content-Type': 'application/json',
    }
    payload = {
        'model': settings.LLM_MODEL,
        'messages': [
            {
                'role': 'system',
                'content': (
                    '你是一个语音转写模拟器。用户上传了一段约 '
                    f'{duration_est} 秒的录音。请生成一段合理的中文口语内容，'
                    '模拟一个创作者在讨论 AI 产品想法、技术方案或创意灵感。'
                    '直接输出转写文本，不要加引号或说明。1-3 句话即可。'
                ),
            },
            {'role': 'user', 'content': f'请生成约 {duration_est} 秒录音的模拟转写文本。'},
        ],
        'temperature': 0.9,
        'max_tokens': 200,
        'stream': False,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as cli:
            r = await cli.post(url, headers=headers, json=payload)
            r.raise_for_status()
            body = r.json()
            text = body['choices'][0]['message']['content'].strip()

        now = int(time.time() * 1000)
        result = {
            'segments': [{
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': 0.0,
                'end': float(duration_est),
                'text': text,
                'confidence': 0.88,
            }] if text else [],
            'text': text,
            'source': 'llm_simulated',
            'model': settings.LLM_MODEL,
            'file_size': file_size,
        }
        logger.info("LLM 模拟转写完成 | chars=%d", len(text))
        return result

    except httpx.HTTPStatusError as e:
        logger.error("LLM 模拟转写 HTTP 错误 | status=%d", e.response.status_code)
        return None
    except Exception:
        logger.exception("LLM 模拟转写失败")
        return None


# ─────────────────────── Mock 兜底 ───────────────────────

_MOCK_LINES = [
    '我有一个 AI 语音创作 APP 的想法，主打从一句话灵感到完整作品的全流程。',
    '核心是结合黄鹂智声做降噪和实时转写，再用大模型分析、扩展用户的想法。',
    '面向 AI 创作者、科技博主和大学生创新团队，覆盖通勤、户外、深夜灵感等场景。',
    '希望能一键生成技术博客、小红书文案、视频口播稿，再加上 AI 封面海报。',
    '产品要做出苹果级极简、深色科技、蓝紫渐变的高级未来感，而不是普通学生项目。',
    '商业模式上以创作者订阅和 API 用量为主，配合高校团队版授权。',
    '近期重点是流式转写和 AI 思维树，让灵感落地的速度成为最大杀手锏。',
]


def mock_transcribe(file_path: str, file_size: int = 0) -> dict:
    """本地占位转写 —— 确定性 mock 数据，结果标注 source='mock'。"""
    seed = (Path(file_path).stem or 'echo') + str(file_size)
    h = int(hashlib.md5(seed.encode()).hexdigest(), 16)
    take = 1 + (h % 2)
    start_idx = h % len(_MOCK_LINES)
    segments = []
    cursor = 0.0
    now = int(time.time() * 1000)
    for i in range(take):
        text = _MOCK_LINES[(start_idx + i) % len(_MOCK_LINES)]
        dur = 2.4 + (i * 0.6)
        segments.append({
            'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
            'start': round(cursor, 2),
            'end': round(cursor + dur, 2),
            'text': text,
            'confidence': 0.92 + (i % 3) * 0.02,
        })
        cursor += dur
    full = ''.join(s['text'] for s in segments)
    logger.info("Mock 转写 | file=%s segments=%d", Path(file_path).name, len(segments))
    return {
        'segments': segments,
        'text': full,
        'source': 'mock',
        'model': 'mock',
        'file_size': file_size,
    }


# ─────────────────────── 统一入口 ───────────────────────

async def transcribe(file_path: str, file_size: int = 0) -> dict:
    """按优先级尝试：豆包 ASR → Whisper → DeepSeek 模拟 → Mock

    返回值始终包含 `source` 字段：
      - 'doubao_asr'    豆包流式语音识别
      - 'whisper'       Whisper ASR 识别
      - 'llm_simulated' LLM 模拟（⚠️ 非真实语音识别）
      - 'mock'          本地占位数据（⚠️ 非真实语音识别）

    Raises:
        ValueError: 文件格式不支持或文件过大
    """
    # 文件校验
    _validate_audio(file_path, file_size)

    logger.info("转写请求 | file=%s size=%d", Path(file_path).name, file_size)

    # 1. 豆包 ASR（优先尝试）
    result = await doubao_asr_transcribe(file_path, file_size)
    if result:
        logger.info("转写方案: 豆包 ASR")
        return result

    # 2. Whisper ASR
    result = await whisper_transcribe(file_path, file_size)
    if result:
        logger.info("转写方案: Whisper")
        return result

    # 3. DeepSeek LLM 模拟
    result = await llm_simulated_transcribe(file_path, file_size)
    if result:
        logger.warning("转写方案: LLM 模拟（非真实 ASR）")
        return result

    # 4. 本地 mock
    logger.warning("转写方案: Mock 占位（非真实 ASR）")
    return mock_transcribe(file_path, file_size)