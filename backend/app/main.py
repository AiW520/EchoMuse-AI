"""EchoMuse AI - FastAPI 入口."""
from __future__ import annotations

import asyncio
import traceback
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.db import init_db
from app.core.logging import setup_logging, get_logger
from app.core.security import cleanup_old_files
from app.api import transcribe as api_transcribe
from app.api import ai as api_ai
from app.api import projects as api_projects
from app.api import nova as api_nova
from app.api import ws as api_ws
from app.api import nova_ws as api_nova_ws
from app.api import asr_ws as api_asr_ws
from app.api import intent_flow as api_intent_flow
from app.api import scene as api_scene
from app.api import version_schedule as api_version_schedule
from app.api import plans as api_plans
from app.api import tts as api_tts

setup_logging()
logger = get_logger(__name__)


async def _periodic_cleanup(interval_s: float = 3600.0) -> None:
    """定期清理过期上传文件的后台任务。"""
    while True:
        await asyncio.sleep(interval_s)
        try:
            removed = await cleanup_old_files(settings.FILE_MAX_AGE_HOURS)
        except Exception:
            logger.exception("定期清理任务异常")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("EchoMuse AI 启动中...")
    await init_db()
    logger.info("数据库初始化完成")

    # 初始化定时任务数据库表
    from app.core.plan_db import init_plan_db
    await init_plan_db()
    logger.info("定时任务数据库初始化完成")

    # 启动时清理一次旧文件
    await cleanup_old_files(settings.FILE_MAX_AGE_HOURS)

    # 后台定期清理
    cleanup_task = asyncio.create_task(_periodic_cleanup())

    # 启动定时任务调度器
    from app.services.plan_scheduler_service import plan_scheduler
    try:
        await plan_scheduler.start()
        logger.info("定时任务调度器已启动")
    except Exception as e:
        logger.warning("定时任务调度器启动失败（可能缺少 apscheduler）| %s", str(e))

    yield

    # 停止调度器
    try:
        await plan_scheduler.stop()
    except Exception:
        pass

    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass

    logger.info("EchoMuse AI 关闭")


app = FastAPI(
    title='EchoMuse AI',
    version='0.1.0',
    description='Voice-driven AI creation & thinking platform',
    lifespan=lifespan,
)


# ── 请求体大小限制中间件 ──
@app.middleware("http")
async def body_size_limit_middleware(request: Request, call_next):
    """限制请求体大小，防止内存耗尽攻击。"""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            size = int(content_length)
            if size > settings.MAX_BODY_SIZE:
                logger.warning(
                    "请求体过大 | path=%s size=%d max=%d",
                    request.url.path, size, settings.MAX_BODY_SIZE,
                )
                return JSONResponse(
                    status_code=413,
                    content={"ok": False, "error": "请求体过大", "code": "PAYLOAD_TOO_LARGE"},
                )
        except ValueError:
            pass
    return await call_next(request)


# ── CORS ──
cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(',') if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins if cors_origins else ["*"],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


# ── 全局异常处理 ──

class AppError(Exception):
    """业务异常基类。"""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError):
    logger.warning("业务异常 | code=%s status=%d | %s", exc.code, exc.status_code, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"ok": False, "error": exc.message, "code": exc.code},
    )


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.error("未捕获异常 | %s\n%s", str(exc), traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": "服务器内部错误，请稍后重试", "code": "INTERNAL_ERROR"},
    )


# ── 路由 ──
app.include_router(api_transcribe.router, prefix='/api', tags=['transcribe'])
app.include_router(api_ai.router,         prefix='/api', tags=['ai'])
app.include_router(api_projects.router,   prefix='/api', tags=['projects'])
app.include_router(api_nova.router,       prefix='/api', tags=['nova'])
app.include_router(api_intent_flow.router, prefix='/api', tags=['intent-flow'])
app.include_router(api_scene.router,       prefix='/api', tags=['scene'])
app.include_router(api_version_schedule.router)  # 版本与推荐 API
app.include_router(api_ws.router)  # WebSocket 路由不需要 /api 前缀
app.include_router(api_nova_ws.router, prefix='/ws')  # NOVA 实时语音 relay
app.include_router(api_asr_ws.router, prefix='/ws')     # ASR 语音转写 relay
app.include_router(api_plans.router, prefix='/api')  # 定时规划与语音播报
app.include_router(api_tts.router, prefix='/api')     # 语音合成 TTS

# 静态文件服务（TTS 音频等）
static_dir = Path(__file__).resolve().parent.parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get('/')
async def root():
    return {'name': 'EchoMuse AI', 'status': 'ok'}


@app.get('/api/health')
async def health():
    """健康检查 —— 仅检查 DB 连通性，不泄露 API 配置状态。

    不对外暴露 LLM/Whisper/Image 的连通性，
    避免通过响应推断是否配置了昂贵的外部 API。
    """
    report: dict = {
        "ok": True,
        "db": "ok",
        "version": "0.1.0",
    }

    # DB
    try:
        from app.core.db import get_project
        await get_project("__health_check__")
    except Exception:
        report["db"] = "error"
        report["ok"] = False

    return report
