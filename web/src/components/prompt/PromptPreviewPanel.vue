<script setup lang="ts">
import { tr } from '../../i18n'
/** 合成单条测试与最终离线请求预览 */
import { computed } from 'vue'
import { NAlert, NButton, NEmpty, NSpin, NTag, NText } from 'naive-ui'
import type { PromptPreviewResult } from './promptUtils'

const props = defineProps<{
  result: PromptPreviewResult | null
  loading: boolean
  error: string
}>()

const emit = defineEmits<{ refresh: [] }>()

const toolsJson = computed(() => {
  if (!props.result?.tools?.length) return ''
  return JSON.stringify(props.result.tools, null, 2)
})
</script>

<template>
  <div class="prompt-preview">
    <div class="prompt-preview__bar">
      <n-button size="small" :loading="loading" @click="emit('refresh')">
        {{ tr('生成离线预览') }}
      </n-button>
      <template v-if="result">
        <n-tag size="small" type="info">{{ tr('输入估算') }} {{ result.input_tokens }} tok</n-tag>
        <n-tag size="small" type="success">{{ tr('连续前缀') }} {{ result.prefix_tokens }} tok</n-tag>
        <n-tag size="small" :bordered="false">{{ tr('分词器：') }}{{ result.tokenizer }}</n-tag>
      </template>
    </div>

    <n-alert v-if="error" type="error" :show-icon="true" class="rt-fs12">
      {{ error }}
    </n-alert>

    <n-spin :show="loading">
      <template v-if="result">
        <n-alert v-if="result.warnings.length" type="warning" :title="tr('预览警告')"
                 class="prompt-preview__gap">
          <div v-for="(w, i) in result.warnings" :key="i" class="rt-fs12">
            · {{ w.message }}
          </div>
        </n-alert>

        <div v-if="result.note" class="rt-fs12 rt-t3 prompt-preview__gap">
          {{ result.note }}
        </div>

        <div class="prompt-preview__section">
          <n-text depth="3" class="rt-fs12">{{ tr('消息列表（') }}{{ result.messages.length }}）</n-text>
          <div v-for="(msg, i) in result.messages" :key="i" class="prompt-preview__msg">
            <n-tag size="tiny" :type="msg.role === 'system' ? 'warning' : 'info'">
              {{ msg.role }}
            </n-tag>
            <pre class="prompt-preview__code rt-mono rt-fs12">{{ msg.content }}</pre>
          </div>
        </div>

        <div v-if="toolsJson" class="prompt-preview__section">
          <n-text depth="3" class="rt-fs12">{{ tr('工具定义（') }}{{ result.tools.length }}）</n-text>
          <pre class="prompt-preview__code rt-mono rt-fs12">{{ toolsJson }}</pre>
        </div>
      </template>
      <n-empty v-else-if="!loading && !error" size="small"
               :description="tr('点击「生成离线预览」查看合成单条请求（不调用真实模型）')" />
    </n-spin>
  </div>
</template>

<style scoped>
.prompt-preview { display: flex; flex-direction: column; gap: var(--rt-space-2); }
.prompt-preview__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--rt-space-2); }
.prompt-preview__gap { margin-bottom: var(--rt-space-2); }
.prompt-preview__section { display: flex; flex-direction: column; gap: 6px; margin-top: 4px; }
.prompt-preview__msg {
  padding: var(--rt-space-2);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface0);
}
.prompt-preview__code {
  margin: 6px 0 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 180px;
  overflow-y: auto;
}
</style>
