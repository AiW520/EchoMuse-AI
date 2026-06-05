<template>
  <view class="page">
    <AuroraBg />
    <view class="content">
      <NavBar title="AI 场景感知" :back="true" />

      <scroll-view scroll-y class="main-scroll" :enhanced="true" :show-scrollbar="false">
        <!-- Loading -->
        <view v-if="!store.locationReady" class="scene-loading em-fade-up">
          <view class="scene-loading__orb">
            <view class="scene-loading__ring" />
            <view class="scene-loading__core">📍</view>
          </view>
          <text class="scene-loading__title">正在感知你的场景…</text>
          <text class="scene-loading__desc">获取定位 · 天气 · 周边环境中</text>
          <view class="scene-loading__btn em-touch" @tap="initScene">
            <text>开启场景感知</text>
          </view>

          <!-- 调试：手动输入坐标 -->
          <view v-if="debugMode" class="debug-panel">
            <text class="debug-label">手动坐标 (调试)</text>
            <input v-model="debugLng" type="digit" placeholder="经度" class="debug-input" />
            <input v-model="debugLat" type="digit" placeholder="纬度" class="debug-input" />
            <view class="debug-btn em-touch" @tap="setDebugLocation">
              <text>设置坐标</text>
            </view>
          </view>
        </view>

        <!-- Scene Cards -->
        <view v-else class="scene-body">
          <!-- Quick Card -->
          <view v-if="store.quickCard" class="scene-card scene-card--quick em-fade-up">
            <view class="scene-card__glow" />
            <view class="quick-row">
              <view class="quick-weather">
                <text class="quick-weather__emoji">{{ store.quickCard.weather.emoji }}</text>
                <text class="quick-weather__temp">{{ store.quickCard.weather.temperature }}°</text>
                <text class="quick-weather__text">{{ store.quickCard.weather.text }}</text>
              </view>
              <view class="quick-divider" />
              <view class="quick-loc">
                <text class="quick-loc__icon">📍</text>
                <text class="quick-loc__addr">{{ store.quickCard.location.formatted_address || '未知位置' }}</text>
                <text class="quick-loc__district">{{ store.quickCard.location.district }}</text>
              </view>
            </view>
            <view class="quick-vibe">
              <view class="quick-vibe__dot" />
              <text class="quick-vibe__text">{{ store.quickCard.vibe }}</text>
            </view>
          </view>

          <!-- Quick Card Skeleton -->
          <view v-else class="scene-card scene-card--quick em-fade-up">
            <view class="card-skeleton">
              <view class="sk-line sk-line--short" />
              <view class="sk-line sk-line--long" />
              <view class="sk-line sk-line--med" />
            </view>
            <view class="scene-card__glow" />
          </view>

          <!-- Action Buttons -->
          <view class="scene-actions em-fade-up">
            <view class="scene-action em-touch" :class="{ disabled: store.aiLoading }" @tap="doCreateAI">
              <view class="scene-action__icon">🤖</view>
              <text class="scene-action__label">AI 场景创作</text>
              <text class="scene-action__hint">基于位置·天气·时间</text>
            </view>
            <view class="scene-action em-touch" :class="{ disabled: store.aiLoading }" @tap="doInspire">
              <view class="scene-action__icon">✨</view>
              <text class="scene-action__label">AI 灵感一下</text>
              <text class="scene-action__hint">随机惊喜内容</text>
            </view>
          </view>
          <view class="scene-actions em-fade-up">
            <view class="scene-action em-touch" :class="{ disabled: store.discoverLoading }" @tap="doDiscover">
              <view class="scene-action__icon">🔍</view>
              <text class="scene-action__label">发现周边</text>
              <text class="scene-action__hint">好吃·好玩·好逛</text>
            </view>
            <view class="scene-action em-touch" @tap="goMap">
              <view class="scene-action__icon">🗺️</view>
              <text class="scene-action__label">查看地图</text>
              <text class="scene-action__hint">地点标注·导航</text>
            </view>
            <view class="scene-action em-touch" @tap="doRefreshScene">
              <view class="scene-action__icon">🔄</view>
              <text class="scene-action__label">刷新场景</text>
              <text class="scene-action__hint">更新位置信息</text>
            </view>
          </view>

          <!-- Loading State -->
          <view v-if="store.aiLoading" class="scene-card scene-card--loading em-fade-up">
            <view class="ai-loading">
              <view class="ai-loading__orb">
                <view class="ai-loading__ring" />
                <view class="ai-loading__core">✦</view>
              </view>
              <text class="ai-loading__text">AI 正在理解你的场景…</text>
              <view class="ai-loading__dots">
                <view class="ai-loading__dot" />
                <view class="ai-loading__dot" />
                <view class="ai-loading__dot" />
              </view>
            </view>
          </view>

          <!-- AI Content -->
          <view v-if="store.aiResult && !store.aiLoading" class="ai-content em-fade-up">
            <!-- Scene Summary -->
            <view v-if="store.aiResult.scene_summary" class="scene-card scene-card--summary em-fade-up">
              <view class="summary-icon">🎬</view>
              <text class="summary-text">{{ store.aiResult.scene_summary }}</text>
              <view class="summary-tags">
                <text class="summary-tag">{{ store.aiResult.scene_vibe }}</text>
                <text class="summary-tag summary-tag--emo">{{ store.aiResult.scene_emotion }}</text>
              </view>
            </view>

            <!-- 氛围短句 -->
            <view v-if="store.aiResult.vibe_quote" class="scene-card scene-card--quote em-fade-up">
              <view class="quote-line" />
              <text class="quote-text">"{{ store.aiResult.vibe_quote }}"</text>
              <view class="quote-line" />
            </view>

            <!-- 小红书 -->
            <view v-if="store.aiResult.xiaohongshu" class="scene-card scene-card--content em-fade-up">
              <view class="content-header">
                <text class="content-header__icon">📕</text>
                <text class="content-header__label">小红书文案</text>
              </view>
              <text class="content-body">{{ store.aiResult.xiaohongshu }}</text>
              <view class="content-copy em-touch" @tap="copyContent(store.aiResult.xiaohongshu)">
                <text>复制文案</text>
              </view>
            </view>

            <!-- Vlog 脚本 -->
            <view v-if="store.aiResult.vlog_script" class="scene-card scene-card--content em-fade-up">
              <view class="content-header">
                <text class="content-header__icon">🎥</text>
                <text class="content-header__label">Vlog 拍摄脚本</text>
              </view>
              <text class="content-body">{{ store.aiResult.vlog_script }}</text>
              <view class="content-copy em-touch" @tap="copyContent(store.aiResult.vlog_script)">
                <text>复制脚本</text>
              </view>
            </view>

            <!-- 博客 -->
            <view v-if="store.aiResult.blog_content" class="scene-card scene-card--content em-fade-up">
              <view class="content-header">
                <text class="content-header__icon">📝</text>
                <text class="content-header__label">AI 博客</text>
              </view>
              <text class="content-body">{{ store.aiResult.blog_content }}</text>
            </view>

            <!-- 旅行推荐 -->
            <view v-if="store.aiResult.travel_tip" class="scene-card scene-card--tip em-fade-up">
              <text class="tip-label">🗺 旅行推荐</text>
              <text class="tip-text">{{ store.aiResult.travel_tip }}</text>
            </view>

            <!-- 海报标题 -->
            <view v-if="store.aiResult.poster_title" class="scene-card scene-card--poster em-fade-up">
              <text class="poster-label">🖼 AI 海报标题</text>
              <text class="poster-title">{{ store.aiResult.poster_title }}</text>
              <view class="poster-prompts">
                <view v-for="(p, i) in store.aiResult.image_prompts" :key="i" class="poster-prompt">
                  <text class="poster-prompt__idx">{{ i + 1 }}</text>
                  <text class="poster-prompt__text">{{ p }}</text>
                  <text class="poster-prompt__copy em-touch" @tap="copyContent(p)">复制</text>
                </view>
              </view>
            </view>
          </view>

          <!-- 周边 POI -->
          <view v-if="store.fullData?.pois" class="scene-card scene-card--pois em-fade-up">
            <text class="pois-title">🏠 周边探索</text>
            <view class="pois-grid">
              <view v-for="(items, cat) in poiDisplay" :key="cat" class="pois-cat" @tap="viewPoiCat(cat as string, items)">
                <text class="pois-cat__icon">{{ catIcons[cat as string] || '📍' }}</text>
                <text class="pois-cat__name">{{ catNames[cat as string] || cat }}</text>
                <text class="pois-cat__count">{{ (items as any[]).length }}个</text>
                <text class="pois-cat__sample">{{ (items as any[])[0]?.name || '' }}</text>
              </view>
            </view>
          </view>

          <view class="scene-spacer" />
        </view>
      </scroll-view>

      <!-- 周边发现弹窗 -->
      <view v-if="showDiscover && store.discoverResult" class="discover-overlay" @tap="showDiscover = false">
        <view class="discover-modal" @tap.stop>
          <view class="discover-modal__glow" />
          <view class="discover-modal__header">
            <text class="discover-modal__title">🔍 周边发现</text>
            <text class="discover-modal__close" @tap="showDiscover = false">✕</text>
          </view>
          <text class="discover-modal__msg">{{ store.discoverResult.message }}</text>
          <scroll-view scroll-y class="discover-modal__list">
            <view
              v-for="(item, i) in store.discoverResult.discoveries"
              :key="i"
              class="discover-item"
              :style="{ animationDelay: `${i * 0.08}s` }"
            >
              <view class="discover-item__icon">{{ catIcons[item.category] || '📍' }}</view>
              <view class="discover-item__body">
                <text class="discover-item__title">{{ item.title }}</text>
                <text class="discover-item__reason">{{ item.reason }}</text>
                <view class="discover-item__meta">
                  <text class="discover-item__dist">{{ item.distance }}</text>
                  <text
                    v-if="item.latitude && item.longitude"
                    class="discover-item__nav em-touch"
                    @tap="navigateTo(item)"
                  >🧭 导航</text>
                </view>
              </view>
            </view>
          </scroll-view>
          <!-- 语音播报 -->
          <view class="discover-modal__voice">
            <view v-if="discoverPlaying" class="discover-modal__voice-bar">
              <view class="discover-voice-wave" />
              <text class="discover-voice-hint">正在播报…</text>
            </view>
            <view class="discover-modal__voice-btns">
              <view class="discover-voice-btn em-touch" @tap="toggleDiscoverVoice">
                <text>{{ discoverPlaying ? '⏹ 停止' : '🔊 语音播报' }}</text>
              </view>
              <view class="discover-voice-btn em-touch" @tap="showDiscover = false">
                <text>知道了</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <!-- 语音输入按钮（底部悬浮） -->
      <view
        v-if="store.locationReady"
        class="voice-btn-wrap"
        @touchstart.prevent="onVoiceStart"
        @touchend="onVoiceEnd"
        @touchmove.prevent
        @touchcancel="onVoiceEnd"
      >
        <!-- 识别文字气泡 -->
        <view v-if="voiceText || voiceListening" class="voice-bubble" :class="{ 'voice-bubble--active': voiceListening }">
          <text v-if="voiceText" class="voice-bubble__text">{{ voiceText }}</text>
          <view v-if="voiceListening" class="voice-bubble__cursor" />
          <text v-if="!voiceText && !voiceListening" class="voice-bubble__hint">按住说话，松手识别</text>
        </view>
        <!-- 圆形按钮 -->
        <view class="voice-btn" :class="{ 'voice-btn--active': voiceListening }">
          <text class="voice-btn__icon">🎤</text>
        </view>
      </view>
    </view>

    <!-- 错误 Snackbar -->
    <view v-if="store.error" class="snackbar em-fade-up" @tap="store.error = ''">
      <text class="snackbar__text">{{ store.error }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import { useSceneStore } from '@/stores/scene'
import { WsAsrClient } from '@/utils/ws-asr'
import { createPlan } from '@/services/api/plans'
import { ttsService } from '@/services/tts'
import type { ScenePoi, DiscoverItem } from '@/services/api/scene'

const store = useSceneStore()

const debugMode = ref(false)
const debugLng = ref('121.473701')
const debugLat = ref('31.230416')

// ── 语音按钮状态 ──
const voiceListening = ref(false)
const voiceText = ref('')
const asrClient = new WsAsrClient()
let recorderManager: UniApp.RecorderManager | null = null

// ── 周边发现 ──
const showDiscover = ref(false)
const discoverPlaying = ref(false)
const discoverAudio = ref<UniApp.InnerAudioContext | null>(null)

// ── 图标映射 ──
const catIcons: Record<string, string> = {
  scenic: '🏔', food: '🍜', shopping: '🛍', coffee: '☕',
  park: '🌿', cinema: '🎬', hotel: '🏨', museum: '🏛', other: '📍'
}

const catNames: Record<string, string> = {
  scenic: '景点', food: '美食', shopping: '购物', coffee: '咖啡',
  park: '公园', cinema: '影院', hotel: '酒店', museum: '博物馆', other: '其他'
}

const poiDisplay = computed(() => {
  return store.fullData?.pois?.categorized || {}
})

function setDebugLocation() {
  const lng = parseFloat(debugLng.value)
  const lat = parseFloat(debugLat.value)
  if (!isNaN(lng) && !isNaN(lat)) {
    store.setLocation(lng, lat)
    initScene()
  }
}

async function initScene() {
  store.error = ''
  console.log('[Scene] 初始化场景，locationReady:', store.locationReady)

  if (!store.locationReady) {
    console.log('[Scene] 开始获取定位...')
    const ok = await store.fetchLocation()
    console.log('[Scene] 定位获取结果:', ok, '经纬度:', store.longitude, store.latitude)
    if (!ok) {
      store.error = '无法获取定位，请检查定位权限或点击下方按钮手动输入坐标'
      debugMode.value = true
      return
    }
  }

  console.log('[Scene] 开始加载场景数据...')
  try {
    await store.loadQuick()
    console.log('[Scene] loadQuick 完成')
  } catch (e: any) {
    console.error('[Scene] loadQuick 失败:', e.message)
  }
  try {
    store.loadFull()
    console.log('[Scene] loadFull 已调用')
  } catch (e: any) {
    console.error('[Scene] loadFull 失败:', e.message)
  }
}

async function doRefreshScene() {
  store.reset()
  store.aiLoading = false
  await initScene()
}

async function doCreateAI() {
  if (store.aiLoading) return
  await store.loadFull()
  await store.createAI('')
}

async function doInspire() {
  if (store.aiLoading) return
  await store.loadFull()
  await store.inspire()
}

function copyContent(text: string) {
  uni.setClipboardData({
    data: text,
    showToast: true,
    success: () => {
      uni.showToast({ title: '已复制', icon: 'success', duration: 1500 })
    }
  })
}

function viewPoiCat(cat: string, items: ScenePoi[]) {
  const names = items.slice(0, 5).map(i => `• ${i.name} (${i.distance}m)`).join('\n')
  uni.showModal({
    title: catNames[cat] || cat,
    content: names || '暂无数据',
    showCancel: false
  })
}

// ── 周边发现 ──
async function doDiscover() {
  if (store.discoverLoading) return
  await store.discover()
  if (store.discoverResult) {
    showDiscover.value = true
    // 自动语音播报
    setTimeout(() => playDiscoverVoice(), 500)
  }
}

function playDiscoverVoice() {
  const voiceText = store.discoverResult?.voice_text
  if (!voiceText) return
  discoverPlaying.value = true
  ttsService.speakDiscovery(voiceText)
  setTimeout(() => { discoverPlaying.value = false }, 15000)
}

function toggleDiscoverVoice() {
  if (discoverPlaying.value) {
    ttsService.stop()
    discoverPlaying.value = false
  } else {
    playDiscoverVoice()
  }
}

function navigateTo(item: DiscoverItem) {
  if (!item.latitude || !item.longitude) return
  uni.openLocation({
    latitude: item.latitude,
    longitude: item.longitude,
    name: item.poi_name || item.title,
    address: item.reason,
    scale: 16,
  })
}

function goMap() {
  uni.navigateTo({
    url: `/pages/scene/map?lng=${store.longitude}&lat=${store.latitude}`
  })
}

onShow(() => {
  initScene()
})

onMounted(() => {
  // #ifdef H5
  // 暴露调试入口：在控制台输入 window.__sceneDebug()
  ;(window as any).__sceneDebug = () => {
    debugMode.value = !debugMode.value
    if (debugMode.value) {
      console.log('调试模式已开启，可以在页面底部手动输入坐标')
    } else {
      console.log('调试模式已关闭')
    }
  }
  // #endif
})

// ── 语音识别逻辑 ──

/** 按住开始录音 */
async function onVoiceStart() {
  voiceListening.value = true
  voiceText.value = ''

  try {
    // 1. 连接 ASR WebSocket
    await asrClient.connect((msg) => {
      if (msg.type === 'result' || msg.type === 'partial') {
        voiceText.value = msg.text || ''
      } else if (msg.type === 'error') {
        console.warn('[Voice] ASR 错误:', msg.message)
      }
    })
    asrClient.sendStart(16000, 'zh-CN')

    // 2. 开始录音
    recorderManager = uni.getRecorderManager()
    recorderManager.onFrameRecorded((res) => {
      // 发送 PCM 音频帧到 ASR
      if (res.frameBuffer) {
        asrClient.sendAudioBuffer(res.frameBuffer)
      }
    })
    recorderManager.onError((err) => {
      console.error('[Voice] 录音错误:', err.errMsg)
      voiceListening.value = false
    })

    recorderManager.start({
      duration: 60000,
      sampleRate: 16000,
      numberOfChannels: 1,
      encodeBitRate: 48000,
      format: 'pcm',
      frameSize: 10,
    })
  } catch (e: any) {
    console.error('[Voice] 启动失败:', e.message)
    voiceListening.value = false
  }
}

/** 松手结束录音 */
async function onVoiceEnd() {
  if (!voiceListening.value) return

  // 停止录音
  if (recorderManager) {
    recorderManager.stop()
    recorderManager = null
  }

  // 发送结束信号
  asrClient.sendEnd()
  voiceListening.value = false

  // 等待最终识别结果（延迟关闭连接）
  setTimeout(() => {
    asrClient.close()
    handleVoiceResult()
  }, 500)
}

/** 处理语音识别结果，判断意图分流 */
function handleVoiceResult() {
  const text = voiceText.value.trim()
  if (!text) return

  // 判断是否为任务设定语句
  const planKeywords = ['每天', '定时', '提醒', '点整', '点要', '叫我', '叫我起床', '冥想', '晚间']
  const isPlanIntent = planKeywords.some(kw => text.includes(kw))

  if (isPlanIntent) {
    // 跳转创建定时任务
    uni.navigateTo({
      url: `/pages/plans/index?text=${encodeURIComponent(text)}`,
    })
  } else {
    // 走场景感知流程
    store.createAI(text)
  }

  // 清除文字
  setTimeout(() => {
    voiceText.value = ''
  }, 1500)
}
</script>

<style scoped>
.page { min-height: 100vh; background: #0A0A14; color: #e4e4f0; position: relative; }
.content { position: relative; z-index: 1; display: flex; flex-direction: column; height: 100vh; }
.main-scroll { flex: 1; padding: 0 16px; overflow-y: auto; }

/* ── Loading ── */
.scene-loading { display: flex; flex-direction: column; align-items: center; padding-top: 80px; gap: 16px; }
.scene-loading__orb { position: relative; width: 80px; height: 80px; display: flex; align-items: center; justify-content: center; }
.scene-loading__ring { position: absolute; inset: 0; border-radius: 50%; border: 2px solid rgba(100, 140, 255, 0.3); animation: scene-ring-spin 3s linear infinite; }
.scene-loading__core { font-size: 32px; }
@keyframes scene-ring-spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
.scene-loading__title { font-size: 20px; font-weight: 600; color: #c8d6ff; }
.scene-loading__desc { font-size: 14px; color: #8888aa; }
.scene-loading__btn { padding: 12px 40px; border-radius: 24px; background: linear-gradient(135deg, #5B6EF5, #8B5CF6); color: #fff; font-size: 16px; font-weight: 600; box-shadow: 0 4px 20px rgba(91, 110, 245, 0.35); transition: transform 0.2s; }
.scene-loading__btn:active { transform: scale(0.96); }

/* ── Debug ── */
.debug-panel { margin-top: 24px; padding: 16px; border-radius: 16px; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08); width: 100%; max-width: 320px; }
.debug-label { font-size: 13px; color: #7777aa; margin-bottom: 8px; display: block; }
.debug-input { height: 38px; padding: 0 12px; border-radius: 10px; background: rgba(255,255,255,0.06); color: #fff; font-size: 14px; margin-bottom: 8px; border: 1px solid rgba(255,255,255,0.1); }
.debug-btn { padding: 10px 20px; border-radius: 20px; background: rgba(91, 110, 245, 0.5); text-align: center; font-size: 14px; color: #fff; }

/* ── Scene Body ── */
.scene-body { display: flex; flex-direction: column; gap: 12px; padding-top: 8px; }

/* ── Scene Card Base ── */
.scene-card { position: relative; border-radius: 20px; padding: 18px; background: rgba(255,255,255,0.04); backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); border: 1px solid rgba(255,255,255,0.08); overflow: hidden; }
.scene-card__glow { position: absolute; top: -50%; left: -50%; width: 200%; height: 200%; background: radial-gradient(circle at 30% 20%, rgba(91,110,245,0.08) 0%, transparent 50%), radial-gradient(circle at 70% 80%, rgba(139,92,246,0.06) 0%, transparent 50%); pointer-events: none; }

/* ── Quick Card ── */
.quick-row { display: flex; align-items: center; gap: 16px; position: relative; z-index: 1; }
.quick-weather { display: flex; align-items: center; gap: 6px; }
.quick-weather__emoji { font-size: 36px; }
.quick-weather__temp { font-size: 28px; font-weight: 700; color: #fff; }
.quick-weather__text { font-size: 13px; color: #8888cc; }
.quick-divider { width: 1px; height: 44px; background: rgba(255,255,255,0.1); }
.quick-loc { flex: 1; }
.quick-loc__icon { font-size: 14px; }
.quick-loc__addr { font-size: 16px; font-weight: 600; color: #d0d8ff; display: block; }
.quick-loc__district { font-size: 12px; color: #7777aa; margin-top: 2px; }
.quick-vibe { display: flex; align-items: center; gap: 8px; margin-top: 12px; position: relative; z-index: 1; }
.quick-vibe__dot { width: 6px; height: 6px; border-radius: 50%; background: #5B6EF5; animation: vibe-pulse 2s ease-in-out infinite; }
@keyframes vibe-pulse { 0%, 100% { opacity: 1; box-shadow: 0 0 8px #5B6EF5; } 50% { opacity: 0.4; box-shadow: 0 0 2px #5B6EF5; } }
.quick-vibe__text { font-size: 14px; color: #aabbee; font-style: italic; }

/* ── Skeleton ── */
.card-skeleton { position: relative; z-index: 1; display: flex; flex-direction: column; gap: 10px; }
.sk-line { height: 14px; border-radius: 7px; background: linear-gradient(90deg, rgba(255,255,255,0.04) 25%, rgba(255,255,255,0.08) 50%, rgba(255,255,255,0.04) 75%); background-size: 200% 100%; animation: sk-shimmer 1.5s ease-in-out infinite; }
.sk-line--short { width: 40%; }
.sk-line--long { width: 85%; }
.sk-line--med { width: 60%; }
@keyframes sk-shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* ── Action Btns ── */
.scene-actions { display: flex; gap: 10px; }
.scene-action { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; padding: 16px 8px; border-radius: 18px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); transition: all 0.25s; }
.scene-action:active { background: rgba(91,110,245,0.1); border-color: rgba(91,110,245,0.3); transform: scale(0.97); }
.scene-action.disabled { opacity: 0.4; pointer-events: none; }
.scene-action__icon { font-size: 28px; }
.scene-action__label { font-size: 14px; font-weight: 600; color: #c8d6ff; }
.scene-action__hint { font-size: 11px; color: #6666aa; }

/* ── AI Loading ── */
.ai-loading { display: flex; flex-direction: column; align-items: center; gap: 14px; padding: 20px 0; }
.ai-loading__orb { position: relative; width: 56px; height: 56px; display: flex; align-items: center; justify-content: center; }
.ai-loading__ring { position: absolute; inset: 0; border-radius: 50%; border: 2px solid rgba(139, 92, 246, 0.3); animation: scene-ring-spin 2s linear infinite; }
.ai-loading__core { font-size: 24px; animation: core-glow 1.5s ease-in-out infinite; }
@keyframes core-glow { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
.ai-loading__text { font-size: 15px; color: #aabbee; }
.ai-loading__dots { display: flex; gap: 6px; }
.ai-loading__dot { width: 6px; height: 6px; border-radius: 50%; background: #8B5CF6; animation: dot-bounce 1.2s ease-in-out infinite; }
.ai-loading__dot:nth-child(2) { animation-delay: 0.2s; }
.ai-loading__dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes dot-bounce { 0%, 80%, 100% { transform: scale(0.5); opacity: 0.5; } 40% { transform: scale(1); opacity: 1; } }

/* ── Summary Card ── */
.scene-card--summary { text-align: center; }
.summary-icon { font-size: 32px; margin-bottom: 8px; }
.summary-text { font-size: 18px; font-weight: 600; color: #e0e4ff; line-height: 1.5; }
.summary-tags { display: flex; justify-content: center; gap: 8px; margin-top: 10px; }
.summary-tag { padding: 4px 12px; border-radius: 12px; background: rgba(91,110,245,0.12); font-size: 12px; color: #aabbee; }
.summary-tag--emo { background: rgba(245, 158, 11, 0.12); color: #fbbf24; }

/* ── Quote Card ── */
.scene-card--quote { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 20px; }
.quote-line { width: 40px; height: 1px; background: linear-gradient(90deg, transparent, rgba(139,92,246,0.4), transparent); }
.quote-text { font-size: 17px; font-style: italic; color: #c8d6ff; text-align: center; line-height: 1.6; }

/* ── Content Card ── */
.content-header { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.content-header__icon { font-size: 20px; }
.content-header__label { font-size: 15px; font-weight: 600; color: #c8d6ff; }
.content-body { font-size: 14px; color: #9999cc; line-height: 1.7; display: block; }
.content-copy { align-self: flex-end; margin-top: 10px; padding: 6px 14px; border-radius: 14px; background: rgba(91,110,245,0.15); font-size: 12px; color: #aabbff; transition: background 0.2s; }
.content-copy:active { background: rgba(91,110,245,0.3); }

/* ── Tip Card ── */
.tip-label { font-size: 14px; font-weight: 600; color: #c8d6ff; display: block; margin-bottom: 6px; }
.tip-text { font-size: 14px; color: #9999cc; line-height: 1.6; }

/* ── Poster Card ── */
.poster-label { font-size: 14px; font-weight: 600; color: #c8d6ff; display: block; margin-bottom: 6px; }
.poster-title { font-size: 22px; font-weight: 700; color: #fff; display: block; margin-bottom: 12px; background: linear-gradient(135deg, #5B6EF5, #c084fc); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }
.poster-prompts { display: flex; flex-direction: column; gap: 8px; }
.poster-prompt { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-radius: 10px; background: rgba(255,255,255,0.03); }
.poster-prompt__idx { width: 20px; height: 20px; border-radius: 50%; background: rgba(91,110,245,0.2); font-size: 11px; color: #aabbff; text-align: center; line-height: 20px; flex-shrink: 0; }
.poster-prompt__text { flex: 1; font-size: 12px; color: #8888cc; word-break: break-all; }
.poster-prompt__copy { font-size: 11px; color: #7777bb; flex-shrink: 0; }

/* ── POI Card ── */
.pois-title { font-size: 15px; font-weight: 600; color: #c8d6ff; display: block; margin-bottom: 12px; }
.pois-grid { display: flex; flex-wrap: wrap; gap: 8px; }
.pois-cat { flex: 0 0 calc(33.33% - 6px); padding: 10px 8px; border-radius: 12px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.05); text-align: center; transition: background 0.2s; }
.pois-cat:active { background: rgba(91,110,245,0.1); }
.pois-cat__icon { font-size: 20px; display: block; margin-bottom: 4px; }
.pois-cat__name { font-size: 12px; font-weight: 600; color: #aaaacc; display: block; }
.pois-cat__count { font-size: 10px; color: #6666aa; }
.pois-cat__sample { font-size: 10px; color: #555588; display: block; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ── Spacer ── */
.scene-spacer { height: 80px; }

/* ── Snackbar ── */
.snackbar { position: fixed; bottom: 40px; left: 50%; transform: translateX(-50%); padding: 12px 24px; border-radius: 14px; background: rgba(239,68,68,0.9); backdrop-filter: blur(10px); z-index: 1000; }
.snackbar__text { font-size: 14px; color: #fff; }

/* ── 语音按钮 ── */
.voice-btn-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 0 16px 40px;
  z-index: 10;
}
.voice-bubble {
  max-width: 80vw;
  padding: 12px 20px;
  margin-bottom: 14px;
  border-radius: 20px;
  background: rgba(30, 30, 60, 0.85);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
  min-height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s;
}
.voice-bubble--active {
  border-color: rgba(236, 72, 153, 0.4);
  box-shadow: 0 0 24px rgba(236, 72, 153, 0.15);
}
.voice-bubble__text {
  font-size: 15px;
  color: #e0e4ff;
  line-height: 1.5;
  text-align: center;
}
.voice-bubble__cursor {
  width: 2px;
  height: 18px;
  background: #ec4899;
  border-radius: 1px;
  animation: cursor-blink 0.8s ease-in-out infinite;
  margin-left: 4px;
}
@keyframes cursor-blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }
.voice-bubble__hint {
  font-size: 13px;
  color: #7777aa;
}
.voice-btn {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: linear-gradient(135deg, #5B6EF5, #8B5CF6);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 32px rgba(91, 110, 245, 0.35);
  transition: all 0.3s;
  cursor: pointer;
}
.voice-btn:active {
  transform: scale(1.1);
}
.voice-btn--active {
  background: linear-gradient(135deg, #ec4899, #f43f5e);
  box-shadow: 0 0 40px rgba(236, 72, 153, 0.5);
  animation: voice-breathe 1.5s ease-in-out infinite;
}
@keyframes voice-breathe {
  0%, 100% { transform: scale(1); box-shadow: 0 0 30px rgba(236, 72, 153, 0.4); }
  50% { transform: scale(1.08); box-shadow: 0 0 50px rgba(236, 72, 153, 0.6); }
}
.voice-btn__icon {
  font-size: 32px;
}

/* ── 周边发现弹窗 ── */
.discover-overlay {
  position: fixed; inset: 0; z-index: 100;
  background: rgba(0, 0, 0, 0.6);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  display: flex; align-items: flex-end; justify-content: center;
}
.discover-modal {
  position: relative; width: 100%; max-height: 75vh;
  background: linear-gradient(180deg, rgba(22, 22, 48, 0.98), rgba(14, 14, 30, 0.98));
  border-radius: 28px 28px 0 0;
  border: 1px solid rgba(167, 139, 250, 0.15);
  overflow: hidden;
  display: flex; flex-direction: column;
  animation: discover-slide-up 0.35s ease-out;
}
@keyframes discover-slide-up {
  from { transform: translateY(100%); }
  to { transform: translateY(0); }
}
.discover-modal__glow {
  position: absolute; top: -80px; left: 50%; transform: translateX(-50%);
  width: 200px; height: 200px;
  background: radial-gradient(circle, rgba(167, 139, 250, 0.12), transparent 70%);
  pointer-events: none;
}
.discover-modal__header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 24px 24px 0;
  position: relative; z-index: 1;
}
.discover-modal__title {
  font-size: 20px; font-weight: 700; color: #e0e4ff;
}
.discover-modal__close {
  width: 32px; height: 32px; border-radius: 50%;
  background: rgba(255,255,255,0.06);
  display: flex; align-items: center; justify-content: center;
  font-size: 16px; color: #8888aa;
  transition: background 0.2s;
}
.discover-modal__close:active { background: rgba(255,255,255,0.15); }
.discover-modal__msg {
  padding: 8px 24px 16px;
  font-size: 14px; color: #aabbee;
  position: relative; z-index: 1;
}
.discover-modal__list {
  flex: 1; padding: 0 24px;
  max-height: 40vh; overflow-y: auto;
  position: relative; z-index: 1;
}
.discover-item {
  display: flex; gap: 14px;
  padding: 16px;
  margin-bottom: 10px;
  border-radius: 16px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.06);
  animation: em-fade-in 0.4s ease-out both;
}
@keyframes em-fade-in {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}
.discover-item__icon {
  font-size: 28px; flex-shrink: 0;
  width: 44px; height: 44px;
  border-radius: 14px;
  background: rgba(167, 139, 250, 0.1);
  display: flex; align-items: center; justify-content: center;
}
.discover-item__body { flex: 1; min-width: 0; }
.discover-item__title {
  font-size: 16px; font-weight: 600; color: #e0e4ff;
  display: block; margin-bottom: 4px;
}
.discover-item__reason {
  font-size: 13px; color: #9999cc; line-height: 1.5;
  display: block; margin-bottom: 8px;
}
.discover-item__meta {
  display: flex; align-items: center; gap: 12px;
}
.discover-item__dist {
  font-size: 12px; color: #6666aa;
  padding: 3px 10px; border-radius: 10px;
  background: rgba(255,255,255,0.04);
}
.discover-item__nav {
  font-size: 12px; color: #aabbff;
  padding: 3px 10px; border-radius: 10px;
  background: rgba(91, 110, 245, 0.15);
}
.discover-item__nav:active { background: rgba(91, 110, 245, 0.3); }

.discover-modal__voice {
  padding: 16px 24px 32px;
  position: relative; z-index: 1;
}
.discover-modal__voice-bar {
  display: flex; align-items: center; gap: 10px;
  margin-bottom: 12px;
  padding: 10px 16px;
  border-radius: 14px;
  background: rgba(167, 139, 250, 0.08);
  border: 1px solid rgba(167, 139, 250, 0.2);
}
.discover-voice-wave {
  width: 24px; height: 24px;
  border-radius: 50%;
  background: rgba(167, 139, 250, 0.3);
  animation: wave-pulse 1s ease-in-out infinite;
}
@keyframes wave-pulse {
  0%, 100% { transform: scale(0.8); opacity: 0.6; }
  50% { transform: scale(1.2); opacity: 1; }
}
.discover-voice-hint {
  font-size: 13px; color: #aabbee;
}
.discover-modal__voice-btns {
  display: flex; gap: 10px;
}
.discover-voice-btn {
  flex: 1; text-align: center;
  padding: 12px 0; border-radius: 16px;
  font-size: 15px; font-weight: 600; color: #fff;
  background: linear-gradient(135deg, #5B6EF5, #8B5CF6);
  transition: transform 0.2s, opacity 0.2s;
}
.discover-voice-btn:active { transform: scale(0.96); opacity: 0.85; }
</style>
