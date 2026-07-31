"""测试新的豆包端到端实时语音大模型连接"""
import asyncio
import os
import websockets
import struct
import json

# 新配置
APP_ID = os.getenv("DOUBAO_REALTIME_APP_ID", "")
ACCESS_KEY = os.getenv("DOUBAO_REALTIME_ACCESS_KEY", "")
RESOURCE_ID = "volc.speech.dialog"
APP_KEY = os.getenv("DOUBAO_REALTIME_APP_KEY", "")
WS_URL = "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"

async def test_connection():
    print("Testing new Doubao real-time voice model connection...")
    print("APP_ID:", APP_ID)
    print("ACCESS_KEY:", ACCESS_KEY[:10] + "...")
    
    headers = {
        "X-Api-App-ID": APP_ID,
        "X-Api-Access-Key": ACCESS_KEY,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-App-Key": APP_KEY,
        "X-Api-Connect-Id": "test-new-connection",
    }
    
    try:
        async with websockets.connect(WS_URL, additional_headers=headers) as ws:
            print("SUCCESS: WebSocket connection established!")
            
            # Build StartConnection message
            connect_id = "test-new-connection"
            payload = {
                "connect_id": connect_id,
                "version": "1.0.0"
            }
            
            payload_bytes = json.dumps(payload).encode('utf-8')
            header = struct.pack('>BBBB', 0x11, 0x50, 0x10, 0x00)
            frame = header + struct.pack('>I', len(payload_bytes)) + payload_bytes
            
            await ws.send(frame)
            print("StartConnection message sent")
            
            # Receive response
            response = await asyncio.wait_for(ws.recv(), timeout=10.0)
            print("SUCCESS: Received response:", len(response), "bytes")
            print("Response header:", response[:8].hex())
            
            # Try to decode the response
            if len(response) > 8:
                payload_size = struct.unpack('>I', response[4:8])[0]
                payload_data = response[8:8+payload_size]
                try:
                    payload_json = json.loads(payload_data.decode('utf-8'))
                    print("Decoded payload:", payload_json)
                except:
                    print("Payload is binary data")
            
    except Exception as e:
        print("ERROR:", type(e).__name__, "-", str(e))
        return False
    
    return True

if __name__ == "__main__":
    success = asyncio.run(test_connection())
    if success:
        print("\n✅ NEW CONNECTION TEST PASSED!")
    else:
        print("\n❌ NEW CONNECTION TEST FAILED")
