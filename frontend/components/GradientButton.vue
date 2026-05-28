<template>
  <view
    class="grad-btn"
    :class="[variant, { block, disabled }]"
    @tap="onTap"
  >
    <text class="grad-btn__label"><slot>开始</slot></text>
  </view>
</template>

<script setup lang="ts">
const props = withDefaults(defineProps<{
  variant?: 'primary' | 'ghost' | 'soft'
  block?: boolean
  disabled?: boolean
}>(), {
  variant: 'primary',
  block: false,
  disabled: false
})

const emit = defineEmits<{ (e: 'tap'): void }>()

function onTap() {
  if (props.disabled) return
  emit('tap')
}
</script>

<style lang="scss" scoped>
.grad-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 24rpx 48rpx;
  border-radius: $em-r-pill;
  font-weight: 600;
  user-select: none;
  transition: transform $em-dur-fast $em-ease, box-shadow $em-dur-base $em-ease;
}
.grad-btn.block { display: flex; width: 100%; }
.grad-btn:active { transform: scale(0.97); }
.grad-btn.disabled { opacity: 0.4; pointer-events: none; }

.grad-btn__label {
  font-size: $em-fs-body;
  color: $em-fg-1;
  letter-spacing: 1rpx;
}

.primary {
  background: $em-grad-primary;
  background-size: 200% 200%;
  box-shadow: $em-shadow-glow-blue;
  animation: btnFlow 6s linear infinite;
}

.ghost {
  background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
  backdrop-filter: blur(20rpx);
}

.soft {
  background: $em-grad-soft;
  border: 1rpx solid $em-line;
  backdrop-filter: blur(20rpx);
}

@keyframes btnFlow {
  0%   { background-position: 0% 50%; }
  100% { background-position: 200% 50%; }
}
</style>
