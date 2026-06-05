"""版本管理和定时定点推荐 API."""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.core.logging import get_logger
from app.core.version_config import (
    get_version_config,
    get_version_info,
    AppVersion,
    ACTIVE_VERSION,
)
from app.services.location_schedule_service import (
    schedule_service,
    LocationSchedule,
    RecommendResult,
)
from app.models.schemas import Envelope

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1", tags=["版本与推荐"])


@router.get("/version/info")
async def get_version():
    """获取当前版本信息"""
    info = get_version_info()
    return Envelope(data=info)


@router.post("/version/switch")
async def switch_version(version: str = Query(..., description="版本: core 或 scene")):
    """切换版本"""
    global ACTIVE_VERSION
    
    try:
        target_version = AppVersion(version)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的版本，可选: core, scene")
    
    from app.core.version_config import ACTIVE_VERSION as active_var
    import app.core.version_config as vc
    vc.ACTIVE_VERSION = target_version
    
    logger.info(f"切换版本: {version}")
    
    return Envelope(data={
        "version": version,
        "message": f"已切换到{'核心功能版' if version == 'core' else '场景感知版'}"
    })


@router.get("/recommendations/time-based")
async def get_time_based_recommendation():
    """获取基于时间的推荐"""
    config = get_version_config()
    if not config.is_feature_enabled("定时定点推荐"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    result = await schedule_service.get_time_based_recommend()
    if not result:
        raise HTTPException(status_code=500, detail="获取推荐失败")
    
    return Envelope(data={
        "type": result.type.value,
        "title": result.title,
        "content": result.content,
        "scene_summary": result.scene_summary,
        "timestamp": datetime.now().isoformat(),
    })


@router.get("/recommendations/weather-based")
async def get_weather_based_recommendation(
    longitude: float = Query(..., description="经度"),
    latitude: float = Query(..., description="纬度"),
):
    """获取基于天气的推荐"""
    config = get_version_config()
    if not config.is_feature_enabled("weather_integration"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    result = await schedule_service.get_weather_based_recommend(longitude, latitude)
    if not result:
        raise HTTPException(status_code=500, detail="获取推荐失败")
    
    return Envelope(data={
        "type": result.type.value,
        "title": result.title,
        "content": result.content,
        "scene_summary": result.scene_summary,
        "image_prompts": result.image_prompts,
        "timestamp": datetime.now().isoformat(),
    })


@router.get("/recommendations/location-discovery")
async def get_location_discovery(
    longitude: float = Query(..., description="经度"),
    latitude: float = Query(..., description="纬度"),
):
    """获取位置发现推荐"""
    config = get_version_config()
    if not config.is_feature_enabled("location_based_recommend"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    result = await schedule_service.get_location_discovery_recommend(longitude, latitude)
    if not result:
        raise HTTPException(status_code=500, detail="获取推荐失败")
    
    return Envelope(data={
        "type": result.type.value,
        "title": result.title,
        "content": result.content,
        "scene_summary": result.scene_summary,
        "vibe_quote": result.vibe_quote,
        "timestamp": datetime.now().isoformat(),
    })


@router.get("/recommendations/smart")
async def get_smart_recommendation(
    longitude: float = Query(..., description="经度"),
    latitude: float = Query(..., description="纬度"),
):
    """获取智能推荐（综合时间、天气、位置）"""
    config = get_version_config()
    if not config.is_feature_enabled("location_based_recommend"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    # 获取时间推荐
    time_recommend = await schedule_service.get_time_based_recommend()
    
    # 获取天气推荐
    weather_recommend = await schedule_service.get_weather_based_recommend(longitude, latitude)
    
    # 获取位置发现
    location_recommend = await schedule_service.get_location_discovery_recommend(longitude, latitude)
    
    recommendations = []
    if time_recommend:
        recommendations.append({
            "type": time_recommend.type.value,
            "title": time_recommend.title,
            "content": time_recommend.content,
            "scene_summary": time_recommend.scene_summary,
            "priority": 1,
        })
    
    if weather_recommend:
        recommendations.append({
            "type": weather_recommend.type.value,
            "title": weather_recommend.title,
            "content": weather_recommend.content,
            "scene_summary": weather_recommend.scene_summary,
            "image_prompts": weather_recommend.image_prompts,
            "priority": 2,
        })
    
    if location_recommend:
        recommendations.append({
            "type": location_recommend.type.value,
            "title": location_recommend.title,
            "content": location_recommend.content,
            "scene_summary": location_recommend.scene_summary,
            "vibe_quote": location_recommend.vibe_quote,
            "priority": 3,
        })
    
    # 按优先级排序
    recommendations.sort(key=lambda x: x["priority"])
    
    return Envelope(data={
        "recommendations": recommendations,
        "timestamp": datetime.now().isoformat(),
        "version_info": get_version_info(),
    })


@router.post("/schedules")
async def add_schedule(
    name: str = Query(..., description="日程名称"),
    location_name: str = Query(..., description="位置名称"),
    longitude: float = Query(..., description="经度"),
    latitude: float = Query(..., description="纬度"),
    radius: int = Query(1500, description="半径（米）"),
):
    """添加位置日程"""
    config = get_version_config()
    if not config.is_feature_enabled("location_based_recommend"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    schedule = await schedule_service.location_service.add_schedule(
        name=name,
        location_name=location_name,
        longitude=longitude,
        latitude=latitude,
        radius=radius,
    )
    
    return Envelope(data={
        "name": schedule.name,
        "location_name": schedule.location_name,
        "longitude": schedule.longitude,
        "latitude": schedule.latitude,
        "radius": schedule.radius,
    })


@router.get("/schedules")
async def list_schedules():
    """获取位置日程列表"""
    config = get_version_config()
    if not config.is_feature_enabled("location_based_recommend"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    schedules = schedule_service.location_service.get_schedules()
    return Envelope(data=[{
        "name": s.name,
        "location_name": s.location_name,
        "longitude": s.longitude,
        "latitude": s.latitude,
        "radius": s.radius,
        "active": s.active,
        "created_at": s.created_at,
    } for s in schedules])


@router.delete("/schedules/{name}")
async def remove_schedule(name: str):
    """删除位置日程"""
    config = get_version_config()
    if not config.is_feature_enabled("location_based_recommend"):
        raise HTTPException(
            status_code=403,
            detail="该功能在当前版本不可用，请切换到场景感知版"
        )
    
    await schedule_service.location_service.remove_schedule(name)
    return Envelope(data={"message": "删除成功"})
