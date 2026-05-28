"""
测试 ASR WebSocket 端点
"""

import asyncio
import base64
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import websockets

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_ws_asr")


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


async def test_websocket_asr():
    """测试 ASR WebSocket 端点。"""
    logger.info("=== 测试 ASR WebSocket ===")
    
    uri = "ws://localhost:8000/ws/asr"
    
    try:
        async with websockets.connect(uri) as websocket:
            logger.info("✓ WebSocket 连接成功")
            
            # 发送开始消息
            start_msg = json.dumps({
                "type": "start",
                "sampleRate": 16000,
                "language": "zh-CN"
            })
            await websocket.send(start_msg)
            logger.info("发送 start 消息")
            
            # 等待 ready 响应
            response = await websocket.recv()
            logger.info(f"收到响应: {response}")
            
            # 发送音频数据（Base64 编码）
            audio_data = generate_test_audio(2000)
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            audio_msg = json.dumps({
                "type": "audio",
                "data": audio_base64
            })
            await websocket.send(audio_msg)
            logger.info("发送音频数据")
            
            # 发送结束消息
            end_msg = json.dumps({"type": "end"})
            await websocket.send(end_msg)
            logger.info("发送 end 消息")
            
            # 接收结果
            while True:
                try:
                    result = await asyncio.wait_for(websocket.recv(), timeout=5)
                    logger.info(f"收到结果: {result}")
                    msg = json.loads(result)
                    if msg.get("type") == "asr":
                        logger.info(f"✓ ASR 识别结果: {msg.get('text')}")
                    elif msg.get("type") == "disconnected":
                        break
                except asyncio.TimeoutError:
                    logger.info("超时，结束测试")
                    break
            
            logger.info("✓ WebSocket ASR 测试完成")
            return True
            
    except Exception as e:
        logger.error(f"✗ WebSocket 测试失败: {e}")
        return False


async def main():
    """运行测试。"""
    logger.info("=" * 60)
    logger.info("ASR WebSocket 端点测试")
    logger.info("=" * 60)
    
    success = await test_websocket_asr()
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {'通过' if success else '失败'}")
    logger.info("=" * 60)
    
    return success


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)