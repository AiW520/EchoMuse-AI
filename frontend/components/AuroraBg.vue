<template>
  <view class="em-aurora-bg" aria-hidden="true">
    <view class="em-aurora" />
    <view class="em-grid" />
  </view>
</template>

<script setup lang="ts"></script>

<style lang="scss" scoped>
.em-aurora-bg {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  background: $em-bg-1;
}

.em-aurora {
  position: absolute;
  inset: -300rpx;
  background:
    radial-gradient(closest-side at 18% 12%, rgba(91,124,255,0.45), transparent 60%),
    radial-gradient(closest-side at 82% 22%, rgba(167,139,250,0.40), transparent 60%),
    radial-gradient(closest-side at 50% 88%, rgba(244,114,182,0.30), transparent 60%),
    radial-gradient(closest-side at 12% 80%, rgba(56,189,248,0.25), transparent 60%);
  filter: blur(60rpx);
  animation: aFloat 18s ease-in-out infinite alternate;
}

.em-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,0.04) 1rpx, transparent 1rpx),
    linear-gradient(90deg, rgba(255,255,255,0.04) 1rpx, transparent 1rpx);
  background-size: 80rpx 80rpx;
  mask-image: radial-gradient(ellipse at center, black 30%, transparent 75%);
  -webkit-mask-image: radial-gradient(ellipse at center, black 30%, transparent 75%);
  opacity: 0.55;
}

@keyframes aFloat {
  0%   { transform: translate3d(0,0,0) scale(1); }
  50%  { transform: translate3d(-40rpx,30rpx,0) scale(1.06); }
  100% { transform: translate3d(30rpx,-30rpx,0) scale(0.96); }
}
</style>
