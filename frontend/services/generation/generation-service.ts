/**
 * 生成服务对外门面
 *
 * - 新代码请直接 import { TuziService, SettingsManager, ModelRegistry } from '@/services/generation'
 * - 旧代码（ConfigManager / generationService）通过这里向后兼容，方法签名保持不变
 */

export * from './types'
export { ModelRegistry, BUILTIN_MODELS, ASPECT_TO_SIZE, SUPPORTED_ASPECTS, aspectToSize, sizeToAspect, normalizeSize, guessModelType, guessVendor, TUZI_BASE_URL, TUZI_BUSINESS_BASE_URL, TUZI_PROFILE_ID, TUZI_ENDPOINTS, DEFAULT_MODEL_BY_TYPE } from './models'
export { SettingsManager } from './settings'
export { TuziService } from './tuzi-service'

import { TuziService } from './tuzi-service'
import { SettingsManager } from './settings'
import { TUZI_PROFILE_ID, ModelRegistry } from './models'
import { GenerationError } from './types'
import type {
  GenerationParams,
  GenerationResult,
  ModelType,
  AuthType,
  ProviderProfile
} from './types'

/* ============================== 向后兼容层 ============================== */

export interface LegacyGenerationConfig {
  apiKey: string
  baseUrl: string
  authType?: AuthType
  defaultModels?: Partial<Record<'image' | 'video' | 'ppt' | 'audio', string>>
}

/**
 * 旧 ConfigManager — 桥接到 SettingsManager
 *
 * 关键：isConfigured() 内部读 SettingsManager 的响应式 ref，
 * 因此外部 `computed(() => ConfigManager.isConfigured())` 能正确依赖收集。
 */
export const ConfigManager = {
  setConfig(cfg: LegacyGenerationConfig): void {
    if (!cfg.apiKey) throw new Error('apiKey 不能为空')
    if (!cfg.baseUrl) throw new Error('baseUrl 不能为空')

    SettingsManager.updateProfile(TUZI_PROFILE_ID, {
      apiKey: cfg.apiKey.trim(),
      baseUrl: cfg.baseUrl.replace(/\/+$/, ''),
      authType: cfg.authType ?? 'bearer'
    })

    if (cfg.defaultModels) {
      const map: Record<string, ModelType> = {
        image: 'image',
        video: 'video',
        audio: 'audio',
        ppt:   'text'
      }
      for (const [k, modelId] of Object.entries(cfg.defaultModels)) {
        if (!modelId) continue
        const type = map[k]
        if (type) SettingsManager.setDefaultModel(type, { profileId: TUZI_PROFILE_ID, modelId })
      }
    }
  },

  patch(partial: Partial<LegacyGenerationConfig>): void {
    if (Object.keys(partial).length === 0) return
    const cur = SettingsManager.getActiveProfile()
    this.setConfig({
      apiKey: partial.apiKey ?? cur.apiKey,
      baseUrl: partial.baseUrl ?? cur.baseUrl,
      authType: partial.authType ?? cur.authType,
      defaultModels: partial.defaultModels
    })
  },

  getConfig(): LegacyGenerationConfig {
    const p = SettingsManager.getActiveProfile()
    const d = SettingsManager.getDefaults()
    return {
      apiKey: p.apiKey,
      baseUrl: p.baseUrl,
      authType: p.authType,
      defaultModels: {
        image: d.image.modelId,
        video: d.video.modelId,
        audio: d.audio.modelId,
        ppt:   d.text.modelId
      }
    }
  },

  /** 响应式：在 computed 里调用即可获得自动重算 */
  isConfigured(): boolean {
    return SettingsManager.isConfigured.value
  },

  reset(): void {
    SettingsManager.reset()
  }
}

/**
 * 旧 generationService — 4 个方法签名不变
 */
export const generationService = {
  async generateImage(params: { prompt: string; aspectRatio?: string; size?: string; signal?: AbortSignal; timeoutMs?: number }): Promise<{ url: string; format?: string; raw?: unknown }> {
    const r = await TuziService.generateImage({
      type: 'image',
      prompt: params.prompt,
      aspectRatio: params.aspectRatio,
      size: params.size,
      signal: params.signal,
      timeoutMs: params.timeoutMs
    })
    return { url: r.url!, format: r.format, raw: r.raw }
  },

  async generateVideo(params: { prompt: string; aspectRatio?: string; duration?: number; signal?: AbortSignal; timeoutMs?: number }): Promise<{ url: string; format?: string; duration?: number; raw?: unknown }> {
    const r = await TuziService.generateVideo({
      type: 'video',
      prompt: params.prompt,
      aspectRatio: params.aspectRatio,
      duration: params.duration,
      signal: params.signal,
      timeoutMs: params.timeoutMs
    })
    return { url: r.url!, format: r.format, duration: r.duration, raw: r.raw }
  },

  /**
   * PPT：Tuzi 没有原生 PPT 端点，退化为用 text 模型生成结构化 markdown，
   * 并把 markdown 包成 data URL 返回，前端可下载或预览。
   */
  async generatePPT(params: { prompt: string; pages?: number; signal?: AbortSignal; timeoutMs?: number }): Promise<{ url: string; format?: string; pages?: number; raw?: unknown }> {
    const pages = params.pages ?? 10
    const sys = `你是顶级演示设计师。请输出 ${pages} 页 PPT 大纲（Markdown 格式），每页含：## 第 N 页 · 标题，正文 3-5 个要点。结构清晰、节奏现代。`
    const r = await TuziService.generateText({
      type: 'text',
      system: sys,
      prompt: params.prompt,
      signal: params.signal,
      timeoutMs: params.timeoutMs ?? 120_000
    })
    const md = r.text || ''
    const url = `data:text/markdown;base64,${b64(md)}`
    return { url, format: 'md', pages, raw: r.raw }
  },

  async generateAudio(params: { prompt: string; duration?: number; signal?: AbortSignal; timeoutMs?: number }): Promise<{ url: string; format?: string; duration?: number; raw?: unknown }> {
    const r = await TuziService.generateAudio({
      type: 'audio',
      prompt: params.prompt,
      duration: params.duration,
      signal: params.signal,
      timeoutMs: params.timeoutMs
    })
    return { url: r.url!, format: r.format, duration: r.duration, raw: r.raw }
  }
}

function b64(s: string): string {
  if (typeof btoa !== 'undefined') {
    try { return btoa(unescape(encodeURIComponent(s))) } catch { /* fallthrough */ }
  }
  // uni-app 兼容
  const bytes = new TextEncoder().encode(s)
  let bin = ''
  bytes.forEach((b) => (bin += String.fromCharCode(b)))
  // @ts-ignore
  return typeof btoa !== 'undefined' ? btoa(bin) : Buffer.from(s, 'utf-8').toString('base64')
}

/* ============================== 重新导出 ============================== */

export { GenerationError }
export type { GenerationParams, GenerationResult, ProviderProfile }
