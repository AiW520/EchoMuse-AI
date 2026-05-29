
"""
豆包流式语音识别 API 客户端
基于官方文档实现：D:\Develop\EchoMuseAI\大模型流式语音识别API.md

增强功能：
- 连接超时控制
- 接收结果超时控制  
- 整体处理超时控制
- 改进错误处理和日志
"""
import asyncio
import struct
import json
import uuid
import logging
import time
from typing import Optional

import websockets
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)

# ASR 超时配置
ASR_CONNECTION_TIMEOUT = 10.0  # 连接超时（秒）
ASR_RECEIVE_TIMEOUT = 30.0  # 接收结果超时（秒）
ASR_TOTAL_TIMEOUT = 60.0  # 整体处理超时（秒）
ASR_IDLE_TIMEOUT = 5.0  # 空闲超时（秒，无新结果则认为识别完成）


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
    """解码服务端返回的消息（支持可变长度 header extension）。"""
    if len(data) < 4:
        return None
    
    byte0 = data[0]
    version = (byte0 >> 4) & 0x0F
    header_size = byte0 & 0x0F
    
    # 总头部长度 = 4 (base) + header_size * 4 (extension)
    total_header = 4 + header_size * 4
    
    if len(data) < total_header + 4:
        return None
    
    byte1 = data[1]
    message_type = (byte1 >> 4) & 0x0F
    serialization = (data[2] >> 4) & 0x0F
    compression = data[2] & 0x0F
    
    payload_size = struct.unpack(">I", data[total_header:total_header + 4])[0]
    payload_start = total_header + 4
    payload_end = payload_start + payload_size
    
    if len(data) < payload_end:
        return None
    
    payload = data[payload_start:payload_end]
    
    if serialization == 0x01:
        try:
            return json.loads(payload.decode('utf-8'))
        except json.JSONDecodeError:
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

    async def connect(self, timeout: float = ASR_CONNECTION_TIMEOUT) -> None:
        logger.info(f"Connecting to Doubao ASR: {self.ws_url} (timeout={timeout}s)")
        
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
        logger.debug(f"Headers: {headers}")
        
        try:
            # 添加连接超时
            self._ws = await asyncio.wait_for(
                websockets.connect(self.ws_url, additional_headers=headers),
                timeout=timeout
            )
            self._connected = True
            logger.info("Doubao ASR connected successfully")
        except asyncio.TimeoutError:
            logger.error(f"ASR 连接超时（{timeout}秒）")
            self._connected = False
            raise TimeoutError(f"ASR 连接超时，请检查网络或服务状态")
        except Exception as e:
            logger.error(f"ASR 连接失败: {e}")
            self._connected = False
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

    async def receive_results(self, idle_timeout: float = ASR_IDLE_TIMEOUT):
        """
        接收识别结果，支持空闲超时控制
        
        Args:
            idle_timeout: 空闲超时（秒），超过此时间没有新结果则认为识别完成
        """
        if not self._ws or not self._connected:
            raise RuntimeError("Not connected")
        
        last_result_time = time.time()
        has_result = False
        
        try:
            async for msg in self._ws:
                try:
                    if isinstance(msg, bytes):
                        logger.debug(f"Received message: {len(msg)} bytes")
                        decoded = decode_message(msg)
                        if decoded and isinstance(decoded, dict):
                            logger.debug(f"Decoded message: {json.dumps(decoded)[:500]}")
                            if "result" in decoded:
                                last_result_time = time.time()
                                has_result = True
                                result = decoded["result"]
                                if isinstance(result, list):
                                    for item in result:
                                        if "text" in item or "utterances" in item:
                                            yield RecognitionResult(
                                                text=item.get("text", ""),
                                                utterances=item.get("utterances")
                                            )
                                elif isinstance(result, dict):
                                    if "text" in result or "utterances" in result:
                                        yield RecognitionResult(
                                            text=result.get("text", ""),
                                            utterances=result.get("utterances")
                                        )
                                    else:
                                        logger.debug("ASR result 中无文本字段: %s", result)
                            elif "error" in decoded:
                                logger.error(f"ASR Error: {decoded['error']}")
                                raise RuntimeError(f"ASR Error: {decoded.get('error', 'Unknown')}")
                    else:
                        logger.debug(f"Received non-bytes message: {type(msg)}")
                except Exception as e:
                    logger.error(f"Decode error: {e}")
                    logger.debug(f"Raw message hex: {msg.hex()[:200]}")
                
                # 检查空闲超时
                if has_result and (time.time() - last_result_time) > idle_timeout:
                    logger.info(f"ASR 空闲超时（{idle_timeout}秒无新结果），结束接收")
                    break
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info("Doubao ASR connection closed normally")
        except Exception as e:
            logger.error(f"接收结果异常: {e}")
            raise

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
    timeout: float = ASR_TOTAL_TIMEOUT,
) -> RecognitionResult:
    """
    转写音频文件，支持超时控制
    
    Args:
        audio_path: 音频文件路径
        config: 请求配置
        chunk_size_ms: 音频分片大小（毫秒）
        timeout: 整体超时时间（秒）
    
    Returns:
        RecognitionResult: 识别结果
    
    Raises:
        TimeoutError: 处理超时
        RuntimeError: 识别失败
    """
    import wave
    start_time = time.time()
    
    logger.info(f"开始 ASR 转写 | file={audio_path} | timeout={timeout}s")
    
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
    
    logger.info(f"音频数据大小: {len(audio_data)} bytes")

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
    total_chunks = (len(audio_data) + chunk_size - 1) // chunk_size
    logger.info(f"Chunk size: {chunk_size} bytes ({chunk_size_ms}ms), total chunks: {total_chunks}")

    async def collect_results(client):
        results = []
        async for result in client.receive_results():
            results.append(result)
        return results

    try:
        results = []
        async with DoubaoASRClient() as client:
            await client.send_config(config)
            
            # 创建接收任务
            receive_task = asyncio.create_task(collect_results(client))
            
            # 发送音频数据（分批发送）
            for i in range(0, len(audio_data), chunk_size):
                # 检查整体超时
                elapsed = time.time() - start_time
                if elapsed > timeout:
                    receive_task.cancel()
                    raise TimeoutError(f"ASR 处理超时（{timeout}秒）")
                
                chunk = audio_data[i:i + chunk_size]
                is_last = (i + chunk_size) >= len(audio_data)
                await client.send_audio(chunk, is_last)
                
                # 发送间隔控制，避免发送过快
                if not is_last:
                    await asyncio.sleep(0.01)
            
            logger.info(f"音频发送完成，等待识别结果...")
            
            # 等待结果，添加接收超时
            try:
                results = await asyncio.wait_for(receive_task, timeout=ASR_RECEIVE_TIMEOUT)
            except asyncio.TimeoutError:
                logger.warning(f"ASR 接收结果超时（{ASR_RECEIVE_TIMEOUT}秒），尝试返回已有结果")
                if not receive_task.done():
                    receive_task.cancel()
                    
            elapsed = time.time() - start_time
            logger.info(f"ASR 转写完成 | 耗时: {elapsed:.2f}s")
            
            if results:
                result = results[-1]
                logger.info(f"识别结果: {result.text[:100] if result.text else '(无文本)'}")
                return result
            else:
                logger.warning("未收到识别结果")
                raise RuntimeError("No result received from ASR")
                 
    except asyncio.TimeoutError as e:
        elapsed = time.time() - start_time
        logger.error(f"ASR 处理超时 | 耗时: {elapsed:.2f}s | 错误: {e}")
        raise TimeoutError(f"ASR 处理超时（{timeout}秒）")
    except Exception as e:
        elapsed = time.time() - start_time
        logger.error(f"ASR 转写失败 | 耗时: {elapsed:.2f}s | 错误: {e}", exc_info=True)
        raise
