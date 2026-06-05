<script lang="ts">
import { bleManager } from '@/services/ble'
import { initNetworkMonitor } from '@/utils/network'
import { ttsService } from '@/services/tts'

export default {
  onLaunch() {
    console.log('[EchoMuse AI] launch')

    // 网络状态监控
    initNetworkMonitor()

    // 存储到 getApp().globalData 供组件使用
    const sys = uni.getSystemInfoSync()
    const app = getApp()
    if (app) {
      app.globalData = {
        ...(app.globalData || {}),
        isAndroid: sys.platform === 'android',
        isIOS: sys.platform === 'ios',
        safeBottom: sys.safeAreaInsets?.bottom || 0,
        statusHeight: sys.statusBarHeight || 0,
        screenWidth: sys.screenWidth || 375,
        screenHeight: sys.screenHeight || 812,
      }
    }

    // Android 沉浸式状态栏
    // #ifdef APP-PLUS
    if (app?.globalData?.isAndroid) {
      plus.navigator.setStatusBarStyle('light')
      plus.navigator.setStatusBarBackground('#0A0A14')
    }
    // #endif

    // 非阻塞初始化 BLE
    bleManager.init().catch(() => {})

    // 初始化 TTS 服务
    ttsService.init()
  },

  onShow() {
    console.log('[EchoMuse AI] show')
  },

  onHide() {
    console.log('[EchoMuse AI] hide')
    // 暂停音频播放，节省资源
    // #ifdef APP-PLUS
    try {
      const audioCtx = uni.createInnerAudioContext()
      audioCtx.pause()
      audioCtx.destroy()
    } catch (_) {}
    // #endif
  },

  onError(err: any) {
    console.error('[EchoMuse AI] 全局错误:', err)
  },

  onUnhandledRejection(res: any) {
    console.error('[EchoMuse AI] 未处理的 Promise 拒绝:', res)
  },
}

// ── 安卓物理返回键处理 ──
// #ifdef APP-PLUS
let backPressedTime = 0
plus.key.addEventListener('backbutton', () => {
  const pages = getCurrentPages()
  if (pages.length <= 1) {
    const now = Date.now()
    if (now - backPressedTime < 2000) {
      plus.runtime.quit()
    } else {
      backPressedTime = now
      uni.showToast({ title: '再按一次退出 EchoMuse', icon: 'none', duration: 2000 })
    }
  } else {
    uni.navigateBack()
  }
})
// #endif
</script>

<style lang="scss">
@import './styles/global.scss';

/* ── 全局重置 ── */
view, text, scroll-view, swiper, swiper-item, button, input, textarea {
  box-sizing: border-box;
}

/* ── Android WebView 专项修复 ── */
html, body, #app {
  height: 100%;
  overflow: hidden;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: none;
}

input, textarea {
  -webkit-transform: translateZ(0);
  transform: translateZ(0);
}

* {
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  -webkit-user-select: none;
  user-select: none;
}

input, textarea {
  -webkit-user-select: text;
  user-select: text;
}

/* Android GPU 加速动画 */
.em-gpu {
  -webkit-transform: translateZ(0);
  transform: translateZ(0);
  will-change: transform;
}
</style>
