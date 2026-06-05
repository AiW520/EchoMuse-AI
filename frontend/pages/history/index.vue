<template>
  <view class="page">
    <AuroraBg />
    <view class="content em-safe-top em-safe-bottom">
      <NavBar title="历史项目" :back="true">
        <template #right>
          <view class="save" @tap="saveCurrent" v-if="store.transcriptText">保存</view>
        </template>
      </NavBar>

      <GlassCard class="search">
        <input
          class="search__input"
          v-model="kw"
          placeholder="搜索灵感、标签或项目"
          placeholder-class="search__ph"
          confirm-type="search"
        />
      </GlassCard>

      <view v-if="!detail" class="list">
        <view v-if="filtered.length === 0" class="empty">
          <GlassCard>
            <text>没有项目，先去录音保存第一个灵感吧。</text>
          </GlassCard>
        </view>

        <view
          v-for="p in filtered"
          :key="p.id"
          class="list__item"
          @tap="open(p.id)"
        >
          <GlassCard>
            <view class="list__head">
              <text class="list__title">{{ p.title }}</text>
              <text class="list__time">{{ ago(p.updated_at) }}</text>
            </view>
            <text class="list__summary">{{ p.summary }}</text>
            <view v-if="p.tags?.length" class="list__tags">
              <text v-for="t in p.tags" :key="t" class="tag">{{ t }}</text>
            </view>
            <view v-if="p.cover" class="list__cover">
              <image :src="p.cover" mode="aspectFill" class="list__img" />
            </view>
          </GlassCard>
        </view>
      </view>

      <view v-else class="detail">
        <view class="detail__back" @tap="detail = null">‹ 返回列表</view>

        <GlassCard class="detail__head">
          <text class="detail__title">{{ detail.title }}</text>
          <text class="detail__time">{{ formatDate(detail.created_at) }}</text>
          <text class="detail__summary">{{ detail.summary }}</text>
        </GlassCard>

        <GlassCard v-if="detail.transcript?.length" class="detail__block">
          <text class="detail__h">语音转写</text>
          <text class="detail__p">{{ detail.transcript.map(s => s.text).join(' ') }}</text>
        </GlassCard>

        <GlassCard v-if="detail.contents?.length" class="detail__block">
          <text class="detail__h">生成内容</text>
          <view v-for="c in detail.contents" :key="c.created_at" class="detail__c">
            <text class="detail__c-title">{{ c.title }} · {{ c.kind }}</text>
            <text class="detail__c-md">{{ c.markdown }}</text>
          </view>
        </GlassCard>

        <GlassCard v-if="detail.images?.length" class="detail__block">
          <text class="detail__h">视觉作品</text>
          <view class="detail__grid">
            <image
              v-for="img in detail.images"
              :key="img.id"
              :src="img.url"
              mode="aspectFill"
              class="detail__img"
              @tap="preview(img.url)"
            />
          </view>
        </GlassCard>

        <GlassCard v-if="detail.videos?.length" class="detail__block">
          <text class="detail__h">视频</text>
          <view v-for="v in detail.videos" :key="v.id" class="detail__media">
            <video :src="v.url" :controls="true" class="detail__video" />
            <text class="detail__media-meta">{{ v.aspect_ratio }} · {{ v.duration }}s</text>
          </view>
        </GlassCard>

        <GlassCard v-if="detail.ppts?.length" class="detail__block">
          <text class="detail__h">PPT</text>
          <view v-for="p in detail.ppts" :key="p.id" class="detail__pptline" @tap="openExt(p.url)">
            <text class="detail__pptline-title">{{ p.title || 'PPT' }}</text>
            <text class="detail__pptline-sub">{{ p.pages }} 页 · 点击在浏览器打开</text>
          </view>
        </GlassCard>

        <GlassCard v-if="detail.audios?.length" class="detail__block">
          <text class="detail__h">配乐</text>
          <view v-for="a in detail.audios" :key="a.id" class="detail__media">
            <view class="detail__audio-bar">
              <text class="detail__audio-title">{{ a.title || '配乐' }}</text>
              <text class="detail__audio-link" @tap="openExt(a.url)">在浏览器播放 ›</text>
            </view>
            <text class="detail__media-meta">{{ a.title }} · {{ a.duration }}s</text>
          </view>
        </GlassCard>

        <GlassCard class="detail__block">
          <text class="detail__h">AI 持续对话</text>
          <view class="chat">
            <view
              v-for="(m, i) in detail.conversation"
              :key="i"
              class="chat__bubble"
              :class="m.role"
            >
              <text>{{ m.content }}</text>
            </view>
            <view v-if="!detail.conversation?.length" class="chat__empty">
              <text>尚无对话，向 AI 提个问题继续创作。</text>
            </view>
          </view>
          <view class="chat__input">
            <input
              v-model="msg"
              placeholder="继续追问，让 AI 继续扩展..."
              placeholder-class="search__ph"
              confirm-type="send"
              @confirm="send"
            />
            <view class="chat__send" @tap="send">发送</view>
          </view>
        </GlassCard>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import { useProjectStore } from '@/stores/project'
import { ago, formatDate } from '@/utils/format'
import type { Project } from '@/types'

const store = useProjectStore()
const kw = ref('')
const detail = ref<Project | null>(null)
const msg = ref('')

const filtered = computed(() => {
  const k = kw.value.trim().toLowerCase()
  if (!k) return store.projects
  return store.projects.filter(
    (p) =>
      p.title.toLowerCase().includes(k) ||
      p.summary.toLowerCase().includes(k) ||
      p.tags?.some((t) => t.toLowerCase().includes(k))
  )
})

function open(id: string) {
  detail.value = store.projects.find((p) => p.id === id) || null
}

function preview(url: string) {
  if (!detail.value) return
  uni.previewImage({ urls: detail.value.images.map((i) => i.url), current: url })
}

function openExt(url: string) {
  // #ifdef H5
  if (typeof window !== 'undefined') window.open(url, '_blank')
  // #endif
  // #ifdef APP-PLUS
  ;(plus as any)?.runtime?.openURL(url)
  // #endif
  // #ifndef H5 || APP-PLUS
  uni.setClipboardData({ data: url })
  uni.showToast({ icon: 'success', title: '链接已复制' })
  // #endif
}

async function saveCurrent() {
  const title = (store.transcriptText || '').slice(0, 24) + '...'
  const summary = store.analysis?.positioning || (store.transcriptText.slice(0, 80) + '...')
  try {
    await store.saveCurrentAsProject(title || '未命名项目', summary, ['语音', 'AI'])
    uni.showToast({ icon: 'success', title: '已保存' })
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '保存失败' })
  }
}

async function send() {
  if (!detail.value || !msg.value.trim()) return
  const text = msg.value.trim()
  msg.value = ''
  store.conversation = detail.value.conversation
  try {
    await store.sendMessage(text)
    detail.value.conversation = [...store.conversation]
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '发送失败' })
  }
}

onMounted(() => {
  store.loadProjects()
  // 支持 URL ?id=xxx 直接打开
  const pages = getCurrentPages()
  const cur = pages[pages.length - 1] as any
  const q = cur?.options || cur?.$page?.options
  if (q?.id) {
    setTimeout(() => open(q.id), 200)
  }
})

onShow(() => {
  store.loadProjects()
})
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx 80rpx; }

.save {
  padding: 12rpx 22rpx; border-radius: $em-r-pill;
  background: $em-grad-primary; color: #fff;
  font-size: 22rpx; box-shadow: $em-shadow-glow-blue;
}

.search { padding: 18rpx 24rpx; margin-top: 16rpx; }
.search__input {
  width: 100%; height: 56rpx; font-size: 26rpx; color: $em-fg-1;
  background: transparent; border: 0;
}
.search__ph { color: $em-fg-3; }

.list { display: flex; flex-direction: column; gap: 20rpx; margin-top: 24rpx; }
.list__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12rpx; }
.list__title { font-size: 30rpx; font-weight: 700; color: $em-fg-1; }
.list__time { font-size: 22rpx; color: $em-fg-3; }
.list__summary { font-size: 26rpx; color: $em-fg-2; line-height: 1.55; }
.list__tags { display: flex; flex-wrap: wrap; gap: 12rpx; margin-top: 14rpx; }
.tag {
  font-size: 22rpx; padding: 6rpx 16rpx; border-radius: $em-r-pill;
  color: $em-fg-2; background: rgba(255,255,255,0.04);
  border: 1rpx solid $em-line-strong;
}
.list__cover { margin-top: 18rpx; border-radius: $em-r-md; overflow: hidden; }
.list__img { width: 100%; height: 280rpx; }

.empty :deep(.glass-card) { padding: 36rpx; text-align: center; color: $em-fg-3; }

.detail { margin-top: 24rpx; }
.detail__back {
  display: inline-block;
  padding: 10rpx 20rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-2; margin-bottom: 18rpx;
}
.detail__head { padding: 28rpx; }
.detail__title { display: block; font-size: 36rpx; font-weight: 800; color: $em-fg-1; }
.detail__time { display: block; font-size: 22rpx; color: $em-fg-3; margin-top: 6rpx; }
.detail__summary { display: block; font-size: 26rpx; color: $em-fg-2; margin-top: 16rpx; line-height: 1.6; }

.detail__block { padding: 28rpx; margin-top: 20rpx; }
.detail__h { display: block; font-size: 22rpx; color: $em-fg-3; letter-spacing: 1rpx; margin-bottom: 14rpx; }
.detail__p { font-size: 26rpx; color: $em-fg-1; line-height: 1.6; }

.detail__c { padding: 18rpx 0; border-bottom: 1rpx solid $em-line; }
.detail__c-title { display: block; font-size: 24rpx; color: $em-accent-purple; margin-bottom: 6rpx; }
.detail__c-md { font-size: 26rpx; color: $em-fg-2; line-height: 1.65; white-space: pre-wrap; }

.detail__grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12rpx; }
.detail__img { aspect-ratio: 1/1; width: 100%; border-radius: $em-r-md; }

.detail__media { padding: 12rpx 0; border-bottom: 1rpx solid $em-line; }
.detail__media:last-child { border-bottom: 0; }
.detail__media-meta { display: block; margin-top: 6rpx; font-size: 22rpx; color: $em-fg-3; }
.detail__video { width: 100%; height: 380rpx; border-radius: $em-r-md; background: #000; }
.detail__audio-bar { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; }
.detail__audio-title { font-size: 28rpx; color: $em-fg-1; font-weight: 600; }
.detail__audio-link { font-size: 24rpx; color: $em-fg-2; }

.detail__pptline {
  padding: 16rpx 0; border-bottom: 1rpx solid $em-line;
  display: flex; flex-direction: column; gap: 6rpx;
}
.detail__pptline:last-child { border-bottom: 0; }
.detail__pptline-title { font-size: 28rpx; color: $em-fg-1; font-weight: 600; }
.detail__pptline-sub   { font-size: 22rpx; color: $em-fg-3; }

.chat { display: flex; flex-direction: column; gap: 12rpx; }
.chat__bubble {
  padding: 16rpx 22rpx; border-radius: $em-r-md;
  font-size: 26rpx; line-height: 1.55; max-width: 86%;
}
.chat__bubble.user {
  align-self: flex-end; color: #fff;
  background: $em-grad-primary;
}
.chat__bubble.assistant {
  align-self: flex-start; color: $em-fg-1;
  background: rgba(255,255,255,0.05); border: 1rpx solid $em-line-strong;
}
.chat__empty { font-size: 24rpx; color: $em-fg-3; text-align: center; padding: 18rpx; }
.chat__input {
  margin-top: 16rpx;
  display: flex; align-items: center; gap: 12rpx;
  padding: 12rpx 16rpx;
  border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
}
.chat__input input { flex: 1; height: 56rpx; font-size: 26rpx; color: $em-fg-1; background: transparent; border: 0; }
.chat__send {
  padding: 12rpx 24rpx; border-radius: $em-r-pill;
  background: $em-grad-primary; color: #fff; font-size: 24rpx;
}
</style>
