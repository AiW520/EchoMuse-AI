"""任务执行引擎 - 负责执行意图对应的任务流程。"""
import asyncio
import time
from typing import Dict, Any, List
from app.services.llm import llm
from app.services.image import generate_images
from app.prompts.templates import (
    ANALYSIS_SYSTEM, ANALYSIS_USER,
    CONTENT_SYSTEM, CONTENT_USER,
    CHAT_SYSTEM
)


class TaskEngine:
    """任务执行引擎"""
    
    def __init__(self):
        self.task_registry = {
            'analyze': self._task_analyze,
            'generate_content': self._task_generate_content,
            'generate_images': self._task_generate_images,
            'chat': self._task_chat,
            'summarize': self._task_summarize,
        }
    
    async def execute_flow(self, text: str, flow: List[str]) -> Dict[str, Any]:
        """执行任务流程"""
        results = {}
        context = {'original_text': text}
        
        for task_name in flow:
            if task_name in self.task_registry:
                try:
                    result = await self.task_registry[task_name](text, context)
                    results[task_name] = result
                    context[task_name] = result
                except Exception as e:
                    results[task_name] = {'error': str(e)}
        
        return results
    
    async def execute_flow_with_progress(self, text: str, flow: List[str], 
                                         progress_callback=None) -> Dict[str, Any]:
        """执行任务流程（带进度回调）"""
        results = {}
        context = {'original_text': text}
        total_tasks = len(flow)
        
        for i, task_name in enumerate(flow):
            if progress_callback:
                await progress_callback({
                    'task': task_name,
                    'step': i + 1,
                    'total': total_tasks,
                    'status': 'running'
                })
            
            if task_name in self.task_registry:
                try:
                    result = await self.task_registry[task_name](text, context)
                    results[task_name] = result
                    context[task_name] = result
                except Exception as e:
                    results[task_name] = {'error': str(e)}
            
            if progress_callback:
                await progress_callback({
                    'task': task_name,
                    'step': i + 1,
                    'total': total_tasks,
                    'status': 'completed'
                })
        
        return results
    
    async def _task_analyze(self, text: str, context: Dict) -> Dict:
        """AI分析任务"""
        msgs = [
            {'role': 'system', 'content': ANALYSIS_SYSTEM},
            {'role': 'user', 'content': ANALYSIS_USER.format(text=text)},
        ]
        return await llm.chat_json(msgs, temperature=0.5)
    
    async def _task_generate_content(self, text: str, context: Dict) -> Dict:
        """内容生成任务"""
        analysis = context.get('analyze', {})
        analysis_block = ''
        if analysis:
            items = '\n'.join(f'- {k}: {v}' for k, v in analysis.items() if v)
            analysis_block = f'已有 AI 分析：\n{items}\n'
        
        sys = CONTENT_SYSTEM.get('auto_blog') or CONTENT_SYSTEM.get('tech_blog', '')
        msgs = [
            {'role': 'system', 'content': sys},
            {'role': 'user', 'content': CONTENT_USER.format(text=text, analysis_block=analysis_block)},
        ]
        md = await llm.chat(msgs, temperature=0.8)
        md = md.strip()
        title = md.splitlines()[0].lstrip('#').strip() if md else '生成内容'
        return {'markdown': md, 'title': title}
    
    async def _task_generate_images(self, text: str, context: Dict) -> Dict:
        """图像生成任务"""
        prompt = text[:200]
        _, images = await generate_images(prompt, 2, 'cinematic')
        return {'prompt': prompt, 'images': images}
    
    async def _task_chat(self, text: str, context: Dict) -> Dict:
        """对话任务"""
        msgs = [{'role': 'system', 'content': CHAT_SYSTEM}, {'role': 'user', 'content': text}]
        reply = await llm.chat(msgs, temperature=0.7)
        return {'reply': reply}
    
    async def _task_summarize(self, text: str, context: Dict) -> Dict:
        """总结任务"""
        analysis = context.get('analyze', {})
        if not analysis:
            return {'summary': text[:100]}
        
        summary = f"已完成分析：\n"
        if '领域' in analysis:
            summary += f"- 领域：{analysis.get('领域')}\n"
        if '类型' in analysis:
            summary += f"- 类型：{analysis.get('类型')}\n"
        if '关键词' in analysis:
            keywords = analysis.get('关键词', [])
            if isinstance(keywords, list):
                summary += f"- 关键词：{', '.join(keywords)[:50]}\n"
            else:
                summary += f"- 关键词：{str(keywords)[:50]}\n"
        if '创新点' in analysis:
            summary += f"- 创新点：{str(analysis.get('创新点'))[:80]}"
        
        return {'summary': summary.strip()}