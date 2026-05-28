/**
 * 模型注册表 + 尺寸映射
 *
 * 配置严格对齐参考工程：
 *   - size 字段直接使用宽高比字符串（如 '16:9'），不再做像素换算
 *   - 模型 ID/默认模型与 Tuzi 官方一致
 */

import type { ModelConfig, ModelRef, ModelType } from './types'

/* ----------------------------- 尺寸 / 画幅 ----------------------------- */

/** Tuzi 接口直接接受 ratio 字符串作为 size，但保留 pixel 映射用于 UI 展示 */
export const ASPECT_TO_PIXELS: Record<string, string> = {
  '1:1':  '1024x1024',
  '16:9': '1792x1024',
  '9:16': '1024x1792',
  '4:3':  '1536x1152',
  '3:4':  '1152x1536'
}

export const SUPPORTED_ASPECTS = Object.keys(ASPECT_TO_PIXELS)

const PIXEL_REGEX = /^\d+x\d+$/i
const RATIO_REGEX = /^\d+:\d+$/

/** 给 Tuzi API 用的 size：优先 ratio 透传 */
export function normalizeSize(input?: string): string | undefined {
  if (!input) return undefined
  if (RATIO_REGEX.test(input)) return input
  // 兼容老调用方传了 pixel 字符串：尝试反推 ratio
  if (PIXEL_REGEX.test(input)) {
    const [w, h] = input.split('x').map(Number)
    const r = w / h
    let best = '1:1'
    let bestDiff = Infinity
    for (const a of SUPPORTED_ASPECTS) {
      const [aw, ah] = ASPECT_TO_PIXELS[a].split('x').map(Number)
      const diff = Math.abs(r - aw / ah)
      if (diff < bestDiff) { bestDiff = diff; best = a }
    }
    return best
  }
  return input
}

/** UI 展示用：把 ratio 转 pixel */
export function aspectToPixels(aspect?: string): string | undefined {
  if (!aspect) return undefined
  if (PIXEL_REGEX.test(aspect)) return aspect.toLowerCase()
  return ASPECT_TO_PIXELS[aspect]
}

/* ----------------------------- 内置 Tuzi 模型 ----------------------------- */

export const TUZI_PROFILE_ID = 'tuzi'
export const TUZI_BASE_URL = 'https://api.tu-zi.com/v1'
export const TUZI_BUSINESS_BASE_URL = 'https://business.tu-zi.com/v1'

export const BUILTIN_MODELS: ModelConfig[] = [
  /* 图像 */
  {
    id: 'gpt-image-2-vip',
    label: 'GPT Image 2 VIP',
    shortCode: 'GI2-VIP',
    type: 'image',
    vendor: 'GPT',
    isVip: true,
    imageDefaults: { aspectRatio: '1:1', width: 1024, height: 1024 },
    recommendedScore: 95
  },
  {
    id: 'gemini-3-pro-image-preview-vip',
    label: 'Gemini 3 Pro Image',
    shortCode: 'G3P-VIP',
    type: 'image',
    vendor: 'Gemini',
    isVip: true,
    imageDefaults: { aspectRatio: '1:1', width: 1024, height: 1024 },
    recommendedScore: 92
  },

  /* 视频 */
  {
    id: 'seedance-1.5-pro',
    label: 'Seedance 1.5 Pro',
    shortCode: 'SD1.5',
    type: 'video',
    vendor: '即梦',
    videoDefaults: { duration: '5', size: '16:9', aspectRatio: '16:9' },
    recommendedScore: 95
  },
  {
    id: 'veo3.1',
    label: 'Veo 3.1',
    shortCode: 'V3.1',
    type: 'video',
    vendor: 'Google',
    videoDefaults: { duration: '8', size: '16:9', aspectRatio: '16:9' },
    recommendedScore: 92
  },

  /* 音频 */
  {
    id: 'suno_music',
    label: 'Suno Music',
    type: 'audio',
    vendor: 'Suno',
    recommendedScore: 92
  },

  /* 文本 */
  {
    id: 'gemini-2.5-flash-thinking-exp-1219',
    label: 'Gemini Flash Thinking',
    type: 'text',
    vendor: 'Gemini',
    recommendedScore: 96
  },
  {
    id: 'gemini-2.5-pro-preview-06-05',
    label: 'Gemini Pro',
    type: 'text',
    vendor: 'Gemini',
    recommendedScore: 94
  }
]

/* ----------------------------- 默认模型 ----------------------------- */

export const DEFAULT_MODEL_BY_TYPE: Record<ModelType, ModelRef> = {
  image: { profileId: TUZI_PROFILE_ID, modelId: 'gpt-image-2-vip' },
  video: { profileId: TUZI_PROFILE_ID, modelId: 'seedance-1.5-pro' },
  text:  { profileId: TUZI_PROFILE_ID, modelId: 'gemini-2.5-flash-thinking-exp-1219' },
  audio: { profileId: TUZI_PROFILE_ID, modelId: 'suno_music' }
}

/* ----------------------------- 端点 ----------------------------- */

export const TUZI_ENDPOINTS = {
  image:  '/images/generations',
  video:  '/v1/videos',
  text:   '/chat/completions',
  audio:  '/audio/generations',
  models: '/models'
} as const

/* ----------------------------- 运行时注册表 ----------------------------- */

class ModelRegistryImpl {
  private models = new Map<string, ModelConfig>()

  constructor() {
    BUILTIN_MODELS.forEach((m) => this.models.set(this.key(TUZI_PROFILE_ID, m.id), m))
  }

  private key(profileId: string, modelId: string): string {
    return `${profileId}::${modelId}`
  }

  register(profileId: string, model: ModelConfig): void {
    this.models.set(this.key(profileId, model.id), model)
  }

  unregister(ref: ModelRef): void {
    this.models.delete(this.key(ref.profileId, ref.modelId))
  }

  get(ref: ModelRef): ModelConfig | undefined {
    return this.models.get(this.key(ref.profileId, ref.modelId))
  }

  list(filter?: { type?: ModelType; profileId?: string }): ModelConfig[] {
    const all = Array.from(this.models.entries()).map(([k, v]) => {
      const [profileId] = k.split('::')
      return { ...v, vendor: v.vendor || profileId, _profileId: profileId } as ModelConfig & { _profileId: string }
    })
    return all
      .filter((m) => !filter?.type || m.type === filter.type)
      .filter((m) => !filter?.profileId || m._profileId === filter.profileId)
      .sort((a, b) => (b.recommendedScore ?? 0) - (a.recommendedScore ?? 0))
  }

  has(ref: ModelRef): boolean {
    return this.models.has(this.key(ref.profileId, ref.modelId))
  }

  /** 从远端 /models 返回的列表批量注入（不覆盖内置评分） */
  bulkRegisterFromRemote(profileId: string, ids: string[], type: ModelType = 'text'): void {
    for (const id of ids) {
      const ref = { profileId, modelId: id }
      if (this.has(ref)) continue
      this.register(profileId, {
        id,
        label: id,
        type,
        vendor: profileId,
        recommendedScore: 70
      })
    }
  }
}

export const ModelRegistry = new ModelRegistryImpl()

/* 旧导出别名 —— 保持向后兼容 */
export const ASPECT_TO_SIZE = ASPECT_TO_PIXELS
export const aspectToSize = aspectToPixels
export const sizeToAspect = normalizeSize

/* ----------------------------- 智能分类 ----------------------------- */

/** 根据模型 ID 关键字猜 type，未匹配上回 'text' */
export function guessModelType(id: string): ModelType {
  const s = id.toLowerCase()
  if (/(^|[-_/])(image|img|dall-?e|flux|sd|stable.?diffusion|midjourney|mj|gpt-image|gemini.*image)/.test(s)) return 'image'
  if (/(^|[-_/])(video|veo|sora|seedance|kling|runway|wan|cogvideo|hunyuan-video|mp4)/.test(s)) return 'video'
  if (/(^|[-_/])(audio|music|tts|sonic|suno|udio|whisper|voice|speech|elevenlabs|mp3|wav)/.test(s)) return 'audio'
  return 'text'
}

/** 根据模型 ID 推断厂商（用于 UI 展示） */
export function guessVendor(id: string): string {
  const s = id.toLowerCase()
  if (/^gpt|openai|o1|o3/.test(s)) return 'OpenAI'
  if (/gemini|google/.test(s)) return 'Google'
  if (/claude|anthropic/.test(s)) return 'Anthropic'
  if (/deepseek/.test(s)) return 'DeepSeek'
  if (/qwen|tongyi/.test(s)) return '阿里'
  if (/glm|chatglm|zhipu/.test(s)) return '智谱'
  if (/grok/.test(s)) return 'xAI'
  if (/llama|meta/.test(s)) return 'Meta'
  if (/seedance|doubao|jimeng/.test(s)) return '字节'
  if (/kling|kuaishou/.test(s)) return '快手'
  if (/veo|sora/.test(s)) return /sora/.test(s) ? 'OpenAI' : 'Google'
  if (/suno/.test(s)) return 'Suno'
  if (/udio/.test(s)) return 'Udio'
  if (/flux/.test(s)) return 'BFL'
  if (/midjourney|mj/.test(s)) return 'Midjourney'
  return 'Tuzi'
}
