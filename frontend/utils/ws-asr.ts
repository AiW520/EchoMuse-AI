/**
 * WebSocket ASR 客户端 — 实时语音流式转写。
 *
 * 协议（JSON over WebSocket）：
 *   → { type: "start",  sampleRate: 16000, language: "zh-CN" }
 *   → { type: "audio",  data: "<base64 encoded PCM>" }
 *   → { type: "end" }
 *   ← { type: "status",  message: "..." }
 *   ← { type: "result",  text: "...", source: "..." }
 *   ← { type: "error",   message: "..." }
 */
import { resolveApiBase } from '@/services/api/http'

export type WsAsrMessage = {
  type: 'status' | 'result' | 'error' | 'partial'
  message?: string
  text?: string
  source?: string
  bytes_collected?: number
}

export class WsAsrClient {
  private ws: UniApp.SocketTask | null = null
  private url: string = ''
  private isConnected = false
  private onMessage: ((msg: WsAsrMessage) => void) | null = null

  /** 连接 WebSocket */
  connect(onMsg: (msg: WsAsrMessage) => void): Promise<void> {
    this.onMessage = onMsg
    const base = resolveApiBase().replace(/^http/, 'ws')
    this.url = `${base}/../ws/asr`  // /ws/asr is at root, not under /api

    return new Promise((resolve, reject) => {
      this.ws = uni.connectSocket({
        url: this.url,
        success: () => {
          this.isConnected = true
        },
        fail: (err) => {
          reject(new Error(err.errMsg || 'WebSocket 连接失败'))
        },
      })

      this.ws.onOpen(() => {
        console.log('[WsAsr] 已连接:', this.url)
        this.isConnected = true
        resolve()
      })

      this.ws.onMessage((res) => {
        try {
          const msg: WsAsrMessage = JSON.parse(res.data as string)
          this.onMessage?.(msg)
        } catch {
          console.warn('[WsAsr] 无法解析消息:', res.data)
        }
      })

      this.ws.onError((err) => {
        console.error('[WsAsr] 错误:', err.errMsg)
      })

      this.ws.onClose(() => {
        console.log('[WsAsr] 已断开')
        this.isConnected = false
      })
    })
  }

  /** 开始会话 */
  sendStart(sampleRate = 16000, language = 'zh-CN') {
    this.send({ type: 'start', sampleRate, language })
  }

  /** 发送音频分片（Base64 编码） */
  sendAudio(data: string) {
    this.send({ type: 'audio', data })
  }

  /** 发送 ArrayBuffer 音频分片 */
  sendAudioBuffer(buffer: ArrayBuffer) {
    const base64 = arrayBufferToBase64(buffer)
    this.sendAudio(base64)
  }

  /** 结束录音，触发 ASR 识别 */
  sendEnd() {
    this.send({ type: 'end' })
  }

  /** 发送 JSON 消息 */
  private send(data: Record<string, any>) {
    if (!this.isConnected || !this.ws) {
      console.warn('[WsAsr] 未连接，跳过发送')
      return
    }
    this.ws.send({
      data: JSON.stringify(data),
      fail: (err) => console.error('[WsAsr] 发送失败:', err.errMsg),
    })
  }

  /** 关闭连接 */
  close() {
    this.isConnected = false
    if (this.ws) {
      this.ws.close({})
      this.ws = null
    }
  }
}

/** ArrayBuffer → Base64 */
function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer)
  let binary = ''
  for (let i = 0; i < bytes.byteLength; i++) {
    binary += String.fromCharCode(bytes[i])
  }
  return btoa(binary)
}