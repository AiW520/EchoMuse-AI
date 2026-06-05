"""每日定点规划与语音播报 API。"""
from __future__ import annotations

import datetime
import time
import uuid
from fastapi import APIRouter, Depends, Query
from typing import Optional
from pydantic import BaseModel

from app.core.security import api_key_dependency, rate_limit_dependency
from app.core.logging import get_logger
from app.models.schemas import Envelope
from app.models.plan_models import (
    PlanCreateReq, PlanUpdateReq, PauseDurationReq,
    PlanResp, PlanListResp, PushHistory, WeeklySummary,
    PlanType, PlanDifficulty, PlanStatus,
)
from app.core.plan_db import (
    list_all_plans, get_plan, create_plan, update_plan,
    delete_plan, get_push_history, get_weekly_push_counts,
    set_user_location, get_user_location, get_today_push_history,
)
from app.services.plan_parser_service import plan_parser
from app.services.plan_scheduler_service import plan_scheduler
from app.services.edge_tts_service import edge_tts_service

logger = get_logger(__name__)

router = APIRouter(
    prefix="/plans",
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
    tags=["plans"],
)

# ═══════════════════════════════════════════════════════════════════
# 注意：固定路径路由必须在 /{plan_id} 动态路由之前定义，
#       否则 /voices、/weekly-summary 等会被 path 参数捕获。
# ═══════════════════════════════════════════════════════════════════


# ── 定时任务 CRUD（列表 + 创建） ────────────────────────────────────

@router.get("", response_model=Envelope)
async def list_plans_api():
    """获取所有定时任务列表。"""
    t0 = time.monotonic()
    plans = await list_all_plans()

    result = []
    for p in plans:
        plan_resp = {
            "id": p["id"],
            "time": p["time"],
            "plan_type": p["plan_type"],
            "target": p.get("target", ""),
            "content_requirement": p.get("content_requirement", ""),
            "difficulty": p.get("difficulty", "normal"),
            "voice_type": p.get("voice_type", "zh-CN-XiaoxiaoNeural"),
            "status": p.get("status", "active"),
            "tag": p.get("tag", ""),
            "paused_until": p.get("paused_until", 0),
            "last_pushed_at": p.get("last_pushed_at"),
            "push_count": p.get("push_count", 0),
            "created_at": p.get("created_at", 0),
            "updated_at": p.get("updated_at", 0),
            "confirm_message": p.get("confirm_message", ""),
        }
        result.append(plan_resp)

    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"plans": result, "total": len(result)}, elapsed_ms=elapsed)


@router.post("", response_model=Envelope)
async def create_plan_api(req: PlanCreateReq):
    """创建定时任务 —— 支持语音/文字输入，自动解析意图。"""
    t0 = time.monotonic()

    if req.auto_parse:
        parsed = await plan_parser.parse(req.text)
        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        plan_data = {
            "id": plan_id,
            "time": parsed.time,
            "plan_type": parsed.plan_type.value,
            "target": parsed.target,
            "content_requirement": parsed.content_requirement,
            "difficulty": parsed.difficulty.value,
            "voice_type": "zh-CN-XiaoxiaoNeural",
            "status": "active",
        }
        created = await create_plan(plan_data)
        created["confirm_message"] = parsed.confirm_message

        await plan_scheduler.refresh()

        elapsed = int((time.monotonic() - t0) * 1000)
        return Envelope(data=created, elapsed_ms=elapsed)
    else:
        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        plan_data = {
            "id": plan_id,
            "time": req.text,
            "plan_type": "custom",
            "status": "active",
        }
        created = await create_plan(plan_data)
        await plan_scheduler.refresh()

        elapsed = int((time.monotonic() - t0) * 1000)
        return Envelope(data=created, elapsed_ms=elapsed)


# ── 固定路径路由（必须在 /{plan_id} 之前定义） ──────────────────────

@router.get("/voices", response_model=Envelope)
async def get_voices_api():
    """获取可用音色列表。"""
    voices = edge_tts_service.get_available_voices()
    return Envelope(data={"voices": voices})


class TTSRequest(BaseModel):
    text: str
    voice: str = "zh-CN-XiaoxiaoNeural"


@router.post("/tts", response_model=Envelope)
async def synthesize_tts_api(req: TTSRequest):
    """合成语音。"""
    t0 = time.monotonic()
    path = await edge_tts_service.synthesize(req.text, req.voice)
    url = edge_tts_service.get_audio_url(path) if path else ""
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"audio_url": url, "text": req.text}, elapsed_ms=elapsed)


@router.get("/weekly-summary", response_model=Envelope)
async def weekly_summary_api():
    """获取本周推送总结。"""
    import datetime
    t0 = time.monotonic()
    stats = await get_weekly_push_counts()

    now = datetime.datetime.now()
    week_start = now - datetime.timedelta(days=now.weekday())
    week_end = week_start + datetime.timedelta(days=6)

    summary = WeeklySummary(
        week_start=week_start.strftime("%Y-%m-%d"),
        week_end=week_end.strftime("%Y-%m-%d"),
        total_pushes=stats["total_pushes"],
        completed_pushes=stats["total_pushes"],
        streak_days=0,
        by_type=stats["by_type"],
        summary_text=f"本周共推送 {stats['total_pushes']} 次任务",
    )

    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data=summary.model_dump(), elapsed_ms=elapsed)


@router.get("/pending-pushes", response_model=Envelope)
async def get_pending_pushes_api():
    """获取待推送任务数据（前端轮询）。"""
    pushes = plan_scheduler.get_all_pending_pushes()
    return Envelope(data={"pushes": pushes, "count": len(pushes)})


@router.post("/pending-pushes/{push_id}/ack", response_model=Envelope)
async def ack_pending_push_api(push_id: str):
    """确认收到推送（前端关闭弹窗后调用）。"""
    ok = plan_scheduler.ack_pending_push(push_id)
    return Envelope(data={"push_id": push_id, "acknowledged": ok})


class LocationUpdateReq(BaseModel):
    lat: float
    lng: float


@router.post("/location", response_model=Envelope)
async def update_location_api(req: LocationUpdateReq):
    """更新用户位置（供场景联动使用）。"""
    t0 = time.monotonic()
    await set_user_location(req.lat, req.lng)
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"lat": req.lat, "lng": req.lng}, elapsed_ms=elapsed)


@router.get("/location", response_model=Envelope)
async def get_location_api():
    """获取用户最近位置。"""
    loc = await get_user_location()
    return Envelope(data=loc)


@router.get("/today-timeline", response_model=Envelope)
async def today_timeline_api():
    """获取今日推送时间线。"""
    t0 = time.monotonic()
    history = await get_today_push_history()

    timeline = []
    for h in history:
        pushed_at = h.get("pushed_at", 0)
        time_str = ""
        if pushed_at:
            time_str = datetime.datetime.fromtimestamp(pushed_at).strftime("%H:%M")
        timeline.append({
            "time": time_str,
            "plan_type": h.get("plan_type", ""),
            "target": h.get("target", ""),
            "content_text": h.get("content_text", ""),
            "tts_path": h.get("tts_path", ""),
            "listened": bool(h.get("listened", False)),
        })

    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"timeline": timeline, "count": len(timeline)}, elapsed_ms=elapsed)


# ── 动态路径路由（/{plan_id}） ─────────────────────────────────────

@router.get("/{plan_id}", response_model=Envelope)
async def get_plan_api(plan_id: str):
    """获取单个定时任务详情。"""
    t0 = time.monotonic()
    plan = await get_plan(plan_id)
    if not plan:
        return Envelope(ok=False, error="任务不存在", data=None)

    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data=plan, elapsed_ms=elapsed)


@router.put("/{plan_id}", response_model=Envelope)
async def update_plan_api(plan_id: str, req: PlanUpdateReq):
    """更新定时任务。"""
    t0 = time.monotonic()
    plan = await get_plan(plan_id)
    if not plan:
        return Envelope(ok=False, error="任务不存在", data=None)

    updates = {}
    if req.time is not None:
        updates["time"] = req.time
    if req.plan_type is not None:
        updates["plan_type"] = req.plan_type.value
    if req.target is not None:
        updates["target"] = req.target
    if req.content_requirement is not None:
        updates["content_requirement"] = req.content_requirement
    if req.difficulty is not None:
        updates["difficulty"] = req.difficulty.value
    if req.voice_type is not None:
        updates["voice_type"] = req.voice_type
    if req.status is not None:
        updates["status"] = req.status.value
    if req.tag is not None:
        updates["tag"] = req.tag
    if req.paused_until is not None:
        updates["paused_until"] = req.paused_until

    if updates:
        updated = await update_plan(plan_id, updates)
        await plan_scheduler.refresh()
    else:
        updated = plan

    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data=updated, elapsed_ms=elapsed)


@router.delete("/{plan_id}", response_model=Envelope)
async def delete_plan_api(plan_id: str):
    """删除定时任务。"""
    t0 = time.monotonic()
    deleted = await delete_plan(plan_id)
    if not deleted:
        return Envelope(ok=False, error="任务不存在或删除失败", data=None)

    await plan_scheduler.refresh()
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"deleted": True}, elapsed_ms=elapsed)


# ── 任务控制 ──────────────────────────────────────────────────────

@router.post("/{plan_id}/pause", response_model=Envelope)
async def pause_plan_api(plan_id: str):
    """暂停定时任务。"""
    t0 = time.monotonic()
    updated = await update_plan(plan_id, {"status": "paused"})
    if not updated:
        return Envelope(ok=False, error="任务不存在", data=None)
    await plan_scheduler.refresh()
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data=updated, elapsed_ms=elapsed)


@router.post("/{plan_id}/pause-week", response_model=Envelope)
async def pause_plan_week_api(plan_id: str, req: PauseDurationReq):
    """暂停定时任务 N 天，到期后自动恢复。"""
    t0 = time.monotonic()
    plan = await get_plan(plan_id)
    if not plan:
        return Envelope(ok=False, error="任务不存在", data=None)

    now = int(time.time())
    paused_until = now + req.duration_days * 86400
    updated = await update_plan(plan_id, {
        "status": "paused",
        "paused_until": paused_until,
    })
    await plan_scheduler.refresh()

    resume_date = datetime.datetime.fromtimestamp(paused_until).strftime("%m月%d日 %H:%M")
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={
        **updated,
        "resume_at": resume_date,
        "resume_hint": f"将在 {resume_date} 自动恢复",
    }, elapsed_ms=elapsed)


@router.post("/{plan_id}/resume", response_model=Envelope)
async def resume_plan_api(plan_id: str):
    """恢复定时任务。"""
    t0 = time.monotonic()
    updated = await update_plan(plan_id, {"status": "active", "paused_until": 0})
    if not updated:
        return Envelope(ok=False, error="任务不存在", data=None)
    await plan_scheduler.refresh()
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data=updated, elapsed_ms=elapsed)


# ── 推送历史 ──────────────────────────────────────────────────────

@router.get("/{plan_id}/history", response_model=Envelope)
async def get_plan_history_api(plan_id: str, limit: int = Query(default=30, le=100)):
    """获取任务推送历史。"""
    t0 = time.monotonic()
    history = await get_push_history(plan_id, limit)
    elapsed = int((time.monotonic() - t0) * 1000)
    return Envelope(data={"history": history, "total": len(history)}, elapsed_ms=elapsed)