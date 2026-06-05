import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '@/services/api'
import {
  generationService,
  GenerationError,
  SettingsManager
} from '@/services/generation/generation-service'
import { ttsService } from '@/services/tts'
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
const STORAGE_KEY = 'em_projects_v1'

function safeParseProjects(raw: unknown): Project[] {
  if (!raw || typeof raw !== 'string') return []
  try {
    const data = JSON.parse(raw)
    return Array.isArray(data) ? data : []
  } catch {
    return []
  }
}

function readProjectsFromStorage(): Project[] {
  if (typeof uni !== 'undefined') {
    const raw = uni.getStorageSync(STORAGE_KEY)
    return safeParseProjects(raw)
  }
  if (typeof localStorage !== 'undefined') {
    return safeParseProjects(localStorage.getItem(STORAGE_KEY))
  }
  return []
}

function writeProjectsToStorage(items: Project[]): void {
  const json = JSON.stringify(items)
  if (typeof uni !== 'undefined') {
    uni.setStorageSync(STORAGE_KEY, json)
    return
  }
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(STORAGE_KEY, json)
  }
}

function analysisVoiceText(a: AIAnalysis): string {
  return [
    '分析完成',
    a.positioning ? `项目定位：${a.positioning}` : '',
    a.user_persona ? `用户画像：${a.user_persona}` : '',
    a.market ? `市场判断：${a.market}` : '',
    a.risks ? `主要风险：${a.risks}` : '',
    a.optimization ? `优化建议：${a.optimization}` : '',
  ].filter(Boolean).join('。')
}

function contentVoiceText(c: GeneratedContent): string {
  return `${c.markdown || ''}`.slice(0, 700)
}

function autoPipelineVoiceText(result: any): string {
  const parts = [
    result?.title ? `自动生成完成。${result.title}` : '自动生成完成',
    result?.summary || '',
    result?.analysis?.positioning ? `分析结论：${result.analysis.positioning}` : '',
    result?.content?.title ? `内容：${result.content.title}` : '',
    result?.images?.images?.length ? `图片已生成 ${result.images.images.length} 张` : '',
  ]
  return parts.filter(Boolean).join('。')
}

export const useProjectStore = defineStore('project', () => {
  /* —— 当前会话 —— */
  const currentId = ref<string>('')
  const inputMode = ref<'voice' | 'text'>('voice')
  const transcript = ref<TranscriptSegment[]>([])
  const transcriptText = computed(() => transcript.value.map(s => s.text).join(' '))
  const transcribeSource = ref<TranscribeSource | null>(null)
  const isRealASR = computed(() => transcribeSource.value === 'whisper' || transcribeSource.value === 'doubao_asr')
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

  function getProjectTitle(): string {
    if (analysis.value?.positioning) {
      return analysis.value.positioning.slice(0, 40)
    }
    if (transcriptText.value) {
      return transcriptText.value.slice(0, 24)
    }
    return '未命名项目'
  }

  function getProjectSummary(): string {
    if (analysis.value?.positioning) return analysis.value.positioning.slice(0, 80)
    return transcriptText.value.slice(0, 80) || '智能创作内容'
  }

  function persistCurrentProject(title?: string, summary?: string, tags: string[] = []): Project {
    const cover = images.value[0]?.url || videos.value[0]?.cover
    const now = Date.now()
    const id = currentId.value || uid()
    currentId.value = id
    const existing = projects.value.find((item) => item.id === id)
    const created_at = existing?.created_at || now
    const payload: Project = {
      id,
      title: title || getProjectTitle(),
      summary: summary || getProjectSummary(),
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
      created_at,
      updated_at: now,
    }
    if (existing) {
      projects.value.splice(projects.value.indexOf(existing), 1)
    }
    projects.value.unshift(payload)
    writeProjectsToStorage(projects.value)
    syncToServer(payload)
    return payload
  }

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
    const shifted: TranscriptSegment[] = (res.segments || []).map((s) => ({
      id: s.id || uid(),
      start: s.start ?? 0,
      end:   s.end   ?? 0,
      text:  s.text || '',
      speaker:    s.speaker,
      confidence: s.confidence
    }))
    transcript.value = shifted
    return { segments: shifted, text: res.text }
  }

  async function runAnalysis() {
    isAnalyzing.value = true
    try {
      analysis.value = await api.analyze(transcriptText.value)
      if (analysis.value) {
        ttsService.speakAnalysis(analysisVoiceText(analysis.value))
        persistCurrentProject(undefined, undefined, ['AI分析'])
      }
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
      ttsService.speakContent(c.title, contentVoiceText(c))
      persistCurrentProject(undefined, undefined, ['AI内容'])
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

  async function craftVisualPrompt(style: string, customPrompt?: string, type: 'image' | 'video' | 'ppt' | 'audio' = 'image'): Promise<string> {
    const seed = customPrompt || transcriptText.value || 'AI创意设计'
    const positioning = analysis.value?.positioning || ''
    
    const templates = {
      image: [
        '专业AI图像设计，商业级品质',
        style,
        '高级视觉效果，专业构图',
        '高清细节，丰富色彩层次',
        `基于「${seed}」创作`
      ],
      video: [
        '高质量AI视频生成',
        style,
        '流畅的动态效果，专业的画面节奏',
        '高清画质，电影级视觉表现',
        `基于「${seed}」创作视频`
      ],
      ppt: [
        '专业商务PPT演示文稿',
        style,
        '现代简洁设计，专业排版',
        '清晰的数据可视化，专业图表',
        `基于「${seed}」创作演示文稿`
      ],
      audio: [
        '高品质背景音乐',
        style,
        '专业混音，立体声音效',
        '和谐的旋律，适合场景的氛围',
        `基于「${seed}」创作配乐`
      ]
    }
    
    const finalPrompt = [
      ...templates[type],
      positioning ? `核心定位: ${positioning}` : ''
    ].filter(Boolean).join('，')
    
    return finalPrompt
  }

  async function runImages(count = 4, style = 'cinematic neon tech', customPrompt?: string) {
    ensureGenReady()
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt(style, customPrompt, 'image')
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
      ttsService.speakImageComplete()
      persistCurrentProject(undefined, undefined, ['AI图片'])
      return { prompt, images: newImgs }
    } finally {
      isGenerating.value = false
    }
  }

  async function runVideo(opts: { aspectRatio?: string; duration?: number; style?: string; prompt?: string } = {}) {
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt(opts.style || 'cinematic 4k product trailer', opts.prompt, 'video')
      lastPrompt.value = prompt

      let url = ''; let duration = opts.duration || 8
      if (SettingsManager.isConfigured.value) {
        try {
          const r = await generationService.generateVideo({ prompt, aspectRatio: opts.aspectRatio || '16:9', duration })
          url = r.url; duration = r.duration || duration
        } catch (e: any) {
          console.warn('[Project] Tuzi视频生成失败，使用LLM方案:', e?.message)
        }
      }
      const v: GeneratedVideo = {
        id: uid(), prompt, url,
        duration, aspect_ratio: opts.aspectRatio || '16:9',
        title: (analysis.value?.positioning || transcriptText.value).slice(0, 40),
        created_at: Date.now()
      }
      videos.value = [v, ...videos.value]
      ttsService.speakVideoComplete()
      persistCurrentProject(undefined, undefined, ['AI视频'])
      return v
    } finally { isGenerating.value = false }
  }

  async function runPPT(opts: { pages?: number; prompt?: string } = {}) {
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt('专业商务风格', opts.prompt, 'ppt')
      lastPrompt.value = prompt

      let url = ''; let pages = opts.pages || 10
      if (SettingsManager.isConfigured.value) {
        try {
          const r = await generationService.generatePPT({ prompt, pages })
          url = r.url; pages = r.pages || pages
        } catch (e: any) {
          console.warn('[Project] Tuzi PPT生成失败，使用LLM方案:', e?.message)
        }
      }
      if (!url && SettingsManager.isConfigured.value === false) {
        // 无Tuzi API时，用LLM生成markdown大纲
        const raw = await api.chat({
          project_id: currentId.value, history: [],
          message: `请生成一份${pages}页的演示文稿大纲（Markdown格式），主题：${prompt.slice(0, 300)}`
        })
        url = `data:text/markdown;base64,${btoa(unescape(encodeURIComponent(raw.content)))}`
      }
      const p: GeneratedPPT = {
        id: uid(), prompt, url, pages,
        title: (analysis.value?.positioning || 'AI智能演示文稿').slice(0, 40),
        created_at: Date.now()
      }
      ppts.value = [p, ...ppts.value]
      ttsService.speakPPTComplete()
      persistCurrentProject(undefined, undefined, ['AI PPT'])
      return p
    } finally { isGenerating.value = false }
  }

  async function runAudio(opts: { duration?: number; style?: string; prompt?: string } = {}) {
    isGenerating.value = true
    try {
      const prompt = await craftVisualPrompt(opts.style || '电影氛围电子乐', opts.prompt, 'audio')
      lastPrompt.value = prompt

      let url = ''; let duration = opts.duration || 60
      if (SettingsManager.isConfigured.value) {
        try {
          const r = await generationService.generateAudio({ prompt, duration })
          url = r.url; duration = r.duration || duration
        } catch (e: any) {
          console.warn('[Project] Tuzi音频生成失败，使用LLM方案:', e?.message)
        }
      }
      const a: GeneratedAudio = {
        id: uid(), prompt, url, duration,
        title: (analysis.value?.positioning || 'AI智能音乐').slice(0, 40),
        created_at: Date.now()
      }
      audios.value = [a, ...audios.value]
      ttsService.speakAudioComplete()
      persistCurrentProject(undefined, undefined, ['AI音频'])
      return a
    } finally { isGenerating.value = false }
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
    if (reply.content) {
      ttsService.speakChatReply(reply.content)
    }
    return reply
  }

  /* —— 历史 —— */
  async function loadProjects() {
    try {
      // 优先从后端加载
      const serverProjects = await api.projects.list()
      if (serverProjects && Array.isArray(serverProjects) && serverProjects.length > 0) {
        projects.value = serverProjects as Project[]
        writeProjectsToStorage(projects.value)
        return
      }
    } catch { /* 后端不可用，回退本地 */ }
    try {
      projects.value = readProjectsFromStorage()
    } catch { projects.value = [] }
  }

  async function syncToServer(payload: Project) {
    try {
      await api.projects.create(payload)
    } catch { /* 静默失败，本地存储兜底 */ }
  }

  async function saveCurrentAsProject(title: string, summary: string, tags: string[] = []) {
    const cover = images.value[0]?.url || videos.value[0]?.cover
    const now = Date.now()
    const payload: Project = {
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
      created_at: now,
      updated_at: now,
    }

    const existingIndex = projects.value.findIndex((item) => item.id === payload.id)
    if (existingIndex >= 0) {
      projects.value.splice(existingIndex, 1)
    }
    projects.value.unshift(payload)
    writeProjectsToStorage(projects.value)
    syncToServer(payload)
    return payload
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

  async function runAutoPipelineForText(text: string) {
    pipelineStep.value = 'intent'
    pipelineIntents.value = []
    pipelineSummary.value = ''
    startNewSession()
    
    // 设置文本输入
    setTextInput(text)
    
    if (!transcriptText.value) {
      pipelineStep.value = 'idle'
      throw new Error('文本内容为空')
    }

    // Step: 自动管线（意图识别 + 分析 + 内容/图像，后端一并完成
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

    if (result.video) {
      const vid: GeneratedVideo = {
        id: uid(), prompt: result.video.prompt || '',
        url: '', duration: result.video.duration,
        title: result.video.title, created_at: Date.now()
      }
      videos.value = [vid]
    }
    if (result.music) {
      const aud: GeneratedAudio = {
        id: uid(), prompt: result.music.prompt || '',
        url: '', duration: result.music.duration,
        title: result.music.title, created_at: Date.now()
      }
      audios.value = [aud]
    }
    if (result.ppt?.markdown) {
      const p: GeneratedPPT = {
        id: uid(), prompt: transcriptText.value.slice(0, 200),
        url: `data:text/markdown;base64,${btoa(unescape(encodeURIComponent(result.ppt.markdown)))}`,
        pages: result.ppt.pages, title: result.ppt.title, created_at: Date.now()
      }
      ppts.value = [p]
    }

    pipelineElapsed.value = result.elapsed_ms
    pipelineStep.value = 'done'
    ttsService.speak(autoPipelineVoiceText(result), 'pipeline', 'high')
    persistCurrentProject(undefined, undefined, ['自动管线'])

    return result
  }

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

    if (result.video) {
      const vid: GeneratedVideo = {
        id: uid(), prompt: result.video.prompt || '',
        url: '', duration: result.video.duration,
        title: result.video.title, created_at: Date.now()
      }
      videos.value = [vid]
    }
    if (result.music) {
      const aud: GeneratedAudio = {
        id: uid(), prompt: result.music.prompt || '',
        url: '', duration: result.music.duration,
        title: result.music.title, created_at: Date.now()
      }
      audios.value = [aud]
    }
    if (result.ppt?.markdown) {
      const p: GeneratedPPT = {
        id: uid(), prompt: transcriptText.value.slice(0, 200),
        url: `data:text/markdown;base64,${btoa(unescape(encodeURIComponent(result.ppt.markdown)))}`,
        pages: result.ppt.pages, title: result.ppt.title, created_at: Date.now()
      }
      ppts.value = [p]
    }

    pipelineElapsed.value = result.elapsed_ms
    pipelineStep.value = 'done'
    ttsService.speak(autoPipelineVoiceText(result), 'pipeline', 'high')
    persistCurrentProject(undefined, undefined, ['自动管线'])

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
    runAutoPipeline, runAutoPipelineForText,
  }
})
