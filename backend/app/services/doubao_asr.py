"""豆包流式语音识别 API 客户端 —— ASR 语音转写服务。

连接 wss://openspeech.bytedance.com/api/v3/sauc/bigmodel，
实现双向流式语音识别。

架构：
  前端 UniApp → WS /ws/asr (relay) → 本模块 → 豆包 ASR API
                                   ↑ PCM 音频帧转发
                                   ↓ ASR 文本回调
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

logger = logging.getLogger(__name__)

DOUBAO_ASR_URL = "wss://openspeech.bytedance.com/api/v3/sauc/bigmodel"
DOUBAO_ASR_RESOURCE_ID = "volc.seedasr.sauc.duration"  # 小时版
DOUBAO_ASR_APP_KEY = settings.DOUBAO_ASR_APP_KEY


class ASRSessionState(Enum):
    IDLE = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    SESSION_STARTED = auto()
    CLOSED = auto()


class DoubaoASRClient:
    def __init__(self):
        self.connect_id = str(uuid.uuid4())
        self.state = ASRSessionState.IDLE
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._receive_task: Optional[asyncio.Task] = None
        self._asr_callback: Optional[Callable[[str, bool], Awaitable[None]]] = None
        self._error_callback: Optional[Callable[[Exception], Awaitable[None]]] = None

    def set_callbacks(
        self,
        on_asr: Optional[Callable[[str, bool], Awaitable[None]]] = None,
        on_error: Optional[Callable[[Exception], Awaitable[None]]] = None,
    ):
        self._asr_callback = on_asr
        self._error_callback = on_error

    async def connect(self) -> None:
        """建立 WebSocket 连接。"""
        if self.state != ASRSessionState.IDLE:
            logger.warning("connect() 在非 IDLE 状态调用: %s", self.state)
            return

        self.state = ASRSessionState.CONNECTING
        app_id = settings.DOUBAO_ASR_APP_ID or settings.VOLC_APP_ID
        access_key = settings.DOUBAO_ASR_API_KEY or settings.DOUBAO_API_KEY or settings.VOLCENGINE_API_KEY

        if not app_id or not access_key:
            self.state = ASRSessionState.IDLE
            raise ValueError("缺少 DOUBAO_ASR_APP_ID 或 DOUBAO_ASR_API_KEY")

        headers = {
            "X-Api-App-Key": str(app_id),
            "X-Api-Access-Key": access_key,
            "X-Api-Resource-Id": settings.DOUBAO_ASR_RESOURCE_ID,
            "X-Api-Connect-Id": self.connect_id,
            "X-Api-Request-Id": str(uuid.uuid4()),
            "X-Api-Sequence": "-1",
        }

        logger.info("连接豆包 ASR API... app_id=%s", app_id)

        try:
            self._ws = await websockets.connect(settings.DOUBAO_ASR_WS_URL, additional_headers=headers)
        except TypeError as exc:
            if "additional_headers" not in str(exc):
                raise
            self._ws = await websockets.connect(settings.DOUBAO_ASR_WS_URL, extra_headers=headers)
        self._receive_task = asyncio.create_task(self._receive_loop())
        self.state = ASRSessionState.CONNECTED

    async def start_session(self) -> None:
        """发送 full client request，启动识别会话。"""
        if self.state != ASRSessionState.CONNECTED:
            raise RuntimeError("未连接")

        payload = {
            "audio": {
                "format": "pcm",
                "codec": "raw",
                "rate": 16000,
                "bits": 16,
                "channel": 1,
            },
            "request": {
                "model_name": "bigmodel",
                "enable_itn": True,
                "enable_punc": True,
                "enable_ddc": False,
            },
            "user": {
                "uid": str(uuid.uuid4()),
                "platform": "linux",
            },
        }

        frame = self._encode_frame(1, json.dumps(payload).encode("utf-8"))
        await self._ws.send(frame)
        self.state = ASRSessionState.SESSION_STARTED
        logger.info("ASR 会话已启动")

    async def send_audio(self, pcm_data: bytes) -> None:
        """发送音频数据。"""
        if self.state != ASRSessionState.SESSION_STARTED:
            logger.warning("send_audio() 在非 SESSION_STARTED 状态调用")
            return

        frame = self._encode_frame(2, pcm_data)
        await self._ws.send(frame)

    async def end_session(self) -> None:
        """结束会话（发送负包）。"""
        if self.state != ASRSessionState.SESSION_STARTED:
            return
        # 发送负包（最后一包）
        frame = self._encode_frame(2, b"", is_last=True)
        await self._ws.send(frame)
        logger.info("已发送结束信号")

    async def close(self) -> None:
        """关闭连接。"""
        self.state = ASRSessionState.CLOSED
        if self._receive_task:
            self._receive_task.cancel()
            try:
                await self._receive_task
            except asyncio.CancelledError:
                pass
        if self._ws:
            await self._ws.close()

    def _encode_frame(self, msg_type: int, payload: bytes, is_last: bool = False) -> bytes:
        """编码二进制帧。

        Header 格式（4字节）:
        - Byte 0: [版本4bit][header_size 4bit] = 0x11 (version=1, header_size=4)
        - Byte 1: [msg_type 4bit][flags 4bit]
        - Byte 2: [序列化 4bit][压缩 4bit] = 0x10 (JSON, no compression)
        - Byte 3: reserved = 0x00

        对于最后一包，flags = 0b0010 或 0b0011
        """
        flags = 0x02 if is_last else 0x00
        header = bytes([
            0x11,  # version=1, header_size=1 (x4=4 bytes)
            (msg_type << 4) | flags,
            0x10,  # JSON serialization, no compression
            0x00,  # reserved
        ])
        payload_size = struct.pack(">I", len(payload))  # 大端 uint32
        return header + payload_size + payload

    async def _receive_loop(self) -> None:
        """接收服务端消息循环。"""
        try:
            while True:
                if not self._ws:
                    break
                raw = await self._ws.recv()
                await self._handle_frame(raw)
        except websockets.exceptions.ConnectionClosed:
            logger.info("ASR 连接已关闭")
            if self._error_callback:
                await self._error_callback(ConnectionError("连接已关闭"))
        except Exception as e:
            logger.error("ASR 接收循环错误: %s", e)
            if self._error_callback:
                await self._error_callback(e)

    async def _handle_frame(self, raw: bytes) -> None:
        """处理服务端帧。"""
        if len(raw) < 8:
            logger.warning("帧太短: %d bytes", len(raw))
            return

        header = raw[:4]
        payload_size = struct.unpack(">I", raw[4:8])[0]
        payload = raw[8:8+payload_size]

        msg_type = (header[1] >> 4) & 0x0F

        if msg_type == 9:  # 服务端响应
            try:
                data = json.loads(payload.decode("utf-8"))
                logger.debug("ASR 响应: %s", data)

                if "result" in data:
                    result = data["result"]
                    # 处理两种格式：数组或对象
                    if isinstance(result, list):
                        # 格式1: {"result": [{"text": "...", "is_final": true}, ...]}
                        for item in result:
                            text = item.get("text", "")
                            is_final = item.get("is_final", False) or item.get("end", False)
                            if text and self._asr_callback:
                                await self._asr_callback(text, is_final)
                    elif isinstance(result, dict):
                        # 格式2: {"result": {"text": "..."} 或 {"result": {"additions": {...}}}
                        text = result.get("text", "")
                        if text and self._asr_callback:
                            is_final = result.get("is_final", False) or result.get("end", False)
                            await self._asr_callback(text, is_final)
                        else:
                            # 没有文本结果（如只有 log_id），记录调试信息
                            logger.debug("ASR 结果中无文本: %s", result)
            except json.JSONDecodeError:
                logger.error("解析 ASR 响应失败")

        elif msg_type == 15:  # 错误
            logger.error("ASR 错误帧: %s", payload.decode("utf-8"))
            if self._error_callback:
                await self._error_callback(Exception(f"ASR 错误: {payload.decode('utf-8')}"))
