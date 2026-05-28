"""文生图：通义万相 / OpenAI Images / 占位图。"""
import asyncio
import time
import uuid
import httpx
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.prompts.templates import IMAGE_PROMPT_SYSTEM, IMAGE_PROMPT_USER
from app.services.llm import llm

logger = get_logger(__name__)


async def craft_prompt(text: str, style: str) -> str:
    if not llm.configured:
        return (
            f'cinematic futuristic AI brand poster, {style}, glassmorphism panels, '
            'neon blue purple pink gradient, holographic UI, 8k, ultra-detailed, '
            f'concept inspired by: {text[:160]}'
        )
    msgs = [
        {'role': 'system', 'content': IMAGE_PROMPT_SYSTEM},
        {'role': 'user',   'content': IMAGE_PROMPT_USER.format(style=style, text=text[:600])}
    ]
    out = await llm.chat(msgs, temperature=0.8)
    return out.strip().strip('"').strip("'")


async def _wanxiang(prompt: str, count: int) -> list[str]:
    """阿里云 DashScope 通义万相文生图（异步任务模式）。"""
    if not settings.DASHSCOPE_API_KEY:
        raise RuntimeError('no dashscope key')

    create_url = 'https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis'
    headers = {
        'Authorization': f'Bearer {settings.DASHSCOPE_API_KEY}',
        'Content-Type': 'application/json',
        'X-DashScope-Async': 'enable'
    }
    payload = {
        'model': settings.WANXIANG_MODEL,
        'input': {'prompt': prompt},
        'parameters': {'size': '1024*1024', 'n': max(1, min(4, count))}
    }
    async with httpx.AsyncClient(timeout=90) as cli:
        r = await cli.post(create_url, headers=headers, json=payload)
        r.raise_for_status()
        task_id = r.json()['output']['task_id']

        poll_url = f'https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}'
        for _ in range(60):
            await asyncio.sleep(2)
            pr = await cli.get(poll_url, headers={'Authorization': f'Bearer {settings.DASHSCOPE_API_KEY}'})
            pr.raise_for_status()
            data = pr.json()
            status = data['output']['task_status']
            if status == 'SUCCEEDED':
                return [r['url'] for r in data['output']['results']]
            if status in ('FAILED', 'CANCELED'):
                raise RuntimeError(f'wanxiang task {status}')
        raise RuntimeError('wanxiang timeout')


async def _openai_images(prompt: str, count: int) -> list[str]:
    if not settings.OPENAI_IMAGE_API_KEY:
        raise RuntimeError('no openai image key')
    url = 'https://api.openai.com/v1/images/generations'
    headers = {
        'Authorization': f'Bearer {settings.OPENAI_IMAGE_API_KEY}',
        'Content-Type': 'application/json'
    }
    payload = {
        'model': settings.OPENAI_IMAGE_MODEL,
        'prompt': prompt,
        'n': max(1, min(4, count)),
        'size': '1024x1024'
    }
    async with httpx.AsyncClient(timeout=120) as cli:
        r = await cli.post(url, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
        return [d.get('url') or f"data:image/png;base64,{d['b64_json']}" for d in data['data']]


def _placeholder(prompt: str, count: int) -> list[str]:
    """占位图：Unsplash Source（无需 key，主题相关）。"""
    seeds = ['ai', 'neon', 'futuristic', 'gradient', 'cyber', 'space', 'aurora', 'tech']
    out = []
    for i in range(count):
        s = seeds[i % len(seeds)]
        out.append(f'https://picsum.photos/seed/echomuse-{s}-{int(time.time())}-{i}/1024/1024')
    return out


async def generate_images(text: str, count: int, style: str) -> tuple[str, list[dict]]:
    prompt = await craft_prompt(text, style)
    logger.info("图像生成请求 | count=%d style=%s prompt_len=%d", count, style, len(prompt))

    urls: list[str] = []
    try:
        if settings.DASHSCOPE_API_KEY:
            logger.info("使用通义万相生成图像")
            urls = await _wanxiang(prompt, count)
        elif settings.OPENAI_IMAGE_API_KEY:
            logger.info("使用 OpenAI Images 生成图像")
            urls = await _openai_images(prompt, count)
    except Exception as e:
        logger.warning("真实图像 API 失败，回退占位图 | %s", e)
        urls = []

    if not urls:
        if not settings.USE_PLACEHOLDER_IMAGES:
            raise RuntimeError('no image provider configured and placeholders disabled')
        logger.info("使用占位图")
        urls = _placeholder(prompt, count)

    now = int(time.time() * 1000)
    images = [
        {'id': uuid.uuid4().hex[:10], 'prompt': prompt, 'url': u,
         'width': 1024, 'height': 1024, 'created_at': now + i}
        for i, u in enumerate(urls)
    ]
    logger.info("图像生成完成 | count=%d", len(images))
    return prompt, images
