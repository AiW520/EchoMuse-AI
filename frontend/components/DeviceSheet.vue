<template>
  <view v-if="visible" class="ds">
    <view class="ds__mask" @tap="close" />
    <view class="ds__sheet em-safe-bottom">
      <!-- Header -->
      <view class="ds__head">
        <text class="ds__title em-grad-text">设备管理</text>
        <view class="ds__close" @tap="close">×</view>
      </view>

      <!-- Connected Device Info -->
      <view v-if="ble.state.connected" class="ds__connected">
        <view class="ds__device-card">
          <view class="ds__device-orb ds__device-orb--on" />
          <view class="ds__device-info">
            <text class="ds__device-name">{{ ble.state.device?.name || '未知设备' }}</text>
            <text class="ds__device-id">{{ ble.state.device?.deviceId?.slice(-8) }}</text>
          </view>
          <view v-if="ble.state.battery != null" class="ds__battery">
            <text class="ds__battery-val">{{ ble.state.battery }}%</text>
          </view>
        </view>

        <!-- Device Details -->
        <view class="ds__details">
          <view class="ds__detail" v-if="ble.state.sn">
            <text class="ds__detail-label">序列号</text>
            <text class="ds__detail-val">{{ ble.state.sn }}</text>
          </view>
          <view class="ds__detail" v-if="ble.state.firmware">
            <text class="ds__detail-label">固件</text>
            <text class="ds__detail-val">{{ ble.state.firmware }}</text>
          </view>
          <view class="ds__detail">
            <text class="ds__detail-label">录音通道</text>
            <text class="ds__detail-val" :class="{ ok: ble.state.channelsReady }">
              {{ ble.state.channelsReady ? '就绪' : '未就绪' }}
            </text>
          </view>
        </view>

        <view class="ds__actions">
          <view class="ds__btn ds__btn--refresh" @tap="refreshInfo">刷新信息</view>
          <view class="ds__btn ds__btn--disconnect" @tap="doDisconnect">断开连接</view>
        </view>
      </view>

      <!-- Scan Section -->
      <view v-else class="ds__scan">
        <view class="ds__scan-head">
          <text class="ds__scan-title">{{ ble.state.scanning ? '正在扫描…' : '附近设备' }}</text>
          <view class="ds__btn ds__btn--scan" @tap="doScan">
            {{ ble.state.scanning ? '停止' : '扫描' }}
          </view>
        </view>

        <view v-if="ble.state.discoveredDevices.length === 0" class="ds__empty">
          <text>{{ ble.state.scanning ? '搜索中，请确保设备已开机…' : '点击扫描发现附近 BLE 设备' }}</text>
        </view>

        <scroll-view scroll-y class="ds__list">
          <view
            v-for="d in ble.state.discoveredDevices"
            :key="d.deviceId"
            class="ds__item"
            @tap="doConnect(d)"
          >
            <view class="ds__item-signal">
              <view class="ds__bar" v-for="i in 3" :key="i"
                :class="{ active: signalLevel(d.rssi) >= i }" />
            </view>
            <view class="ds__item-info">
              <text class="ds__item-name">{{ d.name || '未知' }}</text>
              <text class="ds__item-id">{{ d.deviceId.slice(-8) }}</text>
            </view>
            <view class="ds__btn ds__btn--connect">连接</view>
          </view>
        </scroll-view>
      </view>

      <!-- Permission Warning -->
      <view v-if="!ble.state.permissionGranted && ble.state.initialized" class="ds__warn">
        <text>需要蓝牙和位置权限才能扫描设备</text>
        <view class="ds__btn ds__btn--scan" @tap="doRequestPermission">授予权限</view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { bleManager, type BleDevice } from '@/services/ble'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ (e: 'close'): void }>()
const ble = bleManager

function close() { emit('close') }

function signalLevel(rssi?: number): number {
  if (!rssi || rssi < -90) return 0
  if (rssi > -50) return 3
  if (rssi > -70) return 2
  return 1
}

async function doScan() {
  if (ble.state.scanning) {
    await ble.stopScan()
  } else {
    if (!ble.state.permissionGranted) await ble.requestPermissions()
    await ble.scan(5000)
  }
}

async function doConnect(d: BleDevice) {
  try {
    uni.showLoading({ title: '连接中…' })
    await ble.connect(d)
    await ble.getDeviceInfo()
    uni.hideLoading()
    uni.showToast({ icon: 'success', title: '已连接' })
  } catch (e: any) {
    uni.hideLoading()
    uni.showToast({ icon: 'none', title: e?.message || '连接失败' })
  }
}

async function doDisconnect() {
  await ble.disconnect()
  uni.showToast({ icon: 'success', title: '已断开' })
}

async function refreshInfo() {
  await ble.getDeviceInfo()
  uni.showToast({ icon: 'success', title: '已刷新' })
}

async function doRequestPermission() {
  await ble.requestPermissions()
}
</script>

<style lang="scss" scoped>
.ds { position: fixed; inset: 0; z-index: 998; display: flex; flex-direction: column; justify-content: flex-end; }
.ds__mask { position: absolute; inset: 0; background: rgba(8,10,22,0.6); backdrop-filter: blur(6rpx); }
.ds__sheet {
  position: relative; z-index: 1; max-height: 80vh;
  background: linear-gradient(180deg, rgba(20,22,42,0.97), rgba(12,12,24,0.99));
  border-radius: 32rpx 32rpx 0 0; border-top: 1rpx solid $em-line-strong;
  box-shadow: 0 -16rpx 48rpx rgba(0,0,0,0.5);
  display: flex; flex-direction: column; overflow: hidden;
  animation: dsUp 0.26s cubic-bezier(0.2,0.8,0.2,1);
}
@keyframes dsUp { from { transform: translateY(30rpx); opacity: 0 } to { transform: translateY(0); opacity: 1 } }

.ds__head { display: flex; align-items: center; justify-content: space-between; padding: 28rpx 32rpx 16rpx; }
.ds__title { font-size: 38rpx; font-weight: 800; }
.ds__close { width: 52rpx; height: 52rpx; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 36rpx; color: $em-fg-1; background: rgba(255,255,255,0.06); border: 1rpx solid $em-line; }

.ds__connected { padding: 0 32rpx 32rpx; }
.ds__device-card {
  display: flex; align-items: center; gap: 20rpx; padding: 24rpx;
  background: rgba(52,211,153,0.06); border: 1rpx solid rgba(52,211,153,0.25);
  border-radius: $em-r-md;
}
.ds__device-orb { width: 24rpx; height: 24rpx; border-radius: 50%; background: $em-fg-3; }
.ds__device-orb--on { background: $em-success; box-shadow: 0 0 16rpx rgba(52,211,153,0.6); }
.ds__device-info { flex: 1; display: flex; flex-direction: column; gap: 4rpx; }
.ds__device-name { font-size: 30rpx; font-weight: 700; color: $em-fg-1; }
.ds__device-id { font-size: 22rpx; color: $em-fg-3; font-family: monospace; }
.ds__battery { padding: 8rpx 16rpx; border-radius: $em-r-pill; background: rgba(52,211,153,0.12); border: 1rpx solid rgba(52,211,153,0.3); }
.ds__battery-val { font-size: 24rpx; color: $em-success; font-weight: 600; }

.ds__details { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12rpx; margin-top: 20rpx; }
.ds__detail { padding: 16rpx; background: rgba(255,255,255,0.03); border: 1rpx solid $em-line; border-radius: $em-r-sm; text-align: center; }
.ds__detail-label { display: block; font-size: 20rpx; color: $em-fg-3; margin-bottom: 6rpx; }
.ds__detail-val { display: block; font-size: 24rpx; color: $em-fg-1; font-weight: 600; }
.ds__detail-val.ok { color: $em-success; }

.ds__actions { display: flex; gap: 16rpx; margin-top: 24rpx; }

.ds__scan { padding: 0 32rpx 32rpx; flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.ds__scan-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16rpx; }
.ds__scan-title { font-size: 28rpx; color: $em-fg-2; }

.ds__empty { padding: 60rpx 0; text-align: center; color: $em-fg-3; font-size: 26rpx; }
.ds__list { flex: 1; overflow-y: auto; }

.ds__item {
  display: flex; align-items: center; gap: 20rpx; padding: 22rpx 24rpx;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  border-radius: $em-r-md; margin-bottom: 12rpx;
  transition: all 0.18s;
}
.ds__item:active { background: rgba(91,124,255,0.08); border-color: rgba(91,124,255,0.3); }
.ds__item-signal { display: flex; align-items: flex-end; gap: 4rpx; height: 32rpx; }
.ds__bar { width: 8rpx; border-radius: 4rpx; background: $em-fg-4; transition: all 0.2s; }
.ds__bar:nth-child(1) { height: 12rpx; }
.ds__bar:nth-child(2) { height: 22rpx; }
.ds__bar:nth-child(3) { height: 32rpx; }
.ds__bar.active { background: $em-accent-cyan; box-shadow: 0 0 8rpx rgba(56,189,248,0.4); }
.ds__item-info { flex: 1; display: flex; flex-direction: column; gap: 4rpx; }
.ds__item-name { font-size: 28rpx; color: $em-fg-1; font-weight: 600; }
.ds__item-id { font-size: 20rpx; color: $em-fg-3; font-family: monospace; }

.ds__btn {
  padding: 14rpx 28rpx; border-radius: $em-r-pill; font-size: 24rpx; font-weight: 600;
  text-align: center; transition: all 0.18s;
}
.ds__btn--scan { color: #fff; background: $em-grad-primary; }
.ds__btn--connect { color: $em-accent-cyan; background: rgba(56,189,248,0.1); border: 1rpx solid rgba(56,189,248,0.3); }
.ds__btn--refresh { flex: 1; color: $em-fg-1; background: rgba(255,255,255,0.06); border: 1rpx solid $em-line-strong; }
.ds__btn--disconnect { flex: 1; color: $em-danger; background: rgba(248,113,113,0.08); border: 1rpx solid rgba(248,113,113,0.25); }

.ds__warn {
  margin: 0 32rpx 32rpx; padding: 24rpx; border-radius: $em-r-md;
  background: rgba(251,191,36,0.08); border: 1rpx solid rgba(251,191,36,0.25);
  display: flex; align-items: center; justify-content: space-between; gap: 16rpx;
  font-size: 24rpx; color: $em-fg-2;
}
</style>
