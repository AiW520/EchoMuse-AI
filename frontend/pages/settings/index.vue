<template>
  <view class="page">
    <AuroraBg />
    <scroll-view
      class="content-scroller"
      scroll-y
      :enhanced="true"
      :show-scrollbar="false"
    >
      <view class="content em-safe-top em-safe-bottom">
      <NavBar title="设置" :back="true" />

      <GlassCard class="profile">
        <view class="profile__row">
          <AIOrb :size="100" />
          <view class="profile__meta">
            <text class="profile__name em-grad-text">EchoMuse 创作者</text>
            <text class="profile__sub">语音驱动 · AI 创作 · 思维协作</text>
          </view>
        </view>
      </GlassCard>

      <!-- AI 服务 -->
      <GlassCard class="block">
        <view class="block__head">
          <text class="block__h">AI 服务</text>
          <text class="block__chip" :class="{ ok: configured }">
            {{ configured ? '已配置' : '未配置' }}
          </text>
        </view>

        <view class="row column">
          <text class="row__title">Base URL</text>
          <input
            class="row__input"
            :value="cfg.baseUrl"
            placeholder="https://api.tu-zi.com/v1"
            placeholder-class="row__ph"
            @blur="onBaseUrl"
          />
          <text class="row__sub">默认使用 Tuzi (兔子 API)；同样支持任何 OpenAI Compatible 网关。</text>
        </view>

        <view class="row column">
          <text class="row__title">API Key</text>
          <view class="row__keybox">
            <input
              class="row__input row__input--key"
              :value="cfg.apiKey"
              :password="!showKey"
              placeholder="粘贴你的 sk-..."
              placeholder-class="row__ph"
              @blur="onKey"
            />
            <view class="row__eye" @tap="showKey = !showKey">{{ showKey ? '隐藏' : '显示' }}</view>
          </view>
          <text class="row__sub">仅保存在本机存储中，不会上传到 EchoMuse 后端。</text>
        </view>

        <view class="row">
          <view class="row__main">
            <text class="row__title">认证方式</text>
            <text class="row__sub">{{ cfg.authType === 'bearer' ? 'Authorization: Bearer ...' : 'X-API-Key: ...' }}</text>
          </view>
          <view class="seg">
            <view class="seg__item" :class="{ active: cfg.authType === 'bearer' }" @tap="setAuth('bearer')">Bearer</view>
            <view class="seg__item" :class="{ active: cfg.authType === 'header' }" @tap="setAuth('header')">Header</view>
          </view>
        </view>

        <view class="block__sub">
          <text>默认模型</text>
          <view class="block__sub-action" @tap="openModelManager">
            <text class="block__sub-icon">⚡</text>
            <text>管理模型</text>
          </view>
        </view>
        <view class="defaults">
          <view class="defaults__row" v-for="k in modelKeys" :key="k.key" @tap="openModelPicker(k.key)">
            <view class="defaults__icon">{{ typeIcon[k.key] }}</view>
            <view class="defaults__main">
              <text class="defaults__label">{{ k.label }}</text>
              <text class="defaults__model">{{ cfg.defaultModels[k.key as keyof typeof cfg.defaultModels] || k.placeholder }}</text>
            </view>
            <text class="defaults__chevron">›</text>
          </view>
        </view>

        <view class="block__cta">
          <GradientButton @tap="testConnect" variant="ghost">检测连通性</GradientButton>
        </view>
      </GlassCard>

      <ModelManagerSheet :visible="modelMgrOpen" @close="modelMgrOpen = false" />

      <!-- 模型选择器覆盖层 -->
      <view v-if="modelPickerOpen" class="picker-mask" @tap="modelPickerOpen = false">
        <view class="picker-sheet" @tap.stop>
          <view class="picker-head">
            <text class="picker-title">{{ typeIcon[modelPickerType] }} 选择{{ typeLabel[modelPickerType] }}模型</text>
            <view class="picker-close" @tap="modelPickerOpen = false">×</view>
          </view>
          <scroll-view scroll-y class="picker-list">
            <view
              v-for="m in modelPickerModels"
              :key="m.id"
              class="picker-item"
              :class="{ 'picker-item--active': m.isDefault }"
              @tap="selectModel(m.id)"
            >
              <view class="picker-item__main">
                <text class="picker-item__label">{{ m.label }}</text>
                <text class="picker-item__id">{{ m.id }}</text>
              </view>
              <view v-if="m.isDefault" class="picker-item__check">✓ 使用中</view>
              <view v-else class="picker-item__use">使用</view>
            </view>
          </scroll-view>
          <view class="picker-foot" @tap="modelMgrOpen = true; modelPickerOpen = false">
            <text>+ 管理更多模型</text>
          </view>
        </view>
      </view>

      <!-- 音频 -->
      <GlassCard class="block">
        <text class="block__h">音频</text>
        <view class="row">
          <view class="row__main">
            <text class="row__title">使用黄鹂智声</text>
            <text class="row__sub">AI 降噪、人声增强、复杂环境收音</text>
          </view>
          <switch :checked="settings.useHuangli" color="#A78BFA" @change="onHuangli" />
        </view>
        <view class="row">
          <view class="row__main">
            <text class="row__title">语音播报</text>
            <text class="row__sub">场景感知、规划提醒、生成完成等语音播报</text>
          </view>
          <switch :checked="ttsEnabled" color="#A78BFA" @change="onTtsToggle" />
        </view>
        <view class="row">
          <view class="row__main">
            <text class="row__title">触感反馈</text>
            <text class="row__sub">录音、生成完成时的轻量震动</text>
          </view>
          <switch :checked="settings.enableHaptics" color="#A78BFA" @change="(e: any) => settings.enableHaptics = e.detail.value" />
        </view>
      </GlassCard>

      <!-- 后端服务 -->
      <GlassCard class="block">
        <view class="block__head">
          <text class="block__h">后端服务</text>
          <text class="block__chip" :class="{ ok: backendOk === true, bad: backendOk === false }">
            {{ backendOk == null ? '未检测' : backendOk ? '已连通' : '不可达' }}
          </text>
        </view>
        <view class="row column">
          <text class="row__title">EchoMuse 后端 API</text>
          <input
            class="row__input"
            :value="settings.apiBase"
            placeholder="http://192.168.x.x:8000/api"
            placeholder-class="row__ph"
            @blur="onApiBaseBlur"
          />
          <text class="row__sub">真机调试时必填本机内网 IP（不是 localhost）。后端启动需 host=0.0.0.0。</text>
        </view>
        <view class="block__cta">
          <GradientButton variant="ghost" @tap="testBackend">检测连通性</GradientButton>
        </view>
      </GlassCard>

      <!-- 关于 -->
      <GlassCard class="block">
        <text class="block__h">关于</text>
        <view class="row">
          <view class="row__main">
            <text class="row__title">EchoMuse AI</text>
            <text class="row__sub">v0.1.0 · 苹果级极简 · 深色科技 · 蓝紫渐变</text>
          </view>
          <text class="row__chip">Beta</text>
        </view>
      </GlassCard>
    </view>
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import AIOrb from '@/components/AIOrb.vue'
import GradientButton from '@/components/GradientButton.vue'
import { useSettingsStore } from '@/stores/settings'
import { GenerationError, generationService, TuziService, type AuthType } from '@/services/generation/generation-service'
import { SettingsManager, ModelRegistry, TUZI_PROFILE_ID, type ModelType } from '@/services/generation'
import { ping } from '@/services/api'
import { ttsService } from '@/services/tts'
import ModelManagerSheet from '@/components/ModelManagerSheet.vue'

const settings = useSettingsStore()
const cfg = computed(() => settings.genConfig)
const configured = computed(() => settings.isAiConfigured)
const showKey = ref(false)
const backendOk = ref<boolean | null>(null)
const modelMgrOpen = ref(false)

// 语音播报开关
const ttsEnabled = computed(() => ttsService.isEnabled)

function onTtsToggle(e: any) {
  ttsService.setEnabled(!!e.detail.value)
}

// ── 模型选择器状态 ──
const modelPickerOpen = ref(false)
const modelPickerType = ref<ModelType>('text')
const modelPickerModels = ref<{ id: string; label: string; isDefault: boolean }[]>([])

const typeIcon: Record<string, string> = {
  image: '🖼',
  video: '🎬',
  text:  '💬',
  audio: '🎵'
}
const typeLabel: Record<string, string> = {
  image: '图像', video: '视频', text: '文本', audio: '音频'
}

function openModelManager() {
  if (!configured.value) {
    uni.showToast({ icon: 'none', title: '请先填好 baseUrl 与 API Key' })
    return
  }
  modelMgrOpen.value = true
}

function openModelManagerWith(_key: string) {
  openModelManager()
}

// ── 模型选择器 ──
function openModelPicker(typeKey: string) {
  if (!configured.value) {
    uni.showToast({ icon: 'none', title: '请先填好 baseUrl 与 API Key' })
    return
  }
  modelPickerType.value = typeKey as ModelType
  const defaults = SettingsManager.getDefaults()
  const added = SettingsManager.customModels.value.filter(m => m.type === typeKey)
  // 从 ModelRegistry 获取该类型所有可用模型
  const regModels = ModelRegistry.list().filter(m => m.type === typeKey)
  const seen = new Set<string>()
  const list: { id: string; label: string; isDefault: boolean }[] = []

  for (const m of regModels) {
    if (seen.has(m.id)) continue
    seen.add(m.id)
    list.push({ id: m.id, label: m.label || m.id, isDefault: defaults[typeKey]?.modelId === m.id })
  }
  for (const m of added) {
    if (seen.has(m.id)) continue
    seen.add(m.id)
    list.push({ id: m.id, label: m.label || m.id, isDefault: defaults[typeKey]?.modelId === m.id })
  }

  if (list.length === 0) {
    uni.showToast({ icon: 'none', title: `暂无可用${typeLabel[typeKey] || typeKey}模型，请先拉取` })
    return
  }
  modelPickerModels.value = list
  modelPickerOpen.value = true
}

function selectModel(modelId: string) {
  SettingsManager.setDefaultModel(modelPickerType.value, {
    profileId: TUZI_PROFILE_ID,
    modelId
  })
  modelPickerOpen.value = false
  uni.showToast({ icon: 'success', title: `已切换为 ${modelId}`, duration: 1500 })
}

const modelKeys = [
  { key: 'image', label: '图像模型', placeholder: 'gpt-image-2-vip' },
  { key: 'video', label: '视频模型', placeholder: 'seedance-1.5-pro' },
  { key: 'text',  label: '文本模型', placeholder: 'gemini-2.5-flash-thinking-exp-1219' },
  { key: 'audio', label: '音频模型', placeholder: 'suno_music' }
] as const

function onBaseUrl(e: any) {
  settings.saveGenConfig({ baseUrl: (e.detail.value || '').trim() })
}
function onKey(e: any) {
  settings.saveGenConfig({ apiKey: (e.detail.value || '').trim() })
}
function setAuth(v: AuthType) {
  settings.saveGenConfig({ authType: v })
}
function onModel(key: string, val: string) {
  settings.saveGenConfig({ defaultModels: { [key]: val } })
}

function onHuangli(e: any) {
  settings.setHuangli(!!e.detail.value)
}

function onApiBaseBlur(e: any) {
  const v = (e.detail.value || '').trim()
  settings.setApiBase(v)
  backendOk.value = null
}

async function testBackend() {
  uni.showLoading({ title: '连接中...' })
  try {
    await ping()
    backendOk.value = true
    uni.showToast({ icon: 'success', title: '后端已连通' })
  } catch (err: any) {
    backendOk.value = false
    uni.showToast({ icon: 'none', title: '不可达：' + (err?.message || ''), duration: 3000 })
  } finally {
    uni.hideLoading()
  }
}

async function testConnect() {
  if (!configured.value) {
    uni.showToast({ icon: 'none', title: '请先填入 baseUrl 与 API Key' })
    return
  }
  uni.showLoading({ title: '连接测试中...' })
  try {
    const r = await TuziService.testConnection()
    uni.hideLoading()
    if (r.ok) {
      uni.showModal({
        title: '连接成功',
        content: `Tuzi API 可用，发现 ${r.modelCount} 个模型`,
        showCancel: false
      })
    } else {
      uni.showModal({
        title: '连接失败',
        content: `[${r.code}] ${r.message}`,
        showCancel: false
      })
    }
  } catch (e: any) {
    uni.hideLoading()
    const msg = e instanceof GenerationError ? `[${e.code}] ${e.message}` : (e?.message || '失败')
    uni.showModal({ title: '连接失败', content: msg, showCancel: false })
  }
}
</script>

<style lang="scss" scoped>
.page { height: 100vh; position: relative; overflow: hidden; }
.content-scroller { position: relative; z-index: 1; height: 100%; }
.content { position: relative; padding: 0 32rpx 80rpx; }

.profile { padding: 32rpx; margin-top: 16rpx; }
.profile__row { display: flex; align-items: center; gap: 24rpx; }
.profile__meta { display: flex; flex-direction: column; }
.profile__name { font-size: 40rpx; font-weight: 800; }
.profile__sub  { font-size: 24rpx; color: $em-fg-3; margin-top: 8rpx; }

.block { padding: 24rpx 28rpx; margin-top: 24rpx; }
.block__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14rpx; }
.block__h {
  display: block; font-size: 22rpx; color: $em-fg-3;
  letter-spacing: 1rpx;
}
.block__sub {
  display: flex; align-items: center; justify-content: space-between;
  font-size: 22rpx; color: $em-fg-3; margin: 24rpx 0 12rpx; letter-spacing: 1rpx;
}
.block__sub-action {
  display: flex; align-items: center; gap: 6rpx;
  padding: 8rpx 18rpx; border-radius: $em-r-pill;
  background: $em-grad-soft;
  border: 1rpx solid $em-line-strong;
  color: #C8B6FF; font-size: 22rpx; font-weight: 600;
  letter-spacing: 0;
}
.block__sub-icon { font-size: 22rpx; }
.defaults {
  display: flex; flex-direction: column; gap: 10rpx;
  padding: 8rpx 0 8rpx;
}
.defaults__row {
  display: flex; align-items: center; gap: 20rpx;
  padding: 22rpx 24rpx;
  background: rgba(255,255,255,0.03);
  border: 1rpx solid $em-line;
  border-radius: $em-r-md;
  transition: all 0.18s;
}
.defaults__row:active {
  background: rgba(255,255,255,0.05);
  border-color: rgba(167,139,250,0.4);
}
.defaults__icon {
  width: 56rpx; height: 56rpx; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 30rpx;
  background: $em-grad-soft;
  border-radius: $em-r-md;
}
.defaults__main { flex: 1; display: flex; flex-direction: column; gap: 4rpx; min-width: 0; }
.defaults__label { font-size: 26rpx; color: $em-fg-1; font-weight: 600; }
.defaults__model {
  font-size: 22rpx; color: $em-fg-3;
  font-family: ui-monospace, "SF Mono", Menlo, monospace;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.defaults__chevron { color: $em-fg-3; font-size: 32rpx; flex-shrink: 0; }
.block__chip {
  padding: 6rpx 18rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-3;
}
.block__chip.ok { color: $em-success; border-color: rgba(52,211,153,0.5); background: rgba(52,211,153,0.1); }
.block__chip.bad { color: $em-danger;  border-color: rgba(248,113,113,0.5); background: rgba(248,113,113,0.1); }
.block__cta { margin-top: 24rpx;
  :deep(.grad-btn) { width: 100%; }
}

.row {
  display: flex; align-items: center; justify-content: space-between;
  padding: 18rpx 0; border-bottom: 1rpx solid $em-line; gap: 16rpx;
}
.row:last-child { border-bottom: 0; }
.row.column {
  display: flex; flex-direction: column; align-items: stretch; gap: 12rpx;
}
.row__main { display: flex; flex-direction: column; gap: 6rpx; flex: 1; }
.row__title { font-size: 28rpx; color: $em-fg-1; font-weight: 600; }
.row__sub   { font-size: 22rpx; color: $em-fg-3; line-height: 1.55; }
.row__chip {
  padding: 8rpx 18rpx; border-radius: $em-r-pill;
  background: $em-grad-soft; border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.row__input {
  width: 100%; height: 70rpx; font-size: 26rpx; color: $em-fg-1;
  padding: 0 22rpx; border-radius: $em-r-md;
  background: rgba(0,0,0,0.25); border: 1rpx solid $em-line;
}
.row__keybox { display: flex; align-items: center; gap: 12rpx; }
.row__input--key { flex: 1; }
.row__eye {
  padding: 12rpx 22rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.row__ph { color: $em-fg-3; }

.seg {
  display: inline-flex; padding: 4rpx; border-radius: $em-r-pill;
  background: rgba(0,0,0,0.25); border: 1rpx solid $em-line;
}
.seg__item {
  padding: 10rpx 22rpx; border-radius: $em-r-pill;
  font-size: 22rpx; color: $em-fg-2;
}
.seg__item.active {
  background: $em-grad-soft;
  color: $em-fg-1;
  border: 1rpx solid rgba(167,139,250,0.55);
}

/* ── 模型选择器 ── */
.picker-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: rgba(8,10,22,0.7);
  backdrop-filter: blur(12rpx);
  display: flex; align-items: flex-end; justify-content: center;
}
.picker-sheet {
  width: 100%; max-height: 70vh;
  background: linear-gradient(180deg, rgba(20,22,42,0.98) 0%, rgba(12,12,24,0.99) 100%);
  border-radius: 32rpx 32rpx 0 0;
  border-top: 1rpx solid $em-line-strong;
  display: flex; flex-direction: column;
  animation: pickerSlideUp 0.25s cubic-bezier(0.2,0.8,0.2,1);
}
@keyframes pickerSlideUp {
  from { transform: translateY(40rpx); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}
.picker-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 32rpx 32rpx 16rpx;
}
.picker-title { font-size: 32rpx; font-weight: 700; color: $em-fg-1; }
.picker-close {
  width: 56rpx; height: 56rpx; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 36rpx; color: $em-fg-1;
  background: rgba(255,255,255,0.06); border: 1rpx solid $em-line;
}
.picker-list { flex: 1; padding: 8rpx 32rpx; max-height: 480rpx; }
.picker-item {
  display: flex; align-items: center; gap: 20rpx;
  padding: 24rpx 20rpx; margin-bottom: 12rpx;
  background: rgba(255,255,255,0.03);
  border: 1rpx solid $em-line;
  border-radius: $em-r-md;
  transition: all 0.15s;
}
.picker-item:active { background: rgba(255,255,255,0.06); }
.picker-item--active {
  background: rgba(91,124,255,0.1);
  border-color: rgba(91,124,255,0.3);
}
.picker-item__main { flex: 1; min-width: 0; }
.picker-item__label { display: block; font-size: 28rpx; font-weight: 600; color: $em-fg-1; }
.picker-item__id {
  display: block; font-size: 22rpx; color: $em-fg-3;
  font-family: ui-monospace, monospace;
  margin-top: 4rpx;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.picker-item__check {
  font-size: 24rpx; color: #6EE7B7; font-weight: 600;
  padding: 8rpx 20rpx; border-radius: $em-r-pill;
  background: rgba(110, 231, 183, 0.1);
  flex-shrink: 0;
}
.picker-item__use {
  font-size: 24rpx; color: #fff; font-weight: 600;
  padding: 8rpx 24rpx; border-radius: $em-r-pill;
  background: $em-grad-primary;
  flex-shrink: 0;
}
.picker-foot {
  text-align: center; padding: 24rpx 0 48rpx;
  font-size: 26rpx; color: #C8B6FF; font-weight: 600;
}
</style>
