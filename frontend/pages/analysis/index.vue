<template>
  <view class="page">
    <AuroraBg />
    <scroll-view
      scroll-y
      class="content em-safe-top em-safe-bottom"
      :enhanced="true"
      :show-scrollbar="false"
    >
      <NavBar title="AI 思维分析" :back="true" />

      <GlassCard class="head em-fade-up">
        <view class="head__row">
          <AIOrb :size="120" />
          <view class="head__meta">
            <text class="head__title em-grad-text">AI 思维树正在生成</text>
            <text class="head__sub">根据你的语音内容，进行 10 维度结构化分析</text>
          </view>
        </view>

        <view class="head__cta">
          <GradientButton :disabled="store.isAnalyzing || !store.transcriptText" @tap="run">
            {{ store.analysis ? '重新分析' : '开始分析' }}
          </GradientButton>
          <GradientButton variant="ghost" :disabled="!store.analysis" @tap="goNext">下一步 · 内容生成</GradientButton>
        </view>
      </GlassCard>

      <view v-if="store.isAnalyzing" class="loading">
        <AILoader :size="160" text="思考中" />
        <text class="loading__txt em-grad-text">AI 正在分析项目定位、市场、商业模式 ...</text>
      </view>

      <view v-else-if="store.analysis" class="grid">
        <view v-for="(it, i) in items" :key="it.key" class="grid__col" :style="{ animationDelay: (i * 60) + 'ms' }">
          <GlassCard>
            <view class="grid__head">
              <view class="grid__icon" :style="{ background: it.color }">{{ it.icon }}</view>
              <text class="grid__title">{{ it.title }}</text>
            </view>
            <text class="grid__txt">{{ store.analysis![it.key] }}</text>
          </GlassCard>
        </view>
      </view>

      <view v-else class="empty">
        <GlassCard>
          <text v-if="!store.transcriptText">尚无转写内容，先去录音并完成转写。</text>
          <text v-else>点击「开始分析」让 AI 思考你的灵感。</text>
        </GlassCard>
      </view>

      <view class="spacer" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import AIOrb from '@/components/AIOrb.vue'
import AILoader from '@/components/AILoader.vue'
import { useProjectStore } from '@/stores/project'
import type { AIAnalysis } from '@/types'

const store = useProjectStore()

const items: { key: keyof AIAnalysis; title: string; icon: string; color: string }[] = [
  { key: 'positioning',     title: '项目定位',     icon: '✦', color: 'linear-gradient(135deg,#5B7CFF,#A78BFA)' },
  { key: 'user_persona',    title: '用户画像',     icon: '👥', color: 'linear-gradient(135deg,#38BDF8,#5B7CFF)' },
  { key: 'scenarios',       title: '使用场景',     icon: '🌆', color: 'linear-gradient(135deg,#A78BFA,#F472B6)' },
  { key: 'market',          title: '市场分析',     icon: '📊', color: 'linear-gradient(135deg,#34D399,#38BDF8)' },
  { key: 'pain_points',     title: '用户痛点',     icon: '⚡', color: 'linear-gradient(135deg,#FB923C,#F472B6)' },
  { key: 'business_model',  title: '商业模式',     icon: '💎', color: 'linear-gradient(135deg,#5B7CFF,#34D399)' },
  { key: 'mvp',             title: 'MVP 建议',     icon: '🚀', color: 'linear-gradient(135deg,#A78BFA,#5B7CFF)' },
  { key: 'tech_stack',      title: '技术建议',     icon: '🧩', color: 'linear-gradient(135deg,#38BDF8,#34D399)' },
  { key: 'risks',           title: '风险分析',     icon: '🛡', color: 'linear-gradient(135deg,#F87171,#A78BFA)' },
  { key: 'optimization',    title: '优化建议',     icon: '🔮', color: 'linear-gradient(135deg,#A78BFA,#F472B6)' }
]

async function run() {
  if (!store.transcriptText) {
    uni.showToast({ icon: 'none', title: '请先完成语音转写' })
    return
  }
  try {
    await store.runAnalysis()
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '分析失败' })
  }
}

function goNext() {
  uni.navigateTo({ url: '/pages/generate/index' })
}
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx; height: 100vh; box-sizing: border-box; }

.head { padding: 32rpx; margin-top: 16rpx; }
.head__row { display: flex; align-items: center; gap: 24rpx; }
.head__meta { display: flex; flex-direction: column; }
.head__title { font-size: 36rpx; font-weight: 800; }
.head__sub { font-size: 24rpx; color: $em-fg-3; margin-top: 6rpx; }
.head__cta { display: flex; gap: 20rpx; margin-top: 28rpx; flex-wrap: wrap;
  :deep(.grad-btn) { flex: 1; min-width: 240rpx; }
}

.loading {
  margin-top: 80rpx;
  display: flex; flex-direction: column; align-items: center; gap: 24rpx;
}
.loading__txt { font-size: 26rpx; }

.grid { margin-top: 32rpx; display: grid; grid-template-columns: repeat(2, 1fr); gap: 20rpx; }
.grid__col { animation: emFadeUp $em-dur-slow $em-ease both; }
.grid__head { display: flex; align-items: center; gap: 14rpx; margin-bottom: 14rpx; }
.grid__icon {
  width: 56rpx; height: 56rpx; border-radius: $em-r-md;
  display: flex; align-items: center; justify-content: center;
  font-size: 28rpx; color: #fff;
}
.grid__title { font-size: 28rpx; color: $em-fg-1; font-weight: 700; }
.grid__txt   { font-size: 26rpx; color: $em-fg-2; line-height: 1.6; white-space: pre-wrap; }

.empty :deep(.glass-card) { padding: 36rpx; text-align: center; color: $em-fg-3; }

.spacer { height: 100rpx; }

@keyframes emFadeUp {
  from { opacity: 0; transform: translateY(24rpx); }
  to   { opacity: 1; transform: translateY(0); }
}
</style>