<template>
  <view class="page">
    <AuroraBg />
    <view class="content em-safe-top em-safe-bottom">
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
        <view class="status__pill" :class="{ ok: bleConnected }">
          <view class="status__dot" />
          <text>BLE {{ bleConnected ? '已连接' : '未连接' }}</text>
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

      <!-- 最近灵感 / 项目 -->
      <view class="section">
        <view class="section__head">
          <text class="em-h2">最近灵感</text>
          <text class="section__more" @tap="go('/pages/history/index')">查看全部 ›</text>
        </view>

        <view v-if="recent.length === 0" class="empty">
          <GlassCard>
            <text class="empty__txt">还没有项目，按下「开始录音创作」记录第一个灵感吧。</text>
          </GlassCard>
        </view>

        <view v-else class="cards">
          <view
            v-for="p in recent"
            :key="p.id"
            class="cards__item"
            @tap="openProject(p.id)"
          >
            <GlassCard>
              <view class="cards__top">
                <text class="cards__title">{{ p.title }}</text>
                <text class="cards__time">{{ ago(p.updated_at) }}</text>
              </view>
              <text class="cards__summary">{{ p.summary }}</text>
              <view class="cards__tags">
                <text v-for="t in p.tags" :key="t" class="tag">{{ t }}</text>
              </view>
            </GlassCard>
          </view>
        </view>
      </view>
    </view>
    <NovaFab />
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import AIOrb from '@/components/AIOrb.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import NovaFab from '@/components/NovaFab.vue'
import { useProjectStore } from '@/stores/project'
import { useSettingsStore } from '@/stores/settings'
import { ago, formatDate } from '@/utils/format'
import { ping } from '@/services/api'
import { bleManager } from '@/services/ble'

const store = useProjectStore()
const settings = useSettingsStore()

const backendOk = ref<boolean | null>(null)
const aiConfigured = computed(() => settings.isAiConfigured)
const bleConnected = computed(() => bleManager.state.connected)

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
  { key: 'analyze',  title: 'AI 分析',  desc: '项目可行性 / MVP',     icon: '🧠', color: 'linear-gradient(135deg,#38BDF8,#5B7CFF)', url: '/pages/workspace/index' },
  { key: 'generate', title: '内容生成', desc: '博客 / 小红书 / 口播',  icon: '✦',  color: 'linear-gradient(135deg,#A78BFA,#F472B6)', url: '/pages/workspace/index' },
  { key: 'image',    title: '图像生成', desc: '封面 / 海报 / 概念图',  icon: '🖼', color: 'linear-gradient(135deg,#F472B6,#FB923C)', url: '/pages/image/index' },
  { key: 'history',  title: '历史项目', desc: '查看所有创作记录',       icon: '📁', color: 'linear-gradient(135deg,#34D399,#38BDF8)', url: '/pages/history/index' }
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

onMounted(() => {
  store.loadProjects()
  ping().then(() => (backendOk.value = true)).catch(() => (backendOk.value = false))
})
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx 80rpx; }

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
.section__more { font-size: 24rpx; color: $em-fg-3; }

.empty :deep(.glass-card) { padding: 36rpx; text-align: center; }
.empty__txt { color: $em-fg-3; font-size: 26rpx; }

.cards { display: flex; flex-direction: column; gap: 20rpx; }
.cards__top {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 12rpx;
}
.cards__title   { font-size: 30rpx; font-weight: 700; color: $em-fg-1; }
.cards__time    { font-size: 22rpx; color: $em-fg-3; }
.cards__summary { display: block; font-size: 26rpx; color: $em-fg-2; line-height: 1.55; }
.cards__tags    { margin-top: 16rpx; display: flex; flex-wrap: wrap; gap: 12rpx; }
.tag {
  font-size: 22rpx; padding: 6rpx 16rpx; border-radius: $em-r-pill;
  color: $em-fg-2; background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
}
</style>
