
"""
豆包流式语音识别 API 客户端
基于官方文档实现：D:\Develop\EchoMuseAI\大模型流式语音识别API.md
"""
import asyncio
import inspect
import struct
import json
import uuid
import logging
from typing import Optional

import websockets
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)


async def connect_with_headers(uri: str, headers: dict, **kwargs):
    params = inspect.signature(websockets.connect).parameters
    if "additional_headers" in params:
        return await websockets.connect(uri, additional_headers=headers, **kwargs)
    return await websockets.connect(uri, extra_headers=headers, **kwargs)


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


def encode_message(message_type: int, payload: bytes, is_last: bool = False, sequence: Optional[int] = None) -> bytes:
    """
    编码消息为二进制格式
    :param message_type: 消息类型 (1=配置, 2=音频)
    :param payload: 负载数据
    :param is_last: 是否为最后一包
    :param sequence: 序列号（可选，用于负包）
    """
    version = 0x01
    header_size = 0x01
    
    if sequence is not None:
        flags = 0x03 if sequence < 0 else 0x01
    elif is_last:
        flags = 0x02
    else:
        flags = 0x00
    
    serialization = 0x01 if message_type == 1 else 0x00
    compression = 0x00
    
    byte0 = ((version & 0x0F) << 4) | (header_size & 0x0F)
    byte1 = ((message_type & 0x0F) << 4) | (flags & 0x0F)
    byte2 = ((serialization & 0x0F) << 4) | (compression & 0x0F)
    byte3 = 0x00
    
    header = bytes([byte0, byte1, byte2, byte3])
    
    if sequence is not None:
        header += struct.pack(">i", sequence)
    
    payload_size = struct.pack(">I", len(payload))
    
    return header + payload_size + payload


def decode_message(data: bytes):
    """解码服务端返回的消息（支持可变长度 header extension）。
    
    协议格式：
    - 基本头部（4字节）：version(4bit) + header_size(4bit), message_type(4bit) + flags(4bit), serialization(4bit) + compression(4bit), reserved
    - 扩展头部（可选）：当 flags & 0x01 时，包含4字节序列号
    - payload_size（4字节）：大端序
    - payload（变长）
    
    flags 位定义：
    - bit0: 是否包含序列号
    """
    if len(data) < 4:
        logger.debug(f"decode_message: too short, len={len(data)}")
        return None
    
    byte0 = data[0]
    version = (byte0 >> 4) & 0x0F
    header_size = byte0 & 0x0F
    
    byte1 = data[1]
    message_type = (byte1 >> 4) & 0x0F
    flags = byte1 & 0x0F
    byte2 = data[2]
    serialization = (byte2 >> 4) & 0x0F
    compression = byte2 & 0x0F
    
    # 根据 flags 判断是否包含序列号
    has_sequence = flags & 0x01
    sequence_size = 4 if has_sequence else 0
    
    # 基本头部4字节 + 扩展头部（序列号）
    total_header = 4 + sequence_size
    
    logger.debug(f"decode_message: version={version}, header_size={header_size}, flags={flags}, has_sequence={has_sequence}, total_header={total_header}, data_len={len(data)}")
    
    if len(data) < total_header + 4:
        logger.debug(f"decode_message: not enough for payload size, need={total_header + 4}, got={len(data)}")
        return None
    
    payload_size = struct.unpack(">I", data[total_header:total_header + 4])[0]
    payload_start = total_header + 4
    payload_end = payload_start + payload_size
    
    logger.debug(f"decode_message: message_type={message_type}, serialization={serialization}, payload_size={payload_size}, payload_start={payload_start}")
    
    if len(data) < payload_end:
        logger.debug(f"decode_message: not enough payload data, need={payload_end}, got={len(data)}")
        return None
    
    payload = data[payload_start:payload_end]
    
    if serialization == 0x01:
        try:
            result = json.loads(payload.decode('utf-8'))
            logger.debug(f"decode_message: JSON decoded successfully, keys={list(result.keys())}")
            return result
        except json.JSONDecodeError as e:
            logger.debug(f"decode_message: JSON decode error: {e}")
            return payload
    
    return payload


class DoubaoASRClient:
    def __init__(
        self,
        app_id: Optional[str] = None,
        access_key: Optional[str] = None,
        resource_id: Optional[str] = None,
        ws_url: Optional[str] = None,
    ):
        self.app_id = app_id or settings.DOUBAO_ASR_APP_ID or settings.VOLC_APP_ID
        self.access_key = access_key or settings.DOUBAO_ASR_API_KEY or settings.DOUBAO_API_KEY
        self.resource_id = resource_id or settings.DOUBAO_ASR_RESOURCE_ID
        self.ws_url = ws_url or settings.DOUBAO_ASR_WS_URL
        self._ws = None
        self._connected = False

    async def connect(self) -> None:
        logger.info(f"Connecting to Doubao ASR: {self.ws_url}")
        
        if not self.app_id or not self.access_key:
            raise ValueError("缺少 VOLC_APP_ID 或 API Key，请在 .env 中配置")
        
        headers = {
            "X-Api-App-Key": str(self.app_id),
            "X-Api-Access-Key": self.access_key,
            "X-Api-Resource-Id": self.resource_id,
            "X-Api-Connect-Id": str(uuid.uuid4()),
            "X-Api-Request-Id": str(uuid.uuid4()),
            "X-Api-Sequence": "-1",
        }
        logger.info(f"Headers: {headers}")
        
        try:
            self._ws = await connect_with_headers(
                self.ws_url, 
                headers,
                open_timeout=10,
                close_timeout=10
            )
            self._connected = True
            logger.info("Doubao ASR connected")
        except websockets.exceptions.InvalidStatusCode as e:
            logger.error(f"WebSocket 连接失败: HTTP {e.status_code}")
            try:
                logger.error(f"响应头: {e.response_headers}")
            except:
                pass
            raise
        except Exception as e:
            logger.error(f"WebSocket 连接异常: {e}")
            raise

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
                    logger.info(f"Received raw message: {len(msg)} bytes, hex: {msg.hex()[:200]}")
                    try:
                        decoded = decode_message(msg)
                        logger.info(f"Decoded message: {decoded}")
                        if decoded and isinstance(decoded, dict):
                            logger.info(f"Decoded dict: {json.dumps(decoded, ensure_ascii=False)[:1000]}")
                            if "result" in decoded:
                                result = decoded["result"]
                                logger.info(f"Found result field: {result}")
                                # 处理 result 为数组或对象
                                if isinstance(result, list):
                                    # 格式1: {"result": [{"text": "...", ...}, ...]}
                                    for item in result:
                                        if "text" in item or "utterances" in item:
                                            yield RecognitionResult(
                                                text=item.get("text", ""),
                                                utterances=item.get("utterances")
                                            )
                                elif isinstance(result, dict):
                                    # 格式2: {"result": {"text": "..."} 或 {"result": {"additions": {...}}}
                                    if "text" in result or "utterances" in result:
                                        yield RecognitionResult(
                                            text=result.get("text", ""),
                                            utterances=result.get("utterances")
                                        )
                                    else:
                                        # 没有文本结果（如只有 log_id），记录调试信息
                                        logger.info("ASR result 中无文本字段: %s", result)
                            elif "error" in decoded:
                                logger.error(f"ASR Error: {decoded['error']}")
                                raise RuntimeError(f"ASR Error: {decoded.get('error', 'Unknown')}")
                            else:
                                # 其他情况，记录所有字段
                                logger.info(f"ASR response keys: {list(decoded.keys())}")
                    except Exception as e:
                        logger.exception(f"Decode error: {e}")
                        logger.info(f"Raw message hex: {msg.hex()[:500]}")
                else:
                    logger.info(f"Received non-bytes message: {type(msg)}, {msg}")
        except websockets.exceptions.ConnectionClosed as e:
            logger.info(f"Doubao ASR connection closed: {e}")
        except Exception as e:
            logger.exception(f"Unexpected error in receive loop: {e}")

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
            await asyncio.sleep(0.01)
        
        try:
            results = await asyncio.wait_for(receive_task, timeout=4.0)
        except asyncio.TimeoutError:
            logger.warning("等待 ASR 结果超时")
            results = []
        
        if results:
            return results[-1]
        raise RuntimeError("No result received from ASR")
