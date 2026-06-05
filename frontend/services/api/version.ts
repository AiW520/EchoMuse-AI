/**
 * 版本管理服务
 */
import { request } from './http'

export interface VersionInfo {
  version: 'core' | 'scene'
  version_name: string
  features: Record<string, boolean>
  description: string
}

export interface Recommendation {
  type: string
  title: string
  content: string
  scene_summary: string
  creative_blog_content?: string
  image_prompts?: string[]
  vibe_quote?: string
  priority?: number
}

export interface SmartRecommendations {
  recommendations: Recommendation[]
  timestamp: string
  version_info: VersionInfo
}

export interface LocationSchedule {
  name: string
  location_name: string
  longitude: number
  latitude: number
  radius: number
  active: boolean
  created_at: number
}

function withQuery(url: string, params: Record<string, string | number>): string {
  const query = Object.entries(params)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&')
  return `${url}?${query}`
}

export const versionApi = {
  /** 获取当前版本信息 */
  getVersionInfo(): Promise<VersionInfo> {
    return request<VersionInfo>({ url: '/v1/version/info', method: 'GET' })
  },

  /** 切换版本 */
  switchVersion(version: 'core' | 'scene'): Promise<{ version: string; message: string }> {
    return request({
      url: withQuery('/v1/version/switch', { version }),
      method: 'POST'
    })
  },

  /** 获取基于时间的推荐 */
  getTimeBasedRecommend(): Promise<Recommendation & { timestamp: string }> {
    return request({ url: '/v1/recommendations/time-based', method: 'GET' })
  },

  /** 获取基于天气的推荐 */
  getWeatherBasedRecommend(longitude: number, latitude: number): Promise<Recommendation & { image_prompts?: string[]; timestamp: string }> {
    return request({
      url: withQuery('/v1/recommendations/weather-based', { longitude, latitude }),
      method: 'GET'
    })
  },

  /** 获取位置发现推荐 */
  getLocationDiscovery(longitude: number, latitude: number): Promise<Recommendation & { vibe_quote?: string; timestamp: string }> {
    return request({
      url: withQuery('/v1/recommendations/location-discovery', { longitude, latitude }),
      method: 'GET'
    })
  },

  /** 获取智能推荐（综合时间、天气、位置） */
  getSmartRecommendations(longitude: number, latitude: number): Promise<SmartRecommendations> {
    return request({
      url: withQuery('/v1/recommendations/smart', { longitude, latitude }),
      method: 'GET'
    })
  },

  /** 添加位置日程 */
  addSchedule(name: string, locationName: string, longitude: number, latitude: number, radius: number): Promise<LocationSchedule> {
    return request({
      url: withQuery('/v1/schedules', { name, location_name: locationName, longitude, latitude, radius }),
      method: 'POST'
    })
  },

  /** 获取位置日程列表 */
  listSchedules(): Promise<LocationSchedule[]> {
    return request({ url: '/v1/schedules', method: 'GET' })
  },

  /** 删除位置日程 */
  deleteSchedule(name: string): Promise<{ message: string }> {
    return request({
      url: `/v1/schedules/${encodeURIComponent(name)}`,
      method: 'DELETE'
    })
  }
}
