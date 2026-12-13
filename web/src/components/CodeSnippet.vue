<script setup lang="ts">
/** 候选处源码查看：前后 6 行，语法着色 + 目标行底色 + 候选字面量高亮 */
import { onMounted, ref } from 'vue'
import { NSpin } from 'naive-ui'
import { api, errorText } from '../api/client'
import { highlightCode } from '../lib/codeHighlight'

const props = defineProps<{ file: string; line: number; literal: string }>()

interface SnippetLine { no: number; text: string; is_target: boolean }

const lines = ref<SnippetLine[]>([])
const error = ref('')
const loading = ref(true)

onMounted(async () => {
  try {
    const data = await api.get<{ lines: SnippetLine[] }>(
      `/api/current/embedded/snippet?file=${encodeURIComponent(props.file)}&line=${props.line}&ctx=6`)
    lines.value = data.lines
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
})

/** 目标行额外标出候选字面量，其余行只着色 */
function lineHtml(l: SnippetLine): string {
  return highlightCode(l.text, l.is_target ? props.literal : '')
}
</script>

<template>
  <div class="code-snippet">
    <n-spin v-if="loading" size="small" />
    <div v-else-if="error" class="rt-error">{{ error }}</div>
    <div v-else class="code-snippet__lines">
      <div
        v-for="l in lines" :key="l.no"
        class="code-snippet__line"
        :class="{ 'code-snippet__line--target': l.is_target }"
      >
        <span class="code-snippet__no">{{ l.no }}</span>
        <!-- highlightCode 的输出已转义，可直接当 HTML 插入 -->
        <span class="code-snippet__code" v-html="lineHtml(l)" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.code-snippet {
  margin: 6px 0 6px 24px;
  background: var(--rt-surface0);
  border: 1px solid var(--rt-border);
  border-radius: 6px;
  padding: 8px;
  font-family: var(--rt-font-mono);
  font-size: 12px;
  line-height: 1.6;
  overflow-x: auto;
}
.code-snippet__line {
  display: flex;
  padding: 0 4px;
}
.code-snippet__line--target { background: var(--rt-warningBg); }
.code-snippet__no {
  flex: none;
  min-width: 3ch;
  margin-right: 12px;
  text-align: right;
  color: var(--rt-text3);
  user-select: none;
}
/* 代码保留原始缩进与连续空格 */
.code-snippet__code { white-space: pre; }
/* v-html 插入的节点没有作用域属性，这两条选择器必须用 :deep */
.code-snippet__code :deep(.code-snippet__mark) {
  background: var(--rt-mark);
  color: var(--rt-markFg);
  border-radius: 2px;
}
.code-snippet__code :deep(.hljs-keyword) { color: var(--rt-syntaxKeyword); }
.code-snippet__code :deep(.hljs-string) { color: var(--rt-syntaxString); }
.code-snippet__code :deep(.hljs-number),
.code-snippet__code :deep(.hljs-literal) { color: var(--rt-syntaxNumber); }
.code-snippet__code :deep(.hljs-title),
.code-snippet__code :deep(.hljs-built_in),
.code-snippet__code :deep(.hljs-type) { color: var(--rt-syntaxFunc); }
.code-snippet__code :deep(.hljs-comment),
.code-snippet__code :deep(.hljs-meta) {
  color: var(--rt-text3);
  font-style: italic;
}
</style>
