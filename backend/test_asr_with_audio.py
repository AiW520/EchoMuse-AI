#!/usr/bin/env python3
"""测试豆包ASR服务，使用包含实际语音的WAV文件"""

import asyncio
import wave
import struct
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

from app.services.doubao_asr_client import transcribe_file, FullClientRequest, AudioConfig


def generate_sine_wave(frequency=440, duration=1.0, sample_rate=16000, amplitude=0.5):
    """生成正弦波音频数据"""
    import math
    num_samples = int(sample_rate * duration)
    data = []
    for i in range(num_samples):
        t = i / sample_rate
        sample = amplitude * math.sin(2 * math.pi * frequency * t)
        # 转换为16位PCM
        data.append(struct.pack('<h', int(sample * 32767)))
    return b''.join(data)


def create_test_wav(file_path, duration=2.0):
    """创建包含语音的测试WAV文件"""
    sample_rate = 16000
    channels = 1
    sample_width = 2  # 16位
    
    # 生成一些音频数据（模拟人声频率范围的正弦波）
    audio_data = generate_sine_wave(800, duration=0.5) + \
                 generate_sine_wave(1000, duration=0.5) + \
                 generate_sine_wave(600, duration=0.5) + \
                 generate_sine_wave(1200, duration=0.5)
    
    with wave.open(file_path, 'wb') as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data)
    
    print(f"Created test WAV with audio: {file_path}")


async def main():
    test_wav = "test_audio.wav"
    create_test_wav(test_wav)
    
    config = FullClientRequest(
        audio=AudioConfig(
            format="pcm",
            rate=16000,
            bits=16,
            channel=1,
        )
    )
    
    print(f"Testing ASR with file: {test_wav}")
    
    try:
        result = await transcribe_file(test_wav, config=config)
        print(f"ASR Result: {result}")
        print(f"Text: {result.text}")
    except Exception as e:
        print(f"ASR Error: {e}")


if __name__ == "__main__":
    asyncio.run(main())
