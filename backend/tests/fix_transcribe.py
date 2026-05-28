"""
Fix transcribe.py, add audio format conversion support
"""

import re
from pathlib import Path

# Read original file
file_path = Path(__file__).parent.parent / "app" / "services" / "transcribe.py"
content = file_path.read_text(encoding='utf-8')

# Add import statements
import_section = """import mimetypes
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
)"""

new_import_section = """import mimetypes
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

# Try to import audio processing libraries
try:
    from pydub import AudioSegment
    import imageio_ffmpeg
    # Set ffmpeg path
    AudioSegment.converter = str(Path(imageio_ffmpeg.get_ffmpeg_exe()).parent / "ffmpeg.exe")
    AUDIO_CONVERTER_AVAILABLE = True
except ImportError:
    AUDIO_CONVERTER_AVAILABLE = False
    AudioSegment = None"""

content = content.replace(import_section, new_import_section)

# Modify doubao_asr_transcribe function
old_function = """async def doubao_asr_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    \"\"\"调用豆包流式语音识别 API（优先尝试）。\"\"\"
    if not settings.DOUBAO_ASR_API_KEY:
        logger.debug("豆包 ASR 未配置，跳过")
        return None

    logger.info("调用豆包 ASR | file=%s size=%d", Path(file_path).name, file_size)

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
        result = await transcribe_file(file_path, config=config)"""

new_function = """async def doubao_asr_transcribe(file_path: str, file_size: int) -> Optional[Dict[str, Any]]:
    \"\"\"调用豆包流式语音识别 API（优先尝试）。\"\"\"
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
        if AUDIO_CONVERTER_AVAILABLE and AudioSegment:
            logger.info("检测到非标准音频格式 %s，正在转换为 WAV", file_ext)
            try:
                audio = AudioSegment.from_file(file_path)
                audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
                converted_file = file_path + '.converted.wav'
                audio.export(converted_file, format='wav')
                audio_path = converted_file
                logger.info("音频转换完成: %s -> %s", file_path, audio_path)
            except Exception as e:
                logger.error("音频格式转换失败: %s", e)
                audio_path = file_path  # 回退到原始文件
        else:
            logger.warning("音频格式转换库不可用，跳过转换（可能影响识别效果）")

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
        result = await transcribe_file(audio_path, config=config)"""

content = content.replace(old_function, new_function)

# Save modified file
file_path.write_text(content, encoding='utf-8')
print("[OK] transcribe.py updated")

# Verify modification
new_content = file_path.read_text(encoding='utf-8')
if 'audio_path = file_path' in new_content and 'AudioSegment' in new_content:
    print("[OK] Audio conversion logic added")
else:
    print("[ERROR] Modification failed")