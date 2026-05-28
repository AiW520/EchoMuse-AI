<template>
  <view class="loader" :style="{ width: size + 'rpx', height: size + 'rpx' }">
    <view class="loader__ring" v-for="i in 3" :key="i" />
    <text class="loader__txt em-grad-text" v-if="text">{{ text }}</text>
  </view>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ size?: number; text?: string }>(), {
  size: 96,
  text: ''
})
</script>

<style lang="scss" scoped>
.loader {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.loader__ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 3rpx solid transparent;
  border-top-color: $em-accent-purple;
  border-right-color: $em-accent-blue;
  animation: spin 1.4s linear infinite;
}
.loader__ring:nth-child(2) { inset: 12rpx; animation-duration: 1.8s; opacity: 0.7; border-top-color: $em-accent-pink; }
.loader__ring:nth-child(3) { inset: 22rpx; animation-duration: 2.4s; opacity: 0.5; border-top-color: $em-accent-cyan; }
.loader__txt {
  position: absolute;
  font-size: 24rpx;
  font-weight: 600;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
