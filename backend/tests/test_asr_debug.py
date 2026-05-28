"""
调试 ASR 转写流程
"""

import asyncio
import logging
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("test_asr_debug")


def create_test_wav(filename: str, duration_ms: int = 3000):
    """创建测试 WAV 文件。"""
    import math
    
    sample_rate = 16000
    num_samples = int(sample_rate * duration_ms / 1000)
    
    with wave.open(filename, 'wb') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        
        audio_data = bytearray()
        for i in range(num_samples):
            t = i / sample_rate
            sample = int(32767 * math.sin(2 * math.pi * 440 * t) * 0.5)
            audio_data.extend(sample.to_bytes(2, byteorder='little', signed=True))
        
        wav_file.writeframes(audio_data)
    
    logger.info(f"创建测试文件: {filename}")
    return filename


async def test_doubao_asr():
    """测试豆包 ASR 转写。"""
    logger.info("=== 测试豆包 ASR ===")
    
    from app.core.config import settings
    logger.info(f"DOUBAO_ASR_API_KEY: {settings.DOUBAO_ASR_API_KEY[:10]}...")
    logger.info(f"VOLC_APP_ID: {settings.VOLC_APP_ID}")
    
    test_file = "test_debug.wav"
    create_test_wav(test_file)
    
    try:
        from app.services.transcribe import doubao_asr_transcribe
        
        result = await doubao_asr_transcribe(test_file, 0)
        
        if result:
            logger.info(f"✓ 转写成功!")
            logger.info(f"  文本: {result.get('text')}")
            logger.info(f"  源: {result.get('source')}")
            logger.info(f"  分段数: {len(result.get('segments', []))}")
        else:
            logger.error("✗ 转写失败，返回 None")
            
    except Exception as e:
        logger.error(f"✗ 转写异常: {e}", exc_info=True)


async def test_full_transcribe():
    """测试完整转写流程。"""
    logger.info("\n=== 测试完整转写流程 ===")
    
    test_file = "test_debug.wav"
    
    try:
        from app.services.transcribe import transcribe
        
        result = await transcribe(test_file)
        
        logger.info(f"转写结果:")
        logger.info(f"  文本: {result.get('text')}")
        logger.info(f"  源: {result.get('source')}")
        logger.info(f"  模型: {result.get('model')}")
        
    except Exception as e:
        logger.error(f"转写异常: {e}", exc_info=True)


async def main():
    """运行调试测试。"""
    await test_doubao_asr()
    await test_full_transcribe()


if __name__ == "__main__":
    asyncio.run(main())