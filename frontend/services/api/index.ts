import { request, resolveApiBase } from './http'
import type {
  TranscriptSegment,
  TranscribeResult,
  AIAnalysis,
  GeneratedContent,
  GeneratedImage,
  ContentKind,
  Project,
  ChatMessage
} from '@/types'

/** 上传音频文件并转写（支持 App 文件路径和 H5 Blob URL） */
export async function transcribe(filePath: string): Promise<TranscribeResult> {
  // H5 端 Blob URL → 用 fetch + FormData 上传
  if (filePath.startsWith('blob:')) {
    const blob = await fetch(filePath).then(r => r.blob())
    const formData = new FormData()
    formData.append('audio', blob, 'recording.webm')

    const resp = await fetch(resolveApiBase() + '/transcribe', {
      method: 'POST',
      body: formData,
    })
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => ({}))
      throw new Error(errBody.error || '转写失败')
    }
    const body = await resp.json()
    return body.data ?? body
  }

  // App 端文件路径 → uni.uploadFile
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: resolveApiBase() + '/transcribe',
      filePath,
      name: 'audio',
      timeout: 120000,
      success: (res) => {
        try {
          const body = JSON.parse(res.data)
          if (body && body.ok === false) reject(new Error(body.error || '转写失败'))
          else resolve(body.data ?? body)
        } catch (e) {
          reject(e as Error)
        }
      },
      fail: (e) => reject(new Error(e.errMsg || '上传失败'))
    })
  })
}

/** 后端连通性探测 */
export function ping(): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>({ url: '/health', method: 'GET', timeout: 4000 })
}

/** 直接用文本进行 AI 分析 */
export function analyze(text: string): Promise<AIAnalysis> {
  return request<AIAnalysis>({ url: '/analyze', method: 'POST', data: { text } })
}

/** 生成结构化内容（博客/小红书/口播稿等） */
export function generateContent(params: {
  text: string
  kind: ContentKind
  analysis?: AIAnalysis
}): Promise<GeneratedContent> {
  return request<GeneratedContent>({ url: '/generate/content', method: 'POST', data: params })
}

/** 生成图片 prompt 与图片 */
export function generateImages(params: {
  text: string
  count?: number
  style?: string
}): Promise<{ prompt: string; images: GeneratedImage[] }> {
  return request({ url: '/generate/images', method: 'POST', data: params })
}

/** 持续对话 */
export function chat(params: {
  project_id?: string
  history: ChatMessage[]
  message: string
}): Promise<ChatMessage> {
  return request<ChatMessage>({ url: '/chat', method: 'POST', data: params })
}

/** 全自动管线：意图识别 → 分析 → 内容生成 → 图像/视频/音乐/PPT */
export interface AutoPipelineResult {
  intents: string[]
  title: string
  summary: string
  analysis: AIAnalysis | null
  content: GeneratedContent | null
  images: { prompt: string; images: GeneratedImage[] } | null
  video?: { title: string; script: string; style: string; duration: number; prompt: string } | null
  music?: { title: string; description: string; style: string; mood: string; duration: number; prompt: string } | null
  ppt?: { title: string; markdown: string; pages: number } | null
  elapsed_ms: number
  created_at: number
}

export function autoPipeline(text: string): Promise<AutoPipelineResult> {
  return request<AutoPipelineResult>({ url: '/auto-pipeline', method: 'POST', data: { text }, timeout: 180000 })
}

/* ───── NOVA 语音助手 ───── */

export interface NovaChatResult {
  reply: string
  tts_text: string
  emotion: { primary: string; confidence: number; description: string }
  mode: string
  session_id: string
  elapsed_ms: number
  timestamp: number
}

export function novaChat(params: {
  text: string
  session_id?: string
  current_page?: string
  project_title?: string
  emotion?: string
}): Promise<NovaChatResult> {
  return request<NovaChatResult>({ url: '/nova/chat', method: 'POST', data: params, timeout: 30000 })
}

export function novaTTS(text: string, mode?: string): ArrayBuffer {
  // TTS 返回音频二进制，用 uni.downloadFile 方式处理
  const base = resolveApiBase()
  return uni.downloadFile({
    url: `${base}/nova/tts`,
    method: 'POST',
    header: { 'Content-Type': 'application/json' },
    data: JSON.stringify({ text, mode: mode || 'casual' }),
  }) as unknown as ArrayBuffer
}

export function novaEmotion(text: string): Promise<{ emotion: { primary: string; confidence: number; description: string }; mode: string }> {
  return request({ url: '/nova/emotion', method: 'POST', data: { text } })
}

export function novaClear(session_id?: string): Promise<{ ok: boolean }> {
  return request({ url: '/nova/clear', method: 'POST', data: { session_id: session_id || 'default' } })
}

/* ───── 项目持久化 ───── */
export const projects = {
  list:   () => request<Project[]>({ url: '/projects', method: 'GET' }),
  create: (p: Partial<Project>) => request<Project>({ url: '/projects', method: 'POST', data: p }),
  get:    (id: string) => request<Project>({ url: `/projects/${id}` }),
  update: (id: string, patch: Partial<Project>) =>
            request<Project>({ url: `/projects/${id}`, method: 'PUT', data: patch }),
  remove: (id: string) => request<{ id: string }>({ url: `/projects/${id}`, method: 'DELETE' })
}
