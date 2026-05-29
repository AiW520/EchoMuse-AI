import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { sceneApi } from '@/services/api/scene'
import type {
  QuickSceneCard,
  AISceneResult,
  AISceneContent,
  InspireResult,
  FullSceneData
} from '@/services/api/scene'

export const useSceneStore = defineStore('scene', () => {
  // ── 位置 ──
  const longitude = ref(0)
  const latitude = ref(0)
  const locationReady = ref(false)

  // ── 场景 ──
  const quickCard = ref<QuickSceneCard | null>(null)
  const fullData = ref<FullSceneData | null>(null)
  const aiResult = ref<AISceneContent | null>(null)
  const aiLoading = ref(false)
  const sceneLoading = ref(false)

  // ── 状态 ──
  const error = ref('')
  const inspark = ref('')
  const inspireResult = ref<AISceneContent | null>(null)

  const hasAI = computed(() => !!aiResult.value)

  // ── 获取定位 ──
  async function fetchLocation(): Promise<boolean> {
    // #ifdef APP-PLUS || MP-WEIXIN
    return new Promise((resolve) => {
      uni.getLocation({
        type: 'gcj02',
        success: (res) => {
          longitude.value = res.longitude
          latitude.value = res.latitude
          locationReady.value = true
          resolve(true)
        },
        fail: () => resolve(false),
        complete: () => resolve(locationReady.value)
      })
    })
    // #endif

    // #ifndef APP-PLUS || MP-WEIXIN
    return new Promise((resolve) => {
      if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            longitude.value = pos.coords.longitude
            latitude.value = pos.coords.latitude
            locationReady.value = true
            resolve(true)
          },
          () => resolve(false),
          { timeout: 10000 }
        )
      } else {
        resolve(false)
      }
    })
    // #endif
  }

  // ── 快速场景卡片 ──
  async function loadQuick() {
    if (!locationReady.value) return
    sceneLoading.value = true
    error.value = ''
    try {
      quickCard.value = await sceneApi.quick(longitude.value, latitude.value)
    } catch (e: any) {
      error.value = e.message || '场景加载失败'
    } finally {
      sceneLoading.value = false
    }
  }

  // ── 完整场景 ──
  async function loadFull() {
    if (!locationReady.value) return
    sceneLoading.value = true
    error.value = ''
    try {
      fullData.value = await sceneApi.full(longitude.value, latitude.value)
    } catch (e: any) {
      error.value = e.message || '场景数据加载失败'
    } finally {
      sceneLoading.value = false
    }
  }

  // ── AI 场景创作 ──
  async function createAI(text = '') {
    if (!locationReady.value) return
    aiLoading.value = true
    error.value = ''
    try {
      const res = await sceneApi.create(longitude.value, latitude.value, text, 1500)
      aiResult.value = res.ai_content
    } catch (e: any) {
      error.value = e.message || 'AI 创作失败'
    } finally {
      aiLoading.value = false
    }
  }

  // ── AI 灵感 ──
  async function inspire() {
    if (!locationReady.value) return
    aiLoading.value = true
    error.value = ''
    try {
      const res = await sceneApi.inspire(longitude.value, latitude.value)
      inspark.value = res.spark
      inspireResult.value = res.result
    } catch (e: any) {
      error.value = e.message || '灵感获取失败'
    } finally {
      aiLoading.value = false
    }
  }

  // ── 手动设置位置（调试用） ──
  function setLocation(lng: number, lat: number) {
    longitude.value = lng
    latitude.value = lat
    locationReady.value = true
  }

  function reset() {
    aiResult.value = null
    inspireResult.value = null
    inspark.value = ''
    error.value = ''
  }

  return {
    longitude,
    latitude,
    locationReady,
    quickCard,
    fullData,
    aiResult,
    aiLoading,
    sceneLoading,
    error,
    inspark,
    inspireResult,
    hasAI,
    fetchLocation,
    loadQuick,
    loadFull,
    createAI,
    inspire,
    setLocation,
    reset
  }
})