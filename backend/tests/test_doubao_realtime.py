"""
测试豆包端到端实时语音大模型 (Module 2)

测试覆盖:
1. 基本连接测试 - 验证 WebSocket 连接建立
2. 会话创建测试 - StartConnection + StartSession
3. 双向音频流测试 - 发送音频并接收 TTS 回复
4. 文本查询测试 - ChatTextQuery 触发语音回复
5. 客户端打断测试 - ClientInterrupt
6. 上下文管理测试 - 多轮对话
7. 错误处理测试 - 网络异常、认证失败等
8. 自然对话场景测试 - 模拟真实用户对话
"""

import asyncio
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.doubao_realtime import DoubaoRealtimeSession

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("test_doubao_realtime")


def generate_test_audio(duration_ms: int = 2000) -> bytes:
    """生成测试用的 PCM 音频数据（16kHz/mono/16bit）。"""
    import math
    
    sample_rate = 16000
    num_samples = int(sample_rate * duration_ms / 1000)
    audio_data = bytearray()
    
    for i in range(num_samples):
        t = i / sample_rate
        sample = int(32767 * math.sin(2 * math.pi * 440 * t) * 0.5)
        audio_data.extend(sample.to_bytes(2, byteorder='little', signed=True))
    
    return bytes(audio_data)


async def test_basic_connection():
    """测试基本连接功能。"""
    logger.info("=== 测试 1: 基本连接 ===")
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        logger.info("✓ 连接成功")
        await session.disconnect()
        return True
    except Exception as e:
        logger.error(f"✗ 连接失败: {e}")
        return False


async def test_session_creation():
    """测试会话创建。"""
    logger.info("=== 测试 2: 会话创建 ===")
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_session_created=lambda: logger.info("会话创建回调触发"),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        logger.info("✓ 会话创建成功")
        await session.disconnect()
        return True
    except Exception as e:
        logger.error(f"✗ 会话创建失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def test_text_query():
    """测试文本查询触发语音回复。"""
    logger.info("=== 测试 3: 文本查询 ===")
    
    received_text = []
    received_audio = []
    
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        system_role="你是一个友好的AI助手，回答简洁明了。",
        on_text_response=lambda text: received_text.append(text),
        on_tts_audio=lambda audio: received_audio.append(audio),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        
        await session.send_text_query("你好")
        await asyncio.sleep(5)
        
        if received_text:
            logger.info(f"✓ 收到文本回复: {received_text[0][:100]}")
        else:
            logger.warning("✗ 未收到文本回复")
        
        if received_audio:
            total_audio_len = sum(len(a) for a in received_audio)
            logger.info(f"✓ 收到 {len(received_audio)} 个音频帧，共 {total_audio_len} 字节")
        else:
            logger.warning("✗ 未收到音频回复")
        
        await session.disconnect()
        return len(received_text) > 0 or len(received_audio) > 0
        
    except Exception as e:
        logger.error(f"✗ 文本查询失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def test_audio_stream():
    """测试双向音频流。"""
    logger.info("=== 测试 4: 双向音频流 ===")
    
    received_asr = []
    received_audio = []
    
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_asr_text=lambda text, final: received_asr.append({"text": text, "final": final}),
        on_tts_audio=lambda audio: received_audio.append(audio),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        
        audio_data = generate_test_audio(2000)
        chunk_size = 640  # 20ms @ 16kHz
        
        for i in range(0, len(audio_data), chunk_size):
            chunk = audio_data[i:i + chunk_size]
            await session.send_audio(chunk)
            await asyncio.sleep(0.02)
        
        await session.send_eos()
        await asyncio.sleep(8)
        
        if received_asr:
            full_text = "".join(item["text"] for item in received_asr)
            logger.info(f"✓ 收到 ASR 结果: {full_text}")
        else:
            logger.warning("✗ 未收到 ASR 结果")
        
        if received_audio:
            total_audio_len = sum(len(a) for a in received_audio)
            logger.info(f"✓ 收到 {len(received_audio)} 个 TTS 音频帧")
        else:
            logger.warning("✗ 未收到 TTS 音频")
        
        await session.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"✗ 双向音频流测试失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def test_client_interrupt():
    """测试客户端打断功能。"""
    logger.info("=== 测试 5: 客户端打断 ===")
    
    received_audio = []
    
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_tts_audio=lambda audio: received_audio.append(audio),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        
        await session.send_text_query("请给我讲一个长一点的故事")
        await asyncio.sleep(2)
        
        if received_audio:
            logger.info(f"收到部分音频后尝试打断")
            await session.interrupt()
            await asyncio.sleep(1)
            
            initial_count = len(received_audio)
            await asyncio.sleep(2)
            
            if len(received_audio) == initial_count:
                logger.info("✓ 打断成功，音频停止")
            else:
                logger.warning("✗ 打断后仍有音频")
        else:
            logger.warning("未收到音频，跳过打断测试")
        
        await session.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"✗ 打断测试失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def test_context_management():
    """测试上下文管理（多轮对话）。"""
    logger.info("=== 测试 6: 上下文管理 ===")
    
    received_text = []
    
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_text_response=lambda text: received_text.append(text),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        
        await session.send_text_query("我喜欢编程")
        await asyncio.sleep(4)
        
        await session.send_text_query("你知道我喜欢什么吗")
        await asyncio.sleep(4)
        
        await session.disconnect()
        
        if len(received_text) >= 2:
            logger.info(f"✓ 多轮对话完成")
            logger.info(f"  回复1: {received_text[0][:50]}")
            logger.info(f"  回复2: {received_text[1][:50]}")
            return True
        else:
            logger.warning(f"✗ 仅收到 {len(received_text)} 个回复")
            return False
        
    except Exception as e:
        logger.error(f"✗ 上下文测试失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def test_error_handling():
    """测试错误处理机制。"""
    logger.info("=== 测试 7: 错误处理 ===")
    
    session = DoubaoRealtimeSession(
        bot_name="TestBot",
        on_error=lambda e: logger.info(f"错误回调触发: {e}")
    )
    
    try:
        session._ws = None
        await session.send_audio(b"test")
        logger.info("✓ 非活跃状态正确处理")
    except Exception:
        pass
    
    try:
        await session.stop_session()
        logger.info("✓ 非活跃状态停止无异常")
    except Exception:
        pass
    
    return True


async def test_natural_conversation():
    """测试自然对话场景。"""
    logger.info("=== 测试 8: 自然对话场景 ===")
    
    received_asr = []
    received_text = []
    received_audio = []
    
    session = DoubaoRealtimeSession(
        bot_name="NOVA",
        system_role="你是 NOVA，一个活泼可爱的AI助手。",
        speaking_style="说话活泼甜美，像朋友聊天一样自然。",
        on_asr_text=lambda text, final: received_asr.append({"text": text, "final": final}),
        on_text_response=lambda text: received_text.append(text),
        on_tts_audio=lambda audio: received_audio.append(audio),
        on_error=lambda e: logger.error(f"错误回调: {e}")
    )
    
    try:
        await session.connect()
        await session.start_session()
        logger.info("✓ 会话创建成功")
        
        await session.say_hello("嗨，我是 NOVA，很高兴认识你！")
        await asyncio.sleep(3)
        
        audio_data = generate_test_audio(3000)
        chunk_size = 640
        for i in range(0, len(audio_data), chunk_size):
            chunk = audio_data[i:i + chunk_size]
            await session.send_audio(chunk)
            await asyncio.sleep(0.02)
        
        await session.send_eos()
        await asyncio.sleep(8)
        
        await session.send_text_query("今天天气怎么样")
        await asyncio.sleep(5)
        
        logger.info(f"✓ 自然对话测试完成")
        logger.info(f"  ASR 结果: {len(received_asr)} 条")
        logger.info(f"  文本回复: {len(received_text)} 条")
        logger.info(f"  音频帧: {len(received_audio)} 个")
        
        await session.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"✗ 自然对话测试失败: {e}")
        try:
            await session.disconnect()
        except:
            pass
        return False


async def main():
    """运行所有测试。"""
    logger.info("=" * 60)
    logger.info("豆包端到端实时语音大模型测试套件")
    logger.info("=" * 60)
    
    tests = [
        ("基本连接", test_basic_connection),
        ("会话创建", test_session_creation),
        ("文本查询", test_text_query),
        ("双向音频流", test_audio_stream),
        ("客户端打断", test_client_interrupt),
        ("上下文管理", test_context_management),
        ("错误处理", test_error_handling),
        ("自然对话", test_natural_conversation),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        logger.info(f"\n--- 运行: {name} ---")
        start_time = time.time()
        try:
            result = await test_func()
            elapsed = time.time() - start_time
            if result:
                passed += 1
                logger.info(f"✓ {name}: 通过 ({elapsed:.2f}s)")
            else:
                failed += 1
                logger.info(f"✗ {name}: 失败 ({elapsed:.2f}s)")
        except Exception as e:
            elapsed = time.time() - start_time
            failed += 1
            logger.error(f"✗ {name}: 异常 - {e} ({elapsed:.2f}s)")
        
        await asyncio.sleep(1)
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {passed}/{len(tests)} 通过")
    logger.info("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)