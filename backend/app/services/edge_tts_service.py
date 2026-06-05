"""Edge-TTS 语音合成模块 —— 微软免费语音合成接口。"""
from __future__ import annotations

import asyncio
import os
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from app.core.logging import get_logger
from app.services.tts import windows_sapi_tts

logger = get_logger(__name__)

# 音频输出目录
AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "static" / "tts"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# 音色配置
VOICE_MAP = {
    "zh-CN-XiaoxiaoNeural": "年轻女声（默认）",
    "zh-CN-YunxiNeural": "男声",
    "zh-CN-XiaoyiNeural": "活泼女声",
    "zh-CN-YunjianNeural": "沉稳男声",
    "zh-CN-XiaochenNeural": "亲和女声",
}


def _rate_percent_to_float(rate: str) -> float:
    try:
        return 1.0 + int(rate.strip().replace("%", "")) / 100
    except Exception:
        return 1.0


class EdgeTTSService:
    """Edge-TTS 语音合成服务"""

    async def synthesize(
        self,
        text: str,
        voice: str = "zh-CN-XiaoxiaoNeural",
        output_path: Optional[str] = None,
        rate: str = "+10%",
    ) -> Optional[str]:
        """
        使用 Edge-TTS 将文本合成语音。

        Args:
            text: 要合成的文本
            voice: 音色名称
            output_path: 输出文件路径，不指定则自动生成
            rate: 语速调整，如 "+10%", "-5%"

        Returns:
            生成的音频文件路径，失败返回 None
        """
        if not text or not text.strip():
            logger.warning("Edge-TTS: 文本为空，跳过合成")
            return None

        try:
            import edge_tts
        except ImportError:
            logger.error("Edge-TTS 未安装，请执行: pip install edge-tts")
            return None

        if output_path is None:
            filename = f"{uuid.uuid4().hex}.mp3"
            output_path = str(AUDIO_DIR / filename)
        else:
            # 确保目录存在
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

        try:
            communicate = edge_tts.Communicate(
                text=text.strip(),
                voice=voice,
                rate=rate,
            )
            await communicate.save(output_path)

            logger.info(
                "Edge-TTS 合成成功 | voice=%s text_len=%d path=%s",
                voice, len(text), output_path,
            )
            return output_path

        except Exception as e:
            logger.exception("Edge-TTS 合成失败 | voice=%s error=%s", voice, str(e))
            fallback_audio = await windows_sapi_tts(text.strip(), _rate_percent_to_float(rate))
            if not fallback_audio:
                return None
            if output_path.lower().endswith(".mp3"):
                output_path = output_path[:-4] + ".wav"
            await asyncio.to_thread(Path(output_path).write_bytes, fallback_audio)
            logger.info("Windows SAPI 兜底合成成功 | path=%s", output_path)
            return output_path

    async def synthesize_stream(
        self,
        text: str,
        voice: str = "zh-CN-XiaoxiaoNeural",
        rate: str = "+10%",
    ) -> Optional[bytes]:
        """
        流式合成音频（返回 bytes，用于 WebSocket 推送）。

        Returns:
            音频数据 bytes，失败返回 None
        """
        if not text or not text.strip():
            return None

        try:
            import edge_tts
        except ImportError:
            logger.error("Edge-TTS 未安装")
            return None

        try:
            communicate = edge_tts.Communicate(
                text=text.strip(),
                voice=voice,
                rate=rate,
            )

            # 收集所有音频块
            chunks = []
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    chunks.append(chunk["data"])

            if not chunks:
                logger.warning("Edge-TTS: 流式合成无音频数据")
                return None

            audio_data = b"".join(chunks)
            logger.info(
                "Edge-TTS 流式合成成功 | voice=%s size=%d",
                voice, len(audio_data),
            )
            return audio_data

        except Exception as e:
            logger.exception("Edge-TTS 流式合成失败 | error=%s", str(e))
            return await windows_sapi_tts(text.strip(), _rate_percent_to_float(rate))

    def get_available_voices(self) -> dict:
        """获取可用音色列表。"""
        return VOICE_MAP

    def get_audio_url(self, file_path: str) -> str:
        """获取音频文件的 HTTP 访问 URL。"""
        if not file_path:
            return ""
        # 相对路径转为 URL
        filename = os.path.basename(file_path)
        return f"/static/tts/{filename}"


# 全局单例
edge_tts_service = EdgeTTSService()
