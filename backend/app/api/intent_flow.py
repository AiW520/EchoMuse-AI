"""意图驱动任务流程 API"""
import asyncio
import time
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Dict, Any, Optional

from app.core.security import api_key_dependency, rate_limit_dependency
from app.core.logging import get_logger
from app.models.schemas import Envelope
from app.services.intent_service import IntentService, IntentResult, IntentType
from app.services.task_engine import TaskEngine
from app.services.voice_notification import VoiceNotificationService

logger = get_logger(__name__)

router = APIRouter(
    prefix="/intent-flow",
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
)

intent_service = IntentService()
task_engine = TaskEngine()
voice_service = VoiceNotificationService()


class IntentRequest(BaseModel):
    text: str


class ExecuteRequest(BaseModel):
    text: str
    auto_voice: Optional[bool] = True


@router.post("/recognize", response_model=Envelope)
async def recognize_intent(req: IntentRequest):
    """
    识别用户意图
    
    Args:
        text: 用户输入文本（语音转写结果）
    
    Returns:
        意图识别结果，包含主意图、置信度、任务流程等
    """
    text = req.text
    logger.info(f"意图识别请求 | text_len={len(text)}")
    
    try:
        intent_result: IntentResult = await intent_service.recognize(text)
        task_flow = intent_service.get_task_flow(intent_result.primary_intent)
        
        return Envelope(data={
            'intent': {
                'primary': intent_result.primary_intent.value,
                'all_intents': [i.value for i in intent_result.intents],
                'title': intent_result.title,
                'summary': intent_result.summary,
                'confidence': intent_result.confidence,
            },
            'task_flow': task_flow,
            'auto_execute': intent_result.confidence >= 0.7,
        })
    except Exception as e:
        logger.exception("意图识别失败")
        return Envelope(ok=False, error=str(e))


@router.post("/execute", response_model=Envelope)
async def execute_intent_flow(req: ExecuteRequest):
    """
    执行意图驱动的自动任务流程
    
    流程：语音转写 → 意图识别 → 任务路由 → 自动执行 → 语音播报
    
    Args:
        text: 语音转写后的文本
        auto_voice: 是否自动生成语音播报
    
    Returns:
        包含意图识别结果、任务执行结果的完整响应
    """
    text = req.text
    auto_voice = req.auto_voice
    logger.info(f"意图流程执行请求 | text_len={len(text)}")
    
    t0 = time.monotonic()
    
    try:
        # 1. 意图识别
        intent_result: IntentResult = await intent_service.recognize(text)
        logger.info(f"意图识别完成 | primary={intent_result.primary_intent.value} confidence={intent_result.confidence}")
        
        # 2. 获取任务流程
        task_flow = intent_service.get_task_flow(intent_result.primary_intent)
        logger.info(f"任务流程 | flow={task_flow}")
        
        # 3. 执行任务流程
        task_results = await task_engine.execute_flow(text, task_flow)
        logger.info(f"任务执行完成 | tasks={list(task_results.keys())}")
        
        # 4. 生成语音播报
        voice_audio = None
        if auto_voice:
            voice_audio = await voice_service.announce_flow_complete(
                intent_result.primary_intent.value, 
                task_results
            )
        
        elapsed = time.monotonic() - t0
        logger.info(f"意图流程完成 | elapsed={elapsed:.2f}s")
        
        # 5. 整合结果
        return Envelope(data={
            'intent': {
                'primary': intent_result.primary_intent.value,
                'all_intents': [i.value for i in intent_result.intents],
                'title': intent_result.title,
                'summary': intent_result.summary,
                'confidence': intent_result.confidence,
            },
            'task_flow': task_flow,
            'results': task_results,
            'voice_available': voice_audio is not None,
            'message': f"已完成{intent_result.title}相关任务，您可以查看结果。",
            'elapsed_ms': int(elapsed * 1000),
        })
    
    except Exception as e:
        logger.exception("意图流程执行失败")
        return Envelope(ok=False, error=str(e))


@router.post("/execute-step-by-step", response_model=Envelope)
async def execute_step_by_step(req: IntentRequest):
    """
    分步执行意图驱动任务流程（用于实时进度反馈）
    
    返回每一步的执行状态和结果
    """
    text = req.text
    logger.info(f"分步执行请求 | text_len={len(text)}")
    
    results = {
        'steps': [],
        'final_result': None,
    }
    
    try:
        # 步骤1: 意图识别
        step1 = {
            'step': 1,
            'name': 'intent_recognition',
            'status': 'running',
            'start_time': time.time(),
        }
        
        intent_result = await intent_service.recognize(text)
        task_flow = intent_service.get_task_flow(intent_result.primary_intent)
        
        step1['status'] = 'completed'
        step1['result'] = {
            'primary_intent': intent_result.primary_intent.value,
            'confidence': intent_result.confidence,
            'task_flow': task_flow,
        }
        step1['end_time'] = time.time()
        results['steps'].append(step1)
        
        # 步骤2: 执行任务流程
        step2 = {
            'step': 2,
            'name': 'task_execution',
            'status': 'running',
            'start_time': time.time(),
            'subtasks': [],
        }
        
        context = {'original_text': text}
        subtask_results = {}
        
        for i, task_name in enumerate(task_flow):
            subtask = {
                'name': task_name,
                'status': 'running',
                'start_time': time.time(),
            }
            
            try:
                result = await task_engine.task_registry[task_name](text, context)
                subtask['result'] = result
                subtask['status'] = 'completed'
                subtask_results[task_name] = result
                context[task_name] = result
            except Exception as e:
                subtask['error'] = str(e)
                subtask['status'] = 'failed'
            
            subtask['end_time'] = time.time()
            step2['subtasks'].append(subtask)
        
        step2['status'] = 'completed'
        step2['end_time'] = time.time()
        results['steps'].append(step2)
        
        # 步骤3: 语音播报
        step3 = {
            'step': 3,
            'name': 'voice_notification',
            'status': 'running',
            'start_time': time.time(),
        }
        
        voice_audio = await voice_service.announce_flow_complete(
            intent_result.primary_intent.value,
            subtask_results
        )
        
        step3['status'] = 'completed'
        step3['voice_available'] = voice_audio is not None
        step3['end_time'] = time.time()
        results['steps'].append(step3)
        
        # 整合最终结果
        results['final_result'] = {
            'intent': {
                'primary': intent_result.primary_intent.value,
                'all_intents': [i.value for i in intent_result.intents],
                'title': intent_result.title,
                'summary': intent_result.summary,
            },
            'results': subtask_results,
            'message': f"已完成{intent_result.title}相关任务",
        }
        
        return Envelope(data=results)
    
    except Exception as e:
        logger.exception("分步执行失败")
        return Envelope(ok=False, error=str(e))