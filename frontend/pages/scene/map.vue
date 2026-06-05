<template>
  <view class="page">
    <!-- 地图 -->
    <map
      id="scene-map"
      class="map"
      :latitude="centerLat"
      :longitude="centerLng"
      :scale="mapScale"
      :markers="markers"
      :polyline="polylines"
      :show-location="true"
      :enable-3D="false"
      :enable-zoom="true"
      :enable-scroll="true"
      :enable-rotate="false"
      @markertap="onMarkerTap"
      @regionchange="onRegionChange"
    >
      <!-- 自定义标记点 -->
      <cover-view slot="callout">
        <cover-view class="callout-box">
          <cover-view class="callout-arrow" />
        </cover-view>
      </cover-view>
    </map>

    <!-- 顶部导航栏 -->
    <view class="nav-bar">
      <view class="nav-back em-touch" @tap="goBack">
        <text>‹</text>
      </view>
      <text class="nav-title">周边地图</text>
      <view class="nav-cat em-touch" @tap="showFilter = !showFilter">
        <text>筛选</text>
      </view>
    </view>

    <!-- 类别筛选 -->
    <view v-if="showFilter" class="filter-bar">
      <scroll-view scroll-x class="filter-scroll">
        <view
          v-for="cat in categories"
          :key="cat.key"
          class="filter-tag"
          :class="{ active: activeCat === cat.key }"
          @tap="switchCat(cat.key)"
        >
          <text>{{ cat.icon }} {{ cat.name }}</text>
        </view>
      </scroll-view>
    </view>

    <!-- 底部POI列表 -->
    <view class="bottom-sheet" :class="{ expanded: sheetExpanded }">
      <view class="sheet-handle" @tap="sheetExpanded = !sheetExpanded">
        <view class="sheet-handle__bar" />
      </view>
      <view class="sheet-header">
        <text class="sheet-title">
          {{ activeCat === 'all' ? '全部地点' : (catNames[activeCat] || '地点') }}
          <text class="sheet-count">{{ filteredPois.length }}个</text>
        </text>
        <view class="sheet-locate em-touch" @tap="locateMe">
          <text>📍 定位</text>
        </view>
      </view>
      <scroll-view scroll-y class="sheet-list">
        <!-- 加载中 -->
        <view v-if="loading" class="sheet-loading">
          <view class="sheet-loading__dot" />
          <text>正在搜索周边…</text>
        </view>
        <!-- 空状态 -->
        <view v-else-if="filteredPois.length === 0" class="sheet-empty">
          <text>附近暂无此类地点</text>
        </view>
        <!-- POI列表 -->
        <view
          v-for="poi in filteredPois"
          :key="poi.id"
          class="poi-row"
          :class="{ active: selectedPoi === poi.id }"
          @tap="focusPoi(poi)"
        >
          <view class="poi-row__icon">{{ catIcons[poi.category] || '📍' }}</view>
          <view class="poi-row__info">
            <text class="poi-row__name">{{ poi.name }}</text>
            <text class="poi-row__addr">{{ poi.address }}</text>
            <view class="poi-row__tags">
              <text class="poi-row__dist">{{ poi.distance }}m</text>
              <text v-if="poi.rating" class="poi-row__rating">⭐ {{ poi.rating }}</text>
            </view>
          </view>
          <view class="poi-row__nav em-touch" @tap.stop="navigateTo(poi)">
            <text>🧭</text>
          </view>
        </view>
      </scroll-view>
    </view>

    <!-- 选中POI详情小卡片 -->
    <view v-if="selectedPoiItem" class="poi-detail" @tap="goNavigate">
      <view class="poi-detail__glow" />
      <view class="poi-detail__content">
        <text class="poi-detail__name">{{ selectedPoiItem.name }}</text>
        <text class="poi-detail__addr">{{ selectedPoiItem.address }}</text>
        <view class="poi-detail__actions">
          <view class="poi-detail__btn em-touch" @tap.stop="goNavigate">
            <text>🧭 导航前往</text>
          </view>
          <view class="poi-detail__btn poi-detail__btn--close em-touch" @tap.stop="selectedPoi = ''">
            <text>✕</text>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { sceneApi } from '@/services/api/scene'
import type { ScenePoi } from '@/services/api/scene'

// ── 路由参数 ──
const centerLng = ref(121.4737)
const centerLat = ref(31.2304)
const mapScale = ref(14)

onLoad((options: any) => {
  if (options?.lng) centerLng.value = parseFloat(options.lng)
  if (options?.lat) centerLat.value = parseFloat(options.lat)
})

// ── 类别 ──
const categories = [
  { key: 'all', icon: '📍', name: '全部' },
  { key: 'food', icon: '🍜', name: '美食' },
  { key: 'coffee', icon: '☕', name: '咖啡' },
  { key: 'scenic', icon: '🏔', name: '景点' },
  { key: 'shopping', icon: '🛍', name: '购物' },
  { key: 'park', icon: '🌿', name: '公园' },
  { key: 'cinema', icon: '🎬', name: '影院' },
  { key: 'museum', icon: '🏛', name: '博物馆' },
  { key: 'hotel', icon: '🏨', name: '酒店' },
  { key: 'sports', icon: '⚽', name: '运动' },
]

const catIcons: Record<string, string> = {
  scenic: '🏔', food: '🍜', shopping: '🛍', coffee: '☕',
  park: '🌿', cinema: '🎬', hotel: '🏨', museum: '🏛',
  sports: '⚽', other: '📍'
}
const catNames: Record<string, string> = {
  scenic: '景点', food: '美食', shopping: '购物', coffee: '咖啡',
  park: '公园', cinema: '影院', hotel: '酒店', museum: '博物馆',
  sports: '运动', other: '其他'
}

const activeCat = ref('all')
const showFilter = ref(false)
const sheetExpanded = ref(false)
const loading = ref(true)
const allPois = ref<(ScenePoi & { category: string })[]>([])
const selectedPoi = ref('')
const polylines = ref<any[]>([])

// ── 标记点颜色映射 ──
const markerColors: Record<string, string> = {
  food: '#FF6B6B', coffee: '#C084FC', scenic: '#38BDF8',
  shopping: '#FB923C', park: '#34D399', cinema: '#F472B6',
  museum: '#A78BFA', hotel: '#818CF8', sports: '#FBBF24',
  other: '#94A3B8'
}

// ── 计算属性 ──
const markers = computed(() => {
  return filteredPois.value.map(p => ({
    id: p.id ? parseInt(p.id) || Math.random() * 10000 : Math.random() * 10000,
    latitude: p.latitude as any || 0,
    longitude: p.longitude as any || 0,
    title: p.name,
    iconPath: '',
    width: 1,
    height: 1,
    callout: {
      content: p.name,
      color: '#ffffff',
      fontSize: 12,
      borderRadius: 8,
      bgColor: markerColors[p.category] || '#5B6EF5',
      padding: 6,
      display: 'BYCLICK',
      textAlign: 'center',
    },
    label: {
      content: `${catIcons[p.category] || '📍'} ${p.name}`,
      color: '#ffffff',
      fontSize: 11,
      bgColor: 'transparent',
      anchorX: 0,
      anchorY: -30,
    },
    anchor: { x: 0.5, y: 1 },
  }))
})

const filteredPois = computed(() => {
  if (activeCat.value === 'all') return allPois.value
  return allPois.value.filter(p => p.category === activeCat.value)
})

const selectedPoiItem = computed(() => {
  if (!selectedPoi.value) return null
  return allPois.value.find(p => p.id === selectedPoi.value)
})

// ── 方法 ──
function switchCat(key: string) {
  activeCat.value = key
  showFilter.value = false
  sheetExpanded.value = true
  // 聚焦对应类别
  const catPois = filteredPois.value
  if (catPois.length > 0) {
    const mid = catPois[Math.floor(catPois.length / 2)]
    if (mid.latitude && mid.longitude) {
      centerLat.value = mid.latitude as any
      centerLng.value = mid.longitude as any
    }
  }
}

function focusPoi(poi: any) {
  selectedPoi.value = poi.id
  if (poi.latitude && poi.longitude) {
    centerLat.value = poi.latitude as any
    centerLng.value = poi.longitude as any
    mapScale.value = 16
  }
}

function onMarkerTap(e: any) {
  const id = e.detail?.markerId
  if (id) {
    selectedPoi.value = String(id)
    const poi = allPois.value.find(p => p.id === String(id))
    if (poi) {
      centerLat.value = poi.latitude as any || centerLat.value
      centerLng.value = poi.longitude as any || centerLng.value
    }
  }
}

function onRegionChange(e: any) {
  if (e.detail?.type === 'end') {
    // 地图停止拖动时
  }
}

function navigateTo(poi: any) {
  if (!poi.latitude || !poi.longitude) return
  uni.openLocation({
    latitude: poi.latitude as any,
    longitude: poi.longitude as any,
    name: poi.name,
    address: poi.address,
    scale: 16,
  })
}

function goNavigate() {
  if (selectedPoiItem.value) {
    navigateTo(selectedPoiItem.value)
  }
}

function locateMe() {
  // 回到用户位置
  // #ifdef H5
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition((pos) => {
      centerLat.value = pos.coords.latitude
      centerLng.value = pos.coords.longitude
      mapScale.value = 16
    })
  }
  // #endif
  // #ifdef APP-PLUS || MP-WEIXIN
  uni.getLocation({
    type: 'gcj02',
    success: (res) => {
      centerLat.value = res.latitude
      centerLng.value = res.longitude
      mapScale.value = 16
    }
  })
  // #endif
}

function goBack() {
  uni.navigateBack()
}

// ── 加载数据 ──
async function loadPois() {
  loading.value = true
  try {
    const data = await sceneApi.full(centerLng.value, centerLat.value)
    const categorized = data?.pois?.categorized || {}
    const pois: (ScenePoi & { category: string })[] = []
    for (const [cat, items] of Object.entries(categorized)) {
      for (const item of items as any[]) {
        pois.push({ ...item, category: cat })
      }
    }
    // 按距离排序
    pois.sort((a, b) => parseFloat(a.distance) - parseFloat(b.distance))
    allPois.value = pois
  } catch (e: any) {
    console.error('加载POI失败:', e.message)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadPois()
})
</script>

<style scoped>
.page {
  width: 100vw; height: 100vh;
  background: #0A0A14;
  position: relative;
  overflow: hidden;
}

/* ── 地图 ── */
.map {
  width: 100%; height: 100%;
}

/* ── 导航栏 ── */
.nav-bar {
  position: absolute; top: 0; left: 0; right: 0;
  padding: 44px 16px 12px;
  display: flex; align-items: center; justify-content: space-between;
  z-index: 10;
  background: linear-gradient(180deg, rgba(10,10,20,0.95) 0%, rgba(10,10,20,0.6) 70%, transparent 100%);
}
.nav-back {
  width: 36px; height: 36px; border-radius: 50%;
  background: rgba(255,255,255,0.1);
  backdrop-filter: blur(10px);
  display: flex; align-items: center; justify-content: center;
  font-size: 24px; color: #fff; font-weight: 300;
}
.nav-back:active { background: rgba(255,255,255,0.2); }
.nav-title {
  font-size: 17px; font-weight: 600; color: #fff;
}
.nav-cat {
  padding: 8px 14px; border-radius: 16px;
  background: rgba(255,255,255,0.1);
  backdrop-filter: blur(10px);
  font-size: 13px; color: #c8d6ff;
}
.nav-cat:active { background: rgba(255,255,255,0.2); }

/* ── 筛选栏 ── */
.filter-bar {
  position: absolute; top: 100px; left: 0; right: 0;
  padding: 0 16px; z-index: 10;
}
.filter-scroll {
  display: flex; gap: 8px; white-space: nowrap;
}
.filter-tag {
  display: inline-flex; align-items: center;
  padding: 8px 14px; border-radius: 16px;
  background: rgba(30, 30, 60, 0.85);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255,255,255,0.08);
  font-size: 12px; color: #9999cc;
  transition: all 0.2s;
}
.filter-tag.active {
  background: rgba(91, 110, 245, 0.25);
  border-color: rgba(91, 110, 245, 0.4);
  color: #fff;
}
.filter-tag:active { transform: scale(0.95); }

/* ── 底部列表 ── */
.bottom-sheet {
  position: absolute; bottom: 0; left: 0; right: 0;
  max-height: 40vh;
  background: linear-gradient(180deg, rgba(22, 22, 48, 0.95), rgba(14, 14, 30, 0.98));
  border-radius: 24px 24px 0 0;
  border: 1px solid rgba(255,255,255,0.08);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  transition: max-height 0.3s ease;
  z-index: 10;
  display: flex; flex-direction: column;
}
.bottom-sheet.expanded {
  max-height: 65vh;
}
.sheet-handle {
  display: flex; justify-content: center;
  padding: 10px 0 4px;
}
.sheet-handle__bar {
  width: 40px; height: 4px; border-radius: 2px;
  background: rgba(255,255,255,0.2);
}
.sheet-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 8px 20px 12px;
}
.sheet-title {
  font-size: 16px; font-weight: 600; color: #e0e4ff;
}
.sheet-count {
  font-size: 12px; color: #6666aa; margin-left: 8px; font-weight: 400;
}
.sheet-locate {
  padding: 6px 12px; border-radius: 14px;
  background: rgba(91, 110, 245, 0.15);
  font-size: 12px; color: #aabbff;
}
.sheet-locate:active { background: rgba(91, 110, 245, 0.3); }
.sheet-list {
  flex: 1; padding: 0 16px 16px;
  overflow-y: auto;
}
.sheet-loading {
  display: flex; align-items: center; justify-content: center;
  gap: 10px; padding: 40px 0; color: #7777aa; font-size: 14px;
}
.sheet-loading__dot {
  width: 8px; height: 8px; border-radius: 50%;
  background: #8B5CF6;
  animation: dot-bounce 1.2s ease-in-out infinite;
}
@keyframes dot-bounce {
  0%, 80%, 100% { transform: scale(0.5); opacity: 0.5; }
  40% { transform: scale(1); opacity: 1; }
}
.sheet-empty {
  text-align: center; padding: 40px 0; color: #6666aa; font-size: 14px;
}

.poi-row {
  display: flex; align-items: center; gap: 12px;
  padding: 14px 12px; margin-bottom: 8px;
  border-radius: 14px;
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.05);
  transition: all 0.2s;
}
.poi-row.active {
  background: rgba(91, 110, 245, 0.1);
  border-color: rgba(91, 110, 245, 0.3);
}
.poi-row:active { transform: scale(0.98); }
.poi-row__icon {
  font-size: 24px; width: 40px; height: 40px;
  border-radius: 12px;
  background: rgba(167, 139, 250, 0.1);
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.poi-row__info { flex: 1; min-width: 0; }
.poi-row__name {
  font-size: 15px; font-weight: 600; color: #e0e4ff;
  display: block; margin-bottom: 2px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.poi-row__addr {
  font-size: 12px; color: #7777aa;
  display: block; margin-bottom: 4px;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.poi-row__tags {
  display: flex; gap: 8px;
}
.poi-row__dist {
  font-size: 11px; color: #6666aa;
  padding: 2px 8px; border-radius: 8px;
  background: rgba(255,255,255,0.04);
}
.poi-row__rating {
  font-size: 11px; color: #fbbf24;
  padding: 2px 8px; border-radius: 8px;
  background: rgba(245, 158, 11, 0.1);
}
.poi-row__nav {
  width: 36px; height: 36px; border-radius: 50%;
  background: rgba(91, 110, 245, 0.15);
  display: flex; align-items: center; justify-content: center;
  font-size: 16px; flex-shrink: 0;
}
.poi-row__nav:active { background: rgba(91, 110, 245, 0.3); }

/* ── POI 详情卡片 ── */
.poi-detail {
  position: absolute; bottom: 100px; left: 16px; right: 16px;
  z-index: 20;
  border-radius: 20px;
  background: linear-gradient(145deg, rgba(26,26,46,0.95), rgba(22,33,62,0.95));
  border: 1px solid rgba(167, 139, 250, 0.2);
  backdrop-filter: blur(20px);
  overflow: hidden;
  animation: slide-up 0.3s ease-out;
}
@keyframes slide-up {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}
.poi-detail__glow {
  position: absolute; top: -40px; right: -40px;
  width: 120px; height: 120px;
  background: radial-gradient(circle, rgba(167,139,250,0.15), transparent 70%);
  border-radius: 50%;
}
.poi-detail__content {
  position: relative; z-index: 1; padding: 16px 20px;
}
.poi-detail__name {
  font-size: 18px; font-weight: 700; color: #fff;
  display: block; margin-bottom: 4px;
}
.poi-detail__addr {
  font-size: 13px; color: #8888cc;
  display: block; margin-bottom: 12px;
}
.poi-detail__actions {
  display: flex; gap: 10px;
}
.poi-detail__btn {
  flex: 1; text-align: center;
  padding: 10px 0; border-radius: 14px;
  font-size: 14px; font-weight: 600; color: #fff;
  background: linear-gradient(135deg, #5B6EF5, #8B5CF6);
}
.poi-detail__btn:active { transform: scale(0.96); }
.poi-detail__btn--close {
  flex: 0 0 44px;
  background: rgba(255,255,255,0.06);
  font-size: 16px;
}
</style>