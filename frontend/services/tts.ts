export interface TTSConfig {
  enabled: boolean
  rate: number
  pitch: number
  volume: number
  voice: string
}

export type TTSPriority = 'high' | 'normal' | 'low'

export interface TTSQueueItem {
  id: string
  text: string
  priority: TTSPriority
  context: string
  timestamp: number
}

interface H5BlockedPlayback {
  url: string
  text: string
  settle: (ok: boolean) => void
  timer: ReturnType<typeof setTimeout>
}

const MAX_QUEUE_SIZE = 12
const MAX_TTS_TEXT_LENGTH = 900
const TTS_START_TIMEOUT_MS = 3000
const TTS_MAX_PLAY_MS = 90000
const H5_BLOCKED_RETRY_MS = 30000
const WEB_SPEECH_MAX_LEN = 60  // Web Speech 适合短文
const PRIORITY_WEIGHT: Record<TTSPriority, number> = { high: 0, normal: 1, low: 2 }

// 常用播报短语缓存（Web Speech 瞬间播放）
const PHRASE_CACHE = new Set([
  '图片已生成完成', '视频已生成完成', 'PPT已生成完成', '音频已生成完成',
  'AI分析已完成', 'AI分析完成', '内容生成完成', '图像已生成',
  '已保存', '已复制',
])

const DEFAULT_CONFIG: TTSConfig = {
  enabled: true,
  rate: 0.8,
  pitch: 1,
  volume: 1,
  voice: 'gentle'
}

class TTSService {
  private config: TTSConfig = { ...DEFAULT_CONFIG }
  private queue: TTSQueueItem[] = []
  private isPlaying = false
  private currentItem: TTSQueueItem | null = null
  private innerAudioContext: UniApp.InnerAudioContext | null = null
  private h5Audio: HTMLAudioElement | null = null
  private h5GestureBound = false
  private h5Unlocked = false
  private h5BlockedPlayback: H5BlockedPlayback | null = null
  private lastBlockedToastAt = 0
  private initDone = false

  get isEnabled(): boolean {
    return this.config.enabled
  }

  setEnabled(enabled: boolean): void {
    this.config.enabled = enabled
    uni.setStorageSync('em_tts_enabled', enabled)
    if (!enabled) {
      this.stop()
    }
  }

  getConfig(): TTSConfig {
    return { ...this.config }
  }

  setConfig(config: Partial<TTSConfig>): void {
    this.config = { ...this.config, ...config }
    uni.setStorageSync('em_tts_config', this.config)
  }

  init(): void {
    if (this.initDone) return
    this.initDone = true

    const savedConfig = uni.getStorageSync('em_tts_config')
    if (savedConfig) {
      this.config = { ...this.config, ...savedConfig }
    }

    const savedEnabled = uni.getStorageSync('em_tts_enabled')
    if (savedEnabled !== null && savedEnabled !== undefined && savedEnabled !== '') {
      this.config.enabled = savedEnabled !== false && savedEnabled !== 'false'
    }

    this.installH5GestureUnlock()
  }

  speak(text: string, context: string = 'general', priority: TTSPriority = 'normal'): void {
    this.init()
    if (!this.config.enabled) return
    const cleanText = this.prepareText(text)
    if (!cleanText) return

    const item: TTSQueueItem = {
      id: `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      text: cleanText,
      priority,
      context,
      timestamp: Date.now()
    }

    this.enqueue(item)
    this.processQueue()
  }

  private enqueue(item: TTSQueueItem): void {
    this.queue.push(item)
    this.queue.sort((a, b) => {
      const priorityDiff = PRIORITY_WEIGHT[a.priority] - PRIORITY_WEIGHT[b.priority]
      return priorityDiff || a.timestamp - b.timestamp
    })
    if (this.queue.length > MAX_QUEUE_SIZE) {
      this.queue = this.queue.slice(0, MAX_QUEUE_SIZE)
    }
  }

  private async processQueue(): Promise<void> {
    if (this.isPlaying || this.queue.length === 0) return
    if (!this.config.enabled) {
      this.queue = []
      return
    }

    const nextItem = this.queue.shift()
    if (!nextItem) {
      this.isPlaying = false
      return
    }

    this.isPlaying = true
    this.currentItem = nextItem

    try {
      await this.playText(this.currentItem.text, this.currentItem.context)
    } catch (error) {
      console.warn('[TTS] Playback error:', error)
    }

    this.currentItem = null
    this.isPlaying = false
    // 立即处理下一个，不延迟
    this.processQueue()
  }

  private async playText(text: string, context: string): Promise<void> {
    // 短文本优先用 Web Speech API（本地合成，瞬间播放）
    const isShort = text.length <= WEB_SPEECH_MAX_LEN || PHRASE_CACHE.has(text)
    if (isShort && this.canWebSpeech()) {
      return new Promise<void>((resolve) => this.playWebSpeech(text, resolve, true))
    }

    if (this.isH5Runtime()) {
      const ok = await this.playH5TTS(text, context)
      if (ok) return
      return new Promise<void>((resolve) => this.playWebSpeech(text, resolve, false))
    }

    return new Promise<void>((resolve) => {
      this.playNativeTTS(text, context, resolve)
    })
  }

  private canWebSpeech(): boolean {
    return typeof window !== 'undefined' && 'speechSynthesis' in window
  }

  private async playH5TTS(text: string, context: string): Promise<boolean> {
    const audioUrl = await this.requestTTSAudio(text, context)
    if (!audioUrl) return false
    return this.playH5AudioUrl(audioUrl, text, true)
  }

  private playWebSpeech(text: string, resolve: () => void, allowNativeFallback = true): void {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      resolve()
      return
    }

    let settled = false
    let started = false
    const finish = () => {
      if (settled) return
      settled = true
      clearTimeout(startTimer)
      clearTimeout(maxTimer)
      resolve()
    }
    const fallback = () => {
      if (settled) return
      speechSynthesis.cancel()
      if (allowNativeFallback) {
        this.playNativeTTS(text, 'web-speech-fallback', finish)
      } else {
        finish()
      }
    }

    speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'zh-CN'
    utterance.rate = this.config.rate
    utterance.pitch = this.config.pitch
    utterance.volume = this.config.volume

    utterance.onstart = () => { started = true }
    utterance.onend = finish
    utterance.onerror = (event) => {
      console.warn('[TTS] Web Speech error, falling back to native:', event.error)
      fallback()
    }

    const startTimer = setTimeout(() => {
      if (!started) fallback()
    }, TTS_START_TIMEOUT_MS)
    const maxTimer = setTimeout(fallback, TTS_MAX_PLAY_MS)

    speechSynthesis.speak(utterance)
  }

  private async playH5AudioUrl(url: string, text: string, allowBlockedRetry: boolean): Promise<boolean> {
    const audio = this.ensureH5Audio()
    if (!audio) return false

    return new Promise<boolean>((resolve) => {
      let settled = false
      let started = false
      let startTimer: ReturnType<typeof setTimeout> | null = null
      let maxTimer: ReturnType<typeof setTimeout> | null = null

      const cleanup = () => {
        if (startTimer) clearTimeout(startTimer)
        if (maxTimer) clearTimeout(maxTimer)
        audio.removeEventListener('playing', onPlaying)
        audio.removeEventListener('ended', onEnded)
        audio.removeEventListener('error', onError)
      }
      const finish = (ok: boolean) => {
        if (settled) return
        settled = true
        cleanup()
        resolve(ok)
      }
      const onPlaying = () => {
        started = true
        if (startTimer) clearTimeout(startTimer)
      }
      const onEnded = () => finish(true)
      const onError = () => {
        console.warn('[TTS] H5 audio error:', audio.error)
        finish(false)
      }

      audio.pause()
      audio.removeAttribute('src')
      audio.load()
      audio.src = url
      audio.volume = this.config.volume
      audio.muted = false
      audio.preload = 'auto'

      audio.addEventListener('playing', onPlaying)
      audio.addEventListener('ended', onEnded)
      audio.addEventListener('error', onError)

      startTimer = setTimeout(() => {
        if (!started) {
          console.warn('[TTS] H5 audio start timeout')
          finish(false)
        }
      }, TTS_START_TIMEOUT_MS)
      maxTimer = setTimeout(() => finish(false), TTS_MAX_PLAY_MS)

      const playResult = audio.play()
      if (playResult && typeof playResult.catch === 'function') {
        playResult.catch((error) => {
          const blocked = error?.name === 'NotAllowedError'
          console.warn('[TTS] H5 audio play rejected:', error)
          if (blocked && allowBlockedRetry) {
            cleanup()
            this.waitForH5GestureReplay(url, text).then(resolve)
            return
          }
          finish(false)
        })
      }
    })
  }

  private waitForH5GestureReplay(url: string, text: string): Promise<boolean> {
    this.clearBlockedH5Playback(false)
    this.notifyH5PlaybackBlocked()

    return new Promise<boolean>((resolve) => {
      const timer = setTimeout(() => {
        if (this.h5BlockedPlayback?.url === url) {
          this.clearBlockedH5Playback(false)
        }
      }, H5_BLOCKED_RETRY_MS)
      this.h5BlockedPlayback = { url, text, settle: resolve, timer }
    })
  }

  private resumeBlockedH5Playback(): void {
    const pending = this.h5BlockedPlayback
    if (!pending) return
    this.h5BlockedPlayback = null
    clearTimeout(pending.timer)

    this.playH5AudioUrl(pending.url, pending.text, false)
      .then(pending.settle)
      .catch(() => pending.settle(false))
  }

  private clearBlockedH5Playback(ok: boolean): void {
    if (!this.h5BlockedPlayback) return
    const pending = this.h5BlockedPlayback
    this.h5BlockedPlayback = null
    clearTimeout(pending.timer)
    pending.settle(ok)
  }

  private notifyH5PlaybackBlocked(): void {
    const now = Date.now()
    if (now - this.lastBlockedToastAt < 2500) return
    this.lastBlockedToastAt = now
    uni.showToast({
      icon: 'none',
      title: '浏览器拦截了语音，请点击页面继续播报',
      duration: 3000
    })
  }

  private ensureH5Audio(): HTMLAudioElement | null {
    if (!this.isH5Runtime()) return null
    if (!this.h5Audio) {
      this.h5Audio = new Audio()
      this.h5Audio.preload = 'auto'
    }
    return this.h5Audio
  }

  private installH5GestureUnlock(): void {
    if (!this.isH5Runtime() || this.h5GestureBound) return
    this.h5GestureBound = true

    const onUserGesture = () => {
      if (!this.h5BlockedPlayback) {
        this.unlockH5Audio()
      }
      this.resumeBlockedH5Playback()
    }

    window.addEventListener('pointerdown', onUserGesture, { passive: true })
    window.addEventListener('touchstart', onUserGesture, { passive: true })
    window.addEventListener('click', onUserGesture, { passive: true })
    window.addEventListener('keydown', onUserGesture)
  }

  private unlockH5Audio(): void {
    if (this.h5Unlocked) return
    const audio = this.ensureH5Audio()
    if (!audio || !audio.paused) return

    this.h5Unlocked = true
    audio.muted = true
    audio.src = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAESsAACJWAAACABAAZGF0YQAAAAA='
    const playResult = audio.play()
    if (playResult && typeof playResult.then === 'function') {
      playResult
        .then(() => {
          audio.pause()
          audio.currentTime = 0
          audio.muted = false
        })
        .catch(() => {
          this.h5Unlocked = false
          audio.muted = false
        })
    } else {
      audio.muted = false
    }
  }

  private isH5Runtime(): boolean {
    // #ifdef H5
    return typeof window !== 'undefined' && typeof document !== 'undefined'
    // #endif

    // #ifndef H5
    return false
    // #endif
  }

  private playNativeTTS(text: string, context: string, resolve: () => void): void {
    let settled = false
    let started = false
    let startTimer: ReturnType<typeof setTimeout> | null = null
    let maxTimer: ReturnType<typeof setTimeout> | null = null

    const cleanup = (ctx?: UniApp.InnerAudioContext | null) => {
      if (startTimer) clearTimeout(startTimer)
      if (maxTimer) clearTimeout(maxTimer)
      if (ctx) {
        try {
          ctx.stop()
          ctx.destroy()
        } catch (e) {
          console.warn('[TTS] Error cleaning audio context:', e)
        }
      }
      if (this.innerAudioContext === ctx) this.innerAudioContext = null
    }
    const finish = (ctx?: UniApp.InnerAudioContext | null) => {
      if (settled) return
      settled = true
      cleanup(ctx)
      resolve()
    }

    if (this.innerAudioContext) {
      try {
        this.innerAudioContext.stop()
        this.innerAudioContext.destroy()
      } catch (e) {
        console.warn('[TTS] Error destroying audio context:', e)
      }
    }

    const innerAudioContext = uni.createInnerAudioContext()
    this.innerAudioContext = innerAudioContext

    innerAudioContext.onEnded(() => {
      finish(innerAudioContext)
    })

    innerAudioContext.onError((error) => {
      console.warn('[TTS] Native TTS error:', error)
      finish(innerAudioContext)
    })
    innerAudioContext.onPlay(() => {
      started = true
      if (startTimer) clearTimeout(startTimer)
    })

    this.requestTTSAudio(text, context)
      .then(audioUrl => {
        if (audioUrl) {
          innerAudioContext.src = audioUrl
          startTimer = setTimeout(() => {
            if (!started) {
              console.warn('[TTS] Native audio start timeout')
              finish(innerAudioContext)
            }
          }, TTS_START_TIMEOUT_MS)
          maxTimer = setTimeout(() => finish(innerAudioContext), TTS_MAX_PLAY_MS)
          innerAudioContext.play()
        } else {
          console.warn('[TTS] No audio URL returned')
          this.fallbackToSystemTTS(text, () => finish(innerAudioContext))
        }
      })
      .catch((error) => {
        console.warn('[TTS] Failed to get TTS audio:', error)
        this.fallbackToSystemTTS(text, () => finish(innerAudioContext))
      })
  }

  private fallbackToSystemTTS(text: string, resolve: () => void): void {
    if (text) {
      uni.showToast({ title: '语音播报中...', icon: 'none', duration: 2000 })
    }
    setTimeout(resolve, 1500)
  }

  private async requestTTSAudio(text: string, context: string): Promise<string | null> {
    return new Promise((resolve) => {
      const apiKey = uni.getStorageSync('em_api_key')
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      if (apiKey) headers['X-API-Key'] = apiKey

      uni.request({
        url: this.resolveApiBase() + '/tts',
        method: 'POST',
        data: { text, voice: this.config.voice, rate: this.config.rate, pitch: this.config.pitch, context },
        header: headers,
        timeout: 15000,
        success: (res: any) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            const d = res.data?.data
            // 优先使用 base64（新格式，零文件 I/O）
            if (d?.audio_base64) {
              const blob = this.base64ToBlob(d.audio_base64, d.mime_type || 'audio/mpeg')
              resolve(URL.createObjectURL(blob))
            } else if (d?.url) {
              // 兼容旧格式（文件 URL）
              resolve(this.resolveAudioUrl(d.url))
            } else {
              resolve(null)
            }
          } else { resolve(null) }
        },
        fail: () => resolve(null)
      })
    })
  }

  private base64ToBlob(base64: string, mimeType: string): Blob {
    const byteChars = atob(base64)
    const byteNums = new Array(byteChars.length)
    for (let i = 0; i < byteChars.length; i++) {
      byteNums[i] = byteChars.charCodeAt(i)
    }
    return new Blob([new Uint8Array(byteNums)], { type: mimeType })
  }

  private resolveApiBase(): string {
    // #ifdef H5
    return '/api'
    // #endif

    // #ifndef H5
    const userBase = uni.getStorageSync('em_api_base')
    return userBase ? String(userBase).replace(/\/+$/, '') : 'http://localhost:8000/api'
    // #endif
  }

  private resolveAudioUrl(url: string): string {
    if (!url || /^(https?:)?\/\//.test(url) || url.startsWith('blob:')) return url
    // #ifdef H5
    return url
    // #endif

    // #ifndef H5
    const apiBase = this.resolveApiBase().replace(/\/api\/?$/, '')
    return `${apiBase}${url.startsWith('/') ? url : `/${url}`}`
    // #endif
  }

  private prepareText(text: string): string {
    if (!text) return ''
    const normalized = text
      .replace(/```[\s\S]*?```/g, '')
      .replace(/`([^`]+)`/g, '$1')
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/[#>*_~\[\]()`]/g, '')
      .replace(/https?:\/\/\S+/g, '链接')
      .replace(/\s+/g, ' ')
      .trim()
    if (!normalized) return ''
    return normalized.length > MAX_TTS_TEXT_LENGTH
      ? `${normalized.slice(0, MAX_TTS_TEXT_LENGTH)}。后续内容请在页面查看。`
      : normalized
  }

  stop(): void {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      speechSynthesis.cancel()
    }

    if (this.innerAudioContext) {
      try {
        this.innerAudioContext.stop()
        this.innerAudioContext.destroy()
      } catch (e) {
        console.warn('[TTS] Error stopping audio:', e)
      }
      this.innerAudioContext = null
    }

    this.queue = []
    this.isPlaying = false
    this.currentItem = null
  }

  pause(): void {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      speechSynthesis.pause()
    }
  }

  resume(): void {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      speechSynthesis.resume()
    }
  }

  getQueueLength(): number {
    return this.queue.length
  }

  getCurrentContext(): string | null {
    return this.currentItem?.context || null
  }

  speakScene(sceneText: string): void {
    this.speak(sceneText, 'scene', 'high')
  }

  speakPlan(planText: string): void {
    this.speak(planText, 'plan', 'high')
  }

  speakAnalysis(analysisText: string): void {
    this.speak(analysisText, 'analysis', 'normal')
  }

  speakImageComplete(): void {
    this.speak('图片已生成完成', 'image', 'normal')
  }

  speakVideoComplete(): void {
    this.speak('视频已生成完成', 'video', 'normal')
  }

  speakPPTComplete(): void {
    this.speak('PPT已生成完成', 'ppt', 'normal')
  }

  speakAudioComplete(): void {
    this.speak('音频已生成完成', 'audio', 'normal')
  }

  speakDiscovery(discoveryText: string): void {
    this.speak(discoveryText, 'discovery', 'high')
  }

  speakNotification(message: string): void {
    this.speak(message, 'notification', 'normal')
  }

  speakContent(title: string, body: string): void {
    const text = title ? `内容生成完成。${title}。${body}` : `内容生成完成。${body}`
    this.speak(text, 'content', 'normal')
  }

  speakChatReply(reply: string): void {
    this.speak(reply, 'chat', 'normal')
  }
}

export const ttsService = new TTSService()

export function useTTS() {
  return ttsService
}
