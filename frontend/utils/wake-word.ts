/**
 * Wake Word Detector — 文本级唤醒词检测
 *
 * 基于转写文本检测唤醒词，触发指令模式。
 * 导出 WakeWordDetector 类，支持自定义唤醒词列表和模糊匹配。
 */

export interface WakeWordConfig {
  /** 唤醒词列表（最多匹配优先级） */
  words?: string[]
  /** 唤醒后等待指令的超时时间(ms)，超过后回到待机 */
  commandTimeoutMs?: number
  /** 最小转写文本字符数才触发检测（过滤噪音碎片） */
  minTextLength?: number
  /** 唤醒后最多收集多少个片段后强制触发意图分析 */
  maxCommandSegments?: number
}

export interface WakeWordState {
  awakened: boolean
  commandBuffer: string[]
  commandStartTime: number
}

export type WakeWordCallback = (commandText: string) => void

export class WakeWordDetector {
  private words: string[]
  private commandTimeoutMs: number
  private minTextLength: number
  private maxCommandSegments: number
  private state: WakeWordState
  private timer: ReturnType<typeof setTimeout> | null = null
  private onCommand: WakeWordCallback | null = null
  private onWake: (() => void) | null = null
  private onTimeout: (() => void) | null = null

  constructor(config: WakeWordConfig = {}) {
    this.words = config.words || ['小狐']
    this.commandTimeoutMs = config.commandTimeoutMs || 5000
    this.minTextLength = config.minTextLength || 2
    this.maxCommandSegments = config.maxCommandSegments || 6
    this.state = { awakened: false, commandBuffer: [], commandStartTime: 0 }
  }

  get awakened() { return this.state.awakened }

  /** 注册回调 */
  onWakeWord(cb: () => void) { this.onWake = cb }
  onCommandReady(cb: WakeWordCallback) { this.onCommand = cb }
  onCommandTimeout(cb: () => void) { this.onTimeout = cb }

  /**
   * 喂入一段转写文本。
   * @returns 如果刚被唤醒返回 true
   */
  feed(text: string): boolean {
    const t = (text || '').trim()
    if (!t || t.length < this.minTextLength) return false

    // 已唤醒：收集指令片段
    if (this.state.awakened) {
      this.state.commandBuffer.push(t)
      this.resetCommandTimer()

      // 达到最大片段数 → 强制触发
      if (this.state.commandBuffer.length >= this.maxCommandSegments) {
        this.flushCommand()
      }
      return false
    }

    // 未唤醒：检测唤醒词
    const lower = t.toLowerCase()
    for (const w of this.words) {
      if (lower.includes(w.toLowerCase())) {
        this.activate()
        // 唤醒词之后的文本作为指令第一部分
        const idx = lower.indexOf(w.toLowerCase())
        const afterWake = t.slice(idx + w.length).trim()
        if (afterWake) {
          this.state.commandBuffer.push(afterWake)
          this.resetCommandTimer()
        }
        return true
      }
    }

    return false
  }

  /** 手动激活唤醒状态 */
  activate() {
    if (this.state.awakened) return
    this.state.awakened = true
    this.state.commandBuffer = []
    this.state.commandStartTime = Date.now()
    this.resetCommandTimer()
    this.onWake?.()
  }

  /** 手动触发指令提交 */
  flushCommand() {
    if (this.timer) { clearTimeout(this.timer); this.timer = null }
    const text = this.state.commandBuffer.join(' ').trim()
    this.reset()
    if (text) {
      this.onCommand?.(text)
    } else {
      this.onTimeout?.()
    }
  }

  /** 重置到待机状态 */
  reset() {
    if (this.timer) { clearTimeout(this.timer); this.timer = null }
    this.state.awakened = false
    this.state.commandBuffer = []
    this.state.commandStartTime = 0
  }

  /** 销毁 */
  destroy() {
    this.reset()
    this.onWake = null
    this.onCommand = null
    this.onTimeout = null
  }

  private resetCommandTimer() {
    if (this.timer) clearTimeout(this.timer)
    this.timer = setTimeout(() => {
      this.flushCommand()
    }, this.commandTimeoutMs)
  }
}