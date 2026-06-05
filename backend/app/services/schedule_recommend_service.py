"""定时定点推荐服务 —— 根据时间和位置智能推荐创作内容。"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from zoneinfo import ZoneInfo

from app.core.logging import get_logger
from app.services.llm import llm
from app.services.amap_service import amap
from app.core.version_config import get_version_config

logger = get_logger(__name__)

BEIJING_TZ = ZoneInfo("Asia/Shanghai")

SCHEDULE_RECOMMEND_PROMPT = """你是一位智能创作推荐助手，擅长根据用户的位置、时间和习惯推荐创作灵感。

用户数据：
- 当前位置：{location}
- 当前时间：{current_time}
- 当前天气：{weather}
- 时间段：{time_period}
- 用户习惯：{user_habits}

请根据以上信息，为用户提供以下推荐：

1. 当前时刻适合的创作类型（如：早晨适合写晨间日记，午后适合摄影）
2. 基于位置的创作灵感（如：在咖啡馆适合写散文，在公园适合写诗）
3. 天气相关的创作建议（如：雨天适合写情感故事，晴天适合拍vlog）
4. 今日创作计划建议

请以友好自然的语言回复，不要太正式。"""


class ScheduleRecommendService:
    """定时定点推荐服务"""
    
    def __init__(self):
        self.version_config = get_version_config()
    
    def get_time_period(self, hour: int) -> str:
        """根据小时获取时间段"""
        if 5 <= hour < 8:
            return "清晨"
        elif 8 <= hour < 12:
            return "上午"
        elif 12 <= hour < 14:
            return "中午"
        elif 14 <= hour < 18:
            return "下午"
        elif 18 <= hour < 21:
            return "傍晚"
        elif 21 <= hour < 24:
            return "深夜"
        else:
            return "凌晨"
    
    def get_time_based_recommend(self, hour: int) -> Dict[str, Any]:
        """基于时间的推荐"""
        period = self.get_time_period(hour)
        
        recommendations = {
            "清晨": {
                "适合创作": ["晨间日记", "诗歌", "冥想记录", "灵感速写"],
                "建议时长": "15-30分钟",
                "小贴士": "清晨思维清晰，适合捕捉一闪而过的灵感",
            },
            "上午": {
                "适合创作": ["深度写作", "方案策划", "代码开发", "研究分析"],
                "建议时长": "60-90分钟",
                "小贴士": "上午精力充沛，适合需要专注的创作",
            },
            "中午": {
                "适合创作": ["短篇故事", "创意草图", "午休随笔", "音乐创作"],
                "建议时长": "20-40分钟",
                "小贴士": "午间放松大脑，适合轻松的创意活动",
            },
            "下午": {
                "适合创作": ["长篇写作", "视频剪辑", "设计创作", "项目推进"],
                "建议时长": "60-120分钟",
                "小贴士": "下午适合需要持续投入的大型创作项目",
            },
            "傍晚": {
                "适合创作": ["摄影", "vlog拍摄", "生活记录", "心情随笔"],
                "建议时长": "30-60分钟",
                "小贴士": "傍晚光线美丽，适合外出捕捉生活灵感",
            },
            "深夜": {
                "适合创作": ["深度思考", "小说写作", "音乐制作", "创意构思"],
                "建议时长": "45-90分钟",
                "小贴士": "深夜安静，适合沉浸式创作",
            },
            "凌晨": {
                "适合创作": ["梦境记录", "自由写作", "头脑风暴"],
                "建议时长": "15-30分钟",
                "小贴士": "凌晨适合记录梦境和潜意识灵感",
            },
        }
        
        return recommendations.get(period, recommendations["上午"])
    
    def get_weather_recommend(self, weather: str) -> Dict[str, Any]:
        """基于天气的推荐"""
        weather = weather.lower()
        
        recommendations = {
            "晴": {
                "适合创作": ["户外摄影", "vlog拍摄", "旅行日记", "自然写生"],
                "氛围": "明亮、积极、充满活力",
                "小贴士": "阳光明媚，适合走出户外寻找灵感",
            },
            "多云": {
                "适合创作": ["咖啡馆写作", "创意设计", "剧本构思", "音乐创作"],
                "氛围": "舒适、惬意、适合思考",
                "小贴士": "多云天气适合室内深度创作",
            },
            "阴": {
                "适合创作": ["情感写作", "小说创作", "诗歌", "电影观看与分析"],
                "氛围": "沉静、内省、富有情感",
                "小贴士": "阴天适合探索内心世界",
            },
            "雨": {
                "适合创作": ["散文", "心情日记", "钢琴曲", "室内摄影"],
                "氛围": "宁静、忧郁、富有诗意",
                "小贴士": "雨天适合安静的室内创作",
            },
            "雪": {
                "适合创作": ["冬日故事", "雪景摄影", "温暖随笔", "节日创作"],
                "氛围": "纯净、浪漫、童话般",
                "小贴士": "雪天适合创作温馨或梦幻的内容",
            },
            "雾": {
                "适合创作": ["神秘故事", "抽象艺术", "哲学思考", "梦境记录"],
                "氛围": "神秘、朦胧、超现实",
                "小贴士": "雾天适合创作富有想象力的内容",
            },
        }
        
        # 模糊匹配
        for key in recommendations:
            if key in weather:
                return recommendations[key]
        
        return recommendations["多云"]
    
    def get_location_recommend(self, location_type: str) -> Dict[str, Any]:
        """基于位置类型的推荐"""
        location_type = location_type.lower()
        
        recommendations = {
            "咖啡馆": {
                "适合创作": ["写作", "博客", "创意构思", "剧本创作"],
                "氛围": "文艺、惬意、适合专注",
                "小贴士": "咖啡馆的白噪音有助于集中注意力",
            },
            "公园": {
                "适合创作": ["诗歌", "自然写生", "摄影", "冥想记录"],
                "氛围": "自然、放松、充满生机",
                "小贴士": "大自然是最好的灵感来源",
            },
            "办公室": {
                "适合创作": ["方案撰写", "代码开发", "报告写作", "项目规划"],
                "氛围": "专业、高效、专注",
                "小贴士": "工作环境适合需要严谨的创作",
            },
            "家": {
                "适合创作": ["小说写作", "音乐制作", "视频剪辑", "日记"],
                "氛围": "舒适、自由、无拘无束",
                "小贴士": "在家可以自由安排创作节奏",
            },
            "图书馆": {
                "适合创作": ["学术写作", "研究报告", "深度阅读笔记"],
                "氛围": "安静、专注、知识氛围浓厚",
                "小贴士": "图书馆适合需要查阅资料的创作",
            },
            "户外": {
                "适合创作": ["旅行日记", "风景摄影", "自然随笔", "vlog"],
                "氛围": "自由、开阔、充满灵感",
                "小贴士": "户外创作能带来新鲜感",
            },
            "商场": {
                "适合创作": ["观察日记", "人物速写", "消费文化分析"],
                "氛围": "热闹、多样、充满生活气息",
                "小贴士": "商场是观察社会的好地方",
            },
        }

        for key in recommendations:
            if key in location_type:
                return recommendations[key]

        return recommendations["户外"]


schedule_recommend_service = ScheduleRecommendService()
