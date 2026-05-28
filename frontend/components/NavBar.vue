<template>
  <view class="em-nav em-safe-top">
    <view class="em-nav__inner">
      <view class="em-nav__back" v-if="back" @tap="goBack">
        <text class="iconfont">‹</text>
      </view>
      <view class="em-nav__title em-grad-text">{{ title }}</view>
      <view class="em-nav__right"><slot name="right" /></view>
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps<{
  title: string
  back?: boolean
}>()

function goBack() {
  const pages = getCurrentPages?.() || []
  if (pages.length > 1) {
    uni.navigateBack({ delta: 1 })
  } else {
    uni.reLaunch({ url: '/pages/home/index' })
  }
}
</script>

<style lang="scss" scoped>
.em-nav {
  position: relative;
  z-index: 5;
  width: 100%;
}
.em-nav__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 32rpx 16rpx 32rpx;
}
.em-nav__back {
  width: 64rpx;
  height: 64rpx;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
  font-size: 48rpx;
  color: $em-fg-1;
  backdrop-filter: blur(18rpx);
  line-height: 1;
}
.em-nav__title {
  flex: 1;
  text-align: center;
  font-size: 34rpx;
  font-weight: 700;
  letter-spacing: 1rpx;
}
.em-nav__right { min-width: 64rpx; }
</style>
