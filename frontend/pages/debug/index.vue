<template>
  <view class="debug-page">
    <view class="debug-header">
      <text class="debug-title">🔍 调试页面</text>
    </view>
    
    <view class="debug-section">
      <view class="debug-item">
        <text class="debug-label">APP 启动状态:</text>
        <text class="debug-value" :class="{ ok: appLaunched }">{{ appLaunched ? '✅ 已启动' : '❌ 未启动' }}</text>
      </view>
      
      <view class="debug-item">
        <text class="debug-label">系统信息:</text>
        <text class="debug-value">{{ sysInfo }}</text>
      </view>
      
      <view class="debug-item">
        <text class="debug-label">运行平台:</text>
        <text class="debug-value">{{ platform }}</text>
      </view>
    </view>
    
    <view class="debug-section">
      <button class="debug-btn" @tap="goHome">跳转到首页</button>
      <button class="debug-btn" @tap="testStore">测试 Pinia Store</button>
      <button class="debug-btn" @tap="testApi">测试后端连接</button>
    </view>
    
    <view class="debug-section">
      <view class="debug-title">控制台日志:</view>
      <scroll-view scroll-y class="log-container">
        <text v-for="(log, i) in logs" :key="i" class="log-line">{{ log }}</text>
      </scroll-view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'

const appLaunched = ref(false)
const sysInfo = ref('加载中...')
const platform = ref('')
const logs = ref<string[]>([])

function addLog(msg: string) {
  const time = new Date().toLocaleTimeString()
  logs.value.unshift(`[${time}] ${msg}`)
  console.log(msg)
}

onMounted(() => {
  addLog('页面加载完成')
  try {
    appLaunched.value = true
    addLog('APP 标记为已启动')
    
    const sys = uni.getSystemInfoSync()
    sysInfo.value = `${sys.model} - ${sys.system}`
    platform.value = sys.platform
    addLog(`系统信息获取成功: ${sys.platform}`)
    
  } catch (e) {
    addLog(`初始化错误: ${JSON.stringify(e)}`)
  }
})

function goHome() {
  addLog('跳转到首页...')
  uni.reLaunch({ url: '/pages/home/index' })
}

function testStore() {
  addLog('测试 Store...')
  try {
    const settings = require('@/stores/settings')
    addLog('Store 加载成功')
  } catch (e) {
    addLog(`Store 错误: ${JSON.stringify(e)}`)
  }
}

function testApi() {
  addLog('测试后端连接...')
  uni.request({
    url: '/api/health',
    success: () => addLog('后端连接成功'),
    fail: (e) => addLog(`后端连接失败: ${JSON.stringify(e)}`)
  })
}
</script>

<style lang="scss" scoped>
.debug-page {
  min-height: 100vh;
  background: #0A0A14;
  padding: 40rpx;
}

.debug-header {
  margin-bottom: 40rpx;
}

.debug-title {
  font-size: 40rpx;
  font-weight: bold;
  color: #fff;
}

.debug-section {
  margin-bottom: 40rpx;
  padding: 24rpx;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 20rpx;
  border: 1px solid rgba(167, 139, 250, 0.2);
}

.debug-item {
  margin-bottom: 24rpx;
  display: flex;
  flex-direction: column;
  gap: 8rpx;
}

.debug-label {
  color: #A78BFA;
  font-size: 24rpx;
}

.debug-value {
  color: #fff;
  font-size: 28rpx;
  word-break: break-all;
  
  &.ok { color: #34D399; }
}

.debug-btn {
  width: 100%;
  margin-bottom: 16rpx;
  background: linear-gradient(135deg, #5B7CFF, #A78BFA);
  color: #fff;
  border: none;
  border-radius: 16rpx;
  padding: 24rpx;
  font-size: 28rpx;
  
  &:last-child { margin-bottom: 0; }
}

.log-container {
  height: 400rpx;
  background: rgba(0, 0, 0, 0.3);
  border-radius: 12rpx;
  padding: 16rpx;
}

.log-line {
  display: block;
  color: #CBD5E1;
  font-size: 22rpx;
  line-height: 1.8;
  margin-bottom: 8rpx;
}
</style>
