#!/usr/bin/env python3
"""测试豆包 ASR 转写功能."""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from app.services.doubao_asr_client import transcribe_file, FullClientRequest, AudioConfig
from app.core.logging import setup_logging
import logging

setup_logging()
logger = logging.getLogger("test_asr")

async def main():
    # 创建一个简单的测试 WAV 文件（1秒的静音）
    import wave
    import struct
    import os

    test_wav = "test_silence.wav"
    if not os.path.exists(test_wav):
        # 生成 1 秒 16kHz 单声道 16位 PCM 静音
        sample_rate = 16000
        duration = 1.0
        num_samples = int(sample_rate * duration)
        with wave.open(test_wav, 'w') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            for _ in range(num_samples):
                wav_file.writeframes(struct.pack('<h', 0))
        logger.info(f"Created test WAV: {test_wav}")

    logger.info(f"Testing ASR with file: {test_wav}")
    
    try:
        config = FullClientRequest(
            audio=AudioConfig(
                format="pcm",
                rate=16000,
                bits=16,
                channel=1,
                codec="raw",
            )
        )
        
        result = await transcribe_file(test_wav, config=config)
        logger.info(f"ASR Result: {result.text}")
        logger.info(f"Result utterances: {result.utterances}")
        
        # 清理
        if os.path.exists(test_wav):
            os.remove(test_wav)
            
    except Exception as e:
        logger.exception(f"ASR 测试失败: {e}")
        if os.path.exists(test_wav):
            os.remove(test_wav)

if __name__ == "__main__":
    asyncio.run(main())
