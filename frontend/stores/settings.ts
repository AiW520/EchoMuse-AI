/**
 * EchoMuse 全局设置 Store
 *
 * - apiBase：EchoMuse 后端地址
 * - useHuangli/enableHaptics/themeAccent：UI 偏好
 * - genConfig：AI 生成服务（Tuzi）的配置 —— 桥接到 SettingsManager
 *
 * 注意：本 store 中的 genConfig 是单一真源 SettingsManager 的视图，
 * 任何修改都会走 SettingsManager 持久化，避免双份状态不一致。
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import {
  SettingsManager,
  TUZI_BASE_URL,
  TUZI_PROFILE_ID,
  type AuthType
} from '@/services/generation'

export interface PersistedGenConfig {
  apiKey: string
  baseUrl: string
  authType: AuthType
  defaultModels: {
    image?: string
    video?: string
    text?: string
    ppt?: string
    audio?: string
  }
}

export const useSettingsStore = defineStore('settings', () => {
  const apiBase = ref<string>(uni.getStorageSync('em_api_base') || 'http://localhost:8000/api')
  const useHuangli = ref<boolean>(uni.getStorageSync('em_huangli') !== false)
  const enableHaptics = ref<boolean>(true)
  const themeAccent = ref<'aurora' | 'sunset' | 'mint'>('aurora')

  /** 从 SettingsManager 派生的响应式视图 */
  const genConfig = computed<PersistedGenConfig>(() => {
    const p = SettingsManager.activeProfile.value
    const d = SettingsManager.defaults.value
    return {
      apiKey: p.apiKey || '',
      baseUrl: p.baseUrl || TUZI_BASE_URL,
      authType: p.authType || 'bearer',
      defaultModels: {
        image: d.image.modelId,
        video: d.video.modelId,
        text:  d.text.modelId,
        ppt:   d.text.modelId,
        audio: d.audio.modelId
      }
    }
  })

  const isAiConfigured = computed(() => SettingsManager.isConfigured.value)

  function setApiBase(v: string) {
    const trimmed = (v || '').trim().replace(/\/+$/, '')
    apiBase.value = trimmed
    uni.setStorageSync('em_api_base', trimmed)
  }

  function setHuangli(v: boolean) {
    useHuangli.value = v
    uni.setStorageSync('em_huangli', v)
  }

  function saveGenConfig(patch: Partial<PersistedGenConfig>): boolean {
    if (patch.apiKey != null)  SettingsManager.setApiKey(TUZI_PROFILE_ID, patch.apiKey)
    if (patch.baseUrl != null) SettingsManager.setBaseUrl(TUZI_PROFILE_ID, patch.baseUrl)
    if (patch.authType)        SettingsManager.setAuthType(TUZI_PROFILE_ID, patch.authType)

    if (patch.defaultModels) {
      const dm = patch.defaultModels
      if (dm.image) SettingsManager.setDefaultModel('image', { profileId: TUZI_PROFILE_ID, modelId: dm.image })
      if (dm.video) SettingsManager.setDefaultModel('video', { profileId: TUZI_PROFILE_ID, modelId: dm.video })
      if (dm.audio) SettingsManager.setDefaultModel('audio', { profileId: TUZI_PROFILE_ID, modelId: dm.audio })
      const textId = dm.text || dm.ppt
      if (textId)   SettingsManager.setDefaultModel('text',  { profileId: TUZI_PROFILE_ID, modelId: textId })
    }
    return SettingsManager.isConfigured.value
  }

  return {
    apiBase, useHuangli, enableHaptics, themeAccent,
    genConfig, isAiConfigured,
    setApiBase, setHuangli, saveGenConfig
  }
})
