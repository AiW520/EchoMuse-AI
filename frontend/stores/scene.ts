import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { sceneApi } from '@/services/api/scene'
import { ttsService } from '@/services/tts'
import type {
  QuickSceneCard,
  AISceneResult,
  AISceneContent,
  InspireResult,
  FullSceneData,
  DiscoverResult,
  DiscoverItem
} from '@/services/api/scene'

export const useSceneStore = defineStore('scene', () => {
  // ── 默认坐标（上海市中心）──
  const DEFAULT_LNG = 121.473701
  const DEFAULT_LAT = 31.230416

  // ── 位置 ──
  const longitude = ref(DEFAULT_LNG)
  const latitude = ref(DEFAULT_LAT)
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

  // ── 周边发现 ──
  const discoverResult = ref<DiscoverResult | null>(null)
  const discoverLoading = ref(false)

  const hasAI = computed(() => !!aiResult.value)

  // ── 获取定位 ──
  async function fetchLocation(useFallback = true): Promise<boolean> {
    console.log('[SceneStore] fetchLocation called, useFallback:', useFallback)
    
    // H5 环境下直接使用浏览器定位
    if (typeof navigator !== 'undefined' && navigator.geolocation) {
      return new Promise((resolve) => {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            longitude.value = pos.coords.longitude
            latitude.value = pos.coords.latitude
            locationReady.value = true
            console.log('[SceneStore] 定位成功:', longitude.value, latitude.value)
            resolve(true)
          },
          (err) => {
            console.log('[SceneStore] 浏览器定位失败:', err.message)
            if (useFallback) {
              console.log('[SceneStore] 使用默认坐标:', DEFAULT_LNG, DEFAULT_LAT)
              longitude.value = DEFAULT_LNG
              latitude.value = DEFAULT_LAT
              locationReady.value = true
              resolve(true)
            } else {
              resolve(false)
            }
          },
          { timeout: 10000 }
        )
      })
    }
    
    // uni-app 环境
    return new Promise((resolve) => {
      uni.getLocation({
        type: 'gcj02',
        success: (res) => {
          longitude.value = res.longitude
          latitude.value = res.latitude
          locationReady.value = true
          console.log('[SceneStore] uni.getLocation 成功:', longitude.value, latitude.value)
          resolve(true)
        },
        fail: (err) => {
          console.log('[SceneStore] uni.getLocation 失败:', err.errMsg)
          if (useFallback) {
            console.log('[SceneStore] 使用默认坐标:', DEFAULT_LNG, DEFAULT_LAT)
            longitude.value = DEFAULT_LNG
            latitude.value = DEFAULT_LAT
            locationReady.value = true
            resolve(true)
          } else {
            resolve(false)
          }
        },
        complete: () => resolve(locationReady.value)
      })
    })
  }

  // ── 快速场景卡片 ──
  async function loadQuick() {
    if (!locationReady.value) return
    sceneLoading.value = true
    error.value = ''
    try {
      console.log('[SceneStore] 开始加载 quick 数据...')
      const result = await sceneApi.quick(longitude.value, latitude.value)
      console.log('[SceneStore] quick 数据加载成功:', result)
      quickCard.value = result
      console.log('[SceneStore] quickCard 已更新:', quickCard.value)
    } catch (e: any) {
      error.value = e.message || '场景加载失败'
      console.error('[SceneStore] quick 数据加载失败:', e.message)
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
      if (aiResult.value) {
        ttsService.speakScene([
          aiResult.value.scene_summary,
          aiResult.value.scene_vibe,
          aiResult.value.vibe_quote,
          aiResult.value.travel_tip,
        ].filter(Boolean).join('。'))
      }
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
      if (inspireResult.value) {
        ttsService.speakScene([
          inspark.value,
          inspireResult.value.scene_summary,
          inspireResult.value.vibe_quote,
        ].filter(Boolean).join('。'))
      }
    } catch (e: any) {
      error.value = e.message || '灵感获取失败'
    } finally {
      aiLoading.value = false
    }
  }

  async function discover() {
    if (!locationReady.value) return
    discoverLoading.value = true
    error.value = ''
    try {
      discoverResult.value = await sceneApi.discover(longitude.value, latitude.value, 3000)
    } catch (e: any) {
      error.value = e.message || '周边发现失败'
    } finally {
      discoverLoading.value = false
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
    discoverResult,
    discoverLoading,
    fetchLocation,
    loadQuick,
    loadFull,
    createAI,
    inspire,
    setLocation,
    reset,
    discover
  }
})
