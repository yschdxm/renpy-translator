<script setup lang="ts">
import { tr } from '../../i18n'
/** 变量与固定标记高亮预览（只读，安全渲染无 v-html） */
import { computed } from 'vue'
import { NEmpty, NTag, NText } from 'naive-ui'
import type { PromptPlaceholder } from './promptUtils'
import { tokenizePromptHighlight } from './promptUtils'

const props = defineProps<{
  text: string
  placeholders: PromptPlaceholder[]
  required: string[]
  contractAnchors: string[]
}>()

const segments = computed(() =>
  tokenizePromptHighlight(props.text, props.placeholders, props.required, props.contractAnchors),
)

const requiredStatus = computed(() =>
  props.required.map(token => ({
    token,
    present: segments.value.some(seg => seg.type === 'required-token' && seg.text === token),
  })),
)
</script>

<template>
  <div class="prompt-hl">
    <div v-if="requiredStatus.length" class="prompt-hl__req">
      <n-text depth="3" class="rt-fs12">{{ tr('必填检查：') }}</n-text>
      <n-tag v-for="item in requiredStatus" :key="item.token" size="tiny"
             :type="item.present ? 'success' : 'error'">
        {{ item.present ? tr('已含') : tr('缺失') }} {{ item.token }}
      </n-tag>
    </div>

    <div class="prompt-hl__legend rt-fs12 rt-t3">
      <span class="hl-chip hl-token">{{ tr('[[变量]]') }}</span>
      <span class="hl-chip hl-opt-token">{{ tr('[[?可选段落]]') }}</span>
      <span class="hl-chip hl-required-token">{{ tr('必填变量') }}</span>
      <span class="hl-chip hl-anchor">{{ tr('固定标记') }}</span>
      <span class="hl-chip hl-comment">{{ tr('# 注释') }}</span>
      <span class="hl-chip hl-unknown-token">{{ tr('未声明') }}</span>
      <span class="hl-chip hl-error">{{ tr('语法错误') }}</span>
    </div>

    <pre v-if="text" class="prompt-hl__body rt-mono rt-fs12"><span
      v-for="(seg, idx) in segments" :key="idx"
      :class="seg.type === 'text' ? '' : `hl-seg hl-${seg.type}`"
      :title="seg.title">{{ seg.text }}</span></pre>
    <n-empty v-else size="small" :description="tr('当前草稿为空')" />
  </div>
</template>

<style scoped>
.prompt-hl { display: flex; flex-direction: column; gap: var(--rt-space-2); }
.prompt-hl__req { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.prompt-hl__legend { display: flex; flex-wrap: wrap; gap: 6px; }
.hl-chip { padding: 1px 6px; border-radius: var(--rt-radius-sm); }
.prompt-hl__body {
  margin: 0;
  padding: var(--rt-space-2) var(--rt-space-3);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface0);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 260px;
  overflow-y: auto;
  line-height: 1.55;
}
.hl-seg { border-radius: 3px; padding: 0 2px; }
.hl-token { background: var(--rt-primaryBg); color: var(--rt-primary); }
.hl-opt-token { background: var(--rt-infoBg); color: var(--rt-info); }
.hl-required-token { background: var(--rt-successBg); color: var(--rt-success); font-weight: 600; }
.hl-anchor { background: var(--rt-warningBg); color: var(--rt-warning); font-weight: 600; }
.hl-comment { color: var(--rt-text3); font-style: italic; }
.hl-unknown-token { background: var(--rt-warningBg); color: var(--rt-error); text-decoration: underline wavy; }
.hl-error { background: var(--rt-errorBg); color: var(--rt-error); font-weight: 600; }
</style>
