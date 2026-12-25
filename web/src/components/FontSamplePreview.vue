<script setup lang="ts">
import { tr } from '../i18n'
/** 字体预览：把固定示例文字用指定字体渲染出来。
 *
 * 进入视口才加载字体（IntersectionObserver），列表里几十行不会同时请求。
 * 状态：未到视口 / 加载中 / 可预览 / 没有可预览的文件 / 浏览器无法预览该格式 /
 * 加载失败 / 不含中文字形（中文画成方框，不显示其他字体的替代字形——浏览器会自动回退到
 * 系统字体，游戏里没有回退，中文会显示为方框）/ 引擎渲染（浏览器解析不了的字体，
 * 改用后端用 FreeType 画出的预览图）。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CJK_PROBE, checkGlyphCoverage, fontSampleFor, hasGlyphs, loadFontFace,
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

const imageUrl = computed(() => {
  if (!props.fallbackSrc) return ''
  const [path, query] = props.fallbackSrc.split('?')
  const params = new URLSearchParams(query)
  params.set('text', targetSpec.value.text)
  return path + '?' + params.toString()
})
let request = 0

/** 字体文件与预览图都可能在切换语言或项目后才到达。 */
function showRendered(id: number) {
  const img = new Image()
  img.onload = () => { if (id === request) status.value = 'rendered' }
  img.onerror = () => { if (id === request) status.value = 'failed' }
  img.src = imageUrl.value
}

function start() {
  const id = ++request
  if (!props.src || !props.available) {
    if (imageUrl.value) {
      status.value = 'loading'
      showRendered(id)
    } else {
      status.value = props.src ? 'unsupported' : 'empty'
    }
    return
  }
  const url = props.src
  status.value = 'loading'
  loadFontFace(url).then((loaded) => {
    // 加载期间换了字体：旧字体的结果作废
    if (id !== request) return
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
    if (id !== request) return
    if (props.fallbackSrc) showRendered(id)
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

watch(() => [props.src, props.available, imageUrl.value, props.target?.locale, props.target?.rtl], () => {
  if (visible) start()
})

onMounted(observe)
onBeforeUnmount(() => { ++request; observer?.disconnect() })
</script>

<template>
  <div ref="root" :lang="target?.locale" class="font-preview" :style="{ fontSize: `${size}px` }">
    <span v-if="status === 'ready' || status === 'unverified'" class="font-preview__sample"
          :dir="targetSpec.dir"
          :style="{ fontFamily: `'${family}'` }">{{ targetSpec.sample }}</span>
    <img v-else-if="status === 'rendered'" class="font-preview__image"
         :src="imageUrl" :alt="targetSpec.text"
         :title="targetSpec.label" />
    <span v-else-if="status === 'loading'" class="font-preview__hint">{{ tr('字体加载中') }}</span>
    <span v-else-if="status === 'idle'" class="font-preview__hint">{{ tr('滚动到此处后加载预览') }}</span>
    <span v-else-if="status === 'empty'" class="font-preview__hint">{{ tr('没有可预览的字体文件') }}</span>
    <span v-else-if="status === 'unsupported'" class="font-preview__hint">
      {{ tr('浏览器无法预览该字体格式') }}
    </span>
    <span v-else-if="status === 'no-cjk'" class="font-preview__sample"
          :style="{ fontFamily: `'${family}'` }">
      <!-- 字体缺少目标文字字形：按游戏里的实际效果画成方框，不显示其他字体的替代字形 -->
      <span v-for="(ch, i) in probeChars" :key="i" class="font-preview__tofu"
            :class="{ 'font-preview__tofu--space': ch === ' ' }" />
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
  max-width: 100%;
  object-fit: contain;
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
