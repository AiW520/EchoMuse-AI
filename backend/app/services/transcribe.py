"""转写服务 —— 支持四种模式：

1. 豆包流式语音识别 API（真正的 ASR，优先尝试）
2. Whisper API（真正的 ASR，如果配了 WHISPER_BASE_URL + WHISPER_API_KEY）
3. DeepSeek LLM 模拟转写（有 LLM_API_KEY 但无 Whisper 时，结果标注为模拟）
4. 本地 mock（都没配时的兜底，结果标注为占位）
"""
import mimetypes
import subprocess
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

# 尝试导入 ffmpeg
FFMPEG_PATH = None
try:
    import imageio_ffmpeg
    FFMPEG_PATH = str(imageio_ffmpeg.get_ffmpeg_exe())
    logger.info("FFmpeg 已找到: %s", FFMPEG_PATH)
except ImportError:
    logger.warning("imageio-ffmpeg 未安装，WebM 等格式可能无法处理")


def convert_audio_to_wav(input_path: str, output_path: str) -> bool:
    """使用 ffmpeg 将音频转换为 16kHz 16-bit 单声道 WAV。"""
    if not FFMPEG_PATH:
        logger.error("FFmpeg 不可用")
        return False
    
    try:
        # 使用 ffmpeg 直接转换，不需要 ffprobe
        cmd = [
            FFMPEG_PATH,
            '-i', input_path,
            '-f', 'wav',
            '-ar', '16000',
            '-ac', '1',
            '-sample_fmt', 's16',
            '-y',  # 覆盖输出文件
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            logger.error("FFmpeg 转换失败: %s", result.stderr)
            return False
        
        logger.info("FFmpeg 转换成功: %s -> %s", input_path, output_path)
        return True
        
    except Exception as e:
        logger.error("音频转换异常: %s", e)
        return False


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

    # 转换非标准音频格式为 WAV (仅针对豆包 ASR)
    audio_path = file_path
    converted_file = None
    file_ext = Path(file_path).suffix.lower()
    
    # 需要转换的格式（豆包 ASR 需要 PCM/WAV）
    if file_ext in ['.webm', '.ogg', '.mp3', '.m4a', '.aac', '.flac', '.wma']:
        if FFMPEG_PATH:
            logger.info("检测到非标准音频格式 %s，正在转换为 WAV", file_ext)
            converted_file = file_path + '.converted.wav'
            success = convert_audio_to_wav(file_path, converted_file)
            if success:
                audio_path = converted_file
                logger.info("音频转换完成: %s -> %s", file_path, audio_path)
            else:
                logger.error("音频格式转换失败，继续使用原始文件（可能导致识别失败）")
        else:
            logger.warning("FFmpeg 不可用，跳过转换（可能影响识别效果）")

    try:
        # 构建配置
        # 注意：transcribe_file 内部会剥离 WAV 头并发送原始 PCM，
        # 所以 format 必须始终为 "pcm"，否则服务端会尝试按 WAV 格式解析导致失败。
        config = FullClientRequest(
            audio=AudioConfig(
                format="pcm",
                rate=16000,
                bits=16,
                channel=1,
            )
        )

        # 调用豆包 ASR
        result = await transcribe_file(audio_path, config=config)

        now = int(time.time() * 1000)
        segments = []

        if result.utterances:
            for utter in result.utterances:
                # 支持字典和对象两种格式
                if isinstance(utter, dict):
                    start = (utter.get('start_time') or utter.get('start') or 0)
                    end = (utter.get('end_time') or utter.get('end') or 0)
                    text = (utter.get('text') or '').strip()
                else:
                    start = (getattr(utter, 'start_time', None) or getattr(utter, 'start', None) or 0)
                    end = (getattr(utter, 'end_time', None) or getattr(utter, 'end', None) or 0)
                    text = (getattr(utter, 'text', '') or '').strip()
                
                if text:
                    segments.append({
                        'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                        'start': start / 1000.0,
                        'end': end / 1000.0,
                        'text': text,
                        'confidence': 0.95,
                    })
        
        # 获取最终文本（支持字典和对象格式）
        final_text = ''
        if hasattr(result, 'text'):
            final_text = result.text.strip()
        elif isinstance(result, dict):
            final_text = (result.get('text') or '').strip()
        
        # 如果没有从 utterances 获取到内容，使用最终文本
        if not segments and final_text:
            segments.append({
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': 0.0,
                'end': max(1.0, len(final_text) * 0.15),
                'text': final_text,
                'confidence': 0.95,
            })

        result_dict = {
            'segments': segments,
            'text': final_text,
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
    if not settings.WHISPER_API_KEY or not settings.WHISPER_BASE_URL:
        logger.debug("Whisper 未配置，跳过")
        return None

    logger.info("Whisper 转写 | file=%s size=%d", Path(file_path).name, file_size)

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            with open(file_path, 'rb') as f:
                files = {'file': (Path(file_path).name, f, _guess_mime(file_path))}
                data = {
                    'model': settings.WHISPER_MODEL,
                    'response_format': 'verbose_json',
                    'timestamp_granularities[]': 'word',
                }
                headers = {}
                if settings.WHISPER_API_KEY:
                    headers['Authorization'] = f'Bearer {settings.WHISPER_API_KEY}'

                resp = await client.post(
                    f'{settings.WHISPER_BASE_URL.rstrip("/")}/v1/audio/transcriptions',
                    files=files,
                    data=data,
                    headers=headers,
                )
                resp.raise_for_status()
                result = resp.json()

            now = int(time.time() * 1000)
            segments = []
            if 'segments' in result:
                for seg in result['segments']:
                    segments.append({
                        'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                        'start': seg.get('start', 0),
                        'end': seg.get('end', 0),
                        'text': seg['text'].strip(),
                        'confidence': seg.get('confidence', 0.95),
                    })
            else:
                text = result.get('text', '').strip()
                if text:
                    segments.append({
                        'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                        'start': 0.0,
                        'end': 0.0,
                        'text': text,
                        'confidence': 0.95,
                    })

            logger.info("Whisper 转写成功 | segments=%d chars=%d", len(segments), len(result.get('text', '')))
            return {
                'segments': segments,
                'text': result.get('text', '').strip(),
                'source': 'whisper',
                'model': settings.WHISPER_MODEL,
                'file_size': file_size,
            }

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
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            text = data['choices'][0]['message']['content'].strip()

            now = int(time.time() * 1000)
            segments = [{
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': 0.0,
                'end': duration_est * 1.0,
                'text': text,
                'confidence': 0.0,
            }]

            logger.info("LLM 模拟转写成功 | chars=%d", len(text))
            return {
                'segments': segments,
                'text': text,
                'source': 'llm_simulated',
                'model': settings.LLM_MODEL,
                'file_size': file_size,
            }

    except Exception:
        logger.exception("LLM 模拟转写失败")
        return None


# ─────────────────────── Mock 兜底 ───────────────────────

_MOCK_LINES = [
    '（语音识别服务暂不可用，请检查豆包 ASR 配置）',
]


def mock_transcribe(file_path: str, file_size: int = 0) -> dict:
    """兜底转写 —— 仅返回提示文本，标注 source='mock'。"""
    now = int(time.time() * 1000)
    text = _MOCK_LINES[0]
    segments = [{
        'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
        'start': 0.0,
        'end': 1.0,
        'text': text,
        'confidence': 0.0,
    }]
    logger.info("Mock 占位 | file=%s", Path(file_path).name)
    return {
        'segments': segments,
        'text': text,
        'source': 'mock',
        'model': 'mock',
        'file_size': file_size,
    }


# ─────────────────────── 统一入口 ───────────────────────

async def transcribe(file_path: str, file_size: int = 0) -> dict:
    """按优先级尝试：豆包 ASR → Whisper → Mock（兜底）

    返回值始终包含 `source` 字段：
      - 'doubao_asr'    豆包流式语音识别
      - 'whisper'       Whisper ASR 识别
      - 'mock'          本地占位数据（⚠️ 语音识别不可用，无法反映真实语音内容）

    Raises:
        ValueError: 文件格式不支持或文件过大
    """
    # 文件校验
    _validate_audio(file_path, file_size)

    logger.info("转写请求 | file=%s size=%d", Path(file_path).name, file_size)

    # 1. 豆包 ASR（优先尝试 —— 真正的语音识别）
    result = await doubao_asr_transcribe(file_path, file_size)
    if result:
        logger.info("转写方案: 豆包 ASR")
        return result

    # 2. Whisper ASR
    result = await whisper_transcribe(file_path, file_size)
    if result:
        logger.info("转写方案: Whisper")
        return result

    # 3. 兜底：Mock 占位（语音识别不可用时的提示）
    logger.warning("转写方案: Mock 占位（语音识别服务不可用）")
    return mock_transcribe(file_path, file_size)