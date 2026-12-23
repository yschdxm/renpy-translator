<script setup lang="ts">
import { tr } from '../../i18n'
/** 历史版本列表：仅恢复到草稿，由用户明确点击保存才生效 */
import { NAlert, NButton, NEmpty, NSpin, NTag, NText } from 'naive-ui'
import type { PromptHistoryItem, PromptScope } from './promptUtils'

defineProps<{
  scope: PromptScope
  items: PromptHistoryItem[]
  loading: boolean
  error: string
  readonly: boolean
}>()

const emit = defineEmits<{
  refresh: []
  restore: [item: PromptHistoryItem]
}>()

function formatExcerpt(text: string): string {
  const clean = text.replace(/\s+/g, ' ').trim()
  return clean.length > 100 ? `${clean.slice(0, 100)}…` : clean
}
</script>

<template>
  <div class="prompt-history">
    <div class="prompt-history__bar">
      <n-button size="small" :loading="loading" @click="emit('refresh')">
        {{ tr('刷新历史（') }}{{ scope === 'project' ? tr('本项目') : tr('全局') }}）
      </n-button>
      <n-text depth="3" class="rt-fs12">
        {{ tr('恢复仅加载到草稿，点击「保存」后才会生效。') }}
      </n-text>
    </div>

    <n-alert v-if="error" type="error" :show-icon="true" class="rt-fs12">
      {{ error }}
    </n-alert>

    <n-spin :show="loading">
      <div v-if="items.length" class="prompt-history__list">
        <div v-for="(item, idx) in items" :key="`${item.version}-${item.saved_at}-${idx}`"
             class="prompt-history__item">
          <div class="prompt-history__meta">
            <n-tag size="tiny" type="info">v{{ item.version }}</n-tag>
            <n-text depth="3" class="rt-fs12">{{ item.saved_at }}</n-text>
            <n-button size="tiny" :disabled="readonly" @click="emit('restore', item)">
              {{ tr('恢复到草稿') }}
            </n-button>
          </div>
          <div class="prompt-history__excerpt rt-mono rt-fs12 rt-t2">
            {{ formatExcerpt(item.text) }}
          </div>
        </div>
      </div>
      <n-empty v-else-if="!loading && !error" size="small" :description="tr('暂无历史记录')" />
    </n-spin>
  </div>
</template>

<style scoped>
.prompt-history { display: flex; flex-direction: column; gap: var(--rt-space-2); }
.prompt-history__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--rt-space-2); }
.prompt-history__list { display: flex; flex-direction: column; gap: 6px; max-height: 260px; overflow-y: auto; }
.prompt-history__item {
  padding: var(--rt-space-2);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface0);
}
.prompt-history__meta { display: flex; flex-wrap: wrap; align-items: center; gap: var(--rt-space-2); }
.prompt-history__excerpt { margin-top: 4px; overflow-wrap: anywhere; }
</style>
