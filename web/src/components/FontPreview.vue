<script setup lang="ts">
import { tr } from '../i18n'
/** 字体预览：把固定示例文字用指定字体渲染出来。
 *
 * 进入视口才加载字体（IntersectionObserver），列表里几十行不会同时请求。
 * 状态：未到视口 / 加载中 / 可预览 / 没有可预览的文件 / 浏览器无法预览该格式 /
 * 加载失败 / 不含中文字形（中文画成方框，只预览拉丁部分——浏览器会自动回退到
 * 系统字体，游戏里没有回退，中文会显示为方框）/ 引擎渲染（浏览器解析不了的字体，
 * 改用后端用 FreeType 画出的预览图）。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CJK_PROBE, PREVIEW_LATIN, checkGlyphCoverage, fontSampleFor, hasGlyphs, loadFontFace,
  type FontTargetInfo,
} from '../composables/useFontFace'

const props = withDefaults(defineProps<{
  /** 字体文件的地址；为空表示没有可预览的字体 */
  src?: string | null
  /** 后端标记该字体能否预览；false 时直接说明，不发请求 */
  available?: boolean
  /** 预览文字大小（px） */
  size?: number
  /** 引擎渲染预览图的地址：浏览器解析不了该字体时改用它 */
  fallbackSrc?: string | null
  /** 项目固定目标语言；缺省按 zh-Hans 处理以兼容旧调用 */
  target?: FontTargetInfo | null
}>(), { src: null, available: true, size: 20, fallbackSrc: null, target: null })

type Status = 'idle' | 'loading' | 'ready' | 'rendered' | 'empty'
  | 'unsupported' | 'failed' | 'no-cjk' | 'unverified'

const root = ref<HTMLElement | null>(null)
const status = ref<Status>('idle')
const family = ref('')
const isLegacyZhHans = computed(() => !props.target?.locale || props.target.locale === 'zh-Hans')
const targetSpec = computed(() => fontSampleFor(props.target))
const probeChars = computed(() => Array.from(targetSpec.value.text))
let visible = false
let observer: IntersectionObserver | null = null

/** 浏览器解析不了字体时，改用后端用游戏引擎渲染的预览图 */
function showRendered(url: string) {
  const img = new Image()
  img.onload = () => { if (url === props.fallbackSrc) status.value = 'rendered' }
  img.onerror = () => { if (url === props.fallbackSrc) status.value = 'failed' }
  img.src = url
}

function start() {
  if (!props.src) {
    status.value = 'empty'
    return
  }
  // 浏览器无法预览的格式（如 .ttc）直接走引擎渲染
  if (!props.available && props.fallbackSrc) {
    status.value = 'loading'
    showRendered(props.fallbackSrc)
    return
  }
  if (!props.available) {
    status.value = 'unsupported'
    return
  }
  const url = props.src
  status.value = 'loading'
  loadFontFace(url).then((loaded) => {
    // 加载期间换了字体：旧字体的结果作废
    if (url !== props.src) return
    family.value = loaded
    if (isLegacyZhHans.value) {
      status.value = hasGlyphs(loaded, CJK_PROBE) ? 'ready' : 'no-cjk'
      return
    }
    const spec = targetSpec.value
    if (!spec.verifiable) {
      status.value = 'unverified'
      return
    }
    const coverage = checkGlyphCoverage(loaded, spec.probe)
    if (coverage === 'missing') status.value = 'no-cjk'
    else if (coverage === 'unknown') status.value = 'unverified'
    else status.value = 'ready'
  }).catch(() => {
    if (url !== props.src) return
    if (props.fallbackSrc) showRendered(props.fallbackSrc)
    else status.value = 'failed'
  })
}

function observe() {
  if (visible) {
    start()
    return
  }
  if (typeof IntersectionObserver === 'undefined') {
    visible = true
    start()
    return
  }
  observer = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return
    observer?.disconnect()
    observer = null
    visible = true
    start()
  })
  if (root.value) observer.observe(root.value)
}

watch(() => [props.src, props.available, props.fallbackSrc, props.target?.locale, props.target?.rtl], () => {
  if (visible) start()
})

onMounted(observe)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="root" class="font-preview" :style="{ fontSize: `${size}px` }">
    <span v-if="status === 'ready'" class="font-preview__sample"
          :dir="targetSpec.dir"
          :style="{ fontFamily: `'${family}'` }">{{ targetSpec.sample }}</span>
    <span v-else-if="status === 'unverified'" class="font-preview__sample"
          :dir="targetSpec.dir"
          :style="{ fontFamily: `'${family}'` }">{{ targetSpec.sample }}</span>
    <img v-else-if="status === 'rendered'" class="font-preview__image"
         :src="fallbackSrc || undefined" alt=""
         :title="tr('浏览器无法解析此字体，预览由游戏引擎渲染')" />
    <span v-else-if="status === 'loading'" class="font-preview__hint">{{ tr('字体加载中') }}</span>
    <span v-else-if="status === 'idle'" class="font-preview__hint">{{ tr('滚动到此处后加载预览') }}</span>
    <span v-else-if="status === 'empty'" class="font-preview__hint">{{ tr('没有可预览的字体文件') }}</span>
    <span v-else-if="status === 'unsupported'" class="font-preview__hint">
      {{ tr('浏览器无法预览该字体格式') }}
    </span>
    <span v-else-if="status === 'no-cjk'" class="font-preview__sample"
          :style="{ fontFamily: `'${family}'` }">
      <!-- 字体缺少目标文字字形：按游戏里的实际效果画成方框，只预览拉丁部分 -->
      <span v-for="(ch, i) in probeChars" :key="i" class="font-preview__tofu"
            :class="{ 'font-preview__tofu--space': ch === ' ' }" />
      {{ PREVIEW_LATIN }}
    </span>
    <span v-if="status === 'no-cjk'" class="font-preview__hint font-preview__hint--warn">
      <template v-if="isLegacyZhHans">{{ tr('该字体不含中文字形，中文会显示为方框') }}</template>
      <template v-else>{{ tr('该字体缺少') }}{{ targetSpec.label }}{{ tr('字形，') }}{{ targetSpec.label }}{{ tr('可能显示为方框，请勿视为可用') }}</template>
    </span>
    <span v-else-if="status === 'unverified'" class="font-preview__hint font-preview__hint--warn">
      {{ tr('当前环境无法确认') }}{{ targetSpec.label }}{{ tr('字形覆盖，请勿仅凭预览判定字体可用') }}
    </span>
    <span v-else-if="status === 'failed'" class="font-preview__hint">{{ tr('字体加载失败，无法预览') }}</span>
    <span v-if="targetSpec.rtl" class="font-preview__hint font-preview__hint--warn" data-testid="font-preview-rtl">
      {{ tr('右向文字（RTL）') }}
    </span>
    <span v-if="targetSpec.riskNote" class="font-preview__hint font-preview__hint--warn" data-testid="font-preview-risk">
      {{ targetSpec.riskNote }}
    </span>
  </div>
</template>

<style scoped>
.font-preview {
  min-height: 34px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  column-gap: var(--rt-space-2);
  color: var(--rt-text1);
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.font-preview__hint {
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
}
.font-preview__hint--warn { color: var(--rt-warning); }
/* 引擎渲染的预览图：透明底黑字，深色主题下反色 */
.font-preview__image {
  height: 1.5em;
  width: auto;
}
:root[data-theme='dark'] .font-preview__image { filter: invert(1); }
/* 缺字方框：与游戏里 .notdef 的空心矩形一致 */
.font-preview__tofu {
  display: inline-block;
  width: 0.78em;
  height: 0.92em;
  margin-right: 0.14em;
  border: 1px solid currentColor;
  border-radius: 2px;
  opacity: 0.7;
  vertical-align: -0.1em;
}
.font-preview__tofu--space {
  width: 0.3em;
  border: none;
}
</style>
