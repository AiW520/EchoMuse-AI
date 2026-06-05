"""高德地图 API 服务封装 —— 逆地理编码 / 周边 POI / 天气查询。"""
from __future__ import annotations

import httpx
from typing import Dict, Any, List, Optional

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

AMAP_BASE = "https://restapi.amap.com"

POI_CATEGORIES = {
    "scenic": "110000",
    "food": "050000",
    "shopping": "060000",
    "coffee": "050300",
    "park": "110101",
    "cinema": "080600",
    "hotel": "100000",
    "museum": "140100",
    "library": "141400",
    "sports": "080000",
}


class AmapClient:

    def __init__(self):
        self.key = settings.AMAP_API_KEY
        self.timeout = 10.0

    # ── 逆地理编码 ─────────────────────────────────────────

    async def reverse_geocode(self, longitude: float, latitude: float) -> Dict[str, Any]:
        """经纬度 → 结构化地址信息。"""
        if not self.key:
            return {"error": "未配置高德 API Key"}

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{AMAP_BASE}/v3/geocode/regeo", params={
                    "key": self.key,
                    "location": f"{longitude},{latitude}",
                    "extensions": "all",
                })
                data = resp.json()

            if data.get("status") != "1":
                logger.warning("逆地理编码失败 | %s", data.get("info", ""))
                return {"error": data.get("info", "失败")}

            regeo = data.get("regeocode", {})
            comp = regeo.get("addressComponent", {})

            city_val = comp.get("city", "")
            if isinstance(city_val, list):
                city_val = city_val[0] if city_val else ""

            return {
                "formatted_address": regeo.get("formatted_address", ""),
                "country": comp.get("country", ""),
                "province": comp.get("province", ""),
                "city": city_val,
                "district": comp.get("district", ""),
                "township": comp.get("township", ""),
                "street": comp.get("streetNumber", {}).get("street", "") if isinstance(comp.get("streetNumber", {}), dict) else "",
                "neighborhood": comp.get("neighborhood", {}).get("name", "") if isinstance(comp.get("neighborhood", {}), dict) else "",
                "building": comp.get("building", {}).get("name", "") if isinstance(comp.get("building", {}), dict) else "",
                "adcode": comp.get("adcode", ""),
                "pois": regeo.get("pois", []) if isinstance(regeo.get("pois", []), list) else [],
                "business_areas": [
                    (b.get("name", "") if isinstance(b, dict) else (b[0] if isinstance(b, list) and b else str(b)))
                    for b in comp.get("businessAreas", [])
                ] if isinstance(comp.get("businessAreas", []), list) else [],
            }
        except Exception as e:
            logger.exception("逆地理编码异常")
            return {"error": str(e)}

    # ── 周边 POI 搜索 ──────────────────────────────────────

    async def search_around(
        self,
        longitude: float,
        latitude: float,
        radius: int = 1000,
        keywords: Optional[str] = None,
        types: Optional[str] = None,
    ) -> Dict[str, Any]:
        """周边 POI 搜索（v5 版本）；返回分类结果。"""
        if not self.key:
            return {"error": "未配置高德 API Key"}

        try:
            params = {
                "key": self.key,
                "location": f"{longitude},{latitude}",
                "radius": radius,
                "offset": 20,
                "page": 1,
            }
            if keywords:
                params["keywords"] = keywords
            if types:
                params["types"] = types

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{AMAP_BASE}/v5/place/around", params=params)
                data = resp.json()

            if data.get("status") != "1":
                logger.warning("周边搜索失败 | %s", data.get("info", ""))
                return {"error": data.get("info", "失败"), "pois": []}

            pois = data.get("pois", [])
            categorized = self._categorize_pois(pois)

            summary = {}
            for cat, items in categorized.items():
                summary[cat] = len(items)

            return {
                "total": int(data.get("count", 0)),
                "summary": summary,
                "pois": pois,
                "categorized": categorized,
            }
        except Exception as e:
            logger.exception("周边搜索异常")
            return {"error": str(e), "pois": []}

    async def search_around_all(self, longitude: float, latitude: float, radius: int = 1500) -> Dict[str, Any]:
        """搜索常用周边 POI 类型。

        高德接口有 QPS 限制，这里用一次综合周边搜索后本地分类，避免每次场景刷新触发多次外部请求。
        """
        result = await self.search_around(longitude, latitude, radius)
        categorized = result.get("categorized", {})
        for cat_name in list(POI_CATEGORIES.keys()) + ["other"]:
            categorized.setdefault(cat_name, [])

        seen_ids = set()
        all_pois: List[Dict] = []
        for items in categorized.values():
            for item in items:
                key = item.get("id") or f'{item.get("name", "")}:{item.get("distance", "")}'
                if key in seen_ids:
                    continue
                seen_ids.add(key)
                all_pois.append(item)
        all_pois.sort(key=lambda p: float(p.get("distance", 999999)))

        data = {
            "pois": all_pois[:30],
            "categorized": categorized,
            "summary": {k: len(v) for k, v in categorized.items() if v},
        }
        if result.get("error"):
            data["error"] = result["error"]
        return data

    # ── 天气查询 ───────────────────────────────────────────

    async def weather(self, adcode: str = "", city: str = "") -> Dict[str, Any]:
        """获取天气信息（实况 + 预报）。"""
        if not self.key:
            return {"error": "未配置高德 API Key"}

        try:
            params = {"key": self.key, "extensions": "all"}
            if adcode:
                params["city"] = adcode
            elif city:
                params["city"] = city
            else:
                return {"error": "需要 city 或 adcode 参数"}

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(f"{AMAP_BASE}/v3/weather/weatherInfo", params=params)
                data = resp.json()

            if data.get("status") != "1":
                logger.warning("天气查询失败 | %s", data.get("info", ""))
                return {"error": data.get("info", "失败")}

            forecasts = data.get("forecasts", [])
            if forecasts:
                f = forecasts[0]
                return {
                    "city": f.get("city", ""),
                    "adcode": f.get("adcode", ""),
                    "province": f.get("province", ""),
                    "report_time": f.get("reporttime", ""),
                    "forecasts": f.get("casts", []),
                }

            lives = data.get("lives", [])
            if lives:
                l = lives[0]
                return {
                    "city": l.get("city", ""),
                    "adcode": l.get("adcode", ""),
                    "province": l.get("province", ""),
                    "report_time": l.get("reporttime", ""),
                    "weather": l.get("weather", ""),
                    "temperature": l.get("temperature", ""),
                    "wind_direction": l.get("winddirection", ""),
                    "wind_power": l.get("windpower", ""),
                    "humidity": l.get("humidity", ""),
                }

            return {"error": "未获取到天气数据"}
        except Exception as e:
            logger.exception("天气查询异常")
            return {"error": str(e)}

    # ── 辅助 ───────────────────────────────────────────────

    def _categorize_pois(self, pois: List[Dict]) -> Dict[str, List[Dict]]:
        categorized: Dict[str, List[Dict]] = {"scenic": [], "food": [], "shopping": [], "coffee": [], "park": [], "cinema": [], "hotel": [], "museum": [], "other": []}

        for p in pois:
            typecode = p.get("typecode", "") or ""
            biz_ext = p.get("biz_ext", {}) or {}
            photos: Any = p.get("photos", []) or []

            # 解析坐标（高德返回 "经度,纬度" 字符串）
            plng, plat = None, None
            loc = p.get("location", "")
            if loc and "," in str(loc):
                parts = str(loc).split(",")
                try:
                    plng, plat = float(parts[0]), float(parts[1])
                except (ValueError, IndexError):
                    pass

            item = {
                "id": p.get("id", ""),
                "name": p.get("name", ""),
                "address": p.get("address", ""),
                "distance": p.get("distance", ""),
                "type": p.get("type", ""),
                "typecode": typecode,
                "rating": biz_ext.get("rating", "") if isinstance(biz_ext, dict) else "",
                "cost": biz_ext.get("cost", "") if isinstance(biz_ext, dict) else "",
                "photos": [ph.get("url", "") for ph in photos] if isinstance(photos, list) else [],
                "longitude": plng,
                "latitude": plat,
            }

            placed = False
            for cat, prefix in [("scenic", "11"), ("food", "05"), ("shopping", "06"), ("coffee", "0503"), ("park", "1101"), ("cinema", "0806"), ("hotel", "10"), ("museum", "1401")]:
                if typecode.startswith(prefix):
                    categorized[cat].append(item)
                    placed = True
                    break
            if not placed:
                categorized["other"].append(item)

        for k in list(categorized.keys()):
            categorized[k].sort(key=lambda x: float(x.get("distance", 999999)))

        return categorized


amap = AmapClient()
