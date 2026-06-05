<template>
  <view class="page">
    <AuroraBg />
    <view class="content">
      <!-- NavBar -->
      <NavBar title="AI 创作输入">
        <template #right>
          <view v-if="inputTab === 'voice'" class="mode-toggle-group">
            <!-- BLE 子模式切换（BLE 模式下显示） -->
            <view v-if="mode === 'ble'" class="mode-toggle sub-toggle" @tap="toggleBleSubMode">
              <text class="mode-toggle__txt">{{ bleSubMode === 'auto' ? '自动' : '手动' }}</text>
              <view class="mode-toggle__dot" :class="{ active: bleSubMode === 'auto' }" />
            </view>
            <!-- BLE/麦克风 主模式切换 -->
            <view class="mode-toggle" @tap="toggleMode">
              <view class="mode-toggle__dot" :class="{ ble: mode === 'ble' }" />
              <text class="mode-toggle__txt">{{ mode === 'ble' ? 'BLE' : '麦克风' }}</text>
            </view>
          </view>
        </template>
      </NavBar>

      <!-- ===== INPUT MODE TABS ===== -->
      <view class="tabs">
        <view class="tabs__item" :class="{ active: inputTab === 'voice' }" @tap="inputTab = 'voice'">
          <text class="tabs__icon">🎙</text>
          <text class="tabs__label">语音输入</text>
        </view>
        <view class="tabs__item" :class="{ active: inputTab === 'text' }" @tap="inputTab = 'text'">
          <text class="tabs__icon">✍️</text>
          <text class="tabs__label">文字输入</text>
        </view>
      </view>

      <!-- ===== VOICE RECORDING ===== -->
      <view v-if="inputTab === 'voice'" class="voice-tab">
        <!-- Device Status Strip (BLE mode only) -->
        <view v-if="mode === 'ble'" class="device-strip" @tap="deviceSheetOpen = true">
          <view class="device-strip__dot" :class="dotClass" />
          <text class="device-strip__text">{{ deviceLabel }}</text>
          <text class="device-strip__arrow">›</text>
        </view>

      <!-- H5 Warning -->
      <view v-if="mode === 'ble' && !bleSupported" class="h5-warn">
        <text>BLE 仅在 App 端可用。当前为网页端，请切换到麦克风模式。</text>
      </view>

      <!-- Main Recording Area -->
      <view class="main">
        <view class="orb-wrap">
          <AIOrb :size="280" :pulse="bleAwakened" :glow-color="bleAwakened ? '#F8B4C8' : undefined" />
        </view>

        <!-- 唤醒词状态指示灯（BLE 自动模式） -->
        <view v-if="mode === 'ble' && bleSubMode === 'auto'" class="wake-status">
          <view class="wake-status__ring" :class="{ active: bleAwakened, listening: bleVoiceActive && !bleAwakened }">
            <view class="wake-status__core" />
          </view>
          <text class="wake-status__text">
            <template v-if="!bleVoiceActive">待连接设备</template>
            <template v-else-if="bleAwakened">小狐已唤醒，正在听…</template>
            <template v-else>小狐待命中，自动收音</template>
          </text>
        </view>

        <WaveBars v-if="bleSubMode !== 'auto' || isRecording" :active="isRecording" :level="level" :count="24" />

        <view class="timer">
          <text class="timer__val">{{ formatTime(seconds) }}</text>
          <text class="timer__label" v-if="isRecording">
            {{ recordingLabel }}
          </text>
          <text class="timer__label" v-else-if="mode === 'ble' && bleSubMode === 'auto' && bleVoiceActive">
            {{ bleSegmentHint }}
          </text>
        </view>

        <!-- BLE Scene Selector -->
        <view v-if="mode === 'ble' && bleSubMode === 'manual' && !isRecording" class="scene">
          <view
            v-for="s in scenes"
            :key="s.key"
            class="scene__chip"
            :class="{ active: scene === s.key }"
            @tap="scene = s.key"
          >{{ s.label }}</view>
        </view>

        <!-- BLE Metrics (during recording) -->
        <view v-if="mode === 'ble' && isRecording && ble.state.progress" class="metrics">
          <view class="metrics__item">
            <text class="metrics__val">{{ ble.state.progress.frameCount }}</text>
            <text class="metrics__label">帧数</text>
          </view>
          <view class="metrics__item">
            <text class="metrics__val">{{ formatMs(ble.state.progress.durationMs) }}</text>
            <text class="metrics__label">时长</text>
          </view>
          <view class="metrics__item">
            <text class="metrics__val">{{ ble.state.progress.lostFrames }}</text>
            <text class="metrics__label">丢帧</text>
          </view>
        </view>

        <!-- Live Transcription -->
        <GlassCard v-if="liveText" class="live">
          <text class="live__txt">{{ liveText }}</text>
        </GlassCard>
      </view>

      <!-- Controls -->
      <view class="controls">
        <!-- BLE 自动模式：仅显示停止监听 -->
        <view v-if="mode === 'ble' && bleSubMode === 'auto'" class="controls__row">
          <GradientButton v-if="!bleVoiceActive" block :disabled="!ble.state.connected" @tap="startBleAuto">
            开始自动收音
          </GradientButton>
          <view v-else class="controls__stop-listening em-touch" @tap="stopBleAuto">
            <text>⏹ 停止监听</text>
          </view>
        </view>

        <!-- 手动模式（BLE 手动 / 麦克风） -->
        <template v-else>
          <view v-if="!isRecording" class="controls__row">
            <GradientButton block :disabled="!canRecord" @tap="start">
              开始录音
            </GradientButton>
          </view>
          <view v-else class="controls__row controls__row--active">
            <view class="controls__cancel" @tap="cancel">取消</view>
            <view class="controls__stop" @tap="done">
              <view class="controls__stop-inner" />
            </view>
            <view class="controls__done" @tap="done">完成</view>
          </view>
        </template>
      </view>
      </view>

      <!-- ===== TEXT INPUT ===== -->
      <view v-if="inputTab === 'text'" class="text-tab">
        <GlassCard class="text-tab__card">
          <textarea
            class="text-tab__input"
            v-model="textInput"
            placeholder="输入你的想法或内容…"
            placeholder-class="text-tab__ph"
            maxlength="5000"
            auto-height
          />
          <view class="text-tab__footer">
            <text class="text-tab__count">{{ textInput.length }} / 5000</text>
            <view class="text-tab__actions">
              <GradientButton
                :disabled="!textInput.trim()"
                block
                @tap="submitTextInput"
              >
                开始创作
              </GradientButton>
            </view>
          </view>
        </GlassCard>
      </view>

      <!-- ===== 自动管线进度 ===== -->
      <view v-if="status === 'processing'" class="pipeline-overlay">
        <view class="pipeline-card em-fade-up">
          <AILoader />
          <text class="pipeline-title">{{ pipelineTitle }}</text>

          <view class="pipeline-steps">
            <view
              v-for="step in pipelineSteps"
              :key="step.key"
              class="pipeline-step"
              :class="{ active: step.status === 'active', done: step.status === 'done' }"
            >
              <view class="pipeline-step__dot">
                <text v-if="step.status === 'done'">✓</text>
                <text v-else-if="step.status === 'active'" class="pulse-dot" />
                <text v-else>{{ step.num }}</text>
              </view>
              <view class="pipeline-step__body">
                <text class="pipeline-step__label">{{ step.label }}</text>
                <text class="pipeline-step__desc">{{ step.desc }}</text>
              </view>
            </view>
          </view>

          <!-- 意图 -> 动作实时反馈 -->
          <view v-if="liveIntents.length > 0 && project.pipelineStep !== 'done'" class="pipeline-intents">
            <text class="pipeline-intents__title">检测到意图</text>
            <view class="pipeline-intents__list">
              <view v-for="intent in liveIntents" :key="intent.key" class="pipeline-intent-chip" :class="'intent-' + intent.key">
                <text class="pipeline-intent-chip__icon">{{ intent.icon }}</text>
                <text class="pipeline-intent-chip__label">{{ intent.label }}</text>
              </view>
            </view>
          </view>

          <view v-if="project.pipelineStep === 'done'" class="pipeline-done">
            <text class="pipeline-done__icon">✦</text>
            <text class="pipeline-done__title">全部完成！</text>
            <text class="pipeline-done__summary">{{ pipelineSummaryText }}</text>

            <!-- 意图 -> 产出映射 -->
            <view class="pipeline-results">
              <view v-for="item in pipelineResultItems" :key="item.key" class="pipeline-result-item em-fade-up">
                <view class="pipeline-result-item__icon">{{ item.icon }}</view>
                <view class="pipeline-result-item__body">
                  <text class="pipeline-result-item__label">{{ item.label }}</text>
                  <text class="pipeline-result-item__desc">{{ item.desc }}</text>
                </view>
                <text class="pipeline-result-item__badge" v-if="item.count > 0">{{ item.count }}</text>
              </view>
            </view>

            <text class="pipeline-done__time">耗时 {{ (project.pipelineElapsed / 1000).toFixed(1) }} 秒</text>
            <GradientButton block @tap="goWorkspace">查看结果 →</GradientButton>
          </view>
        </view>
      </view>

      <!-- Device Sheet -->
      <DeviceSheet :visible="deviceSheetOpen" @close="deviceSheetOpen = false" />
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import AIOrb from '@/components/AIOrb.vue'
import WaveBars from '@/components/WaveBars.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import DeviceSheet from '@/components/DeviceSheet.vue'
import AILoader from '@/components/AILoader.vue'
import { bleManager } from '@/services/ble'
import { getBleVoiceService, destroyBleVoiceService, type BleVoiceCallbacks } from '@/services/ble/ble-voice'
import { Recorder, precheckMic } from '@/utils/recorder'
import { StreamRecorder } from '@/utils/stream-recorder'
import { useProjectStore } from '@/stores/project'
import { formatTime } from '@/utils/format'
import { initNetworkMonitor, warnIfSlow } from '@/utils/network'

initNetworkMonitor()

const project = useProjectStore()
const ble = bleManager
const bleSupported = ble.isSupported

type Mode = 'ble' | 'mic'
type Status = 'idle' | 'recording' | 'processing'
type BleScene = 'personal' | 'call' | 'media' | 'ambient'
type BleSubMode = 'manual' | 'auto'

const mode = ref<Mode>('mic')
const bleSubMode = ref<BleSubMode>('auto')
const inputTab = ref<'voice' | 'text'>('voice')
const status = ref<Status>('idle')
const seconds = ref(0)
const level = ref(0.3)
const liveText = ref('')
const textInput = ref('')
const scene = ref<BleScene>('personal')
const deviceSheetOpen = ref(false)

// BLE 自动模式状态
const bleVoiceActive = ref(false)
const bleAwakened = ref(false)
const bleSegmentHint = ref('')
let bleVoiceInstance: ReturnType<typeof getBleVoiceService> | null = null

// ── 防抖锁：防止疯狂点击 ──
let actionLock = false
// ── 管线超时定时器 ──
let pipelineTimer: ReturnType<typeof setTimeout> | null = null

const scenes = [
  { key: 'personal' as const, label: '个人' },
  { key: 'call' as const, label: '通话' },
  { key: 'media' as const, label: '媒体' },
  { key: 'ambient' as const, label: '环境' }
]

let tick: ReturnType<typeof setInterval> | null = null
let micRecorder: Recorder | null = null
let streamRecorder: StreamRecorder | null = null
let _navigatedAway = false  // 页面跳转标记，防止异步回调在离开后触发

const isRecording = computed(() => status.value === 'recording')

const recordingLabel = computed(() => {
  if (mode.value === 'ble') {
    if (bleSubMode.value === 'auto') return 'BLE 收音中'
    return 'BLE 录音中'
  }
  return '麦克风录音中'
})

// ── 管线步骤 ──
type StepStatus = 'pending' | 'active' | 'done'
interface PipelineStepUI { key: string; num: number; label: string; desc: string; status: StepStatus }

const intentMeta: Record<string, { icon: string; label: string; actionLabel: string; stepDesc: string }> = {
  blog:     { icon: '📝', label: '博客创作',  actionLabel: '为你撰写博客…',   stepDesc: '创作博客文章' },
  analysis: { icon: '📊', label: '可行性分析', actionLabel: '深度分析中…',       stepDesc: '评估方案可行性' },
  image:    { icon: '🎨', label: '图像生成',  actionLabel: '为你生成创意图片…', stepDesc: '生成创意图像' },
  video:    { icon: '🎬', label: '视频创作',  actionLabel: '为你生成视频…',     stepDesc: '生成创意视频' },
  music:    { icon: '🎵', label: '音乐创作',  actionLabel: '为你生成音乐…',     stepDesc: '生成背景音乐' },
  ppt:      { icon: '📊', label: 'PPT 生成',  actionLabel: '为你生成演示文稿…', stepDesc: '生成演示文稿' },
}

// 动态管线标题（随步骤变化）
const pipelineTitle = computed(() => {
  const step = project.pipelineStep
  if (step === 'transcribing') return '正在转写语音…'
  if (step === 'intent') return '分析你的意图…'
  if (step === 'analyzing') return '深度分析中…'
  if (step === 'generating') return '生成内容中…'
  if (step === 'done') return ''
  return 'AI 正在为你工作…'
})

// 实时意图反馈（在 pipeline 完成前展示）
interface LiveIntent { key: string; icon: string; label: string }
const liveIntents = computed<LiveIntent[]>(() => {
  const intents = project.pipelineIntents
  if (!intents || !Array.isArray(intents)) return []
  return intents.map((k) => ({
    key: k,
    icon: intentMeta[k]?.icon || '🔍',
    label: intentMeta[k]?.label || k,
  }))
})

// 完成后的意图→产出总结
const pipelineSummaryText = computed(() => {
  const intents = project.pipelineIntents
  if (!intents || !Array.isArray(intents) || intents.length === 0) return 'AI 已处理完成'
  const labels = intents.map(k => intentMeta[k]?.label || k)
  return `识别意图：${labels.join('、')}，已自动为你完成。`
})

// 意图→产出映射项
interface PipelineResultItem { key: string; icon: string; label: string; desc: string; count: number }
const pipelineResultItems = computed<PipelineResultItem[]>(() => {
  const items: PipelineResultItem[] = []
  const intents = project.pipelineIntents
  if (!intents || !Array.isArray(intents)) return items
  for (const k of intents) {
    const meta = intentMeta[k]
    if (!meta) continue
    let desc = ''
    let count = 0
    if (k === 'blog') {
      count = project.contents.length
      desc = count > 0 ? `已生成 ${count} 篇内容` : '内容正在准备中'
    } else if (k === 'analysis') {
      count = project.analysis ? 1 : 0
      desc = count > 0 ? '可行性分析报告已完成' : '分析正在进行中'
    } else if (k === 'image') {
      count = project.images.length
      desc = count > 0 ? `已生成 ${count} 张图像` : '图像生成中…'
    } else if (k === 'video') {
      count = project.videos.length
      desc = count > 0 ? `已生成 ${count} 个视频` : '视频方案已生成'
    } else if (k === 'music') {
      count = project.audios.length
      desc = count > 0 ? `已生成 ${count} 个音频` : '音乐方案已生成'
    } else if (k === 'ppt') {
      count = project.ppts.length
      desc = count > 0 ? `已生成 ${count} 个文稿` : 'PPT大纲已生成'
    }
    items.push({ key: k, icon: meta.icon, label: meta.label, desc, count })
  }
  return items
})

const pipelineSteps = computed<PipelineStepUI[]>(() => {
  const step = project.pipelineStep
  const intents = project.pipelineIntents
  // 根据意图动态调整步骤描述
  const genLabel = intents && Array.isArray(intents) && intents.length > 0
    ? intents.map(k => intentMeta[k]?.label || k).join('+')
    : '创作博客/图片'
  const steps: PipelineStepUI[] = [
    { key: 'transcribe', num: 1, label: '语音转写', desc: '将录音转为文字', status: 'pending' },
    { key: 'intent',     num: 2, label: '意图识别', desc: '分析你想做什么', status: 'pending' },
    { key: 'analyze',    num: 3, label: '深度分析', desc: '评估想法可行性', status: 'pending' },
    { key: 'generate',   num: 4, label: '内容生成', desc: genLabel, status: 'pending' },
  ]
  const order = ['idle', 'transcribing', 'intent', 'analyzing', 'generating', 'done']
  const idx = order.indexOf(step)
  for (let i = 0; i < steps.length; i++) {
    if (i < idx) steps[i].status = 'done'
    else if (i === idx && step !== 'done') steps[i].status = 'active'
    else if (step === 'done') steps[i].status = 'done'
  }
  return steps
})

// ── 音效系统 ──
function playSound(name: string) {
  // #ifdef H5
  return
  // #endif

  try {
    const innerAudio = uni.createInnerAudioContext()
    innerAudio.src = `/static/${name}`
    const destroy = () => {
      try { innerAudio.destroy() } catch {}
    }
    innerAudio.onEnded(destroy)
    innerAudio.onError(destroy)
    const playResult = innerAudio.play() as unknown
    if (playResult && typeof (playResult as Promise<void>).catch === 'function') {
      ;(playResult as Promise<void>).catch(destroy)
    }
  } catch {
    // 播放失败静默，不影响主流程
  }
}

function playCompletionSound() {
  playSound('任务完成.wav')
}
function playStartSound() {
  playSound('开始.wav')
}
function playStopSound() {
  playSound('结束.wav')
}

function goWorkspace() {
  smartNavigate()
}

function smartNavigate() {
  const intents = project.pipelineIntents
  if (intents && Array.isArray(intents) && intents.length > 0) {
    const tabMap: Record<string, string> = {
      video: 'video', music: 'audio', ppt: 'ppt',
      image: 'image', blog: 'content', analysis: 'analysis',
    }
    for (const intent of intents) {
      const tab = tabMap[intent]
      if (tab) {
        uni.navigateTo({ url: `/pages/workspace/index?tab=${tab}` })
        return
      }
    }
  }
  uni.navigateTo({ url: '/pages/workspace/index?tab=analysis' })
}

function startTimer() {
  stopTimer()
  seconds.value = 0
  tick = setInterval(() => { seconds.value++ }, 1000)
}

function stopTimer() {
  if (tick != null) { clearInterval(tick); tick = null }
}

const canRecord = computed(() => {
  if (mode.value === 'ble') return ble.state.connected && ble.state.channelsReady
  return true
})

const dotClass = computed(() => {
  if (ble.state.connected) return 'connected'
  if (ble.state.scanning) return 'scanning'
  return 'disconnected'
})

const deviceLabel = computed(() => {
  if (ble.state.connected) {
    const bat = ble.state.battery != null ? ` · ${ble.state.battery}%` : ''
    return `${ble.state.device?.name || '设备'}${bat} · 已连接`
  }
  if (ble.state.scanning) return '正在扫描…'
  return '未连接设备，点击管理'
})

function toggleMode() {
  if (isRecording.value) return
  if (bleVoiceActive.value) { stopBleAuto() }
  mode.value = mode.value === 'ble' ? 'mic' : 'ble'
  // 切换到 BLE 自动模式时，如果已连接则自动启动
  if (mode.value === 'ble' && bleSubMode.value === 'auto' && ble.state.connected) {
    setTimeout(() => startBleAuto(), 500)
  }
}

function toggleBleSubMode() {
  if (isRecording.value || bleVoiceActive.value) return
  bleSubMode.value = bleSubMode.value === 'auto' ? 'manual' : 'auto'
}

// ═══════════════════════════════════════════
//  BLE 自动收音 + 唤醒词 + 意图执行
// ═══════════════════════════════════════════

function startBleAuto() {
  if (bleVoiceActive.value) return
  if (!ble.state.connected) {
    uni.showToast({ icon: 'none', title: '请先连接 BLE 设备' })
    deviceSheetOpen.value = true
    return
  }
  bleVoiceActive.value = true
  bleAwakened.value = false
  bleSegmentHint.value = '正在初始化…'
  liveText.value = ''

  const callbacks: BleVoiceCallbacks = {
    onSessionStart: () => {
      bleSegmentHint.value = '自动收音中…'
    },
    onTranscription: (segment, full) => {
      liveText.value = full
      bleSegmentHint.value = `已转写 ${full.length} 字`
    },
    onWake: () => {
      bleAwakened.value = true
      bleSegmentHint.value = '小狐已唤醒！正在听指令…'
      playStartSound()
    },
    onCommand: (text) => {
      bleSegmentHint.value = `收到指令：${text.slice(0, 30)}…`
      liveText.value = `[指令] ${text}`
      // 进入处理状态
      status.value = 'processing'
      startTimer()
    },
    onError: (msg) => {
      uni.showToast({ title: msg, icon: 'none' })
    },
    onDone: (result) => {
      stopTimer()
      clearPipelineTimeout()
      status.value = 'idle'
      bleAwakened.value = false
      bleSegmentHint.value = '任务完成！'
      playCompletionSound()

      // 显示结果提示
      const labels = result.intents.map(k => intentMeta[k]?.label || k).join('、')
      uni.showToast({
        title: `已完成：${labels}（${result.imagesCount} 张图）`,
        icon: 'none',
        duration: 2500,
      })

      setTimeout(() => {
        if (!_navigatedAway) {
          uni.navigateTo({ url: '/pages/workspace/index' })
        }
      }, 1500)
    },
    onSessionStop: () => {
      bleVoiceActive.value = false
      bleAwakened.value = false
      bleSegmentHint.value = ''
    },
  }

  bleVoiceInstance = getBleVoiceService({
    segmentDurationMs: 4000,
    scene: scene.value,
  }, callbacks)
  bleVoiceInstance.startSession()
}

function stopBleAuto() {
  bleVoiceInstance?.stopSession().then(() => {
    bleVoiceActive.value = false
    bleAwakened.value = false
    bleSegmentHint.value = ''
  })
}

async function cleanupBleVoice() {
  if (bleVoiceInstance) {
    await bleVoiceInstance.stopSession()
    destroyBleVoiceService()
    bleVoiceInstance = null
  }
  bleVoiceActive.value = false
  bleAwakened.value = false
  bleSegmentHint.value = ''
}

function formatMs(ms: number): string {
  const s = Math.floor(ms / 1000)
  return formatTime(s)
}

async function start() {
  // 防抖：防止疯狂点击
  if (actionLock) return
  actionLock = true
  try {
    warnIfSlow()
    if (mode.value === 'ble') await startBle()
    else await startMic()
  } finally {
    actionLock = false
  }
}

async function startBle() {
  if (!ble.state.connected) {
    uni.showToast({ icon: 'none', title: '请先连接 BLE 设备' })
    deviceSheetOpen.value = true
    return
  }
  try {
    project.startNewSession()
    liveText.value = ''
    status.value = 'recording'
    startTimer()
    playStartSound()
    await ble.startRecording(scene.value)
  } catch (e: any) {
    console.error('[EchoMuse] BLE 录音启动失败:', e?.message)
    stopTimer()
    status.value = 'idle'
    // 自动降级到麦克风模式
    uni.showModal({
      title: 'BLE 录音失败',
      content: `BLE 设备无法启动录音：${e?.message || '未知错误'}\n\n是否自动切换到麦克风模式？`,
      confirmText: '切换',
      success(res) {
        if (res.confirm) {
          mode.value = 'mic'
          // 自动开始麦克风录音
          setTimeout(() => start(), 400)
        }
      },
    })
  }
}

async function startMic() {
  const pre = await precheckMic()
  if (!pre.ok) {
    uni.showModal({ title: '无法录音', content: pre.message || '麦克风不可用', showCancel: false })
    return
  }
  project.startNewSession()
  liveText.value = ''
  status.value = 'recording'
  startTimer()
  playStartSound()

  // 使用实时流式 ASR（替代旧的文件上传方案）
  streamRecorder = new StreamRecorder({
    onPartial: (text) => {
      liveText.value = text
    },
    onStatus: (msg) => {
      level.value = msg === '正在听...' ? 0.5 : 0.3
    },
    onError: (msg) => uni.showToast({ icon: 'none', title: msg }),
  })
  try {
    await streamRecorder.start()
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '麦克风启动失败' })
    status.value = 'idle'
    stopTimer()
  }
}

async function done() {
  if (status.value !== 'recording' || actionLock) return
  actionLock = true
  status.value = 'processing'
  stopTimer()
  playStopSound()

  // 管线整体超时：90 秒后强制退出
  pipelineTimer = setTimeout(() => {
    if (status.value === 'processing') {
      status.value = 'idle'
      actionLock = false
      pipelineTimer = null
      uni.showToast({ title: '处理超时，请检查网络后重试', icon: 'none', duration: 3000 })
    }
  }, 90000)

  try {
    let filePath = ''

    if (mode.value === 'ble') {
      // BLE 模式：先检查是否确实在录音
      // 如果 BLE 启动录音失败过，这里 stopRecording 会崩溃
      try {
        const result = await ble.stopRecording('wav')
        filePath = result.filePath || ''
      } catch (bleErr: any) {
        console.error('[EchoMuse] BLE 停止录音失败:', bleErr?.message)
        // BLE 录音根本没开始 → 降级为麦克风模式提示
        clearPipelineTimeout()
        status.value = 'idle'
        actionLock = false
        uni.showModal({
          title: 'BLE 录音异常',
          content: 'BLE 录音未启动或已中断。建议切换到麦克风模式重试。',
          confirmText: '切换麦克风',
          success(res) {
            if (res.confirm) {
              mode.value = 'mic'
            }
          },
        })
        return
      }
    } else {
      // 麦克风模式：停止流式录音，获取最终文本
      if (streamRecorder) {
        const finalText = await streamRecorder.stop()
        streamRecorder = null
        if (finalText.trim()) {
          project.setTextInput(finalText.trim())
        }
      } else {
        // 回退到旧的 Recorder（如果 StreamRecorder 初始化失败）
        filePath = await new Promise<string>((resolve) => {
          if (!micRecorder) return resolve('')
          micRecorder.onStop = (fp) => resolve(fp)
          micRecorder.stop()
          setTimeout(() => resolve(''), 8000)
        })
        micRecorder = null
      }
    }

    clearPipelineTimeout()

    // 使用实时转写文本直接进入管线
    if (project.transcriptText && project.transcriptText.trim()) {
      pipelineTimer = setTimeout(() => {
        if (status.value === 'processing') {
          status.value = 'idle'
          actionLock = false
          pipelineTimer = null
          uni.showToast({ title: 'AI 处理超时，请检查后端运行状态', icon: 'none', duration: 3000 })
        }
      }, 120000)
      await project.runAutoPipelineForText(project.transcriptText)
    } else if (filePath) {
      pipelineTimer = setTimeout(() => {
        if (status.value === 'processing') {
          status.value = 'idle'
          actionLock = false
          pipelineTimer = null
          uni.showToast({ title: 'AI 处理超时，请检查后端运行状态', icon: 'none', duration: 3000 })
        }
      }, 120000)
      await project.runAutoPipeline(filePath)
    } else {
      status.value = 'idle'
      actionLock = false
      uni.showToast({ title: '未识别到语音内容，请重试', icon: 'none', duration: 2500 })
      return
    }

    clearPipelineTimeout()

    // 页面可能已被离开
    if (_navigatedAway) { actionLock = false; return }

    // 全部完成：播放音效 + 跳转
    playCompletionSound()
    status.value = 'idle'
    actionLock = false

    setTimeout(() => {
      if (!_navigatedAway) {
        smartNavigate()
      }
    }, 1500)   // 给用户 1.5s 看到 "全部完成"

  } catch (e: any) {
    clearPipelineTimeout()
    if (_navigatedAway) { actionLock = false; return }
    status.value = 'idle'
    actionLock = false
    uni.showToast({
      title: e?.message || '处理失败，请检查网络和 API 配置',
      icon: 'none',
      duration: 3000,
    })
    console.error('[EchoMuse] 自动管线失败:', e)
  }
}

function clearPipelineTimeout() {
  if (pipelineTimer != null) {
    clearTimeout(pipelineTimer)
    pipelineTimer = null
  }
}

function cancel() {
  stopTimer()
  clearPipelineTimeout()
  if (mode.value === 'ble') ble.stopRecording('wav').catch(() => {})
  else { streamRecorder?.destroy(); streamRecorder = null; micRecorder?.stop(); micRecorder = null }
  status.value = 'idle'
  seconds.value = 0
  liveText.value = ''
}

async function submitTextInput() {
  if (actionLock || !textInput.value.trim()) return
  actionLock = true
  status.value = 'processing'

  // 管线整体超时：120 秒后强制退出
  pipelineTimer = setTimeout(() => {
    if (status.value === 'processing') {
      status.value = 'idle'
      actionLock = false
      pipelineTimer = null
      uni.showToast({ title: 'AI 处理超时，请检查后端运行状态', icon: 'none', duration: 3000 })
    }
  }, 120000)

  try {
    // 启动文字输入的自动管线
    await project.runAutoPipelineForText(textInput.value)

    clearPipelineTimeout()

    // 页面可能已被离开
    if (_navigatedAway) { actionLock = false; return }

    // 全部完成：播放音效 + 跳转
    playCompletionSound()
    status.value = 'idle'
    actionLock = false

    setTimeout(() => {
      if (!_navigatedAway) {
        uni.navigateTo({ url: '/pages/workspace/index' })
      }
    }, 1500)

  } catch (e: any) {
    clearPipelineTimeout()
    if (_navigatedAway) { actionLock = false; return }
    status.value = 'idle'
    actionLock = false
    uni.showToast({
      title: e?.message || '处理失败，请检查网络和 API 配置',
      icon: 'none',
      duration: 3000,
    })
    console.error('[EchoMuse] 文字输入自动管线失败:', e)
  }
}

onUnmounted(() => {
  _navigatedAway = true
  stopTimer()
  clearPipelineTimeout()
  streamRecorder?.destroy()
  streamRecorder = null
  micRecorder?.stop()
  cleanupBleVoice()
  actionLock = false
})
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; display: flex; flex-direction: column; min-height: 100vh; padding-bottom: 60rpx; }

/* Tabs */
.tabs {
  display: flex; gap: 12rpx; margin: 20rpx 32rpx 0; padding: 6rpx;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  border-radius: $em-r-lg;
}
.tabs__item {
  flex: 1; display: flex; flex-direction: column; align-items: center; gap: 8rpx;
  padding: 20rpx 12rpx; border-radius: $em-r-md;
  transition: all 0.2s; cursor: pointer;
}
.tabs__item:active { background: rgba(255,255,255,0.04); }
.tabs__item.active {
  background: $em-grad-primary;
  box-shadow: 0 6rpx 20rpx rgba(91,124,255,0.35);
}
.tabs__icon { font-size: 32rpx; }
.tabs__label {
  font-size: 24rpx; color: $em-fg-2; font-weight: 600;
}
.tabs__item.active .tabs__label { color: #fff; }

/* Mode Toggle */
.mode-toggle-group {
  display: flex; align-items: center; gap: 10rpx;
}
.mode-toggle {
  display: flex; align-items: center; gap: 10rpx;
  padding: 10rpx 18rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
}
.sub-toggle {
  padding: 8rpx 14rpx; gap: 6rpx; font-size: 20rpx;
}
.mode-toggle__dot { width: 14rpx; height: 14rpx; border-radius: 50%; background: $em-fg-3; transition: all 0.2s; }
.mode-toggle__dot.ble { background: $em-accent-cyan; box-shadow: 0 0 10rpx rgba(56,189,248,0.5); }
.mode-toggle__dot.active { background: #6EE7B7; box-shadow: 0 0 10rpx rgba(110,231,183,0.5); }
.mode-toggle__txt { font-size: 22rpx; color: $em-fg-1; font-weight: 600; }

/* Device Strip */
.device-strip {
  display: flex; align-items: center; gap: 14rpx;
  margin: 8rpx 32rpx 0; padding: 18rpx 24rpx;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  border-radius: $em-r-md; transition: all 0.2s;
}
.device-strip:active { background: rgba(255,255,255,0.06); border-color: $em-line-strong; }
.device-strip__dot { width: 16rpx; height: 16rpx; border-radius: 50%; flex-shrink: 0; }
.device-strip__dot.connected { background: $em-success; box-shadow: 0 0 12rpx rgba(52,211,153,0.5); }
.device-strip__dot.scanning { background: $em-accent-cyan; animation: pulse 1.2s infinite; }
.device-strip__dot.disconnected { background: $em-fg-4; }
@keyframes pulse { 0%,100% { opacity: 1 } 50% { opacity: 0.4 } }
.device-strip__text { flex: 1; font-size: 24rpx; color: $em-fg-2; }
.device-strip__arrow { font-size: 28rpx; color: $em-fg-3; }

/* H5 Warning */
.h5-warn {
  margin: 12rpx 32rpx 0; padding: 18rpx 24rpx;
  background: rgba(251,191,36,0.08); border: 1rpx solid rgba(251,191,36,0.2);
  border-radius: $em-r-md; font-size: 24rpx; color: $em-fg-2;
}

/* Main */
.main { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 0 32rpx; gap: 28rpx; }
.orb-wrap { margin-bottom: 12rpx; }

/* ── 唤醒词状态指示灯 ── */
.wake-status {
  display: flex; align-items: center; gap: 16rpx;
  padding: 10rpx 24rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
}
.wake-status__ring {
  width: 40rpx; height: 40rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  border: 2rpx solid $em-line-strong; flex-shrink: 0;
  transition: all 0.3s ease;
}
.wake-status__ring.listening {
  border-color: rgba(110,231,183,0.5);
  animation: wake-ring-pulse 2s ease-in-out infinite;
}
@keyframes wake-ring-pulse {
  0%, 100% { box-shadow: 0 0 6rpx rgba(110,231,183,0.2); }
  50% { box-shadow: 0 0 18rpx rgba(110,231,183,0.4); }
}
.wake-status__ring.active {
  border-color: rgba(248,180,200,0.7);
  animation: wake-active-pulse 0.8s ease-in-out infinite;
  box-shadow: 0 0 24rpx rgba(248,180,200,0.5);
}
@keyframes wake-active-pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.08); }
}
.wake-status__core {
  width: 16rpx; height: 16rpx; border-radius: 50%;
  background: $em-fg-3; transition: background 0.3s;
}
.wake-status__ring.listening .wake-status__core { background: #6EE7B7; }
.wake-status__ring.active .wake-status__core { background: #F8B4C8; }
.wake-status__text {
  font-size: 24rpx; color: $em-fg-2; transition: color 0.3s;
}
.wake-status__ring.active ~ .wake-status__text { color: #F8B4C8; font-weight: 600; }
.timer { text-align: center; }
.timer__val { display: block; font-size: 72rpx; font-weight: 200; color: $em-fg-1; font-variant-numeric: tabular-nums; letter-spacing: 4rpx; }
.timer__label { display: block; font-size: 22rpx; color: $em-fg-3; margin-top: 8rpx; }

/* Scene Selector */
.scene { display: flex; gap: 12rpx; flex-wrap: wrap; justify-content: center; }
.scene__chip {
  padding: 12rpx 24rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line;
  font-size: 24rpx; color: $em-fg-2; transition: all 0.18s;
}
.scene__chip.active {
  background: $em-grad-primary; border-color: transparent; color: #fff;
  box-shadow: 0 4rpx 16rpx rgba(91,124,255,0.3);
}

/* BLE Metrics */
.metrics { display: flex; gap: 24rpx; }
.metrics__item { text-align: center; padding: 12rpx 20rpx; background: rgba(255,255,255,0.03); border: 1rpx solid $em-line; border-radius: $em-r-sm; }
.metrics__val { display: block; font-size: 28rpx; font-weight: 700; color: $em-fg-1; font-variant-numeric: tabular-nums; }
.metrics__label { display: block; font-size: 20rpx; color: $em-fg-3; margin-top: 4rpx; }

/* Live Text */
.live { max-height: 200rpx; overflow-y: auto; width: 100%; }
.live__txt { font-size: 26rpx; color: $em-fg-1; line-height: 1.6; }

/* Controls */
.controls { padding: 0 32rpx; }
.controls__row { display: flex; align-items: center; justify-content: center; gap: 48rpx; }
.controls__row--active { padding: 24rpx 0; }
.controls__cancel, .controls__done {
  font-size: 26rpx; color: $em-fg-2; padding: 16rpx 32rpx;
  border-radius: $em-r-pill; background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
}
.controls__stop {
  width: 120rpx; height: 120rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: rgba(248,113,113,0.12); border: 3rpx solid rgba(248,113,113,0.5);
}
.controls__stop-inner {
  width: 44rpx; height: 44rpx; border-radius: 8rpx;
  background: $em-danger; box-shadow: 0 0 20rpx rgba(248,113,113,0.5);
}
.controls__stop-listening {
  padding: 16rpx 40rpx; border-radius: $em-r-pill;
  background: rgba(248,113,113,0.12); border: 1rpx solid rgba(248,113,113,0.35);
  font-size: 26rpx; color: rgba(248,113,113,0.9); font-weight: 600;
  text-align: center;
}

/* Input Tabs */
.input-tabs {
  display: flex; gap: 12rpx; padding: 12rpx 32rpx 0;
}
.input-tabs__item {
  flex: 1; display: flex; align-items: center; justify-content: center; gap: 10rpx;
  padding: 20rpx 0; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  transition: all 0.2s;
}
.input-tabs__item.active {
  background: $em-grad-primary; border-color: transparent;
  box-shadow: 0 6rpx 20rpx rgba(91,124,255,0.3);
}
.input-tabs__icon { font-size: 28rpx; }
.input-tabs__label { font-size: 26rpx; color: $em-fg-1; font-weight: 600; }

/* Voice Tab */
.voice-tab { flex: 1; display: flex; flex-direction: column; }

/* Text Tab */
.text-tab { flex: 1; display: flex; flex-direction: column; padding: 24rpx 32rpx; gap: 24rpx; }
.text-tab__card {
  flex: 1; display: flex; flex-direction: column;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  border-radius: $em-r-lg; padding: 24rpx; min-height: 400rpx;
}
.text-tab__input {
  flex: 1; width: 100%; min-height: 320rpx;
  font-size: 30rpx; line-height: 1.8; color: $em-fg-1;
  background: transparent; border: 0;
}
.text-tab__ph { color: $em-fg-4; font-size: 28rpx; line-height: 1.8; }
.text-tab__footer {
  display: flex; justify-content: flex-end; margin-top: 16rpx;
  padding-top: 16rpx; border-top: 1rpx solid $em-line;
}
.text-tab__count { font-size: 22rpx; color: $em-fg-3; }
.text-tab__actions { padding: 0; }

/* ===== 自动管线进度覆盖层 ===== */
.pipeline-overlay {
  position: fixed; inset: 0; z-index: 1000;
  display: flex; align-items: center; justify-content: center;
  background: rgba(8, 10, 24, 0.88);
  backdrop-filter: blur(20rpx);
}
.pipeline-card {
  width: 640rpx; max-height: 85vh; padding: 48rpx 40rpx;
  background: rgba(18, 20, 40, 0.92);
  border: 1rpx solid rgba(91, 124, 255, 0.2);
  border-radius: $em-r-xl; overflow-y: auto;
  display: flex; flex-direction: column; align-items: center;
}
.pipeline-title {
  font-size: 30rpx; font-weight: 700; color: $em-fg-1;
  margin-top: 24rpx; margin-bottom: 36rpx;
}
.pipeline-steps {
  width: 100%; display: flex; flex-direction: column; gap: 20rpx;
}
.pipeline-step {
  display: flex; gap: 18rpx; align-items: flex-start;
  padding: 18rpx 20rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03);
  border: 1rpx solid $em-line;
  transition: all 0.3s ease;
}
.pipeline-step.active {
  background: rgba(91, 124, 255, 0.08);
  border-color: rgba(91, 124, 255, 0.35);
}
.pipeline-step.done {
  background: rgba(91, 124, 255, 0.04);
  border-color: rgba(91, 124, 255, 0.15);
}
.pipeline-step__dot {
  width: 44rpx; height: 44rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; font-size: 22rpx; font-weight: 700;
  background: rgba(255,255,255,0.06); color: $em-fg-3;
}
.pipeline-step.active .pipeline-step__dot {
  background: $em-grad-primary; color: #fff;
}
.pipeline-step.done .pipeline-step__dot {
  background: rgba(91, 124, 255, 0.2); color: #5B7CFF;
}
.pulse-dot {
  width: 12rpx; height: 12rpx; border-radius: 50%;
  background: #fff;
  animation: pulse-dot 0.8s ease-in-out infinite;
}
@keyframes pulse-dot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.6); }
}
.pipeline-step__body { flex: 1; }
.pipeline-step__label {
  display: block; font-size: 26rpx; font-weight: 600; color: $em-fg-1;
}
.pipeline-step__desc {
  display: block; font-size: 22rpx; color: $em-fg-3; margin-top: 4rpx;
}
.pipeline-step.active .pipeline-step__label { color: #C4D4FF; }
.pipeline-step.done .pipeline-step__label { color: $em-fg-2; }

/* ── 意图实时反馈 ── */
.pipeline-intents {
  width: 100%; margin-top: 24rpx; padding-top: 24rpx;
  border-top: 1rpx solid rgba(91,124,255,0.1);
}
.pipeline-intents__title {
  font-size: 22rpx; color: $em-fg-3; margin-bottom: 14rpx; display: block;
}
.pipeline-intents__list {
  display: flex; gap: 12rpx; flex-wrap: wrap;
}
.pipeline-intent-chip {
  display: flex; align-items: center; gap: 8rpx;
  padding: 10rpx 18rpx; border-radius: $em-r-pill;
  font-size: 22rpx; font-weight: 600;
  animation: chip-in 0.3s cubic-bezier(0.2,0.8,0.2,1) both;
}
@keyframes chip-in {
  from { transform: scale(0.8); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
.intent-blog {
  background: rgba(167,139,250,0.12); border: 1rpx solid rgba(167,139,250,0.25);
  color: #C4B5FD;
}
.intent-analysis {
  background: rgba(91,124,255,0.12); border: 1rpx solid rgba(91,124,255,0.25);
  color: #93C5FD;
}
.intent-image {
  background: rgba(248,180,200,0.12); border: 1rpx solid rgba(248,180,200,0.25);
  color: #FBCFE8;
}
.pipeline-intent-chip__icon { font-size: 20rpx; }
.pipeline-intent-chip__label { font-size: 22rpx; }

/* ── 意图→产出映射 ── */
.pipeline-results {
  width: 100%; display: flex; flex-direction: column; gap: 12rpx;
  margin-bottom: 24rpx;
}
.pipeline-result-item {
  display: flex; align-items: center; gap: 14rpx;
  padding: 16rpx 20rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
}
.pipeline-result-item__icon { font-size: 28rpx; flex-shrink: 0; }
.pipeline-result-item__body { flex: 1; }
.pipeline-result-item__label {
  display: block; font-size: 26rpx; font-weight: 600; color: $em-fg-1;
}
.pipeline-result-item__desc {
  display: block; font-size: 22rpx; color: $em-fg-3; margin-top: 2rpx;
}
.pipeline-result-item__badge {
  padding: 4rpx 14rpx; border-radius: $em-r-pill;
  background: rgba(91,124,255,0.15); color: #93C5FD;
  font-size: 22rpx; font-weight: 700; flex-shrink: 0;
}

.pipeline-done__summary {
  font-size: 24rpx; color: #B8C7F0; margin-bottom: 20rpx; text-align: center;
  padding: 0 20rpx; line-height: 1.5;
}

/* 完成状态 */
.pipeline-done {
  display: flex; flex-direction: column; align-items: center;
  margin-top: 36rpx; padding-top: 36rpx;
  border-top: 1rpx solid rgba(91, 124, 255, 0.15); width: 100%;
}
.pipeline-done__icon { font-size: 48rpx; margin-bottom: 12rpx; }
.pipeline-done__title { font-size: 34rpx; font-weight: 700; color: $em-fg-1; margin-bottom: 12rpx; }
.pipeline-done__intent { font-size: 24rpx; color: #B8C7F0; margin-bottom: 6rpx; }
.pipeline-done__time { font-size: 22rpx; color: $em-fg-3; margin-bottom: 28rpx; }
</style>
