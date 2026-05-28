/**
 * 全局工具函数 —— 震动反馈 / 平台检测 / 屏幕适配
 */
import { ref } from 'vue'

/* ── 平台检测 ── */
export const isAndroid = ref(false)
export const isIOS = ref(false)

// #ifdef APP-PLUS
try {
  const sys = uni.getSystemInfoSync()
  isAndroid.value = sys.platform === 'android'
  isIOS.value = sys.platform === 'ios'
} catch (_) {}
// #endif

// #ifdef H5
try {
  isAndroid.value = /Android/i.test(navigator.userAgent)
  isIOS.value = /iPhone|iPad/i.test(navigator.userAgent)
} catch (_) {}
// #endif

/* ── 震动反馈 ── */
export function hapticLight() {
  // #ifdef APP-PLUS
  try {
    plus.device.vibrate(isAndroid.value ? 15 : 10)
  } catch (_) {}
  // #endif
  // #ifdef H5
  try {
    if (navigator.vibrate) navigator.vibrate(10)
  } catch (_) {}
  // #endif
}

export function hapticMedium() {
  // #ifdef APP-PLUS
  try {
    plus.device.vibrate(30)
  } catch (_) {}
  // #endif
  // #ifdef H5
  try {
    if (navigator.vibrate) navigator.vibrate(25)
  } catch (_) {}
  // #endif
}

/* ── 屏幕信息（缓存获取） ── */
let _systemInfo: UniApp.GetSystemInfoResult | null = null

export function getSystemInfo(): UniApp.GetSystemInfoResult {
  if (!_systemInfo) {
    _systemInfo = uni.getSystemInfoSync()
  }
  return _systemInfo
}

export function getSafeBottom(): number {
  return getSystemInfo().safeAreaInsets?.bottom || 0
}

export function getStatusHeight(): number {
  return getSystemInfo().statusBarHeight || 0
}

export function getScreenWidth(): number {
  return getSystemInfo().screenWidth || 375
}

export function getScreenHeight(): number {
  return getSystemInfo().screenHeight || 812
}