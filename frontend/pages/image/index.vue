<template>
  <view class="page">
    <AuroraBg />
    <scroll-view
      scroll-y
      class="content em-scroll"
      :enhanced="true"
      :show-scrollbar="false"
      :scroll-with-animation="true"
    >
      <view class="content-inner em-safe-top em-safe-bottom">
        <NavBar title="AI 创作工作室" :back="true" />

      <!-- 类型切换 -->
      <view class="tabs">
        <view
          v-for="t in tabs"
          :key="t.key"
          class="tabs__item"
          :class="{ active: type === t.key }"
          @tap="type = t.key"
        >
          <text class="tabs__icon">{{ t.icon }}</text>
          <text class="tabs__label">{{ t.label }}</text>
        </view>
      </view>

      <!-- 通用控制 -->
      <GlassCard class="ctrl em-fade-up">
        <!-- 图像 -->
        <view v-if="type === 'image'">
          <view class="ctrl__row">
            <text class="ctrl__label">风格</text>
            <view class="ctrl__chips">
              <view
                v-for="s in imageStyles"
                :key="s.key"
                class="chip"
                :class="{ active: style === s.key }"
                @tap="style = s.key"
              >{{ s.label }}</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">数量</text>
            <view class="ctrl__chips">
              <view
                v-for="n in [2, 4, 6, 8]"
                :key="n"
                class="chip"
                :class="{ active: count === n }"
                @tap="count = n"
              >{{ n }}</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">输入主题（可选）</text>
            <view class="ctrl__input-wrap">
              <input
                v-model="customPrompt"
                class="ctrl__input"
                placeholder="输入图像主题或描述..."
                placeholder-class="ctrl__input-placeholder"
              />
            </view>
          </view>
        </view>

        <!-- 视频 -->
        <view v-else-if="type === 'video'">
          <view class="ctrl__row">
            <text class="ctrl__label">画幅</text>
            <view class="ctrl__chips">
              <view
                v-for="r in ['16:9','9:16','1:1','21:9']"
                :key="r"
                class="chip"
                :class="{ active: aspect === r }"
                @tap="aspect = r"
              >{{ r }}</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">时长</text>
            <view class="ctrl__chips">
              <view
                v-for="d in [4, 8, 12, 16]"
                :key="d"
                class="chip"
                :class="{ active: duration === d }"
                @tap="duration = d"
              >{{ d }}s</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">输入主题（可选）</text>
            <view class="ctrl__input-wrap">
              <input
                v-model="customPrompt"
                class="ctrl__input"
                placeholder="输入视频主题或描述..."
                placeholder-class="ctrl__input-placeholder"
              />
            </view>
          </view>
        </view>

        <!-- PPT -->
        <view v-else-if="type === 'ppt'">
          <view class="ctrl__row">
            <text class="ctrl__label">页数</text>
            <view class="ctrl__chips">
              <view
                v-for="p in [6, 10, 16, 24]"
                :key="p"
                class="chip"
                :class="{ active: pages === p }"
                @tap="pages = p"
              >{{ p }} 页</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">输入主题（可选）</text>
            <view class="ctrl__input-wrap">
              <input
                v-model="customPrompt"
                class="ctrl__input"
                placeholder="输入PPT主题或描述..."
                placeholder-class="ctrl__input-placeholder"
              />
            </view>
          </view>
          <text class="ctrl__hint">将以输入内容 + AI 分析作为大纲，自动生成结构化幻灯片。</text>
        </view>

        <!-- 音频 -->
        <view v-else-if="type === 'audio'">
          <view class="ctrl__row">
            <text class="ctrl__label">情绪</text>
            <view class="ctrl__chips">
              <view
                v-for="m in audioMoods"
                :key="m.key"
                class="chip"
                :class="{ active: mood === m.key }"
                @tap="mood = m.key"
              >{{ m.label }}</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">时长</text>
            <view class="ctrl__chips">
              <view
                v-for="d in [30, 60, 90, 120]"
                :key="d"
                class="chip"
                :class="{ active: duration === d }"
                @tap="duration = d"
              >{{ d }}s</view>
            </view>
          </view>
          <view class="ctrl__row">
            <text class="ctrl__label">输入主题（可选）</text>
            <view class="ctrl__input-wrap">
              <input
                v-model="customPrompt"
                class="ctrl__input"
                placeholder="输入音乐主题或情绪描述..."
                placeholder-class="ctrl__input-placeholder"
              />
            </view>
          </view>
        </view>

        <view class="ctrl__cta">
          <GradientButton :disabled="store.isGenerating" @tap="run">
            {{ ctaText }}
          </GradientButton>
        </view>

        <view v-if="!isConfigured" class="ctrl__warn">
          <text>⚠ 未配置 AI 服务，去「设置 → AI 服务」填入 baseUrl 与 API Key。</text>
          <text class="ctrl__warn-link" @tap="goSettings">前往设置 ›</text>
        </view>

        <view v-if="store.lastPrompt" class="ctrl__prompt">
          <text class="ctrl__prompt-label">AI Prompt</text>
          <text class="ctrl__prompt-txt">{{ store.lastPrompt }}</text>
        </view>
      </GlassCard>

      <!-- 加载占位 -->
      <view v-if="store.isGenerating" class="loading">
        <AILoader :size="120" :text="loadingText" />
        <text class="loading__txt em-grad-text">{{ loadingText }} ...</text>
      </view>

      <!-- 图像瀑布流 -->
      <view v-if="type === 'image' && store.images.length" class="grid">
        <view
          v-for="img in store.images"
          :key="img.id"
          class="grid__item"
          @tap="previewImage(img.url)"
        >
          <image :src="img.url" class="grid__img" mode="aspectFill" />
          <view class="grid__shade" />
          <text class="grid__prompt">{{ truncate(img.prompt) }}</text>
        </view>
      </view>

      <!-- 视频列表 -->
      <view v-else-if="type === 'video' && store.videos.length" class="media">
        <view v-for="v in store.videos" :key="v.id" class="media__item">
          <GlassCard>
            <video
              :src="v.url"
              class="media__video"
              :controls="true"
              :poster="v.cover"
              :show-fullscreen-btn="true"
            />
            <view class="media__meta">
              <text class="media__pill">{{ v.aspect_ratio }} · {{ v.duration }}s</text>
              <text class="media__btn" @tap="copy(v.url)">复制链接</text>
            </view>
            <text class="media__prompt">{{ truncate(v.prompt) }}</text>
          </GlassCard>
        </view>
      </view>

      <!-- PPT 列表 -->
      <view v-else-if="type === 'ppt' && store.ppts.length" class="media">
        <view v-for="p in store.ppts" :key="p.id" class="media__item">
          <GlassCard>
            <view class="ppt">
              <view class="ppt__cover em-grad-text">PPT</view>
              <view class="ppt__meta">
                <text class="ppt__title">{{ p.title || '未命名 PPT' }}</text>
                <text class="ppt__sub">{{ p.pages || '-' }} 页 · {{ formatDate(p.created_at) }}</text>
              </view>
            </view>
            <view class="media__meta">
              <text class="media__btn" @tap="openExternal(p.url)">打开</text>
              <text class="media__btn" @tap="copy(p.url)">复制链接</text>
            </view>
          </GlassCard>
        </view>
      </view>

      <!-- 音频列表 -->
      <view v-else-if="type === 'audio' && store.audios.length" class="media">
        <view v-for="a in store.audios" :key="a.id" class="media__item">
          <GlassCard>
            <view class="audio">
              <view class="audio__orb em-breath" />
              <view class="audio__meta">
                <text class="audio__title">{{ a.title || 'EchoMuse 配乐' }}</text>
                <text class="audio__sub">{{ a.duration ?? '-' }}s · {{ formatDate(a.created_at) }}</text>
              </view>
            </view>
            <view class="media__meta">
              <text class="media__btn" @tap="openExternal(a.url)">在浏览器播放</text>
              <text class="media__btn" @tap="copy(a.url)">复制链接</text>
            </view>
          </GlassCard>
        </view>
      </view>

      <!-- 空态 -->
      <view v-else class="empty">
        <GlassCard>
          <text>{{ emptyHint }}</text>
        </GlassCard>
      </view>
      </view>
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch, onMounted } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import AILoader from '@/components/AILoader.vue'
import { useProjectStore } from '@/stores/project'
import { useSettingsStore } from '@/stores/settings'
import { GenerationError } from '@/services/generation/generation-service'
import { copyToClipboard, formatDate } from '@/utils/format'

type Tab = 'image' | 'video' | 'ppt' | 'audio'

const store = useProjectStore()
const settings = useSettingsStore()

const tabs: { key: Tab; label: string; icon: string }[] = [
  { key: 'image', label: '图像', icon: '🖼' },
  { key: 'video', label: '视频', icon: '🎬' },
  { key: 'ppt',   label: 'PPT', icon: '📑' },
  { key: 'audio', label: '音频', icon: '🎧' }
]

const type = ref<Tab>('image')

// 从 URL 参数读取类型
onLoad((options: any) => {
  if (options?.type && ['image', 'video', 'ppt', 'audio'].includes(options.type)) {
    type.value = options.type as Tab
  }
})

// 当切换类型时，清空 lastPrompt 或重新生成
watch(type, async (newType) => {
  store.lastPrompt = ''
})

const imageStyles = [
  { key: 'cinematic neon tech',  label: '电影霓虹' },
  { key: 'glassmorphism aurora', label: '极光毛玻璃' },
  { key: 'futuristic startup',   label: '未来创业' },
  { key: 'minimal apple style',  label: '极简苹果' },
  { key: 'ai brand poster',      label: '品牌海报' }
]
const audioMoods = [
  { key: 'cinematic ambient electronic, dreamy, uplifting', label: '电影氛围' },
  { key: 'lofi chill, soft beats, calm',                    label: 'lofi' },
  { key: 'epic orchestral, hero, futuristic',               label: '史诗' },
  { key: 'tech house, energetic, futuristic synth',         label: '电子律动' }
]

const style = ref(imageStyles[0].key)
const count = ref(4)
const aspect = ref('16:9')
const duration = ref(8)
const pages = ref(10)
const mood = ref(audioMoods[0].key)
const customPrompt = ref('')

const isConfigured = computed(() => settings.isAiConfigured)

const ctaText = computed(() => {
  if (store.isGenerating) {
    return ({ image: '正在创作图像…', video: '正在合成视频…', ppt: '正在排版 PPT…', audio: '正在生成音频…' } as Record<Tab, string>)[type.value]
  }
  return ({ image: '生成图像', video: '生成视频', ppt: '生成 PPT', audio: '生成音频' } as Record<Tab, string>)[type.value]
})

const loadingText = computed(() => ctaText.value.replace('正在', '').replace('…', ''))

const emptyHint = computed(() => {
  const text = store.transcriptText
  if (!text) return '还没有语音内容。先去录音并完成转写，再回来创作。'
  return ({
    image: '点击「生成图像」开始创作。',
    video: '点击「生成视频」开始 AI 合成。视频任务通常需要 30s ~ 数分钟。',
    ppt:   '点击「生成 PPT」让 AI 把你的灵感整理成结构化幻灯片。',
    audio: '点击「生成音频」生成与你内容相匹配的配乐 / BGM。'
  } as Record<Tab, string>)[type.value]
})

async function run() {
  if (!store.transcriptText && !customPrompt.value) {
    uni.showToast({ icon: 'none', title: '请先完成语音转写或输入文字主题' })
    return
  }
  if (!isConfigured.value) {
    uni.showToast({ icon: 'none', title: '请先配置 AI 服务' })
    return
  }
  try {
    if (type.value === 'image') {
      await store.runImages(count.value, style.value, customPrompt.value)
    } else if (type.value === 'video') {
      await store.runVideo({ aspectRatio: aspect.value, duration: duration.value, prompt: customPrompt.value })
    } else if (type.value === 'ppt') {
      await store.runPPT({ pages: pages.value, prompt: customPrompt.value })
    } else if (type.value === 'audio') {
      await store.runAudio({ duration: duration.value, style: mood.value, prompt: customPrompt.value })
    }
  } catch (e: any) {
    const msg = e instanceof GenerationError
      ? `[${e.code}] ${e.message}`
      : (e?.message || '生成失败')
    uni.showToast({ icon: 'none', title: msg, duration: 3000 })
  }
}

function previewImage(url: string) {
  uni.previewImage({ urls: store.images.map((i) => i.url), current: url })
}

function truncate(s: string, n = 80) {
  return s && s.length > n ? s.slice(0, n) + '…' : s
}

async function copy(text: string) {
  await copyToClipboard(text)
  uni.showToast({ icon: 'success', title: '已复制' })
}

function openExternal(url: string) {
  // #ifdef H5
  if (typeof window !== 'undefined') window.open(url, '_blank')
  // #endif
  // #ifdef APP-PLUS
  ;(plus as any)?.runtime?.openURL(url)
  // #endif
  // #ifndef H5 || APP-PLUS
  copyToClipboard(url).then(() => uni.showToast({ icon: 'success', title: '链接已复制' }))
  // #endif
}

function goSettings() {
  uni.navigateTo({ url: '/pages/settings/index' })
}
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { 
  position: relative; z-index: 1; 
  height: 100vh; 
  box-sizing: border-box;
}
.content-inner { padding: 0 32rpx 80rpx; }

.tabs {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 12rpx; margin-top: 16rpx;
}
.tabs__item {
  display: flex; flex-direction: column; align-items: center; gap: 8rpx;
  padding: 18rpx 8rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  transition: all $em-dur-base $em-ease;
}
.tabs__item.active {
  background: $em-grad-soft;
  border-color: rgba(167,139,250,0.55);
  box-shadow: 0 0 24rpx rgba(167,139,250,0.35);
}
.tabs__icon  { font-size: 30rpx; }
.tabs__label { font-size: 22rpx; color: $em-fg-1; }

.ctrl { padding: 28rpx; margin-top: 24rpx; }
.ctrl__row { display: flex; align-items: flex-start; gap: 16rpx; margin-bottom: 18rpx; }
.ctrl__label { width: 80rpx; font-size: 24rpx; color: $em-fg-3; padding-top: 8rpx; }
.ctrl__chips { display: flex; flex-wrap: wrap; gap: 12rpx; flex: 1; }
.chip {
  padding: 12rpx 22rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-2;
  transition: all $em-dur-base $em-ease;
}
.chip.active {
  color: $em-fg-1;
  background: $em-grad-soft;
  border-color: rgba(167,139,250,0.55);
  box-shadow: 0 0 18rpx rgba(167,139,250,0.35);
}
.ctrl__hint { font-size: 22rpx; color: $em-fg-3; line-height: 1.55; }
.ctrl__cta { margin-top: 12rpx;
  :deep(.grad-btn) { width: 100%; }
}
.ctrl__warn {
  margin-top: 18rpx; padding: 18rpx; border-radius: $em-r-md;
  background: rgba(248,113,113,0.08); border: 1rpx solid rgba(248,113,113,0.3);
  color: $em-fg-1; font-size: 22rpx; display: flex; flex-direction: column; gap: 6rpx;
}
.ctrl__warn-link { color: $em-accent-cyan; }
.ctrl__prompt { margin-top: 24rpx; padding: 18rpx; border-radius: $em-r-md; background: rgba(0,0,0,0.25); }
.ctrl__prompt-label { font-size: 22rpx; color: $em-fg-3; }
.ctrl__prompt-txt   { display: block; margin-top: 6rpx; font-size: 24rpx; color: $em-fg-2; line-height: 1.6; }

.loading {
  margin-top: 56rpx;
  display: flex; flex-direction: column; align-items: center; gap: 18rpx;
}
.loading__txt { font-size: 26rpx; }

.grid { margin-top: 32rpx; display: grid; grid-template-columns: repeat(2, 1fr); gap: 18rpx; }
.grid__item {
  position: relative; aspect-ratio: 1/1; border-radius: $em-r-lg;
  overflow: hidden; border: 1rpx solid $em-line-strong; box-shadow: $em-shadow-card;
}
.grid__img { width: 100%; height: 100%; }
.grid__shade {
  position: absolute; inset: auto 0 0 0; height: 60%;
  background: linear-gradient(to top, rgba(0,0,0,0.7), transparent); pointer-events: none;
}
.grid__prompt {
  position: absolute; left: 16rpx; right: 16rpx; bottom: 16rpx;
  font-size: 22rpx; color: rgba(255,255,255,0.85); line-height: 1.4;
}

.media { margin-top: 32rpx; display: flex; flex-direction: column; gap: 20rpx; }
.media__video { width: 100%; height: 420rpx; border-radius: $em-r-md; background: #000; }
.media__meta {
  display: flex; align-items: center; justify-content: space-between;
  margin-top: 14rpx; gap: 12rpx; flex-wrap: wrap;
}
.media__pill {
  padding: 6rpx 18rpx; border-radius: $em-r-pill;
  background: $em-grad-soft; border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.media__btn {
  padding: 8rpx 20rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.media__prompt { display: block; margin-top: 12rpx; font-size: 22rpx; color: $em-fg-3; line-height: 1.55; }

.ppt { display: flex; align-items: center; gap: 20rpx; }
.ppt__cover {
  width: 140rpx; height: 100rpx; border-radius: $em-r-md;
  background: $em-grad-card; border: 1rpx solid $em-line-strong;
  display: flex; align-items: center; justify-content: center;
  font-size: 36rpx; font-weight: 800; letter-spacing: 2rpx;
}
.ppt__meta { display: flex; flex-direction: column; gap: 6rpx; }
.ppt__title { font-size: 28rpx; color: $em-fg-1; font-weight: 700; }
.ppt__sub   { font-size: 22rpx; color: $em-fg-3; }

.audio { display: flex; align-items: center; gap: 20rpx; margin-bottom: 14rpx; }
.audio__orb {
  width: 80rpx; height: 80rpx; border-radius: 50%;
  background: $em-grad-aurora; box-shadow: $em-shadow-glow-purple;
}
.audio__meta { display: flex; flex-direction: column; gap: 6rpx; }
.audio__title { font-size: 28rpx; color: $em-fg-1; font-weight: 700; }
.audio__sub   { font-size: 22rpx; color: $em-fg-3; }
.audio__player { width: 100%; }

.empty :deep(.glass-card) { padding: 36rpx; text-align: center; color: $em-fg-3; margin-top: 32rpx; }
</style>
