<script setup lang="ts">
import { computed } from 'vue'
import { uiLocale } from '../i18n'
import type { FontTargetInfo } from '../composables/useFontFace'
import FontSamplePreview from './FontSamplePreview.vue'

const props = withDefaults(defineProps<{
  /** 字体文件的地址 */
  src?: string | null
  /** 后端标记该字体能否预览；false 时仍可使用引擎图 */
  available?: boolean
  /** 预览文字大小（px） */
  size?: number
  /** 引擎渲染预览图的地址：浏览器解析不了该字体时改用它 */
  fallbackSrc?: string | null
  /** 项目固定目标语言 */
  target?: FontTargetInfo | null
  /** 仅项目字体配置页传入游戏原文语言 */
  sourceLocale?: string | null
}>(), { src: null, available: true, size: 20, fallbackSrc: null, target: null })

// 项目固定目标优先。每个语言独立检测覆盖率和方向，共用字体文件缓存。
const languages = computed(() => {
  const ui = { locale: uiLocale.value }
  const samples: FontTargetInfo[] = props.target?.locale ? [props.target] : []
  if (!props.src && !props.fallbackSrc) return [samples[0] ?? ui]
  for (const locale of [props.sourceLocale, ui.locale]) {
    if (locale && !samples.some(sample => sample.locale === locale)) samples.push({ locale })
  }
  return samples
})
</script>

<template>
  <div class="font-previews">
    <font-sample-preview v-for="language in languages" :key="language.locale"
                         :target="language" :src="src" :available="available"
                         :size="size" :fallback-src="fallbackSrc" />
  </div>
</template>
