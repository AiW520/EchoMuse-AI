/** H5 浏览器端录音工具。
 *
 * 浏览器不支持 uni.getRecorderManager，因此用 Web API 替代：
 *   - MediaRecorder → WAV/blob 文件录音（record 页面）
 *   - AudioContext → PCM int16 流式录音（NOVA 语音对话）
 */

// ── WAV 文件录音器（给 record 页面用）──

export interface H5FileRecorderOpts {
  segmentMs?: number        // 分段时长 ms，默认 5000
  sampleRate?: number       // 采样率，默认 16000
  onLevel?: (level: number) => void
  onSegment?: (blobUrl: string) => void  // 每段回调，传 blob URL
  onStop?: (blobUrl: string) => void     // 停止时回调，传最终 blob URL
  onError?: (msg: string) => void
}

export class H5FileRecorder {
  private stream: MediaStream | null = null
  private mediaRecorder: MediaRecorder | null = null
  private chunks: Blob[] = []
  private opts: Required<H5FileRecorderOpts>
  private levelTimer: ReturnType<typeof setInterval> | null = null
  private audioCtx: AudioContext | null = null
  private running = false

  constructor(opts: H5FileRecorderOpts = {}) {
    this.opts = {
      segmentMs: 5000,
      sampleRate: 16000,
      onLevel: () => {},
      onSegment: () => {},
      onStop: () => {},
      onError: () => {},
      ...opts,
    }
  }

  get isRecording() { return this.running }

  async start() {
    if (this.running) return
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: { ideal: this.opts.sampleRate },
          channelCount: { ideal: 1 },
          echoCancellation: true,
          noiseSuppression: true,
        },
      })
    } catch (e: any) {
      this.opts.onError?.(e?.message || '麦克风访问失败')
      return
    }

    // 用 AudioContext 做音量检测
    try {
      this.audioCtx = new AudioContext({ sampleRate: this.opts.sampleRate })
      const source = this.audioCtx.createMediaStreamSource(this.stream)
      const analyser = this.audioCtx.createAnalyser()
      analyser.fftSize = 256
      source.connect(analyser)

      const dataArray = new Uint8Array(analyser.frequencyBinCount)
      this.levelTimer = setInterval(() => {
        analyser.getByteTimeDomainData(dataArray)
        let sum = 0
        for (let i = 0; i < dataArray.length; i++) {
          sum += Math.abs(dataArray[i] - 128)
        }
        const avg = sum / dataArray.length / 128
        this.opts.onLevel?.(Math.min(1, avg * 2.5))
      }, 80)
    } catch { /* 音量检测非必需 */ }

    // MediaRecorder 分段录制
    this.chunks = []
    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : 'audio/webm'

    this.mediaRecorder = new MediaRecorder(this.stream, { mimeType })
    this.running = true

    this.mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) {
        this.chunks.push(e.data)
        this.opts.onSegment?.(URL.createObjectURL(e.data))
      }
    }

    this.mediaRecorder.onstop = () => {
      const blob = new Blob(this.chunks, { type: mimeType })
      const url = URL.createObjectURL(blob)
      this.opts.onStop?.(url)
      this.cleanup()
    }

    this.mediaRecorder.onerror = (e) => {
      this.opts.onError?.('录音失败')
      this.cleanup()
    }

    // 按 segmentMs 分段触发 ondataavailable
    this.mediaRecorder.start(this.opts.segmentMs)
  }

  stop() {
    this.running = false
    if (this.levelTimer) { clearInterval(this.levelTimer); this.levelTimer = null }
    if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
      this.mediaRecorder.stop()
      // 手动停止所有 track
      this.stream?.getTracks().forEach(t => t.stop())
    } else {
      this.cleanup()
    }
  }

  private cleanup() {
    this.running = false
    if (this.levelTimer) { clearInterval(this.levelTimer); this.levelTimer = null }
    if (this.audioCtx) { this.audioCtx.close(); this.audioCtx = null }
    if (this.mediaRecorder) { this.mediaRecorder = null }
    if (this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null }
  }
}

// ── PCM 流式录音器（给 NOVA 语音对话用）──

export interface H5PcmStreamerOpts {
  sampleRate?: number       // 默认 16000
  frameMs?: number          // 帧间隔 ms，默认 20
  onPcmChunk?: (buffer: ArrayBuffer) => void
  onError?: (msg: string) => void
}

export class H5PcmStreamer {
  private stream: MediaStream | null = null
  private audioCtx: AudioContext | null = null
  private scriptNode: ScriptProcessorNode | null = null
  private opts: Required<H5PcmStreamerOpts>
  private running = false

  constructor(opts: H5PcmStreamerOpts = {}) {
    this.opts = {
      sampleRate: 16000,
      frameMs: 20,
      onPcmChunk: () => {},
      onError: () => {},
      ...opts,
    }
  }

  get isStreaming() { return this.running }

  async start() {
    if (this.running) return
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: { ideal: this.opts.sampleRate },
          channelCount: { ideal: 1 },
          echoCancellation: true,
          noiseSuppression: true,
        },
      })
    } catch (e: any) {
      this.opts.onError?.(e?.message || '麦克风访问失败')
      return
    }

    this.audioCtx = new AudioContext({ sampleRate: this.opts.sampleRate })
    const source = this.audioCtx.createMediaStreamSource(this.stream)

    // ScriptProcessorNode: bufferSize = sampleRate * frameMs / 1000
    const bufferSize = Math.max(256, 2 ** Math.ceil(Math.log2(this.opts.sampleRate * this.opts.frameMs / 1000)))
    // e.g. 16000 * 20 / 1000 = 320 → pow2 → 512
    this.scriptNode = this.audioCtx.createScriptProcessor(bufferSize, 1, 1)

    this.scriptNode.onaudioprocess = (event) => {
      if (!this.running) return
      const input = event.inputBuffer.getChannelData(0)  // Float32Array [-1, 1]
      // 转换为 Int16 PCM
      const int16 = new Int16Array(input.length)
      for (let i = 0; i < input.length; i++) {
        const s = Math.max(-1, Math.min(1, input[i]))
        int16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF
      }
      this.opts.onPcmChunk?.(int16.buffer)
    }

    source.connect(this.scriptNode)
    this.scriptNode.connect(this.audioCtx.destination)  // 需要连到 destination 才能触发 onaudioprocess
    this.running = true
  }

  stop() {
    this.running = false
    if (this.scriptNode) {
      this.scriptNode.disconnect()
      this.scriptNode = null
    }
    if (this.audioCtx) { this.audioCtx.close(); this.audioCtx = null }
    if (this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null }
  }
}