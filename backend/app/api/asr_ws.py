"""ASR 语音转写 WebSocket relay 端点。

基于豆包流式语音识别API：
  - 仅支持语音转写（ASR），不包含LLM和TTS
  - PCM音频直传，低延迟实时转写

协议：
  前端 → relay:
    - 文本 {"type":"start", "sampleRate": 16000, "language": "zh-CN"}  — 开始会话
    - 文本 {"type":"audio", "data": "<base64>"}                         — Base64 编码音频
    - 文本 {"type":"end"}                                               — 结束录音
    - 文本 {"type":"stop"}                                              — 停止转写
    - 二进制                                                             — PCM 音频 (16kHz/mono/int16LE)

  relay → 前端:
    - 文本 {"type":"ready"}                  — 会话就绪
    - 文本 {"type":"asr","text":"...","final":bool} — ASR 文本
    - 文本 {"type":"error","message":"..."}  — 错误
    - 文本 {"type":"disconnected"}           — 连接已关闭
"""

import asyncio
import base64
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.services.doubao_asr import DoubaoASRClient

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/asr")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    received_audio_size = 0

    asr_client = DoubaoASRClient()
    asr_client.set_callbacks(
        on_asr=lambda text, final: send_asr(websocket, text, final),
        on_error=lambda e: send_error(websocket, str(e)),
    )

    async def send_asr(ws: WebSocket, text: str, final: bool):
        try:
            await ws.send_text(json.dumps({
                "type": "asr",
                "text": text,
                "final": final,
            }))
        except Exception as e:
            logger.error("发送ASR失败: %s", e)

    async def send_error(ws: WebSocket, message: str):
        try:
            await ws.send_text(json.dumps({
                "type": "error",
                "message": message,
            }))
        except Exception as e:
            logger.error("发送错误失败: %s", e)

    try:
        while True:
            data = await websocket.receive()

            if "text" in data:
                msg = json.loads(data["text"])
                msg_type = msg.get("type")

                if msg_type == "start":
                    logger.info("收到开始消息")
                    try:
                        received_audio_size = 0
                        await asr_client.connect()
                        await asr_client.start_session()
                        await websocket.send_text(json.dumps({"type": "ready"}))
                        logger.info("ASR 会话已启动")
                    except Exception as e:
                        logger.error("启动ASR失败: %s", e)
                        await send_error(websocket, str(e))

                elif msg_type == "audio":
                    audio_base64 = msg.get("data", "")
                    if audio_base64:
                        try:
                            pcm_data = base64.b64decode(audio_base64, validate=True)
                            if len(pcm_data) > settings.MAX_WS_MESSAGE_SIZE:
                                await websocket.close(code=1009)
                                break
                            received_audio_size += len(pcm_data)
                            if received_audio_size > settings.MAX_WS_AUDIO_SIZE:
                                await websocket.close(code=1009)
                                break
                            await asr_client.send_audio(pcm_data)
                        except Exception as e:
                            logger.error("处理音频数据失败: %s", e)

                elif msg_type == "end":
                    logger.info("收到结束消息")
                    await asr_client.end_session()

                elif msg_type == "stop":
                    logger.info("收到停止消息")
                    await asr_client.end_session()

                elif msg_type == "close":
                    await asr_client.close()
                    await websocket.send_text(json.dumps({"type": "disconnected"}))

            elif "bytes" in data:
                pcm_data = data["bytes"]
                if len(pcm_data) > settings.MAX_WS_MESSAGE_SIZE:
                    await websocket.close(code=1009)
                    break
                received_audio_size += len(pcm_data)
                if received_audio_size > settings.MAX_WS_AUDIO_SIZE:
                    await websocket.close(code=1009)
                    break
                await asr_client.send_audio(pcm_data)

    except WebSocketDisconnect:
        logger.info("ASR WebSocket 断开")
    except Exception as e:
        logger.error("ASR WebSocket 错误: %s", e)
        await send_error(websocket, str(e))
    finally:
        await asr_client.close()
