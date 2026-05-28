import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '@/services/api'
import {
  generationService,
  GenerationError,
  SettingsManager
} from '@/services/generation/generation-service'
import type {
  TranscriptSegment,
  AIAnalysis,
  GeneratedContent,
  GeneratedImage,
  GeneratedVideo,
  GeneratedPPT,
  GeneratedAudio,
  ContentKind,
  ChatMessage,
  Project,
  TranscribeSource
} from '@/types'

const uid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36)

export const useProjectStore = defineStore('project', () => {
  /* —— 当前会话 —— */
  const currentId = ref<string>('')
  const inputMode = ref<'voice' | 'text'>('voice')
  const transcript = ref<TranscriptSegment[]>([])
  const transcriptText = computed(() => transcript.value.map(s => s.text).join(' '))
  const transcribeSource = ref<TranscribeSource | null>(null)
  const isRealASR = computed(() => transcribeSource.value === 'whisper')
  const analysis = ref<AIAnalysis | null>(null)
  const contents = ref<GeneratedContent[]>([])
  const images = ref<GeneratedImage[]>([])
  const videos = ref<GeneratedVideo[]>([])
  const ppts = ref<GeneratedPPT[]>([])
  const audios = ref<GeneratedAudio[]>([])
  const conversation = ref<ChatMessage[]>([])

  const isRecording = ref(false)
  const isAnalyzing = ref(false)
  const isGenerating = ref(false)
  const lastPrompt = ref<string>('')

  /* —— 历史 —— */
  const projects = ref<Project[]>([])

  /* —— Actions —— */
  function startNewSession() {
    currentId.value = uid()
    inputMode.value = 'voice'
    transcript.value = []
    transcribeSource.value = null
    analysis.value = null
    contents.value = []
    images.value = []
    videos.value = []
    ppts.value = []
    audios.value = []
    conversation.value = []
  }

  function appendSegment(seg: Partial<TranscriptSegment>) {
    transcript.value.push({
      id: seg.id || uid(),
      start: seg.start ?? 0,
      end: seg.end ?? 0,
      text: seg.text || '',
      speaker: seg.speaker,
      confidence: seg.confidence
    })
  }

  async function runTranscribe(filePath: string) {
    const res = await api.transcribe(filePath)
    // 记录转写来源（只有首次设置，后续追加不覆盖）
    if (!transcribeSource.value) {
      transcribeSource.value = res.source ?? null
    }
    const lastSegment = transcript.value.length > 0 ? transcript.value[transcript.value.length - 1] : null
    const baseStart = lastSegment?.end ?? 0
    const shifted: TranscriptSegment[] = (res.segments || []).map((s) => ({
      id: s.id || uid(),
      start: (s.start ?? 0) + baseStart,
      end:   (s.end   ?? 0) + baseStart,
      text:  s.text || '',
      speaker:    s.speaker,
      confidence: s.confidence
    }))
    transcript.value = [...transcript.value, ...shifted]
    return { segments: shifted, text: res.text }
  }

  async function runAnalysis() {
    isAnalyzing.value = true
    try {
      analysis.value = await api.analyze(transcriptText.value)
      return analysis.value
    } finally {
      isAnalyzing.value = false
    }
  }

  async function runContent(kind: ContentKind) {
    isGenerating.value = true
    try {
      const c = await api.generateContent({
        text: transcriptText.value,
        kind,
        analysis: analysis.value || undefined
      })
      contents.value.unshift(c)
      return c
    } finally {
      isGenerating.value = false
    }
  }

  /* —— 多类型生成（走 generationService）—— */

  function ensureGenReady() {
    if (!SettingsManager.isConfigured.value) {
      throw new GenerationError(0, 'NO_CONFIG', null, '请先在「设置」配置 AI 服务的 baseUrl 与 API Key')
    }
  }

  async function craftVisualPrompt(style: string): Promise<string> {
    const seed = transcriptText.value || lastPrompt.value || 'AI futuristic brand poster'
    const positioning = analysis.value?.positioning || ''
    return [
      'cinematic futuristic AI brand poster',
      style,
      'glassmorphism panels, neon blue purple pink gradient, holographic UI',
      '8k, ultra-detailed, cinematic lighting, depth of field',
      positioning ? `concept: ${positioning}` : '',
      `inspired by: ${seed.slice(0, 200)}`
    ].filter(Boolean).join(', ')
  }

  async function runImages(count = 4, style = 'cinematic neon tech') {
    ensureGenReady()
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt(style)
      lastPrompt.value = prompt
      const tasks = Array.from({ length: count }, () =>
        generationService.generateImage({ prompt, aspectRatio: '1:1' })
      )
      const results = await Promise.all(tasks)
      const now = Date.now()
      const newImgs: GeneratedImage[] = results.map((r, i) => ({
        id: uid(),
        prompt,
        url: r.url,
        width: 1024,
        height: 1024,
        created_at: now + i
      }))
      images.value = [...newImgs, ...images.value]
      return { prompt, images: newImgs }
    } finally {
      isGenerating.value = false
    }
  }

  async function runVideo(opts: { aspectRatio?: string; duration?: number; style?: string } = {}) {
    ensureGenReady()
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt(opts.style || 'cinematic 4k product trailer')
      lastPrompt.value = prompt
      const r = await generationService.generateVideo({
        prompt,
        aspectRatio: opts.aspectRatio || '16:9',
        duration: opts.duration || 8
      })
      const v: GeneratedVideo = {
        id: uid(),
        prompt,
        url: r.url,
        duration: r.duration,
        aspect_ratio: opts.aspectRatio || '16:9',
        created_at: Date.now()
      }
      videos.value = [v, ...videos.value]
      return v
    } finally {
      isGenerating.value = false
    }
  }

  async function runPPT(opts: { pages?: number } = {}) {
    ensureGenReady()
    isGenerating.value = true
    try {
      const seed = transcriptText.value || '基于本次语音灵感的产品方案'
      const positioning = analysis.value?.positioning ? `\n定位：${analysis.value.positioning}` : ''
      const prompt = `请根据以下灵感生成一份完整的 PPT，主题清晰、版式现代、含封面/目录/章节/总结：${seed}${positioning}`
      lastPrompt.value = prompt
      const r = await generationService.generatePPT({ prompt, pages: opts.pages || 10 })
      const p: GeneratedPPT = {
        id: uid(),
        prompt,
        url: r.url,
        pages: r.pages,
        title: (analysis.value?.positioning || seed).slice(0, 40),
        created_at: Date.now()
      }
      ppts.value = [p, ...ppts.value]
      return p
    } finally {
      isGenerating.value = false
    }
  }

  async function runAudio(opts: { duration?: number; style?: string } = {}) {
    ensureGenReady()
    isGenerating.value = true
    try {
      const seed = transcriptText.value || 'futuristic ambient'
      const prompt = `${opts.style || 'cinematic ambient electronic, dreamy, uplifting'}; mood and theme: ${seed.slice(0, 200)}`
      lastPrompt.value = prompt
      const r = await generationService.generateAudio({ prompt, duration: opts.duration || 60 })
      const a: GeneratedAudio = {
        id: uid(),
        prompt,
        url: r.url,
        duration: r.duration,
        title: (analysis.value?.positioning || seed).slice(0, 40),
        created_at: Date.now()
      }
      audios.value = [a, ...audios.value]
      return a
    } finally {
      isGenerating.value = false
    }
  }

  async function sendMessage(message: string) {
    const userMsg: ChatMessage = { role: 'user', content: message, ts: Date.now() }
    conversation.value.push(userMsg)
    const reply = await api.chat({
      project_id: currentId.value,
      history: conversation.value,
      message
    })
    conversation.value.push(reply)
    return reply
  }

  /* —— 历史 —— */
  async function loadProjects() {
    try {
      projects.value = await api.projects.list()
    } catch {
      projects.value = []
    }
  }

  async function saveCurrentAsProject(title: string, summary: string, tags: string[] = []) {
    const cover = images.value[0]?.url || videos.value[0]?.cover
    const payload: Partial<Project> = {
      id: currentId.value || uid(),
      title,
      summary,
      cover,
      tags,
      transcript: transcript.value,
      analysis: analysis.value || undefined,
      contents: contents.value,
      images: images.value,
      videos: videos.value,
      ppts: ppts.value,
      audios: audios.value,
      conversation: conversation.value,
      created_at: Date.now(),
      updated_at: Date.now()
    }
    const saved = await api.projects.create(payload)
    projects.value.unshift(saved)
    return saved
  }

  /** 文字输入模式：直接设置文本，跳过录音/转写 */
  function setTextInput(text: string) {
    if (!currentId.value) currentId.value = uid()
    inputMode.value = 'text'
    transcript.value = [{
      id: uid(),
      start: 0,
      end: 0,
      text: text.trim(),
      confidence: 1.0
    }]
  }

  /* —— 自动管线 —— */
  const pipelineStep = ref<'idle' | 'transcribing' | 'intent' | 'analyzing' | 'generating' | 'done'>('idle')
  const pipelineIntents = ref<string[]>([])
  const pipelineSummary = ref<string>('')
  const pipelineTitle = ref<string>('')
  const pipelineElapsed = ref<number>(0)

  async function runAutoPipeline(filePath: string) {
    pipelineStep.value = 'transcribing'
    pipelineIntents.value = []
    pipelineSummary.value = ''
    startNewSession()

    // Step 1: 转写
    const tr = await runTranscribe(filePath)
    if (!tr.text) {
      pipelineStep.value = 'idle'
      throw new Error('转写结果为空')
    }

    // Step 2 & 3: 自动管线（意图识别 + 分析 + 内容/图像，后端一并完成）
    pipelineStep.value = 'intent'
    const result = await api.autoPipeline(transcriptText.value)

    // 填充所有结果
    pipelineIntents.value = result.intents
    pipelineSummary.value = result.summary
    pipelineTitle.value = result.title
    pipelineStep.value = 'analyzing'

    if (result.analysis) {
      analysis.value = result.analysis
    }
    if (result.content) {
      contents.value = [result.content]
    }
    pipelineStep.value = 'generating'

    if (result.images?.images?.length) {
      const imgs: GeneratedImage[] = result.images.images.map((img, i) => ({
        id: img.id || uid(),
        prompt: result.images!.prompt || img.prompt || '',
        url: img.url,
        width: img.width || 1024,
        height: img.height || 1024,
        created_at: img.created_at || Date.now() + i,
      }))
      images.value = imgs
      lastPrompt.value = result.images.prompt || ''
    }

    pipelineElapsed.value = result.elapsed_ms
    pipelineStep.value = 'done'

    return result
  }

  return {
    currentId, inputMode, transcript, transcriptText, transcribeSource, isRealASR,
    analysis, contents, images, videos, ppts, audios, conversation,
    isRecording, isAnalyzing, isGenerating, lastPrompt, projects,
    pipelineStep, pipelineIntents, pipelineSummary, pipelineTitle, pipelineElapsed,
    startNewSession, appendSegment, setTextInput,
    runTranscribe, runAnalysis, runContent,
    runImages, runVideo, runPPT, runAudio,
    sendMessage, loadProjects, saveCurrentAsProject,
    runAutoPipeline,
  }
})
