<template>
  <view class="orb" :class="{ 'orb--pulse': pulse }" :style="orbStyle">
    <view class="orb__ring" v-for="i in 3" :key="i" :class="'orb__ring--' + i" :style="ringStyle" />
    <view class="orb__core" :style="coreStyle" />
    <view class="orb__hl" />
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  size?: number
  pulse?: boolean
  glowColor?: string
}>(), { size: 360, pulse: false, glowColor: '' })

const orbStyle = computed(() => ({
  width: props.size + 'rpx',
  height: props.size + 'rpx',
}))

const coreStyle = computed(() => {
  if (props.pulse && props.glowColor) {
    return { boxShadow: `0 0 40rpx ${props.glowColor}, 0 0 80rpx ${props.glowColor}33` }
  }
  return {}
})

const ringStyle = computed(() => {
  if (props.pulse && props.glowColor) {
    return { borderColor: props.glowColor + '99' }
  }
  return {}
})
</script>

<style lang="scss" scoped>
.orb {
  position: relative;
  display: inline-block;
}
.orb--pulse .orb__core {
  animation: orbBreath 3.4s $em-ease infinite, orbFlow 9s linear infinite, orbPulse 1.2s ease-in-out infinite;
}
@keyframes orbPulse {
  0%, 100% { transform: scale(0.96); }
  50%      { transform: scale(1.06); }
}
.orb__core {
  position: absolute;
  inset: 18%;
  border-radius: 50%;
  background: $em-grad-aurora;
  background-size: 200% 200%;
  filter: blur(2rpx);
  box-shadow: $em-shadow-glow-purple;
  animation: orbBreath 3.4s $em-ease infinite, orbFlow 9s linear infinite;
}
.orb__hl {
  position: absolute;
  inset: 22%;
  border-radius: 50%;
  background: radial-gradient(circle at 30% 25%, rgba(255,255,255,0.65), transparent 45%);
  mix-blend-mode: screen;
}
.orb__ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 2rpx solid rgba(167,139,250,0.35);
  animation: orbRing 3.8s $em-ease infinite;
}
.orb__ring--1 { animation-delay: 0s; }
.orb__ring--2 { animation-delay: 0.6s; inset: 6%; opacity: 0.7; }
.orb__ring--3 { animation-delay: 1.2s; inset: 12%; opacity: 0.5; }

@keyframes orbBreath {
  0%, 100% { transform: scale(0.96); }
  50%      { transform: scale(1.04); }
}
@keyframes orbFlow {
  0%   { background-position: 0% 50%; }
  100% { background-position: 200% 50%; }
}
@keyframes orbRing {
  0%   { transform: scale(0.85); opacity: 0.7; }
  100% { transform: scale(1.4);  opacity: 0; }
}
</style>
