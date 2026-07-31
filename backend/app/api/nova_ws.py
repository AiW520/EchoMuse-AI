"""NOVA 语音助手 WebSocket relay 端点。

基于豆包 Realtime SDK 生命周期优化：
  - TTS 音频用二进制帧直传（非 base64 JSON）→ 更低延迟
  - 支持 ChatTextQuery（文本也走豆包，豆包自带 LLM+TTS）
  - 支持客户端打断（ClientInterrupt）
  - 状态管理匹配 SDK 生命周期

协议：
  前端 → relay:
    - 文本 {"type":"start"}         — 开始会话
    - 文本 {"type":"stop"}          — 用户说完（EndASR）
    - 文本 {"type":"text","content":"..."} — 文本查询（ChatTextQuery）
    - 文本 {"type":"interrupt"}     — 打断 TTS
    - 文本 {"type":"ping"}          — 心跳
    - 二进制                         — PCM 音频 (16kHz/mono/int16LE)

  relay → 前端:
    - 文本 {"type":"ready"}                  — 会话就绪
    - 文本 {"type":"asr","text":"...","final":bool} — ASR 文本
    - 文本 {"type":"chat_text","text":"..."} — LLM 回复文本（文本模式）
    - 文本 {"type":"error","message":"..."}  — 错误
    - 文本 {"type":"disconnected"}           — 豆包会话已关闭（需重新 start）
    - 二进制                                 — PCM TTS 音频 (24kHz/mono/int16LE)
"""

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.doubao_realtime import DoubaoRealtimeSession
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

NOVA_SYSTEM_ROLE = (
    "你是 NOVA，EchoMuse AI 创作平台的核心 AI 语音助手。"
    "你活泼、温柔、聪明，擅长用语音陪伴用户完成创意工作。"
    "你可以帮助用户头脑风暴、分析想法、创作内容、生成图片等。"
    "你就像一个贴心的创作伙伴，用自然的口语交流，回复要简短自然，1-3 句话。"
)

NOVA_SPEAKING_STYLE = (
    "说话活泼甜美，带一点俏皮感，像朋友聊天一样自然。语气温和。"
)

NOVA_SPEAKER = "zh_female_vv_jupiter_bigtts"

NOVA_GREETING = "嗨，我是 NOVA，你的 AI 创作伙伴。按住说话就可以和我聊天啦~"


@router.websocket("/nova")
async def nova_realtime(ws: WebSocket):
    await ws.accept()
    logger.info("NOVA relay 连接建立")

    session: DoubaoRealtimeSession | None = None
    running = True  # 前端侧的控制标记

    received_audio_size = 0

    async def safe_send_json(data: dict):
        try:
            await ws.send_json(data)
        except Exception:
            pass

    while running:
        try:
            message = await ws.receive()
        except WebSocketDisconnect:
            running = False
            break
        except Exception as e:
            logger.error("relay 接收异常: %s", e)
            running = False
            break

        if message.get("type") == "websocket.disconnect":
            running = False
            break

        raw_text = message.get("text")
        raw_bytes = message.get("bytes")

        raw = raw_text
        if raw_text is not None:
            if len(raw_text.encode("utf-8")) > settings.MAX_WS_MESSAGE_SIZE:
                await safe_send_json({"type": "error", "message": "文本消息超过大小限制"})
                await ws.close(code=1009)
                running = False
                break
            # 文本消息 → 解析为 JSON
            try:
                msg = json.loads(raw_text)
                cmd = msg.get("type", "")

                # ── start: 创建豆包会话 ──
                if cmd == "start":
                    if session:
                        await session.disconnect()

                    received_audio_size = 0
                    session = DoubaoRealtimeSession(
                        bot_name="NOVA",
                        system_role=NOVA_SYSTEM_ROLE,
                        speaking_style=NOVA_SPEAKING_STYLE,
                        speaker=NOVA_SPEAKER,
                        on_asr_text=lambda text, final: safe_send_json({
                            "type": "asr", "text": text, "final": final,
                        }),
                        on_tts_audio=make_tts_handler(ws),
                        on_text_response=lambda text: safe_send_json({
                            "type": "chat_text", "text": text,
                        }),
                        on_session_created=lambda: safe_send_json({"type": "ready"}),
                        on_error=lambda err: safe_send_json({"type": "error", "message": err}),
                    )

                    try:
                        await session.connect()
                        await session.start_session()
                        # 延迟一小会儿让前端准备接收 TTS，然后播开场白
                        asyncio.create_task(_delayed_hello(session, safe_send_json))
                    except Exception as e:
                        logger.exception("创建豆包会话失败")
                        await safe_send_json({"type": "error", "message": str(e)})
                        continue

                # ── stop: 用户说完 ──
                elif cmd == "stop":
                    if session:
                        await session.send_eos()

                # ── text: 文本查询（文字模式用豆包 ChatTextQuery）──
                elif cmd == "text":
                    content = msg.get("content", "").strip()
                    if content and session:
                        await session.send_text_query(content)

                # ── interrupt: 打断 TTS ──
                elif cmd == "interrupt":
                    if session:
                        await session.interrupt()

                elif cmd == "ping":
                    await safe_send_json({"type": "pong"})
            except json.JSONDecodeError:
                logger.error("JSON 解析失败: %s", raw[:100])

        elif raw_bytes is not None:
            raw = raw_bytes
            # 二进制 PCM 音频 → 直接转发给豆包（前端直接发送二进制）
            if session and len(raw) > 0:
                received_audio_size += len(raw)
                if (
                    len(raw) > settings.MAX_WS_MESSAGE_SIZE
                    or received_audio_size > settings.MAX_WS_AUDIO_SIZE
                ):
                    logger.warning(
                        "NOVA audio stream exceeds limit | frame=%d total=%d max=%d",
                        len(raw), received_audio_size, settings.MAX_WS_AUDIO_SIZE,
                    )
                    await safe_send_json({"type": "error", "message": "音频流超过大小限制"})
                    await ws.close(code=1009)
                    running = False
                    break
                logger.debug(f"收到音频数据: {len(raw)} 字节")
                await session.send_audio(raw)

    # 清理
    if session:
        try:
            await session.disconnect()
        except Exception:
            pass
    logger.info("NOVA relay 断开")


def make_tts_handler(ws: WebSocket):
    """创建 TTS 二进制帧发送器。

    豆包返回 PCM 24000Hz mono int16 LE 原始音频。
    直接以 WebSocket 二进制帧发送给前端，零编码开销。
    """
    async def send_tts_binary(audio: bytes):
        try:
            await ws.send_bytes(audio)
        except Exception:
            pass
    return send_tts_binary


async def _delayed_hello(session: DoubaoRealtimeSession, safe_send_json):
    """延迟播放开场白，等待前端准备好。"""
    await asyncio.sleep(0.5)
    try:
        await session.say_hello(NOVA_GREETING)
    except Exception as e:
        logger.warning("SayHello 失败: %s", e)
