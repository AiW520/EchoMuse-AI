"""意图识别服务 - 增强版意图分类与任务路由。"""
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from app.services.llm import llm
from app.prompts.templates import INTENT_SYSTEM, INTENT_USER


class IntentType(str, Enum):
    """意图类型枚举"""
    ANALYSIS = "analysis"      # AI分析
    BLOG = "blog"              # 博客生成
    IMAGE = "image"            # 图像生成
    VIDEO = "video"            # 视频生成
    MUSIC = "music"            # 音乐/音频生成
    PPT = "ppt"                # 演示文稿生成
    CHAT = "chat"              # 普通对话
    TRANSCRIBE = "transcribe"  # 仅转写
    IDEA = "idea"              # 灵感记录
    TODO = "todo"              # 待办事项


class IntentResult(BaseModel):
    """意图识别结果"""
    intents: List[IntentType]
    primary_intent: IntentType
    summary: str
    title: str
    confidence: float = 0.0


class IntentService:
    """意图识别服务"""
    
    async def recognize(self, text: str) -> IntentResult:
        """识别用户意图"""
        if not text.strip():
            return IntentResult(
                intents=[IntentType.CHAT],
                primary_intent=IntentType.CHAT,
                summary="用户没有说任何内容",
                title="对话",
                confidence=1.0
            )
        
        msgs = [
            {'role': 'system', 'content': INTENT_SYSTEM},
            {'role': 'user', 'content': INTENT_USER.format(text=text)},
        ]
        
        try:
            data = await llm.chat_json(msgs, temperature=0.3)
        except Exception as e:
            # 如果 LLM 调用失败，使用简单规则匹配
            return self._simple_intent_match(text)
        
        intents_data = data.get('intents', ['chat'])
        intents = []
        for intent_str in intents_data:
            try:
                intents.append(IntentType(intent_str))
            except ValueError:
                pass
        
        if not intents:
            intents = [IntentType.CHAT]
        
        primary = intents[0] if intents else IntentType.CHAT
        
        return IntentResult(
            intents=intents,
            primary_intent=primary,
            summary=data.get('summary', text[:50]),
            title=data.get('title', '任务'),
            confidence=min(1.0, len(intents) * 0.3 + 0.4)
        )
    
    def _simple_intent_match(self, text: str) -> IntentResult:
        """简单规则匹配意图（备用方案）"""
        text_lower = text.lower()
        t = text_lower

        if '分析' in t or '评估' in t or '维度' in t:
            return IntentResult(
                intents=[IntentType.ANALYSIS],
                primary_intent=IntentType.ANALYSIS,
                summary=text[:50],
                title="AI分析",
                confidence=0.8
            )

        if '视频' in t or '短片' in t or '剪辑' in t or '动画' in t or 'movie' in t:
            return IntentResult(
                intents=[IntentType.VIDEO],
                primary_intent=IntentType.VIDEO,
                summary=text[:50],
                title="视频创作",
                confidence=0.8
            )

        if '音乐' in t or 'bgm' in t or '配乐' in t or '作曲' in t or '音频' in t:
            return IntentResult(
                intents=[IntentType.MUSIC],
                primary_intent=IntentType.MUSIC,
                summary=text[:50],
                title="音乐创作",
                confidence=0.8
            )

        if 'ppt' in t or '幻灯片' in t or '演示文稿' in t:
            return IntentResult(
                intents=[IntentType.PPT],
                primary_intent=IntentType.PPT,
                summary=text[:50],
                title="PPT生成",
                confidence=0.8
            )

        if '写' in t or '博客' in t or '文章' in t or '创作' in t:
            return IntentResult(
                intents=[IntentType.BLOG],
                primary_intent=IntentType.BLOG,
                summary=text[:50],
                title="内容创作",
                confidence=0.8
            )

        if '图片' in t or '生成' in t or '画' in t:
            return IntentResult(
                intents=[IntentType.IMAGE],
                primary_intent=IntentType.IMAGE,
                summary=text[:50],
                title="图像生成",
                confidence=0.8
            )
        
        if '记录' in text_lower or '灵感' in text_lower:
            return IntentResult(
                intents=[IntentType.IDEA],
                primary_intent=IntentType.IDEA,
                summary=text[:50],
                title="灵感记录",
                confidence=0.7
            )
        
        if 'todo' in text_lower or '待办' in text_lower or '任务' in text_lower:
            return IntentResult(
                intents=[IntentType.TODO],
                primary_intent=IntentType.TODO,
                summary=text[:50],
                title="待办事项",
                confidence=0.7
            )
        
        return IntentResult(
            intents=[IntentType.CHAT],
            primary_intent=IntentType.CHAT,
            summary=text[:50],
            title="对话",
            confidence=0.9
        )
    
    def get_task_flow(self, intent: IntentType) -> List[str]:
        """根据意图获取任务流程"""
        flows = {
            IntentType.ANALYSIS: ['analyze', 'summarize'],
            IntentType.BLOG: ['analyze', 'generate_content', 'generate_images'],
            IntentType.IMAGE: ['generate_images'],
            IntentType.VIDEO: ['analyze', 'generate_video'],
            IntentType.MUSIC: ['analyze', 'generate_audio'],
            IntentType.PPT: ['analyze', 'generate_ppt'],
            IntentType.CHAT: ['chat'],
            IntentType.IDEA: ['analyze', 'summarize'],
            IntentType.TODO: ['analyze', 'summarize'],
            IntentType.TRANSCRIBE: ['summarize'],
        }
        return flows.get(intent, ['chat'])