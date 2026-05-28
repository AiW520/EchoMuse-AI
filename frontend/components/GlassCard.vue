<template>
  <view class="glass-card" :class="{ glow }" :style="customStyle">
    <slot />
  </view>
</template>

<script setup lang="ts">
defineProps<{
  glow?: boolean
  customStyle?: string | Record<string, string>
}>()
</script>

<style lang="scss" scoped>
.glass-card {
  position: relative;
  background: $em-grad-card;
  border: 1rpx solid $em-line;
  border-radius: $em-r-lg;
  padding: $em-sp-4;
  backdrop-filter: blur(28rpx);
  -webkit-backdrop-filter: blur(28rpx);
  box-shadow: $em-shadow-card;
  overflow: hidden;
}

.glass-card::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background:
    radial-gradient(120% 80% at 0% 0%, rgba(91,124,255,0.18), transparent 60%),
    radial-gradient(120% 80% at 100% 100%, rgba(167,139,250,0.14), transparent 60%);
  pointer-events: none;
  opacity: 0.9;
}

.glass-card::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  padding: 1rpx;
  background: $em-grad-border;
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
          mask-composite: exclude;
  opacity: 0.32;
  pointer-events: none;
}

.glass-card.glow {
  box-shadow: $em-shadow-glow-purple;
}
</style>
