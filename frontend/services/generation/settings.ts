/**
 * SettingsManager — 单例 + Vue ref 响应式 + localStorage 持久化
 *
 * 修复了旧 ConfigManager 是纯静态类导致 computed 不重算的问题：
 * 这里的 state 是 Vue ref，任何 .value 读取都会被依赖收集。
 */

import { ref, computed, type ComputedRef, type Ref } from 'vue'
import {
  TUZI_PROFILE_ID,
  TUZI_BASE_URL,
  DEFAULT_MODEL_BY_TYPE,
  ModelRegistry
} from './models'
import type {
  ModelConfig,
  ModelRef,
  ModelType,
  ProviderProfile,
  AuthType
} from './types'

const STORAGE_KEY = 'em_gen_settings_v2'

interface PersistedSettings {
  profiles: ProviderProfile[]
  defaults: Record<ModelType, ModelRef>
  activeProfileId: string
  /** 用户从 /models 添加的自定义模型 */
  customModels: ModelConfig[]
}

function defaultSettings(): PersistedSettings {
  return {
    profiles: [
      {
        id: TUZI_PROFILE_ID,
        name: 'Tuzi (兔子 API)',
        baseUrl: TUZI_BASE_URL,
        apiKey: '',
        authType: 'bearer',
        isBuiltin: true
      }
    ],
    defaults: { ...DEFAULT_MODEL_BY_TYPE },
    activeProfileId: TUZI_PROFILE_ID,
    customModels: []
  }
}

function safeLoad(): PersistedSettings {
  try {
    const raw = (typeof uni !== 'undefined' ? uni.getStorageSync(STORAGE_KEY) : null)
      ?? (typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null)
    if (!raw) return defaultSettings()
    const parsed: PersistedSettings = typeof raw === 'string' ? JSON.parse(raw) : raw
    const seed = defaultSettings()

    if (!parsed.profiles?.some((p) => p.id === TUZI_PROFILE_ID)) {
      parsed.profiles = [seed.profiles[0], ...(parsed.profiles ?? [])]
    }
    parsed.defaults = { ...seed.defaults, ...(parsed.defaults || {}) }
    parsed.customModels = Array.isArray(parsed.customModels) ? parsed.customModels : []
    // 把已持久化的自定义模型重新注入注册表
    for (const m of parsed.customModels) {
      ModelRegistry.register(TUZI_PROFILE_ID, m)
    }
    parsed.activeProfileId = parsed.activeProfileId || TUZI_PROFILE_ID
    return parsed
  } catch {
    return defaultSettings()
  }
}

function persist(s: PersistedSettings): void {
  try {
    const json = JSON.stringify(s)
    if (typeof uni !== 'undefined') uni.setStorageSync(STORAGE_KEY, json)
    else if (typeof localStorage !== 'undefined') localStorage.setItem(STORAGE_KEY, json)
  } catch {
    /* noop */
  }
}

class SettingsManagerImpl {
  private state = ref<PersistedSettings>(safeLoad())

  /* ---------- 响应式入口 ---------- */

  get profiles(): Ref<ProviderProfile[]> {
    return computed(() => this.state.value.profiles) as unknown as Ref<ProviderProfile[]>
  }

  get activeProfile(): ComputedRef<ProviderProfile> {
    return computed(() => {
      const id = this.state.value.activeProfileId
      return (
        this.state.value.profiles.find((p) => p.id === id)
        || this.state.value.profiles[0]
      )
    })
  }

  get defaults(): ComputedRef<Record<ModelType, ModelRef>> {
    return computed(() => this.state.value.defaults)
  }

  /** 是否已配置（有 apiKey 即视为已配置）— 这才是响应式的 */
  get isConfigured(): ComputedRef<boolean> {
    return computed(() => !!this.activeProfile.value?.apiKey?.trim())
  }

  /* ---------- 同步方式读取（非响应式场景） ---------- */

  getActiveProfile(): ProviderProfile {
    return this.activeProfile.value
  }

  getDefaults(): Record<ModelType, ModelRef> {
    return this.state.value.defaults
  }

  getProfile(id: string): ProviderProfile | undefined {
    return this.state.value.profiles.find((p) => p.id === id)
  }

  /* ---------- 修改 ---------- */

  setApiKey(profileId: string, apiKey: string): void {
    this.updateProfile(profileId, { apiKey: apiKey.trim() })
  }

  setBaseUrl(profileId: string, baseUrl: string): void {
    this.updateProfile(profileId, { baseUrl: baseUrl.replace(/\/+$/, '') })
  }

  setAuthType(profileId: string, authType: AuthType): void {
    this.updateProfile(profileId, { authType })
  }

  updateProfile(profileId: string, patch: Partial<ProviderProfile>): void {
    const next = this.state.value.profiles.map((p) =>
      p.id === profileId ? { ...p, ...patch } : p
    )
    this.state.value = { ...this.state.value, profiles: next }
    persist(this.state.value)
  }

  addProfile(p: Omit<ProviderProfile, 'isBuiltin'>): void {
    if (this.state.value.profiles.some((x) => x.id === p.id)) {
      this.updateProfile(p.id, p)
      return
    }
    this.state.value = {
      ...this.state.value,
      profiles: [...this.state.value.profiles, { ...p, isBuiltin: false }]
    }
    persist(this.state.value)
  }

  removeProfile(id: string): void {
    if (id === TUZI_PROFILE_ID) return
    const next = this.state.value.profiles.filter((p) => p.id !== id)
    const activeProfileId =
      this.state.value.activeProfileId === id ? TUZI_PROFILE_ID : this.state.value.activeProfileId
    this.state.value = { ...this.state.value, profiles: next, activeProfileId }
    persist(this.state.value)
  }

  setActive(id: string): void {
    if (this.state.value.profiles.some((p) => p.id === id)) {
      this.state.value = { ...this.state.value, activeProfileId: id }
      persist(this.state.value)
    }
  }

  setDefaultModel(type: ModelType, ref: ModelRef): void {
    this.state.value = {
      ...this.state.value,
      defaults: { ...this.state.value.defaults, [type]: ref }
    }
    persist(this.state.value)
  }

  reset(): void {
    this.state.value = defaultSettings()
    persist(this.state.value)
  }

  /* ---------- 自定义模型 ---------- */

  get customModels(): ComputedRef<ModelConfig[]> {
    return computed(() => this.state.value.customModels)
  }

  isCustomAdded(modelId: string): boolean {
    return this.state.value.customModels.some((m) => m.id === modelId)
  }

  addCustomModel(model: ModelConfig): void {
    if (this.state.value.customModels.some((m) => m.id === model.id)) {
      this.updateCustomModel(model.id, model)
      return
    }
    ModelRegistry.register(TUZI_PROFILE_ID, model)
    this.state.value = {
      ...this.state.value,
      customModels: [...this.state.value.customModels, model]
    }
    persist(this.state.value)
  }

  updateCustomModel(modelId: string, patch: Partial<ModelConfig>): void {
    const next = this.state.value.customModels.map((m) =>
      m.id === modelId ? { ...m, ...patch } : m
    )
    const merged = next.find((m) => m.id === modelId)
    if (merged) ModelRegistry.register(TUZI_PROFILE_ID, merged)
    this.state.value = { ...this.state.value, customModels: next }
    persist(this.state.value)
  }

  removeCustomModel(modelId: string): void {
    ModelRegistry.unregister({ profileId: TUZI_PROFILE_ID, modelId })
    const next = this.state.value.customModels.filter((m) => m.id !== modelId)
    // 如果默认模型被移除，回退到内置默认
    const defaults = { ...this.state.value.defaults }
    for (const t of Object.keys(defaults) as ModelType[]) {
      if (defaults[t].modelId === modelId) {
        defaults[t] = DEFAULT_MODEL_BY_TYPE[t]
      }
    }
    this.state.value = { ...this.state.value, customModels: next, defaults }
    persist(this.state.value)
  }
}

export const SettingsManager = new SettingsManagerImpl()
