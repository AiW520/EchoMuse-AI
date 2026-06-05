export interface TranscriptSegment {
  id: string
  start: number
  end: number
  text: string
  speaker?: string
  confidence?: number
}

/** 转写来源标识 */
export type TranscribeSource = 'doubao_asr' | 'whisper' | 'llm_simulated' | 'mock'

/** 转写完整响应 */
export interface TranscribeResult {
  segments: TranscriptSegment[]
  text: string
  source: TranscribeSource
  model?: string
  file_size?: number
}

export type ContentKind =
  | 'tech_blog'
  | 'xiaohongshu'
  | 'video_script'
  | 'podcast_script'
  | 'startup_plan'

export interface AIAnalysis {
  positioning: string
  user_persona: string
  scenarios: string
  market: string
  pain_points: string
  business_model: string
  mvp: string
  tech_stack: string
  risks: string
  optimization: string
}

export interface GeneratedContent {
  kind: ContentKind
  title: string
  markdown: string
  created_at: number
}

/* —— 多类型生成产物 —— */
export interface GeneratedImage {
  id: string
  prompt: string
  url: string
  width?: number
  height?: number
  created_at: number
}

export interface GeneratedVideo {
  id: string
  prompt: string
  url: string
  duration?: number
  aspect_ratio?: string
  cover?: string
  created_at: number
}

export interface GeneratedPPT {
  id: string
  prompt: string
  url: string
  pages?: number
  title?: string
  created_at: number
}

export interface GeneratedAudio {
  id: string
  prompt: string
  url: string
  duration?: number
  title?: string
  created_at: number
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system'
  content: string
  ts: number
}

export interface Project {
  id: string
  title: string
  cover?: string
  summary: string
  tags: string[]
  transcript: TranscriptSegment[]
  analysis?: AIAnalysis
  contents: GeneratedContent[]
  images: GeneratedImage[]
  videos?: GeneratedVideo[]
  ppts?: GeneratedPPT[]
  audios?: GeneratedAudio[]
  conversation: ChatMessage[]
  created_at: number
  updated_at: number
}

export interface APIResult<T> {
  ok: boolean
  data?: T
  error?: string
}
