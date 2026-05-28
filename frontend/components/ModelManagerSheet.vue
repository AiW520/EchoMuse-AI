<template>
  <view v-if="visible" class="mm">
    <view class="mm__mask" @tap="close" />

    <view class="mm__sheet em-safe-bottom">
      <!-- Header -->
      <view class="mm__head">
        <view class="mm__title em-grad-text">模型管理</view>
        <view class="mm__close" @tap="close">×</view>
      </view>

      <!-- 提示条 -->
      <view class="mm__hint" v-if="!loaded && !loading">
        <text>从 Tuzi API 拉取你账号下可用的模型列表，挑选添加到对应分类后即可在创作页选用。</text>
        <view class="mm__hint-btn" @tap="refresh">{{ loading ? '加载中…' : '拉取模型列表' }}</view>
      </view>
      <view class="mm__hint mm__hint--err" v-else-if="error">
        <text>{{ error }}</text>
        <view class="mm__hint-btn" @tap="refresh">重试</view>
      </view>

      <!-- Tab -->
      <scroll-view scroll-x class="mm__tabs" show-scrollbar="false">
        <view
          v-for="t in tabs"
          :key="t.key"
          class="mm__tab"
          :class="{ 'mm__tab--on': activeType === t.key }"
          @tap="activeType = t.key"
        >
          <text class="mm__tab-icon">{{ t.icon }}</text>
          <text class="mm__tab-label">{{ t.label }}</text>
          <text class="mm__tab-count">{{ countByType[t.key] || 0 }}</text>
        </view>
      </scroll-view>

      <!-- 搜索 -->
      <view class="mm__search" v-if="loaded">
        <text class="mm__search-icon">🔍</text>
        <input
          class="mm__search-input"
          :value="keyword"
          placeholder="搜索模型名…"
          placeholder-class="mm__ph"
          @input="onSearch"
        />
        <view v-if="keyword" class="mm__search-clear" @tap="keyword = ''">×</view>
      </view>

      <!-- 列表 -->
      <scroll-view scroll-y class="mm__list" v-if="loaded">
        <view v-if="filtered.length === 0" class="mm__empty">
          <text>{{ keyword ? '没有匹配的模型' : '该分类暂无可用模型' }}</text>
        </view>

        <view
          v-for="m in filtered"
          :key="m.id"
          class="card"
          :class="{ 'card--added': isAdded(m.id), 'card--default': isDefault(m.id) }"
        >
          <view class="card__main">
            <view class="card__head">
              <text class="card__label">{{ m.label || m.id }}</text>
              <view v-if="isDefault(m.id)" class="card__chip card__chip--default">默认</view>
              <view v-else-if="isAdded(m.id)" class="card__chip">已添加</view>
            </view>
            <text class="card__id">{{ m.id }}</text>
            <view class="card__meta">
              <text class="card__vendor">{{ m.vendor }}</text>
              <text v-if="m.isVip" class="card__vip">VIP</text>
            </view>
          </view>

          <view class="card__actions">
            <view
              v-if="!isAdded(m.id)"
              class="btn btn--add"
              @tap="onAdd(m)"
            >＋ 添加</view>
            <template v-else>
              <view
                v-if="!isDefault(m.id)"
                class="btn btn--default"
                @tap="onSetDefault(m)"
              >设为默认</view>
              <view class="btn btn--remove" @tap="onRemove(m)">移除</view>
            </template>
          </view>
        </view>

        <view class="mm__list-foot" v-if="filtered.length > 0">
          共 {{ filtered.length }} 个模型 · 已添加 {{ addedCount }} 个
        </view>
      </scroll-view>

      <view class="mm__list mm__list--empty" v-else-if="!loading && !error">
        <view class="mm__placeholder">
          <text class="mm__placeholder-icon">📡</text>
          <text class="mm__placeholder-text">点击上方按钮拉取模型列表</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  TuziService,
  SettingsManager,
  ModelRegistry,
  TUZI_PROFILE_ID,
  guessModelType,
  guessVendor,
  type ModelConfig,
  type ModelType
} from '@/services/generation'

const props = defineProps<{ visible: boolean }>()
const emit = defineEmits<{ (e: 'close'): void }>()

interface Catalog extends ModelConfig {}

const tabs: { key: ModelType; label: string; icon: string }[] = [
  { key: 'image', label: '图像', icon: '🖼' },
  { key: 'video', label: '视频', icon: '🎬' },
  { key: 'audio', label: '音频', icon: '🎵' },
  { key: 'text',  label: '文本', icon: '💬' }
]

const activeType = ref<ModelType>('image')
const loading = ref(false)
const loaded = ref(false)
const error = ref('')
const keyword = ref('')
const catalog = ref<Catalog[]>([])

const defaultsRef = SettingsManager.defaults

function close() {
  emit('close')
}

watch(() => props.visible, (v) => {
  if (v && !loaded.value && !loading.value) {
    refresh()
  }
})

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const ids = await TuziService.listModels()
    const seen = new Set<string>()
    const list: Catalog[] = []
    // 把内置 + 已自定义 + 远端拉取合并
    for (const m of ModelRegistry.list()) {
      if (seen.has(m.id)) continue
      seen.add(m.id)
      list.push({ ...m })
    }
    for (const id of ids) {
      if (seen.has(id)) continue
      seen.add(id)
      list.push({
        id,
        label: id,
        type: guessModelType(id),
        vendor: guessVendor(id),
        isVip: /vip/i.test(id)
      })
    }
    catalog.value = list
    loaded.value = true
  } catch (e: any) {
    error.value = e?.message || '拉取失败，请检查 baseUrl 与 API Key'
  } finally {
    loading.value = false
  }
}

function onSearch(e: any) {
  keyword.value = (e.detail?.value || '').trim()
}

const filtered = computed(() => {
  const kw = keyword.value.toLowerCase()
  return catalog.value
    .filter((m) => m.type === activeType.value)
    .filter((m) => !kw || m.id.toLowerCase().includes(kw) || (m.label || '').toLowerCase().includes(kw))
    .sort((a, b) => {
      // 已添加优先 + 默认优先 + 推荐分
      const da = isDefault(a.id) ? 2 : isAdded(a.id) ? 1 : 0
      const db = isDefault(b.id) ? 2 : isAdded(b.id) ? 1 : 0
      if (da !== db) return db - da
      return (b.recommendedScore ?? 0) - (a.recommendedScore ?? 0)
    })
})

const countByType = computed(() => {
  const r: Partial<Record<ModelType, number>> = {}
  for (const m of catalog.value) {
    r[m.type] = (r[m.type] || 0) + 1
  }
  return r
})

const addedCount = computed(
  () => filtered.value.filter((m) => isAdded(m.id)).length
)

function isAdded(id: string): boolean {
  // 内置或已自定义，都算"已添加可用"
  return ModelRegistry.has({ profileId: TUZI_PROFILE_ID, modelId: id })
}

function isDefault(id: string): boolean {
  return defaultsRef.value[activeType.value]?.modelId === id
}

function onAdd(m: Catalog) {
  SettingsManager.addCustomModel({
    id: m.id,
    label: m.label || m.id,
    type: activeType.value,    // 用户在哪个 tab 添加，就归为哪个 type
    vendor: m.vendor || guessVendor(m.id),
    isVip: m.isVip,
    recommendedScore: 75
  })
  uni.showToast({ icon: 'success', title: '已添加', duration: 1200 })
}

function onRemove(m: Catalog) {
  // 内置模型不允许移除
  const has = SettingsManager.customModels.value.some((x) => x.id === m.id)
  if (!has) {
    uni.showToast({ icon: 'none', title: '内置模型不能移除' })
    return
  }
  uni.showModal({
    title: '移除模型',
    content: `确定要移除「${m.label || m.id}」？`,
    success: ({ confirm }) => {
      if (!confirm) return
      SettingsManager.removeCustomModel(m.id)
      uni.showToast({ icon: 'success', title: '已移除', duration: 1000 })
    }
  })
}

function onSetDefault(m: Catalog) {
  SettingsManager.setDefaultModel(activeType.value, {
    profileId: TUZI_PROFILE_ID,
    modelId: m.id
  })
  uni.showToast({ icon: 'success', title: `已设为默认 ${labelOf(activeType.value)}模型`, duration: 1500 })
}

function labelOf(t: ModelType): string {
  return tabs.find((x) => x.key === t)?.label || t
}
</script>

<style lang="scss" scoped>
.mm {
  position: fixed; inset: 0; z-index: 999;
  display: flex; flex-direction: column; justify-content: flex-end;
}
.mm__mask {
  position: absolute; inset: 0;
  background: rgba(8, 10, 22, 0.66);
  backdrop-filter: blur(8rpx);
  animation: fadeIn 0.18s ease-out;
}
@keyframes fadeIn { from { opacity: 0 } to { opacity: 1 } }
@keyframes slideUp { from { transform: translateY(40rpx); opacity: 0 } to { transform: translateY(0); opacity: 1 } }

.mm__sheet {
  position: relative; z-index: 1;
  height: 88vh;
  background: linear-gradient(180deg, rgba(20,22,42,0.96) 0%, rgba(12,12,24,0.99) 100%);
  border-radius: 32rpx 32rpx 0 0;
  border-top: 1rpx solid $em-line-strong;
  box-shadow: 0 -20rpx 60rpx rgba(0,0,0,0.5);
  display: flex; flex-direction: column;
  animation: slideUp 0.28s cubic-bezier(0.2,0.8,0.2,1);
  overflow: hidden;
}

/* Header */
.mm__head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 28rpx 32rpx 16rpx;
}
.mm__title { font-size: 40rpx; font-weight: 800; }
.mm__close {
  width: 56rpx; height: 56rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 40rpx; color: $em-fg-1;
  background: rgba(255,255,255,0.06);
  border: 1rpx solid $em-line;
}

/* Hint */
.mm__hint {
  margin: 0 32rpx 16rpx;
  padding: 24rpx 28rpx;
  background: rgba(91,124,255,0.08);
  border: 1rpx solid rgba(91,124,255,0.2);
  border-radius: $em-r-md;
  display: flex; flex-direction: column; gap: 16rpx;
  font-size: 26rpx; color: $em-fg-2; line-height: 1.5;
}
.mm__hint--err {
  background: rgba(244,114,182,0.08);
  border-color: rgba(244,114,182,0.25);
}
.mm__hint-btn {
  align-self: flex-start;
  padding: 12rpx 28rpx;
  font-size: 26rpx; font-weight: 600; color: #fff;
  background: $em-grad-primary;
  border-radius: 999rpx;
}

/* Tabs */
.mm__tabs {
  white-space: nowrap;
  padding: 0 32rpx 8rpx;
  flex-shrink: 0;
}
.mm__tab {
  display: inline-flex; align-items: center; gap: 12rpx;
  padding: 16rpx 28rpx;
  margin-right: 16rpx;
  background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line;
  border-radius: 999rpx;
  font-size: 26rpx; color: $em-fg-2;
  transition: all 0.18s;
}
.mm__tab--on {
  background: $em-grad-primary;
  border-color: transparent;
  color: #fff;
  box-shadow: 0 6rpx 20rpx rgba(91,124,255,0.35);
}
.mm__tab-icon { font-size: 28rpx; }
.mm__tab-count {
  font-size: 22rpx; opacity: 0.8;
  padding: 0 12rpx; border-radius: 999rpx;
  background: rgba(255,255,255,0.12);
}
.mm__tab--on .mm__tab-count { background: rgba(255,255,255,0.22); }

/* Search */
.mm__search {
  margin: 16rpx 32rpx 0;
  display: flex; align-items: center; gap: 12rpx;
  padding: 16rpx 24rpx;
  background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line;
  border-radius: $em-r-md;
}
.mm__search-icon { font-size: 24rpx; opacity: 0.6; }
.mm__search-input {
  flex: 1; height: 48rpx; font-size: 28rpx; color: $em-fg-1;
  background: transparent; border: 0;
}
.mm__ph { color: $em-fg-3; }
.mm__search-clear {
  width: 40rpx; height: 40rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 28rpx; color: $em-fg-2;
  background: rgba(255,255,255,0.08);
}

/* List */
.mm__list {
  flex: 1; padding: 16rpx 32rpx 32rpx;
  overflow: hidden;
}
.mm__list--empty { display: flex; align-items: center; justify-content: center; }
.mm__placeholder {
  display: flex; flex-direction: column; align-items: center; gap: 16rpx;
  padding: 80rpx 0; opacity: 0.6;
}
.mm__placeholder-icon { font-size: 80rpx; }
.mm__placeholder-text { font-size: 28rpx; color: $em-fg-2; }

.mm__empty {
  text-align: center; padding: 80rpx 0;
  color: $em-fg-3; font-size: 28rpx;
}
.mm__list-foot {
  text-align: center; padding: 24rpx 0 16rpx;
  color: $em-fg-3; font-size: 22rpx;
}

/* Card */
.card {
  display: flex; align-items: center; gap: 24rpx;
  padding: 24rpx;
  margin-bottom: 16rpx;
  background: rgba(255,255,255,0.03);
  border: 1rpx solid $em-line;
  border-radius: $em-r-md;
  transition: all 0.18s;
}
.card--added {
  background: rgba(91,124,255,0.06);
  border-color: rgba(91,124,255,0.25);
}
.card--default {
  background: linear-gradient(135deg, rgba(91,124,255,0.12), rgba(244,114,182,0.10));
  border-color: rgba(244,114,182,0.35);
  box-shadow: 0 6rpx 24rpx rgba(244,114,182,0.18);
}
.card__main { flex: 1; min-width: 0; }
.card__head {
  display: flex; align-items: center; gap: 12rpx;
  margin-bottom: 8rpx;
}
.card__label {
  font-size: 30rpx; font-weight: 700; color: $em-fg-1;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.card__id {
  display: block; font-size: 22rpx; color: $em-fg-3;
  font-family: -apple-system, monospace;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.card__meta {
  display: flex; align-items: center; gap: 12rpx; margin-top: 8rpx;
}
.card__vendor {
  font-size: 22rpx; color: $em-fg-2;
  padding: 4rpx 14rpx; border-radius: 999rpx;
  background: rgba(255,255,255,0.06);
  border: 1rpx solid $em-line;
}
.card__vip {
  font-size: 20rpx; font-weight: 700; color: #fff;
  padding: 4rpx 12rpx; border-radius: 999rpx;
  background: linear-gradient(135deg, #f59e0b, #f472b6);
  letter-spacing: 1rpx;
}
.card__chip {
  font-size: 20rpx; padding: 4rpx 14rpx; border-radius: 999rpx;
  color: $em-fg-2; background: rgba(255,255,255,0.08);
}
.card__chip--default {
  background: $em-grad-primary; color: #fff; font-weight: 600;
}

.card__actions {
  display: flex; flex-direction: column; gap: 10rpx; flex-shrink: 0;
}
.btn {
  font-size: 24rpx; padding: 12rpx 24rpx; border-radius: 999rpx;
  text-align: center; min-width: 120rpx;
  transition: all 0.18s;
}
.btn--add {
  color: #fff; font-weight: 600;
  background: $em-grad-primary;
  box-shadow: 0 4rpx 14rpx rgba(91,124,255,0.35);
}
.btn--default {
  color: $em-fg-1; background: rgba(255,255,255,0.06);
  border: 1rpx solid $em-line-strong;
}
.btn--remove {
  color: rgba(244,114,182,0.95);
  background: rgba(244,114,182,0.08);
  border: 1rpx solid rgba(244,114,182,0.2);
}
</style>
