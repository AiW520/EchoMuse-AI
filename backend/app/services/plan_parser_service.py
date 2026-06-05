"""定时任务意图解析服务 —— 将用户语音/文字解析为任务配置。"""
from __future__ import annotations

import json
import re
from typing import Optional

from app.core.logging import get_logger
from app.models.plan_models import (
    PlanType, PlanDifficulty, PlanParseResult,
)
from app.services.llm import llm

logger = get_logger(__name__)

# 解析 Prompt
PLAN_PARSE_SYSTEM = """你是一个精准的定时任务解析器。根据用户的输入，解析出定时任务配置。

═══════ 重要：内容策展类 vs 学习类的区别 ═══════

用户说"推送xxx"、"推荐xxx"、"给我xxx的内容"、"播报xxx新闻/博客/资讯"：
→ 这是【内容策展】，plan_type 设为 "custom"
→ content_requirement 要详细描述用户要什么内容，越具体越好
  如"每天精选1篇昨天最火热的技术博客，含标题、核心观点、值得关注的理由"
→ target 要概括主题领域（如"技术博客"、"AI资讯"、"科技新闻"）

用户说"学习xxx"、"我要学xxx"、"教我xxx"、"练习xxx"：
→ 这才是【学习任务】，plan_type 设为 "learning"

关键区别："推送xxx博客/资讯" ≠ "学习"，不要归到 learning！

═══════ 任务类型 ═══════

- custom: 内容推送/资讯策展/自定义
  适用："每天8:50推送昨天最火热的技术博客"
  适用："每天晚上10点给我播报今日AI热点"
  适用："每天早上9点推送昨天的科技圈大事"
  
- interview: 面试练习（"练习面试"、"准备面试题"）
- learning: 学习/阅读（"学习Python"、"阅读30分钟"、"教我英语"）
- exercise: 运动/健康（"运动15分钟"、"提醒我起来活动"）
- writing: 写作/创作（"推送写作主题"、"练习写作"、"写作灵感"）
- wakeup: 起床提醒（"叫我起床"、"早上提醒"）
- meditation: 冥想放松（"冥想"、"放松一下"、"正念练习"）
- evening_review: 晚间总结（"晚间回顾"、"睡前总结"、"今天总结"）

难度：easy / normal / hard，默认 normal。

═══════ 返回 JSON ═══════

{
  "time": "08:50",
  "plan_type": "custom",
  "target": "技术博客",
  "content_requirement": "每天精选1篇昨天最火热的技术博客，涵盖AI/编程/架构领域，含标题、核心观点摘要、为什么值得关注，播报控制在60秒以内",
  "difficulty": "normal",
  "confirm_message": "已设置 ✅\\n⏰ 每天早上8:50准时推送\\n📋 每天精选1篇昨天最火热的技术博客\\n🎙️ 到点语音播报\\n💡 随时可以说「换个方向」「加大信息量」「今天休息」来调整"
}

时间默认 20:00，类型默认 custom。
返回纯 JSON，不要 markdown 包裹。
"""

PLAN_PARSE_USER = "用户输入：\n\n{text}\n\n请直接返回 JSON。"


# 正则备用解析（LLM 不可用时）
TIME_PATTERNS = [
    (r'(?:早上|早晨|上午)(\d{1,2})[点时]', lambda m: f"{int(m.group(1)):02d}:00"),
    (r'(?:中午|下午)(\d{1,2})[点时]', lambda m: f"{int(m.group(1)) + 12:02d}:00"),
    (r'(?:晚上|夜间)(\d{1,2})[点时]', lambda m: f"{int(m.group(1)) + 12:02d}:00" if int(m.group(1)) < 12 else f"{int(m.group(1)):02d}:00"),
    (r'(\d{1,2})[:：](\d{2})', lambda m: f"{int(m.group(1)):02d}:{int(m.group(2)):02d}"),
    (r'(\d{1,2})[点时]', lambda m: f"{int(m.group(1)):02d}:00"),
]

TYPE_KEYWORDS = {
    PlanType.INTERVIEW: ["面试", "面试题", "面试练习", "产品经理面试", "技术面试"],
    PlanType.LEARNING: ["学习", "阅读", "看书", "课程", "知识", "Python", "编程", "英语"],
    PlanType.EXERCISE: ["运动", "锻炼", "跑步", "健身", "HIIT", "起来活动", "拉伸", "瑜伽"],
    PlanType.WRITING: ["写作", "创作", "写文章", "文案", "博客", "文章", "写作主题"],
    PlanType.WAKEUP: ["起床", "叫醒", "早安", "早上好", "起床提醒", "闹钟"],
    PlanType.MEDITATION: ["冥想", "放松", "正念", "打坐", "静心", "呼吸练习"],
    PlanType.EVENING_REVIEW: ["晚间总结", "睡前总结", "今天总结", "每日回顾", "晚间回顾", "睡前回顾"],
}

DIFFICULTY_KEYWORDS = {
    PlanDifficulty.EASY: ["简单", "入门", "基础", "初级", "轻松"],
    PlanDifficulty.HARD: ["难", "困难", "进阶", "高级", "加大难度", "挑战"],
}


class PlanParserService:
    """定时任务意图解析服务"""

    async def parse(self, text: str) -> PlanParseResult:
        """解析用户输入，返回任务配置。"""
        if not text.strip():
            return self._default_result()

        # 优先使用 LLM 解析
        if llm.configured:
            try:
                return await self._llm_parse(text)
            except Exception as e:
                logger.warning("LLM 解析定时任务失败，使用规则匹配 | error=%s", str(e))

        # 备用：规则匹配
        return self._rule_parse(text)

    async def _llm_parse(self, text: str) -> PlanParseResult:
        """使用 LLM 解析。"""
        msgs = [
            {"role": "system", "content": PLAN_PARSE_SYSTEM},
            {"role": "user", "content": PLAN_PARSE_USER.format(text=text)},
        ]
        raw = await llm.chat(msgs, temperature=0.3)
        # 清理可能的 markdown 包裹
        s = raw.strip()
        if s.startswith("```"):
            s = s.strip("`")
            if s.startswith("json"):
                s = s[4:]
        data = json.loads(s)

        return PlanParseResult(
            time=data.get("time", "20:00"),
            plan_type=PlanType(data.get("plan_type", "custom")),
            target=data.get("target", text[:30]),
            content_requirement=data.get("content_requirement", ""),
            difficulty=PlanDifficulty(data.get("difficulty", "normal")),
            confirm_message=data.get("confirm_message", self._build_confirm(data)),
        )

    def _rule_parse(self, text: str) -> PlanParseResult:
        """规则匹配（备用方案）。"""
        # 解析时间
        time_str = "20:00"
        for pattern, extractor in TIME_PATTERNS:
            match = re.search(pattern, text)
            if match:
                time_str = extractor(match)
                break

        # 解析类型
        plan_type = PlanType.CUSTOM
        for ptype, keywords in TYPE_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    plan_type = ptype
                    break
            if plan_type != PlanType.CUSTOM:
                break

        # 解析难度
        difficulty = PlanDifficulty.NORMAL
        for diff, keywords in DIFFICULTY_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    difficulty = diff
                    break

        # 构建确认消息
        data = {
            "time": time_str,
            "plan_type": plan_type.value,
            "target": text[:30],
            "content_requirement": "",
            "difficulty": difficulty.value,
        }
        return PlanParseResult(
            time=time_str,
            plan_type=plan_type,
            target=text[:30],
            content_requirement="",
            difficulty=difficulty,
            confirm_message=self._build_confirm(data),
        )

    def _build_confirm(self, data: dict) -> str:
        """构建确认回复消息。"""
        time_str = data.get("time", "20:00")
        plan_type = data.get("plan_type", "custom")
        target = data.get("target", "")

        type_emoji = {
            "interview": "🎯",
            "learning": "📚",
            "exercise": "💪",
            "writing": "✍️",
            "wakeup": "🌅",
            "meditation": "🧘",
            "evening_review": "🌙",
            "custom": "📌",
        }
        emoji = type_emoji.get(plan_type, "📌")

        type_desc = {
            "interview": "面试练习",
            "learning": "学习任务",
            "exercise": "运动提醒",
            "writing": "写作主题",
            "wakeup": "起床提醒",
            "meditation": "冥想放松",
            "evening_review": "晚间总结",
            "custom": "定时提醒",
        }
        desc = type_desc.get(plan_type, "定时提醒")

        hour = int(time_str.split(":")[0])
        period = "早上" if hour < 12 else ("下午" if hour < 18 else "晚上")

        return (
            f"已设置 ✅\n"
            f"⏰ 每{period}{time_str}准时推送{desc}\n"
            f"{emoji} 目标：{target}\n"
            f"🎙️ 到点语音播报\n"
            f"💡 随时可以说「换个类型」「加大难度」「今天休息」来调整"
        )

    def _default_result(self) -> PlanParseResult:
        return PlanParseResult(
            time="20:00",
            plan_type=PlanType.CUSTOM,
            target="",
            content_requirement="",
            difficulty=PlanDifficulty.NORMAL,
            confirm_message="请告诉我你想设定什么样的定时任务，例如：\n「每天晚上8点我要练习产品经理面试」",
        )


plan_parser = PlanParserService()