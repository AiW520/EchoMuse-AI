/**
 * 定时规划 API 服务
 */
import { request } from './http'

// ── 类型定义 ────────────────────────────────────────────────

export type PlanType = 'interview' | 'learning' | 'exercise' | 'writing' | 'wakeup' | 'meditation' | 'evening_review' | 'custom'
export type PlanStatus = 'active' | 'paused' | 'completed'
export type PlanDifficulty = 'easy' | 'normal' | 'hard'

export interface Plan {
  id: string
  time: string           // HH:MM
  plan_type: PlanType
  target: string
  content_requirement: string
  difficulty: PlanDifficulty
  voice_type: string
  status: PlanStatus
  tag: string
  paused_until: number
  last_pushed_at: number | null
  push_count: number
  created_at: number
  updated_at: number
  confirm_message: string
}

export interface PlanCreateResult extends Plan {
  confirm_message: string
}

export interface PushHistoryItem {
  id: string
  plan_id: string
  pushed_at: number
  content_text: string
  tts_path: string
  listened: boolean
}

export interface WeeklySummary {
  week_start: string
  week_end: string
  total_pushes: number
  completed_pushes: number
  streak_days: number
  by_type: Record<string, number>
  summary_text: string
}

export interface PendingPush {
  plan_id: string
  push_id: string
  plan_type: PlanType
  target: string
  voice_text: string
  tts_url: string
  pushed_at: number
}

export interface TimelineItem {
  time: string
  plan_type: PlanType
  target: string
  content_text: string
  tts_path: string
  listened: boolean
}

// ── API 方法 ────────────────────────────────────────────────

/** 创建定时任务（语音/文字输入，自动解析） */
export async function createPlan(text: string): Promise<PlanCreateResult> {
  return request<PlanCreateResult>({
    url: '/plans',
    method: 'POST',
    data: { text, auto_parse: true },
    timeout: 30000,
  })
}

/** 获取所有定时任务 */
export async function listPlans(): Promise<{ plans: Plan[]; total: number }> {
  return request<{ plans: Plan[]; total: number }>({
    url: '/plans',
    method: 'GET',
  })
}

/** 获取单个定时任务 */
export async function getPlan(planId: string): Promise<Plan> {
  return request<Plan>({
    url: `/plans/${planId}`,
    method: 'GET',
  })
}

/** 更新定时任务 */
export async function updatePlan(
  planId: string,
  updates: Partial<Plan>
): Promise<Plan> {
  return request<Plan>({
    url: `/plans/${planId}`,
    method: 'PUT',
    data: updates,
  })
}

/** 删除定时任务 */
export async function deletePlan(planId: string): Promise<{ deleted: boolean }> {
  return request<{ deleted: boolean }>({
    url: `/plans/${planId}`,
    method: 'DELETE',
  })
}

/** 暂停定时任务 */
export async function pausePlan(planId: string): Promise<Plan> {
  return request<Plan>({
    url: `/plans/${planId}/pause`,
    method: 'POST',
  })
}

/** 恢复定时任务 */
export async function resumePlan(planId: string): Promise<Plan> {
  return request<Plan>({
    url: `/plans/${planId}/resume`,
    method: 'POST',
  })
}

/** 获取推送历史 */
export async function getPushHistory(
  planId: string,
  limit: number = 30
): Promise<{ history: PushHistoryItem[]; total: number }> {
  return request<{ history: PushHistoryItem[]; total: number }>({
    url: `/plans/${planId}/history`,
    method: 'GET',
    data: { limit },
  })
}

/** 获取本周总结 */
export async function getWeeklySummary(): Promise<WeeklySummary> {
  return request<WeeklySummary>({
    url: '/plans/weekly-summary',
    method: 'GET',
  })
}

/** 获取可用音色列表 */
export async function getVoices(): Promise<{ voices: Record<string, string> }> {
  return request<{ voices: Record<string, string> }>({
    url: '/plans/voices',
    method: 'GET',
  })
}

/** 获取待推送任务数据（前端轮询） */
export async function getPendingPushes(): Promise<{ pushes: PendingPush[]; count: number }> {
  return request<{ pushes: PendingPush[]; count: number }>({
    url: '/plans/pending-pushes',
    method: 'GET',
  })
}

/** 确认收到推送（关闭弹窗后调用） */
export async function ackPendingPush(pushId: string): Promise<{ push_id: string; acknowledged: boolean }> {
  return request<{ push_id: string; acknowledged: boolean }>({
    url: `/plans/pending-pushes/${pushId}/ack`,
    method: 'POST',
  })
}

/** 更新用户位置（供场景联动使用） */
export async function updateLocation(lat: number, lng: number): Promise<{ lat: number; lng: number }> {
  return request<{ lat: number; lng: number }>({
    url: '/plans/location',
    method: 'POST',
    data: { lat, lng },
  })
}

/** 获取用户最近位置 */
export async function getLocation(): Promise<{ lat: number; lng: number } | null> {
  return request<{ lat: number; lng: number } | null>({
    url: '/plans/location',
    method: 'GET',
  })
}

/** 暂停 N 天后自动恢复 */
export async function pausePlanWeek(
  planId: string,
  durationDays: number
): Promise<Plan & { resume_at: string; resume_hint: string }> {
  return request<Plan & { resume_at: string; resume_hint: string }>({
    url: `/plans/${planId}/pause-week`,
    method: 'POST',
    data: { duration_days: durationDays },
  })
}

/** 获取今日推送时间线 */
export async function getTodayTimeline(): Promise<{ timeline: TimelineItem[]; count: number }> {
  return request<{ timeline: TimelineItem[]; count: number }>({
    url: '/plans/today-timeline',
    method: 'GET',
  })
}

// ── 辅助方法 ────────────────────────────────────────────────

/** 将任务类型转为中文 */
export function planTypeLabel(type: PlanType): string {
  const map: Record<PlanType, string> = {
    interview: '面试练习',
    learning: '学习阅读',
    exercise: '运动健康',
    writing: '写作创作',
    wakeup: '起床提醒',
    meditation: '冥想放松',
    evening_review: '晚间总结',
    custom: '自定义',
  }
  return map[type] || '自定义'
}

/** 将任务类型转为 emoji */
export function planTypeEmoji(type: PlanType): string {
  const map: Record<PlanType, string> = {
    interview: '🎯',
    learning: '📚',
    exercise: '💪',
    writing: '✍️',
    wakeup: '🌅',
    meditation: '🧘',
    evening_review: '🌙',
    custom: '📌',
  }
  return map[type] || '📌'
}

/** 将难度转为中文 */
export function difficultyLabel(d: PlanDifficulty): string {
  const map: Record<PlanDifficulty, string> = {
    easy: '简单',
    normal: '中等',
    hard: '困难',
  }
  return map[d] || '中等'
}

/** 将状态转为中文 */
export function statusLabel(s: PlanStatus): string {
  const map: Record<PlanStatus, string> = {
    active: '运行中',
    paused: '已暂停',
    completed: '已完成',
  }
  return map[s] || '未知'
}