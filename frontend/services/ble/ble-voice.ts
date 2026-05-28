/**
 * BLE Voice Service — 分段录音 + 实时转写 + 唤醒词 + 意图流水线
 *
 * 架构说明：
 * - BLE SDK 不支持实时音频流，仅支持 startRecording → stopRecording → 返回 WAV 文件。
 * - 本服务通过「分段录音」模拟实时流：录音 N 秒 → 停止 → 获取音频 → 转写 → 重新开始录音。
 * - 转写后的文本流喂入 WakeWordDetector 进行唤醒词检测。
 * - 唤醒后收集指令文本，触发 autoPipeline。
 *
 * 使用方式：
 *   1. 页面 mount 时调用 startSession()
 *   2. 页面 unmount 时调用 stopSession()
 *   3. 通过回调订阅：onTranscription, onWake, onCommand, onDone
 */

import { bleManager, type BleScene } from './index'
import * as api from '@/services/api'
import { WakeWordDetector, type WakeWordConfig } from '@/utils/wake-word'
import { useProjectStore } from '@/stores/project'

export interface BleVoiceConfig {
  /** 分段录音时长(ms)，默认 4000 */
  segmentDurationMs?: number
  /** BLE 录音场景 */
  scene?: BleScene
  /** 唤醒词配置 */
  wakeWord?: WakeWordConfig
}

export interface BleVoiceCallbacks {
  onTranscription?: (text: string, fullText: string) => void
  onWake?: () => void
  onCommand?: (text: string) => void
  onSessionStart?: () => void
  onSessionStop?: () => void
  onError?: (msg: string) => void
  onDone?: (result: {
    intents: string[]
    summary: string
    imagesCount: number
    elapsedMs: number
  }) => void
}

export class BleVoiceService {
  private config: Required<BleVoiceConfig>
  private callbacks: BleVoiceCallbacks = {}
  private running = false
  private segmentTimer: ReturnType<typeof setTimeout> | null = null
  private fullTranscript = ''
  private wakeDetector: WakeWordDetector
  private processing = false
  private segmentCount = 0
  private audioFormat: 'wav' | 'mp3' = 'wav'

  constructor(config: BleVoiceConfig = {}, callbacks: BleVoiceCallbacks = {}) {
    this.config = {
      segmentDurationMs: config.segmentDurationMs ?? 4000,
      scene: config.scene ?? 'personal',
      wakeWord: config.wakeWord ?? { words: ['小狐'] },
    }
    this.callbacks = callbacks

    this.wakeDetector = new WakeWordDetector(this.config.wakeWord)
    this.wakeDetector.onWakeWord(() => {
      this.callbacks.onWake?.()
    })
    this.wakeDetector.onCommandReady((text) => {
      this.callbacks.onCommand?.(text)
      this.executeCommand(text)
    })
    this.wakeDetector.onCommandTimeout(() => {
      // 超时回到待机
    })
  }

  get isRunning() { return this.running }
  get isAwakened() { return this.wakeDetector.awakened }

  /** 启动 BLE 语音会话（自动录音循环） */
  async startSession(): Promise<void> {
    if (this.running) return
    if (!bleManager.state.connected) {
      this.callbacks.onError?.('BLE 设备未连接')
      return
    }
    this.running = true
    this.fullTranscript = ''
    this.segmentCount = 0
    this.callbacks.onSessionStart?.()
    this.runSegmentLoop()
  }

  /** 停止会话 */
  async stopSession(): Promise<void> {
    this.running = false
    if (this.segmentTimer) { clearTimeout(this.segmentTimer); this.segmentTimer = null }
    this.wakeDetector.reset()

    // 如果仍在录音，停止当前段
    if (bleManager.state.recording) {
      try { await bleManager.stopRecording(this.audioFormat) } catch {}
    }
    this.callbacks.onSessionStop?.()
  }

  /** 销毁服务 */
  destroy(): void {
    this.stopSession()
    this.wakeDetector.destroy()
    this.callbacks = {}
  }

  // ── 分段录音循环 ──

  private async runSegmentLoop() {
    if (!this.running) return

    try {
      this.processing = true
      this.segmentCount++

      // 启动录音
      await bleManager.startRecording(this.config.scene)

      // N 秒后停止并转写
      this.segmentTimer = setTimeout(async () => {
        if (!this.running) { this.processing = false; return }

        try {
          const result = await bleManager.stopRecording(this.audioFormat)
          if (!result.filePath || !this.running) { this.processing = false; return }

          // 转写
          const tr = await api.transcribe(result.filePath)
          const text = (tr.text || '').trim()

          if (text) {
            this.fullTranscript = (this.fullTranscript + ' ' + text).trim()
            this.callbacks.onTranscription?.(text, this.fullTranscript)

            // 喂入唤醒词检测器
            this.wakeDetector.feed(text)
          }
        } catch (err: any) {
          console.error('[BleVoice] 分段转写失败:', err?.message)
        }

        this.processing = false
        // 继续下一段
        if (this.running) {
          setTimeout(() => this.runSegmentLoop(), 200)
        }
      }, this.config.segmentDurationMs)

    } catch (err: any) {
      console.error('[BleVoice] 录音启动失败:', err?.message)
      this.processing = false

      // 短暂等待后重试
      if (this.running) {
        this.segmentTimer = setTimeout(() => this.runSegmentLoop(), 1000)
      }
    }
  }

  // ── 执行意图流水线 ──

  private async executeCommand(commandText: string) {
    if (!commandText.trim()) return

    try {
      const project = useProjectStore()
      project.startNewSession()
      project.pipelineStep.value = 'transcribing'
      // 直接设置文本（无需转写）
      project.setInputMode('voice') // keep voice mode context
      project.appendSegment({ text: commandText })
      project.pipelineStep.value = 'intent'

      // 运行自动管线
      const result = await api.autoPipeline(commandText)

      // 填充结果
      project.pipelineIntents.value = result.intents
      project.pipelineSummary.value = result.summary
      project.pipelineTitle.value = result.title
      project.pipelineStep.value = 'analyzing'

      if (result.analysis) project.analysis.value = result.analysis
      if (result.content) project.contents.value = [result.content]
      project.pipelineStep.value = 'generating'

      if (result.images?.images?.length) {
        const uid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36)
        project.images.value = result.images.images.map((img, i) => ({
          id: img.id || uid(),
          prompt: result.images!.prompt || img.prompt || '',
          url: img.url,
          width: img.width || 1024,
          height: img.height || 1024,
          created_at: img.created_at || Date.now() + i,
        }))
      }

      project.pipelineElapsed.value = result.elapsed_ms
      project.pipelineStep.value = 'done'

      this.callbacks.onDone?.({
        intents: result.intents,
        summary: result.summary,
        imagesCount: result.images?.images?.length || 0,
        elapsedMs: result.elapsed_ms,
      })
    } catch (err: any) {
      console.error('[BleVoice] 命令执行失败:', err?.message)
      this.callbacks.onError?.('执行失败：' + (err?.message || '未知错误'))
    }
  }
}

/** 单例 */
let _instance: BleVoiceService | null = null

export function getBleVoiceService(config?: BleVoiceConfig, callbacks?: BleVoiceCallbacks): BleVoiceService {
  if (!_instance) {
    _instance = new BleVoiceService(config, callbacks)
  }
  return _instance
}

export function destroyBleVoiceService() {
  _instance?.destroy()
  _instance = null
}