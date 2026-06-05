"""定时任务（Plan）数据模型。"""
from __future__ import annotations

from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field


class PlanType(str, Enum):
    """任务类型枚举"""
    INTERVIEW = "interview"       # 面试练习
    LEARNING = "learning"          # 学习/阅读
    EXERCISE = "exercise"          # 运动/健康
    WRITING = "writing"            # 写作/创作
    WAKEUP = "wakeup"              # 起床提醒
    MEDITATION = "meditation"      # 冥想放松
    EVENING_REVIEW = "evening_review"  # 晚间总结
    CUSTOM = "custom"              # 自定义


class PlanStatus(str, Enum):
    """任务状态"""
    ACTIVE = "active"              # 运行中
    PAUSED = "paused"              # 已暂停
    COMPLETED = "completed"        # 已完成


class PlanDifficulty(str, Enum):
    """难度等级"""
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


class PlanCreateReq(BaseModel):
    """创建定时任务请求"""
    text: str = Field(description="用户的语音或文字输入，如「每天晚上8点我要练习产品经理面试」")
    auto_parse: bool = Field(default=True, description="是否自动解析意图和配置")


class PlanUpdateReq(BaseModel):
    """更新定时任务请求"""
    time: Optional[str] = None  # HH:MM
    plan_type: Optional[PlanType] = None
    target: Optional[str] = None
    content_requirement: Optional[str] = None
    difficulty: Optional[PlanDifficulty] = None
    voice_type: Optional[str] = None
    status: Optional[PlanStatus] = None
    tag: Optional[str] = None
    paused_until: Optional[int] = None  # 暂停截止时间戳，0=永久暂停


class PauseDurationReq(BaseModel):
    """暂停指定天数请求"""
    duration_days: int = Field(default=1, ge=1, le=365, description="暂停天数")


class PlanResp(BaseModel):
    """定时任务响应"""
    id: str
    time: str  # HH:MM
    plan_type: PlanType
    target: str = ""
    content_requirement: str = ""
    difficulty: PlanDifficulty = PlanDifficulty.NORMAL
    voice_type: str = "zh-CN-XiaoxiaoNeural"
    status: PlanStatus = PlanStatus.ACTIVE
    tag: str = ""
    paused_until: int = 0
    last_pushed_at: Optional[int] = None
    push_count: int = 0
    created_at: int = 0
    updated_at: int = 0
    # 解析确认信息
    confirm_message: str = ""


class PlanParseResult(BaseModel):
    """意图解析结果"""
    time: str                          # HH:MM
    plan_type: PlanType
    target: str = ""
    content_requirement: str = ""
    difficulty: PlanDifficulty = PlanDifficulty.NORMAL
    tag: str = ""
    confirm_message: str = ""


class PushHistory(BaseModel):
    """推送历史"""
    id: str
    plan_id: str
    pushed_at: int
    content_text: str = ""
    tts_path: str = ""
    listened: bool = False


class PlanListResp(BaseModel):
    """定时任务列表响应"""
    plans: List[PlanResp]
    total: int


class WeeklySummary(BaseModel):
    """本周总结"""
    week_start: str
    week_end: str
    total_pushes: int
    completed_pushes: int
    streak_days: int
    by_type: dict  # {plan_type: count}
    summary_text: str = ""