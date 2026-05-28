/** 录音控制器 —— Android 移动端深度优化 + H5 浏览器回退。
 *
 * - APP: 基于 uni.getRecorderManager() 自动按段切片
 * - H5:  基于 Navigator.mediaDevices + MediaRecorder
 * - Android 权限自动申请
 * - H5 端预检（HTTPS/localhost/权限/设备）
 * - 音量模拟/检测
 */

import { H5FileRecorder } from './h5-recorder'
/* ── H5 端预检 ── */
export interface MicPrecheckResult {
  ok: boolean
  reason?: 'insecure-context' | 'no-mediadevices' | 'permission-denied' | 'no-device' | 'unknown'
  message?: string
}

export async function precheckMic(): Promise<MicPrecheckResult> {
  // #ifdef APP-PLUS
  // Android 权限：直接请求，让系统弹框
  try {
    const granted = await checkAndroidAudioPermission()
    if (!granted) {
      return {
        ok: false,
        reason: 'permission-denied',
        message: '需要麦克风权限才能录音。请授权后再试。',
      }
    }
  } catch {
    // 权限检查失败不阻塞，真机录制时会有系统弹窗
  }
  return { ok: true }
  // #endif

  // #ifdef H5
  if (typeof window !== 'undefined') {
    const isSecure =
      window.isSecureContext ||
      ['localhost', '127.0.0.1'].includes(location.hostname)
    if (!isSecure) {
      return {
        ok: false,
        reason: 'insecure-context',
        message: '浏览器只在 HTTPS 或 localhost 下才允许录音。\n\n解决：用 http://localhost:5173 访问，或部署到 HTTPS。',
      }
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      return { ok: false, reason: 'no-mediadevices', message: '浏览器不支持录音（建议 Chrome/Edge/Safari）' }
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach((t) => t.stop())
      return { ok: true }
    } catch (e: any) {
      const name = e?.name || ''
      if (name === 'NotAllowedError' || name === 'SecurityError') {
        return { ok: false, reason: 'permission-denied', message: '麦克风权限被拒绝，请在浏览器设置中开启后刷新。' }
      }
      if (name === 'NotFoundError') {
        return { ok: false, reason: 'no-device', message: '未检测到麦克风设备' }
      }
      return { ok: false, reason: 'unknown', message: e?.message || '麦克风初始化失败' }
    }
  }
  // #endif
  return { ok: true }
}

/* ── Android 录音权限 ── */
async function checkAndroidAudioPermission(): Promise<boolean> {
  // #ifdef APP-PLUS
  return new Promise((resolve) => {
    plus.android.requestPermissions(
      ['android.permission.RECORD_AUDIO'],
      (result: any) => {
        const granted = result?.granted?.length > 0
        resolve(granted)
      },
      () => resolve(false),
    )
  })
  // #endif
  return true
}

/* ── 录音配置 ── */
export interface RecorderOptions {
  segmentMs?: number
  format?: 'aac' | 'mp3' | 'wav' | 'pcm'
  sampleRate?: 8000 | 16000 | 44100
  numberOfChannels?: 1 | 2
  encodeBitRate?: number
  onLevel?: (level: number) => void
  onSegment?: (filePath: string) => void
  onStop?: (filePath: string) => void
  onError?: (msg: string) => void
}

export class Recorder {
  private _nativeRec: any = null
  private _h5Rec: H5FileRecorder | null = null
  private opts: RecorderOptions
  private timer: any = null
  private running = false
  private levelTimer: any = null
  private _isH5 = false

  // 动态回调：done() 会运行时覆盖
  onStop?: (filePath: string) => void
  onError?: (msg: string) => void

  constructor(opts: RecorderOptions = {}) {
    this.opts = { ...opts }
    this.onStop = opts.onStop
    this.onError = opts.onError

    // #ifdef APP-PLUS
    this._isH5 = false
    // #endif
    // #ifdef H5
    this._isH5 = true
    // #endif

    if (this._isH5) {
      this._h5Rec = new H5FileRecorder({
        segmentMs: this.opts.segmentMs,
        sampleRate: this.opts.sampleRate || 16000,
        onLevel: (lv) => this.opts.onLevel?.(lv),
        onSegment: (blobUrl) => this.opts.onSegment?.(blobUrl),
        onStop: (blobUrl) => this.onStop?.(blobUrl),
        onError: (msg) => this.onError?.(msg),
      })
    } else {
      const segMs = this.opts.segmentMs || 5000
      this._nativeRec = uni.getRecorderManager()

      this._nativeRec.onStop((res: any) => {
        if (this.timer) { clearTimeout(this.timer); this.timer = null }
        this.opts.onSegment?.(res.tempFilePath)
        if (this.running) {
          this.startNativeSegment()
        } else {
          this.stopLevelMock()
          this.onStop?.(res.tempFilePath)
        }
      })

      this._nativeRec.onError((e: any) => {
        console.error('[Recorder] 录音错误:', e.errMsg)
        this.onError?.(e.errMsg || '录音错误')
      })
    }
  }

  /* ── 开始录音 ── */
  start() {
    this.running = true
    if (this._isH5) {
      this._h5Rec?.start()
    } else {
      this.startNativeSegment()
      this.startLevelMock()
    }
  }

  /* ── 停止录音 ── */
  stop() {
    this.running = false
    if (this._isH5) {
      this._h5Rec?.stop()
    } else {
      if (this.timer) { clearTimeout(this.timer); this.timer = null }
      this.stopLevelMock()
      try { this._nativeRec.stop() } catch { /* 已停止则忽略 */ }
    }
  }

  /* ── 内部分段（仅 Native）── */
  private startNativeSegment() {
    try {
      this._nativeRec.start({
        duration: this.opts.segmentMs || 5000,
        format: this.opts.format || 'wav',
        sampleRate: this.opts.sampleRate || 16000,
        numberOfChannels: this.opts.numberOfChannels || 1,
        encodeBitRate: this.opts.encodeBitRate || 48000,
      })
      const segMs = (this.opts.segmentMs || 5000) + 200  // 加 200ms 缓冲
      this.timer = setTimeout(() => {
        try { this._nativeRec.stop() } catch (_) {}
      }, segMs)
    } catch (e: any) {
      console.error('[Recorder] 开始失败:', e)
      this.opts.onError?.(e?.message || '启动录音失败')
    }
  }

  /* ── 音量模拟（兼容无回调平台）── */
  private startLevelMock() {
    let phase = 0
    this.levelTimer = setInterval(() => {
      phase += 0.18
      const lvl = 0.45 + 0.35 * Math.abs(Math.sin(phase)) + (Math.random() - 0.5) * 0.15
      this.opts.onLevel?.(Math.max(0.05, Math.min(1, lvl)))
    }, 90)
  }

  private stopLevelMock() {
    if (this.levelTimer) {
      clearInterval(this.levelTimer)
      this.levelTimer = null
    }
  }
}