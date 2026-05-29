"""语音通知服务 - 任务完成后语音提醒用户。"""
import asyncio
from typing import Dict, Any, Optional


class VoiceNotificationService:
    """语音通知服务"""
    
    def __init__(self):
        self.tts_module = None
    
    async def _get_tts_module(self):
        """延迟加载 TTS 模块"""
        if self.tts_module is None:
            from app.api import nova
            self.tts_module = nova
        return self.tts_module
    
    async def announce_task_complete(self, task_name: str, result: Dict) -> Optional[bytes]:
        """播报单个任务完成通知"""
        messages = {
            'analyze': f"分析完成！我已为您完成了深度分析，包含10个维度的评估。",
            'generate_content': f"创作完成！我已为您生成了一篇文章，您可以查看详情。",
            'generate_images': f"图片生成完成！我已为您创建了{len(result.get('images', []))}张图片。",
            'chat': result.get('reply', '')[:50],
            'summarize': result.get('summary', '任务已完成！')[:50],
        }
        
        message = messages.get(task_name, "任务已完成！")
        
        try:
            tts = await self._get_tts_module()
            audio_bytes = await tts.tts(message)
            return audio_bytes
        except Exception as e:
            return None
    
    async def announce_flow_complete(self, flow_name: str, results: Dict) -> Optional[bytes]:
        """播报整个流程完成"""
        completed_tasks = [k for k, v in results.items() if v and isinstance(v, dict) and 'error' not in v]
        
        task_names = {
            'analyze': 'AI分析',
            'generate_content': '内容创作', 
            'generate_images': '图片生成',
            'chat': '对话回复',
            'summarize': '总结',
        }
        
        completed_names = [task_names.get(t, t) for t in completed_tasks]
        
        if len(completed_names) == 0:
            message = "任务执行完成！"
        elif len(completed_names) == 1:
            message = f"{completed_names[0]}已完成！您可以查看详细结果。"
        else:
            message = f"我已完成以下任务：{', '.join(completed_names)}。您可以查看详细结果。"
        
        try:
            tts = await self._get_tts_module()
            audio_bytes = await tts.tts(message)
            return audio_bytes
        except Exception as e:
            return None
    
    async def announce_with_text(self, text: str) -> Optional[bytes]:
        """播播报自定义文本"""
        try:
            tts = await self._get_tts_module()
            audio_bytes = await tts.tts(text)
            return audio_bytes
        except Exception as e:
            return None