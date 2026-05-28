/**
 * 网络状态检测 + 弱网提示
 */
import { ref } from 'vue'

export const isOnline = ref(true)
export const networkType = ref<string>('unknown')

let _initialized = false

export function initNetworkMonitor() {
  if (_initialized) return
  _initialized = true

  uni.getNetworkType({
    success: (res) => {
      networkType.value = res.networkType || 'unknown'
      isOnline.value = res.networkType !== 'none'
    },
  })

  uni.onNetworkStatusChange((res) => {
    isOnline.value = res.isConnected
    networkType.value = res.networkType || 'unknown'

    if (!res.isConnected) {
      uni.showToast({ title: '网络已断开', icon: 'none', duration: 2000 })
    }
  })
}

/** 弱网判断：2G 或极慢网络 */
export function isSlowNetwork(): boolean {
  const t = networkType.value
  return t === '2g' || t === 'unknown' || t === 'none'
}

/** 弱网时显示提示 */
export function warnIfSlow() {
  if (!isOnline.value) {
    uni.showToast({ title: '当前无网络连接', icon: 'none', duration: 2500 })
    return
  }
  if (isSlowNetwork()) {
    uni.showToast({ title: '当前网络较慢，请耐心等待', icon: 'none', duration: 2000 })
  }
}