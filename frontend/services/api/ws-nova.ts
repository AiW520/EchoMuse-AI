/**
 * NOVA 实时语音对话 WebSocket 服务
 *
 * 协议说明：
 * - 前端 → relay:
 *   - 文本 {"type":"start"}         — 开始会话
 *   - 文本 {"type":"stop"}          — 用户说完（EndASR）
 *   - 文本 {"type":"text","content":"..."} — 文本查询
 *   - 文本 {"type":"interrupt"}     — 打断 TTS
 *   - 文本 {"type":"ping"}          — 心跳
 *   - 二进制                         — PCM 音频 (16kHz/mono/int16LE)
 *
 * - relay → 前端:
 *   - 文本 {"type":"ready"}                  — 会话就绪
 *   - 文本 {"type":"asr","text":"...","final":bool} — ASR 文本
 *   - 文本 {"type":"chat_text","text":"..."} — LLM 回复文本
 *   - 文本 {"type":"error","message":"..."}  — 错误
 *   - 文本 {"type":"disconnected"}           — 会话已关闭
 *   - 二进制                                 — PCM TTS 音频 (24kHz/mono/int16LE)
 */

export interface NovaWSMessage {
  type: string
  text?: string
  final?: boolean
  message?: string
  content?: string
}

export interface NovaWSCallbacks {
  onReady?: () => void
  onASR?: (text: string, final: boolean) => void
  onChatText?: (text: string) => void
  onError?: (message: string) => void
  onDisconnected?: () => void
  onTTSAudio?: (audio: ArrayBuffer) => void
}

export class NovaWebSocket {
  private ws: WebSocket | null = null
  private callbacks: NovaWSCallbacks = {}
  private reconnectAttempts = 0
  private maxReconnectAttempts = 3
  private reconnectDelay = 2000
  private isConnecting = false
  private baseUrl: string

  constructor(baseUrl: string = '/ws/nova') {
    this.baseUrl = baseUrl
  }

  private buildWsUrl(): string {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const hostname = window.location.hostname || 'localhost'
    const port = window.location.port || (window.location.protocol === 'https:' ? '443' : '80')

    // 使用统一的后端端口 8000
    const backendPort = '8000'
    const urls = [
      `${protocol}//${hostname}:${port}${this.baseUrl}`,
      `ws://localhost:${backendPort}${this.baseUrl}`,
      `${protocol}//localhost:${backendPort}${this.baseUrl}`,
      this.baseUrl,
    ]

    console.log('[NovaWS] Building WebSocket URL, current location:', window.location.href)
    console.log('[NovaWS] Will try URLs:', urls)

    return urls[0]
  }

  connect(callbacks: NovaWSCallbacks): Promise<void> {
    return new Promise((resolve, reject) => {
      if (this.isConnecting) {
        reject(new Error('Already connecting'))
        return
      }

      this.callbacks = callbacks
      this.isConnecting = true

      const url = this.buildWsUrl()
      console.log('[NovaWS] Connecting to:', url)

      try {
        this.ws = new WebSocket(url)
      } catch (e) {
        this.isConnecting = false
        console.error('[NovaWS] WebSocket creation failed:', e)
        reject(e)
        return
      }

      this.ws.onopen = () => {
        this.reconnectAttempts = 0
        this.isConnecting = false
        console.log('[NovaWS] Connected successfully')
        resolve()
      }

      this.ws.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          this.callbacks.onTTSAudio?.(event.data)
        } else if (typeof event.data === 'string') {
          try {
            const msg: NovaWSMessage = JSON.parse(event.data)
            this.handleMessage(msg)
          } catch (e) {
            console.error('[NovaWS] Failed to parse message:', e)
          }
        }
      }

      this.ws.onerror = (error) => {
        console.error('[NovaWS] Error:', error)
        this.callbacks.onError?.((error as any)?.message || 'WebSocket error')
      }

      this.ws.onclose = (event) => {
        this.isConnecting = false
        console.log('[NovaWS] Disconnected:', event.code, event.reason)

        if (event.code !== 1000) {
          this.callbacks.onDisconnected?.()
          this.tryReconnect()
        }
      }
    })
  }

  private handleMessage(msg: NovaWSMessage) {
    console.log('[NovaWS] Received message:', msg)
    switch (msg.type) {
      case 'ready':
        this.callbacks.onReady?.()
        break
      case 'asr':
        this.callbacks.onASR?.(msg.text || '', msg.final === true)
        break
      case 'chat_text':
        this.callbacks.onChatText?.(msg.text || '')
        break
      case 'error':
        this.callbacks.onError?.(msg.message || 'Unknown error')
        break
      case 'disconnected':
        this.callbacks.onDisconnected?.()
        break
      case 'pong':
        break
    }
  }

  private tryReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('[NovaWS] Max reconnect attempts reached')
      return
    }

    this.reconnectAttempts++
    console.log(`[NovaWS] Reconnecting attempt ${this.reconnectAttempts}...`)

    setTimeout(() => {
      this.connect(this.callbacks).catch(() => {
        this.tryReconnect()
      })
    }, this.reconnectDelay * this.reconnectAttempts)
  }

  sendStart() {
    console.log('[NovaWS] Sending start')
    this.sendJson({ type: 'start' })
  }

  sendStop() {
    console.log('[NovaWS] Sending stop')
    this.sendJson({ type: 'stop' })
  }

  sendText(content: string) {
    console.log('[NovaWS] Sending text:', content)
    this.sendJson({ type: 'text', content })
  }

  sendInterrupt() {
    console.log('[NovaWS] Sending interrupt')
    this.sendJson({ type: 'interrupt' })
  }

  sendAudio(pcmData: ArrayBuffer) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(pcmData)
    }
  }

  private sendJson(data: object) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    } else {
      console.warn('[NovaWS] Cannot send, WebSocket not open. State:', this.ws?.readyState)
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close(1000, 'Client disconnect')
      this.ws = null
    }
    this.isConnecting = false
  }

  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN
  }
}
