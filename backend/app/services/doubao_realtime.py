"""豆包 Realtime API 客户端 —— 端到端语音对话。

连接 wss://openspeech.bytedance.com/api/v3/realtime/dialogue，
实现 push-to-talk 模式的语音对话。

架构：
  前端 UniApp → WS /ws/nova (relay) → 本模块 → 豆包 Realtime API
                                  ↑ 40ms 音频帧转发
                                  ↓ ASR 文本 + TTS 音频回调
"""

import asyncio
import json
import logging
import struct
import uuid
from enum import Enum, auto
from typing import Optional, Callable, Awaitable

import websockets

from app.core.config import settings
from app.services.doubao_protocol import (
    encode_start_connection,
    encode_start_session,
    encode_finish_session,
    encode_finish_connection,
    encode_audio,
    encode_end_asr,
    encode_text_query,
    encode_interrupt,
    encode_say_hello,
    decode_frame,
    frame_to_json,
    Frame,
    MsgType,
    SerialMethod,
    SERVER_EVENT,
)

logger = logging.getLogger(__name__)

# 豆包实时对话 API 配置
DOUBAO_WS_URL = settings.DOUBAO_REALTIME_WS_URL if hasattr(settings, 'DOUBAO_REALTIME_WS_URL') else "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"
DOUBAO_APP_KEY = settings.DOUBAO_REALTIME_APP_KEY if hasattr(settings, 'DOUBAO_REALTIME_APP_KEY') else "PlgvMymc7f3tQnJ6"  # 官方固定值
DOUBAO_RESOURCE_ID = settings.DOUBAO_REALTIME_RESOURCE_ID if hasattr(settings, 'DOUBAO_REALTIME_RESOURCE_ID') else "volc.speech.dialog"

# 音频参数
PCM_SAMPLE_RATE = 16000
PCM_CHANNELS = 1
PCM_BIT_DEPTH = 16
PCM_FRAME_MS = 20  # 推荐 20ms 一包
PCM_FRAME_SIZE = int(PCM_SAMPLE_RATE * PCM_CHANNELS * (PCM_BIT_DEPTH // 8) * PCM_FRAME_MS / 1000)  # = 640 字节


# ── 会话状态机 ──

class SessionState(Enum):
    IDLE          = auto()  # 未连接
    CONNECTING    = auto()  # 连接中
    CONNECTED     = auto()  # 已连接，等待 StartSession
    SESSION_ACTIVE = auto()  # 会话活跃（可收发音频）
    STOPPING      = auto()  # 正在关闭


class DoubaoRealtimeSession:
    """一个豆包 Realtime 会话。

    生命周期：
        connect() → start_session() → send_audio() × N → stop_session() → disconnect()

    状态机：IDLE → CONNECTING → CONNECTED → SESSION_ACTIVE → STOPPING → IDLE
    """

    def __init__(
        self,
        *,
        bot_name: str = "NOVA",
        system_role: str = "",
        speaking_style: str = "",
        speaker: str = "zh_female_vv_jupiter_bigtts",
        on_asr_text: Optional[Callable[[str, bool], Awaitable[None]]] = None,
        on_tts_audio: Optional[Callable[[bytes], Awaitable[None]]] = None,
        on_session_created: Optional[Callable[[], Awaitable[None]]] = None,
        on_text_response: Optional[Callable[[str], Awaitable[None]]] = None,
        on_error: Optional[Callable[[str], Awaitable[None]]] = None,
    ):
        self.bot_name = bot_name
        self.system_role = system_role
        self.speaking_style = speaking_style
        self.speaker = speaker
        self.session_id = str(uuid.uuid4())
        self.connect_id = str(uuid.uuid4())

        # 回调
        self.on_asr_text = on_asr_text
        self.on_tts_audio = on_tts_audio
        self.on_session_created = on_session_created
        self.on_text_response = on_text_response
        self.on_error = on_error

        # 内部状态
        self.state = SessionState.IDLE
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._receive_task: Optional[asyncio.Task] = None
        self._asr_buffer: str = ""  # 累积 ASR 文本
        self._auto_close_task: Optional[asyncio.Task] = None  # TTS 结束后的自动关闭任务
        self.auto_close_delay: float = 3.0  # TTS 播放完后等待 N 秒自动关闭会话
        # 事件等待机制（避免并发 recv）
        self._event_waiter: "asyncio.Event | None" = None
        self._event_result: "Frame | None" = None
        self._event_error: "Exception | None" = None
        self._waiting_event_id: "int | None" = None

    @property
    def is_active(self) -> bool:
        return self.state == SessionState.SESSION_ACTIVE

    # ── 连接 ──

    async def connect(self) -> None:
        """建立 WebSocket 连接 + 发送 StartConnection。"""
        if self.state != SessionState.IDLE:
            logger.warning("connect() 在非 IDLE 状态调用: %s", self.state)
            return

        self.state = SessionState.CONNECTING

        app_id = settings.DOUBAO_REALTIME_APP_ID
        access_key = settings.DOUBAO_REALTIME_ACCESS_KEY

        if not app_id or not access_key:
            self.state = SessionState.IDLE
            raise ValueError("缺少 DOUBAO_REALTIME_APP_ID 或 DOUBAO_REALTIME_ACCESS_KEY，请在 .env 中配置")

        headers = {
            "X-Api-App-ID": app_id,
            "X-Api-Access-Key": access_key,
            "X-Api-Resource-Id": DOUBAO_RESOURCE_ID,
            "X-Api-App-Key": DOUBAO_APP_KEY,
            "X-Api-Connect-Id": self.connect_id,
        }

        logger.info("连接豆包 Realtime API... app_id=%s", app_id)

        try:
            self._ws = await websockets.connect(DOUBAO_WS_URL, additional_headers=headers)
        except TypeError as exc:
            if "additional_headers" not in str(exc):
                raise
            self._ws = await websockets.connect(DOUBAO_WS_URL, extra_headers=headers)

        # 先启动接收循环（单 reader 模式，避免并发 recv 竞态）
        self._event_waiter: asyncio.Event | None = None
        self._event_result: Frame | None = None
        self._event_error: Exception | None = None
        self._receive_task = asyncio.create_task(self._receive_loop())

        # StartConnection
        await self._ws.send(encode_start_connection(self.connect_id))

        # Wait for ConnectionStarted (event 50)
        frame = await self._wait_for_event(50, timeout=10.0)
        
        # 安全地尝试解析 JSON
        try:
            frame_json = frame_to_json(frame)
            logger.info("Connection started: %s", frame_json)
        except Exception as e:
            logger.warning("Failed to parse frame as JSON: %s", e)
            logger.debug("Raw payload: %s", frame.payload[:100] if frame.payload else None)
        
        self.state = SessionState.CONNECTED

    async def _wait_for_event(self, event_id: int, timeout: float = 15.0) -> Frame:
        """等待特定事件 ID 返回（通过 receive_loop 分发，不直接调用 recv）。"""
        self._event_waiter = asyncio.Event()
        self._event_result = None
        self._event_error = None
        self._waiting_event_id = event_id

        try:
            await asyncio.wait_for(self._event_waiter.wait(), timeout=timeout)
            if self._event_error:
                raise self._event_error
            if self._event_result is None:
                raise TimeoutError(f"等待事件 {event_id} 超时（未收到响应）")
            return self._event_result
        except asyncio.TimeoutError:
            self._event_waiter = None
            raise TimeoutError(f"等待事件 {event_id} 超时")
        finally:
            self._waiting_event_id = None

    # ── 会话 ──

    async def start_session(self) -> None:
        """发送 StartSession 事件。"""
        if self.state != SessionState.CONNECTED:
            logger.warning("start_session() 在非 CONNECTED 状态: %s", self.state)
            return
        if not self._ws:
            raise RuntimeError("请先调用 connect()")

        dialog_config = {
            "bot_name": self.bot_name,
            "dialog_id": "",
            "asr": {
                "audio_info": {
                    "format": "pcm",  # 前端发送原始 PCM 数据
                    "sample_rate": PCM_SAMPLE_RATE,
                    "channel": PCM_CHANNELS,
                },
                "extra": {
                    "end_smooth_window_ms": 600,
                },
            },
            "tts": {
                "speaker": self.speaker,
                "audio_config": {
                    "channel": 1,
                    "format": "pcm_s16le",
                    "sample_rate": 24000,
                },
                "extra": {},
            },
            "extra": {
                "input_mod": "push_to_talk",
                "strict_audit": False,
            },
        }

        if self.system_role:
            dialog_config["system_role"] = self.system_role
        if self.speaking_style:
            dialog_config["speaking_style"] = self.speaking_style

        msg = encode_start_session(self.session_id, dialog_config)
        await self._ws.send(msg)
        logger.info("StartSession sent, session=%s", self.session_id)

        try:
            frame = await self._wait_for_event(150, timeout=10.0)  # 从测试输出看是150
            logger.info("Session created: %s", frame_to_json(frame))
        except TimeoutError:
            logger.warning("SessionCreated 超时，但可能已建立")

        # 不管有没有超时都进入活跃状态，因为从测试看服务端会返回数据
        self.state = SessionState.SESSION_ACTIVE
        if self.on_session_created:
            await self.on_session_created()

    # ── 音频发送 ──

    async def send_audio(self, pcm_data: bytes) -> None:
        """发送 PCM 音频帧到豆包。"""
        if not self.is_active or not self._ws:
            return
        await self._ws.send(encode_audio(pcm_data))

    async def send_eos(self) -> None:
        """发送 EndASR — push_to_talk 模式下的语音结束信号。"""
        if not self.is_active or not self._ws:
            return
        await self._ws.send(encode_end_asr(self.session_id))
        self._asr_buffer = ""
        logger.info("EndASR sent, session=%s", self.session_id)

    # ── 文本查询 ──

    async def send_text_query(self, content: str) -> None:
        """发送 ChatTextQuery — 文本触发语音回复。

        注意：需要在 SESSION_ACTIVE 状态下调用，且文本发送后会收到 ChatQueryText(550) 
        回调和 TTS 音频回调。
        """
        if not self.is_active or not self._ws:
            logger.warning("send_text_query 在非活跃状态: %s", self.state)
            return
        await self._ws.send(encode_text_query(self.session_id, content))
        logger.info("ChatTextQuery sent: %s", content[:50])

    # ── 打断 ──

    async def interrupt(self) -> None:
        """客户端打断 — 中断当前 TTS 播放。"""
        if not self.is_active or not self._ws:
            return
        await self._ws.send(encode_interrupt(self.session_id))
        logger.info("ClientInterrupt sent, session=%s", self.session_id)

    # ── 开场白 ──

    async def say_hello(self, content: str) -> None:
        """发送 SayHello — 让豆包主动说出开场白（同时触发 TTS 音频回调）。"""
        if not self.is_active or not self._ws:
            logger.warning("say_hello 在非活跃状态: %s", self.state)
            return
        await self._ws.send(encode_say_hello(self.session_id, content))
        logger.info("SayHello sent: %s", content[:50])

    # ── 停止 ──

    async def stop_session(self) -> None:
        """结束当前会话。"""
        if self.state != SessionState.SESSION_ACTIVE:
            return
        self.state = SessionState.STOPPING
        if self._ws:
            msg = encode_finish_session(self.session_id)
            try:
                await self._ws.send(msg)
            except Exception:
                pass
        logger.info("FinishSession sent, session=%s", self.session_id)

    async def disconnect(self) -> None:
        """断开 WebSocket 连接。"""
        self._cancel_auto_close()
        if self.state in (SessionState.IDLE, SessionState.STOPPING) and not self._ws:
            return

        await self.stop_session()
        if self._ws:
            try:
                await self._ws.send(encode_finish_connection())
            except Exception:
                pass
            if self._receive_task:
                self._receive_task.cancel()
                self._receive_task = None
            await self._ws.close()
            self._ws = None
        self.state = SessionState.IDLE
        logger.info("Disconnected from 豆包")

    def _cancel_auto_close(self) -> None:
        if self._auto_close_task and not self._auto_close_task.done():
            self._auto_close_task.cancel()
            self._auto_close_task = None

    def _schedule_auto_close(self) -> None:
        """安排自动关闭任务（TTS 播完后延迟 N 秒关闭）。"""
        self._cancel_auto_close()
        self._auto_close_task = asyncio.create_task(self._auto_close(self.auto_close_delay))

    async def _auto_close(self, delay: float) -> None:
        """延迟后自动关闭会话。"""
        try:
            await asyncio.sleep(delay)
            if self.state == SessionState.SESSION_ACTIVE:
                logger.info("TTS 播放完毕，自动关闭会话（延迟 %.1fs）", delay)
                await self.disconnect()
        except asyncio.CancelledError:
            pass  # 被新交互取消，正常

    # ── 接收循环 ──

    async def _receive_loop(self) -> None:
        """持续接收服务端事件。"""
        while self.state not in (SessionState.IDLE, SessionState.STOPPING) and self._ws:
            try:
                raw = await self._ws.recv()
            except websockets.exceptions.ConnectionClosed:
                logger.info("豆包 WS 连接关闭")
                self.state = SessionState.IDLE
                break
            except Exception as e:
                logger.error("接收异常: %s", e)
                continue

            try:
                frame = decode_frame(raw)
                await self._handle_frame(frame)
            except Exception as e:
                logger.error("解码帧异常: %s", e)

    async def _handle_frame(self, frame: Frame) -> None:
        """处理服务端帧。"""
        # 如果有等待中的事件（connect/start_session 等），优先分发
        if self._waiting_event_id is not None and self._event_waiter is not None:
            if frame.event == self._waiting_event_id:
                self._event_result = frame
                self._event_waiter.set()
                return
            elif frame.event == 51:  # ConnectionFailed 在任何等待中都应触发错误
                self._event_error = ConnectionError(f"连接失败: {frame_to_json(frame)}")
                self._event_waiter.set()
                return

        if frame.is_server_audio:
            # TTS PCM 音频 → 回调
            if self.on_tts_audio and frame.payload:
                await self.on_tts_audio(frame.payload)

        elif frame.is_server_json:
            js = frame_to_json(frame)
            event_name = SERVER_EVENT.get(frame.event or 0, f"Unknown({frame.event})")

            if frame.event == 351:  # ASRResponse — 流式 ASR 文本
                self._cancel_auto_close()  # 用户又开始说话了，取消自动关闭
                text = js.get("result", {}).get("text", "") if js else ""
                if text:
                    self._asr_buffer += text
                    if self.on_asr_text:
                        await self.on_asr_text(text, False)

            elif frame.event == 352:  # ASREnded — ASR 识别结束
                logger.info("ASR 结束: %s", self._asr_buffer)
                if self.on_asr_text:
                    await self.on_asr_text(self._asr_buffer, True)

            elif frame.event == 453:  # TTSEnded
                logger.info("TTS 结束，%ds 后自动关闭会话", self.auto_close_delay)
                self._schedule_auto_close()

            elif frame.event == 550:  # ChatQueryText — LLM 回复文本
                text = js.get("content", "") if js else ""
                if text and self.on_text_response:
                    await self.on_text_response(text)
                logger.info("LLM 回复: %s", text[:100] if text else "")

            elif frame.event == 553:  # ChatTextQueryConfirmed
                logger.info("ChatTextQuery 已确认")

            elif frame.event == 552:  # AudioQueryText
                text = js.get("content", "") if js else ""

            elif frame.event == 51:  # ConnectionFailed
                err = js.get("error", "连接失败") if js else "未知错误"
                logger.error("豆包连接失败: %s", err)
                if self.on_error:
                    await self.on_error(str(err))

            elif frame.event == 103:  # SessionFinished
                self.state = SessionState.CONNECTED
                logger.info("Session finished")

            else:
                logger.debug("事件 %d (%s): %s", frame.event, event_name, js)

        elif frame.is_error:
            js = frame_to_json(frame)
            err = js.get("error", "未知错误") if js else "服务端错误"
            logger.error("豆包错误帧: %s", err)
            if self.on_error:
                await self.on_error(str(err))

    async def reset_asr(self) -> None:
        """重置 ASR 累积文本（新一轮语音开始前）。"""
        self._asr_buffer = ""
