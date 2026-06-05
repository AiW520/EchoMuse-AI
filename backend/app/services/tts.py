"""TTS 语音合成服务 —— 豆包语音（主）+ Edge-TTS（回退）。

为 NOVA 提供自然流畅的中文女声语音。
"""
from __future__ import annotations

import asyncio
import os
import platform
import tempfile
import uuid
from pathlib import Path

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "nova_tts"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
MAX_TTS_TEXT_LENGTH = 1200
TTS_SYNTH_CONCURRENCY = 2
_tts_semaphore = asyncio.Semaphore(TTS_SYNTH_CONCURRENCY)
SAPI_TTS_CONCURRENCY = 1
_sapi_semaphore = asyncio.Semaphore(SAPI_TTS_CONCURRENCY)

# ─────────────────────── 豆包 TTS 语音角色 ───────────────────────

# 豆包语音支持的音色
DOUBAO_VOICES: dict[str, dict] = {
    "gentle": {
        "voice_type": "BV700_streaming",
        "label": "温柔女声",
        "speed": 0.95,
        "pitch": 0.0,
    },
    "bright": {
        "voice_type": "zh_female_shuangkuaixinge_emo_v2",
        "label": "明亮女声",
        "speed": 1.0,
        "pitch": 0.0,
    },
    "soft": {
        "voice_type": "BV406_streaming",
        "label": "软萌女声",
        "speed": 0.9,
        "pitch": 0.05,
    },
    "companion": {
        "voice_type": "BV700_streaming",
        "label": "陪伴模式",
        "speed": 0.85,
        "pitch": 0.0,
    },
}

DEFAULT_VOICE = "gentle"

# Edge-TTS 回退语音
EDGE_VOICES: dict[str, dict] = {
    "gentle":    {"voice": "zh-CN-XiaoxiaoNeural",  "rate": "-8%",  "pitch": "+2Hz",  "label": "温柔少女"},
    "bright":    {"voice": "zh-CN-XiaoyiNeural",     "rate": "+0%",  "pitch": "+0Hz",  "label": "明亮少女"},
    "soft":      {"voice": "zh-CN-XiaochenNeural",   "rate": "-5%",  "pitch": "-2Hz",  "label": "软萌少女"},
    "companion": {"voice": "zh-CN-XiaoxiaoNeural",   "rate": "-12%", "pitch": "+0Hz",  "label": "陪伴模式"},
}


def _get_doubao_voice(mode: str) -> dict:
    return DOUBAO_VOICES.get(mode, DOUBAO_VOICES[DEFAULT_VOICE])


def _get_edge_voice(mode: str) -> dict:
    return EDGE_VOICES.get(mode, EDGE_VOICES[DEFAULT_VOICE])


def _apply_voice_adjustments(voice_cfg: dict, rate: float | None = None, pitch: float | None = None) -> dict:
    cfg = dict(voice_cfg)
    if rate is not None:
        safe_rate = max(0.5, min(rate, 1.5))
        if "speed" in cfg:
            cfg["speed"] = max(0.5, min(cfg.get("speed", 1.0) * safe_rate, 1.5))
        else:
            cfg["rate"] = f"{int((safe_rate - 1.0) * 100):+d}%"
    if pitch is not None:
        safe_pitch = max(0.5, min(pitch, 1.5))
        if "pitch" in cfg and isinstance(cfg.get("pitch"), (int, float)):
            cfg["pitch"] = max(-0.5, min(cfg.get("pitch", 0.0) + (safe_pitch - 1.0), 0.5))
        else:
            cfg["pitch"] = f"{int((safe_pitch - 1.0) * 10):+d}Hz"
    return cfg


# ─────────────────────── 豆包 TTS ───────────────────────

async def _doubao_tts(text: str, voice_cfg: dict) -> bytes | None:
    """调用豆包语音 TTS 合成。

    尝试多种请求格式适配豆包 API：
      格式 A: Volcengine TTS v1 (app/audio/request)
      格式 B: 简化 Bearer 直传
    """
    api_key = settings.DOUBAO_API_KEY
    if not api_key:
        return None

    url = "https://openspeech.bytedance.com/api/v1/tts"
    headers = {
        "Authorization": f"Bearer; {api_key}",
        "Content-Type": "application/json",
    }
    reqid = uuid.uuid4().hex[:16]

    # ── 格式 A：标准 Volcengine TTS v1 ──
    body_a = {
        "app": {
            "appid": settings.VOLC_APP_ID or "6a16f1c0d2f03b01735afdc1",
            "token": api_key,
            "cluster": "volcano_tts",
        },
        "user": {"uid": "echomuse_nova"},
        "audio": {
            "voice_type": voice_cfg["voice_type"],
            "encoding": "mp3",
            "rate": 24000,
            "speed_ratio": voice_cfg.get("speed", 1.0),
            "volume_ratio": 1.0,
            "pitch_ratio": voice_cfg.get("pitch", 0.0),
        },
        "request": {
            "reqid": reqid,
            "text": text,
            "text_type": "plain",
            "operation": "query",
        },
    }

    # ── 格式 B：简化格式（备选）──
    body_b = {
        "text": text,
        "voice_type": voice_cfg["voice_type"],
        "encoding": "mp3",
        "speed_ratio": voice_cfg.get("speed", 1.0),
        "pitch_ratio": voice_cfg.get("pitch", 0.0),
    }

    for attempt, body in enumerate([body_a, body_b], 1):
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(url, json=body, headers=headers)
                if resp.status_code == 200 and resp.content and len(resp.content) > 100:
                    logger.info("豆包 TTS ✅ | voice=%s fmt=%s size=%d",
                                voice_cfg["label"], "A" if attempt == 1 else "B", len(resp.content))
                    return resp.content
                else:
                    logger.debug("豆包 TTS 格式%s 失败: HTTP %d", attempt, resp.status_code)
        except Exception as e:
            logger.debug("豆包 TTS 格式%s 异常: %s", attempt, str(e))

    logger.warning("豆包 TTS 所有格式均失败，将回退到 Edge-TTS")
    return None


# ─────────────────────── Edge-TTS 回退 ───────────────────────

async def _edge_tts(text: str, voice_cfg: dict) -> bytes | None:
    """Edge-TTS 回退合成。"""
    try:
        import edge_tts

        communicate = edge_tts.Communicate(
            text,
            voice=voice_cfg["voice"],
            rate=voice_cfg["rate"],
            pitch=voice_cfg["pitch"],
        )
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])

        if not chunks:
            logger.warning("Edge-TTS 返回空音频")
            return None

        audio = b"".join(chunks)
        logger.info("Edge-TTS ✅ | voice=%s size=%d", voice_cfg["label"], len(audio))
        return audio
    except ImportError:
        logger.warning("edge-tts 未安装")
        return None
    except Exception:
        logger.exception("Edge-TTS 合成失败")
        return None


async def windows_sapi_tts(text: str, rate: float | None = None) -> bytes | None:
    """Windows 本地 SAPI 兜底合成，网络 TTS 不可用时仍返回 WAV 音频。"""
    if platform.system().lower() != "windows":
        return None

    fd, output_path = tempfile.mkstemp(prefix="echomuse_tts_", suffix=".wav")
    os.close(fd)
    script = r"""
Add-Type -AssemblyName System.Speech
$text = $env:ECHOMUSE_TTS_TEXT
$out = $env:ECHOMUSE_TTS_OUTPUT
$rate = [int]$env:ECHOMUSE_TTS_RATE
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  $voice = $synth.GetInstalledVoices() |
    Where-Object {
      $_.Enabled -and (
        $_.VoiceInfo.Culture.Name -like 'zh*' -or
        $_.VoiceInfo.Name -match 'Chinese|Huihui|Kangkang|Yaoyao'
      )
    } |
    Select-Object -First 1
  if ($voice) { $synth.SelectVoice($voice.VoiceInfo.Name) }
} catch {}
$synth.Rate = $rate
$synth.SetOutputToWaveFile($out)
$synth.Speak($text)
$synth.Dispose()
"""
    safe_rate = max(0.5, min(rate or 1.0, 1.5))
    sapi_rate = str(max(-10, min(10, int((safe_rate - 1.0) * 10))))
    env = os.environ.copy()
    env.update({
        "ECHOMUSE_TTS_TEXT": text,
        "ECHOMUSE_TTS_OUTPUT": output_path,
        "ECHOMUSE_TTS_RATE": sapi_rate,
    })

    try:
      async with _sapi_semaphore:
        proc = await asyncio.create_subprocess_exec(
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        _stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=12)
        if proc.returncode != 0:
            logger.warning("Windows SAPI TTS 失败 | code=%s err=%s", proc.returncode, stderr.decode(errors="ignore")[:300])
            return None
        audio = await asyncio.to_thread(Path(output_path).read_bytes)
        if len(audio) <= 1024:
            logger.warning("Windows SAPI TTS 返回空音频")
            return None
        logger.info("Windows SAPI TTS ✅ | size=%d", len(audio))
        return audio
    except Exception:
        logger.exception("Windows SAPI TTS 合成失败")
        return None
    finally:
        try:
            Path(output_path).unlink(missing_ok=True)
        except Exception:
            pass


# ─────────────────────── 统一入口 ───────────────────────

async def synthesize(text: str, mode: str = "casual", rate: float | None = None, pitch: float | None = None) -> bytes:
    """文本 → 语音（豆包优先，Edge-TTS 回退）。

    Args:
        text: 待合成的中文文本
        mode: NOVA 模式（companion/creative/tech/casual）

    Returns:
        mp3 音频字节
    """
    clean = _clean_for_tts(text)
    if not clean:
        return b""
    if len(clean) > MAX_TTS_TEXT_LENGTH:
        clean = clean[:MAX_TTS_TEXT_LENGTH] + "。后续内容请在页面查看。"

    logger.info("TTS 合成 | mode=%s len=%d text=%.40s...", mode, len(clean), clean)

    async with _tts_semaphore:
        # 1) 尝试豆包 TTS
        doubao_cfg = _apply_voice_adjustments(_get_doubao_voice(mode), rate, pitch)
        result = await _doubao_tts(clean, doubao_cfg)
        if result:
            return result

        # 2) 回退 Edge-TTS
        edge_cfg = _apply_voice_adjustments(_get_edge_voice(mode), rate, pitch)
        result = await _edge_tts(clean, edge_cfg)
        if result:
            return result

        # 3) Windows 本地离线兜底
        result = await windows_sapi_tts(clean, rate)
        if result:
            return result

    return b""


def _save_to_disk(audio: bytes) -> None:
    """保存音频到磁盘供后续复用。"""
    try:
        file_id = uuid.uuid4().hex[:12]
        filepath = AUDIO_DIR / f"{file_id}.mp3"
        filepath.write_bytes(audio)
    except Exception:
        pass


# ─────────────────────── 文本清理 ───────────────────────

def _clean_for_tts(text: str) -> str:
    """清理文本使其适合 TTS 朗读。"""
    import re

    # Markdown 清理
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'^#+\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[\s]*[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+[.)]\s*', '', text, flags=re.MULTILINE)
    text = text.replace('\\', '')
    text = re.sub(r'[🔴🟡🟢✅❌⚠💡🎯📝🖼🎙✍💾🎬🎧💼✨🌟💢💰🚀⚙🎨🔥🔮📱]', '', text)
    text = re.sub(r'\n{2,}', '\n', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)
    text = text.strip()
    if text and text[-1] not in '。！？…~）)':
        text += '。'
    return text


# ─────────────────────── 语音列表 ───────────────────────

def list_voices() -> list[dict]:
    """列出可用语音角色（豆包 + Edge-TTS 合并）。"""
    primary = "doubao" if settings.DOUBAO_API_KEY else "edge"
    voices = []
    for key in DOUBAO_VOICES:
        voices.append({
            "id": key,
            "voice": DOUBAO_VOICES[key]["voice_type"],
            "label": DOUBAO_VOICES[key]["label"],
            "speed": DOUBAO_VOICES[key].get("speed", 1.0),
            "engine": primary,
        })
    return voices
