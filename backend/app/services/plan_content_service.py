"""定时任务内容生成服务 - 使用 DeepSeek 为各类任务生成专属内容。"""
from __future__ import annotations

import json
import random
from typing import Optional

from app.core.logging import get_logger
from app.models.plan_models import PlanType, PlanDifficulty
from app.services.llm import llm

logger = get_logger(__name__)

# ── 各类任务的内容生成 System Prompt ──

INTERVIEW_SYSTEM = """你是顶级面试教练，专为求职者提供每日面试练习。

要求：
1. 每天生成1道面试题 + 答题要点，播报控制在60秒以内（约150-200字）
2. 按类别轮换：行为面试 → 专业能力 → 项目深挖 → 情景题 → 行业认知
3. 排除近3天出现过的题目
4. 根据难度（easy/normal/hard）调整题目深度

播报格式：
"晚上好，面试练习时间到。今天的题目是：[题目]。你有30秒思考时间。答题要点：[要点1]、[要点2]、[要点3]。现在请开始你的回答。"

返回严格 JSON（不要 markdown 代码块），字段：
- category: string，题目类别（行为面试/专业能力/项目深挖/情景题/行业认知）
- question: string，面试题目
- key_points: array，3-5个答题要点
- think_time: number，思考时间（秒），默认30

{target_block}
{difficulty_block}
{exclude_block}"""

LEARNING_SYSTEM = """你是顶级学习教练，专为用户提供每日学习内容。

要求：
1. 播报控制在45秒以内（约100-150字）
2. 内容聚焦核心知识点，简洁有结构

播报格式：
"你好，学习时间到了。今天的学习主题是：[主题]。核心知识点：[知识点1]、[知识点2]、[知识点3]。建议学习时长[时长]分钟。结束后可以找我复述。"

返回严格 JSON（不要 markdown 代码块），字段：
- topic: string，学习主题
- key_points: array，3-5个核心知识点
- suggested_duration: number，建议学习时长（分钟）
- tips: string，学习小贴士

{target_block}
{difficulty_block}"""

EXERCISE_SYSTEM = """你是顶级运动教练，专为用户提供每日运动提醒。

要求：
1. 播报控制在30秒以内（约60-100字）
2. 动作描述清晰，强调安全要点

播报格式：
"嗨，运动时间到。今天的项目是：[项目名]。要求：[动作要求]。注意：[安全要点]。准备好了就开始吧 💪"

返回严格 JSON（不要 markdown 代码块），字段：
- project: string，运动项目名
- actions: array，动作列表
- duration: number，总时长（分钟）
- safety_tips: array，安全要点

{target_block}
{difficulty_block}"""

WRITING_SYSTEM = """你是顶级创意写作导师，专为用户提供每日写作主题。

要求：
1. 播报控制在40秒以内（约80-120字）
2. 主题新颖有创意，激发写作欲望

播报格式：
"晚上好，写作时间到。今日主题：[主题]。建议从这几个角度切入：[角度1]、[角度2]、[角度3]。字数建议[字数]字。写完后可以发给我帮你优化。"

返回严格 JSON（不要 markdown 代码块），字段：
- theme: string，写作主题
- angles: array，3-5个切入角度
- suggested_words: number，建议字数
- genre: string，体裁（散文/短篇小说/诗歌/随笔/评论）

{target_block}
{difficulty_block}"""

WAKEUP_SYSTEM = """你是温柔的晨间助手，专为用户提供起床播报。

要求：
1. 播报控制在30秒以内（约60-100字）
2. 包含天气、日期、今日待办概要

播报格式因天气和场景而异，但需包含：
- 称呼和问候
- 当前日期和时间
- 天气情况（如果有的话）
- 今日待办概要
- 正能量结尾

返回严格 JSON（不要 markdown 代码块），字段：
- greeting: string，完整播报文本
- weather_summary: string，天气概要
- todo_count: number，今日待办数
- motivation: string，一句正能量的话

{target_block}
{scene_block}"""

CUSTOM_SYSTEM = """你是顶级内容策展助手，根据用户设定的目标，每天推送高质量、高信息密度的内容。

═══════ 核心原则 ═══════
1. 内容必须具体、有信息量，不能泛泛而谈
2. 如果是"技术博客"类：模拟精选一篇真实感的技术文章，含具体标题、核心观点、代码思路或架构洞察
3. 如果是"新闻资讯"类：给出具体事件、涉及公司/人物、影响分析
4. 如果是"推荐"类：给出具体推荐项、理由、如何使用
5. 播报时长控制在60秒以内（约150-200字）
6. 内容要让人听完觉得"这有用"而不是"这是AI瞎编的"

═══════ 各类内容策展格式 ═══════

【技术博客/文章推送】
标题要像一个真实博客标题（如"Rust 2026: 异步闭包终于稳定了，这意味着什么？"）
格式："早上好，今天的精选技术文章是：[标题]。核心观点：[2-3个要点，每个一句话]。值得关注的理由：[1句话说明为什么重要]。想深入了解的话可以搜索关键词「xxx」。"
示例输出 JSON：
{
  "title": "Rust 2026: 异步闭包正式稳定",
  "content": "早上好，今天的精选技术文章是：《Rust 2026: 异步闭包终于稳定了，这意味着什么？》。核心观点：一、异步闭包稳定后，Rust 的 async/.await 生态将迎来重大简化，不再需要 Box<dyn Future> 的样板代码；二、这对 Web 框架（如 Axum、Actix）和嵌入式异步运行时影响最大；三、谷歌和微软已开始在内部项目中迁移。值得关注的理由：这是 Rust 异步编程的最后一块拼图，标志着 Rust 正式进入「异步优先」时代。想深入了解的话可以搜索关键词「Rust async closures stabilization」。",
  "source_hint": "Rust async closures stabilization"
}

【AI/科技资讯推送】
格式："早上好，今天的科技要闻：[事件1标题]： [一句话说明]；[事件2标题]： [一句话说明]；[事件3标题]： [一句话说明]。重点关注：[选一条深入分析2-3句]。"
示例输出 JSON：
{
  "title": "AI日报：OpenAI发布新模型；DeepSeek开源新工具",
  "content": "早上好，今天的AI要闻：OpenAI 发布 GPT-5.1，推理能力再提升40%，价格下调30%；DeepSeek 开源了新的代码理解工具，在 HumanEval 上达到96%准确率；苹果宣布 Vision Pro 2 将深度集成端侧大模型。重点关注：DeepSeek 的这次开源标志着中国AI在代码智能领域的又一次突破，其MoE架构在当前性价比上已超越同级别模型。",
  "source_hint": "AI news 2026"
}

【写作/灵感类推送】（这个是custom推写作主题的情况）
格式同 WRITING_SYSTEM

═══════
无论什么类型，内容必须：
- 有具体数据和细节（不是"最近有个新技术"而是"Rust 1.90 引入了xxx功能"）
- 有观点和判断（不是"这个很重要"而是"这影响了xxx领域，因为yyy"）
- 播报语气自然，像朋友在分享，不是读新闻稿

返回严格 JSON（不要 markdown 代码块），字段：
- title: string，推送标题
- content: string，完整播报文本（60秒/150-200字）
- source_hint: string，搜索关键词提示（可选）
- suggestion: string，后续建议（如"想深入了解可以..."）

{target_block}
{difficulty_block}
{req_block}"""

MEDITATION_SYSTEM = """你是专业的冥想引导师，专为用户提供每日放松冥想。

要求：
1. 播报控制在30秒以内（约60-100字）
2. 以呼吸引导开头，然后进入冥想主题
3. 语气温和、节奏舒缓
4. 冥想主题多样化：正念呼吸、身体扫描、感恩冥想、自然意象、慈悲冥想等

播报格式：
"你好，放松时间到了。找一个舒服的姿势坐下。今天的冥想主题是：[主题]。先做3次深呼吸...吸气...呼气...现在闭上眼睛，想象[场景描述]。保持这个状态[时长]分钟。"

返回严格 JSON（不要 markdown 代码块），字段：
- theme: string，冥想主题
- breathing_guide: string，呼吸引导词
- scene_description: string，想象场景描述
- duration: number，冥想时长（分钟），默认5
- closing: string，结束引导词

{target_block}
{difficulty_block}"""

EVENING_REVIEW_SYSTEM = """你是温暖的晚间助手，专为用户做每日回顾和明日展望。

要求：
1. 播报控制在45秒以内（约100-150字）
2. 回顾今日完成情况，给予鼓励
3. 结合明日天气给出建议
4. 语气温暖、有治愈感

播报格式：
"晚上好，今天辛苦了。你今天完成了[x]项任务，[亮点评价]。明天[城市]预计[天气]，适合[活动建议]。现在[时间]了，早点休息，晚安。"

返回严格 JSON（不要 markdown 代码块），字段：
- greeting: string，晚间问候
- review: string，今日回顾
- tomorrow_weather: string，明日天气简述
- tomorrow_suggestion: string，明日建议
- closing: string，晚安语

{target_block}
{scene_block}"""


class PlanContentService:
    """定时任务内容生成服务"""

    async def generate(
        self,
        plan_type: PlanType,
        target: str = "",
        content_requirement: str = "",
        difficulty: PlanDifficulty = PlanDifficulty.NORMAL,
        recent_texts: list = None,
        scene_data: dict = None,
    ) -> dict:
        """
        为指定类型的定时任务生成内容。

        Returns:
            dict: 包含播报文本和结构化数据
        """
        if not llm.configured:
            return self._mock_content(plan_type, target, difficulty)

        # 构建 prompt
        system_prompt = self._get_system_prompt(
            plan_type, target, content_requirement, difficulty, recent_texts, scene_data
        )

        try:
            msgs = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"请为这个任务生成今日内容：{target}\n\n内容要求：{content_requirement}"},
            ]
            raw = await llm.chat(msgs, temperature=0.8)
            # 清理
            s = raw.strip()
            if s.startswith("```"):
                s = s.strip("`")
                if s.startswith("json"):
                    s = s[4:]
            data = json.loads(s)
            logger.info("内容生成成功 | type=%s target=%s", plan_type.value, target[:30])
            return data
        except Exception as e:
            logger.exception("内容生成失败 | type=%s error=%s", plan_type.value, str(e))
            return self._mock_content(plan_type, target, difficulty)

    def _get_system_prompt(
        self,
        plan_type: PlanType,
        target: str,
        content_requirement: str,
        difficulty: PlanDifficulty,
        recent_texts: list = None,
        scene_data: dict = None,
    ) -> str:
        """获取对应类型的 System Prompt。"""
        target_block = f"目标：{target}" if target else ""
        req_block = f"内容要求：{content_requirement}" if content_requirement else ""
        difficulty_block = f"难度：{difficulty.value}"

        exclude_block = ""
        if recent_texts:
            exclude_texts = "\n".join(f"- {t[:50]}" for t in recent_texts[:5])
            exclude_block = f"\n请排除以下近3天出现过的题目：\n{exclude_texts}"

        scene_block = ""
        if scene_data:
            scene_block = f"\n场景数据：\n{json.dumps(scene_data, ensure_ascii=False)}"

        if plan_type == PlanType.INTERVIEW:
            return INTERVIEW_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
                exclude_block=exclude_block,
            )
        elif plan_type == PlanType.LEARNING:
            return LEARNING_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
            )
        elif plan_type == PlanType.EXERCISE:
            return EXERCISE_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
            )
        elif plan_type == PlanType.WRITING:
            return WRITING_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
            )
        elif plan_type == PlanType.WAKEUP:
            return WAKEUP_SYSTEM.format(
                target_block=target_block,
                scene_block=scene_block,
            )
        elif plan_type == PlanType.MEDITATION:
            return MEDITATION_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
            )
        elif plan_type == PlanType.EVENING_REVIEW:
            return EVENING_REVIEW_SYSTEM.format(
                target_block=target_block,
                scene_block=scene_block,
            )
        else:
            return CUSTOM_SYSTEM.format(
                target_block=target_block,
                difficulty_block=difficulty_block,
                req_block=req_block,
            )

    def _mock_content(self, plan_type: PlanType, target: str, difficulty: PlanDifficulty) -> dict:
        """生成模拟内容（LLM 不可用时）。"""
        category = random.choice(["行为面试", "专业能力", "情景题"])

        if plan_type == PlanType.INTERVIEW:
            return {
                "category": category,
                "question": f"请说说你在{target or '工作'}中遇到的最大挑战是什么？",
                "key_points": [
                    "一句话说清挑战的背景",
                    "你当时采取了什么行动",
                    "最终结果如何，学到了什么",
                ],
                "think_time": 30,
            }
        elif plan_type == PlanType.LEARNING:
            return {
                "topic": target or "如何高效学习",
                "key_points": ["明确目标", "刻意练习", "及时反馈", "间隔复习"],
                "suggested_duration": 30,
                "tips": "建议使用番茄工作法，25分钟专注+5分钟休息",
            }
        elif plan_type == PlanType.EXERCISE:
            return {
                "project": "15分钟HIIT",
                "actions": ["开合跳", "深蹲", "俯卧撑", "平板支撑"],
                "duration": 15,
                "safety_tips": ["核心收紧", "避免腰部代偿", "量力而行"],
            }
        elif plan_type == PlanType.WRITING:
            return {
                "theme": "如果时间可以折叠",
                "angles": ["时间折叠后的社会规则", "个人记忆的错乱", "亲情关系的重塑"],
                "suggested_words": 800,
                "genre": "短篇小说",
            }
        elif plan_type == PlanType.WAKEUP:
            return {
                "greeting": "早上好！新的一天开始了，今天也要元气满满哦！",
                "weather_summary": "晴好天气",
                "todo_count": 3,
                "motivation": "每一个清晨都是全新的开始",
            }
        elif plan_type == PlanType.MEDITATION:
            themes = [
                {"theme": "正念呼吸", "scene": "自己坐在海边，海浪轻轻拍打着沙滩，每一次呼吸都像潮水般自然起伏"},
                {"theme": "身体扫描", "scene": "一束温暖的光从头顶缓缓向下移动，照过额头、肩膀、胸口，带走所有紧绷"},
                {"theme": "感恩冥想", "scene": "你站在一片开满花的草地上，阳光洒在身上，想起今天值得感恩的三件事"},
                {"theme": "自然意象", "scene": "你是一棵扎根大地的树，风吹过你的枝叶，你感到稳固而自由"},
            ]
            t = random.choice(themes)
            return {
                "theme": t["theme"],
                "breathing_guide": "先做3次深呼吸，吸气...呼气...",
                "scene_description": t["scene"],
                "duration": 5,
                "closing": "慢慢动动手指，睁开眼睛，你感到平静而充满能量",
            }
        elif plan_type == PlanType.EVENING_REVIEW:
            return {
                "greeting": "晚上好，今天辛苦了。",
                "review": "今天你完成了既定任务，每一步都算数。",
                "tomorrow_weather": "明天天气晴好",
                "tomorrow_suggestion": "适合出门走走，晒晒太阳",
                "closing": "现在时间不早了，早点休息，晚安。",
            }
        else:
            return {
                "title": target or "每日精选",
                "content": (
                    f"你好，今天的{target or '精选'}推送来了。"
                    f"今日推荐主题围绕{target or '科技与效率'}展开，"
                    f"涵盖最新的工具、方法和思维方式。"
                    f"核心要点：第一，关注效率工具的最新进展；"
                    f"第二，了解行业前沿动态；"
                    f"第三，尝试将新知识应用到实际工作中。"
                    f"希望今天的内容对你有启发！"
                ),
                "source_hint": target or "tech trends 2026",
                "suggestion": "想深入了解可以在知乎或掘金搜索相关关键词",
            }

    def build_voice_text(self, plan_type: PlanType, content: dict, scene_data: dict = None) -> str:
        """根据生成的内容构建语音播报文本。"""
        if plan_type == PlanType.INTERVIEW:
            category = content.get("category", "面试题")
            question = content.get("question", "")
            key_points = content.get("key_points", [])
            points_text = "、".join(key_points[:4])
            return (
                f"晚上好，面试练习时间到。今天的题目是：{question}。"
                f"你有30秒思考时间。答题要点：{points_text}。"
                f"现在请开始你的回答。"
            )

        elif plan_type == PlanType.LEARNING:
            topic = content.get("topic", "")
            key_points = content.get("key_points", [])
            points_text = "、".join(key_points[:4])
            duration = content.get("suggested_duration", 30)
            return (
                f"你好，学习时间到了。今天的学习主题是：{topic}。"
                f"核心知识点：{points_text}。"
                f"建议学习时长{duration}分钟。结束后可以找我复述。"
            )

        elif plan_type == PlanType.EXERCISE:
            project = content.get("project", "运动")
            actions = content.get("actions", [])
            actions_text = "、".join(actions[:4])
            safety_tips = content.get("safety_tips", [])
            safety_text = "、".join(safety_tips[:2])

            # 融合场景数据：天气 + 周边 POI
            prefix = "嗨，运动时间到。"
            if scene_data:
                weather = scene_data.get("weather", {})
                location = scene_data.get("location", {})
                city = location.get("city", "")

                if weather:
                    weather_text = weather.get("weather", "")
                    temp = weather.get("temperature", "")
                    prefix = f"嗨，运动时间到。今天{city}{weather_text}，{temp}度。"
                    # 雨天建议室内
                    if "雨" in weather_text:
                        prefix += "不适合户外运动，建议在家或去附近健身房。"

                # 推荐附近运动场所
                nearby_pois = scene_data.get("nearby_pois", [])
                gym_pois = [p for p in nearby_pois if any(
                    kw in (p.get("type", "") + p.get("name", "")).lower()
                    for kw in ["健身", "gym", "运动", "sport", "跑步", "游泳", "瑜伽"]
                )]
                if gym_pois:
                    gym = gym_pois[0]
                    dist = gym.get("distance", "")
                    gym_name = gym.get("name", "")
                    prefix += f"或者去附近的「{gym_name}」（距离你{dist}米）。"

            return (
                f"{prefix}"
                f"今天的项目是：{project}。"
                f"动作包括：{actions_text}。"
                f"注意：{safety_text}。准备好了就开始吧。"
            )

        elif plan_type == PlanType.WRITING:
            theme = content.get("theme", "")
            angles = content.get("angles", [])
            angles_text = "、".join(angles[:3])
            words = content.get("suggested_words", 800)
            return (
                f"晚上好，写作时间到。今日主题：{theme}。"
                f"建议从这几个角度切入：{angles_text}。"
                f"字数建议{words}字。写完后可以发给我帮你优化。"
            )

        elif plan_type == PlanType.WAKEUP:
            greeting = content.get("greeting", "")
            # 如果有场景数据，融合天气和位置信息
            if scene_data:
                weather = scene_data.get("weather", {})
                location = scene_data.get("location", {})
                city = location.get("city", "")

                if weather:
                    weather_text = weather.get("weather", "")
                    temp = weather.get("temperature", "")
                    wind = weather.get("wind_direction", "")
                    return (
                        f"早上好！现在是北京时间{content.get('time', '')}。"
                        f"今天{city}{weather_text}，{temp}度{'，' + wind + '风' if wind else ''}。"
                        f"你有{content.get('todo_count', 0)}个待办任务，建议先从最重要的开始。"
                        f"新的一天，加油！"
                    )
                return (
                    f"早上好！新的一天开始了。"
                    f"你在{city}，今天有{content.get('todo_count', 0)}个待办任务。"
                    f"{content.get('motivation', '今天也要元气满满！')}"
                )
            return greeting or "早上好！新的一天开始了，今天也要加油哦！"

        elif plan_type == PlanType.MEDITATION:
            theme = content.get("theme", "正念冥想")
            breathing = content.get("breathing_guide", "先做3次深呼吸，吸气...呼气...")
            scene = content.get("scene_description", "想象自己坐在一片宁静的森林中")
            duration = content.get("duration", 5)
            closing = content.get("closing", "慢慢睁开眼睛，你感到平静而充满能量")
            return (
                f"你好，放松时间到了。找一个舒服的姿势坐下。"
                f"今天的冥想主题是：{theme}。{breathing}。"
                f"现在闭上眼睛，想象{scene}。"
                f"保持这个状态{duration}分钟。{closing}。"
            )

        elif plan_type == PlanType.EVENING_REVIEW:
            greeting = content.get("greeting", "晚上好，今天辛苦了。")
            review = content.get("review", "")
            twitter_weather = content.get("tomorrow_weather", "")
            suggestion = content.get("tomorrow_suggestion", "")
            closing = content.get("closing", "早点休息，晚安。")

            # 融合场景数据
            if scene_data:
                weather = scene_data.get("weather", {})
                location = scene_data.get("location", {})
                city = location.get("city", "")
                if weather:
                    weather_text = weather.get("weather", "")
                    temp = weather.get("temperature", "")
                    twitter_weather = f"明天{city}{weather_text}，{temp}度"
                    if "雨" in weather_text:
                        suggestion = "带把伞出门，注意保暖"
                    else:
                        suggestion = "适合出门走走，呼吸新鲜空气"

            return (
                f"{greeting}{review}。"
                f"{twitter_weather}，{suggestion}。"
                f"{closing}"
            )

        else:
            # CUSTOM 内容策展：直接使用 AI 生成的 content 文本
            return content.get("content", "") or content.get("title", "每日推送完成！")


plan_content_service = PlanContentService()