"""测试豆包实时语音 API 连接。"""
import asyncio
import os
import websockets
import json
import struct
import uuid

DOUBAO_APP_ID = os.getenv("DOUBAO_REALTIME_APP_ID", "")
DOUBAO_ACCESS_KEY = os.getenv("DOUBAO_REALTIME_ACCESS_KEY", "")
DOUBAO_SECRET_KEY = os.getenv("DOUBAO_REALTIME_APP_KEY", "")
DOUBAO_RESOURCE_ID = "volc.speech.dialog"
DOUBAO_APP_KEY = os.getenv("DOUBAO_REALTIME_APP_KEY", "")
DOUBAO_WS_URL = "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"

def encode_v1_protocol(event_id, payload, session_id=None, connect_id=None):
    """按照文档规范编码V1协议消息
    
    格式: header(4) + event(4) + body_size(4) + body(N)
    
    其中 body = id_size(4) + id(N) + payload_size(4) + payload(N)
    """
    b0 = (1 << 4) | 1  # protocol=1, header_size=1
    b1 = (1 << 4) | 4  # msg_type=FULL_CLIENT=1, flags=FLAG_EVENT=4
    b2 = (1 << 4) | 0  # serialization=JSON=1, compression=NONE=0
    b3 = 0
    header = struct.pack(">BBBB", b0, b1, b2, b3)
    event_bytes = struct.pack(">I", event_id)
    
    # 构建 body
    if isinstance(payload, dict):
        payload_bytes = json.dumps(payload).encode("utf-8")
    else:
        payload_bytes = payload
    
    if connect_id:
        cid_bytes = connect_id.encode("utf-8")
        cid_size = struct.pack(">I", len(cid_bytes))
        body = cid_size + cid_bytes + struct.pack(">I", len(payload_bytes)) + payload_bytes
    elif session_id:
        sid_bytes = session_id.encode("utf-8")
        sid_size = struct.pack(">I", len(sid_bytes))
        body = sid_size + sid_bytes + struct.pack(">I", len(payload_bytes)) + payload_bytes
    else:
        body = struct.pack(">I", len(payload_bytes)) + payload_bytes
    
    body_size = struct.pack(">I", len(body))
    
    return header + event_bytes + body_size + body

async def test_full_connection():
    connect_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())[:20]
    
    print(f"Connect ID: {connect_id}")
    print(f"Session ID: {session_id}")
    
    headers = {
        "X-Api-App-ID": DOUBAO_APP_ID,
        "X-Api-Access-Key": DOUBAO_ACCESS_KEY,
        "X-Api-Resource-Id": DOUBAO_RESOURCE_ID,
        "X-Api-App-Key": DOUBAO_APP_KEY,
        "X-Api-Connect-Id": connect_id,
    }
    
    print(f"\n连接到: {DOUBAO_WS_URL}")
    try:
        async with websockets.connect(DOUBAO_WS_URL, extra_headers=headers) as ws:
            print("WebSocket 连接成功！")
            
            # Step 1: StartConnection - 使用成功的二进制协议格式
            print("\n=== Step 1: StartConnection ===")
            # 成功的格式: header(4) + event(4) + payload_size(4) + payload(2) = 14 bytes
            # 不带 connect_id
            b0 = (1 << 4) | 1  # protocol=1, header_size=1
            b1 = (1 << 4) | 4  # msg_type=FULL_CLIENT=1, flags=FLAG_EVENT=4
            b2 = (1 << 4) | 0  # serialization=JSON=1, compression=NONE=0
            b3 = 0
            header = struct.pack(">BBBB", b0, b1, b2, b3)
            event_bytes = struct.pack(">I", 1)  # StartConnection
            payload = b"{}"
            payload_size = struct.pack(">I", len(payload))
            message = header + event_bytes + payload_size + payload
            print(f"发送二进制协议 (len={len(message)})")
            print(f"十六进制: {message.hex()}")
            await ws.send(message)
            
            response = await asyncio.wait_for(ws.recv(), timeout=5.0)
            print(f"收到响应 (len={len(response)})")
            print(f"响应十六进制: {response.hex()}")
            
            if len(response) >= 4:
                b0 = response[0]
                b1 = response[1]
                protocol = (b0 >> 4) & 0x0F
                msg_type = (b1 >> 4) & 0x0F
                flags = b1 & 0x0F
                
                print(f"Protocol: {protocol}, MsgType: {msg_type}, Flags: {flags}")
                
                if msg_type == 15:  # ERROR
                    print("错误帧！")
                    if len(response) >= 8:
                        error_code = struct.unpack(">I", response[4:8])[0]
                        print(f"错误码: {error_code}")
                    return
                
                offset = 4
                if flags & 4:
                    if len(response) >= offset + 4:
                        event_id = struct.unpack(">I", response[offset:offset+4])[0]
                        offset += 4
                        print(f"Event ID: {event_id}")
                
                if len(response) >= offset + 4:
                        payload_size = struct.unpack(">I", response[offset:offset+4])[0]
                        offset += 4
                        if len(response) >= offset + payload_size:
                            payload = response[offset:offset+payload_size]
                            try:
                                # 尝试解析为 JSON
                                payload_json = json.loads(payload.decode('utf-8'))
                                print(f"Payload JSON: {json.dumps(payload_json, ensure_ascii=False)}")
                            except:
                                print(f"Payload: {payload.decode('utf-8')}")
            
            # Step 2: StartSession - 使用正确格式: header + event + sid_size + sid + payload_size + payload
            print("\n=== Step 2: StartSession ===")
            payload_data = {
                "model": "1.2.1.1",
                "tts": {
                    "audio_config": {
                        "channel": 1,
                        "format": "pcm_s16le",
                        "sample_rate": 24000
                    },
                    "speaker": "zh_female_vv_jupiter_bigtts"
                },
                "asr": {
                    "audio_info": {
                        "format": "speech_opus",
                        "sample_rate": 16000,
                        "channel": 1
                    }
                },
                "dialog": {
                    "extra": {
                        "input_mod": "text"
                    }
                }
            }
            
            # 使用正确格式: header(4) + event(4) + sid_size(4) + sid(N) + payload_size(4) + payload
            b0 = (1 << 4) | 1
            b1 = (1 << 4) | 4
            b2 = (1 << 4) | 0
            b3 = 0
            header = struct.pack(">BBBB", b0, b1, b2, b3)
            event_bytes = struct.pack(">I", 100)  # StartSession
            
            sid_bytes = session_id.encode("utf-8")
            sid_size = struct.pack(">I", len(sid_bytes))
            
            payload_bytes = json.dumps(payload_data).encode("utf-8")
            payload_size = struct.pack(">I", len(payload_bytes))
            
            message = header + event_bytes + sid_size + sid_bytes + payload_size + payload_bytes
            print(f"发送 StartSession (len={len(message)})")
            await ws.send(message)
            
            response = await asyncio.wait_for(ws.recv(), timeout=10.0)
            print(f"收到响应 (len={len(response)})")
            
            if len(response) >= 4:
                b0 = response[0]
                b1 = response[1]
                msg_type = (b1 >> 4) & 0x0F
                flags = b1 & 0x0F
                
                offset = 4
                if flags & 4:
                    event_id = struct.unpack(">I", response[offset:offset+4])[0]
                    offset += 4
                    print(f"Event ID: {event_id}")
                
                payload_size = struct.unpack(">I", response[offset:offset+4])[0]
                offset += 4
                payload = response[offset:offset+payload_size]
                print(f"Payload: {payload.decode('utf-8')}")
            
            # Step 3: ChatTextQuery - 使用正确格式
            print("\n=== Step 3: ChatTextQuery ===")
            # 格式: header(4) + event(4) + sid_size(4) + sid(N) + payload_size(4) + payload
            b0 = (1 << 4) | 1
            b1 = (1 << 4) | 4
            b2 = (1 << 4) | 0
            b3 = 0
            header = struct.pack(">BBBB", b0, b1, b2, b3)
            event_bytes = struct.pack(">I", 501)  # ChatTextQuery
            
            sid_bytes = session_id.encode("utf-8")
            sid_size = struct.pack(">I", len(sid_bytes))
            
            payload_data = {"content": "你好，我想聊聊天"}
            payload_bytes = json.dumps(payload_data).encode("utf-8")
            payload_size = struct.pack(">I", len(payload_bytes))
            
            message = header + event_bytes + sid_size + sid_bytes + payload_size + payload_bytes
            print(f"发送 ChatTextQuery (len={len(message)})")
            await ws.send(message)
            
            print("等待响应...")
            while True:
                try:
                    response = await asyncio.wait_for(ws.recv(), timeout=15.0)
                    print(f"\n收到响应 (len={len(response)})")
                    
                    if len(response) >= 4:
                        b0 = response[0]
                        b1 = response[1]
                        msg_type = (b1 >> 4) & 0x0F
                        flags = b1 & 0x0F
                        b2 = response[2]
                        serial = (b2 >> 4) & 0x0F
                        
                        print(f"MsgType: {msg_type}, Flags: {flags}, Serial: {serial}")
                        
                        offset = 4
                        if flags & 4:
                            event_id = struct.unpack(">I", response[offset:offset+4])[0]
                            offset += 4
                            print(f"Event ID: {event_id}")
                        
                        payload_size = struct.unpack(">I", response[offset:offset+4])[0]
                        offset += 4
                        payload = response[offset:offset+payload_size]
                        
                        if serial == 1:  # JSON
                            try:
                                js = json.loads(payload.decode('utf-8'))
                                print(f"JSON Payload: {json.dumps(js, indent=2, ensure_ascii=False)}")
                            except:
                                print(f"Payload: {payload.decode('utf-8')}")
                        else:
                            print(f"Binary payload: {len(payload)} bytes")
                    
                    # 检查是否收到 TTSEnded (event 453)
                    if len(response) >= 8:
                        event_id = struct.unpack(">I", response[4:8])[0]
                        if event_id == 453:  # TTSEnded
                            print("\n收到 TTSEnded，测试完成！")
                            break
                    
                except asyncio.TimeoutError:
                    print("超时，结束测试")
                    break
            
            # Step 4: FinishSession
            print("\n=== Step 4: FinishSession ===")
            message = encode_v1_protocol(102, {}, session_id=session_id)
            print(f"发送 FinishSession (len={len(message)})")
            await ws.send(message)
            
            # Step 5: FinishConnection
            print("\n=== Step 5: FinishConnection ===")
            message = encode_v1_protocol(2, {}, connect_id=connect_id)
            print(f"发送 FinishConnection (len={len(message)})")
            await ws.send(message)
            
            print("\n✅ 完整测试完成！")
                
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_full_connection())
