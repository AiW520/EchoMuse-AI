from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    # ── 安全 ──
    # API 认证密钥。为空时跳过认证（仅开发），生产环境必须设置
    API_SECRET_KEY: str = ''

    # ── LLM ──
    LLM_BASE_URL: str = 'https://api.deepseek.com'
    LLM_API_KEY: str = ''
    LLM_MODEL: str = 'deepseek-chat'

    # ── Whisper ASR ──
    WHISPER_BASE_URL: str = ''
    WHISPER_API_KEY: str = ''
    WHISPER_MODEL: str = 'whisper-1'

    # ── 图像生成 ──
    DASHSCOPE_API_KEY: str = ''
    WANXIANG_MODEL: str = 'wanx2.1-t2i-turbo'
    OPENAI_IMAGE_API_KEY: str = ''
    OPENAI_IMAGE_MODEL: str = 'gpt-image-1'
    USE_PLACEHOLDER_IMAGES: bool = True

    # ── 豆包 / 火山引擎语音 ──
    # 统一 API Key（端到端实时语音大模型使用）
    VOLC_API_KEY: str = ''
    # 兼容旧配置
    DOUBAO_API_KEY: str = ''
    VOLCENGINE_API_KEY: str = ''
    # 批量 ASR (BigModel) — 用于文件上传转写场景
    VOLCENGINE_RESOURCE_ID: str = 'volc.seedasr.auc'
    # 流式 ASR / 实时对话式 AI — 用于 NOVA 实时语音
    VOLC_APP_ID: str = ''
    VOLC_APP_KEY: str = ''
    VOLC_ASR_CLUSTER: str = 'volcengine_streaming_common'

    # ── 豆包流式语音识别 API (ASR) ──
    DOUBAO_ASR_APP_ID: str = ''
    DOUBAO_ASR_API_KEY: str = ''
    DOUBAO_ASR_RESOURCE_ID: str = 'volc.seedasr.sauc.duration'
    DOUBAO_ASR_WS_URL: str = 'wss://openspeech.bytedance.com/api/v3/sauc/bigmodel_async'

    # ── 豆包端到端实时语音大模型 ──
    DOUBAO_REALTIME_RESOURCE_ID: str = 'volc.speech.dialog'
    DOUBAO_REALTIME_APP_KEY: str = 'qoj4DWBdfyPzAsnWn6HM3QV5h8fd52Q7'
    DOUBAO_REALTIME_APP_ID: str = '2586586779'
    DOUBAO_REALTIME_ACCESS_KEY: str = '-OEk039_Qj7ybdvwFqKPfjKc7y4TF4DL'
    DOUBAO_REALTIME_WS_URL: str = 'wss://openspeech.bytedance.com/api/v3/realtime/dialogue'

    # ── 数据库 ──
    DATABASE_URL: str = 'sqlite+aiosqlite:///./echomuse.db'

    # ── CORS ──
    # 逗号分隔的允许源列表。生产环境必须设置为具体域名，不允许 *
    # 示例: "https://app.echomuse.ai,https://admin.echomuse.ai"
    CORS_ORIGINS: str = 'http://localhost:5173,http://localhost:5174,http://localhost:3000'

    # ── 文件 ──
    # 上传文件最大大小 (字节)，默认 20MB
    MAX_UPLOAD_SIZE: int = 20 * 1024 * 1024
    # 上传文件最大保留时间 (小时)，超时自动清理
    FILE_MAX_AGE_HOURS: float = 24.0

    # ── 请求体大小限制 (字节) ──
    MAX_BODY_SIZE: int = 50 * 1024 * 1024  # 50MB（需大于最大文件上传 20MB）

    # ── 高德地图 API ──
    AMAP_API_KEY: str = ''
    AMAP_SECURITY_CODE: str = ''


settings = Settings()
