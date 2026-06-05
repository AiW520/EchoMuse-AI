<template>
  <view class="page">
    <AuroraBg />
    <scroll-view scroll-y class="content em-safe-top em-safe-bottom">
      <!-- 顶部 -->
      <view class="hero">
        <view class="hero__brand">
          <view class="hero__logo">
            <AIOrb :size="120" />
          </view>
          <view class="hero__meta">
            <text class="hero__greet">{{ greet }}</text>
            <text class="hero__name em-grad-text">EchoMuse AI</text>
          </view>
        </view>
        <view class="hero__action" @tap="go('/pages/settings/index')">
          <text class="iconfont">⚙</text>
        </view>
      </view>

      <!-- 系统状态 badge -->
      <view class="status">
        <view class="status__pill" :class="{ ok: backendOk === true, bad: backendOk === false }">
          <view class="status__dot" />
          <text>后端 {{ backendOk == null ? '检测中' : backendOk ? '已连通' : '不可达' }}</text>
        </view>
        <view class="status__pill" :class="{ ok: aiConfigured }">
          <view class="status__dot" />
          <text>AI 服务 {{ aiConfigured ? '已配置' : '未配置' }}</text>
        </view>
        <view class="status__pill ble-pill" :class="{ ok: bleConnected }" @tap="openBleScan">
          <view class="status__dot" />
          <text>BLE {{ bleConnected ? '已连接' : '点击连接' }}</text>
          <text v-if="!bleConnected" class="status__arrow">›</text>
        </view>
      </view>

      <!-- 双入口 —— 语音 / 文字 平级 -->
      <view class="entry">
        <view class="entry__card" @tap="startVoice">
          <GlassCard :glow="true">
            <view class="entry__icon" style="background: linear-gradient(135deg,#5B7CFF,#A78BFA)">🎙</view>
            <text class="entry__title">语音创作</text>
            <text class="entry__desc">录音 → AI 转写 → 分析 → 生成</text>
          </GlassCard>
        </view>
        <view class="entry__card" @tap="startText">
          <GlassCard :glow="true">
            <view class="entry__icon" style="background: linear-gradient(135deg,#A78BFA,#F472B6)">✍</view>
            <text class="entry__title">文字创作</text>
            <text class="entry__desc">输入想法 → AI 分析 → 一键生成</text>
          </GlassCard>
        </view>
      </view>

      <!-- 快捷能力 -->
      <view class="quick">
        <view
          v-for="q in quickActions"
          :key="q.key"
          class="quick__item"
          @tap="go(q.url)"
        >
          <GlassCard>
            <view class="quick__icon" :style="{ background: q.color }">{{ q.icon }}</view>
            <text class="quick__title">{{ q.title }}</text>
            <text class="quick__desc">{{ q.desc }}</text>
          </GlassCard>
        </view>
      </view>

      <!-- 历史项目 -->
      <view class="section">
        <view class="section__head">
          <view class="section__icon">📂</view>
          <text class="em-h2">历史项目</text>
          <text class="section__more" @tap="go('/pages/history/index')">查看全部 ›</text>
        </view>

        <view v-if="recent.length === 0" class="empty">
          <GlassCard>
            <text class="empty__icon">📝</text>
            <text class="empty__title">还没有项目</text>
            <text class="empty__txt">按下「开始录音创作」记录第一个灵感吧。</text>
          </GlassCard>
        </view>

        <view v-else class="projects">
          <view
            v-for="(p, index) in recent.slice(0, 4)"
            :key="p.id"
            class="project-card em-fade-up"
            :style="{ animationDelay: `${index * 0.08}s` }"
            @tap="openProject(p.id)"
          >
            <view class="project-card__glow" />
            <view class="project-card__content">
              <view class="project-card__header">
                <text class="project-card__title">{{ p.title }}</text>
                <text class="project-card__time">{{ ago(p.updated_at) }}</text>
              </view>
              <text class="project-card__summary">{{ p.summary }}</text>
              <view v-if="p.tags && p.tags.length" class="project-card__tags">
                <text v-for="t in p.tags.slice(0, 3)" :key="t" class="project-card__tag">{{ t }}</text>
              </view>
            </view>
          </view>
        </view>
      </view>
    </scroll-view>
    <NovaFab />

    <!-- 推送通知弹窗 -->
    <view v-if="pushAlert" class="push-mask" @tap="dismissPush">
      <view class="push-card" @tap.stop>
        <view class="push-card-glow" />
        <text class="push-emoji">{{ planTypeEmoji(pushAlert.plan_type) }}</text>
        <text class="push-title">定时推送</text>
        <text class="push-target">{{ pushAlert.target }}</text>
        <text class="push-text">{{ pushAlert.voice_text }}</text>
        <view class="push-controls">
          <view v-if="pushAlert.tts_url" class="push-audio-btn" :class="{ playing: pushPlaying }" @tap="pushPlaying ? dismissPush() : playPushAudio(pushAlert.tts_url)">
            <text>{{ pushPlaying ? '⏹ 停止' : '🔊 播报' }}</text>
          </view>
          <view class="push-dismiss-btn" @tap="dismissPush">
            <text>知道了 👍</text>
          </view>
        </view>
      </view>
    </view>

    <!-- BLE 扫描弹窗 -->
    <view v-if="showBleModal" class="ble-mask" @tap="showBleModal = false">
      <view class="ble-modal" @tap.stop>
        <view class="ble-modal__header">
          <text class="ble-modal__title">🔌 蓝牙设备</text>
          <text class="ble-modal__close" @tap="showBleModal = false">✕</text>
        </view>
        <view class="ble-modal__status">
          <view class="ble-scanning" :class="{ active: bleScanning }">
            <view class="ble-scan-ring" />
            <view class="ble-scan-ring delay-1" />
            <view class="ble-scan-ring delay-2" />
          </view>
          <text>{{ bleScanning ? '正在扫描...' : '扫描已停止' }}</text>
        </view>
        <scroll-view scroll-y class="ble-modal__list">
          <view
            v-for="device in bleDevices"
            :key="device.deviceId"
            class="ble-device-item"
            :class="{ connecting: connectingDevice === device.deviceId, connected: device.connected }"
            @tap="connectDevice(device)"
          >
            <view class="ble-device__icon">{{ device.connected ? '✅' : '🎧' }}</view>
            <view class="ble-device__info">
              <text class="ble-device__name">{{ device.name || '未知设备' }}</text>
              <text class="ble-device__id">{{ device.deviceId }}</text>
            </view>
            <text class="ble-device__rssi">{{ device.RSSI }}dBm</text>
          </view>
          <view v-if="bleDevices.length === 0" class="ble-empty">
            <text class="ble-empty__icon">🔍</text>
            <text class="ble-empty__text">未发现蓝牙设备</text>
          </view>
        </scroll-view>
        <view class="ble-modal__footer">
          <view class="ble-btn" :class="{ active: bleScanning }" @tap="toggleBleScan">
            <text>{{ bleScanning ? '⏹ 停止扫描' : '🔍 开始扫描' }}</text>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import AuroraBg from '@/components/AuroraBg.vue'
import AIOrb from '@/components/AIOrb.vue'
import GlassCard from '@/components/GlassCard.vue'
import NovaFab from '@/components/NovaFab.vue'
import { useProjectStore } from '@/stores/project'
import { useSettingsStore } from '@/stores/settings'
import { ago, formatDate } from '@/utils/format'
import { ping } from '@/services/api'
import { bleManager } from '@/services/ble'
import { getPendingPushes, ackPendingPush, planTypeEmoji } from '@/services/api/plans'
import { ttsService } from '@/services/tts'
import type { PendingPush } from '@/services/api/plans'

const store = useProjectStore()
const settings = useSettingsStore()

const backendOk = ref<boolean | null>(null)
const aiConfigured = computed(() => settings.isAiConfigured)
const bleConnected = computed(() => bleManager.state.connected)

// BLE 相关状态
const showBleModal = ref(false)
const bleScanning = ref(false)
const bleDevices = ref<any[]>([])
const connectingDevice = ref<string | null>(null)

const today = computed(() => formatDate(Date.now()).split(' ')[0])
const greet = computed(() => {
  const h = new Date().getHours()
  if (h < 6)  return '深夜好'
  if (h < 12) return '早安'
  if (h < 18) return '午后好'
  return '晚上好'
})

const recent = computed(() => store.projects.slice(0, 6))

const quickActions = [
  { key: 'scene',    title: '场景感知', desc: '位置 · 天气 · AI推荐',  icon: '🌍', color: 'linear-gradient(135deg,#5B6EF5,#8B5CF6)', url: '/pages/scene/index' },
  { key: 'plans',    title: '每日规划', desc: '定时任务 · 语音播报',   icon: '⏰', color: 'linear-gradient(135deg,#A78BFA,#F472B6)', url: '/pages/plans/index' },
  { key: 'analyze',  title: 'AI 分析',  desc: '项目可行性 / MVP',     icon: '🧠', color: 'linear-gradient(135deg,#38BDF8,#5B7CFF)', url: '/pages/workspace/index' },
  { key: 'image',    title: '图像生成', desc: '封面 / 海报 / 概念图',  icon: '🖼', color: 'linear-gradient(135deg,#F472B6,#FB923C)', url: '/pages/image/index' }
]

function go(url: string) {
  uni.navigateTo({ url, fail: () => uni.reLaunch({ url }) })
}

function startVoice() {
  store.startNewSession()
  uni.navigateTo({ url: '/pages/record/index' })
}

function startText() {
  store.startNewSession()
  uni.navigateTo({ url: '/pages/workspace/index?mode=text' })
}

function openProject(id: string) {
  uni.navigateTo({ url: `/pages/history/index?id=${id}` })
}

// BLE 相关方法
function openBleScan() {
  if (bleConnected.value) {
    uni.showModal({
      title: '蓝牙连接',
      content: '已连接蓝牙设备，确定要断开连接吗？',
      success: (res) => {
        if (res.confirm) {
          bleManager.disconnect().catch(() => {})
        }
      }
    })
    return
  }
  showBleModal.value = true
  toggleBleScan()
}

async function toggleBleScan() {
  if (bleScanning.value) {
    bleScanning.value = false
    await bleManager.stopDiscovery()
  } else {
    bleScanning.value = true
    bleDevices.value = []
    bleManager.onDeviceFound((device: any) => {
      const exists = bleDevices.value.find(d => d.deviceId === device.deviceId)
      if (!exists && device.name) {
        bleDevices.value.push({ ...device, connected: false })
      }
    })
    await bleManager.startDiscovery()
  }
}

async function connectDevice(device: any) {
  if (connectingDevice.value) return
  connectingDevice.value = device.deviceId
  try {
    await bleManager.connect(device.deviceId)
    bleDevices.value.forEach(d => {
      d.connected = d.deviceId === device.deviceId
    })
    setTimeout(() => {
      showBleModal.value = false
      connectingDevice.value = null
      uni.showToast({ title: '连接成功', icon: 'success' })
    }, 500)
  } catch (error) {
    connectingDevice.value = null
    uni.showToast({ title: '连接失败', icon: 'error' })
  }
}

// ── 推送通知轮询 + 语音播报 ──
const pushAlert = ref<PendingPush | null>(null)
const pushPlaying = ref(false)
let pollTimer: number | null = null
let audioCtx: any = null
const announcedPushIds = new Set<string>()

function initAudio() {
  // #ifdef H5
  audioCtx = uni.createInnerAudioContext()
  audioCtx.onEnded(() => { pushPlaying.value = false })
  audioCtx.onError(() => { pushPlaying.value = false })
  // #endif
}

async function pollPushes() {
  try {
    const data = await getPendingPushes()
    if (data.pushes && data.pushes.length > 0) {
      const push = data.pushes[0]
      pushAlert.value = push
      if (!announcedPushIds.has(push.push_id)) {
        announcedPushIds.add(push.push_id)
        if (push.voice_text) {
          pushPlaying.value = true
          ttsService.speakPlan(push.voice_text)
          setTimeout(() => { pushPlaying.value = false }, 15000)
        } else if (push.tts_url) {
          playPushAudio(push.tts_url)
        }
      }
    }
  } catch (_) {
    // 静默忽略
  }
}

function playPushAudio(url: string) {
  if (!url) return
  // #ifdef H5
  if (!audioCtx) initAudio()
  audioCtx!.src = url
  audioCtx!.play()
  pushPlaying.value = true
  // #endif
  // #ifdef APP-PLUS
  const innerAudio = uni.createInnerAudioContext()
  innerAudio.src = url
  innerAudio.play()
  pushPlaying.value = true
  innerAudio.onEnded(() => { pushPlaying.value = false })
  innerAudio.onError(() => { pushPlaying.value = false })
  // #endif
}

function dismissPush() {
  pushPlaying.value = false
  ttsService.stop()
  // #ifdef H5
  if (audioCtx) {
    audioCtx.stop()
  }
  // #endif
  if (pushAlert.value?.push_id) {
    ackPendingPush(pushAlert.value.push_id).catch(() => {})
  }
  pushAlert.value = null
}

onMounted(() => {
  store.loadProjects()
  ping().then(() => (backendOk.value = true)).catch(() => (backendOk.value = false))
  initAudio()
  pollPushes()
  pollTimer = setInterval(pollPushes, 15000) as unknown as number
})

onShow(() => {
  store.loadProjects()
})

onUnmounted(() => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  // #ifdef H5
  if (audioCtx) {
    audioCtx.destroy()
    audioCtx = null
  }
  // #endif
})
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx 160rpx; height: 100vh; box-sizing: border-box; }

.hero {
  display: flex; align-items: center; justify-content: space-between;
  padding: 32rpx 8rpx;
}
.hero__brand { display: flex; align-items: center; gap: 24rpx; }
.hero__logo  { width: 120rpx; height: 120rpx; display: flex; align-items: center; justify-content: center; }
.hero__meta  { display: flex; flex-direction: column; }
.hero__greet { font-size: $em-fs-sm; color: $em-fg-3; letter-spacing: 1rpx; }
.hero__name  { font-size: 56rpx; font-weight: 800; line-height: 1.1; }
.hero__action {
  width: 80rpx; height: 80rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 36rpx; backdrop-filter: blur(18rpx);
}

.status {
  display: flex; gap: 14rpx; flex-wrap: wrap; padding: 0 8rpx 18rpx;
}
.status__pill {
  display: inline-flex; align-items: center; gap: 10rpx;
  padding: 8rpx 18rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-3;
}
.status__pill.ok  { color: $em-success; border-color: rgba(52,211,153,0.45); background: rgba(52,211,153,0.08); }
.status__pill.bad { color: $em-danger;  border-color: rgba(248,113,113,0.45); background: rgba(248,113,113,0.08); }
.status__dot {
  width: 12rpx; height: 12rpx; border-radius: 50%;
  background: currentColor; box-shadow: 0 0 8rpx currentColor;
}
.status__pill.ble-pill {
  cursor: pointer;
  &:active { opacity: 0.7; }
}
.status__arrow {
  font-size: 20rpx; opacity: 0.6;
}

/* Entry Cards */
.entry { display: grid; grid-template-columns: repeat(2, 1fr); gap: 20rpx; margin-top: 24rpx; }
.entry__card :deep(.glass-card) { padding: 32rpx; text-align: center; }
.entry__card:active :deep(.glass-card) { border-color: rgba(167,139,250,0.5); transform: scale(0.97); }
.entry__icon {
  width: 96rpx; height: 96rpx; border-radius: $em-r-lg;
  display: flex; align-items: center; justify-content: center;
  font-size: 44rpx; margin: 0 auto 20rpx;
  box-shadow: 0 8rpx 24rpx rgba(0,0,0,0.3);
}
.entry__title { display: block; font-size: 32rpx; font-weight: 800; color: $em-fg-1; margin-bottom: 8rpx; }
.entry__desc { display: block; font-size: 22rpx; color: $em-fg-3; line-height: 1.4; }

.quick { display: grid; grid-template-columns: repeat(2, 1fr); gap: 24rpx; margin-top: 36rpx; }
.quick__item :deep(.glass-card) { padding: 28rpx; }
.quick__icon {
  width: 80rpx; height: 80rpx; border-radius: $em-r-md;
  display: flex; align-items: center; justify-content: center;
  font-size: 40rpx; color: #fff; margin-bottom: 18rpx;
  box-shadow: 0 6rpx 20rpx rgba(91,124,255,0.35);
}
.quick__title { display: block; font-size: 30rpx; font-weight: 700; color: $em-fg-1; }
.quick__desc  { display: block; font-size: 22rpx; color: $em-fg-3; margin-top: 6rpx; }

.section { margin-top: 56rpx; }
.section__head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 24rpx;
}
.section__icon { font-size: 32rpx; margin-right: 12rpx; }
.section__more { font-size: 24rpx; color: $em-fg-3; }

.empty :deep(.glass-card) { padding: 48rpx 32rpx; text-align: center; }
.empty__icon { font-size: 56rpx; display: block; margin-bottom: 16rpx; }
.empty__title { font-size: 30rpx; font-weight: 700; color: $em-fg-1; display: block; margin-bottom: 8rpx; }
.empty__txt { color: $em-fg-3; font-size: 26rpx; }

.projects { display: flex; flex-direction: column; gap: 20rpx; }
.project-card {
  position: relative;
  background: linear-gradient(145deg, rgba(26,26,46,0.85), rgba(22,33,62,0.85));
  border-radius: 20rpx;
  border: 1rpx solid rgba(167,139,250,0.15);
  overflow: hidden;
  backdrop-filter: blur(20rpx);
  &:active {
    transform: scale(0.98);
    border-color: rgba(167,139,250,0.35);
  }
}
.project-card__glow {
  position: absolute; top: -60rpx; right: -60rpx;
  width: 160rpx; height: 160rpx;
  background: radial-gradient(circle, rgba(167,139,250,0.10), transparent 70%);
  border-radius: 50%;
}
.project-card__content {
  position: relative; z-index: 1;
  padding: 28rpx;
}
.project-card__header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 14rpx;
}
.project-card__title { font-size: 30rpx; font-weight: 700; color: $em-fg-1; flex: 1; }
.project-card__time { font-size: 22rpx; color: $em-fg-3; margin-left: 16rpx; }
.project-card__summary {
  display: block; font-size: 26rpx; color: $em-fg-2; line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.project-card__tags {
  margin-top: 16rpx; display: flex; flex-wrap: wrap; gap: 12rpx;
}
.project-card__tag {
  font-size: 22rpx; padding: 6rpx 16rpx; border-radius: $em-r-pill;
  color: $em-fg-2; background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
}

/* ── 推送通知弹窗 ── */
.push-mask {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.75); z-index: 300;
  display: flex; justify-content: center; align-items: center;
  backdrop-filter: blur(8rpx);
}
.push-card {
  width: 85%; max-width: 400rpx;
  background: linear-gradient(145deg, #1A1A2E 0%, #16213E 100%);
  border: 1px solid rgba(167,139,250,0.25);
  border-radius: 24rpx; padding: 40rpx 32rpx 28rpx;
  text-align: center; position: relative; overflow: hidden;
  animation: pushSlideIn 0.35s ease-out;
}
@keyframes pushSlideIn {
  from { opacity: 0; transform: scale(0.85) translateY(20rpx); }
  to   { opacity: 1; transform: scale(1) translateY(0); }
}
.push-card-glow {
  position: absolute; top: -80rpx; left: 50%; transform: translateX(-50%);
  width: 240rpx; height: 240rpx;
  background: radial-gradient(circle, rgba(167,139,250,0.10), transparent 70%);
  border-radius: 50%;
}
.push-emoji { font-size: 56rpx; display: block; margin-bottom: 12rpx; position: relative; z-index: 1; }
.push-title { font-size: 32rpx; font-weight: 800; color: #fff; position: relative; z-index: 1; }
.push-target {
  font-size: 24rpx; color: #A78BFA; margin-top: 6rpx; margin-bottom: 20rpx;
  display: block; position: relative; z-index: 1;
}
.push-text {
  font-size: 26rpx; color: #CBD5E1; line-height: 1.8; text-align: left;
  max-height: 320rpx; overflow-y: auto;
  position: relative; z-index: 1; margin-bottom: 24rpx;
  padding: 0 4rpx;
}
.push-controls {
  display: flex; gap: 16rpx; position: relative; z-index: 1;
}
.push-audio-btn, .push-dismiss-btn {
  flex: 1; padding: 18rpx 12rpx; border-radius: 14rpx;
  font-size: 28rpx; font-weight: 600; cursor: pointer;
  &:active { opacity: 0.7; }
}
.push-audio-btn {
  background: rgba(167,139,250,0.12); color: #A78BFA;
  border: 1px solid rgba(167,139,250,0.2);
  &.playing { background: rgba(248,113,113,0.12); color: #F87171; border-color: rgba(248,113,113,0.25); }
}
.push-dismiss-btn {
  background: linear-gradient(135deg, #5B7CFF, #A78BFA); color: #fff;
}

/* ── BLE 扫描弹窗 ── */
.ble-mask {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.75); z-index: 300;
  display: flex; justify-content: center; align-items: flex-end;
  backdrop-filter: blur(8rpx);
}
.ble-modal {
  width: 100%;
  background: linear-gradient(145deg, #1A1A2E 0%, #16213E 100%);
  border: 1px solid rgba(167,139,250,0.25);
  border-radius: 32rpx 32rpx 0 0;
  padding: 32rpx;
  padding-bottom: calc(32rpx + env(safe-area-inset-bottom));
  max-height: 70vh;
  animation: bleSlideUp 0.35s ease-out;
}
@keyframes bleSlideUp {
  from { opacity: 0; transform: translateY(100%); }
  to   { opacity: 1; transform: translateY(0); }
}
.ble-modal__header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 24rpx;
}
.ble-modal__title { font-size: 36rpx; font-weight: 800; color: #fff; }
.ble-modal__close { font-size: 36rpx; color: $em-fg-3; padding: 8rpx; }

.ble-modal__status {
  display: flex; align-items: center; justify-content: center; gap: 16rpx;
  margin-bottom: 24rpx;
  font-size: 28rpx; color: $em-fg-2;
}
.ble-scanning {
  position: relative; width: 48rpx; height: 48rpx;
  &.active {
    .ble-scan-ring {
      animation: scanPulse 1.5s ease-out infinite;
    }
    .ble-scan-ring.delay-1 { animation-delay: 0.3s; }
    .ble-scan-ring.delay-2 { animation-delay: 0.6s; }
  }
}
.ble-scan-ring {
  position: absolute; top: 50%; left: 50%;
  width: 100%; height: 100%;
  border: 2rpx solid rgba(167,139,250,0.6);
  border-radius: 50%;
  transform: translate(-50%, -50%);
  animation: none;
}
@keyframes scanPulse {
  from { transform: translate(-50%, -50%) scale(0.5); opacity: 1; }
  to   { transform: translate(-50%, -50%) scale(1.5); opacity: 0; }
}

.ble-modal__list {
  max-height: 50vh;
}
.ble-device-item {
  display: flex; align-items: center; gap: 16rpx;
  padding: 24rpx;
  background: rgba(255,255,255,0.04);
  border-radius: 16rpx;
  margin-bottom: 12rpx;
  &:active { background: rgba(255,255,255,0.06); }
  &.connecting { opacity: 0.6; }
  &.connected { background: rgba(52,211,153,0.1); }
}
.ble-device__icon { font-size: 40rpx; }
.ble-device__info { flex: 1; }
.ble-device__name { display: block; font-size: 30rpx; color: $em-fg-1; }
.ble-device__id { display: block; font-size: 22rpx; color: $em-fg-3; }
.ble-device__rssi { font-size: 24rpx; color: $em-fg-3; }

.ble-empty {
  text-align: center; padding: 48rpx;
}
.ble-empty__icon { font-size: 64rpx; display: block; margin-bottom: 16rpx; }
.ble-empty__text { color: $em-fg-3; font-size: 28rpx; }

.ble-modal__footer {
  margin-top: 24rpx;
}
.ble-btn {
  width: 100%; padding: 24rpx;
  background: rgba(167,139,250,0.12);
  border: 1px solid rgba(167,139,250,0.2);
  border-radius: 16rpx;
  text-align: center;
  font-size: 30rpx; font-weight: 600;
  color: #A78BFA;
  &.active {
    background: rgba(248,113,113,0.12);
    color: #F87171;
    border-color: rgba(248,113,113,0.25);
  }
  &:active { opacity: 0.7; }
}
</style>
