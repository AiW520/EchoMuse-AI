"""AI 场景感知 API —— 高德地图 + LLM 场景理解 + 智能推荐。"""
from __future__ import annotations

import time
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from app.core.security import api_key_dependency, rate_limit_dependency
from app.core.logging import get_logger
from app.models.schemas import Envelope
from app.services.amap_service import amap
from app.services.scene_service import scene_service

logger = get_logger(__name__)

router = APIRouter(
    prefix="/scene",
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
    tags=["scene"],
)


class GeoRequest(BaseModel):
    longitude: float
    latitude: float


class SceneCreateRequest(BaseModel):
    longitude: float
    latitude: float
    text: Optional[str] = ""
    radius: Optional[int] = 1500


# ── 基础高德 API ────────────────────────────────────────────────


@router.post("/geocode", response_model=Envelope)
async def reverse_geocode(req: GeoRequest):
    """逆地理编码：经纬度 → 结构化地址。"""
    logger.info("逆地理编码 | %.4f, %.4f", req.longitude, req.latitude)
    t0 = time.monotonic()
    data = await amap.reverse_geocode(req.longitude, req.latitude)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/pois", response_model=Envelope)
async def search_pois(req: GeoRequest, radius: int = 1500):
    """周边 POI 搜索（全类型）。"""
    logger.info("周边POI搜索 | %.4f, %.4f radius=%d", req.longitude, req.latitude, radius)
    t0 = time.monotonic()
    data = await amap.search_around_all(req.longitude, req.latitude, radius)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error") and not data.get("pois"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/poi-search", response_model=Envelope)
async def search_poi_by_type(req: GeoRequest, types: Optional[str] = None, keywords: Optional[str] = None, radius: int = 1000):
    """按类型/关键词搜索周边 POI。"""
    t0 = time.monotonic()
    data = await amap.search_around(req.longitude, req.latitude, radius, keywords=keywords, types=types)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error") and not data.get("pois"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/weather", response_model=Envelope)
async def weather(req: GeoRequest):
    """获取当前位置天气。"""
    logger.info("天气查询 | %.4f, %.4f", req.longitude, req.latitude)
    t0 = time.monotonic()
    geo = await amap.reverse_geocode(req.longitude, req.latitude)
    if geo.get("error"):
        return Envelope(ok=False, error=geo["error"])

    adcode = geo.get("adcode", "")
    city = geo.get("city", "")
    data = await amap.weather(adcode=adcode) if adcode else await amap.weather(city=city)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/weather-city", response_model=Envelope)
async def weather_by_city(city: str):
    """按城市查询天气。"""
    t0 = time.monotonic()
    data = await amap.weather(city=city)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


# ── 场景感知 & AI 创作 ──────────────────────────────────────────


@router.post("/quick", response_model=Envelope)
async def quick_scene_card(req: GeoRequest):
    """快速场景卡片（轻量，秒回）。"""
    t0 = time.monotonic()
    data = await scene_service.quick_scene_card(req.longitude, req.latitude)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/full", response_model=Envelope)
async def full_scene_data(req: GeoRequest):
    """获取完整场景数据（位置 + 天气 + 周边 POI，不含 AI 创作）。"""
    t0 = time.monotonic()
    data = await scene_service.get_full_scene(req.longitude, req.latitude)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/create", response_model=Envelope)
async def ai_scene_create(req: SceneCreateRequest):
    """
    AI 场景理解 + 智能创作（完整管线）。

    流程：定位 → 天气 → 周边 POI → LLM 理解场景 → 生成：
    - 小红书文案
    - Vlog 脚本
    - AI 氛围短句
    - AI 推荐标题
    - 博客内容
    - 旅行推荐
    - 海报标题
    - AI 生图 Prompt
    """
    logger.info("AI场景创作 | %.4f, %.4f text=%s", req.longitude, req.latitude, req.text[:30] if req.text else "")
    t0 = time.monotonic()
    data = await scene_service.ai_scene_create(req.longitude, req.latitude, req.text or "", req.radius or 1500)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/discover", response_model=Envelope)
async def discover_nearby(req: GeoRequest, radius: int = 3000):
    """周边发现：LLM 分析 POI，推荐附近好玩/好吃/好逛的地点。"""
    t0 = time.monotonic()
    data = await scene_service.discover_nearby(req.longitude, req.latitude, radius)
    elapsed = int((time.monotonic() - t0) * 1000)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])
    return Envelope(data=data, elapsed_ms=elapsed)


@router.post("/inspire", response_model=Envelope)
async def ai_inspire(req: SceneCreateRequest):
    """
    AI 灵感按钮 —— 返回一个随机方向的灵感推荐。

    适合在页面上点击刷新。
    """
    import random
    directions = [
        "请生成一条只属于此时此地的AI氛围短句。",
        "请推荐一个此刻该去的隐藏地点。",
        "请写一段此刻心情的电影级独白。",
        "请创造一个关于此地的微型科幻故事（100字）。",
        "请生成一个适合此刻发朋友圈的句子。",
        "请用一个词定义此刻的时空。",
        "请给此刻的我一次AI占卜。",
        "请描述如果此刻是世界末日前的最后一刻。",
    ]
    spark = random.choice(directions)

    logger.info("AI灵感 | %.4f, %.4f spark=%s", req.longitude, req.latitude, spark[:20])
    data = await scene_service.ai_scene_create(req.longitude, req.latitude, spark, req.radius or 1500)
    if data.get("error"):
        return Envelope(ok=False, error=data["error"])

    return Envelope(data={
        "spark": spark,
        "result": data.get("ai_content", {}),
        "scene": data.get("scene", {}),
    })