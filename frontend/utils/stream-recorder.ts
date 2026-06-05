/**
 * StreamRecorder — 实时 PCM 流式录音 + WebSocket ASR 转写
 *
 * 统一 H5 和 APP 平台的实时语音识别：
 * - 使用 Web Audio API 采集 PCM 音频
 * - 通过 WsAsrClient 实时发送到后端 /ws/asr
 * - 返回流式部分结果和最终完整文本
 *
 * 替代旧的"分段录音→文件上传→等结果"模式，延迟从 5s+ 降到 <1s。
 */

import { WsAsrClient, type WsAsrMessage } from './ws-asr'

export interface StreamRecorderCallbacks {
  onPartial?: (text: string) => void
  onFinal?: (text: string) => void
  onError?: (msg: string) => void
  onStatus?: (msg: string) => void
}

export class StreamRecorder {
  private wsClient: WsAsrClient
  private audioCtx: AudioContext | null = null
  private stream: MediaStream | null = null
  private processor: ScriptProcessorNode | null = null
  private callbacks: StreamRecorderCallbacks
  private running = false
  private partialText = ''
  private finalText = ''
  private resolveStop: ((text: string) => void) | null = null
  private sampleRate = 16000

  constructor(callbacks: StreamRecorderCallbacks = {}) {
    this.callbacks = callbacks
    this.wsClient = new WsAsrClient()
  }

  async start(): Promise<void> {
    if (this.running) return
    this.partialText = ''
    this.finalText = ''

    // 连接 WebSocket ASR
    await this.wsClient.connect((msg: WsAsrMessage) => {
      if (msg.type === 'result' && msg.text) {
        this.finalText = msg.text
        this.callbacks.onPartial?.(msg.text)
      } else if (msg.type === 'status' && msg.message) {
        this.callbacks.onStatus?.(msg.message)
      } else if (msg.type === 'error' && msg.message) {
        this.callbacks.onError?.(msg.message)
      }
    })

    this.wsClient.sendStart(this.sampleRate, 'zh-CN')

    // 获取麦克风权限并启动 PCM 流
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: { ideal: this.sampleRate },
          channelCount: { ideal: 1 },
          echoCancellation: true,
          noiseSuppression: true,
        },
      })
    } catch (e: any) {
      this.wsClient.close()
      throw new Error(e?.message || '麦克风访问失败')
    }

    this.audioCtx = new AudioContext({ sampleRate: this.sampleRate })
    const source = this.audioCtx.createMediaStreamSource(this.stream)

    const bufferSize = 4096
    this.processor = this.audioCtx.createScriptProcessor(bufferSize, 1, 1)

    this.processor.onaudioprocess = (e) => {
      if (!this.running) return
      const input = e.inputBuffer.getChannelData(0)
      const int16 = new Int16Array(input.length)
      for (let i = 0; i < input.length; i++) {
        const s = Math.max(-1, Math.min(1, input[i]))
        int16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF
      }
      this.wsClient.sendAudioBuffer(int16.buffer)
    }

    source.connect(this.processor)
    this.processor.connect(this.audioCtx.destination)
    this.running = true
  }

  /** 停止录音并返回最终转写文本 */
  stop(): Promise<string> {
    return new Promise((resolve) => {
      this.running = false
      this.wsClient.sendEnd()
      this.resolveStop = resolve

      // 超时保护：3秒后无论如何返回已有文本
      setTimeout(() => {
        if (this.resolveStop) {
          const text = this.finalText || this.partialText
          this.cleanup()
          this.resolveStop(text)
          this.resolveStop = null
        }
      }, 3000)

      // 监听最终结果
      const checkResult = setInterval(() => {
        if (this.finalText) {
          clearInterval(checkResult)
          if (this.resolveStop) {
            const text = this.finalText
            this.cleanup()
            this.resolveStop(text)
            this.resolveStop = null
          }
        }
      }, 200)
    })
  }

  destroy(): void {
    this.running = false
    this.cleanup()
  }

  private cleanup(): void {
    if (this.processor) { this.processor.disconnect(); this.processor = null }
    if (this.audioCtx) { this.audioCtx.close(); this.audioCtx = null }
    if (this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null }
    this.wsClient.close()
  }
}
