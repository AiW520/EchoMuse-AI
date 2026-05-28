/**
 * Tuzi API 生成服务
 *
 * 端点：
 *   image:  POST {base}/images/generations
 *   video:  POST {base}/v1/videos       —— 注意：视频是绝对路径，相对 host 而非 base
 *   text:   POST {base}/chat/completions
 *   audio:  POST {base}/audio/generations
 *
 * 鉴权：bearer 或 X-API-Key
 * 异步：视频任务返回 task_id，自动轮询
 */

import { normalizeSize, TUZI_ENDPOINTS } from './models'
import { ModelRegistry } from './models'
import { SettingsManager } from './settings'
import {
  GenerationError,
  type GenerationParams,
  type GenerationResult,
  type ModelRef,
  type ModelType,
  type ProviderProfile
} from './types'

// ═══ APP-PLUS polyfill：AbortController / DOMException 在原生运行时不存在 ═══
if (typeof AbortController === 'undefined') {
  ;(globalThis as any).AbortController = class {
    signal: any
    constructor() {
      const listeners: Array<() => void> = []
      this.signal = {
        aborted: false,
        addEventListener(_type: string, fn: () => void) { listeners.push(fn) },
        removeEventListener(_type: string, fn: () => void) {
          const idx = listeners.indexOf(fn)
          if (idx > -1) listeners.splice(idx, 1)
        },
        _fireAbort() { this.aborted = true; listeners.forEach(fn => { try { fn() } catch {} }) },
      }
    }
    abort() { this.signal._fireAbort() }
  }
}
if (typeof DOMException === 'undefined') {
  ;(globalThis as any).DOMException = class extends Error {
    code: string
    constructor(message: string, name: string) {
      super(message)
      this.name = name
      this.code = name
    }
  }
}

/* ----------------------------- HTTP 适配 ----------------------------- */

interface RawResponse<T = unknown> {
  status: number
  ok: boolean
  data: T
  text: string
}

async function doFetch(
  url: string,
  init: { method: string; headers: Record<string, string>; body?: string; signal?: AbortSignal }
): Promise<RawResponse> {
  if (typeof fetch !== 'undefined') {
    const res = await fetch(url, init)
    const text = await res.text()
    let data: unknown = text
    try { data = text ? JSON.parse(text) : null } catch { /* keep text */ }
    return { status: res.status, ok: res.ok, data, text }
  }
  const uniReq: any = (globalThis as any).uni?.request
  if (!uniReq) throw new GenerationError(0, 'NO_HTTP', null, '运行环境无 fetch 也无 uni.request')

  return await new Promise<RawResponse>((resolve, reject) => {
    uniReq({
      url,
      method: init.method,
      header: init.headers,
      data: init.body,
      success: (r: any) => {
        const text = typeof r.data === 'string' ? r.data : JSON.stringify(r.data)
        resolve({ status: r.statusCode, ok: r.statusCode >= 200 && r.statusCode < 300, data: r.data, text })
      },
      fail: (e: any) => reject(new GenerationError(0, 'NETWORK', null, e.errMsg || '网络错误'))
    })
  })
}

/* ----------------------------- 工具 ----------------------------- */

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Aborted', 'AbortError'))
    const t = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(t)
      reject(new DOMException('Aborted', 'AbortError'))
    }, { once: true })
  })
}

function joinUrl(base: string, path: string): string {
  if (/^https?:\/\//i.test(path)) return path
  const b = base.replace(/\/+$/, '')
  const p = path.startsWith('/') ? path : '/' + path
  return b + p
}

function inferFormat(url: string, fallback: string): string {
  const m = /\.([a-z0-9]{2,5})(?:\?|#|$)/i.exec(url)
  return m ? m[1].toLowerCase() : fallback
}

function pickString(obj: any, paths: string[]): string | undefined {
  if (!obj) return undefined
  for (const p of paths) {
    let cur: any = obj
    for (const part of p.split('.')) {
      cur = cur?.[part]
      if (cur === undefined) break
    }
    if (typeof cur === 'string' && cur) return cur
  }
  return undefined
}

function pickImageUrl(resp: any): string | undefined {
  if (!resp) return undefined
  if (Array.isArray(resp.data) && resp.data.length) {
    const d = resp.data[0]
    if (typeof d?.url === 'string') return d.url
    if (typeof d?.b64_json === 'string') return `data:image/png;base64,${d.b64_json}`
  }
  return pickString(resp, ['url', 'output.url', 'data.url', 'output.results.0.url'])
}

function pickMediaUrl(resp: any, keys: string[]): string | undefined {
  if (!resp) return undefined
  for (const k of keys) {
    if (typeof resp[k] === 'string') return resp[k]
  }
  if (Array.isArray(resp.data) && resp.data.length) {
    for (const k of keys) {
      const v = resp.data[0]?.[k]
      if (typeof v === 'string') return v
    }
  }
  if (resp.output?.results?.[0]) {
    for (const k of keys) {
      const v = resp.output.results[0][k]
      if (typeof v === 'string') return v
    }
  }
  if (resp.output) {
    for (const k of keys) {
      if (typeof resp.output[k] === 'string') return resp.output[k]
    }
  }
  return undefined
}

function pickTaskId(resp: any): string | undefined {
  return resp?.task_id || resp?.id || resp?.output?.task_id || resp?.data?.task_id
}

function pickStatus(resp: any): string {
  const raw =
    resp?.status ||
    resp?.state ||
    resp?.task_status ||
    resp?.output?.task_status ||
    resp?.data?.status ||
    'pending'
  return String(raw).toLowerCase()
}

function isTerminalSuccess(s: string): boolean {
  return s === 'succeeded' || s === 'success' || s === 'completed' || s === 'finished'
}

function isTerminalFail(s: string): boolean {
  return s === 'failed' || s === 'error' || s === 'canceled' || s === 'cancelled'
}

/* ----------------------------- 服务 ----------------------------- */

interface RequestOpts {
  method: 'GET' | 'POST'
  body?: unknown
  timeoutMs?: number
  signal?: AbortSignal
}

class TuziServiceImpl {
  /* -------- 入口 -------- */

  async generate(params: GenerationParams): Promise<GenerationResult> {
    switch (params.type) {
      case 'image': return this.generateImage(params)
      case 'video': return this.generateVideo(params)
      case 'text':  return this.generateText(params)
      case 'audio': return this.generateAudio(params)
      default:
        throw new GenerationError(0, 'UNSUPPORTED_TYPE', null, `不支持的类型：${(params as any).type}`)
    }
  }

  /* -------- image -------- */

  async generateImage(params: GenerationParams): Promise<GenerationResult> {
    const { profile, model } = this.resolveTarget('image', params.modelRef)
    const size =
      normalizeSize(params.size)
      || normalizeSize(params.aspectRatio)
      || normalizeSize(model?.imageDefaults?.aspectRatio)
      || '1:1'

    const body: Record<string, unknown> = {
      prompt: params.prompt,
      model: model?.id ?? 'gpt-image-2-vip',
      size,
      n: 1,
      ...(params.extra || {})
    }

    const resp = await this.request(profile, TUZI_ENDPOINTS.image, {
      method: 'POST',
      body,
      timeoutMs: params.timeoutMs ?? 90_000,
      signal: params.signal
    })

    const url = pickImageUrl(resp)
    if (url) {
      return {
        type: 'image',
        url,
        format: inferFormat(url, 'png'),
        raw: resp
      }
    }

    const taskId = pickTaskId(resp)
    if (taskId) {
      const final = await this.pollTask(profile, TUZI_ENDPOINTS.image, taskId, params.signal)
      const u = pickImageUrl(final)
      if (!u) throw new GenerationError(0, 'NO_RESULT_URL', final, '图像任务完成但未返回 URL')
      return { type: 'image', url: u, format: inferFormat(u, 'png'), raw: final }
    }

    throw new GenerationError(0, 'EMPTY_RESPONSE', resp, '图像接口返回空响应')
  }

  /* -------- video -------- */

  async generateVideo(params: GenerationParams): Promise<GenerationResult> {
    const { profile, model } = this.resolveTarget('video', params.modelRef)
    const size =
      normalizeSize(params.size)
      || normalizeSize(params.aspectRatio)
      || normalizeSize(model?.videoDefaults?.size)
      || '16:9'

    const body: Record<string, unknown> = {
      prompt: params.prompt,
      model: model?.id ?? 'seedance-1.5-pro',
      duration: String(params.duration ?? Number(model?.videoDefaults?.duration ?? 5)),
      size,
      ...(params.extra || {})
    }

    // /v1/videos 是 host 级路径
    const resp = await this.request(profile, TUZI_ENDPOINTS.video, {
      method: 'POST',
      body,
      timeoutMs: params.timeoutMs ?? 120_000,
      signal: params.signal,
      absoluteV1: true
    })

    const sync = pickMediaUrl(resp, ['video_url', 'url', 'mp4_url'])
    if (sync) {
      return {
        type: 'video',
        url: sync,
        format: inferFormat(sync, 'mp4'),
        duration: params.duration,
        raw: resp
      }
    }

    const taskId = pickTaskId(resp)
    if (!taskId) throw new GenerationError(0, 'EMPTY_RESPONSE', resp, '视频接口未返回 task_id 或 url')

    const final = await this.pollTask(profile, TUZI_ENDPOINTS.video, taskId, params.signal, { absoluteV1: true })
    const url = pickMediaUrl(final, ['video_url', 'url', 'mp4_url'])
    if (!url) throw new GenerationError(0, 'NO_RESULT_URL', final, '视频任务完成但未返回 URL')

    return {
      type: 'video',
      url,
      format: inferFormat(url, 'mp4'),
      duration: params.duration,
      raw: final
    }
  }

  /* -------- text -------- */

  async generateText(params: GenerationParams): Promise<GenerationResult> {
    const { profile, model } = this.resolveTarget('text', params.modelRef)
    const messages: Array<{ role: string; content: string }> = []
    if (params.system) messages.push({ role: 'system', content: params.system })
    if (params.history?.length) messages.push(...params.history)
    if (params.prompt) messages.push({ role: 'user', content: params.prompt })

    const body: Record<string, unknown> = {
      model: model?.id ?? 'gpt-5.5',
      messages,
      temperature: params.temperature ?? 0.7,
      stream: false,
      ...(params.extra || {})
    }

    const resp = await this.request(profile, TUZI_ENDPOINTS.text, {
      method: 'POST',
      body,
      timeoutMs: params.timeoutMs ?? 90_000,
      signal: params.signal
    })

    const text =
      pickString(resp, ['choices.0.message.content', 'content', 'output.text', 'data.content'])
      || ''
    if (!text) throw new GenerationError(0, 'EMPTY_RESPONSE', resp, '文本接口返回空内容')
    return { type: 'text', text, raw: resp }
  }

  /* -------- audio -------- */

  async generateAudio(params: GenerationParams): Promise<GenerationResult> {
    const { profile, model } = this.resolveTarget('audio', params.modelRef)
    const body: Record<string, unknown> = {
      prompt: params.prompt,
      model: model?.id ?? 'suno_music',
      duration: params.duration ?? 60,
      ...(params.extra || {})
    }

    const resp = await this.request(profile, TUZI_ENDPOINTS.audio, {
      method: 'POST',
      body,
      timeoutMs: params.timeoutMs ?? 120_000,
      signal: params.signal
    })

    const sync = pickMediaUrl(resp, ['url', 'audio_url', 'mp3_url'])
    if (sync) {
      return { type: 'audio', url: sync, format: inferFormat(sync, 'mp3'), duration: params.duration, raw: resp }
    }

    const taskId = pickTaskId(resp)
    if (!taskId) throw new GenerationError(0, 'EMPTY_RESPONSE', resp, '音频接口未返回 task_id 或 url')

    const final = await this.pollTask(profile, TUZI_ENDPOINTS.audio, taskId, params.signal)
    const url = pickMediaUrl(final, ['url', 'audio_url', 'mp3_url'])
    if (!url) throw new GenerationError(0, 'NO_RESULT_URL', final, '音频任务完成但未返回 URL')

    return { type: 'audio', url, format: inferFormat(url, 'mp3'), duration: params.duration, raw: final }
  }

  /* -------- 模型列表 / 连通性 -------- */

  /** 调 GET /models —— Tuzi 兼容 OpenAI 风格 */
  async listModels(profileId?: string): Promise<string[]> {
    const profile = profileId
      ? SettingsManager.getProfile(profileId) ?? SettingsManager.getActiveProfile()
      : SettingsManager.getActiveProfile()
    if (!profile?.apiKey) throw new GenerationError(0, 'NO_API_KEY', null, '请先配置 API Key')

    const resp = await this.request(profile, TUZI_ENDPOINTS.models, {
      method: 'GET',
      timeoutMs: 15_000
    })
    const list: any[] = Array.isArray(resp) ? resp : (resp?.data || resp?.models || [])
    return list
      .map((m) => (typeof m === 'string' ? m : m?.id))
      .filter((id): id is string => typeof id === 'string' && !!id)
  }

  /**
   * 轻量连通性测试 —— 只发 GET /models，不消耗生成额度
   * @returns ok=true / 错误信息
   */
  async testConnection(profileId?: string): Promise<{ ok: true; modelCount: number } | { ok: false; status: number; code: string; message: string }> {
    try {
      const ids = await this.listModels(profileId)
      return { ok: true, modelCount: ids.length }
    } catch (e: any) {
      if (e instanceof GenerationError) {
        return { ok: false, status: e.status, code: e.code, message: e.message }
      }
      return { ok: false, status: 0, code: 'UNKNOWN', message: e?.message || '未知错误' }
    }
  }

  /* -------- 内部：解析目标 profile + model -------- */

  private resolveTarget(type: ModelType, ref?: ModelRef) {
    const targetRef = ref || SettingsManager.getDefaults()[type]
    const profile = SettingsManager.getProfile(targetRef.profileId) ?? SettingsManager.getActiveProfile()

    if (!profile?.apiKey) {
      throw new GenerationError(0, 'NO_API_KEY', null, '请先在「设置」配置 API Key')
    }

    const model = ModelRegistry.get(targetRef)
    return { profile, model, ref: targetRef }
  }

  /* -------- 内部：HTTP -------- */

  private buildHeaders(profile: ProviderProfile): Record<string, string> {
    const h: Record<string, string> = {
      'Content-Type': 'application/json',
      Accept: 'application/json'
    }
    if (profile.authType === 'header') h['X-API-Key'] = profile.apiKey
    else h['Authorization'] = `Bearer ${profile.apiKey}`
    return h
  }

  private async request(
    profile: ProviderProfile,
    path: string,
    opts: RequestOpts & { absoluteV1?: boolean }
  ): Promise<any> {
    /**
     * Tuzi 视频接口路径是 `/v1/videos`，profile.baseUrl 通常已经是 `https://api.tu-zi.com/v1`
     * 如果直接 join 会变 `/v1/v1/videos`。所以视频请求时把 base 砍掉末尾的 `/v1`
     */
    const base = opts.absoluteV1 ? profile.baseUrl.replace(/\/v1\/?$/, '') : profile.baseUrl
    const url = joinUrl(base, path)
    const ctrl = new AbortController()
    const timer = setTimeout(() => ctrl.abort(), opts.timeoutMs ?? 60_000)
    const onAbort = () => ctrl.abort()
    opts.signal?.addEventListener('abort', onAbort, { once: true })

    try {
      const resp = await doFetch(url, {
        method: opts.method,
        headers: this.buildHeaders(profile),
        body: opts.body == null ? undefined : JSON.stringify(opts.body),
        signal: ctrl.signal
      })

      if (!resp.ok) {
        const code = pickString(resp.data, ['error.code', 'code']) || `HTTP_${resp.status}`
        const msg  = pickString(resp.data, ['error.message', 'message']) || `HTTP ${resp.status}`
        throw new GenerationError(resp.status, code, resp.data, msg)
      }
      return resp.data
    } finally {
      clearTimeout(timer)
      opts.signal?.removeEventListener('abort', onAbort)
    }
  }

  private async pollTask(
    profile: ProviderProfile,
    submitPath: string,
    taskId: string,
    signal?: AbortSignal,
    opts: { absoluteV1?: boolean } = {}
  ): Promise<any> {
    const deadline = Date.now() + 8 * 60_000
    const interval = 2500

    while (Date.now() < deadline) {
      if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')

      const r = await this.request(profile, `${submitPath}/${encodeURIComponent(taskId)}`, {
        method: 'GET',
        timeoutMs: 30_000,
        signal,
        absoluteV1: opts.absoluteV1
      })
      const status = pickStatus(r)
      if (isTerminalSuccess(status)) return r
      if (isTerminalFail(status)) {
        const msg = pickString(r, ['message', 'error.message', 'error']) || `任务 ${status}`
        throw new GenerationError(0, 'TASK_' + status.toUpperCase(), r, msg)
      }
      await sleep(interval, signal)
    }
    throw new GenerationError(408, 'POLL_TIMEOUT', null, '异步任务轮询超时')
  }
}

export const TuziService = new TuziServiceImpl()
