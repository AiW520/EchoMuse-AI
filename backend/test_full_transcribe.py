#!/usr/bin/env python3
"""测试完整的转写流程"""

import asyncio
import wave
import struct
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

from app.services.transcribe import transcribe


def generate_sine_wave(frequency=440, duration=1.0, sample_rate=16000, amplitude=0.5):
    """生成正弦波音频数据"""
    import math
    num_samples = int(sample_rate * duration)
    data = []
    for i in range(num_samples):
        t = i / sample_rate
        sample = amplitude * math.sin(2 * math.pi * frequency * t)
        data.append(struct.pack('<h', int(sample * 32767)))
    return b''.join(data)


def create_test_wav(file_path, duration=2.0):
    """创建包含音频的测试WAV文件"""
    sample_rate = 16000
    channels = 1
    sample_width = 2
    
    audio_data = generate_sine_wave(800, duration=0.5) + \
                 generate_sine_wave(1000, duration=0.5) + \
                 generate_sine_wave(600, duration=0.5) + \
                 generate_sine_wave(1200, duration=0.5)
    
    with wave.open(file_path, 'wb') as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data)
    
    print(f"Created test WAV: {file_path}")


async def main():
    test_wav = "test_audio.wav"
    create_test_wav(test_wav)
    
    print(f"Testing full transcribe with file: {test_wav}")
    
    try:
        result = await transcribe(test_wav, file_size=0)
        print(f"\n=== 转写结果 ===")
        print(f"Source: {result.get('source')}")
        print(f"Text: {result.get('text')}")
        print(f"Segments: {len(result.get('segments', []))}")
        print(f"Duration: {result.get('duration')}")
    except Exception as e:
        print(f"\n转写错误: {e}")


if __name__ == "__main__":
    asyncio.run(main())
