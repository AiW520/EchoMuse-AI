"""豆包 Realtime API 二进制协议编解码。

协议格式（基于官方文档 2.2 节）:

┌──────┬──────┬──────┬──────┬──────────┬──────────┐
│ Byte0│ Byte1│ Byte2│ Byte3│ Optional │ Payload  │
├──────┴──────┴──────┴──────┴──────────┴──────────┤
│  [Protocol(4) | HeaderSize(4)]                 │
│  [MessageType(4) | Flags(4)]                   │
│  [Serialization(4) | Compression(4)]            │
│  [Reserved (8)]                                │
│  Optional: event(4) | seq(4) | session_id +    │
│  PayloadSize(4) + Payload(N)                   │
└────────────────────────────────────────────────┘
"""

import struct
import uuid
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional


# ── 枚举 ──

class MsgType(IntEnum):
    FULL_CLIENT = 0b0001   # 客户端文本事件（JSON payload）
    AUDIO_CLIENT = 0b0010  # 客户端音频数据（二进制 payload）
    FULL_SERVER = 0b1001   # 服务端文本事件（JSON payload）
    AUDIO_SERVER = 0b1010  # 服务端音频数据（二进制 payload）
    ERROR        = 0b1111  # 错误帧


class SerialMethod(IntEnum):
    RAW  = 0b0000
    JSON = 0b0001


class CompressMethod(IntEnum):
    NONE = 0b0000
    GZIP = 0b0001


# ── 标志位 ──

FLAG_EVENT   = 0b0100  # 携带 event 字段
FLAG_SEQ     = 0b0001  # 携带 sequence number
FLAG_NEG_SEQ = 0b0011  # 最后一个负数序号

PROTOCOL_VERSION = 1
HEADER_SIZE      = 1  # 协议规定的值，非实际字节数


# 客户端事件 ID
CLIENT_EVENT = {
    "StartConnection":  1,
    "FinishConnection": 2,
    "StartSession":     100,
    "FinishSession":    102,
    "TaskRequest":      200,
    "ClientInterrupt":  210,
    "SayHello":         300,
    "EndASR":           400,
    "ChatTextQuery":    501,
    "ChatRAGText":      502,
}

# 服务端事件 ID → 名称
SERVER_EVENT = {
    50:  "ConnectionStarted",
    51:  "ConnectionFailed",
    101: "SessionCreated",
    103: "SessionFinished",
    350: "ASRInfo",
    351: "ASRResponse",
    352: "ASREnded",
    450: "TTSResponse",
    451: "TTSSentenceStart",
    452: "TTSSentenceEnd",
    453: "TTSEnded",
    550: "ChatQueryText",
    552: "AudioQueryText",
    553: "ChatTextQueryConfirmed",
}


# ── 数据类 ──

@dataclass
class Frame:
    msg_type: int
    flags: int = 0
    serial: int = SerialMethod.RAW
    compress: int = CompressMethod.NONE
    event: Optional[int] = None
    seq: Optional[int] = None
    session_id: str = ""
    payload: bytes = b""

    @property
    def is_client_json(self) -> bool:
        return self.msg_type == MsgType.FULL_CLIENT

    @property
    def is_client_audio(self) -> bool:
        return self.msg_type == MsgType.AUDIO_CLIENT

    @property
    def is_server_json(self) -> bool:
        return self.msg_type == MsgType.FULL_SERVER

    @property
    def is_server_audio(self) -> bool:
        return self.msg_type == MsgType.AUDIO_SERVER

    @property
    def is_error(self) -> bool:
        return self.msg_type == MsgType.ERROR


# ══════════════════════════════════════════════════
#  编码（客户端）
# ══════════════════════════════════════════════════

def encode_header(msg_type: int, flags: int, serial: int = SerialMethod.RAW, compress: int = CompressMethod.NONE) -> bytes:
    """编码 4 字节 header。"""
    b0 = (PROTOCOL_VERSION << 4) | HEADER_SIZE
    b1 = (msg_type << 4) | flags
    b2 = (serial << 4) | compress
    b3 = 0  # reserved
    return struct.pack(">BBBB", b0, b1, b2, b3)


def encode_event_json(event_id: int, session_id: str, json_payload: dict) -> bytes:
    """编码带 event + session id 的 JSON 事件帧。

    格式: header(4) + event(4) + session_id_size(4) + session_id(N) + payload_size(4) + payload(N)
    """
    import json
    js = json.dumps(json_payload, ensure_ascii=False).encode("utf-8")
    flags = FLAG_EVENT  # 携带 event

    header = encode_header(MsgType.FULL_CLIENT, flags, SerialMethod.JSON, CompressMethod.NONE)
    event_bytes = struct.pack(">I", event_id)
    payload_size = struct.pack(">I", len(js))

    if session_id:
        sid_bytes = session_id.encode("utf-8")
        sid_size = struct.pack(">I", len(sid_bytes))
        return header + event_bytes + sid_size + sid_bytes + payload_size + js
    else:
        return header + event_bytes + payload_size + js


def encode_audio(payload: bytes, seq: Optional[int] = None) -> bytes:
    """编码客户端音频帧。

    格式: header(4) + [seq(4)] + payload_size(4) + payload(N)
    """
    flags = 0
    extra = b""
    if seq is not None:
        flags |= FLAG_SEQ
        extra = struct.pack(">i", seq)

    header = encode_header(MsgType.AUDIO_CLIENT, flags, SerialMethod.RAW, CompressMethod.NONE)
    size = struct.pack(">I", len(payload))
    return header + extra + size + payload


def encode_start_connection(connect_id: str = "") -> bytes:
    """编码 StartConnection 事件 (event=1)。
    
    测试验证成功的格式: 
    header(4) + event(4) + payload_size(4) + payload(N)
    
    StartConnection 不需要携带 connect_id。
    """
    import json
    js = b"{}"
    flags = FLAG_EVENT
    
    header = encode_header(MsgType.FULL_CLIENT, flags, SerialMethod.JSON, CompressMethod.NONE)
    event_bytes = struct.pack(">I", CLIENT_EVENT["StartConnection"])
    payload_size = struct.pack(">I", len(js))
    
    return header + event_bytes + payload_size + js


def encode_start_session(session_id: str, dialog_config: dict) -> bytes:
    """编码 StartSession 事件 (event=100)。"""
    return encode_event_json(CLIENT_EVENT["StartSession"], session_id, {"dialog": dialog_config})


def encode_finish_session(session_id: str) -> bytes:
    """编码 FinishSession 事件 (event=102)。"""
    return encode_event_json(CLIENT_EVENT["FinishSession"], session_id, {})


def encode_finish_connection() -> bytes:
    """编码 FinishConnection 事件 (event=2)。"""
    sid = str(uuid.uuid4())
    return encode_event_json(CLIENT_EVENT["FinishConnection"], sid, {})


def encode_interrupt(session_id: str) -> bytes:
    """编码 ClientInterrupt 事件 (event=210)。"""
    return encode_event_json(CLIENT_EVENT["ClientInterrupt"], session_id, {})


def encode_end_asr(session_id: str) -> bytes:
    """编码 EndASR 事件 (event=400) — push_to_talk 模式的结束信号。"""
    return encode_event_json(CLIENT_EVENT["EndASR"], session_id, {})


def encode_say_hello(session_id: str, content: str) -> bytes:
    """编码 SayHello 事件 (event=300) — 开场白/问候语。"""
    return encode_event_json(CLIENT_EVENT["SayHello"], session_id, {
        "content": content,
    })


def encode_text_query(session_id: str, content: str) -> bytes:
    """编码 ChatTextQuery 事件 (event=501) — 文本查询触发语音回复。"""
    return encode_event_json(CLIENT_EVENT["ChatTextQuery"], session_id, {
        "content": content,
    })


# ══════════════════════════════════════════════════
#  解码（服务端响应）
# ══════════════════════════════════════════════════

class DecodeError(Exception):
    pass


def decode_frame(data: bytes) -> Frame:
    """解码任意帧，返回 Frame 对象。"""
    if len(data) < 4:
        raise DecodeError(f"帧太短: {len(data)} 字节")

    b0, b1, b2, b3 = struct.unpack_from(">BBBB", data, 0)
    protocol = (b0 >> 4) & 0x0F
    _hdr_size = b0 & 0x0F
    msg_type = (b1 >> 4) & 0x0F
    flags    = b1 & 0x0F
    serial   = (b2 >> 4) & 0x0F
    compress = b2 & 0x0F

    offset = 4
    event: Optional[int] = None
    seq: Optional[int] = None
    session_id = ""

    # 错误帧携带 error code
    if msg_type == MsgType.ERROR:
        if len(data) >= 8:
            code = struct.unpack_from(">I", data, offset)[0]
            offset += 4
        else:
            code = 0

    # event 字段
    if flags & FLAG_EVENT:
        if offset + 4 > len(data):
            raise DecodeError("缺少 event 字段")
        event = struct.unpack_from(">I", data, offset)[0]
        offset += 4

    # sequence 字段
    if flags & FLAG_SEQ or flags & FLAG_NEG_SEQ:
        if offset + 4 > len(data):
            raise DecodeError("缺少 sequence 字段")
        seq = struct.unpack_from(">i", data, offset)[0]
        offset += 4

    # 读取 payload
    if offset + 4 > len(data):
        raise DecodeError("缺少 payload size")
    payload_size = struct.unpack_from(">I", data, offset)[0]
    offset += 4

    payload_start = offset
    payload_end = offset + payload_size
    if payload_end > len(data):
        raise DecodeError(f"payload 不完整: 需要 {payload_size} 字节，实际剩余 {len(data) - offset}")
    full_payload = data[payload_start:payload_end]
    
    # 现在解析 full_payload，服务端格式: [session_id_size(4) + session_id(N)] + [json_payload]
    json_payload = full_payload
    if len(full_payload) >= 4:
        try:
            # 尝试解析前面的部分是否为 session_id
            potential_sid_size = struct.unpack_from(">I", full_payload, 0)[0]
            if potential_sid_size > 0 and potential_sid_size < 100 and 4 + potential_sid_size < len(full_payload):
                # 看起来有 session_id
                session_id = full_payload[4:4 + potential_sid_size].decode("utf-8")
                # 剩余的就是实际的 JSON payload
                json_payload = full_payload[4 + potential_sid_size:]
        except:
            pass
    
    payload = json_payload

    return Frame(
        msg_type=msg_type,
        flags=flags,
        serial=serial,
        compress=compress,
        event=event,
        seq=seq,
        session_id=session_id,
        payload=payload,
    )


def frame_to_json(frame: Frame) -> Optional[dict]:
    """将 Frame 的 payload 解析为 JSON。"""
    import json
    if frame.serial == SerialMethod.JSON and frame.payload:
        try:
            return json.loads(frame.payload.decode("utf-8"))
        except json.JSONDecodeError:
            # 尝试处理多个 JSON 对象（用换行或空格分隔）
            payload_str = frame.payload.decode("utf-8")
            # 尝试用换行分割
            parts = payload_str.strip().split('\n')
            for part in parts:
                part = part.strip()
                if part:
                    try:
                        return json.loads(part)
                    except:
                        continue
            # 尝试用空格分割
            parts = payload_str.strip().split()
            for part in parts:
                part = part.strip()
                if part:
                    try:
                        return json.loads(part)
                    except:
                        continue
            return None
    return None