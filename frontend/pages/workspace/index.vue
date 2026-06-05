<template>
  <view class="page">
    <AuroraBg />
    <view class="content">
      <NavBar title="AI 工作台" :back="true" />

      <scroll-view
        scroll-y
        class="body em-scroll"
        :enhanced="true"
        :show-scrollbar="false"
        :scroll-with-animation="true"
        @scrolltolower="onScrollToLower"
      >
        <!-- ===== 自动管线结果摘要 ===== -->
        <view v-if="store.pipelineIntents && store.pipelineIntents.length > 0" class="pipeline-summary em-fade-up">
          <GlassCard class="pipeline-summary__card">
            <view class="pipeline-summary__head">
              <text class="pipeline-summary__icon">✦</text>
              <view class="pipeline-summary__info">
                <text class="pipeline-summary__title">{{ store.pipelineTitle || 'EchoMuse 创作' }}</text>
                <text class="pipeline-summary__desc">{{ store.pipelineSummary }}</text>
              </view>
            </view>
            <view class="pipeline-summary__meta">
              <view v-for="intent in (store.pipelineIntents || []).map(i => intentLabels[i])" :key="intent" class="intent-tag">
                {{ intent }}
              </view>
              <text class="pipeline-summary__time">{{ (store.pipelineElapsed / 1000).toFixed(1) }}s</text>
            </view>
          </GlassCard>
        </view>

        <!-- ===== 输入区 ===== -->
        <GlassCard class="input-section">
          <textarea
            class="input-area"
            v-model="inputText"
            :placeholder="inputPlaceholder"
            placeholder-class="input-area__ph"
            :maxlength="5000"
            auto-height
            :disabled="!!store.transcriptText && store.inputMode === 'voice'"
          />
          <view class="input-meta">
            <view class="input-badge" v-if="store.inputMode === 'voice'">🎙 语音转写</view>
            <view class="input-badge" v-else>✍ 文字输入</view>
            <text class="input-count">{{ inputText.length }} 字</text>
          </view>
        </GlassCard>

        <!-- ===== 模式选择 ===== -->
        <view class="mode-bar">
          <view
            v-for="m in modes"
            :key="m.key"
            class="mode-chip"
            :class="{ active: activeMode === m.key }"
            @tap="activeMode = m.key"
          >
            <text class="mode-chip__icon">{{ m.icon }}</text>
            <text class="mode-chip__label">{{ m.label }}</text>
          </view>
        </view>

        <!-- ===== 灵感分析面板 ===== -->
        <view v-if="activeMode === 'analysis'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">AI 深度分析</text>
              <view class="panel__btn" @tap="doAnalyze">
                {{ store.isAnalyzing ? '分析中…' : (store.analysis ? '重新分析' : '开始分析') }}
              </view>
            </view>

            <view v-if="store.analysis" class="analysis-grid">
              <view v-for="item in analysisItems" :key="item.key" class="a-card">
                <view class="a-card__head">
                  <text class="a-card__icon">{{ item.icon }}</text>
                  <text class="a-card__label">{{ item.label }}</text>
                </view>
                <text class="a-card__val">{{ store.analysis[item.key] || '—' }}</text>
              </view>
            </view>

            <view v-else-if="!store.isAnalyzing" class="panel__empty">
              <text>输入你的想法，点击"开始分析"获取 AI 可行性评估</text>
            </view>
          </GlassCard>

          <view v-if="store.analysis" class="panel__actions">
            <view class="action-btn" @tap="saveProject">💾 保存为项目</view>
          </view>
        </view>

        <!-- ===== 内容生成面板 ===== -->
        <view v-if="activeMode === 'content'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">内容生成</text>
            </view>

            <view class="content-types">
              <view
                v-for="k in contentKinds"
                :key="k.key"
                class="ct-card"
                :class="{ generating: store.isGenerating && selectedKind === k.key }"
                @tap="doGenerate(k.key)"
              >
                <text class="ct-card__icon">{{ k.icon }}</text>
                <text class="ct-card__label">{{ k.label }}</text>
                <text class="ct-card__desc">{{ k.desc }}</text>
              </view>
            </view>
          </GlassCard>

          <!-- 生成结果列表 -->
          <view v-for="(c, i) in store.contents" :key="i" class="result-card">
            <GlassCard>
              <view class="result-card__head">
                <view class="result-card__badge">{{ kindLabel(c.kind) }}</view>
                <text class="result-card__title">{{ c.title }}</text>
                <view class="result-card__copy" @tap="doCopy(c.markdown)">复制</view>
              </view>
              <text class="result-card__body">{{ c.markdown }}</text>
            </GlassCard>
          </view>
        </view>

        <!-- ===== 图像生成面板 ===== -->
        <view v-if="activeMode === 'image'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">图像创作</text>
            </view>

            <!-- Prompt 输入 -->
            <textarea
              class="img-prompt"
              v-model="imagePrompt"
              placeholder="描述你想要的图像…&#10;例如：极简科技风品牌海报，蓝紫渐变，毛玻璃质感"
              placeholder-class="img-prompt__ph"
              :maxlength="1000"
              auto-height
            />

            <!-- 风格 & 尺寸 -->
            <view class="img-options">
              <view class="img-opt">
                <text class="img-opt__label">风格</text>
                <scroll-view scroll-x class="img-opt__row" show-scrollbar="false">
                  <view v-for="s in imageStyles" :key="s.key"
                    class="opt-chip" :class="{ active: imgStyle === s.key }"
                    @tap="imgStyle = s.key">{{ s.label }}</view>
                </scroll-view>
              </view>
              <view class="img-opt">
                <text class="img-opt__label">尺寸</text>
                <view class="img-opt__row">
                  <view v-for="r in ratios" :key="r"
                    class="opt-chip" :class="{ active: imgRatio === r }"
                    @tap="imgRatio = r">{{ r }}</view>
                </view>
              </view>
              <view class="img-opt">
                <text class="img-opt__label">数量</text>
                <view class="img-opt__row">
                  <view v-for="n in [1,2,4]" :key="n"
                    class="opt-chip" :class="{ active: imgCount === n }"
                    @tap="imgCount = n">{{ n }} 张</view>
                </view>
              </view>
            </view>

            <!-- 素材参考 -->
            <view class="img-ref">
              <text class="img-ref__label">参考素材（可选）</text>
              <view class="img-ref__row">
                <view class="img-ref__add" @tap="chooseRefImage">
                  <text class="img-ref__plus">＋</text>
                </view>
                <image v-for="(r, i) in refImages" :key="i"
                  :src="r" class="img-ref__thumb" mode="aspectFill"
                  @longpress="removeRef(i)" />
              </view>
            </view>

            <!-- 生成按钮 -->
            <view class="img-gen-btn" @tap="doImageGen">
              <text>{{ imageLoading ? '生成中…' : '生成图像' }}</text>
            </view>
          </GlassCard>

          <!-- 图像画廊 -->
          <view v-if="store.images.length" class="gallery">
            <view class="gallery__head">
              <text class="gallery__title">生成结果</text>
              <text class="gallery__count">{{ store.images.length }} 张</text>
            </view>
            <view class="gallery__grid">
              <view v-for="(img, i) in store.images" :key="i"
                class="gallery__item" @tap="previewImage(img.url)">
                <image :src="img.url" class="gallery__img" mode="aspectFill" />
                <view class="gallery__overlay">
                  <text class="gallery__prompt">{{ truncate(img.prompt, 60) }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <!-- ===== 视频生成面板 ===== -->
        <view v-if="activeMode === 'video'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">视频创作</text>
            </view>
            <textarea class="img-prompt" v-model="imagePrompt"
              placeholder="描述你想要的视频内容…" :maxlength="1000" auto-height />
            <view class="img-options">
              <view class="img-opt">
                <text class="img-opt__label">风格</text>
                <scroll-view scroll-x class="img-opt__row" show-scrollbar="false">
                  <view v-for="s in [{key:'cinematic',label:'电影感'},{key:'anime',label:'动漫'},{key:'realistic',label:'写实'},{key:'minimal',label:'极简'}]"
                    :key="s.key" class="opt-chip" :class="{active:videoStyle===s.key}" @tap="videoStyle=s.key">{{s.label}}</view>
                </scroll-view>
              </view>
              <view class="img-opt">
                <text class="img-opt__label">时长</text>
                <view class="img-opt__row">
                  <view v-for="d in [5,8,15]" :key="d" class="opt-chip" :class="{active:videoDuration===d}" @tap="videoDuration=d">{{d}}s</view>
                </view>
              </view>
            </view>
            <view class="img-gen-btn" @tap="doVideoGen"><text>{{ imageLoading ? '生成中…' : '生成视频方案' }}</text></view>
          </GlassCard>
          <view v-for="(v,i) in store.videos" :key="i" class="result-card">
            <GlassCard>
              <view class="result-card__head">
                <view class="result-card__badge">🎬 视频</view>
                <text class="result-card__title">{{ v.title || '视频方案' }}</text>
              </view>
              <text class="result-card__body">{{ v.prompt }}</text>
            </GlassCard>
          </view>
        </view>

        <!-- ===== PPT 生成面板 ===== -->
        <view v-if="activeMode === 'ppt'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">PPT 大纲生成</text>
            </view>
            <textarea class="img-prompt" v-model="imagePrompt"
              placeholder="输入演讲主题或内容…" :maxlength="1000" auto-height />
            <view class="img-options">
              <view class="img-opt">
                <text class="img-opt__label">页数</text>
                <view class="img-opt__row">
                  <view v-for="n in [4,6,8,10]" :key="n" class="opt-chip" :class="{active:pptPages===n}" @tap="pptPages=n">{{n}} 页</view>
                </view>
              </view>
            </view>
            <view class="img-gen-btn" @tap="doPPTGen"><text>{{ imageLoading ? '生成中…' : '生成 PPT 大纲' }}</text></view>
          </GlassCard>
          <view v-for="(p,i) in store.ppts" :key="i" class="result-card">
            <GlassCard>
              <view class="result-card__head">
                <view class="result-card__badge">📊 PPT</view>
                <text class="result-card__title">{{ p.title || 'PPT 大纲' }}</text>
                <text class="result-card__badge">{{ p.pages }} 页</text>
              </view>
              <text class="result-card__body">{{ p.prompt || '打开查看大纲' }}</text>
            </GlassCard>
          </view>
        </view>

        <!-- ===== 音频生成面板 ===== -->
        <view v-if="activeMode === 'audio'" class="panel">
          <GlassCard class="panel__card">
            <view class="panel__head">
              <text class="panel__title">音频创作</text>
            </view>
            <textarea class="img-prompt" v-model="imagePrompt"
              placeholder="描述你想要的音乐风格或意境…" :maxlength="1000" auto-height />
            <view class="img-options">
              <view class="img-opt">
                <text class="img-opt__label">风格</text>
                <scroll-view scroll-x class="img-opt__row" show-scrollbar="false">
                  <view v-for="s in [{key:'ambient',label:'氛围'},{key:'cinematic',label:'电影感'},{key:'electronic',label:'电子'},{key:'lofi',label:'LoFi'},{key:'classical',label:'古典'}]"
                    :key="s.key" class="opt-chip" :class="{active:audioStyle===s.key}" @tap="audioStyle=s.key">{{s.label}}</view>
                </scroll-view>
              </view>
              <view class="img-opt">
                <text class="img-opt__label">时长</text>
                <view class="img-opt__row">
                  <view v-for="d in [30,60,120]" :key="d" class="opt-chip" :class="{active:audioDuration===d}" @tap="audioDuration=d">{{d}}s</view>
                </view>
              </view>
            </view>
            <view class="img-gen-btn" @tap="doAudioGen"><text>{{ imageLoading ? '生成中…' : '生成音乐方案' }}</text></view>
          </GlassCard>
          <view v-for="(a,i) in store.audios" :key="i" class="result-card">
            <GlassCard>
              <view class="result-card__head">
                <view class="result-card__badge">🎵 音频</view>
                <text class="result-card__title">{{ a.title || '音乐方案' }}</text>
              </view>
              <text class="result-card__body">{{ a.prompt || a.title }}</text>
            </GlassCard>
          </view>
        </view>

        <view class="body__spacer" />
      </scroll-view>

      <!-- 底部操作栏 -->
      <view class="bottom-bar em-safe-bottom-fixed em-gpu">
        <view class="bottom-bar__btn" @tap="newSession">＋ 新会话</view>
        <view class="bottom-bar__btn bottom-bar__btn--primary" @tap="goRecord">🎙 语音输入</view>
      </view>
    </view>
    <NovaFab />
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import AuroraBg from '@/components/AuroraBg.vue'
import NavBar from '@/components/NavBar.vue'
import GlassCard from '@/components/GlassCard.vue'
import NovaFab from '@/components/NovaFab.vue'
import { useProjectStore } from '@/stores/project'
import { copyToClipboard } from '@/utils/format'
import type { ContentKind } from '@/types'

const store = useProjectStore()

const intentLabels: Record<string, string> = {
  blog: '博客创作', analysis: '可行性分析', image: '图像生成'
}

type WorkMode = 'analysis' | 'content' | 'image' | 'video' | 'ppt' | 'audio'

const activeMode = ref<WorkMode>('analysis')
const inputText = ref(store.transcriptText || '')
const imagePrompt = ref('')
const imgStyle = ref('cinematic')
const imgRatio = ref('1:1')
const imgCount = ref(1)
const refImages = ref<string[]>([])
const imageLoading = ref(false)
const selectedKind = ref<ContentKind>('tech_blog')

// 视频/PPT/音频参数
const videoDuration = ref(8)
const videoStyle = ref('cinematic')
const pptPages = ref(8)
const audioStyle = ref('ambient')
const audioDuration = ref(60)

const modes = [
  { key: 'analysis' as WorkMode, icon: '💡', label: '灵感分析' },
  { key: 'content' as WorkMode, icon: '📝', label: '内容创作' },
  { key: 'image' as WorkMode, icon: '🖼', label: '图像创作' },
  { key: 'video' as WorkMode, icon: '🎬', label: '视频创作' },
  { key: 'ppt' as WorkMode, icon: '📊', label: 'PPT 生成' },
  { key: 'audio' as WorkMode, icon: '🎵', label: '音频创作' },
]

const imageStyles = [
  { key: 'cinematic', label: '电影感' },
  { key: 'minimal', label: '极简' },
  { key: 'neon', label: '霓虹' },
  { key: 'watercolor', label: '水彩' },
  { key: 'poster', label: '海报' }
]

const ratios = ['1:1', '16:9', '9:16', '4:3']

const analysisItems = [
  { key: 'positioning', icon: '🎯', label: '项目定位' },
  { key: 'user_persona', icon: '👤', label: '用户画像' },
  { key: 'scenarios', icon: '🌍', label: '使用场景' },
  { key: 'market', icon: '📊', label: '市场分析' },
  { key: 'pain_points', icon: '💢', label: '用户痛点' },
  { key: 'business_model', icon: '💰', label: '商业模式' },
  { key: 'mvp', icon: '🚀', label: 'MVP 建议' },
  { key: 'tech_stack', icon: '⚙', label: '技术建议' },
  { key: 'risks', icon: '⚠', label: '风险分析' },
  { key: 'optimization', icon: '✨', label: '优化建议' }
]

const contentKinds = [
  { key: 'tech_blog' as ContentKind, icon: '📝', label: '技术博客', desc: '结构化深度文章' },
  { key: 'xiaohongshu' as ContentKind, icon: '📱', label: '小红书', desc: '爆款短文案' },
  { key: 'video_script' as ContentKind, icon: '🎬', label: '口播稿', desc: '视频脚本' },
  { key: 'podcast_script' as ContentKind, icon: '🎧', label: '播客稿', desc: '对谈结构' },
  { key: 'startup_plan' as ContentKind, icon: '💼', label: '创业方案', desc: '完整商业计划' }
]

const inputPlaceholder = computed(() => {
  if (store.inputMode === 'voice') return '语音转写内容'
  return '输入你的想法、灵感或需求…'
})

onMounted(() => {
  // 支持 URL ?tab=video 等查询参数
  const pages = getCurrentPages()
  const cur = pages[pages.length - 1] as any
  const tab = cur?.options?.tab || cur?.$page?.options?.tab
  if (tab && modes.some(m => m.key === tab)) {
    activeMode.value = tab as WorkMode
  } else if (store.transcriptText) {
    inputText.value = store.transcriptText
    smartRoute(store.transcriptText)
  }
})

watch(inputText, (v) => {
  if (store.inputMode === 'text' || !store.transcriptText) {
    store.setTextInput(v)
  }
})

function smartRoute(text: string) {
  const t = text.toLowerCase()
  if (/视频|短片|剪辑|动画|movie|video/.test(t)) {
    activeMode.value = 'video'
  } else if (/音乐|bgm|配乐|作曲|音频|music|audio|sound/.test(t)) {
    activeMode.value = 'audio'
  } else if (/ppt|幻灯片|演示文稿/.test(t)) {
    activeMode.value = 'ppt'
  } else if (/图|画|海报|封面|logo|设计|配图|插画|壁纸/.test(t)) {
    activeMode.value = 'image'
    imagePrompt.value = text
  } else if (/博客|文案|小红书|脚本|口播|文章|写/.test(t)) {
    activeMode.value = 'content'
  } else {
    activeMode.value = 'analysis'
  }
}

function ensureInput(): boolean {
  if (!inputText.value.trim()) {
    uni.showToast({ icon: 'none', title: '请先输入内容' })
    return false
  }
  if (!store.transcriptText) store.setTextInput(inputText.value)
  return true
}

async function doAnalyze() {
  if (!ensureInput()) return
  try {
    await store.runAnalysis()
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '分析失败' })
  }
}

async function doGenerate(kind: ContentKind) {
  if (!ensureInput()) return
  selectedKind.value = kind
  try { await store.runContent(kind) } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '生成失败' })
  }
}

async function doImageGen() {
  const prompt = imagePrompt.value.trim() || inputText.value.trim()
  if (!prompt) { uni.showToast({ icon: 'none', title: '请输入图像描述' }); return }
  if (!store.transcriptText) store.setTextInput(prompt)
  imageLoading.value = true
  try {
    await store.runImages(imgCount.value, imgStyle.value)
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '图像生成失败' })
  } finally { imageLoading.value = false }
}

function chooseRefImage() {
  uni.chooseImage({
    count: 3,
    success: (res) => {
      refImages.value = [...refImages.value, ...res.tempFilePaths].slice(0, 5)
    }
  })
}

function removeRef(i: number) {
  refImages.value.splice(i, 1)
}

function previewImage(url: string) {
  uni.previewImage({ urls: store.images.map((x) => x.url), current: url })
}

function truncate(s: string, n: number) {
  return s && s.length > n ? s.slice(0, n) + '…' : s
}

function kindLabel(k: string) {
  return contentKinds.find((x) => x.key === k)?.label || k
}

function doCopy(text: string) {
  copyToClipboard(text)
  uni.showToast({ icon: 'success', title: '已复制' })
}

async function doVideoGen() {
  const prompt = imagePrompt.value.trim() || inputText.value.trim()
  if (!prompt) { uni.showToast({ icon: 'none', title: '请输入视频描述' }); return }
  if (!store.transcriptText) store.setTextInput(prompt)
  imageLoading.value = true
  try { await store.runVideo({ duration: videoDuration.value, style: videoStyle.value, prompt }) }
  catch (e: any) { uni.showToast({ icon: 'none', title: e?.message || '生成失败' }) }
  finally { imageLoading.value = false }
}
async function doPPTGen() {
  const prompt = imagePrompt.value.trim() || inputText.value.trim()
  if (!prompt) { uni.showToast({ icon: 'none', title: '请输入主题' }); return }
  if (!store.transcriptText) store.setTextInput(prompt)
  imageLoading.value = true
  try { await store.runPPT({ pages: pptPages.value, prompt }) }
  catch (e: any) { uni.showToast({ icon: 'none', title: e?.message || '生成失败' }) }
  finally { imageLoading.value = false }
}
async function doAudioGen() {
  const prompt = imagePrompt.value.trim() || inputText.value.trim()
  if (!prompt) { uni.showToast({ icon: 'none', title: '请输入音乐描述' }); return }
  if (!store.transcriptText) store.setTextInput(prompt)
  imageLoading.value = true
  try { await store.runAudio({ duration: audioDuration.value, style: audioStyle.value, prompt }) }
  catch (e: any) { uni.showToast({ icon: 'none', title: e?.message || '生成失败' }) }
  finally { imageLoading.value = false }
}

async function saveProject() {
  const title = inputText.value.slice(0, 24) || '未命名项目'
  const summary = store.analysis?.positioning || inputText.value.slice(0, 80)
  try {
    await store.saveCurrentAsProject(title, summary, ['AI分析'])
    uni.showToast({ icon: 'success', title: '已保存' })
  } catch (e: any) {
    uni.showToast({ icon: 'none', title: e?.message || '保存失败' })
  }
}

function newSession() { store.startNewSession(); inputText.value = ''; imagePrompt.value = '' }
function goRecord() { uni.navigateTo({ url: '/pages/record/index' }) }
function onScrollToLower() { /* 预留：加载更多历史 */ }
</script>

<style lang="scss" scoped>
.page { min-height: 100vh; position: relative; }
.content { position: relative; z-index: 1; display: flex; flex-direction: column; height: 100vh; }
.body { flex: 1; padding: 12rpx 28rpx 180rpx; height: calc(100vh - 80rpx); overflow-y: auto; box-sizing: border-box; }
.body__spacer { height: 140rpx; }

/* Input Section */
.input-section { padding: 24rpx; margin-bottom: 0; }
.input-area {
  width: 100%; min-height: 120rpx; max-height: 300rpx;
  font-size: 30rpx; line-height: 1.7; color: $em-fg-1;
  background: transparent; border: 0; padding: 0;
}
.input-area__ph { color: $em-fg-4; }
.input-meta { display: flex; align-items: center; justify-content: space-between; margin-top: 14rpx; padding-top: 14rpx; border-top: 1rpx solid $em-line; }
.input-badge { padding: 6rpx 16rpx; border-radius: $em-r-pill; background: $em-grad-soft; border: 1rpx solid $em-line-strong; font-size: 20rpx; color: $em-fg-2; }
.input-count { font-size: 20rpx; color: $em-fg-4; }

/* Mode Bar */
.mode-bar { display: flex; gap: 12rpx; padding: 20rpx 0; }
.mode-chip {
  flex: 1; display: flex; align-items: center; justify-content: center; gap: 8rpx;
  padding: 22rpx 0; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  transition: all 0.2s;
}
.mode-chip.active {
  background: $em-grad-primary; border-color: transparent;
  box-shadow: 0 6rpx 24rpx rgba(91,124,255,0.35);
}
.mode-chip__icon { font-size: 26rpx; }
.mode-chip__label { font-size: 24rpx; color: $em-fg-1; font-weight: 600; }

/* Panel */
.panel { display: flex; flex-direction: column; gap: 20rpx; }
.panel__card { padding: 28rpx; }
.panel__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 20rpx; }
.panel__title { font-size: 30rpx; font-weight: 700; color: $em-fg-1; }
.panel__btn { padding: 12rpx 28rpx; border-radius: $em-r-pill; background: $em-grad-primary; color: #fff; font-size: 24rpx; font-weight: 600; }
.panel__empty { padding: 48rpx 0; text-align: center; color: $em-fg-3; font-size: 26rpx; line-height: 1.6; }
.panel__actions { display: flex; gap: 12rpx; }
.action-btn { flex: 1; padding: 22rpx 0; text-align: center; border-radius: $em-r-md; background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong; font-size: 26rpx; color: $em-fg-1; }

/* Analysis Grid */
.analysis-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14rpx; }
.a-card { padding: 20rpx; border-radius: $em-r-md; background: rgba(255,255,255,0.03); border: 1rpx solid $em-line; }
.a-card__head { display: flex; align-items: center; gap: 10rpx; margin-bottom: 10rpx; }
.a-card__icon { font-size: 22rpx; }
.a-card__label { font-size: 22rpx; color: $em-fg-3; font-weight: 600; }
.a-card__val { font-size: 24rpx; color: $em-fg-1; line-height: 1.55; }

/* Content Types */
.content-types { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14rpx; }
.ct-card {
  padding: 24rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 1rpx solid $em-line;
  transition: all 0.2s; text-align: center;
}
.ct-card:active { border-color: rgba(167,139,250,0.5); background: rgba(167,139,250,0.06); }
.ct-card.generating { opacity: 0.5; }
.ct-card__icon { display: block; font-size: 36rpx; margin-bottom: 8rpx; }
.ct-card__label { display: block; font-size: 26rpx; color: $em-fg-1; font-weight: 700; }
.ct-card__desc { display: block; font-size: 20rpx; color: $em-fg-3; margin-top: 4rpx; }

/* Result Cards */
.result-card { margin-top: 0; }
.result-card :deep(.glass-card) { padding: 24rpx; }
.result-card__head { display: flex; align-items: center; gap: 12rpx; margin-bottom: 14rpx; }
.result-card__badge { padding: 6rpx 16rpx; border-radius: $em-r-pill; background: $em-grad-soft; border: 1rpx solid $em-line-strong; font-size: 20rpx; color: $em-fg-2; }
.result-card__title { flex: 1; font-size: 28rpx; font-weight: 700; color: $em-fg-1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.result-card__copy { padding: 8rpx 20rpx; border-radius: $em-r-pill; background: rgba(255,255,255,0.06); border: 1rpx solid $em-line-strong; font-size: 22rpx; color: $em-fg-2; flex-shrink: 0; }
.result-card__body { font-size: 26rpx; color: $em-fg-1; line-height: 1.8; white-space: pre-wrap; max-height: 480rpx; overflow-y: auto; }

/* Image Panel */
.img-prompt {
  width: 100%; min-height: 140rpx;
  font-size: 28rpx; line-height: 1.7; color: $em-fg-1;
  background: rgba(255,255,255,0.02); border: 1rpx solid $em-line;
  border-radius: $em-r-md; padding: 20rpx;
}
.img-prompt__ph { color: $em-fg-4; }

.img-options { margin-top: 20rpx; display: flex; flex-direction: column; gap: 16rpx; }
.img-opt { display: flex; align-items: center; gap: 14rpx; }
.img-opt__label { width: 64rpx; font-size: 22rpx; color: $em-fg-3; flex-shrink: 0; }
.img-opt__row { display: flex; gap: 10rpx; flex-wrap: wrap; }
.opt-chip {
  padding: 10rpx 20rpx; border-radius: $em-r-pill;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line;
  font-size: 22rpx; color: $em-fg-2; transition: all 0.18s;
}
.opt-chip.active { background: $em-grad-primary; border-color: transparent; color: #fff; }

/* Reference Images */
.img-ref { margin-top: 20rpx; }
.img-ref__label { display: block; font-size: 22rpx; color: $em-fg-3; margin-bottom: 12rpx; }
.img-ref__row { display: flex; gap: 12rpx; flex-wrap: wrap; }
.img-ref__add {
  width: 120rpx; height: 120rpx; border-radius: $em-r-md;
  background: rgba(255,255,255,0.03); border: 2rpx dashed $em-line-strong;
  display: flex; align-items: center; justify-content: center;
}
.img-ref__plus { font-size: 48rpx; color: $em-fg-3; }
.img-ref__thumb { width: 120rpx; height: 120rpx; border-radius: $em-r-md; border: 1rpx solid $em-line; }

/* Generate Button */
.img-gen-btn {
  margin-top: 24rpx; padding: 26rpx 0; text-align: center;
  border-radius: $em-r-md; background: $em-grad-primary; color: #fff;
  font-size: 28rpx; font-weight: 700;
  box-shadow: 0 8rpx 28rpx rgba(91,124,255,0.35);
}

/* Gallery */
.gallery { margin-top: 4rpx; }
.gallery__head { display: flex; align-items: center; justify-content: space-between; padding: 20rpx 8rpx; }
.gallery__title { font-size: 28rpx; font-weight: 700; color: $em-fg-1; }
.gallery__count { font-size: 22rpx; color: $em-fg-3; }
.gallery__grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16rpx; }
.gallery__item {
  position: relative; border-radius: $em-r-lg; overflow: hidden;
  border: 1rpx solid $em-line-strong; aspect-ratio: 1/1;
  box-shadow: $em-shadow-card;
}
.gallery__img { width: 100%; height: 100%; }
.gallery__overlay {
  position: absolute; inset: auto 0 0 0; padding: 20rpx 16rpx 16rpx;
  background: linear-gradient(to top, rgba(0,0,0,0.75), transparent);
}
.gallery__prompt { font-size: 20rpx; color: rgba(255,255,255,0.85); line-height: 1.4; }

/* Bottom Bar */
.bottom-bar {
  position: fixed; bottom: 0; left: 0; right: 0;
  display: flex; gap: 14rpx; padding: 18rpx 28rpx;
  background: linear-gradient(to top, rgba(10,10,20,0.97) 75%, transparent);
  z-index: 10;
}
.bottom-bar__btn {
  flex: 1; padding: 24rpx 0; text-align: center; border-radius: $em-r-md;
  background: rgba(255,255,255,0.04); border: 1rpx solid $em-line-strong;
  font-size: 26rpx; color: $em-fg-1; font-weight: 600;
}
.bottom-bar__btn--primary {
  background: $em-grad-primary; border-color: transparent; color: #fff;
  box-shadow: 0 6rpx 20rpx rgba(91,124,255,0.3);
}

/* ===== Pipeline Summary ===== */
.pipeline-summary { margin-bottom: 20rpx; }
.pipeline-summary__card { padding: 24rpx; }
.pipeline-summary__head { display: flex; gap: 16rpx; align-items: center; margin-bottom: 16rpx; }
.pipeline-summary__icon { font-size: 36rpx; color: #5B7CFF; flex-shrink: 0; }
.pipeline-summary__info { flex: 1; }
.pipeline-summary__title { display: block; font-size: 30rpx; font-weight: 700; color: $em-fg-1; margin-bottom: 6rpx; }
.pipeline-summary__desc { font-size: 24rpx; color: $em-fg-2; line-height: 1.5; }
.pipeline-summary__meta { display: flex; gap: 12rpx; align-items: center; }
.intent-tag {
  padding: 6rpx 18rpx; border-radius: $em-r-pill;
  background: rgba(91, 124, 255, 0.12);
  border: 1rpx solid rgba(91, 124, 255, 0.25);
  font-size: 22rpx; color: #A5B8FF;
}
.pipeline-summary__time { font-size: 22rpx; color: $em-fg-4; margin-left: auto; }
</style>
