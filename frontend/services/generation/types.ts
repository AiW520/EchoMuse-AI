/**
 * Tuzi 生成服务 - 类型定义
 */

export type ModelType = 'image' | 'video' | 'text' | 'audio'

export type AuthType = 'bearer' | 'header'

/** 模型唯一标识：profile + modelId */
export interface ModelRef {
  profileId: string
  modelId: string
}

export interface ModelConfig {
  id: string
  label: string
  shortCode?: string
  type: ModelType
  vendor: string
  isVip?: boolean
  imageDefaults?: {
    aspectRatio: string
    width: number
    height: number
  }
  videoDefaults?: {
    duration: string
    size: string
    aspectRatio: string
  }
  recommendedScore?: number
}

/** 服务商（API Key + baseUrl 一组） */
export interface ProviderProfile {
  id: string
  name: string
  baseUrl: string
  apiKey: string
  authType: AuthType
  isBuiltin?: boolean
}

export interface GenerationParams {
  type: ModelType
  modelRef?: ModelRef
  prompt: string
  /** 图像/视频画幅 — '1:1' / '16:9' 等 */
  aspectRatio?: string
  /** 像素尺寸，覆盖 aspectRatio */
  size?: string
  /** 视频/音频时长（秒） */
  duration?: number
  /** 文本生成：上下文消息 */
  history?: Array<{ role: 'system' | 'user' | 'assistant'; content: string }>
  system?: string
  temperature?: number
  /** 透传给 Tuzi 的额外字段 */
  extra?: Record<string, unknown>
  timeoutMs?: number
  signal?: AbortSignal
}

export interface GenerationResult {
  type: ModelType
  /** image/video/audio 都使用 url */
  url?: string
  /** text 类型 */
  text?: string
  format?: string
  duration?: number
  width?: number
  height?: number
  raw?: unknown
}

export class GenerationError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly body: unknown,
    message: string
  ) {
    super(message)
    this.name = 'GenerationError'
  }
}
