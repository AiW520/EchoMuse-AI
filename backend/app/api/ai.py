"""AI 分析 / 内容生成 / 图像生成 / 对话 / 自动管线。"""
import asyncio
import time
from fastapi import APIRouter, Depends

from app.core.logging import get_logger
from app.core.security import (
    api_key_dependency,
    rate_limit_dependency,
    sanitize_user_input,
    sanitize_llm_output,
)
from app.models.schemas import (
    AnalyzeReq, GenerateContentReq, GenerateImagesReq, ChatReq, Envelope
)
from app.services.llm import llm
from app.services.image import generate_images
from app.prompts.templates import (
    ANALYSIS_SYSTEM, ANALYSIS_USER,
    CONTENT_SYSTEM, CONTENT_USER, CHAT_SYSTEM,
    INTENT_SYSTEM, INTENT_USER,
    AUTO_CONTENT_SYSTEM, AUTO_CONTENT_USER,
    AUTO_IMAGE_SYSTEM, AUTO_IMAGE_USER,
)

logger = get_logger(__name__)
router = APIRouter(
    dependencies=[Depends(api_key_dependency), Depends(rate_limit_dependency)],
)


@router.post('/analyze', response_model=Envelope)
async def analyze(req: AnalyzeReq):
    text = sanitize_user_input(req.text or '（空）', label="analyze")
    msgs = [
        {'role': 'system', 'content': ANALYSIS_SYSTEM},
        {'role': 'user',   'content': ANALYSIS_USER.format(text=text)}
    ]
    data = await llm.chat_json(msgs, temperature=0.5)
    return Envelope(data=data)


@router.post('/generate/content', response_model=Envelope)
async def gen_content(req: GenerateContentReq):
    text = sanitize_user_input(req.text or '', label="gen_content")
    sys = CONTENT_SYSTEM.get(req.kind) or CONTENT_SYSTEM['tech_blog']
    analysis_block = ''
    if req.analysis:
        items = '\n'.join(f'- {k}: {v}' for k, v in req.analysis.items() if v)
        analysis_block = f'已有 AI 分析（参考）：\n{items}\n'
    msgs = [
        {'role': 'system', 'content': sys},
        {'role': 'user',   'content': CONTENT_USER.format(text=text, analysis_block=analysis_block)}
    ]
    raw_md = await llm.chat(msgs, temperature=0.8)
    md = sanitize_llm_output(raw_md.strip(), label="gen_content")
    title = md.splitlines()[0].lstrip('#').strip() if md else 'EchoMuse 创作'
    return Envelope(data={
        'kind': req.kind,
        'title': title,
        'markdown': md,
        'created_at': int(time.time() * 1000)
    })


@router.post('/generate/images', response_model=Envelope)
async def gen_images(req: GenerateImagesReq):
    prompt, images = await generate_images(req.text or '', req.count, req.style)
    return Envelope(data={'prompt': prompt, 'images': images})


@router.post('/chat', response_model=Envelope)
async def chat(req: ChatReq):
    message = sanitize_user_input(req.message, label="chat")
    history = [m.model_dump() for m in req.history][-12:]
    msgs = [{'role': 'system', 'content': CHAT_SYSTEM}, *history,
            {'role': 'user', 'content': message}]
    raw_reply = await llm.chat(msgs, temperature=0.7)
    reply = sanitize_llm_output(raw_reply, label="chat")
    return Envelope(data={
        'role': 'assistant',
        'content': reply,
        'ts': int(time.time() * 1000)
    })


# ─────────────────────── 自动管线 ───────────────────────

@router.post('/auto-pipeline', response_model=Envelope)
async def auto_pipeline(req: AnalyzeReq):
    """全自动管线：意图识别 → 分析 → 内容生成 → 图像生成

    接收语音转写文本，自动判断用户意图，并行执行所有相关任务。
    用户说完话后无需任何操作。
    """
    text = sanitize_user_input((req.text or '').strip(), label="auto_pipeline")
    if not text:
        return Envelope(ok=False, error='语音转写文本为空')

    t0 = time.monotonic()
    logger.info("自动管线启动 | text_len=%d", len(text))

    # ── 第 1 步：意图识别（串行，必须最先完成）──
    intent_msgs = [
        {'role': 'system', 'content': INTENT_SYSTEM},
        {'role': 'user', 'content': INTENT_USER.format(text=text)},
    ]
    intent_data = await llm.chat_json(intent_msgs, temperature=0.3)
    intents: list[str] = intent_data.get('intents', ['analysis'])
    summary: str = intent_data.get('summary', '用户语音灵感')
    title: str = intent_data.get('title', 'EchoMuse 创作')

    logger.info("意图识别完成 | intents=%s title=%s", intents, title)

    # ── 第 2 步：根据意图并行执行所有任务 ──
    tasks: dict[str, asyncio.Task] = {}
    has_blog = 'blog' in intents
    has_analysis = 'analysis' in intents
    has_image = 'image' in intents
    has_video = 'video' in intents
    has_music = 'music' in intents
    has_ppt = 'ppt' in intents

    # 2a. AI 分析（analysis/blog/video/music/ppt 意图都做以提供上下文）
    if has_analysis or has_blog or has_video or has_music or has_ppt:
        tasks['analysis'] = asyncio.create_task(_run_analysis(text))

    # 2b. 内容生成（blog 意图必做）
    if has_blog:
        tasks['content'] = asyncio.create_task(_run_auto_content(text, None))

    # 2c. 图像生成（image/blog/analysis 意图）
    if has_image or has_blog or has_analysis:
        tasks['images'] = asyncio.create_task(_run_auto_images(text, 2))

    # 2d. 视频方案生成（video 意图）
    if has_video:
        tasks['video'] = asyncio.create_task(_run_video_plan(text))

    # 2e. 音乐方案生成（music 意图）
    if has_music:
        tasks['music'] = asyncio.create_task(_run_music_plan(text))

    # 2f. PPT 大纲生成（ppt 意图）
    if has_ppt:
        tasks['ppt'] = asyncio.create_task(_run_ppt_plan(text))

    # 等待并收集所有结果
    results: dict[str, any] = {}
    for key, task in tasks.items():
        try:
            results[key] = await task
        except Exception as e:
            logger.exception("自动管线子任务失败 | task=%s", key)
            results[key] = None

    # ── 如果内容生成依赖分析结果，补充执行 ──
    if 'content' not in results and has_blog and 'analysis' in results:
        try:
            results['content'] = await _run_auto_content(text, results['analysis'])
        except Exception:
            logger.exception("自动管线内容生成回退失败")

    elapsed = time.monotonic() - t0
    logger.info("自动管线完成 | intents=%s elapsed=%.1fs", intents, elapsed)

    return Envelope(data={
        'intents': intents,
        'title': title,
        'summary': summary,
        'analysis': results.get('analysis'),
        'content': results.get('content'),
        'images': results.get('images'),
        'video': results.get('video'),
        'music': results.get('music'),
        'ppt': results.get('ppt'),
        'elapsed_ms': int(elapsed * 1000),
        'created_at': int(time.time() * 1000),
    })


async def _run_analysis(text: str) -> dict | None:
    """10 维度 AI 分析。"""
    msgs = [
        {'role': 'system', 'content': ANALYSIS_SYSTEM},
        {'role': 'user', 'content': ANALYSIS_USER.format(text=text)},
    ]
    return await llm.chat_json(msgs, temperature=0.5)


async def _run_auto_content(text: str, analysis: dict | None) -> dict | None:
    """自动内容生成（综合博客/文案）。"""
    analysis_block = ''
    if analysis:
        items = '\n'.join(f'- {k}: {v}' for k, v in analysis.items() if v)
        analysis_block = f'已有 AI 分析（参考）：\n{items}\n'

    msgs = [
        {'role': 'system', 'content': AUTO_CONTENT_SYSTEM},
        {'role': 'user', 'content': AUTO_CONTENT_USER.format(text=text, analysis_block=analysis_block)},
    ]
    md = await llm.chat(msgs, temperature=0.8)
    md = md.strip()
    title = md.splitlines()[0].lstrip('#').strip() if md else 'EchoMuse 创作'
    return {
        'kind': 'auto_blog',
        'title': title,
        'markdown': md,
        'created_at': int(time.time() * 1000),
    }


async def _run_auto_images(text: str, count: int) -> dict | None:
    """自动图像生成。"""
    # 先用 LLM 生成英文 prompt
    msgs = [
        {'role': 'system', 'content': AUTO_IMAGE_SYSTEM},
        {'role': 'user', 'content': AUTO_IMAGE_USER.format(style='cinematic neon tech', text=text[:600])},
    ]
    prompt = (await llm.chat(msgs, temperature=0.8)).strip().strip('"').strip("'")

    # 调用图像 API
    _, images = await generate_images(text, count, 'cinematic neon tech')
    return {
        'prompt': prompt,
        'images': images,
    }


async def _run_video_plan(text: str) -> dict | None:
    """视频方案生成 —— LLM 生成脚本和参数建议。"""
    prompt = (
        f'请根据以下创意主题，生成一个短视频的创作方案，用 JSON 格式返回：\n'
        f'{{"title":"视频标题","script":"完整的视频脚本（含分镜描述和配音文案）",'
        f'"style":"cinematic/anime/realistic/minimal","duration":8,"image_prompt":"英文AI生图Prompt"}}\n\n'
        f'用户创意：{text[:600]}'
    )
    msgs = [{'role': 'user', 'content': prompt}]
    try:
        data = await llm.chat_json(msgs, temperature=0.8)
    except Exception:
        raw = await llm.chat(msgs, temperature=0.8)
        title = raw.splitlines()[0].lstrip('#').strip() if raw else '视频创作方案'
        return {'title': title, 'script': raw, 'style': 'cinematic', 'duration': 8, 'prompt': text[:200],
                'generated_at': int(time.time() * 1000)}
    return {**data, 'generated_at': int(time.time() * 1000)}


async def _run_music_plan(text: str) -> dict | None:
    """音乐方案生成 —— LLM 生成音乐创作建议。"""
    prompt = (
        f'请根据以下创意主题，设计一个AI音乐生成方案，用 JSON 格式返回：\n'
        f'{{"title":"音乐标题","description":"创作说明","style":"cinematic/ambient/electronic/lofi/classical",'
        f'"mood":"情绪基调","duration":60,"music_prompt":"英文AI音乐生成Prompt"}}\n\n'
        f'用户创意：{text[:600]}'
    )
    msgs = [{'role': 'user', 'content': prompt}]
    try:
        data = await llm.chat_json(msgs, temperature=0.8)
    except Exception:
        raw = await llm.chat(msgs, temperature=0.8)
        title = raw.splitlines()[0].lstrip('#').strip() if raw else '音乐创作方案'
        return {'title': title, 'description': raw, 'style': 'ambient', 'mood': '平和', 'duration': 60,
                'prompt': text[:200], 'generated_at': int(time.time() * 1000)}
    return {**data, 'generated_at': int(time.time() * 1000)}


async def _run_ppt_plan(text: str) -> dict | None:
    """PPT 大纲生成 —— LLM 生成演示文稿结构。"""
    prompt = (
        f'请生成一份 8 页的演示文稿大纲，用 Markdown 格式输出：\n'
        f'- 每页以 ## 开头，含标题和 3-5 个要点\n'
        f'- 结构：封面 → 背景 → 方案 → 优势 → 路线图 → 资源 → 总结\n'
        f'演讲主题：{text[:400]}'
    )
    msgs = [{'role': 'user', 'content': prompt}]
    raw = await llm.chat(msgs, temperature=0.7)
    title = raw.splitlines()[0].lstrip('#').strip() if raw else 'PPT大纲'
    return {
        'title': title,
        'markdown': raw,
        'pages': 8,
        'generated_at': int(time.time() * 1000),
    }
