"""WebSocket API — 实时语音流式转写。

前端通过 WebSocket 发送音频分片（PCM 16kHz mono 16bit），
后端累积后调用 ASR 服务，流式返回识别结果。

协议：
  前端 → 后端 (JSON):
    {"type": "start",  "sampleRate": 16000, "language": "zh-CN"}
    {"type": "audio",  "data": "<base64>"}
    {"type": "end"}

  后端 → 前端 (JSON):
    {"type": "status",   "message": "正在听..."}
    {"type": "partial",  "text": "部分识别结果"}
    {"type": "result",   "text": "最终识别结果", "source": "volcengine|groq"}
    {"type": "error",    "message": "错误信息"}
"""
from __future__ import annotations

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.services.volcengine import streaming_asr_relay

logger = get_logger(__name__)
router = APIRouter()


@router.websocket("/ws/asr")
async def ws_asr(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket ASR 连接已建立")

    # 会话状态
    sample_rate: int = 16000
    language: str = "zh-CN"
    audio_buffer: bytearray = bytearray()
    is_active: bool = False

    try:
        # ── 接收消息循环 ──
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "无效 JSON"})
                continue

            msg_type = msg.get("type", "")

            if msg_type == "start":
                sample_rate = int(msg.get("sampleRate", 16000))
                language = msg.get("language", "zh-CN") or "zh-CN"
                is_active = True
                audio_buffer = bytearray()
                await websocket.send_json({"type": "status", "message": "已就绪，开始说话..."})
                logger.info("ASR 会话开始 | sampleRate=%d lang=%s", sample_rate, language)

            elif msg_type == "audio":
                import base64
                if not is_active:
                    await websocket.send_json({"type": "error", "message": "请先发送 start"})
                    continue
                try:
                    chunk = base64.b64decode(msg.get("data", ""))
                    audio_buffer.extend(chunk)
                    # 每 32KB 心跳一次
                    if len(audio_buffer) % 32768 < len(chunk):
                        await websocket.send_json({
                            "type": "status",
                            "message": "正在听...",
                            "bytes_collected": len(audio_buffer),
                        })
                except Exception:
                    await websocket.send_json({"type": "error", "message": "音频数据解码失败"})

            elif msg_type == "end":
                if not is_active:
                    await websocket.send_json({"type": "error", "message": "会话未开始"})
                    continue
                is_active = False
                await websocket.send_json({
                    "type": "status",
                    "message": f"处理中... ({len(audio_buffer)} bytes)",
                })

                # 调用 ASR
                try:
                    # 将 buffer 包装为 async generator
                    async def chunks():
                        yield bytes(audio_buffer)

                    async for result in streaming_asr_relay(
                        chunks(), sample_rate=sample_rate, language=language
                    ):
                        await websocket.send_json(result)

                except Exception as e:
                    logger.exception("ASR 处理失败")
                    await websocket.send_json({"type": "error", "message": str(e)})

                # 重置
                audio_buffer = bytearray()

            elif msg_type == "reset":
                is_active = False
                audio_buffer = bytearray()
                await websocket.send_json({"type": "status", "message": "已重置"})

            else:
                await websocket.send_json({"type": "error", "message": f"未知消息类型: {msg_type}"})

    except WebSocketDisconnect:
        logger.info("WebSocket ASR 连接断开")
    except Exception:
        logger.exception("WebSocket ASR 异常")
        try:
            await websocket.send_json({"type": "error", "message": "服务器内部错误"})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass