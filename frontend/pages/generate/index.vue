<template>
  <view class="page">
    <AuroraBg />
    <scroll-view
      scroll-y
      class="content em-safe-top em-safe-bottom"
      :enhanced="true"
      :show-scrollbar="false"
    >
      <NavBar title="AI 内容生成" :back="true" />

      <GlassCard class="kinds em-fade-up">
        <text class="kinds__title">选择要生成的内容</text>
        <view class="kinds__row">
          <view
            v-for="k in kinds"
            :key="k.key"
            class="kinds__item"
            :class="{ active: current === k.key }"
            @tap="current = k.key"
          >
            <text class="kinds__icon">{{ k.icon }}</text>
            <text class="kinds__name">{{ k.name }}</text>
          </view>
        </view>
        <view class="kinds__cta">
          <GradientButton :disabled="store.isGenerating || !store.transcriptText" @tap="run">
            {{ store.isGenerating ? '生成中…' : '一键生成' }}
          </GradientButton>
        </view>
      </GlassCard>

      <view v-if="store.isGenerating" class="loading">
        <AILoader :size="140" text="创作" />
      </view>

      <view v-if="store.contents.length" class="results">
        <view v-for="c in store.contents" :key="c.created_at" class="results__item">
          <GlassCard>
            <view class="results__head">
              <view class="results__pill">{{ kindName(c.kind) }}</view>
              <view class="results__actions">
                <text class="results__btn" @tap="copy(c.markdown)">复制</text>
                <text class="results__btn" @tap="exportTxt(c)">导出</text>
              </view>
            </view>
            <text class="results__title">{{ c.title }}</text>
            <text class="results__md">{{ c.markdown }}</text>
          </GlassCard>
        </view>
      </view>

      <view class="actions">
        <GradientButton variant="ghost" @tap="goImage">下一步 · 生成图像</GradientButton>
      </view>

      <view class="spacer" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import GradientButton from '@/components/GradientButton.vue'
import AILoader from '@/components/AILoader.vue'
import { useProjectStore } from '@/stores/project'
import { copyToClipboard } from '@/utils/format'
import type { ContentKind, GeneratedContent } from '@/types'

const store = useProjectStore()

const kinds: { key: ContentKind; name: string; icon: string }[] = [
  { key: 'tech_blog',     name: '技术博客', icon: '✦' },
  { key: 'xiaohongshu',   name: '小红书',  icon: '📕' },
  { key: 'video_script',  name: '口播稿',  icon: '🎬' },
  { key: 'podcast_script',name: '播客稿',  icon: '🎧' },
  { key: 'startup_plan',  name: '创业方案',icon: '🚀' }
]
const current = ref<ContentKind>('tech_blog')

function kindName(k: ContentKind) {
  return kinds.find((x) => x.key === k)?.name || k
}

async function run() {
  if (!store.transcriptText) {
    uni.showToast({ icon: 'none', title: '请先完成语音转写' })
    return
  }
  try {
    await store.runContent(current.value)
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '生成失败' })
  }
}

async function copy(md: string) {
  await copyToClipboard(md)
  uni.showToast({ icon: 'success', title: '已复制' })
}

function exportTxt(c: GeneratedContent) {
  const filename = `${c.title || 'echomuse'}.md`
  // #ifdef H5
  const blob = new Blob([c.markdown], { type: 'text/markdown' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
  // #endif
  // #ifdef APP-PLUS
  const fs = (plus as any).io.convertLocalFileSystemURL('_doc/') + filename
  ;(plus as any).io.resolveLocalFileSystemURL('_doc/', (entry: any) => {
    entry.getFile(filename, { create: true }, (fileEntry: any) => {
      fileEntry.createWriter((writer: any) => {
        writer.write(c.markdown)
        uni.showToast({ icon: 'success', title: '已保存到本地' })
      })
    })
  })
  // #endif
  // #ifndef H5 || APP-PLUS
  copyToClipboard(c.markdown).then(() => uni.showToast({ icon: 'success', title: '已复制全文' }))
  // #endif
}

function goImage() {
  uni.navigateTo({ url: '/pages/image/index' })
}
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; padding: 0 32rpx; height: 100vh; box-sizing: border-box; }

.kinds { padding: 28rpx; margin-top: 16rpx; }
.kinds__title { display: block; font-size: 22rpx; color: $em-fg-3; margin-bottom: 18rpx; letter-spacing: 1rpx; }
.kinds__row { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14rpx; }
.kinds__item {
  display: flex; flex-direction: column; align-items: center; gap: 10rpx;
  padding: 20rpx 8rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  transition: all $em-dur-base $em-ease;
}
.kinds__item.active {
  background: $em-grad-soft;
  border-color: rgba(167,139,250,0.55);
  box-shadow: 0 0 24rpx rgba(167,139,250,0.35);
}
.kinds__icon { font-size: 30rpx; }
.kinds__name { font-size: 22rpx; color: $em-fg-1; }
.kinds__cta { margin-top: 24rpx;
  :deep(.grad-btn) { width: 100%; }
}

.loading { display: flex; justify-content: center; padding: 64rpx 0; }

.results { display: flex; flex-direction: column; gap: 20rpx; margin-top: 32rpx; }
.results__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14rpx; }
.results__pill {
  padding: 6rpx 18rpx; border-radius: $em-r-pill;
  background: $em-grad-soft; border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.results__actions { display: flex; gap: 16rpx; }
.results__btn {
  padding: 8rpx 20rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 22rpx; color: $em-fg-1;
}
.results__title { display: block; font-size: 30rpx; font-weight: 700; color: $em-fg-1; margin-bottom: 12rpx; }
.results__md    { font-size: 26rpx; color: $em-fg-2; line-height: 1.7; white-space: pre-wrap; }

.actions { margin-top: 48rpx; :deep(.grad-btn) { width: 100%; } }

.spacer { height: 100rpx; }
</style>