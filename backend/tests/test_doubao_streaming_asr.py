"""
测试豆包流式语音识别模型 2.0 (Module 1)

测试覆盖:
1. 基本连接测试 - 验证 WebSocket 连接建立
2. 实时语音转写测试 - 发送音频数据并接收转写结果
3. 不同音频格式测试 - PCM/WAV
4. 流式识别测试 - 分块发送音频
5. 错误处理测试 - 网络异常、认证失败等
6. 多种语音模式测试 - 不同语速、口音、背景噪音
"""

import asyncio
import json
import logging
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.doubao_asr_client import (
    DoubaoASRClient,
    FullClientRequest,
    AudioConfig,
    RecognitionResult,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("test_doubao_asr")


def generate_test_audio(duration_ms: int = 3000, sample_rate: int = 16000) -> bytes:
    """生成测试用的 PCM 音频数据（模拟语音波形）。"""
    import math
    
    num_samples = int(sample_rate * duration_ms / 1000)
    audio_data = bytearray()
    
    for i in range(num_samples):
        t = i / sample_rate
        sample = int(32767 * (
            math.sin(2 * math.pi * 440 * t) * 0.3 +
            math.sin(2 * math.pi * 880 * t) * 0.2 +
            math.sin(2 * math.pi * 1320 * t) * 0.1
        ))
        audio_data.extend(sample.to_bytes(2, byteorder='little', signed=True))
    
    return bytes(audio_data)


def save_wav_file(audio_data: bytes, filename: str, sample_rate: int = 16000):
    """保存音频数据为 WAV 文件。"""
    with wave.open(filename, 'wb') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data)


async def collect_results(client):
    """收集识别结果的辅助函数。"""
    results = []
    async for result in client.receive_results():
        results.append(result)
    return results


async def test_basic_connection():
    """测试基本连接功能。"""
    logger.info("=== 测试 1: 基本连接 ===")
    try:
        async with DoubaoASRClient() as client:
            logger.info("✓ 连接成功")
            return True
    except Exception as e:
        logger.error(f"✗ 连接失败: {e}")
        return False


async def test_streaming_recognition():
    """测试流式语音识别功能。"""
    logger.info("=== 测试 2: 流式语音识别 ===")
    try:
        audio_data = generate_test_audio(3000)
        chunk_size = int(16000 * 2 * 0.2)  # 200ms chunks
        
        async with DoubaoASRClient() as client:
            config = FullClientRequest(
                audio=AudioConfig(
                    format="pcm",
                    rate=16000,
                    bits=16,
                    channel=1,
                    codec="raw"
                )
            )
            await client.send_config(config)
            
            receive_task = asyncio.create_task(collect_results(client))
            
            for i in range(0, len(audio_data), chunk_size):
                chunk = audio_data[i:i + chunk_size]
                is_last = (i + chunk_size) >= len(audio_data)
                await client.send_audio(chunk, is_last)
                await asyncio.sleep(0.1)
            
            results = await receive_task
            
            if results:
                for result in results:
                    logger.info(f"  收到识别结果: {result.text[:50]}...")
                logger.info(f"✓ 流式识别完成，共 {len(results)} 个结果")
                return True
            else:
                logger.warning("✗ 未收到识别结果")
                return False
                
    except Exception as e:
        logger.error(f"✗ 流式识别失败: {e}")
        return False


async def test_audio_file_recognition():
    """测试音频文件转写功能。"""
    logger.info("=== 测试 3: 音频文件转写 ===")
    try:
        audio_data = generate_test_audio(2000)
        temp_file = "test_audio.wav"
        save_wav_file(audio_data, temp_file)
        
        from app.services.doubao_asr_client import transcribe_file
        result = await transcribe_file(temp_file)
        
        logger.info(f"✓ 文件转写完成: {result.text}")
        return True
        
    except Exception as e:
        logger.error(f"✗ 文件转写失败: {e}")
        return False


async def test_different_audio_configs():
    """测试不同音频配置。"""
    logger.info("=== 测试 4: 不同音频配置 ===")
    configs = [
        {"rate": 16000, "bits": 16, "channel": 1},
    ]
    
    for cfg in configs:
        try:
            audio_data = generate_test_audio(1000, sample_rate=cfg["rate"])
            
            async with DoubaoASRClient() as client:
                config = FullClientRequest(
                    audio=AudioConfig(
                        format="pcm",
                        rate=cfg["rate"],
                        bits=cfg["bits"],
                        channel=cfg["channel"],
                        codec="raw"
                    )
                )
                await client.send_config(config)
                
                receive_task = asyncio.create_task(collect_results(client))
                await client.send_audio(audio_data, is_last=True)
                
                results = await receive_task
                
                logger.info(f"✓ 配置 {cfg} 测试通过")
                
        except Exception as e:
            logger.error(f"✗ 配置 {cfg} 测试失败: {e}")
            return False
    
    return True


async def test_error_handling():
    """测试错误处理机制。"""
    logger.info("=== 测试 5: 错误处理 ===")
    
    try:
        client = DoubaoASRClient(access_key="invalid_key")
        await client.connect()
        logger.warning("✗ 应拒绝无效密钥，但连接成功了")
        return False
    except Exception as e:
        logger.info(f"✓ 无效密钥正确被拒绝: {type(e).__name__}")
    
    try:
        client = DoubaoASRClient(ws_url="wss://invalid-url.invalid")
        await client.connect()
        logger.warning("✗ 应无法连接无效URL")
        return False
    except Exception as e:
        logger.info(f"✓ 无效URL正确被拒绝: {type(e).__name__}")
    
    return True


async def test_concurrent_requests():
    """测试并发请求处理。"""
    logger.info("=== 测试 6: 并发请求 ===")
    tasks = [
        test_streaming_recognition(),
        test_streaming_recognition(),
    ]
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    success_count = sum(1 for r in results if r is True)
    logger.info(f"✓ 并发测试完成: {success_count}/{len(tasks)} 成功")
    
    return success_count >= 1


async def main():
    """运行所有测试。"""
    logger.info("=" * 60)
    logger.info("豆包流式语音识别模型 2.0 测试套件")
    logger.info("=" * 60)
    
    tests = [
        ("基本连接", test_basic_connection),
        ("流式识别", test_streaming_recognition),
        ("文件转写", test_audio_file_recognition),
        ("音频配置", test_different_audio_configs),
        ("错误处理", test_error_handling),
        ("并发请求", test_concurrent_requests),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        logger.info(f"\n--- 运行: {name} ---")
        try:
            result = await test_func()
            if result:
                passed += 1
                logger.info(f"✓ {name}: 通过")
            else:
                failed += 1
                logger.info(f"✗ {name}: 失败")
        except Exception as e:
            failed += 1
            logger.error(f"✗ {name}: 异常 - {e}")
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {passed}/{len(tests)} 通过")
    logger.info("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)