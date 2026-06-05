"""定时任务调度器 —— 基于 APScheduler 管理所有用户的定时任务触发。"""
from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.logging import get_logger
from app.core.plan_db import (
    list_active_plans, get_plans_by_time, get_plan,
    update_plan, add_push_history, get_recent_push_texts,
    get_user_location, get_plans_to_auto_resume,
)
from app.models.plan_models import PlanType
from app.services.plan_content_service import plan_content_service
from app.services.edge_tts_service import edge_tts_service
from app.services.amap_service import amap

logger = get_logger(__name__)

# 全局调度器
scheduler = AsyncIOScheduler()

# 存储推送结果供前端轮询  {push_id: {push_data, created_at}}
_pending_pushes: dict = {}


class PlanSchedulerService:
    """定时任务调度服务"""

    def __init__(self):
        self._initialized = False

    async def start(self):
        """启动调度器，加载所有活跃任务。"""
        if self._initialized:
            return

        # 添加每分钟检查任务
        scheduler.add_job(
            self._check_and_execute,
            CronTrigger(minute="*"),
            id="plan_minute_check",
            name="定时任务每分钟检查",
            replace_existing=True,
        )

        scheduler.start()
        self._initialized = True
        logger.info("定时任务调度器已启动")

        # 立即加载并检查一次
        await self._check_and_execute()

    async def stop(self):
        """停止调度器。"""
        if scheduler.running:
            scheduler.shutdown(wait=False)
        self._initialized = False
        logger.info("定时任务调度器已停止")

    async def refresh(self):
        """刷新任务列表（新增/删除任务后调用）。"""
        # 不需要额外操作，_check_and_execute 每次都从数据库读取最新列表
        logger.info("调度器任务列表已刷新")

    async def _check_and_execute(self):
        """每分钟检查一次，执行到点的定时任务 + 自动恢复到期暂停任务。"""
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        logger.debug("定时检查 | time=%s", current_time)

        try:
            # ── 自动恢复：将 paused_until 到期的任务恢复为 active ──
            plans_to_resume = await get_plans_to_auto_resume()
            for p in plans_to_resume:
                await update_plan(p["id"], {"status": "active", "paused_until": 0})
                logger.info("自动恢复任务 | plan_id=%s type=%s", p["id"], p.get("plan_type", ""))

            # ── 执行到点任务 ──
            plans = await get_plans_by_time(current_time)
            if not plans:
                return

            logger.info("触发定时任务 | time=%s count=%d", current_time, len(plans))

            for plan in plans:
                try:
                    await self._execute_plan(plan, now)
                except Exception as e:
                    logger.exception("执行定时任务失败 | plan_id=%s error=%s", plan["id"], str(e))

        except Exception as e:
            logger.exception("定时检查异常 | error=%s", str(e))

    async def _execute_plan(self, plan: dict, now: datetime):
        """
        执行单个定时任务：
        1. 获取近3天推送历史（去重）
        2. 获取场景数据（用于联动）
        3. 调用 DeepSeek 生成内容
        4. 调用 Edge-TTS 合成语音
        5. 保存推送历史
        6. 更新任务状态
        """
        plan_id = plan["id"]
        plan_type = PlanType(plan["plan_type"])
        target = plan.get("target", "")
        content_requirement = plan.get("content_requirement", "")
        difficulty = plan.get("difficulty", "normal")
        voice_type = plan.get("voice_type", "zh-CN-XiaoxiaoNeural")
        tag = plan.get("tag", "")

        logger.info(
            "执行定时任务 | id=%s type=%s target=%s",
            plan_id, plan_type.value, target[:30],
        )

        # 1. 获取近3天推送历史
        recent_texts = await get_recent_push_texts(plan_id, days=3)

        # 2. 获取场景数据（用于联动）
        scene_data = await self._get_scene_data(tag)

        # 3. 生成内容
        from app.models.plan_models import PlanDifficulty
        try:
            diff = PlanDifficulty(difficulty)
        except ValueError:
            diff = PlanDifficulty.NORMAL

        content = await plan_content_service.generate(
            plan_type=plan_type,
            target=target,
            content_requirement=content_requirement,
            difficulty=diff,
            recent_texts=recent_texts,
            scene_data=scene_data,
        )

        # 4. 构建语音播报文本
        voice_text = plan_content_service.build_voice_text(
            plan_type=plan_type,
            content=content,
            scene_data=scene_data,
        )

        # 5. 合成语音
        tts_path = await edge_tts_service.synthesize(
            text=voice_text,
            voice=voice_type,
        )

        tts_url = edge_tts_service.get_audio_url(tts_path) if tts_path else ""

        # 6. 保存推送历史
        push_id = f"push_{uuid.uuid4().hex[:12]}"
        pushed_at = int(time.time())
        await add_push_history({
            "id": push_id,
            "plan_id": plan_id,
            "pushed_at": pushed_at,
            "content_text": voice_text,
            "tts_path": tts_path or "",
            "listened": 0,
        })

        # 7. 更新任务状态
        await update_plan(plan_id, {
            "last_pushed_at": pushed_at,
            "push_count": (plan.get("push_count", 0) or 0) + 1,
        })

        # 8. 存储推送结果供前端获取（按 push_id 存储，带时间戳）
        push_data = {
            "plan_id": plan_id,
            "push_id": push_id,
            "plan_type": plan_type.value,
            "target": target,
            "voice_text": voice_text,
            "tts_url": tts_url,
            "content": content,
            "pushed_at": pushed_at,
        }
        _pending_pushes[push_id] = {
            "data": push_data,
            "created_at": pushed_at,
        }

        logger.info(
            "定时任务执行成功 | plan_id=%s push_id=%s tts=%s",
            plan_id, push_id, "ok" if tts_path else "failed",
        )

    async def _get_scene_data(self, tag: str = "") -> dict:
        """获取场景数据（与现有场景感知系统联动）。

        优先使用 plan.tag 中的坐标，否则使用 user_state 中存储的最近位置。
        """
        scene_data = {}
        lat, lng = None, None

        # 1. 尝试从 plan.tag 解析坐标（格式：lat,lng）
        if tag and "," in tag:
            try:
                parts = tag.split(",")
                lat = float(parts[0].strip())
                lng = float(parts[1].strip())
            except (ValueError, IndexError):
                pass

        # 2. 回退到 user_state 存储的最近位置
        if lat is None or lng is None:
            loc = await get_user_location()
            if loc:
                lat = loc["lat"]
                lng = loc["lng"]

        if lat is None or lng is None:
            return scene_data

        try:
            # 获取逆地理编码
            geo = await amap.reverse_geocode(lng, lat)
            if not geo.get("error"):
                scene_data["location"] = {
                    "city": geo.get("city", ""),
                    "district": geo.get("district", ""),
                    "address": geo.get("formatted_address", ""),
                    "adcode": geo.get("adcode", ""),
                }

                # 获取天气
                adcode = geo.get("adcode", "")
                city = geo.get("city", "")
                if adcode or city:
                    weather_data = (
                        await amap.weather(adcode=adcode) if adcode
                        else await amap.weather(city=city)
                    )
                    if not weather_data.get("error"):
                        scene_data["weather"] = weather_data

                # 获取周边 POI（运动类任务需要知道附近健身房等）
                try:
                    poi_data = await amap.search_around_all(lng, lat, radius=1500)
                    if not poi_data.get("error") and poi_data.get("pois"):
                        # 只保留前5个最近的 POI
                        scene_data["nearby_pois"] = poi_data["pois"][:5]
                        scene_data["poi_summary"] = poi_data.get("summary", {})
                except Exception as e:
                    logger.debug("获取周边 POI 失败 | error=%s", str(e))

        except Exception as e:
            logger.warning("获取场景数据失败 | error=%s", str(e))

        return scene_data

    def get_pending_push(self, plan_id: str) -> dict | None:
        """获取待推送的任务数据（供前端轮询，按 plan_id 查找最新一条）。"""
        for push_id, entry in list(_pending_pushes.items()):
            if entry["data"]["plan_id"] == plan_id:
                return _pending_pushes.pop(push_id, {}).get("data")
        return None

    def get_all_pending_pushes(self) -> list:
        """获取所有待推送数据（不自动清除，超过30分钟的自动清理）。"""
        now = int(time.time())
        expired = []
        pushes = []
        for push_id, entry in _pending_pushes.items():
            if now - entry["created_at"] > 1800:  # 30分钟过期
                expired.append(push_id)
            else:
                pushes.append(entry["data"])
        for pid in expired:
            _pending_pushes.pop(pid, None)
        return pushes

    def ack_pending_push(self, push_id: str) -> bool:
        """前端确认收到推送，从待推送列表中移除。"""
        return _pending_pushes.pop(push_id, None) is not None


# 全局单例
plan_scheduler = PlanSchedulerService()