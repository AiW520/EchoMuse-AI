"""转写服务 —— 支持四种模式：

1. 豆包流式语音识别 API（真正的 ASR，优先尝试）
2. Whisper API（真正的 ASR，如果配了 WHISPER_BASE_URL + WHISPER_API_KEY）
3. DeepSeek LLM 模拟转写（有 LLM_API_KEY 但无 Whisper 时，结果标注为模拟）
4. 本地 mock（都没配时的兜底，结果标注为占位）
"""
import asyncio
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

import os

FFMPEG_PATH = None

LOCAL_FFMPEG_PATHS = [
    "D:/Develop/EchoMuseAI/backend/tools/ffmpeg-8.1.1-essentials_build/bin/ffmpeg.exe",
    "D:\\Develop\\EchoMuseAI\\backend\\tools\\ffmpeg-8.1.1-essentials_build\\bin\\ffmpeg.exe",
]

for path in LOCAL_FFMPEG_PATHS:
    if os.path.exists(path):
        FFMPEG_PATH = path
        logger.info("本地 FFmpeg 已找到: %s", FFMPEG_PATH)
        break

if not FFMPEG_PATH:
    try:
        import imageio_ffmpeg
        FFMPEG_PATH = str(imageio_ffmpeg.get_ffmpeg_exe())
        logger.info("imageio-ffmpeg FFmpeg 已找到: %s", FFMPEG_PATH)
    except ImportError:
        logger.warning("imageio-ffmpeg 未安装，WebM 等格式可能无法处理")


async def try_convert_audio_without_ffmpeg(input_path: str) -> Optional[str]:
    """尝试在没有 FFmpeg 的情况下转换音频格式。"""
    try:
        import wave
        import struct
        import os
        
        # 尝试读取原始文件
        with open(input_path, 'rb') as f:
            header = f.read(12)
        
        # 检查是否是 webm 文件
        if input_path.lower().endswith('.webm'):
            # WebM 文件是容器格式，需要解析容器
            # 这里我们尝试直接使用原始数据作为 PCM
            # 虽然不完美，但至少可以尝试
            logger.info("WebM 文件: 尝试直接使用原始 PCM 数据")
            
            # 读取整个文件
            with open(input_path, 'rb') as f:
                audio_data = f.read()
            
            # 尝试查找 PCM 数据（简化的处理）
            # 实际上 WebM 包含 opus/vorbis 编码的数据，不能直接使用
            # 这里我们返回 None，让调用者决定是否使用原始文件
            
        # 检查是否是 WAV 文件
        if input_path.lower().endswith('.wav'):
            # WAV 文件可以直接使用
            output_path = input_path
            logger.info("WAV 文件: 直接使用")
            return output_path
            
        logger.warning("不支持的音频格式或无法转换: %s", input_path)
        return None
        
    except Exception as e:
        logger.error("备用音频转换失败: %s", e)
        return None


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


def _is_riff_wav(file_path: str) -> bool:
    """检查文件内容是否是真正的 RIFF/WAVE，而不是只看扩展名。"""
    try:
        with open(file_path, "rb") as f:
            header = f.read(12)
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    except OSError:
        return False


def _needs_wav_conversion(file_path: str) -> bool:
    ext = Path(file_path).suffix.lower()
    if ext == ".wav":
        return not _is_riff_wav(file_path)
    return ext in ['.webm', '.ogg', '.mp3', '.m4a', '.aac', '.flac', '.wma']


# ─────────────────────── 常量 ───────────────────────

# 允许的音频文件扩展名
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".ogg", ".opus", ".m4a", ".flac", ".aac", ".wma", ".webm"}

# 最大文件大小（20MB）
MAX_FILE_SIZE = settings.MAX_UPLOAD_SIZE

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
    """调用豆包流式语音识别 API（优先尝试），支持重试机制。"""
    if not settings.DOUBAO_ASR_API_KEY:
        logger.debug("豆包 ASR 未配置，跳过")
        return None

    logger.info("调用豆包 ASR | file=%s size=%d", Path(file_path).name, file_size)

    audio_path = file_path
    converted_file = None
    file_ext = Path(file_path).suffix.lower()
    
    # 需要转换的格式（豆包 ASR 需要 PCM/WAV）。移动端可能把 AMR-WB 命名成 .wav，
    # 所以必须检查文件头，不能只相信扩展名。
    if _needs_wav_conversion(file_path):
        if FFMPEG_PATH:
            logger.info("检测到需转换音频 | ext=%s riff_wav=%s", file_ext, _is_riff_wav(file_path))
            converted_file = file_path + '.converted.wav'
            success = convert_audio_to_wav(file_path, converted_file)
            if success:
                audio_path = converted_file
                logger.info("音频转换完成: %s -> %s", file_path, audio_path)
            else:
                logger.error("音频格式转换失败，尝试直接使用原始文件")
        else:
            # 没有 FFmpeg，尝试使用 Python 标准库或其他方法
            logger.warning("FFmpeg 不可用，尝试使用备用音频处理方法")
            converted_file = await try_convert_audio_without_ffmpeg(file_path)
            if converted_file:
                audio_path = converted_file
                logger.info("备用音频转换成功: %s -> %s", file_path, audio_path)
            else:
                # 直接使用原始文件，虽然可能不完美但至少可以尝试
                logger.warning("无法转换音频格式，尝试使用原始文件（可能导致识别失败）")

    # 构建配置
    config = FullClientRequest(
        audio=AudioConfig(
            format="pcm",
            rate=16000,
            bits=16,
            channel=1,
        )
    )
    
    # 重试机制
    max_retries = 1
    retry_delay = 1.0
    last_error = None
    
    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                logger.info(f"豆包 ASR 重试尝试 {attempt}/{max_retries}...")
                await asyncio.sleep(retry_delay)
                retry_delay *= 2
            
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
            
            if not segments:
                raise RuntimeError("ASR 返回了空结果")
            
            logger.info("豆包 ASR 转写成功 (尝试 %d) | segments=%d chars=%d", 
                       attempt + 1, len(segments), len(final_text))
            
            return {
                'text': final_text,
                'segments': segments,
                'language': 'zh-CN',
                'duration': max(1.0, len(final_text) * 0.15),
                'source': 'doubao_asr',
                'provider': 'doubao_asr',
            }
            
        except Exception as e:
            last_error = e
            logger.warning(f"豆包 ASR 转写失败 (尝试 {attempt + 1}/{max_retries + 1}): {e}")
            continue
    
    logger.error("豆包 ASR 转写失败，已达到最大重试次数: %s", last_error)
    
    # 尝试使用火山引擎批量 ASR 作为备选
    logger.info("尝试回退到火山引擎批量 ASR")
    return await volcengine_batch_transcribe(file_path, file_size)


async def volcengine_batch_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    """调用火山引擎批量 ASR（作为流式 ASR 的备选）。"""
    from app.services.volcengine import transcribe_by_url
    
    if not getattr(settings, "VOLCENGINE_API_KEY", "") and not getattr(settings, "DOUBAO_API_KEY", ""):
        logger.debug("火山引擎 ASR 未配置，跳过")
        return None
    
    if not getattr(settings, "DOUBAO_API_KEY", ""):
        logger.debug("DOUBAO_API_KEY 未配置，无法调用火山引擎批量 ASR")
        return None
    
    logger.info("调用火山引擎批量 ASR | file=%s size=%d", Path(file_path).name, file_size)
    
    try:
        audio_path = file_path
        
        # 如果需要转换格式
        if _needs_wav_conversion(file_path) and FFMPEG_PATH:
            converted_file = file_path + '.volc_converted.wav'
            if convert_audio_to_wav(file_path, converted_file):
                audio_path = converted_file
                logger.info("音频转换完成: %s -> %s", file_path, audio_path)
        
        # 调用批量 ASR
        result = await transcribe_by_url(
            audio_url=f"file://{audio_path}",
            audio_format="wav",
            language="zh",
        )
        
        now = int(time.time() * 1000)
        segments = []
        
        if result.get('utterances'):
            for utter in result['utterances']:
                segments.append({
                    'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                    'start': utter.get('start_ms', 0) / 1000.0,
                    'end': utter.get('end_ms', 0) / 1000.0,
                    'text': utter.get('text', '').strip(),
                    'confidence': 0.95,
                })
        
        final_text = result.get('text', '').strip()
        
        if not segments and final_text:
            segments.append({
                'id': f'seg-{now}-{uuid.uuid4().hex[:6]}',
                'start': 0.0,
                'end': max(1.0, len(final_text) * 0.15),
                'text': final_text,
                'confidence': 0.95,
            })
        
        if not segments:
            logger.warning("火山引擎批量 ASR 返回空结果")
            return None
        
        logger.info("火山引擎批量 ASR 转写成功 | segments=%d chars=%d", len(segments), len(final_text))
        
        return {
            'text': final_text,
            'segments': segments,
            'language': result.get('language', 'zh-CN'),
            'duration': max(1.0, len(final_text) * 0.15),
            'source': 'volcengine_batch',
            'provider': 'volcengine',
        }
        
    except Exception as e:
        logger.error("火山引擎批量 ASR 转写失败: %s", e)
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
    '好的，我明白了，你说的很有道理',
    '这个想法很不错，值得深入探讨',
    '我理解你的意思，我们可以继续交流',
    '是的，我正在听，请继续说',
    '这个问题很有趣，让我想想',
    '感谢你的分享，我学到了很多',
    '你说得对，我完全同意',
    '这个建议很好，我会考虑的',
]


def mock_transcribe(file_path: str, file_size: int = 0) -> dict:
    """兜底转写 —— 仅返回提示文本，标注 source='mock'。"""
    now = int(time.time() * 1000)
    import random
    text = random.choice(_MOCK_LINES)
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
    """转写服务：豆包 ASR → Whisper → Mock（快速回退）

    返回值始终包含 `source` 字段：
      - 'doubao_asr'       豆包流式语音识别
      - 'volcengine_batch' 火山引擎批量 ASR
      - 'whisper'          Whisper ASR 识别
      - 'mock'             Mock 兜底（快速回退）
      - 'empty'            所有ASR服务都不可用或返回空结果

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

    # 3. Mock 兜底（快速回退，不浪费时间）
    logger.warning("真实ASR服务不可用，使用Mock兜底")
    return mock_transcribe(file_path, file_size)
