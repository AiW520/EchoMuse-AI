<template>
  <view class="nova-fab em-touch" :class="{ listening: isListening }" @tap="openNova">
    <view class="nova-fab__ring" />
    <text class="nova-fab__icon">✦</text>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { hapticLight } from '@/utils/platform'

const isListening = ref(false)

function openNova() {
  hapticLight()
  uni.navigateTo({ url: '/pages/nova/index' })
}
</script>

<style lang="scss" scoped>
.nova-fab {
  position: fixed; z-index: 999;
  /* 距离底部足够高，避免被输入栏/底部导航遮挡 */
  bottom: calc(220rpx + env(safe-area-inset-bottom, 0px));
  right: 28rpx;
  width: 96rpx; height: 96rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, #A78BFA 0%, #F8B4C8 100%);
  box-shadow: 0 8rpx 32rpx rgba(167, 139, 250, 0.45);
  transition: transform 0.15s cubic-bezier(0.22, 1, 0.36, 1),
              box-shadow 0.15s cubic-bezier(0.22, 1, 0.36, 1);
  -webkit-transform: translateZ(0);
  transform: translateZ(0);
}
.nova-fab:active {
  transform: scale(0.88);
  box-shadow: 0 4rpx 18rpx rgba(167, 139, 250, 0.35);
}
.nova-fab__ring {
  position: absolute; inset: -6rpx; border-radius: 50%;
  border: 2rpx solid rgba(167, 139, 250, 0.3);
  animation: nova-ring 2.5s ease-in-out infinite;
}
@keyframes nova-ring {
  0%, 100% { transform: scale3d(1,1,1); opacity: 0.5; }
  50% { transform: scale3d(1.12,1.12,1); opacity: 0; }
}
.nova-fab__icon {
  font-size: 36rpx; color: #fff; text-shadow: 0 2rpx 8rpx rgba(0,0,0,0.2);
}
.nova-fab.listening .nova-fab__ring {
  animation: nova-ring-listening 1s ease-in-out infinite;
  border-color: rgba(248, 180, 200, 0.5);
}
@keyframes nova-ring-listening {
  0%, 100% { transform: scale3d(1,1,1); opacity: 0.6; }
  50% { transform: scale3d(1.18,1.18,1); opacity: 0; }
}
</style>