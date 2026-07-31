# EchoMuseAI 快速开始指南

## 🚀 5 分钟快速上手

### 第一步：环境准备

确保你已安装以下软件：

- **Python 3.10+** - 后端运行环境
- **Node.js 18+** - 前端运行环境
- **FFmpeg** - 音频格式转换

验证安装：

```bash
python --version    # Python 3.10+
node --version     # Node.js 18+
ffmpeg -version    # FFmpeg 已安装
```

### 第二步：克隆项目

```bash
cd D:\Develop
git clone https://your-repo-url/EchoMuseAI.git
cd EchoMuseAI
```

### 第三步：配置 API 密钥

#### 3.1 复制环境变量模板

```bash
cd backend
copy .env.example .env
```

#### 3.2 获取豆包 API 密钥

1. 访问 [火山引擎控制台](https://console.volcengine.com/)
2. 注册/登录账号
3. 开通「流式语音识别」服务
4. 创建应用，获取 `App ID` 和 `API Key`

#### 3.3 配置 .env 文件

编辑 `backend/.env`：

```env
# API 认证密钥 (自定义)
API_KEY=my-secret-key-123

# 豆包流式语音识别 API (ASR)
DOUBAO_ASR_APP_ID=your-app-id-here
DOUBAO_ASR_API_KEY=your-api-key-here
DOUBAO_ASR_RESOURCE_ID=volc.seedasr.auc

# 豆包端到端实时语音大模型 (NOVA)
VOLC_APP_ID=your-volc-app-id
VOLC_API_KEY=your-access-token-here
DOUBAO_REALTIME_RESOURCE_ID=volc.speech.dialog
DOUBAO_REALTIME_APP_KEY=your-app-key-here

# CORS 配置 (开发环境)
CORS_ORIGINS=http://localhost:5173

# DeepSeek API (可选，用于对话生成)
DEEPSEEK_API_KEY=your-deepseek-key
```

### 第四步：启动后端服务

#### 4.1 创建虚拟环境

```bash
cd backend
python -m venv venv
venv\Scripts\activate    # Windows
# source venv/bin/activate  # Linux/Mac
```

#### 4.2 安装依赖

```bash
pip install -r requirements.txt
```

#### 4.3 启动服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

✅ 服务启动成功！

- API 地址: http://localhost:8000
- API 文档: http://localhost:8000/docs

### 第五步：启动前端

#### 5.1 安装前端依赖

```bash
cd frontend
npm install
```

#### 5.2 启动开发服务器

```bash
npm run dev:h5
```

✅ 前端启动成功！

- 访问地址: http://localhost:5173

---

## 📱 使用 NOVA 语音助手

### 方法一：按住说话

1. 打开前端页面
2. 点击右下角的 NOVA 按钮
3. **按住说话按钮**，说出你的问题
4. 松开按钮，NOVA 会自动识别并回复
5. 回复内容会自动朗读

### 方法二：上传音频

1. 进入「录音」页面
2. 上传音频文件
3. 系统会自动转写并分析

### 方法三：文本对话

1. 在主界面输入文本
2. NOVA 会分析内容并生成回复

---

## 🧪 测试功能

### 测试 API

使用 curl 测试 API：

```bash
# 测试 NOVA 对话
curl -X POST http://localhost:8000/api/nova/chat \
  -H "X-API-Key: my-secret-key-123" \
  -H "Content-Type: application/json" \
  -d '{"text": "你好，NOVA"}'

# 测试音频转写
curl -X POST http://localhost:8000/api/transcribe \
  -H "X-API-Key: my-secret-key-123" \
  -F "audio=@test.wav"
```

### 测试 WebSocket

使用 WebSocket 测试工具（如 Postman 或浏览器控制台）：

```
ws://localhost:8000/ws/nova?api_key=my-secret-key-123
```

---

## 🔧 常见问题快速排查

### ❌ 服务启动失败

**问题**: `Port 8000 is already in use`

```bash
# 查找占用端口的进程
netstat -ano | findstr :8000

# 结束进程或使用其他端口
uvicorn app.main:app --port 8001
```

### ❌ 音频转写失败

**问题**: `FFmpeg 不可用`

```bash
# Windows: 下载 FFmpeg 并添加到 PATH
# Ubuntu/Debian:
sudo apt install ffmpeg
# macOS:
brew install ffmpeg
```

### ❌ 认证失败 (401)

**检查**:
1. `.env` 文件中 API Key 是否正确
2. API Key 是否有对应服务的权限
3. 豆包账号是否已完成实名认证

### ❌ CORS 错误

**解决**:
在 `.env` 中添加前端地址：

```env
CORS_ORIGINS=http://localhost:5173,http://localhost:8080
```

---

## 📚 下一步

### 深入学习

- 📖 [完整 API 文档](./API_DOCUMENTATION.md) - 了解所有 API 端点
- 🚀 [部署指南](./DEPLOYMENT_GUIDE.md) - 生产环境部署
- 📖 [项目指南](./指南.md) - 功能详细介绍

### 功能探索

1. **NOVA 语音助手** - 实时语音对话
2. **语音转写** - 音频文件转文字
3. **AI 分析** - 10 维度内容分析
4. **内容生成** - 自动生成博客、文案
5. **图像生成** - AI 绘图功能

---

## ⚡ 快速命令参考

```bash
# 后端启动
cd backend
venv\Scripts\activate
uvicorn app.main:app --reload

# 前端启动
cd frontend
npm run dev:h5

# 安装依赖
pip install -r requirements.txt
npm install

# 运行测试
pytest backend/tests/

# 查看日志
docker-compose logs -f
```

---

## 🆘 获取帮助

遇到问题？

1. 查看 [常见问题](#-常见问题快速排查)
2. 查看 [部署指南](./DEPLOYMENT_GUIDE.md#常见问题)
3. 查看 [API 文档](./API_DOCUMENTATION.md#常见问题)
4. 查看后端日志获取详细信息

---

**🎉 恭喜！你已成功运行 EchoMuseAI！**

开始探索 NOVA 语音助手的强大功能吧！
