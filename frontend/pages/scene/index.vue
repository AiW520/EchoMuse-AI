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
import type { ScenePoi } from '@/services/api/scene'

const store = useSceneStore()

const debugMode = ref(false)
const debugLng = ref('121.473701')
const debugLat = ref('31.230416')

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

  if (!store.locationReady) {
    const ok = await store.fetchLocation()
    if (!ok) {
      store.error = '无法获取定位，请检查定位权限或手动输入坐标'
      debugMode.value = true
      return
    }
  }

  await store.loadQuick()
  store.loadFull()
}

async function doRefreshScene() {
  store.reset()
  store.aiLoading.value = false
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
</style>