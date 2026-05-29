<template>
  <view class="page">
    <AuroraBg />
    <view class="content" :style="{ paddingBottom: keyboardHeight > 0 ? keyboardHeight + 'px' : '' }">
      <!-- Header -->
      <NavBar title="NOVA" :back="true">
        <template #right>
          <view class="nova-header__right">
            <view :class="['conn-dot', isConnected ? '' : 'conn-dot--disconnected']" />
            <text class="nova-header__mode-tag">{{ isConnected ? '已连接' : '未连接' }}</text>
          </view>
        </template>
      </NavBar>

      <!-- Chat Area -->
      <scroll-view ref="chatScrollRef" scroll-y class="chat-area" :scroll-into-view="scrollToId" :scroll-with-animation="true" :enhanced="true" :show-scrollbar="false">
        <!-- Empty State -->
        <view v-if="messages.length === 0 && !loading" class="nova-empty em-fade-up">
          <view class="nova-empty__orb">
            <view class="nova-empty__ring" />
            <view class="nova-empty__core">✦</view>
          </view>
          <text class="nova-empty__title">NOVA 语音助手</text>
          <text class="nova-empty__desc">按住下方按钮，和我语音聊天吧</text>
          <view class="nova-empty__hints">
            <view v-for="hint in emptyHints" :key="hint" class="nova-empty__hint em-touch" @tap="sendTextDirect(hint)">
              <text>{{ hint }}</text>
            </view>
          </view>
        </view>

        <!-- Messages -->
        <view v-else class="chat-messages">
          <view v-for="(m, i) in messages" :key="i" :id="'msg-' + i" class="chat-msg em-fade-up" :class="'msg-' + m.role">
            <view v-if="m.role === 'nova'" class="chat-msg__avatar em-gpu">
              <text>✦</text>
            </view>
            <view class="chat-msg__bubble" :class="'bubble-' + m.role">
              <text class="chat-msg__text">{{ m.content }}</text>
            </view>
          </view>

          <view v-if="loading" class="chat-msg msg-nova">
            <view class="chat-msg__avatar em-gpu">
              <text class="nova-thinking">✦</text>
            </view>
            <view class="chat-msg__bubble bubble-nova">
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

      <!-- Voice Recording Wave -->
      <view v-if="isRecording" class="nova-wave em-gpu">
        <view class="nova-wave__bars">
          <view v-for="i in 20" :key="i" class="nova-wave__bar" :style="{ height: waveHeights[i - 1] + 'px' }" />
        </view>
        <text class="nova-wave__status">{{ recordingStatus }}</text>
        <text v-if="asrPreview" class="nova-wave__preview">{{ asrPreview }}</text>
      </view>

      <!-- Voice Button (Center-Bottom Area) -->
      <view class="nova-voice-section" :class="{ 'nova-voice-section--recording': isRecording }">
        <!-- Interrupt TTS -->
        <view v-if="ttsPlaying" class="nova-interrupt em-touch" @tap="stopTTS">
          <text class="nova-interrupt__icon">⏹</text>
          <text class="nova-interrupt__label">停止播放</text>
        </view>

        <view class="nova-voice-btn em-touch" :class="{ active: isRecording }" @mousedown.prevent="startRecording" @mouseup.prevent="stopRecording" @mouseleave.prevent="stopRecording" @touchstart.prevent="startRecording" @touchend.prevent="stopRecording" @touchcancel.prevent="stopRecording">
          <view class="nova-voice-btn__ring" />
          <view class="nova-voice-btn__inner">
            <text class="nova-voice-btn__icon">{{ isRecording ? '🎤' : '🎙' }}</text>
          </view>
          <text class="nova-voice-btn__label">{{ isRecording ? '松开发送' : '按住说话' }}</text>
        </view>
      </view>

      <!-- Text Input (Minimal, Bottom) -->
      <view class="nova-input-bar em-gpu" :class="{ 'nova-input-bar--keyboard': keyboardHeight > 0 }">
        <view class="nova-input-bar__inner">
          <view class="nova-input-bar__icon em-touch" @tap="toggleInputMode">
            <text>{{ isVoiceMode ? '⌨' : '🎙' }}</text>
          </view>

          <template v-if="!isVoiceMode">
            <view class="nova-input-bar__wrap">
              <input v-model="inputText" type="text" class="nova-input-bar__input" placeholder="或输入文字…" :maxlength="MAX_INPUT_LEN" confirm-type="send" :adjust-position="false" :disabled="loading" @confirm="sendText" @focus="onInputFocus" @blur="onInputBlur" />
            </view>
            <view class="nova-input-bar__send em-touch" :class="{ disabled: !inputText.trim() || loading }" @tap="sendText">
              <text>↑</text>
            </view>
          </template>

          <template v-else>
            <view class="nova-input-bar__placeholder">
              <text class="nova-input-bar__placeholder-text">语音输入模式</text>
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
import { hapticLight, hapticMedium } from '@/utils/platform'
import { novaChat, transcribe } from '@/services/api'

interface NovaMessage {
  role: 'user' | 'nova'
  content: string
  mode?: string
}

const messages = ref<NovaMessage[]>([])
const inputText = ref('')
const loading = ref(false)
const isVoiceMode = ref(true)
const isRecording = ref(false)
const recordingStatus = ref('正在听…')
const asrPreview = ref('')
const novaMode = ref('casual')
const scrollToId = ref('')
const keyboardHeight = ref(0)
const inputFocused = ref(false)
const ttsPlaying = ref(false)
const isConnected = ref(false)

const waveCount = 20
const waveHeights = ref<number[]>(Array.from({ length: waveCount }, () => 20 + Math.random() * 50))
let waveInterval: ReturnType<typeof setInterval> | null = null

let currentAudioCtx: UniApp.InnerAudioContext | null = null
let _sendLock = false
const MAX_INPUT_LEN = 1000
let recordedFilePath = ''
let audioContext: AudioContext | null = null
let mediaRecorder: MediaRecorder | null = null
let audioChunks: Blob[] = []

const emptyHints = [
  '给我讲个关于 AI 的有趣故事',
  '如何提高工作效率？',
  '帮我规划一次旅行',
  '解释一下量子计算',
]

const modeLabels: Record<string, string> = {
  companion: '陪伴中',
  creative: '创意中',
  tech: '技术中',
  casual: '聊天中',
}
const modeTag = computed(() => modeLabels[novaMode.value] || '聊天中')

onMounted(() => {
  isConnected.value = true // 简单起见，先假设已连接
  // #ifdef APP-PLUS
  uni.onKeyboardHeightChange((res) => {
    keyboardHeight.value = res.height > 0 ? res.height : 0
  })
  // #endif
})

onUnmounted(() => {
  clearWaveInterval()
  stopTTS()
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
  if (audioContext) {
    audioContext.close()
  }
})

function startWaveAnimation() {
  clearWaveInterval()
  waveInterval = setInterval(() => {
    waveHeights.value = waveHeights.value.map(() => 15 + Math.random() * 55)
  }, 80)
}

function clearWaveInterval() {
  if (waveInterval) {
    clearInterval(waveInterval)
    waveInterval = null
  }
}

function onInputFocus() {
  inputFocused.value = true
  scrollToBottom()
}
function onInputBlur() {
  inputFocused.value = false
}

function scrollToBottom() {
  nextTick(() => {
    if (messages.value.length > 0) {
      scrollToId.value = 'msg-' + (messages.value.length - 1)
    }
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

function toggleInputMode() {
  isVoiceMode.value = !isVoiceMode.value
}

async function doChat(text: string) {
  loading.value = true
  try {
    const res = await novaChat({
      message: text,
      sessionId: 'nova-' + Math.random().toString(36).slice(2, 10),
      mode: novaMode.value,
    }) as any

    if (res && res.response) {
      messages.value.push({
        role: 'nova',
        content: res.response,
        mode: res.mode,
      })
      novaMode.value = res.mode || 'casual'
      await nextTick(() => scrollToBottom())

      if (res.speech) {
        await playTTS(res.speech)
      }
    } else {
      messages.value.push({
        role: 'nova',
        content: res?.response || '抱歉，我暂时无法回复，请稍后再试。',
      })
    }
  } catch (err) {
    console.error('[NOVA] 聊天错误:', err)
    messages.value.push({
      role: 'nova',
      content: '抱歉，我暂时无法回复，请稍后再试。',
    })
  } finally {
    loading.value = false
  }
}

async function playTTS(audioBase64: string) {
  if (!audioBase64) return
  ttsPlaying.value = true

  try {
    // #ifdef APP-PLUS
    const tempFilePath = `${uni.env.USER_DATA_PATH}/tts_${Date.now()}.wav`
    const audioData = uni.base64ToArrayBuffer(audioBase64)
    await uni.getFileSystemManager().writeFile({
      filePath: tempFilePath,
      data: audioData,
      encoding: 'binary',
    })
    // #endif

    // #ifdef H5
    const byteChars = atob(audioBase64)
    const byteNums = new Array(byteChars.length)
    for (let i = 0; i < byteChars.length; i++) {
      byteNums[i] = byteChars.charCodeAt(i)
    }
    const byteArr = new Uint8Array(byteNums)
    const blob = new Blob([byteArr], { type: 'audio/wav' })
    const objUrl = URL.createObjectURL(blob)
    // #endif

    return new Promise<void>((resolve) => {
      currentAudioCtx = uni.createInnerAudioContext()
      // #ifdef H5
      currentAudioCtx.src = objUrl
      // #endif
      // #ifdef APP-PLUS
      currentAudioCtx.src = tempFilePath
      // #endif
      currentAudioCtx.onEnded(() => {
        ttsPlaying.value = false
        currentAudioCtx?.destroy()
        currentAudioCtx = null
        // #ifdef H5
        if (objUrl) URL.revokeObjectURL(objUrl)
        // #endif
        resolve()
      })
      currentAudioCtx.onError(() => {
        ttsPlaying.value = false
        currentAudioCtx?.destroy()
        currentAudioCtx = null
        resolve()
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

function startRecording() {
  if (isRecording.value || loading.value) return
  isRecording.value = true
  recordingStatus.value = '正在听…'
  asrPreview.value = ''
  audioChunks = []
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
  console.log('[NOVA] 开始获取麦克风权限...')
  navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
    console.log('[NOVA] 麦克风权限获取成功')
    audioContext = new AudioContext()
    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : 'audio/webm'
    mediaRecorder = new MediaRecorder(stream, { mimeType })
    console.log('[NOVA] MediaRecorder 已创建')
    
    mediaRecorder.ondataavailable = (e) => {
      console.log('[NOVA] 收到音频数据块:', e.data.size, 'bytes')
      if (e.data.size > 0) {
        audioChunks.push(e.data)
      }
    }
    
    mediaRecorder.onstop = async () => {
      console.log('[NOVA] 录音停止，处理音频...')
      stream.getTracks().forEach(t => t.stop())
      
      if (audioChunks.length > 0) {
        const blob = new Blob(audioChunks, { type: mimeType })
        recordedFilePath = URL.createObjectURL(blob)
        console.log('[NOVA] 音频 Blob 创建完成，大小:', blob.size, 'bytes')
        await handleRecordingComplete()
      } else {
        console.warn('[NOVA] 没有音频数据')
        resetRecording()
      }
    }
    
    mediaRecorder.start(200)
    console.log('[NOVA] 录音已开始')
  }).catch(err => {
    console.error('[NOVA] H5 录音权限错误:', err)
    uni.showToast({ title: '无法获取麦克风权限: ' + (err as Error).message, icon: 'none' })
    resetRecording()
  })
  // #endif
}

function stopRecording() {
  if (!isRecording.value) return
  recordingStatus.value = '正在处理…'

  // #ifdef APP-PLUS
  const recorder = uni.getRecorderManager()
  recorder.stop()
  // #endif

  // #ifdef H5
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    console.log('[NOVA] 停止录音...')
    mediaRecorder.stop()
  }
  // #endif
}

function resetRecording() {
  isRecording.value = false
  recordingStatus.value = '正在听…'
  asrPreview.value = ''
  clearWaveInterval()
  audioChunks = []
}

async function handleRecordingComplete() {
  if (!recordedFilePath) {
    resetRecording()
    return
  }

  try {
    console.log('[NOVA] 开始转写录音...')
    recordingStatus.value = '正在转写…'
    hapticMedium()

    const uploadResult = await transcribe(recordedFilePath)
    console.log('[NOVA] 转写结果:', uploadResult)

    if (uploadResult && uploadResult.text) {
      const transcribed = uploadResult.text
      asrPreview.value = transcribed

      messages.value.push({ role: 'user', content: transcribed })
      await nextTick(() => scrollToBottom())
      await doChat(transcribed)
    } else {
      uni.showToast({ title: '转写失败，请重试', icon: 'none' })
    }
  } catch (err) {
    console.error('[NOVA] 转写错误:', err)
    uni.showToast({ title: '转写失败，请重试', icon: 'none' })
  } finally {
    // 清理 H5 Blob URL
    // #ifdef H5
    if (recordedFilePath && recordedFilePath.startsWith('blob:')) {
      URL.revokeObjectURL(recordedFilePath)
    }
    // #endif
    resetRecording()
    recordedFilePath = ''
  }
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

/* ── Header ── */
.nova-header__right {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.conn-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: #4ade80;
  animation: conn-pulse 2s infinite;
  
  &--disconnected {
    background: #f87171;
  }
}

@keyframes conn-pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.nova-header__mode-tag {
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.6);
  padding: 4rpx 16rpx;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 16rpx;
}

/* ── Chat Area ── */
.chat-area {
  flex: 1;
  overflow-y: auto;
  padding: 0 32rpx;
}

.nova-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 100rpx 32rpx 60rpx;
}

.nova-empty__orb {
  position: relative;
  width: 180rpx;
  height: 180rpx;
  margin-bottom: 32rpx;
}

.nova-empty__ring {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 3rpx solid rgba(100, 200, 255, 0.3);
  animation: orb-ring 3s linear infinite;
}

.nova-empty__core {
  position: absolute;
  inset: 24rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa, #a78bfa);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 56rpx;
  color: white;
  animation: orb-pulse 2.5s ease-in-out infinite;
}

@keyframes orb-ring {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@keyframes orb-pulse {
  0%, 100% { transform: scale(1); box-shadow: 0 0 30rpx rgba(96, 165, 250, 0.4); }
  50% { transform: scale(1.06); box-shadow: 0 0 60rpx rgba(96, 165, 250, 0.7); }
}

.nova-empty__title {
  font-size: 40rpx;
  font-weight: 700;
  color: white;
  margin-bottom: 12rpx;
}

.nova-empty__desc {
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.5);
  margin-bottom: 40rpx;
}

.nova-empty__hints {
  display: flex;
  flex-wrap: wrap;
  gap: 16rpx;
  justify-content: center;
  max-width: 500rpx;
}

.nova-empty__hint {
  padding: 12rpx 24rpx;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 24rpx;
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.7);
  border: 1rpx solid rgba(255, 255, 255, 0.08);
}

.nova-empty__hint:active {
  background: rgba(255, 255, 255, 0.12);
}

/* ── Chat Messages ── */
.chat-messages {
  padding-bottom: 32rpx;
}

.chat-msg {
  display: flex;
  gap: 20rpx;
  margin-bottom: 32rpx;
}

.chat-msg.msg-user {
  flex-direction: row-reverse;
}

.chat-msg.msg-user .chat-msg__bubble {
  background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
  border-radius: 32rpx 8rpx 32rpx 32rpx;
}

.chat-msg.msg-nova .chat-msg__bubble {
  background: rgba(255, 255, 255, 0.08);
  border-radius: 8rpx 32rpx 32rpx 32rpx;
}

.chat-msg__avatar {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa, #a78bfa);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32rpx;
  color: white;
  flex-shrink: 0;
}

.chat-msg__bubble {
  max-width: 70%;
  padding: 20rpx 28rpx;
}

.chat-msg__text {
  font-size: 28rpx;
  line-height: 1.6;
  color: white;
}

.nova-thinking {
  animation: thinking 1.5s ease-in-out infinite;
}

@keyframes thinking {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.typing-dots {
  display: flex;
  gap: 8rpx;
  padding: 8rpx 0;
}

.typing-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.6);
  animation: typing-dot 1.4s ease-in-out infinite both;
}

.typing-dot:nth-child(1) { animation-delay: 0s; }
.typing-dot:nth-child(2) { animation-delay: 0.2s; }
.typing-dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes typing-dot {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.5; }
  40% { transform: scale(1); opacity: 1; }
}

.chat-spacer {
  height: 200rpx;
}

/* ── Voice Wave ── */
.nova-wave {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24rpx;
  padding: 40rpx 60rpx;
  background: rgba(0, 0, 0, 0.6);
  border-radius: 24rpx;
  backdrop-filter: blur(20px);
  z-index: 100;
}

.nova-wave__bars {
  display: flex;
  align-items: center;
  gap: 6rpx;
  height: 80rpx;
}

.nova-wave__bar {
  width: 6rpx;
  background: linear-gradient(180deg, #60a5fa 0%, #3b82f6 100%);
  border-radius: 3rpx;
  transition: height 0.08s ease-out;
}

.nova-wave__status {
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.8);
}

.nova-wave__preview {
  font-size: 28rpx;
  color: #60a5fa;
  max-width: 400rpx;
  text-align: center;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ── Voice Section ── */
.nova-voice-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20rpx;
  padding: 20rpx 32rpx;
  padding-bottom: calc(20rpx + env(safe-area-inset-bottom));
}

.nova-voice-section.nova-voice-section--recording .nova-voice-btn__ring {
  animation: ring-pulse 1s ease-out infinite;
  box-shadow: 0 0 40rpx rgba(239, 68, 68, 0.4);
}

.nova-voice-section.nova-voice-section--recording .nova-voice-btn__inner {
  background: linear-gradient(135deg, #ef4444, #dc2626);
}

@keyframes ring-pulse {
  0% { transform: scale(1); opacity: 1; }
  100% { transform: scale(1.2); opacity: 0; }
}

.nova-interrupt {
  display: flex;
  align-items: center;
  gap: 12rpx;
  padding: 16rpx 32rpx;
  background: rgba(239, 68, 68, 0.2);
  border-radius: 32rpx;
  border: 1rpx solid rgba(239, 68, 68, 0.3);
}

.nova-interrupt__icon {
  font-size: 32rpx;
}

.nova-interrupt__label {
  font-size: 26rpx;
  color: #ef4444;
}

.nova-voice-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  padding: 24rpx 60rpx;
}

.nova-voice-btn.active .nova-voice-btn__icon {
  animation: icon-bounce 0.5s ease-in-out infinite;
}

@keyframes icon-bounce {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}

.nova-voice-btn__ring {
  position: absolute;
  width: 160rpx;
  height: 160rpx;
  border-radius: 50%;
  border: 4rpx solid rgba(96, 165, 250, 0.4);
}

.nova-voice-btn__inner {
  width: 140rpx;
  height: 140rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8rpx 32rpx rgba(96, 165, 250, 0.4);
}

.nova-voice-btn__icon {
  font-size: 56rpx;
}

.nova-voice-btn__label {
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.7);
}

/* ── Input Bar ── */
.nova-input-bar {
  display: flex;
  align-items: center;
  padding: 16rpx 24rpx;
  background: rgba(0, 0, 0, 0.4);
  border-top: 1rpx solid rgba(255, 255, 255, 0.05);
}

.nova-input-bar.nova-input-bar--keyboard {
  background: rgba(0, 0, 0, 0.6);
}

.nova-input-bar__inner {
  display: flex;
  align-items: center;
  flex: 1;
  gap: 16rpx;
}

.nova-input-bar__icon {
  width: 64rpx;
  height: 64rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32rpx;
  color: rgba(255, 255, 255, 0.6);
}

.nova-input-bar__wrap {
  flex: 1;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 32rpx;
  padding: 0 24rpx;
}

.nova-input-bar__input {
  width: 100%;
  height: 72rpx;
  font-size: 28rpx;
  color: white;
  background: transparent;
}

.nova-input-bar__send {
  width: 72rpx;
  height: 72rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
  border-radius: 50%;
  font-size: 32rpx;
  color: white;
}

.nova-input-bar__send.disabled {
  background: rgba(255, 255, 255, 0.1);
  color: rgba(255, 255, 255, 0.3);
}

.nova-input-bar__placeholder {
  flex: 1;
  padding: 20rpx 24rpx;
}

.nova-input-bar__placeholder-text {
  font-size: 26rpx;
  color: rgba(255, 255, 255, 0.3);
}

/* ── Animations ── */
.em-fade-up {
  animation: fade-up 0.3s ease-out;
}

@keyframes fade-up {
  from {
    opacity: 0;
    transform: translateY(20rpx);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
