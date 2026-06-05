"""版本配置管理 —— 支持多版本功能切换。"""
from enum import Enum
from typing import Dict, List, Optional


class AppVersion(str, Enum):
    """应用版本枚举"""
    CORE = "core"           # 核心功能版
    SCENE = "scene"         # 场景感知版


class VersionConfig:
    """版本配置类"""
    
    def __init__(self, version: AppVersion):
        self.version = version
        self.features = self._get_features()
    
    def _get_features(self) -> Dict[str, bool]:
        """获取当前版本的功能开关"""
        if self.version == AppVersion.CORE:
            return {
                "speech_to_text": True,      # 语音转写
                "ai_dialogue": True,         # AI对话
                "scene_awareness": True,     # 基础场景感知
                "auto_task_flow": True,      # 意图驱动任务流程
                "定时定点推荐": False,       # 定时定点推荐
                "location_based_recommend": False,  # 基于位置的推荐
                "weather_integration": False,       # 天气集成
                "周边POI推荐": False,        # 周边POI推荐
            }
        elif self.version == AppVersion.SCENE:
            return {
                "speech_to_text": True,      # 语音转写
                "ai_dialogue": True,         # AI对话
                "scene_awareness": True,     # 场景感知
                "auto_task_flow": True,      # 意图驱动任务流程
                "定时定点推荐": True,        # 定时定点推荐
                "location_based_recommend": True,  # 基于位置的推荐
                "weather_integration": True,       # 天气集成
                "周边POI推荐": True,         # 周边POI推荐
            }
        return {}
    
    def is_feature_enabled(self, feature_name: str) -> bool:
        """检查功能是否启用"""
        return self.features.get(feature_name, False)


# 当前激活的版本
ACTIVE_VERSION = AppVersion.CORE


def get_version_config() -> VersionConfig:
    """获取当前版本配置"""
    return VersionConfig(ACTIVE_VERSION)


def get_version_info() -> Dict[str, any]:
    """获取版本信息"""
    config = get_version_config()
    return {
        "version": config.version.value,
        "version_name": "核心功能版" if config.version == AppVersion.CORE else "场景感知版",
        "features": config.features,
        "description": get_version_description(config.version),
    }


def get_version_description(version: AppVersion) -> str:
    """获取版本描述"""
    if version == AppVersion.CORE:
        return """核心功能版 - 一站式创作辅助平台
功能层: 提供语音转写、场景感知、AI对话等一站式创作辅助功能
使用层: 帮助创作者从语音输入到内容产出的全流程高效完成
认知层: 改变了创作者从灵感捕捉到作品落地的传统方式"""
    else:
        return """场景感知版 - 智能场景创作引擎
功能层: 融合地理位置、天气、周边环境的智能场景创作引擎
使用层: 让用户走到哪里都能将真实场景转化为创作灵感
认知层: 打破了创作与现实世界的边界，让每一寸土地都成为创作起点"""