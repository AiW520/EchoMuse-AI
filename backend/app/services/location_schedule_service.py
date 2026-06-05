"""定时定点推荐服务 —— 基于位置和时间的智能推荐引擎。"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum


from app.core.logging import get_logger
from app.core.version_config import get_version_config, AppVersion
from app.services.llm import llm
from app.services.amap_service import amap


logger = get_logger(__name__)


class RecommendType(str, Enum):
    """推荐类型"""
    MORNING_INSPIRATION = "morning_inspiration"    # 晨间灵感
    LUNCH_BREAK = "lunch_break"               # 午休创意
    AFTERNOON_WORK = "afternoon_work"              # 下午工作
    EVENING_RELAX = "evening_relax"              # 傍晚放松
    NIGHT_CREATIVE = "night_creative"              # 深夜创作
    WEATHER_SPECIFIC = "weather_specific"         # 特定天气
    LOCATION_DISCOVERY = "location_discovery"        # 位置发现


@dataclass
class LocationSchedule:
    """位置日程推荐配置"""
    name: str
    location_name: str
    longitude: float
    latitude: float
    radius: int = 1500
    recommend_type: Optional[RecommendType] = None
    active: bool = True
    created_at: float = time.time()


@dataclass
class RecommendResult:
    """推荐结果"""
    type: RecommendType
    title: str
    content: str
    scene_summary: str
    creative_blog_content: Optional[str] = None
    image_prompts: List[str] = None
    vibe_quote: Optional[str] = None


class LocationScheduleService:
    """位置日程管理"""

    def __init__(self):
        self.schedules: Dict[str, LocationSchedule] = {}
        self.recommendations: List[RecommendResult] = []
    
    async def add_schedule(
        self,
        name: str,
        location_name: str,
        longitude: float,
        latitude: float,
        radius: int = 1500,
    ) -> LocationSchedule:
        """添加位置日程"""
        schedule = LocationSchedule(
            name=name,
            location_name=location_name,
            longitude=longitude,
            latitude=latitude,
            radius=radius,
            active=True,
        )
        self.schedules[name] = schedule
        logger.info(f"添加位置日程: {name}")
        return schedule
    
    async def remove_schedule(self, name: str):
        """删除位置日程"""
        if name in self.schedules:
            del self.schedules[name]
            logger.info(f"删除位置日程: {name}")
    
    def get_schedules(self) -> List[LocationSchedule]:
        """获取所有位置日程"""
        return list(self.schedules.values())
    
    async def check_location_proximity(
        self,
        user_lng: float,
        user_lat: float,
        threshold_km: float = 1.0,
    ) -> List[LocationSchedule]:
        """检查用户是否接近某个位置"""
        nearby = []
        for schedule in self.schedules.values():
            if not schedule.active:
                continue
            
            # 简单的距离计算（简化版，实际可用 Haversine 公式）
            distance = self._calculate_distance(
                user_lng, user_lat,
                schedule.longitude, schedule.latitude
            )
            if distance <= threshold_km:
                nearby.append(schedule)
        return nearby
    
    def _calculate_distance(self, lng1: float, lat1: float, lng2: float, lat2: float) -> float:
        """计算两点之间的距离（公里）"""
        import math
        R = 6371.0  # 地球半径（公里）
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = (math.sin(dlat / 2) ** 2 + 
            math.cos(math.radians(lat1)) * 
            math.cos(math.radians(lat2)) * 
            (math.sin(dlng / 2) ** 2))
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c


class ScheduleRecommendationService:
    """定时推荐服务"""

    def __init__(self):
        self.location_service = LocationScheduleService()
        self.last_recommendations: Dict[str, float] = {}  # 记录上次推荐时间
    
    async def get_time_based_recommend(self) -> Optional[RecommendResult]:
        """获取基于时间的推荐"""
        current_hour = datetime.now().hour
        current_time = datetime.now().strftime("%H:%M")
        
        recommend_type = self._get_recommend_type_by_time(current_hour)
        
        system_prompt = self._build_time_recommend_prompt(recommend_type, current_hour)
        
        try:
            response = await llm.ai_generate(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"当前时间: {current_time}，请为用户推荐今日推荐创作灵感。"},
                ],
                temperature=0.8,
                max_tokens=800,
            )
            
            content = response.strip()
            return self._parse_time_recommend_result(recommend_type, content, current_hour)
            
        except Exception as e:
            logger.error(f"时间推荐生成失败: {e}")
            return None
    
    def _get_recommend_type_by_time(self, hour: int) -> RecommendType:
        """根据时间获取推荐类型"""
        if 5 <= hour < 9:
            return RecommendType.MORNING_INSPIRATION
        elif 11 <= hour < 14:
            return RecommendType.LUNCH_BREAK
        elif 14 <= hour < 18:
            return RecommendType.AFTERNOON_WORK
        elif 18 <= hour < 22:
            return RecommendType.EVENING_RELAX
        else:
            return RecommendType.NIGHT_CREATIVE
    
    def _build_time_recommend_prompt(self, recommend_type: RecommendType, hour: int) -> str:
        """构建时间推荐提示词"""
        base_prompt = """你是 EchoMuse AI 的智能时间推荐助手。
根据当前时间，为用户推荐创作灵感。请以 JSON 格式返回：
{
    "title": "推荐标题",
    "content": "推荐内容",
    "creative_idea": "创作建议",
    "quick_tip": "快速创作建议"
}"""
        if recommend_type == RecommendType.MORNING_INSPIRATION:
            return base_prompt + """
晨间灵感：清新、积极、充满希望的创作建议，适合晨间创作的灵感激发。"""
        elif recommend_type == RecommendType.LUNCH_BREAK:
            return base_prompt + """
午休创意：轻松、有趣、短小精悍的创作点子，利用午休时间快速完成。"""
        elif recommend_type == RecommendType.AFTERNOON_WORK:
            return base_prompt + """
下午工作：专注、高效、实用的创作建议，提升工作创作灵感。"""
        elif recommend_type == RecommendType.EVENING_RELAX:
            return base_prompt + """
傍晚放松：舒缓、温馨、适合记录生活的创作建议。"""
        else:
            return base_prompt + """
深夜创作：深度、思考、适合深夜思考的创作建议。"""
    
    def _parse_time_recommend_result(self, recommend_type: RecommendType, content: str, hour: int) -> RecommendResult:
        """解析时间推荐结果"""
        try:
            data = json.loads(content)
            title = data.get("title", "")
            full_content = data.get("content", "")
        except:
            title = self._get_default_title(recommend_type)
            full_content = content
        
        return RecommendResult(
            type=recommend_type,
            title=title,
            content=full_content,
            scene_summary=self._get_scene_summary(hour),
        )
    
    def _get_default_title(self, recommend_type: RecommendType) -> str:
        titles = {
            RecommendType.MORNING_INSPIRATION: "晨间灵感",
            RecommendType.LUNCH_BREAK: "午休创意",
            RecommendType.AFTERNOON_WORK: "下午工作",
            RecommendType.EVENING_RELAX: "傍晚放松",
            RecommendType.NIGHT_CREATIVE: "深夜创作",
        }
        return titles.get(recommend_type, "创作推荐")
    
    def _get_scene_summary(self, hour: int) -> str:
        if 5 <= hour < 9:
            return "清晨阳光"
        elif 11 <= hour < 14:
            return "午休时光"
        elif 14 <= hour < 18:
            return "下午创作"
        elif 18 <= hour < 22:
            return "傍晚漫步"
        else:
            return "深夜思考"
    
    async def get_weather_based_recommend(
        self,
        longitude: float,
        latitude: float,
    ) -> Optional[RecommendResult]:
        """获取基于天气的推荐"""
        try:
            # 获取天气和POI
            address_info = await amap.get_address(latitude, longitude)
            weather_info = await amap.get_weather(address_info.get("adcode", ""))
            
            # 获取周边
            poi_result = await amap.get_around_pois(latitude, longitude, radius=1500)
            
            # 构建推荐
            system_prompt = """你是 EchoMuse AI 的智能天气推荐助手。
根据天气和位置信息，为用户推荐创作灵感。
请以 JSON 格式返回：
{
    "title": "推荐标题",
    "content": "推荐内容",
    "creative_idea": "创作建议",
    "image_prompt": "AI 生图提示词"
}"""

            user_prompt = f"""
天气信息:
- 天气: {weather_info.get('weather', '')}
- 温度: {weather_info.get('temperature', '')}
- 湿度: {weather_info.get('humidity', '')}

位置信息:
- 地址: {address_info.get('formatted_address', '')}

周边环境:
{poi_result.get('summary', '')}

请根据以上信息，为用户推荐创作灵感。"""

            response = await llm.ai_generate(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.8,
                max_tokens=600,
            )
            
            data = json.loads(response.strip())
            
            return RecommendResult(
                type=RecommendType.WEATHER_SPECIFIC,
                title=data.get("title", "天气创作推荐"),
                content=data.get("content", response.strip()),
                scene_summary=f"{weather_info.get('weather', '')} · {address_info.get('formatted_address', '')}",
                image_prompts=[data.get("image_prompt", "")] if data.get("image_prompt") else [],
            )
            
        except Exception as e:
            logger.error(f"天气推荐生成失败: {e}")
            return None
    
    async def get_location_discovery_recommend(
        self,
        longitude: float,
        latitude: float,
    ) -> Optional[RecommendResult]:
        """获取位置发现推荐"""
        try:
            address_info = await amap.get_address(latitude, longitude)
            poi_result = await amap.get_around_pois(latitude, longitude, radius=2000)
            
            system_prompt = """你是 EchoMuse AI 的位置发现推荐助手。
根据位置信息，为用户推荐这个地点的创作灵感，让每一寸土地都成为创作起点。
请以 JSON 格式返回：
{
    "title": "推荐标题",
    "content": "推荐内容",
    "creative_idea": "创作建议",
    "vibe_quote": "氛围短句"
}"""

            user_prompt = f"""
位置信息:
- 地址: {address_info.get('formatted_address', '')}
- 城市: {address_info.get('city', '')}
- 区域: {address_info.get('district', '')}

周边环境:
{poi_result.get('summary', '')}

请根据以上信息，为用户推荐这个地点的创作灵感。"""

            response = await llm.ai_generate(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.9,
                max_tokens=700,
            )
            
            data = json.loads(response.strip())
            
            return RecommendResult(
                type=RecommendType.LOCATION_DISCOVERY,
                title=data.get("title", "位置发现"),
                content=data.get("content", response.strip()),
                scene_summary=f"{address_info.get('formatted_address', '')}",
                vibe_quote=data.get("vibe_quote", ""),
            )
            
        except Exception as e:
            logger.error(f"位置发现推荐生成失败: {e}")
            return None


# 单例
schedule_service = ScheduleRecommendationService()