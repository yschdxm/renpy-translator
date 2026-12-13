<script setup lang="ts">
/** 字体预览：把固定示例文字用指定字体渲染出来。
 *
 * 进入视口才加载字体（IntersectionObserver），列表里几十行不会同时请求。
 * 状态：未到视口 / 加载中 / 可预览 / 没有可预览的文件 / 浏览器无法预览该格式 / 加载失败。
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { PREVIEW_SAMPLE, loadFontFace } from '../composables/useFontFace'

const props = withDefaults(defineProps<{
  /** 字体文件的地址；为空表示没有可预览的字体 */
  src?: string | null
  /** 后端标记该字体能否预览；false 时直接说明，不发请求 */
  available?: boolean
  /** 预览文字大小（px） */
  size?: number
}>(), { src: null, available: true, size: 20 })

type Status = 'idle' | 'loading' | 'ready' | 'empty' | 'unsupported' | 'failed'

const root = ref<HTMLElement | null>(null)
const status = ref<Status>('idle')
const family = ref('')
let visible = false
let observer: IntersectionObserver | null = null

function start() {
  if (!props.src) {
    status.value = 'empty'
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
    status.value = 'ready'
  }).catch(() => {
    if (url === props.src) status.value = 'failed'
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

watch(() => [props.src, props.available], () => {
  if (visible) start()
})

onMounted(observe)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="root" class="font-preview" :style="{ fontSize: `${size}px` }">
    <span v-if="status === 'ready'" class="font-preview__sample"
          :style="{ fontFamily: `'${family}'` }">{{ PREVIEW_SAMPLE }}</span>
    <span v-else-if="status === 'loading'" class="font-preview__hint">字体加载中</span>
    <span v-else-if="status === 'idle'" class="font-preview__hint">滚动到此处后加载预览</span>
    <span v-else-if="status === 'empty'" class="font-preview__hint">没有可预览的字体文件</span>
    <span v-else-if="status === 'unsupported'" class="font-preview__hint">
      浏览器无法预览该字体格式
    </span>
    <span v-else class="font-preview__hint">字体加载失败，无法预览</span>
  </div>
</template>

<style scoped>
.font-preview {
  min-height: 34px;
  display: flex;
  align-items: center;
  color: var(--rt-text1);
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.font-preview__hint {
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
}
</style>
