"""
测试音频格式转换
"""

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_audio_convert")


def test_pydub():
    """测试 pydub 能否工作。"""
    try:
        from pydub import AudioSegment
        logger.info("✓ pydub 导入成功")
        return True
    except ImportError as e:
        logger.error("✗ pydub 导入失败: %s", e)
        return False


async def test_audio_convert():
    """测试音频格式转换。"""
    if not test_pydub():
        return False
    
    try:
        from pydub import AudioSegment
        
        # 创建一个简单的测试音频（1秒静音）
        audio = AudioSegment.silent(duration=1000)
        audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
        
        test_input = "test_input.webm"
        test_output = "test_output.wav"
        
        # 导出为 WAV
        audio.export(test_input, format='webm')
        logger.info("✓ 创建测试音频成功")
        
        # 读取并转换
        converted = AudioSegment.from_file(test_input)
        converted = converted.set_frame_rate(16000).set_channels(1).set_sample_width(2)
        converted.export(test_output, format='wav')
        logger.info("✓ 音频转换成功")
        
        return True
        
    except Exception as e:
        logger.error("✗ 音频转换失败: %s", e, exc_info=True)
        return False


async def main():
    """运行测试。"""
    logger.info("=" * 60)
    logger.info("音频格式转换测试")
    logger.info("=" * 60)
    
    success = await test_audio_convert()
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {'通过' if success else '失败'}")
    logger.info("=" * 60)
    
    return success


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)