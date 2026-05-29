"""AI 场景理解服务 —— 融合位置·天气·POI·时间，AI 主动推荐创作内容。"""
from __future__ import annotations

import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

from app.core.logging import get_logger
from app.services.llm import llm
from app.services.amap_service import amap

logger = get_logger(__name__)

SCENE_SYSTEM_PROMPT = """你是一位顶级 AI 场景创作助手，拥有敏锐的现实世界感知能力和顶级的创作才华。

你将收到用户的「现实场景数据」，包含：
1. 当前地点
2. 周边环境 (POI)
3. 当前天气
4. 当前时间
5. 用户语音输入（可选）

请根据以上信息，理解用户此刻所处的真实场景，然后生成以下内容（以 JSON 格式返回）：

{
  "scene_summary": "对当前场景的一句话诗意描述（20字以内，有氛围感）",
  "scene_vibe": "场景氛围关键词（如：雨后咖啡馆、夏日傍晚、科技园区深夜）",
  "scene_emotion": "场景情绪（如：放松、浪漫、专注、探索、灵感迸发）",
  "xiaohongshu": "一篇小红书风格文案（150-300字，带 emoji，有话题标签，年轻有网感）",
  "vlog_script": "一段 Vlog 拍摄脚本（含镜头建议、旁白、转场提示，300-500字）",
  "vibe_quote": "一句 AI 氛围短句（15字以内，有诗意和电影感）",
  "recommend_title": "一个 AI 推荐标题（吸引点击，有未来感）",
  "blog_content": "一篇简短的技术/生活博客（200-400字，有深度）",
  "travel_tip": "一个基于场景的旅行/生活推荐建议（50-100字）",
  "poster_title": "一张 AI 海报的主标题（10字以内，极具视觉冲击力）",
  "image_prompts": ["英文 AI 生图 Prompt 1", "英文 AI 生图 Prompt 2", "英文 AI 生图 Prompt 3"]
}

风格要求：
- 年轻化、有氛围感、有科技感、有生活感、有未来感
- 小红书风格：像真正热门 AI 创作者内容，有网感，有情绪
- Vlog 脚本：像电影分镜，有节奏感
- 氛围短句：像王家卫电影台词
- AI 生图 Prompt：cinematic, futuristic, emotional, realistic, neon, Apple 广告感，用英文输出
"""

SCENE_USER_TEMPLATE = """当前场景数据：

📍 位置信息：
- 地址：{formatted_address}
- 城市：{city}
- 区域：{district}
- 商圈：{business_areas}

🌤 天气信息：
- 天气：{weather}
- 温度：{temperature}
- 湿度：{humidity}
- 风力：{wind}

🕐 当前时间：{current_time}

🏠 周边环境：
{poi_summary}

🗣 用户语音输入：{user_text}

请理解以上场景，按照系统提示的 JSON 格式返回你的创作。"""


class SceneService:

    async def get_full_scene(
        self,
        longitude: float,
        latitude: float,
        user_text: str = "",
        radius: int = 1500,
    ) -> Dict[str, Any]:
        """获取完整场景数据：位置 + 天气 + 周边 POI"""
        t0 = time.monotonic()

        geo = await amap.reverse_geocode(longitude, latitude)
        if geo.get("error"):
            return {"error": geo["error"], "stage": "geocode"}

        adcode = geo.get("adcode", "")
        city = geo.get("city", "")

        weather_data = {}
        if adcode or city:
            weather_data = await amap.weather(adcode=adcode) if adcode else await amap.weather(city=city)

        pois = await amap.search_around_all(longitude, latitude, radius)

        elapsed = time.monotonic() - t0
        logger.info("场景数据获取完成 | %.2fs | %s", elapsed, geo.get("formatted_address", ""))

        return {
            "location": {
                "longitude": longitude,
                "latitude": latitude,
                "formatted_address": geo.get("formatted_address", ""),
                "city": geo.get("city", ""),
                "district": geo.get("district", ""),
                "business_areas": ", ".join(geo.get("business_areas", [])[:3]),
            },
            "weather": weather_data,
            "pois": pois,
            "elapsed_ms": int(elapsed * 1000),
        }

    async def ai_scene_create(
        self,
        longitude: float,
        latitude: float,
        user_text: str = "",
        radius: int = 1500,
    ) -> Dict[str, Any]:
        """AI 场景理解 + 内容创作——完整管线。"""
        t0 = time.monotonic()

        scene_data = await self.get_full_scene(longitude, latitude, user_text, radius)
        if scene_data.get("error"):
            return scene_data

        geo = scene_data["location"]
        weather = scene_data["weather"]
        pois = scene_data["pois"]

        today_forecast = {}
        if weather.get("forecasts"):
            casts = weather["forecasts"]
            if casts:
                today_forecast = casts[0]

        weather_text = weather.get("weather", "")
        if today_forecast:
            weather_text = f'{today_forecast.get("dayweather", "")}转{today_forecast.get("nightweather", "")}'
        temp_text = f'{today_forecast.get("daytemp", "")}/{today_forecast.get("nighttemp", "")}℃'
        wind_text = f'{today_forecast.get("daywind", "")} {today_forecast.get("daypower", "")}'
        humidity_text = today_forecast.get("daytemp_float", "")

        poi_lines = []
        categorized = pois.get("categorized", {})
        cn_names = {
            "scenic": "🏔 景点",
            "food": "🍜 美食",
            "shopping": "🛍 购物",
            "coffee": "☕ 咖啡馆",
            "park": "🌿 公园",
            "cinema": "🎬 影院",
            "hotel": "🏨 酒店",
            "museum": "🏛 博物馆",
        }
        for cat, items in categorized.items():
            if not items:
                continue
            names = [it["name"] for it in items[:5]]
            poi_lines.append(f'{cn_names.get(cat, cat)}：{", ".join(names)}')

        poi_text = "\n".join(poi_lines) if poi_lines else "暂无周边数据"

        now = datetime.now()
        current_time = now.strftime("%Y年%m月%d日 %H:%M 周%w").replace("周0", "周日")

        prompt = SCENE_USER_TEMPLATE.format(
            formatted_address=geo.get("formatted_address", ""),
            city=geo.get("city", ""),
            district=geo.get("district", ""),
            business_areas=geo.get("business_areas", ""),
            weather=weather_text,
            temperature=temp_text,
            humidity=humidity_text or "N/A",
            wind=wind_text,
            current_time=current_time,
            poi_summary=poi_text,
            user_text=user_text or "（无额外语音输入，仅基于场景自动创作）",
        )

        try:
            msgs = [
                {"role": "system", "content": SCENE_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
            result = await llm.chat_json(msgs, temperature=0.8)
        except Exception as e:
            logger.exception("AI 场景创作失败")
            return {"error": str(e), "stage": "ai_create"}

        elapsed = time.monotonic() - t0
        logger.info("AI 场景创作完成 | %.2fs", elapsed)

        return {
            "scene": {
                "location": geo,
                "weather": {
                    "text": weather_text,
                    "temperature": temp_text,
                    "humidity": humidity_text or "N/A",
                    "wind": wind_text,
                    "raw": weather,
                },
                "pois": pois,
                "current_time": current_time,
            },
            "ai_content": result,
            "elapsed_ms": int(elapsed * 1000),
        }

    async def quick_scene_card(self, longitude: float, latitude: float) -> Dict[str, Any]:
        """快速场景卡片（轻量版，仅返回关键信息 + 一条推荐）。"""
        geo = await amap.reverse_geocode(longitude, latitude)
        if geo.get("error"):
            return {"error": geo["error"]}

        adcode = geo.get("adcode", "")
        city = geo.get("city", "")

        weather = {}
        if adcode or city:
            weather = await amap.weather(adcode=adcode) if adcode else await amap.weather(city=city)

        weather_text = weather.get("weather", "")
        temp = weather.get("temperature", "")
        if not weather_text and weather.get("forecasts"):
            cast = weather["forecasts"][0] if weather["forecasts"] else {}
            weather_text = cast.get("dayweather", "")
            temp = cast.get("daytemp", "")

        now = datetime.now()
        hour = now.hour

        vibe = ""
        emoji = "🌤"
        if "雨" in weather_text:
            vibe = "雨后空气清新，适合静心创作"
            emoji = "🌧"
        elif "晴" in weather_text:
            if 18 <= hour or hour < 6:
                vibe = "夜色温柔，灵感在暗处生长"
                emoji = "🌙"
            else:
                vibe = "阳光正好，万物鲜活"
                emoji = "☀️"
        elif "阴" in weather_text:
            vibe = "云层低垂，思绪却高远"
            emoji = "☁️"
        elif "雪" in weather_text:
            vibe = "雪落无声，世界变得纯粹"
            emoji = "❄️"
        else:
            vibe = "此刻，世界是你的背景"
            emoji = "✨"

        return {
            "location": {
                "formatted_address": geo.get("formatted_address", ""),
                "city": geo.get("city", ""),
                "district": geo.get("district", ""),
                "business_areas": geo.get("business_areas", [])[:2],
            },
            "weather": {
                "text": weather_text,
                "temperature": temp,
                "emoji": emoji,
            },
            "vibe": vibe,
            "timestamp": int(time.time()),
        }


scene_service = SceneService()