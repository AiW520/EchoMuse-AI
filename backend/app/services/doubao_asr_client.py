
"""
豆包流式语音识别 API 客户端
基于官方文档实现：D:\Develop\EchoMuseAI\大模型流式语音识别API.md
"""
import asyncio
import struct
import json
import uuid
import logging
from typing import Optional

import websockets
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)


class AudioConfig(BaseModel):
    format: str = "pcm"
    rate: int = 16000
    bits: int = 16
    channel: int = 1
    codec: str = "raw"


class RequestConfig(BaseModel):
    model_name: str = "bigmodel"
    enable_itn: bool = True
    enable_punc: bool = True
    enable_ddc: bool = False
    result_type: str = "full"


class FullClientRequest(BaseModel):
    audio: AudioConfig = Field(default_factory=AudioConfig)
    request: RequestConfig = Field(default_factory=RequestConfig)


class RecognitionResult(BaseModel):
    text: str = ""
    utterances: Optional[list] = None


def encode_message(message_type: int, payload: bytes, is_last: bool = False) -> bytes:
    """
    编码消息为二进制格式
    :param message_type: 消息类型 (1=配置, 2=音频)
    :param payload: 负载数据
    :param is_last: 是否为最后一包
    """
    version = 0x01
    header_size = 0x01
    flags = 0x02 if is_last else 0x00
    serialization = 0x01 if message_type == 1 else 0x00
    compression = 0x00
    
    byte0 = ((version & 0x0F) << 4) | (header_size & 0x0F)
    byte1 = ((message_type & 0x0F) << 4) | (flags & 0x0F)
    byte2 = ((serialization & 0x0F) << 4) | (compression & 0x0F)
    byte3 = 0x00
    
    header = bytes([byte0, byte1, byte2, byte3])
    payload_size = struct.pack(">I", len(payload))
    
    return header + payload_size + payload


def decode_message(data: bytes):
    """解码服务端返回的消息"""
    if len(data) < 8:
        return None
    
    byte0 = data[0]
    byte1 = data[1]
    message_type = (byte1 >> 4) & 0x0F
    serialization = (data[2] >> 4) & 0x0F
    compression = data[2] & 0x0F
    
    payload_size = struct.unpack(">I", data[4:8])[0]
    payload = data[8:8 + payload_size]
    
    if serialization == 0x01:
        return json.loads(payload.decode('utf-8'))
    
    return payload


class DoubaoASRClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        resource_id: Optional[str] = None,
        ws_url: Optional[str] = None,
    ):
        self.api_key = api_key or settings.DOUBAO_ASR_API_KEY
        self.resource_id = resource_id or settings.DOUBAO_ASR_RESOURCE_ID
        self.ws_url = ws_url or settings.DOUBAO_ASR_WS_URL
        self._ws = None
        self._connected = False

    async def connect(self) -> None:
        logger.info(f"Connecting to Doubao ASR: {self.ws_url}")
        headers = {
            "X-Api-Key": self.api_key,
            "X-Api-Resource-Id": self.resource_id,
            "X-Api-Connect-Id": str(uuid.uuid4()),
        }
        logger.info(f"Headers: {headers}")
        self._ws = await websockets.connect(self.ws_url, additional_headers=headers)
        self._connected = True
        logger.info("Doubao ASR connected")

    async def send_config(self, config: FullClientRequest) -> None:
        if not self._ws or not self._connected:
            raise RuntimeError("Not connected")
        payload = json.dumps(config.model_dump(exclude_none=True)).encode('utf-8')
        message = encode_message(0x01, payload)
        logger.debug(f"Sending config: {len(message)} bytes")
        await self._ws.send(message)

    async def send_audio(self, audio_data: bytes, is_last: bool = False) -> None:
        if not self._ws or not self._connected:
            raise RuntimeError("Not connected")
        message = encode_message(0x02, audio_data, is_last)
        logger.debug(f"Sending audio: {len(message)} bytes, is_last={is_last}")
        await self._ws.send(message)

    async def receive_results(self):
        if not self._ws or not self._connected:
            raise RuntimeError("Not connected")
        try:
            async for msg in self._ws:
                if isinstance(msg, bytes):
                    logger.debug(f"Received message: {len(msg)} bytes")
                    try:
                        decoded = decode_message(msg)
                        if decoded and isinstance(decoded, dict):
                            logger.debug(f"Decoded message: {json.dumps(decoded)[:500]}")
                            if "result" in decoded:
                                result = decoded["result"]
                                if "text" in result or "utterances" in result:
                                    yield RecognitionResult(
                                        text=result.get("text", ""),
                                        utterances=result.get("utterances")
                                    )
                            elif "error" in decoded:
                                logger.error(f"ASR Error: {decoded['error']}")
                                raise RuntimeError(f"ASR Error: {decoded.get('error', 'Unknown')}")
                    except Exception as e:
                        logger.error(f"Decode error: {e}")
                        logger.debug(f"Raw message hex: {msg.hex()[:200]}")
        except websockets.exceptions.ConnectionClosed:
            logger.info("Doubao ASR connection closed")

    async def close(self) -> None:
        self._connected = False
        if self._ws:
            await self._ws.close()
            self._ws = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


async def transcribe_file(
    audio_path: str,
    config: Optional[FullClientRequest] = None,
    chunk_size_ms: int = 200,
) -> RecognitionResult:
    import wave
    
    is_wav = audio_path.lower().endswith(".wav")
    audio_data = b""
    sample_rate = 16000
    bits_per_sample = 16
    channels = 1

    if is_wav:
        with wave.open(audio_path, "rb") as wav_file:
            audio_data = wav_file.readframes(wav_file.getnframes())
            sample_rate = wav_file.getframerate()
            bits_per_sample = wav_file.getsampwidth() * 8
            channels = wav_file.getnchannels()
            logger.info(f"WAV file info: rate={sample_rate}, bits={bits_per_sample}, channels={channels}")
    else:
        with open(audio_path, "rb") as f:
            audio_data = f.read()

    if config is None:
        config = FullClientRequest(
            audio=AudioConfig(
                format="pcm",
                rate=sample_rate,
                bits=bits_per_sample,
                channel=channels,
                codec="raw",
            )
        )

    bytes_per_second = sample_rate * (bits_per_sample // 8) * channels
    chunk_size = int(bytes_per_second * (chunk_size_ms / 1000))
    logger.info(f"Chunk size: {chunk_size} bytes ({chunk_size_ms}ms)")

    async def collect_results(client):
        results = []
        async for result in client.receive_results():
            results.append(result)
        return results

    async with DoubaoASRClient() as client:
        await client.send_config(config)
        
        receive_task = asyncio.create_task(collect_results(client))
        
        for i in range(0, len(audio_data), chunk_size):
            chunk = audio_data[i:i + chunk_size]
            is_last = (i + chunk_size) >= len(audio_data)
            await client.send_audio(chunk, is_last)
        
        results = await receive_task
        
        if results:
            return results[-1]
        raise RuntimeError("No result received from ASR")
