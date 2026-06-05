<template>
  <view class="page">
    <AuroraBg />
    <view class="content">
      <NavBar title="每日定点规划" :back="true" />

      <scroll-view
        scroll-y
        class="main-scroll"
        :enhanced="true"
        :show-scrollbar="false"
      >
        <!-- 顶部摘要 -->
        <view class="summary-card em-fade-up">
          <view class="summary-glow" />
          <view class="summary-top">
            <view class="summary-icon">⏰</view>
            <view class="summary-info">
              <text class="summary-title">定时任务</text>
              <text class="summary-count">{{ activeCount }} 个运行中 / {{ totalCount }} 个总计</text>
            </view>
          </view>
          <!-- 本周统计 -->
          <view v-if="weeklySummary" class="summary-stats">
            <view class="stat-item">
              <text class="stat-num">{{ weeklySummary.total_pushes }}</text>
              <text class="stat-label">本周推送</text>
            </view>
            <view class="stat-item">
              <text class="stat-num">{{ weeklySummary.streak_days }}</text>
              <text class="stat-label">连续天数</text>
            </view>
            <view class="stat-item">
              <text class="stat-num">{{ totalCount }}</text>
              <text class="stat-label">总任务数</text>
            </view>
          </view>
        </view>

        <!-- 今日推送时间线 -->
        <view v-if="todayTimeline.length > 0" class="timeline-section em-fade-up">
          <text class="section-title">📋 今日推送</text>
          <view class="timeline-list">
            <view v-for="item in todayTimeline" :key="item.time" class="timeline-item">
              <view class="timeline-dot" />
              <view class="timeline-line" />
              <view class="timeline-card">
                <text class="timeline-time">{{ item.time }}</text>
                <text class="timeline-type">{{ planTypeEmoji(item.plan_type) }} {{ planTypeLabel(item.plan_type) }}</text>
                <text class="timeline-text">{{ item.content_text }}</text>
              </view>
            </view>
          </view>
        </view>

        <!-- 添加新任务 -->
        <view class="add-section em-fade-up">
          <view class="add-card" @tap="showAddDialog = true">
            <view class="add-icon">➕</view>
            <view class="add-info">
              <text class="add-title">添加新任务</text>
              <text class="add-desc">语音或文字输入，例如"每天晚上8点我要练习产品经理面试"</text>
            </view>
          </view>
        </view>

        <!-- 任务列表 -->
        <view v-if="plans.length > 0" class="plan-list">
          <view
            v-for="plan in plans"
            :key="plan.id"
            class="plan-card em-fade-up"
            :class="{ paused: plan.status === 'paused' }"
          >
            <view class="plan-card-glow" />
            <view class="plan-top">
              <view class="plan-time-badge">
                <text class="plan-time-emoji">{{ timeEmoji(plan.time) }}</text>
                <text class="plan-time-text">{{ plan.time }}</text>
              </view>
              <view class="plan-status" :class="plan.status">
                <view class="plan-status-dot" />
                <text>{{ statusLabel(plan.status) }}</text>
              </view>
            </view>

            <view class="plan-body">
              <view class="plan-type-row">
                <text class="plan-type-emoji">{{ planTypeEmoji(plan.plan_type) }}</text>
                <text class="plan-type-label">{{ planTypeLabel(plan.plan_type) }}</text>
                <text v-if="plan.difficulty !== 'normal'" class="plan-diff">
                  {{ difficultyLabel(plan.difficulty) }}
                </text>
              </view>
              <text class="plan-target">{{ plan.target || '未设定目标' }}</text>
              <text v-if="plan.content_requirement" class="plan-requirement">
                📋 {{ plan.content_requirement }}
              </text>
              <view class="plan-meta">
                <text class="plan-push-count">已推送 {{ plan.push_count }} 次</text>
                <text v-if="plan.last_pushed_at" class="plan-last-push">
                  最近：{{ formatTime(plan.last_pushed_at) }}
                </text>
              </view>
            </view>

            <view class="plan-actions">
              <view class="plan-switch-wrap">
                <switch
                  :checked="plan.status === 'active'"
                  :disabled="false"
                  color="#A78BFA"
                  @change="togglePlan(plan, $event)"
                />
                <text class="plan-switch-label">
                  {{ plan.status === 'active' ? '已开启' : '已暂停' }}
                </text>
              </view>
              <view class="plan-actions-right">
                <view class="plan-btn small" :class="plan.status === 'active' ? 'pause' : 'resume'" @tap="showPauseOptions(plan)">
                  <text>{{ plan.status === 'active' ? '⏸' : '▶' }}</text>
                </view>
                <view class="plan-btn small detail" @tap="showHistory(plan)">
                  <text>📋</text>
                </view>
                <view class="plan-btn small danger" @tap="removePlan(plan)">
                  <text>🗑</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <!-- 空状态 -->
        <view v-else class="empty-state em-fade-up">
          <text class="empty-emoji">🕐</text>
          <text class="empty-title">还没有定时任务</text>
          <text class="empty-desc">
            点击上方"添加新任务"，或直接对我说：{"\n"}
            "每天晚上8点我要练习产品经理面试"
          </text>
        </view>

        <!-- 底部安全区 -->
        <view class="bottom-spacer" />
      </scroll-view>

      <!-- 添加任务弹窗 -->
      <view v-if="showAddDialog" class="dialog-mask" @tap="showAddDialog = false">
        <view class="dialog-card" @tap.stop>
          <text class="dialog-title">添加定时任务</text>

          <view class="dialog-input-wrap">
            <textarea
              v-model="addText"
              class="dialog-input"
              :auto-height="true"
              placeholder="例如：每天晚上8点我要练习产品经理面试，帮我准备面试题和答题思路"
              :maxlength="200"
            />
          </view>

          <!-- 快捷示例 -->
          <view class="quick-examples">
            <text class="qe-label">快捷示例：</text>
            <view class="qe-list">
              <text
                v-for="ex in quickExamples"
                :key="ex"
                class="qe-item"
                @tap="addText = ex"
              >{{ ex }}</text>
            </view>
          </view>

          <view class="dialog-btns">
            <view class="dialog-btn cancel" @tap="showAddDialog = false">
              <text>取消</text>
            </view>
            <view
              class="dialog-btn confirm"
              :class="{ disabled: !addText.trim() || adding }"
              @tap="doCreate"
            >
              <text>{{ adding ? '解析中...' : '创建任务' }}</text>
            </view>
          </view>

          <!-- 确认消息 -->
          <view v-if="confirmMsg" class="confirm-card">
            <text class="confirm-text">{{ confirmMsg }}</text>
          </view>
        </view>
      </view>

      <!-- 推送历史弹窗 -->
      <view v-if="showHistoryDialog" class="dialog-mask" @tap="showHistoryDialog = false">
        <view class="dialog-card dialog-history" @tap.stop>
          <view class="history-header">
            <text class="dialog-title">推送历史</text>
            <text class="history-close" @tap="showHistoryDialog = false">✕</text>
          </view>
          <scroll-view
            scroll-y
            class="history-list"
            :show-scrollbar="false"
          >
            <view v-if="historyList.length === 0" class="history-empty">
              <text>暂无推送记录</text>
            </view>
            <view
              v-for="h in historyList"
              :key="h.id"
              class="history-item"
            >
              <view class="history-time">
                <text>{{ formatFullTime(h.pushed_at) }}</text>
              </view>
              <text class="history-content">{{ h.content_text }}</text>
              <view v-if="h.tts_path" class="history-audio">
                <text class="history-audio-tip">🎵 已语音播报</text>
              </view>
            </view>
          </scroll-view>
        </view>
      </view>

      <!-- 推送提醒弹窗 -->
      <view v-if="pushAlert" class="push-alert-mask" @tap="dismissPush">
        <view class="push-alert-card" @tap.stop>
          <view class="push-alert-glow" />
          <text class="push-alert-emoji">{{ planTypeEmoji(pushAlert.plan_type) }}</text>
          <text class="push-alert-title">定时任务提醒</text>
          <text class="push-alert-target">{{ pushAlert.target }}</text>
          <text class="push-alert-text">{{ pushAlert.voice_text }}</text>
          <view class="push-alert-btns">
            <view v-if="pushAlert.tts_url" class="push-alert-btn audio" :class="{ playing: pushPlaying }" @tap="pushPlaying ? stopPushAudio() : playPushAudio(pushAlert.tts_url)">
              <text>{{ pushPlaying ? '⏹ 停止' : '🔊 播报' }}</text>
            </view>
            <view class="push-alert-btn confirm" @tap="dismissPush">
              <text>知道了 👍</text>
            </view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import {
  listPlans,
  createPlan,
  deletePlan,
  pausePlan,
  resumePlan,
  pausePlanWeek,
  getPushHistory,
  getWeeklySummary,
  getTodayTimeline,
  getPendingPushes,
  ackPendingPush,
  planTypeLabel,
  planTypeEmoji,
  difficultyLabel,
  statusLabel,
  type Plan,
  type PushHistoryItem,
  type TimelineItem,
  type WeeklySummary,
  type PendingPush,
} from '@/services/api/plans'
import { ttsService } from '@/services/tts'

// 状态
const plans = ref<Plan[]>([])
const loading = ref(true)
const adding = ref(false)
const addText = ref('')
const showAddDialog = ref(false)
const confirmMsg = ref('')
const showHistoryDialog = ref(false)
const historyList = ref<PushHistoryItem[]>([])
const todayTimeline = ref<TimelineItem[]>([])
const weeklySummary = ref<WeeklySummary | null>(null)
const pushAlert = ref<PendingPush | null>(null)

// 定时轮询
let pollTimer: number | null = null
let planAudioCtx: UniApp.InnerAudioContext | null = null
const announcedPushIds = new Set<string>()

// 快捷示例
const quickExamples = [
  '每天早上8:50推送昨天最火热的技术博客',
  '每天晚上8点我要练习产品经理面试',
  '每天早上7点叫我起床，告诉我天气和待办',
  '每天下午3点提醒我起来运动15分钟',
  '每天晚上10点推送一个写作主题给我',
]

// 计算属性
const activeCount = computed(() => plans.value.filter(p => p.status === 'active').length)
const totalCount = computed(() => plans.value.length)

// 时间 emoji
function timeEmoji(time: string): string {
  const h = parseInt(time.split(':')[0])
  if (h < 6) return '🌙'
  if (h < 9) return '🌅'
  if (h < 12) return '☀️'
  if (h < 14) return '🌤'
  if (h < 18) return '🌤'
  if (h < 21) return '🌆'
  return '🌙'
}

function formatTime(ts: number): string {
  const d = new Date(ts * 1000)
  const now = new Date()
  const diff = now.getTime() - d.getTime()
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < 86400000) return `${Math.floor(diff / 3600000)} 小时前`
  return `${d.getMonth() + 1}/${d.getDate()}`
}

function formatFullTime(ts: number): string {
  const d = new Date(ts * 1000)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

// 加载任务列表
async function loadPlans() {
  try {
    const data = await listPlans()
    plans.value = data.plans || []
  } catch (e) {
    console.error('加载定时任务失败:', e)
  } finally {
    loading.value = false
  }
}

// 加载周总结
async function loadWeekly() {
  try {
    weeklySummary.value = await getWeeklySummary()
  } catch (e) {
    // 忽略
  }
}

// 加载今日时间线
async function loadTimeline() {
  try {
    const data = await getTodayTimeline()
    todayTimeline.value = data.timeline || []
  } catch (e) {
    // 忽略
  }
}

// 创建任务
async function doCreate() {
  if (!addText.value.trim() || adding.value) return
  adding.value = true
  try {
    const result = await createPlan(addText.value.trim())
    confirmMsg.value = result.confirm_message || '任务已创建！'
    addText.value = ''
    ttsService.speakPlan(confirmMsg.value)

    // 延迟关闭，让用户看到确认消息
    setTimeout(() => {
      showAddDialog.value = false
      confirmMsg.value = ''
    }, 3000)

    await loadPlans()
  } catch (e: any) {
    uni.showToast({ title: e.message || '创建失败', icon: 'none' })
  } finally {
    adding.value = false
  }
}

// 暂停/恢复（Switch 切换）
async function togglePlan(plan: Plan, e?: any) {
  const checked = e ? e.detail.value : (plan.status !== 'active')
  try {
    if (checked) {
      await resumePlan(plan.id)
    } else {
      await pausePlan(plan.id)
    }
    await loadPlans()
  } catch (e: any) {
    uni.showToast({ title: e.message || '操作失败', icon: 'none' })
  }
}

// 暂停选项（1天/3天/7天/永久）
function showPauseOptions(plan: Plan) {
  if (plan.status === 'paused') {
    // 恢复
    resumePlan(plan.id).then(() => {
      uni.showToast({ title: '已恢复', icon: 'success' })
      loadPlans()
    })
    return
  }
  uni.showActionSheet({
    itemList: ['暂停1天', '暂停3天', '暂停7天', '永久暂停'],
    success: async (res) => {
      const days = [1, 3, 7, 0][res.tapIndex]
      try {
        if (days === 0) {
          await pausePlan(plan.id)
          uni.showToast({ title: '已暂停', icon: 'success' })
        } else {
          const result = await pausePlanWeek(plan.id, days)
          uni.showToast({ title: result.resume_hint || `已暂停${days}天`, icon: 'success' })
        }
        await loadPlans()
      } catch (e: any) {
        uni.showToast({ title: e.message || '操作失败', icon: 'none' })
      }
    },
  })
}

// 删除
async function removePlan(plan: Plan) {
  const res = await new Promise<boolean>((resolve) => {
    uni.showModal({
      title: '确认删除',
      content: `确定要删除「${plan.target || planTypeLabel(plan.plan_type)}」这个定时任务吗？`,
      success: (r) => resolve(r.confirm),
    })
  })
  if (!res) return
  try {
    await deletePlan(plan.id)
    uni.showToast({ title: '已删除', icon: 'success' })
    await loadPlans()
  } catch (e: any) {
    uni.showToast({ title: e.message || '删除失败', icon: 'none' })
  }
}

// 查看历史
async function showHistory(plan: Plan) {
  try {
    const data = await getPushHistory(plan.id)
    historyList.value = data.history || []
    showHistoryDialog.value = true
  } catch (e: any) {
    uni.showToast({ title: e.message || '加载失败', icon: 'none' })
  }
}

// 轮询待推送任务
async function pollPushes() {
  try {
    const data = await getPendingPushes()
    if (data.pushes && data.pushes.length > 0) {
      const push = data.pushes[0]
      pushAlert.value = push
      // 自动语音播报
      if (push.voice_text && !announcedPushIds.has(push.push_id)) {
        announcedPushIds.add(push.push_id)
        pushPlaying.value = true
        ttsService.speakPlan(push.voice_text)
        setTimeout(() => { pushPlaying.value = false }, 15000)
      }
    }
  } catch (e) {
    // 忽略
  }
}

// 语音播放
const pushPlaying = ref(false)

function playPushAudio(url?: string) {
  if (pushAlert.value?.voice_text) {
    pushPlaying.value = true
    ttsService.speakPlan(pushAlert.value.voice_text)
    setTimeout(() => { pushPlaying.value = false }, 15000)
  }
}

function stopPushAudio() {
  ttsService.stop()
  if (planAudioCtx) {
    try {
      planAudioCtx.stop()
    } catch {}
  }
  pushPlaying.value = false
}

function dismissPush() {
  stopPushAudio()
  // 确认收到推送
  if (pushAlert.value?.push_id) {
    ackPendingPush(pushAlert.value.push_id).catch(() => {})
  }
  pushAlert.value = null
}

onMounted(async () => {
  await Promise.all([loadPlans(), loadWeekly(), loadTimeline()])
  // 初始化音频
  initPlanAudio()
  // 每30秒轮询一次待推送任务
  pollTimer = setInterval(pollPushes, 30000) as unknown as number
  // 首次立即检查
  pollPushes()
})

function initPlanAudio() {
  if (planAudioCtx) return
  try {
    planAudioCtx = uni.createInnerAudioContext()
    planAudioCtx.onEnded(() => { pushPlaying.value = false })
    planAudioCtx.onError(() => { pushPlaying.value = false })
  } catch {
    planAudioCtx = null
  }
}

onUnmounted(() => {
  if (pollTimer) {
    clearInterval(pollTimer)
  }
  // #ifdef H5
  if (planAudioCtx) {
    planAudioCtx.destroy()
    planAudioCtx = null
  }
  // #endif
})
</script>

<style scoped lang="scss">
.page {
  min-height: 100vh;
  background: #0A0A14;
  color: #E2E8F0;
  position: relative;
}

.content {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  height: 100vh;
}

.main-scroll {
  flex: 1;
  padding: 16px 16px 0;
  height: 0;
  min-height: 0;
  overflow: hidden;
}

/* ── 摘要卡片 ── */
.summary-card {
  position: relative;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 16px;
  padding: 20px;
  margin-bottom: 16px;
  overflow: hidden;
}

.summary-glow {
  position: absolute;
  top: -40px;
  right: -40px;
  width: 120px;
  height: 120px;
  background: radial-gradient(circle, rgba(167, 139, 250, 0.15), transparent 70%);
  border-radius: 50%;
}

.summary-top {
  display: flex;
  align-items: center;
  gap: 12px;
  position: relative;
  z-index: 1;
}

.summary-icon {
  font-size: 32px;
}

.summary-info {
  display: flex;
  flex-direction: column;
}

.summary-title {
  font-size: 18px;
  font-weight: 700;
  color: #fff;
}

.summary-count {
  font-size: 13px;
  color: #94A3B8;
  margin-top: 4px;
}

.summary-stats {
  display: flex;
  margin-top: 16px;
  position: relative;
  z-index: 1;
}

.stat-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;

  &:not(:last-child) {
    border-right: 1px solid rgba(255, 255, 255, 0.08);
  }
}

.stat-num {
  font-size: 24px;
  font-weight: 800;
  background: linear-gradient(135deg, #A78BFA, #38BDF8);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.stat-label {
  font-size: 12px;
  color: #64748B;
  margin-top: 4px;
}

/* ── 添加按钮 ── */
.add-section {
  margin-bottom: 16px;
}

.add-card {
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px dashed rgba(167, 139, 250, 0.3);
  border-radius: 16px;
  padding: 16px;
  cursor: pointer;

  &:active {
    background: rgba(167, 139, 250, 0.08);
  }
}

.add-icon {
  font-size: 28px;
  flex-shrink: 0;
}

.add-info {
  display: flex;
  flex-direction: column;
}

.add-title {
  font-size: 15px;
  font-weight: 600;
  color: #A78BFA;
}

.add-desc {
  font-size: 12px;
  color: #64748B;
  margin-top: 4px;
  line-height: 1.5;
}

/* ── 任务列表 ── */
.plan-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.plan-card {
  position: relative;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 16px;
  padding: 16px;
  overflow: hidden;

  &.paused {
    opacity: 0.6;
  }
}

.plan-card-glow {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(167, 139, 250, 0.3), transparent);
}

.plan-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.plan-time-badge {
  display: flex;
  align-items: center;
  gap: 6px;
  background: rgba(167, 139, 250, 0.1);
  border-radius: 8px;
  padding: 4px 12px;
}

.plan-time-emoji {
  font-size: 16px;
}

.plan-time-text {
  font-size: 15px;
  font-weight: 700;
  color: #A78BFA;
}

.plan-status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #94A3B8;

  &.active {
    color: #34D399;
  }

  &.paused {
    color: #FBBF24;
  }
}

.plan-status-dot {
  width: 6px;
  height: 6px;
  border-radius: 3px;

  .active & {
    background: #34D399;
  }

  .paused & {
    background: #FBBF24;
  }
}

.plan-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.plan-type-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.plan-type-emoji {
  font-size: 18px;
}

.plan-type-label {
  font-size: 14px;
  font-weight: 600;
  color: #E2E8F0;
}

.plan-diff {
  font-size: 11px;
  color: #A78BFA;
  background: rgba(167, 139, 250, 0.1);
  padding: 2px 8px;
  border-radius: 6px;
}

.plan-target {
  font-size: 14px;
  color: #CBD5E1;
}

.plan-requirement {
  font-size: 12px;
  color: #94A3B8;
}

.plan-meta {
  display: flex;
  gap: 16px;
  margin-top: 4px;
}

.plan-push-count,
.plan-last-push {
  font-size: 11px;
  color: #64748B;
}

.plan-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.04);
}

.plan-btn {
  flex: 1;
  text-align: center;
  padding: 8px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;

  &.pause {
    background: rgba(251, 191, 36, 0.1);
    color: #FBBF24;
  }

  &.resume {
    background: rgba(52, 211, 153, 0.1);
    color: #34D399;
  }

  &.detail {
    background: rgba(167, 139, 250, 0.1);
    color: #A78BFA;
  }

  &.danger {
    background: rgba(248, 113, 113, 0.1);
    color: #F87171;
  }

  &:active {
    opacity: 0.7;
  }
}

/* ── 空状态 ── */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 60px 20px;
}

.empty-emoji {
  font-size: 48px;
  margin-bottom: 16px;
}

.empty-title {
  font-size: 18px;
  font-weight: 600;
  color: #CBD5E1;
  margin-bottom: 8px;
}

.empty-desc {
  font-size: 13px;
  color: #64748B;
  text-align: center;
  line-height: 1.6;
  white-space: pre-line;
}

/* ── 弹窗 ── */
.dialog-mask {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  z-index: 100;
  display: flex;
  justify-content: center;
  align-items: flex-end;
}

.dialog-card {
  width: 100%;
  max-width: 500px;
  max-height: 80vh;
  background: #1A1A2E;
  border-radius: 20px 20px 0 0;
  padding: 24px;
  display: flex;
  flex-direction: column;
}

.dialog-history {
  max-height: 70vh;
}

.dialog-title {
  font-size: 18px;
  font-weight: 700;
  color: #fff;
  margin-bottom: 16px;
}

.dialog-input-wrap {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 12px;
  margin-bottom: 12px;
}

.dialog-input {
  width: 100%;
  min-height: 80px;
  font-size: 15px;
  color: #E2E8F0;
  line-height: 1.6;
}

.quick-examples {
  margin-bottom: 16px;
}

.qe-label {
  font-size: 12px;
  color: #64748B;
  margin-bottom: 8px;
  display: block;
}

.qe-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qe-item {
  font-size: 12px;
  color: #A78BFA;
  padding: 8px 12px;
  background: rgba(167, 139, 250, 0.06);
  border-radius: 8px;
  cursor: pointer;

  &:active {
    background: rgba(167, 139, 250, 0.12);
  }
}

.dialog-btns {
  display: flex;
  gap: 12px;
}

.dialog-btn {
  flex: 1;
  text-align: center;
  padding: 12px;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;

  &.cancel {
    background: rgba(255, 255, 255, 0.06);
    color: #94A3B8;
  }

  &.confirm {
    background: linear-gradient(135deg, #5B7CFF, #A78BFA);
    color: #fff;

    &.disabled {
      opacity: 0.4;
    }
  }

  &:active {
    opacity: 0.7;
  }
}

.confirm-card {
  margin-top: 12px;
  padding: 12px;
  background: rgba(52, 211, 153, 0.08);
  border: 1px solid rgba(52, 211, 153, 0.2);
  border-radius: 12px;
}

.confirm-text {
  font-size: 13px;
  color: #34D399;
  white-space: pre-line;
  line-height: 1.6;
}

/* ── 历史弹窗 ── */
.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.history-close {
  font-size: 20px;
  color: #94A3B8;
  cursor: pointer;
  padding: 4px;
}

.history-list {
  max-height: 400px;
}

.history-empty {
  text-align: center;
  padding: 40px;
  color: #64748B;
  font-size: 14px;
}

.history-item {
  padding: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.04);
}

.history-time {
  font-size: 11px;
  color: #64748B;
  margin-bottom: 6px;
}

.history-content {
  font-size: 13px;
  color: #CBD5E1;
  line-height: 1.6;
}

.history-audio {
  margin-top: 6px;
}

.history-audio-tip {
  font-size: 12px;
  color: #A78BFA;
}

/* ── 推送提醒弹窗 ── */
.push-alert-mask {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.8);
  z-index: 200;
  display: flex;
  justify-content: center;
  align-items: center;
}

.push-alert-card {
  width: 85%;
  max-width: 360px;
  background: #1A1A2E;
  border: 1px solid rgba(167, 139, 250, 0.2);
  border-radius: 20px;
  padding: 32px 24px;
  text-align: center;
  position: relative;
  overflow: hidden;
}

.push-alert-glow {
  position: absolute;
  top: -60px;
  left: 50%;
  transform: translateX(-50%);
  width: 200px;
  height: 200px;
  background: radial-gradient(circle, rgba(167, 139, 250, 0.12), transparent 70%);
  border-radius: 50%;
}

.push-alert-emoji {
  font-size: 48px;
  display: block;
  margin-bottom: 12px;
  position: relative;
  z-index: 1;
}

.push-alert-title {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  margin-bottom: 4px;
  position: relative;
  z-index: 1;
}

.push-alert-target {
  font-size: 14px;
  color: #A78BFA;
  margin-bottom: 16px;
  position: relative;
  z-index: 1;
}

.push-alert-text {
  font-size: 14px;
  color: #CBD5E1;
  line-height: 1.7;
  text-align: left;
  margin-bottom: 24px;
  position: relative;
  z-index: 1;
}

.push-alert-btns {
  position: relative;
  z-index: 1;
}

.push-alert-btn {
  padding: 14px;
  border-radius: 12px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;

  &.confirm {
    flex: 1;
    background: linear-gradient(135deg, #5B7CFF, #A78BFA);
    color: #fff;
  }

  &.audio {
    background: rgba(167,139,250,0.12);
    color: #A78BFA;
    border: 1px solid rgba(167,139,250,0.2);
    &.playing { background: rgba(248,113,113,0.12); color: #F87171; border-color: rgba(248,113,113,0.25); }
  }

  &:active {
    opacity: 0.7;
  }
}

.bottom-spacer {
  height: 40px;
}

/* ── 今日时间线 ── */
.timeline-section {
  margin-bottom: 16px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #CBD5E1;
  margin-bottom: 12px;
  display: block;
}

.timeline-list {
  display: flex;
  flex-direction: column;
}

.timeline-item {
  position: relative;
  padding-left: 24px;
  padding-bottom: 16px;
}

.timeline-item:last-child {
  padding-bottom: 0;
}

.timeline-dot {
  position: absolute;
  left: 4px;
  top: 6px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #A78BFA;
  box-shadow: 0 0 8px rgba(167, 139, 250, 0.4);
}

.timeline-line {
  position: absolute;
  left: 8px;
  top: 20px;
  bottom: 0;
  width: 2px;
  background: rgba(167, 139, 250, 0.2);
}

.timeline-item:last-child .timeline-line {
  display: none;
}

.timeline-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 10px;
  padding: 10px 12px;
}

.timeline-time {
  font-size: 11px;
  color: #64748B;
  margin-bottom: 4px;
  display: block;
}

.timeline-type {
  font-size: 12px;
  color: #A78BFA;
  margin-bottom: 4px;
  display: block;
}

.timeline-text {
  font-size: 12px;
  color: #94A3B8;
  line-height: 1.5;
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ── Switch 开关 ── */
.plan-switch-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.plan-switch-label {
  font-size: 12px;
  color: #94A3B8;
}

.plan-actions-right {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

.plan-btn.small {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  font-size: 16px;
  flex: none;
}
</style>
