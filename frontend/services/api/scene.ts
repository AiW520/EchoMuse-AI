import { request } from './http'

export interface SceneWeather {
  text: string
  temperature: string
  humidity: string
  wind: string
  raw?: any
}

export interface ScenePoiSummary {
  [category: string]: number
}

export interface ScenePoi {
  id: string
  name: string
  address: string
  distance: string
  type: string
  typecode: string
  rating: string
  cost: string
  photos: string[]
  longitude: number | null
  latitude: number | null
}

export interface ScenePoiResult {
  total: number
  summary: ScenePoiSummary
  pois: ScenePoi[]
  categorized: Record<string, ScenePoi[]>
}

export interface SceneLocation {
  formatted_address: string
  city: string
  district: string
  business_areas: string
}

export interface FullSceneData {
  location: SceneLocation
  weather: any
  pois: ScenePoiResult
  elapsed_ms: number
}

export interface QuickSceneCard {
  location: {
    formatted_address: string
    city: string
    district: string
    business_areas: string[]
  }
  weather: {
    text: string
    temperature: string
    emoji: string
  }
  vibe: string
  timestamp: number
}

export interface AISceneContent {
  scene_summary: string
  scene_vibe: string
  scene_emotion: string
  xiaohongshu: string
  vlog_script: string
  vibe_quote: string
  recommend_title: string
  blog_content: string
  travel_tip: string
  poster_title: string
  image_prompts: string[]
}

export interface AISceneResult {
  scene: {
    location: any
    weather: SceneWeather
    pois: ScenePoiResult
    current_time: string
  }
  ai_content: AISceneContent
  elapsed_ms: number
}

export interface DiscoverItem {
  title: string
  category: string
  poi_name: string
  reason: string
  distance: string
  latitude: number | null
  longitude: number | null
}

export interface DiscoverResult {
  discoveries: DiscoverItem[]
  voice_text: string
  message: string
  elapsed_ms: number
  total_pois: number
}

export interface InspireResult {
  spark: string
  result: AISceneContent
  scene: any
}

export const sceneApi = {
  /** 逆地理编码 */
  geocode(longitude: number, latitude: number): Promise<SceneLocation> {
    return request({ url: '/scene/geocode', method: 'POST', data: { longitude, latitude } })
  },

  /** 周边 POI 搜索 */
  pois(longitude: number, latitude: number, radius = 1500): Promise<ScenePoiResult> {
    return request({ url: '/scene/pois', method: 'POST', data: { longitude, latitude, radius } })
  },

  /** 获取天气 */
  weather(longitude: number, latitude: number): Promise<any> {
    return request({ url: '/scene/weather', method: 'POST', data: { longitude, latitude } })
  },

  /** 快速场景卡片 */
  quick(longitude: number, latitude: number): Promise<QuickSceneCard> {
    return request({ url: '/scene/quick', method: 'POST', data: { longitude, latitude }, timeout: 10000 })
  },

  /** 完整场景数据 */
  full(longitude: number, latitude: number): Promise<FullSceneData> {
    return request({ url: '/scene/full', method: 'POST', data: { longitude, latitude }, timeout: 30000 })
  },

  /** AI 场景创作 */
  create(longitude: number, latitude: number, text = '', radius = 1500): Promise<AISceneResult> {
    return request({
      url: '/scene/create',
      method: 'POST',
      data: { longitude, latitude, text, radius },
      timeout: 120000
    })
  },

  /** 周边发现 */
  discover(longitude: number, latitude: number, radius = 3000): Promise<DiscoverResult> {
    return request({
      url: '/scene/discover',
      method: 'POST',
      data: { longitude, latitude, radius },
      timeout: 30000
    })
  },

  /** AI 灵感 */
  inspire(longitude: number, latitude: number, radius = 1500): Promise<InspireResult> {
    return request({
      url: '/scene/inspire',
      method: 'POST',
      data: { longitude, latitude, radius },
      timeout: 120000
    })
  }
}