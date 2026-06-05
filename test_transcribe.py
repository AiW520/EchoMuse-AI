
""" 测试语音转写功能
"""
import sys
from pathlib import Path

# 添加后端到路径
sys.path.insert(0, 'D:/Develop/EchoMuseAI/backend')

import asyncio
import tempfile
from app.core.config import settings
from app.services.transcribe import transcribe as do_transcribe
from app.core.logging import get_logger

logger = get_logger(__name__)


async def test_transcribe():
    print("="*60)
    print("测试语音转写功能")
    print("="*60)
    print()
    print(f"DOUBAO_ASR_API_KEY:", settings.DOUBAO_ASR_API_KEY[:10] + "..." if settings.DOUBAO_ASR_API_KEY else "未配置")
    print(f"LLM_API_KEY:", settings.LLM_API_KEY[:10] + "..." if settings.LLM_API_KEY else "未配置")
    print()
    
    # 创建一个空的测试文件（只是为了测试流程，不会真正上传
    print("创建测试音频文件...")
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
        test_file = f.name
    
    print(f"测试文件: {test_file}")
    
    # 模拟一个小的音频文件大小
    file_size = 10240
    
    print()
    print("调用转写服务...")
    
    try:
        result = await do_transcribe(test_file, file_size=file_size)
        print("转写成功!")
        print(f"结果: {result}")
        print(f"文本: {result.get('text', '')}")
        print(f"模拟标记: {result.get('is_mock', False)}")
    except Exception as e:
        print(f"转写异常: {e}")
    
    print()
    
    # 清理
    import os
    os.unlink(test_file)
    
    print("测试完成!")


if __name__ == "__main__":
    asyncio.run(test_transcribe())

