<template>
  <view class="wave" :class="{ active }">
    <view
      v-for="(h, i) in bars"
      :key="i"
      class="wave__bar"
      :style="{ height: h + 'rpx', animationDelay: (i * 60) + 'ms' }"
    />
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  active?: boolean
  count?: number
  level?: number   // 0..1 实时音量
}>(), {
  active: false,
  count: 28,
  level: 0.4
})

const bars = computed(() => {
  const out: number[] = []
  const n = props.count
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1)
    const env = Math.sin(t * Math.PI)
    const noise = 0.5 + Math.random() * 0.5
    const h = 24 + env * 96 * Math.max(0.1, props.level) * noise
    out.push(Math.round(h))
  }
  return out
})
</script>

<style lang="scss" scoped>
.wave {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8rpx;
  height: 220rpx;
  width: 100%;
}
.wave__bar {
  width: 8rpx;
  border-radius: $em-r-pill;
  background: $em-grad-aurora;
  background-size: 100% 200%;
  opacity: 0.65;
  transform-origin: center;
  transition: height $em-dur-fast $em-ease;
}
.wave.active .wave__bar {
  opacity: 1;
  animation: waveBeat 1.4s $em-ease infinite;
  box-shadow: 0 0 16rpx rgba(167,139,250,0.45);
}
@keyframes waveBeat {
  0%, 100% { transform: scaleY(0.55); }
  50%      { transform: scaleY(1.25); }
}
</style>
