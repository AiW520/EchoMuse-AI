#!/usr/bin/env python3
"""调试 decode_message 函数的测试."""

import struct
import json


def encode_message(message_type: int, payload: bytes, is_last: bool = False, sequence = None) -> bytes:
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
    print(f"decode_message called with {len(data)} bytes: {data.hex()}")
    if len(data) < 4:
        print("Too short")
        return None
    
    byte0 = data[0]
    version = (byte0 >> 4) & 0x0F
    header_size = byte0 & 0x0F
    
    byte1 = data[1]
    message_type = (byte1 >> 4) & 0x0F
    flags = byte1 & 0x0F
    byte2 = data[2]
    serialization = byte2 & 0x0F
    compression = (byte2 >> 4) & 0x0F
    
    has_sequence = flags & 0x01
    print(f"version={version}, header_size={header_size}, message_type={message_type}, flags={flags}, has_sequence={has_sequence}")
    
    base_header = 4
    sequence_size = 4 if has_sequence else 0
    payload_size_offset = base_header + sequence_size
    
    if len(data) < payload_size_offset + 4:
        print(f"Not enough data for payload size, need {payload_size_offset + 4} bytes, got {len(data)}")
        return None
    
    payload_size = struct.unpack(">I", data[payload_size_offset : payload_size_offset + 4])[0]
    print(f"payload_size: {payload_size}")
    
    payload_start = payload_size_offset + 4
    payload_end = payload_start + payload_size
    
    if len(data) < payload_end:
        print(f"Not enough payload data, need {payload_end} bytes, got {len(data)}")
        return None
    
    payload = data[payload_start:payload_end]
    print(f"payload: {len(payload)} bytes")
    print(f"payload hex: {payload.hex()}")
    
    if serialization == 0x01:
        try:
            result = json.loads(payload.decode('utf-8'))
            print(f"JSON decoded: {result}")
            return result
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            return payload
    return payload


def main():
    # 测试第一个接收到的原始消息 hex:
    hex1 = "11901000000000487b22726573756c74223a7b226164646974696f6e73223a7b226c6f675f6964223a2232303236303630343132343430353744324530414134463241363944374536334443227d7d7d"
    data1 = bytes.fromhex(hex1)
    print("\n--- Testing 1st message:")
    result = decode_message(data1)
    print(f"Result: {result}")
    if isinstance(result, dict):
        print("Payload is dict")
    elif result is not None:
        print(f"Payload decode: {result.decode('utf-8', errors='ignore')}")
    
    hex2 = "1193100000000001000000677b22617564696f5f696e666f223a7b226475726174696f6e223a313030307d2c22726573756c74223a7b226164646974696f6e73223a7b226c6f675f6964223a2232303236303630343132343430353744324530414134463241363944374536334443227d7d7d"
    data2 = bytes.fromhex(hex2)
    print("\n--- Testing 2nd message:")
    result2 = decode_message(data2)
    print(f"Result: {result2}")


if __name__ == "__main__":
    main()
