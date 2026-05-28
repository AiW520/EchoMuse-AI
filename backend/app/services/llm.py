"""LLM 客户端 —— OpenAI Compatible (DeepSeek / OpenRouter / OpenAI 都可)。"""
import json
import time
import httpx
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMClient:
    def __init__(self) -> None:
        self.base = settings.LLM_BASE_URL.rstrip('/')
        self.key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL

    @property
    def configured(self) -> bool:
        return bool(self.key)

    async def chat(
        self,
        messages: list[dict],
        *,
        temperature: float = 0.7,
        response_format: str | None = None,
        timeout: float = 60.0,
    ) -> str:
        if not self.configured:
            logger.info("LLM 未配置，返回占位回复")
            return self._mock_reply(messages, response_format)

        url = f'{self.base}/v1/chat/completions'
        headers = {
            'Authorization': f'Bearer {self.key}',
            'Content-Type': 'application/json',
        }
        payload: dict[str, Any] = {
            'model': self.model,
            'messages': messages,
            'temperature': temperature,
            'stream': False,
        }
        if response_format == 'json':
            payload['response_format'] = {'type': 'json_object'}

        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=timeout) as cli:
                r = await cli.post(url, headers=headers, json=payload)
                r.raise_for_status()
                data = r.json()
                content = data['choices'][0]['message']['content']
            elapsed = time.monotonic() - t0
            logger.info(
                "LLM 调用成功 | model=%s tokens=%s elapsed=%.1fs",
                self.model,
                data.get('usage', {}).get('total_tokens', '?'),
                elapsed,
            )
            return content
        except httpx.HTTPStatusError as e:
            logger.error(
                "LLM HTTP 错误 | status=%d body=%s",
                e.response.status_code,
                e.response.text[:300],
            )
            raise
        except Exception:
            logger.exception("LLM 调用失败")
            raise

    async def chat_json(self, messages: list[dict], **kw: Any) -> dict:
        raw = await self.chat(messages, response_format='json', **kw)
        # 容错：去除潜在 markdown 包裹
        s = raw.strip()
        if s.startswith('```'):
            s = s.strip('`')
            if s.startswith('json'):
                s = s[4:]
        return json.loads(s)

    def _mock_reply(self, messages: list[dict], response_format: str | None) -> str:
        last = messages[-1]['content'] if messages else ''
        if response_format == 'json':
            return json.dumps({
                'positioning':    '面向 AI 创作者的语音驱动创作平台，把灵感快速转化为完整内容作品。',
                'user_persona':   '科技博主、独立开发者、大学生创新团队，每周高频产出内容。',
                'scenarios':      '通勤、散步、深夜灵感、比赛讨论、AI 新品试用后的快速复盘。',
                'market':         '语音 + AIGC 融合赛道处于爆发期，主要竞品偏向工具型，缺乏「思维协作 + 长期记忆」。',
                'pain_points':    '灵感稍纵即逝、二次创作成本高、视觉素材生产慢。',
                'business_model': '订阅制（创作者会员）+ 模型 API 用量计费 + 高校/团队版授权。',
                'mvp':            '语音录制 → 实时转写 → AI 分析 → 一键生成博客/口播稿 → 一键封面图。',
                'tech_stack':     'uni-app + Vue3 + Pinia + uView Plus；后端 FastAPI + SQLite；DeepSeek + 通义万相。',
                'risks':          '内容版权与合规、长链路 AI 成本、低质量幻觉。规避：多模型路由 + 评分。',
                'optimization':   '近期：流式转写；中期：长期记忆；远期：硬件协同（黄鹂智声耳机）。',
            }, ensure_ascii=False)
        
        # 生成友好的模拟回复
        if not last:
            return '你好！我是 NOVA，你的 AI 语音助手。有什么我可以帮你的吗？'
        
        # 根据用户输入内容生成不同的友好回复
        greetings = ['你好', '您好', '嗨', '哈喽', 'hi', 'hello']
        farewells = ['再见', '拜拜', '晚安', '再见了']
        
        last_lower = last.lower()
        
        if any(g in last_lower for g in greetings):
            return '你好！我是 NOVA，很高兴为你服务！有什么我可以帮助你的吗？'
        
        if any(f in last_lower for f in farewells):
            return '再见！祝你有美好的一天！随时回来找我聊天哦~'
        
        if '什么' in last or '怎么' in last or '如何' in last:
            return '这是一个很好的问题！我来帮你分析一下。不过要获取更详细的回答，请配置 LLM_API_KEY 启用真实的 AI 模型。'
        
        if '创作' in last or '灵感' in last or '写' in last or '设计' in last:
            return '创作是一件很有趣的事情！你可以尝试使用我们的语音转写和 AI 分析功能来帮助你整理思路。'
        
        # 默认友好回复
        mock_responses = [
            '我理解你的想法！这是一个很有意思的观点。',
            '感谢你的分享！我正在努力学习更多知识来更好地帮助你。',
            '你的想法很棒！继续保持这种创造性的思维。',
            '我收到了你的消息，很有趣！让我们继续交流吧。',
            '这个话题很有意思，我很乐意和你讨论更多。',
        ]
        import random
        return random.choice(mock_responses)


llm = LLMClient()
