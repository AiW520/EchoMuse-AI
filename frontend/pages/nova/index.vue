<template>
  <view class="page">
    <AuroraBg />
    <view class="content" :style="{ paddingBottom: keyboardHeight > 0 ? keyboardHeight + 'px' : '' }">
      <NavBar title="NOVA" :back="true" />
      
      <view class="status-bar em-gpu">
        <view class="status-chip" :class="'status-' + novaMode">
          <view class="status-dot" />
          <text class="status-label">{{ modeLabel }}</text>
        </view>
        <view class="status-extra">
          <text v-if="emotionText" class="emotion-tag">{{ emotionText }}</text>
          <text v-if="connectionHint" class="conn-hint">{{ connectionHint }}</text>
        </view>
      </view>

      <scroll-view v-if="!isRecording" scroll-x class="quick-chips" :show-scrollbar="false">
        <view v-for="chip in quickChips" :key="chip.label" class="quick-chip" @tap="sendQuick(chip.text)">
          {{ chip.icon }} {{ chip.label }}
        </view>
      </scroll-view>

      <scroll-view ref="chatScrollRef" scroll-y class="chat-list em-scroll" :scroll-into-view="scrollToId" :scroll-with-animation="true" :enhanced="true" :show-scrollbar="false" enable-back-to-top>
        <view v-if="messages.length === 0 && !loading" class="empty-state em-fade-up">
          <view class="empty-orb">
            <view class="empty-orb__ring" />
            <view class="empty-orb__core">✦</view>
          </view>
          <text class="empty-title">嗨，我是 NOVA</text>
          <text class="empty-desc">你的 AI 语音助手，能聊天、创作、解答问题</text>
          <view class="empty-hints">
            <view v-for="hint in emptyHints" :key="hint" class="empty-hint" @tap="sendTextDirect(hint)">
              <text>{{ hint }}</text>
            </view>
          </view>
        </view>

        <view v-else class="chat-list__inner">
          <view v-for="(m, i) in messages" :key="i" :id="'msg-' + i" class="chat-row em-fade-up" :class="'chat-' + m.role">
            <view v-if="m.role === 'nova'" class="chat-avatar em-gpu">
              <view class="nova-avatar">✦</view>
            </view>
            <view class="chat-bubble" :class="'bubble-' + m.role">
              <text class="chat-text">{{ m.content }}</text>
              <view v-if="m.role === 'nova' && m.mode" class="chat-meta">
                <text class="chat-mode-tag">{{ modeLabelMap[m.mode] || m.mode }}</text>
              </view>
            </view>
          </view>

          <view v-if="loading" class="chat-row chat-assistant">
            <view class="chat-avatar em-gpu">
              <view class="nova-avatar nova-avatar--thinking">✦</view>
            </view>
            <view class="chat-bubble bubble-assistant">
              <view class="typing-dots">
                <view class="typing-dot" />
                <view class="typing-dot" />
                <view class="typing-dot" />
              </view>
            </view>
          </view>

          <view class="chat-spacer" />
        </view>
      </scroll-view>

      <view v-if="isRecording" class="voice-wave-area em-gpu">
        <view class="voice-wave-bars">
          <view v-for="i in 20" :key="i" class="voice-wave-bar" :style="{ height: waveHeights[i - 1] + 'px', animationDelay: (i * 60) + 'ms' }" />
        </view>
        <text class="voice-wave-hint">{{ recordingStatus }}</text>
        <text v-if="asrPreview" class="voice-wave-preview">{{ asrPreview }}</text>
      </view>

      <view class="input-bar em-gpu" :class="{ 'input-bar--keyboard': keyboardHeight > 0 }">
        <view v-if="ttsPlaying" class="interrupt-fab em-touch" @tap="stopTTS">
          <text class="interrupt-fab__icon">⏹</text>
          <text class="interrupt-fab__label">停止</text>
        </view>

        <view class="input-bar__inner">
          <view class="input-bar__mode em-touch" @tap="toggleInputMode">
            <text class="mode-icon">{{ isVoiceMode ? '🎙' : '⌨' }}</text>
          </view>

          <template v-if="!isVoiceMode">
            <view class="input-bar__input-wrap">
              <input v-model="inputText" type="text" class="input-bar__input" placeholder="说点什么吧..." :maxlength="MAX_INPUT_LEN" confirm-type="send" :adjust-position="false" :disabled="loading" @confirm="sendText" @focus="onInputFocus" @blur="onInputBlur" />
            </view>
            <view class="input-bar__send em-touch" :class="{ disabled: !inputText.trim() || loading }" @tap="sendText">
              <text>↑</text>
            </view>
          </template>

          <template v-else>
            <view class="voice-input-area">
              <view class="voice-btn em-touch" :class="{ active: isRecording }" @touchstart="startRecording" @touchend="stopRecording" @touchcancel="stopRecording" @tap="toggleRecording">
                <view class="voice-btn__ring" />
                <text class="voice-btn__icon">{{ isRecording ? '🎤' : '🎙' }}</text>
                <text class="voice-btn__label">{{ isRecording ? '录音中...' : '按住说话' }}</text>
              </view>
            </view>
          </template>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import { novaChat as apiNovaChat, transcribe as apiTranscribe } from '@/services/api'
import { hapticLight, hapticMedium } from '@/utils/platform'
import { useSettingsStore } from '@/stores/settings'
import type { NovaChatResult } from '@/services/api'

const settingsStore = useSettingsStore()

interface NovaMessage {
  role: 'user' | 'nova'
  content: string
  mode?: string
  emotion?: string
}

const messages = ref<NovaMessage[]>([])
const inputText = ref('')
const loading = ref(false)
const isVoiceMode = ref(false)
const isRecording = ref(false)
const recordingStatus = ref('正在听…松开发送')
const asrPreview = ref('')
const novaMode = ref('casual')
const emotionText = ref('')
const sessionId = ref('')
const scrollToId = ref('')
const keyboardHeight = ref(0)
const inputFocused = ref(false)
const ttsPlaying = ref(false)
const connectionHint = ref('')

const waveCount = 20
const waveHeights = ref<number[]>(Array.from({ length: waveCount }, () => 15 + Math.random() * 40))
let waveInterval: ReturnType<typeof setInterval> | null = null

let currentAudioCtx: UniApp.InnerAudioContext | null = null
let _sendLock = false
const MAX_INPUT_LEN = 1000
let recordedFilePath = ''

const quickChips = [
  { icon: '💡', label: '创意灵感', text: '给我一些创作灵感' },
  { icon: '📝', label: '写篇文章', text: '帮我写一篇关于AI的短文' },
  { icon: '🎨', label: '生成图片', text: '描述一幅赛博朋克风格的画面' },
  { icon: '📊', label: '分析数据', text: '帮我分析项目的可行性' },
  { icon: '🎵', label: '音乐推荐', text: '推荐适合专注工作的音乐' },
]

const emptyHints = [
  '给我讲个关于 AI 的有趣故事',
  '如何提高工作效率？',
  '帮我规划一次旅行',
  '解释一下量子计算',
]

const modeLabels: Record<string, string> = {
  companion: '陪伴中', creative: '创意中', tech: '技术中', casual: '日常聊天',
}
const modeLabel = computed(() => modeLabels[novaMode.value] || '待命中')
const modeLabelMap: Record<string, string> = {
  companion: '陪伴', creative: '创意', tech: '技术', casual: '日常',
}

onMounted(() => {
  sessionId.value = 'nova-' + Math.random().toString(36).slice(2, 10)
  // #ifdef APP-PLUS
  uni.onKeyboardHeightChange((res) => {
    keyboardHeight.value = res.height > 0 ? res.height : 0
  })
  // #endif
})

onUnmounted(() => {
  clearWaveInterval()
  stopTTS()
})

function startWaveAnimation() {
  clearWaveInterval()
  waveInterval = setInterval(() => {
    waveHeights.value = waveHeights.value.map(() => 15 + Math.random() * 40)
  }, 100)
}

function clearWaveInterval() {
  if (waveInterval) { clearInterval(waveInterval); waveInterval = null }
}

function onInputFocus() { inputFocused.value = true; scrollToBottom() }
function onInputBlur() { inputFocused.value = false }

function scrollToBottom() {
  nextTick(() => {
    scrollToId.value = 'msg-' + (messages.value.length - 1)
  })
}

async function sendText() {
  if (_sendLock || loading.value) return
  const text = inputText.value.trim().slice(0, MAX_INPUT_LEN)
  if (!text) return
  _sendLock = true
  inputText.value = ''
  messages.value.push({ role: 'user', content: text })
  await nextTick(() => scrollToBottom())
  await doChat(text)
  _sendLock = false
}

function sendTextDirect(text: string) {
  inputText.value = text
  sendText()
}

function sendQuick(text: string) {
  inputText.value = text
  sendText()
}

function toggleInputMode() {
  isVoiceMode.value = !isVoiceMode.value
}

function toggleRecording() {
  if (isRecording.value) {
    stopRecording()
  } else {
    startRecording()
  }
}

function startRecording() {
  if (isRecording.value || loading.value) return
  isRecording.value = true
  recordingStatus.value = '正在录音…松开发送'
  asrPreview.value = ''
  startWaveAnimation()
  hapticLight()

  // #ifdef APP-PLUS
  const recorder = uni.getRecorderManager()
  recorder.onStart(() => {
    console.log('[NOVA] 录音开始')
  })
  recorder.onStop((res) => {
    console.log('[NOVA] 录音结束:', res)
    recordedFilePath = res.tempFilePath
    handleRecordingComplete()
  })
  recorder.onError((err) => {
    console.error('[NOVA] 录音错误:', err)
    uni.showToast({ title: '录音失败', icon: 'none' })
    resetRecording()
  })
  recorder.start({
    duration: 60000,
    sampleRate: 16000,
    numberOfChannels: 1,
    encodeBitRate: 48000,
    format: 'wav',
  })
  // #endif

  // #ifdef H5
  navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
    const mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/wav' })
    const audioChunks: Blob[] = []
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) audioChunks.push(e.data)
    }
    mediaRecorder.onstop = async () => {
      const blob = new Blob(audioChunks, { type: 'audio/wav' })
      recordedFilePath = URL.createObjectURL(blob)
      handleRecordingComplete()
    }
    mediaRecorder.start(1000)
    ;(window as any).novaMediaRecorder = mediaRecorder
    ;(window as any).novaAudioStream = stream
  }).catch(err => {
    console.error('[NOVA] H5 录音权限错误:', err)
    uni.showToast({ title: '无法获取麦克风权限', icon: 'none' })
    resetRecording()
  })
  // #endif
}

function stopRecording() {
  if (!isRecording.value) return
  
  // #ifdef APP-PLUS
  uni.getRecorderManager().stop()
  // #endif

  // #ifdef H5
  const recorder = (window as any).novaMediaRecorder
  const stream = (window as any).novaAudioStream
  if (recorder) recorder.stop()
  if (stream) stream.getTracks().forEach(t => t.stop())
  // #endif

  recordingStatus.value = '正在转写…'
}

function resetRecording() {
  isRecording.value = false
  recordingStatus.value = '正在听…松开发送'
  asrPreview.value = ''
  clearWaveInterval()
}

async function handleRecordingComplete() {
  if (!recordedFilePath) {
    resetRecording()
    return
  }

  try {
    recordingStatus.value = '正在转写语音…'
    hapticMedium()

    let base64Data = ''
    
    // #ifdef APP-PLUS
    const file = await uni.getFileSystemManager().readFile({
      filePath: recordedFilePath,
      encoding: 'base64',
    })
    base64Data = file.data
    // #endif

    // #ifdef H5
    const response = await fetch(recordedFilePath)
    const blob = await response.blob()
    const reader = new FileReader()
    base64Data = await new Promise((resolve) => {
      reader.onloadend = () => resolve(reader.result as string)
      reader.readAsDataURL(blob)
    })
    base64Data = base64Data.split(',')[1]
    // #endif

    const res = await apiTranscribe({ file: base64Data, filename: 'record.wav' })
    if (res && res.text) {
      asrPreview.value = res.text
      messages.value.push({ role: 'user', content: res.text })
      await nextTick(() => scrollToBottom())
      await doChat(res.text)
    } else {
      uni.showToast({ title: '转写失败', icon: 'none' })
    }
  } catch (err) {
    console.error('[NOVA] 转写错误:', err)
    uni.showToast({ title: '转写失败', icon: 'none' })
  } finally {
    resetRecording()
    recordedFilePath = ''
  }
}

async function doChat(text: string) {
  loading.value = true
  
  try {
    const res = await apiNovaChat({
      message: text,
      sessionId: sessionId.value,
      mode: settingsStore.novaMode,
    }) as NovaChatResult
    
    if (res && res.response) {
      messages.value.push({
        role: 'nova',
        content: res.response,
        mode: res.mode,
        emotion: res.emotion,
      })
      novaMode.value = res.mode || 'casual'
      emotionText.value = res.emotion || ''
      await nextTick(() => scrollToBottom())
      
      if (res.speech) {
        await playTTS(res.speech)
      }
    }
  } catch (err) {
    console.error('[NOVA] 聊天错误:', err)
    uni.showToast({ title: '对话失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function playTTS(audioBase64: string) {
  if (!audioBase64) return
  
  ttsPlaying.value = true
  
  try {
    const audioData = uni.base64ToArrayBuffer(audioBase64)
    const tempFilePath = `${uni.env.USER_DATA_PATH}/tts_${Date.now()}.wav`
    await uni.getFileSystemManager().writeFile({
      filePath: tempFilePath,
      data: audioData,
      encoding: 'binary',
    })

    return new Promise<void>((resolve, reject) => {
      currentAudioCtx = uni.createInnerAudioContext()
      currentAudioCtx.src = tempFilePath
      currentAudioCtx.onEnded(() => {
        ttsPlaying.value = false
        currentAudioCtx?.destroy()
        currentAudioCtx = null
        resolve()
      })
      currentAudioCtx.onError((err) => {
        console.error('[NOVA] TTS 播放错误:', err)
        ttsPlaying.value = false
        currentAudioCtx?.destroy()
        currentAudioCtx = null
        reject(err)
      })
      currentAudioCtx.play()
    })
  } catch (err) {
    console.error('[NOVA] TTS 错误:', err)
    ttsPlaying.value = false
  }
}

function stopTTS() {
  if (currentAudioCtx) {
    currentAudioCtx.stop()
    currentAudioCtx.destroy()
    currentAudioCtx = null
  }
  ttsPlaying.value = false
}
</script>

<style lang="scss">
.page {
  min-height: 100vh;
  background: linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 50%, #16213e 100%);
  position: relative;
  overflow: hidden;
}

.content {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  padding-bottom: env(safe-area-inset-bottom);
}

.status-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12rpx 32rpx;
  background: rgba(0, 0, 0, 0.3);
  backdrop-filter: blur(10px);
}

.status-chip {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 8rpx 20rpx;
  border-radius: 20rpx;
  background: rgba(100, 100, 150, 0.3);
  
  &.status-casual { background: rgba(100, 150, 200, 0.3); }
  &.status-creative { background: rgba(180, 100, 200, 0.3); }
  &.status-tech { background: rgba(100, 200, 180, 0.3); }
  &.status-companion { background: rgba(200, 150, 100, 0.3); }
}

.status-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: #4ade80;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.status-label {
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.8);
}

.status-extra {
  display: flex;
  gap: 16rpx;
}

.emotion-tag {
  font-size: 22rpx;
  color: #fbbf24;
  padding: 4rpx 12rpx;
  background: rgba(251, 191, 36, 0.2);
  border-radius: 8rpx;
}

.conn-hint {
  font-size: 22rpx;
  color: #4ade80;
}

.quick-chips {
  white-space: nowrap;
  padding: 20rpx 32rpx;
  gap: 16rpx;
}

.quick-chip {
  display: inline-flex;
  align-items: center;
  padding: 16rpx 28rpx;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 32rpx;
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.9);
  margin-right: 16rpx;
  backdrop-filter: blur(10px);
  border: 1rpx solid rgba(255, 255, 255, 0.1);
  
  &:active {
    background: rgba(255, 255, 255, 0.15);
  }
}

.chat-list {
  flex: 1;
  padding: 0 32rpx;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 120rpx 32rpx;
}

.empty-orb {
  position: relative;
  width: 200rpx;
  height: 200rpx;
  margin-bottom: 40rpx;
}

.empty-orb__ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 3rpx solid rgba(100, 200, 255, 0.3);
  animation: orb-ring 3s linear infinite;
}

.empty-orb__core {
  position: absolute;
  inset: 30rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 60rpx;
  color: white;
  animation: orb-pulse 2s ease-in-out infinite;
}

@keyframes orb-ring {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@keyframes orb-pulse {
  0%, 100% { transform: scale(1); box-shadow: 0 0 40rpx rgba(100, 200, 255, 0.5); }
  50% { transform: scale(1.05); box-shadow: 0 0 80rpx rgba(100, 200, 255, 0.8); }
}

.empty-title {
  font-size: 40rpx;
  font-weight: 600;
  color: white;
  margin-bottom: 16rpx;
}

.empty-desc {
  font-size: 28rpx;
  color: rgba(255, 255, 255, 0.6);
  margin-bottom: 48rpx;
}

.empty-hints {
  display: flex;
  flex-wrap: wrap;
  gap: 16rpx;
  justify-content: center;
}

.empty-hint {
  padding: 12rpx 24rpx;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 24rpx;
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.8);
  
  &:active {
    background: rgba(255, 255, 255, 0.15);
  }
}

.chat-list__inner {
  padding-bottom: 40rpx;
}

.chat-row {
  display: flex;
  gap: 20rpx;
  margin-bottom: 32rpx;
  
  &.chat-user {
    justify-content: flex-end;
    .chat-bubble { background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%); }
  }
  
  &.chat-nova, &.chat-assistant {
    justify-content: flex-start;
  }
}

.chat-avatar {
  flex-shrink: 0;
}

.nova-avatar {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32rpx;
  color: white;
  
  &.nova-avatar--thinking {
    animation: thinking 1s ease-in-out infinite;
  }
}

@keyframes thinking {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.chat-bubble {
  max-width: 75%;
  padding: 24rpx 32rpx;
  border-radius: 32rpx;
  
  &.bubble-user {
    border-bottom-right-radius: 8rpx;
  }
  
  &.bubble-nova, &.bubble-assistant {
    background: rgba(255, 255, 255, 0.1);
    border-bottom-left-radius: 8rpx;
  }
}

.chat-text {
  font-size: 30rpx;
  line-height: 1.6;
  color: white;
}

.chat-meta {
  margin-top: 12rpx;
}

.chat-mode-tag {
  font-size: 20rpx;
  color: rgba(255, 255, 255, 0.6);
}

.typing-dots {
  display: flex;
  gap: 8rpx;
}

.typing-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.5);
  animation: typing 1.4s infinite ease-in-out;
  
  &:nth-child(1) { animation-delay: 0s; }
  &:nth-child(2) { animation-delay: 0.2s; }
  &:nth-child(3) { animation-delay: 0.4s; }
}

@keyframes typing {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.5; }
  40% { transform: scale(1); opacity: 1; }
}

.chat-spacer {
  height: 200rpx;
}

.voice-wave-area {
  position: fixed;
  bottom: 200rpx;
  left: 0;
  right: 0;
  padding: 32rpx;
  background: linear-gradient(to top, rgba(10, 10, 15, 0.9) 0%, transparent 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  z-index: 10;
}

.voice-wave-bars {
  display: flex;
  align-items: center;
  gap: 8rpx;
  height: 100rpx;
}

.voice-wave-bar {
  width: 8rpx;
  background: linear-gradient(to top, #60a5fa 0%, #a78bfa 100%);
  border-radius: 4rpx;
  animation: wave 0.8s ease-in-out infinite alternate;
}

@keyframes wave {
  from { opacity: 0.5; }
  to { opacity: 1; }
}

.voice-wave-hint {
  margin-top: 20rpx;
  font-size: 28rpx;
  color: rgba(255, 255, 255, 0.7);
}

.voice-wave-preview {
  margin-top: 12rpx;
  font-size: 32rpx;
  color: white;
  text-align: center;
  max-width: 80%;
}

.input-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 16rpx 32rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  background: rgba(10, 10, 15, 0.95);
  backdrop-filter: blur(20px);
  border-top: 1rpx solid rgba(255, 255, 255, 0.1);
}

.input-bar--keyboard {
  padding-bottom: 16rpx;
}

.interrupt-fab {
  position: absolute;
  right: 32rpx;
  bottom: calc(160rpx + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20rpx 32rpx;
  background: rgba(239, 68, 68, 0.9);
  border-radius: 50rpx;
  animation: float 2s ease-in-out infinite;
  z-index: 20;
}

@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-10rpx); }
}

.interrupt-fab__icon {
  font-size: 32rpx;
  color: white;
}

.interrupt-fab__label {
  font-size: 20rpx;
  color: rgba(255, 255, 255, 0.8);
}

.input-bar__inner {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.input-bar__mode {
  width: 80rpx;
  height: 80rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 50%;
}

.mode-icon {
  font-size: 36rpx;
}

.input-bar__input-wrap {
  flex: 1;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 40rpx;
  padding: 0 32rpx;
}

.input-bar__input {
  width: 100%;
  height: 80rpx;
  font-size: 30rpx;
  color: white;
  background: transparent;
}

.input-bar__send {
  width: 80rpx;
  height: 80rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
  border-radius: 50%;
  font-size: 36rpx;
  color: white;
  
  &.disabled {
    opacity: 0.5;
  }
}

.voice-input-area {
  flex: 1;
  display: flex;
  justify-content: center;
}

.voice-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 160rpx;
  height: 160rpx;
  background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 100%);
  border-radius: 50%;
  position: relative;
  
  &.active {
    transform: scale(0.95);
    box-shadow: 0 0 60rpx rgba(100, 200, 255, 0.6);
  }
}

.voice-btn__ring {
  position: absolute;
  inset: -10rpx;
  border: 3rpx solid rgba(100, 200, 255, 0.3);
  border-radius: 50%;
  animation: ring-pulse 1.5s ease-out infinite;
}

@keyframes ring-pulse {
  from { transform: scale(1); opacity: 0.5; }
  to { transform: scale(1.2); opacity: 0; }
}

.voice-btn__icon {
  font-size: 48rpx;
}

.voice-btn__label {
  font-size: 22rpx;
  color: rgba(255, 255, 255, 0.9);
  margin-top: 8rpx;
}

.em-fade-up {
  animation: fade-up 0.3s ease-out;
}

@keyframes fade-up {
  from { opacity: 0; transform: translateY(20rpx); }
  to { opacity: 1; transform: translateY(0); }
}

.em-gpu {
  transform: translateZ(0);
}

.em-scroll {
  -webkit-overflow-scrolling: touch;
}

.em-touch {
  cursor: pointer;
}
</style>
