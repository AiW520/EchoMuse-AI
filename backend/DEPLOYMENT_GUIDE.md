# EchoMuseAI 部署指南

## 目录

- [环境要求](#环境要求)
- [开发环境部署](#开发环境部署)
- [生产环境部署](#生产环境部署)
- [Docker 部署](#docker-部署)
- [配置说明](#配置说明)
- [常见问题](#常见问题)

---

## 环境要求

### 后端要求

- Python 3.10+
- FFmpeg (用于音频格式转换)
- 网络连接 (访问豆包 API、火山引擎等)

### 前端要求

- Node.js 18+
- npm 或 yarn
- 浏览器支持 WebSocket 和 Web Audio API

### 外部服务

- 豆包流式语音识别 API (火山引擎)
- 豆包端到端实时语音大模型 (火山引擎)
- DeepSeek API (可选，用于对话生成)
- 阿里云/火山引擎图像生成 API (可选)

---

## 开发环境部署

### 1. 克隆项目

```bash
cd D:\Develop
git clone https://your-repo-url/EchoMuseAI.git
cd EchoMuseAI
```

### 2. 后端部署

#### 2.1 创建虚拟环境

```bash
cd backend
python -m venv venv

# Windows 激活
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

#### 2.2 安装依赖

```bash
pip install -r requirements.txt
```

#### 2.3 配置环境变量

复制 `.env.example` 为 `.env` 并配置：

```bash
copy .env.example .env
```

编辑 `.env` 文件：

```env
# API 配置
API_KEY=your-api-key-here
API_RATE_LIMIT=60

# 豆包流式语音识别 API (ASR)
DOUBAO_ASR_APP_ID=your-app-id
DOUBAO_ASR_API_KEY=your-api-key
DOUBAO_ASR_RESOURCE_ID=volc.seedasr.auc

# 豆包端到端实时语音大模型 (NOVA)
VOLC_APP_ID=your-volc-app-id
VOLC_API_KEY=your-access-token
DOUBAO_REALTIME_RESOURCE_ID=volc.speech.dialog
DOUBAO_REALTIME_APP_KEY=your-app-key
DOUBAO_REALTIME_WS_URL=wss://openspeech.bytedance.com/api/v3/realtime/dialogue

# DeepSeek API (可选)
DEEPSEEK_API_KEY=your-deepseek-key
DEEPSEEK_BASE_URL=https://api.deepseek.com

# CORS 配置
CORS_ORIGINS=http://localhost:5173,http://localhost:8080
```

#### 2.4 安装 FFmpeg (Windows)

下载 FFmpeg: https://ffmpeg.org/download.html

解压并将 `bin` 目录添加到系统 PATH：

```bash
# 验证安装
ffmpeg -version
```

#### 2.5 启动后端服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

服务将在 http://localhost:8000 启动

API 文档: http://localhost:8000/docs

### 3. 前端部署 (UniApp)

#### 3.1 安装依赖

```bash
cd frontend
npm install
```

#### 3.2 开发模式运行

```bash
# H5 开发
npm run dev:h5

# 微信小程序
npm run dev:mp-weixin

# Android
npm run dev:app-android
```

#### 3.3 配置 API 地址

编辑 `frontend/services/api/http.ts`，确保 API 地址正确：

```typescript
const BASE_URL = 'http://localhost:8000/api'
const WS_URL = 'ws://localhost:8000'
```

---

## 生产环境部署

### 1. 使用 Gunicorn (Linux)

```bash
# 安装 gunicorn
pip install gunicorn

# 启动服务
gunicorn -w 4 -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --timeout 120 \
  --access-logfile /var/log/echomuse/access.log \
  --error-logfile /var/log/echomuse/error.log \
  app.main:app
```

### 2. 使用 Nginx 反向代理

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        
        # WebSocket 支持
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 86400;
    }

    location /api {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 3. 使用 Supervisor 管理进程

创建 `/etc/supervisor/conf.d/echomuse.conf`:

```ini
[program:echomuse]
command=/path/to/venv/bin/gunicorn -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000 app.main:app
directory=/path/to/EchoMuseAI/backend
user=www-data
autostart=true
autorestart=true
stderr_logfile=/var/log/echomuse/err.log
stdout_logfile=/var/log/echomuse/out.log
```

```bash
supervisorctl reread
supervisorctl update
supervisorctl start echomuse
```

---

## Docker 部署

### 1. 创建 Dockerfile

在项目根目录创建 `Dockerfile`:

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY backend/requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY backend/ .

# 创建上传目录
RUN mkdir -p uploads

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 2. 创建 docker-compose.yml

```yaml
version: '3.8'

services:
  backend:
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - API_KEY=${API_KEY}
      - DOUBAO_ASR_APP_ID=${DOUBAO_ASR_APP_ID}
      - DOUBAO_ASR_API_KEY=${DOUBAO_ASR_API_KEY}
      - VOLC_APP_ID=${VOLC_APP_ID}
      - VOLC_API_KEY=${VOLC_API_KEY}
      - DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
      - CORS_ORIGINS=${CORS_ORIGINS}
    volumes:
      - ./uploads:/app/uploads
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/docs"]
      interval: 30s
      timeout: 10s
      retries: 3

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/nginx/ssl:ro
    depends_on:
      - backend
    restart: unless-stopped
```

### 3. 创建 .env 文件

```env
# API 配置
API_KEY=your-production-api-key
API_RATE_LIMIT=100

# 豆包 ASR
DOUBAO_ASR_APP_ID=your-app-id
DOUBAO_ASR_API_KEY=your-api-key

# 豆包端到端实时语音
VOLC_APP_ID=your-volc-app-id
VOLC_API_KEY=your-access-token

# DeepSeek
DEEPSEEK_API_KEY=your-deepseek-key

# CORS
CORS_ORIGINS=https://your-domain.com
```

### 4. 启动服务

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

---

## 配置说明

### 环境变量详解

#### API 配置

| 变量名 | 说明 | 示例 |
|--------|------|------|
| API_KEY | API 认证密钥 | `my-secret-key-123` |
| API_RATE_LIMIT | 每分钟请求限制 | `60` |

#### 豆包 ASR 配置

| 变量名 | 说明 | 获取方式 |
|--------|------|----------|
| DOUBAO_ASR_APP_ID | ASR 应用 ID | 火山引擎控制台 |
| DOUBAO_ASR_API_KEY | ASR API Key | 火山引擎控制台 |
| DOUBAO_ASR_RESOURCE_ID | ASR 资源 ID | 固定值 `volc.seedasr.auc` |
| DOUBAO_ASR_WS_URL | ASR WebSocket URL | 固定值 |

#### 豆包端到端实时语音大模型配置

| 变量名 | 说明 | 获取方式 |
|--------|------|----------|
| VOLC_APP_ID | 应用 ID | 火山引擎控制台 |
| VOLC_API_KEY | Access Token | 火山引擎控制台（试用账号） |
| DOUBAO_REALTIME_RESOURCE_ID | 资源 ID | 固定值 `volc.speech.dialog` |
| DOUBAO_REALTIME_APP_KEY | 应用 Key | 火山引擎控制台 |
| DOUBAO_REALTIME_WS_URL | WebSocket URL | 固定值 |

#### DeepSeek 配置 (可选)

| 变量名 | 说明 |
|--------|------|
| DEEPSEEK_API_KEY | DeepSeek API Key |
| DEEPSEEK_BASE_URL | API 基础地址 |
| DEEPSEEK_MODEL | 模型名称，默认 `deepseek-chat` |

#### 图像生成配置 (可选)

| 变量名 | 说明 |
|--------|------|
| IMAGE_API_KEY | 图像生成 API Key |
| IMAGE_API_URL | 图像生成 API 地址 |

#### CORS 配置

| 变量名 | 说明 | 示例 |
|--------|------|------|
| CORS_ORIGINS | 允许的源 (逗号分隔) | `http://localhost:5173,https://example.com` |

---

## 常见问题

### 1. 启动失败：缺少 FFmpeg

**错误**: `FFmpeg 不可用，WebM 等格式可能无法处理`

**解决**:
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg

# Windows
# 下载 FFmpeg 并添加到 PATH
```

### 2. 认证失败 (401)

**错误**: `HTTP 401` 认证失败

**解决**:
1. 检查 API Key 是否正确
2. 确认 API Key 是否有权限访问对应服务
3. 检查 API Key 是否已过期
4. 确认火山引擎账号是否已完成实名认证

### 3. CORS 跨域错误

**错误**: `Access-Control-Allow-Origin header is missing`

**解决**:
在 `.env` 中配置正确的 CORS 源：

```env
CORS_ORIGINS=http://localhost:5173,https://your-domain.com
```

### 4. WebSocket 连接失败

**错误**: `WebSocket connection failed`

**解决**:
1. 检查防火墙设置
2. 确认 WebSocket URL 正确
3. 检查 Nginx 配置是否支持 WebSocket
4. 查看后端日志获取详细错误信息

### 5. 音频转写超时

**错误**: `ASR processing timeout`

**解决**:
1. 检查网络连接
2. 确认音频文件格式正确 (推荐 WAV)
3. 确认音频文件不太大 (建议 < 20MB)
4. 检查豆包 API 服务状态

### 6. 端口被占用

**错误**: `Port 8000 is already in use`

**解决**:
```bash
# 查找占用端口的进程
netstat -ano | findstr :8000

# 结束进程或使用其他端口
uvicorn app.main:app --port 8001
```

### 7. 依赖安装失败

**错误**: `pip install failed`

**解决**:
```bash
# 更新 pip
python -m pip install --upgrade pip

# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 性能优化

### 1. 使用缓存

启用 Redis 缓存 (可选)：

```env
REDIS_URL=redis://localhost:6379
```

### 2. 数据库优化

如需持久化存储，配置数据库：

```env
DATABASE_URL=postgresql://user:pass@localhost/echomuse
```

### 3. 负载均衡

使用 Nginx 做负载均衡：

```nginx
upstream echomuse_backend {
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
    server 127.0.0.1:8003;
}
```

### 4. 监控

集成监控服务：

```env
SENTRY_DSN=https://xxx@sentry.io/xxx
METRICS_ENABLED=true
```

---

## 安全建议

1. **API Key 安全**
   - 不要将 API Key 提交到 Git
   - 使用环境变量存储敏感信息
   - 定期更换 API Key

2. **CORS 配置**
   - 生产环境只允许可信域名
   - 不要使用 `*` 作为 CORS 源

3. **限流配置**
   - 根据业务需求设置合理的限流阈值
   - 启用 IP 白名单

4. **日志审计**
   - 定期检查访问日志
   - 监控系统异常行为

5. **HTTPS**
   - 生产环境必须使用 HTTPS
   - 配置 SSL/TLS 证书

---

## 更新升级

### 后端更新

```bash
# 拉取最新代码
git pull

# 更新依赖
pip install -r requirements.txt

# 重启服务
supervisorctl restart echomuse
# 或
docker-compose restart backend
```

### 前端更新

```bash
# 拉取最新代码
git pull

# 重新构建
npm run build:h5
```

---

## 技术支持

如遇到问题，请：

1. 查看日志文件
2. 检查环境变量配置
3. 确认外部服务状态
4. 查看官方文档

日志文件位置：
- 后端: `/var/log/echomuse/`
- Docker: `docker-compose logs -f`

---

## 许可证

MIT License
