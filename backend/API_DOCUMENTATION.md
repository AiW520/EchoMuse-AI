# EchoMuseAI API 文档

## 概述

EchoMuseAI 是一个智能语音助手平台，提供语音识别、语音合成、对话生成、图像生成等功能。

## 基础信息

- **基础 URL**: `http://localhost:8000/api`
- **认证方式**: API Key (通过 `X-API-Key` Header 传递)
- **数据格式**: JSON
- **CORS**: 支持跨域请求

## 通用响应格式

所有 API 响应都遵循统一的 `Envelope` 格式：

```json
{
  "ok": true,
  "error": null,
  "data": { ... }
}
```

- `ok`: 布尔值，表示请求是否成功
- `error`: 错误信息，失败时返回错误描述
- `data`: 响应数据，成功时返回具体数据

## API 端点

### 1. NOVA 语音助手

NOVA 是 EchoMuseAI 的核心语音助手，提供对话、情感识别、文本转语音等功能。

#### 1.1 对话接口

**端点**: `POST /api/nova/chat`

与 NOVA 进行对话，支持情感识别和上下文感知。

**请求体**:

```json
{
  "text": "今天天气真好",
  "session_id": "user-123",
  "current_page": "workspace",
  "project_title": "我的项目",
  "emotion": "happy"
}
```

**参数说明**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| text | string | 是 | 用户说话内容（ASR 转写后的文本） |
| message | string | 否 | 替代 text 参数（兼容前端） |
| session_id | string | 否 | 会话 ID，默认 "default" |
| current_page | string | 否 | 当前页面名，如 "workspace" |
| project_title | string | 否 | 当前项目标题 |
| emotion | string | 否 | 前端传入的情绪：tired/sad/anxious/happy/curious/lonely |

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "reply": "今天天气确实很棒呢！...",
    "tts_text": "今天天气确实很棒呢！...",
    "emotion": {
      "primary": "happy",
      "confidence": 0.85,
      "description": "开心"
    },
    "mode": "casual",
    "session_id": "user-123",
    "elapsed_ms": 1250,
    "timestamp": 1704067200000
  }
}
```

#### 1.2 文本转语音

**端点**: `POST /api/nova/tts`

将文本转换为 NOVA 语音。

**请求体**:

```json
{
  "text": "你好，我是 NOVA",
  "mode": "casual"
}
```

**参数说明**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| text | string | 是 | 要朗读的文字 |
| mode | string | 否 | NOVA 模式：companion/creative/tech/casual，默认 casual |

**响应**: 返回 MP3 音频流，Content-Type 为 `audio/mpeg`

#### 1.3 情感检测

**端点**: `POST /api/nova/emotion`

纯情感检测，不进行对话。

**请求体**:

```json
{
  "text": "我今天很开心"
}
```

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "emotion": {
      "primary": "happy",
      "confidence": 0.9,
      "description": "开心"
    },
    "mode": "casual"
  }
}
```

#### 1.4 获取可用语音

**端点**: `GET /api/nova/voices`

列出所有可用的 TTS 语音角色。

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "voices": [
      {"id": "zh-CN-XiaoxiaoNeural", "name": "晓晓", "gender": "Female"},
      {"id": "zh-CN-YunxiNeural", "name": "云希", "gender": "Male"}
    ]
  }
}
```

#### 1.5 清除会话历史

**端点**: `POST /api/nova/clear`

清除指定会话的对话历史。

**请求体**:

```json
{
  "session_id": "user-123"
}
```

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "ok": true
  }
}
```

---

### 2. 音频转写

#### 2.1 音频文件转写

**端点**: `POST /api/transcribe`

上传音频文件进行语音识别。

**请求**: `multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| audio | file | 是 | 音频文件 |

**支持的音频格式**: wav, mp3, ogg, opus, m4a, flac, aac, wma, webm

**最大文件大小**: 20MB

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "segments": [
      {
        "id": "seg-1704067200-abc123",
        "start": 0.0,
        "end": 3.5,
        "text": "今天天气真好",
        "confidence": 0.95
      }
    ],
    "text": "今天天气真好",
    "source": "doubao_asr",
    "model": "doubao_asr_2.0",
    "file_size": 150000
  }
}
```

**source 说明**:

- `doubao_asr`: 豆包流式语音识别
- `whisper`: Whisper ASR 识别
- `llm_simulated`: LLM 模拟转写（⚠️ 不是真正的语音识别）
- `mock`: 本地占位数据

---

### 3. AI 分析与生成

#### 3.1 语音内容分析

**端点**: `POST /api/analyze`

对语音转写文本进行 10 维度 AI 分析。

**请求体**:

```json
{
  "text": "我想开发一个人工智能应用"
}
```

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "领域": "人工智能",
    "类型": "技术开发",
    "关键词": ["AI", "应用开发", "创新"],
    "受众": "技术爱好者和开发者",
    "情感基调": "积极、好奇",
    "创新点": "结合 AI 技术解决实际问题",
    "实用性": "高",
    "商业价值": "中等",
    "技术深度": "中等",
    "可执行性": "高"
  }
}
```

#### 3.2 内容生成

**端点**: `POST /api/generate/content`

基于分析结果生成内容（博客、文案等）。

**请求体**:

```json
{
  "text": "AI 应用开发",
  "kind": "tech_blog",
  "analysis": {
    "领域": "人工智能",
    "关键词": ["AI", "应用"]
  }
}
```

**kind 支持的类型**: tech_blog, product_intro, creative_story, marketing_copy

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "kind": "tech_blog",
    "title": "AI 应用开发指南",
    "markdown": "# AI 应用开发指南\n\n...",
    "created_at": 1704067200000
  }
}
```

#### 3.3 图像生成

**端点**: `POST /api/generate/images`

生成与文本相关的图像。

**请求体**:

```json
{
  "text": "未来科技城市",
  "count": 2,
  "style": "cinematic neon tech"
}
```

**style 支持的风格**: realistic, anime, artistic, cinematic, photorealistic, 3d, neon_tech, natural

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "prompt": "Futuristic tech city, cyberpunk style, neon lights...",
    "images": [
      "data:image/png;base64,...",
      "data:image/png;base64,..."
    ]
  }
}
```

#### 3.4 对话接口

**端点**: `POST /api/chat`

通用对话接口，支持历史记录。

**请求体**:

```json
{
  "message": "你好",
  "history": [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮你的？"}
  ]
}
```

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "role": "assistant",
    "content": "你好！很高兴见到你！",
    "ts": 1704067200000
  }
}
```

---

### 4. 自动管线

#### 4.1 全自动管线

**端点**: `POST /api/auto-pipeline`

全自动处理管线：意图识别 → 分析 → 内容生成 → 图像生成

**请求体**:

```json
{
  "text": "我想分享一个关于人工智能的创意想法"
}
```

**响应示例**:

```json
{
  "ok": true,
  "data": {
    "intents": ["analysis", "blog", "image"],
    "title": "人工智能创意分享",
    "summary": "用户想要分享一个 AI 相关的创意",
    "analysis": { ... },
    "content": {
      "kind": "auto_blog",
      "title": "人工智能创意分享",
      "markdown": "# 人工智能创意分享\n\n...",
      "created_at": 1704067200000
    },
    "images": {
      "prompt": "AI creative concept, futuristic...",
      "images": ["base64...", "base64..."]
    },
    "elapsed_ms": 8500,
    "created_at": 1704067200000
  }
}
```

---

### 5. NOVA 实时语音助手 (WebSocket)

#### 5.1 WebSocket 连接

**端点**: `ws://localhost:8000/ws/nova`

实时语音对话 WebSocket 连接。

**连接参数**:

```
ws://localhost:8000/ws/nova?api_key=YOUR_API_KEY&session_id=user-123
```

**支持的帧类型**:

**客户端 → 服务端**:

| 帧类型 | 说明 | 格式 |
|--------|------|------|
| audio | PCM 音频数据 (16kHz, 16bit, mono) | binary |
| text | 文本消息 | text/JSON |
| finish | 结束当前语音输入 | text/JSON |
| interrupt | 打断当前 TTS 播放 | text/JSON |
| start_session | 开始新会话 | text/JSON |
| stop_session | 停止当前会话 | text/JSON |

**服务端 → 客户端**:

| 帧类型 | 说明 | 格式 |
|--------|------|------|
| asr_text | 实时 ASR 文本 | text/JSON |
| asr_done | ASR 识别完成 | text/JSON |
| tts_audio | TTS 音频数据 | binary |
| text_response | LLM 回复文本 | text/JSON |
| session_created | 会话创建成功 | text/JSON |
| error | 错误信息 | text/JSON |

**示例**:

客户端发送音频:

```json
{
  "type": "audio",
  "data": "<binary PCM data>"
}
```

服务端返回 ASR 结果:

```json
{
  "type": "asr_text",
  "data": {
    "text": "今天天气真好",
    "is_final": false
  }
}
```

---

## 错误处理

### HTTP 状态码

- `200`: 请求成功
- `400`: 请求参数错误
- `401`: 认证失败（API Key 无效或缺失）
- `403`: 权限不足
- `429`: 请求频率超限
- `500`: 服务器内部错误

### 错误响应示例

```json
{
  "ok": false,
  "error": "语音转写文本为空"
}
```

---

## 认证

### API Key

所有 API 请求都需要通过 `X-API-Key` Header 传递 API Key：

```bash
curl -X POST http://localhost:8000/api/nova/chat \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"text": "你好"}'
```

---

## 速率限制

系统默认配置：

- 普通用户：60 请求/分钟
- API Key 认证：可自定义限制

返回 429 状态码时，表示请求频率超限，请稍后重试。

---

## 常见问题

### Q: 转写结果 source 为 mock 怎么办？

A: 这表示语音识别服务不可用。请检查：

1. 豆包 ASR API Key 是否正确配置
2. 网络连接是否正常
3. API Key 是否有权限访问 ASR 服务

### Q: WebSocket 连接失败？

A: 请检查：

1. 后端服务是否正常运行
2. API Key 是否正确
3. WebSocket URL 是否正确

### Q: 音频转写超时？

A: 系统已配置超时机制：

- 连接超时：10 秒
- 接收结果超时：30 秒
- 整体处理超时：60 秒

如果持续超时，请检查网络或 API 服务状态。

---

## 更新日志

### v2.0 (2024-01)

- 集成豆包端到端实时语音大模型
- 支持 NOVA 实时语音对话
- 增强 ASR 超时机制
- 优化错误处理和日志
