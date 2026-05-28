<template>
  <view class="page">
    <AuroraBg />
    <view class="content em-safe-top em-safe-bottom">
      <NavBar title="实时转写" :back="true">
        <template #right>
          <view class="copy" @tap="copyAll">复制</view>
        </template>
      </NavBar>

      <GlassCard class="summary em-fade-up">
        <view class="summary__row">
          <text class="summary__pill">已转写</text>
          <text class="summary__total">{{ store.transcript.length }} 段 · {{ duration }}</text>
        </view>
        <text class="summary__txt">{{ store.transcriptText || '尚未识别到内容，返回继续录音吧。' }}</text>
      </GlassCard>

      <!-- 非真实 ASR 警示 -->
      <view v-if="store.transcript.length > 0 && !store.isRealASR" class="source-warn">
        <view class="source-warn__icon">!</view>
        <view class="source-warn__body">
          <text class="source-warn__title">当前为模拟转写结果</text>
          <text class="source-warn__desc">
            由于未配置真实的语音识别服务（Whisper API），当前展示的内容为 AI 模拟或占位文本，
            <text class="source-warn__strong">并非您的真实录音内容</text>。
            请在「设置 → 后端 API 地址」中配置 Whisper API Key 以启用真实语音转写。
          </text>
        </view>
      </view>

      <view class="timeline">
        <view v-for="seg in store.transcript" :key="seg.id" class="timeline__item">
          <view class="timeline__dot" />
          <GlassCard class="timeline__card">
            <view class="timeline__head">
              <text class="timeline__time">{{ formatTime(seg.start) }} → {{ formatTime(seg.end) }}</text>
              <text class="timeline__conf" v-if="seg.confidence != null">{{ Math.round((seg.confidence ?? 0) * 100) }}%</text>
            </view>
            <text class="timeline__txt">{{ seg.text }}</text>
          </GlassCard>
        </view>

        <view v-if="store.transcript.length === 0" class="empty">
          <GlassCard>
            <text>没有转写内容。先去录音页录一段灵感吧。</text>
          </GlassCard>
        </view>
      </view>

      <view class="actions">
        <GradientButton variant="ghost" @tap="goBack">返回录音</GradientButton>
        <GradientButton :disabled="!store.transcriptText" @tap="goAnalyze">下一步 · AI 分析</GradientButton>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import { useProjectStore } from '@/stores/project'
import { copyToClipboard, formatTime } from '@/utils/format'

const store = useProjectStore()

const duration = computed(() => {
  const transcript = store.transcript
  const last = transcript.length > 0 ? transcript[transcript.length - 1] : null
  return last ? formatTime(last.end) : '00:00'
})

async function copyAll() {
  if (!store.transcriptText) return
  await copyToClipboard(store.transcriptText)
  uni.showToast({ icon: 'success', title: '已复制' })
}

function goBack() {
  uni.navigateBack({ delta: 1 })
}

function goAnalyze() {
  uni.navigateTo({ url: '/pages/analysis/index' })
}
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx 80rpx; }

.copy {
  padding: 12rpx 22rpx; border-radius: $em-r-pill;
  background: $em-grad-soft; border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}

.summary { padding: 28rpx; margin-top: 16rpx; }
.summary__row { display: flex; align-items: center; gap: 12rpx; margin-bottom: 14rpx; }
.summary__pill {
  padding: 6rpx 18rpx; border-radius: $em-r-pill;
  background: $em-grad-soft; border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.summary__total { font-size: 22rpx; color: $em-fg-3; }
.summary__txt { font-size: 28rpx; line-height: 1.6; color: $em-fg-1; }

.timeline { margin-top: 32rpx; padding-left: 16rpx; position: relative; }
.timeline::before {
  content: ''; position: absolute; left: 16rpx; top: 18rpx; bottom: 18rpx; width: 2rpx;
  background: linear-gradient(to bottom, rgba(91,124,255,0.6), rgba(244,114,182,0.4));
}
.timeline__item { position: relative; padding-left: 36rpx; margin-bottom: 20rpx; }
.timeline__dot {
  position: absolute; left: 8rpx; top: 32rpx; width: 18rpx; height: 18rpx; border-radius: 50%;
  background: $em-grad-aurora; box-shadow: 0 0 16rpx rgba(167,139,250,0.65);
}
.timeline__card { padding: 24rpx 28rpx; }
.timeline__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8rpx; }
.timeline__time { font-size: 22rpx; color: $em-fg-3; font-variant-numeric: tabular-nums; }
.timeline__conf { font-size: 22rpx; color: $em-accent-mint; }
.timeline__txt { font-size: 28rpx; line-height: 1.6; color: $em-fg-1; }

.empty :deep(.glass-card) { padding: 36rpx; text-align: center; color: $em-fg-3; }

.actions {
  display: flex; gap: 24rpx; margin-top: 48rpx;
  :deep(.grad-btn) { flex: 1; }
}

/* Source Warning Banner */
.source-warn {
  display: flex; gap: 18rpx; align-items: flex-start;
  margin-top: 20rpx; padding: 24rpx 28rpx;
  background: rgba(251, 191, 36, 0.08);
  border: 1rpx solid rgba(251, 191, 36, 0.25);
  border-radius: $em-r-md;
}
.source-warn__icon {
  width: 40rpx; height: 40rpx; border-radius: 50%;
  background: rgba(251, 191, 36, 0.25);
  display: flex; align-items: center; justify-content: center;
  font-size: 24rpx; font-weight: 700; color: #FBBF24; flex-shrink: 0;
}
.source-warn__body { flex: 1; }
.source-warn__title { display: block; font-size: 26rpx; font-weight: 700; color: #FBBF24; margin-bottom: 8rpx; }
.source-warn__desc { font-size: 24rpx; color: $em-fg-2; line-height: 1.5; }
.source-warn__strong { color: #FBBF24; font-weight: 600; }
</style>
