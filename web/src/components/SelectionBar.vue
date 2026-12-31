<script setup lang="ts">
import { NButton, NCheckbox } from 'naive-ui'
import { tr } from '../i18n'

defineProps<{
  page: { checked: boolean; partial: boolean; empty: boolean }
  count: number
  disabled: boolean
  total?: number
  flatUnit?: string
}>()
defineEmits<{ toggle: [value: boolean]; filtered: []; clear: [] }>()
</script>

<template>
  <div class="selection-bar">
    <n-checkbox :checked="page.checked" :indeterminate="page.partial" :disabled="disabled || page.empty"
      @update:checked="v => $emit('toggle', v)">
      {{ flatUnit ? tr('全选当前列表') : page.checked ? tr('取消本页选择') : tr('本页全选') }}
    </n-checkbox>
    <n-button v-if="!flatUnit" size="small" text type="primary" :disabled="disabled || !total" @click="$emit('filtered')">
      {{ tr('全选筛选结果') }}
    </n-button>
    <div v-if="count" class="selection-summary">
      <span class="rt-t2" role="status">{{ flatUnit
      ? [tr('已选'), count, flatUnit].join(' ')
      : tr('已选 {count} 条（跨页）').replace('{count}', String(count)) }}</span>
      <n-button size="small" text :disabled="disabled" @click="$emit('clear')">{{ tr('清空选择') }}</n-button>
    </div>
    <slot />
  </div>
</template>

<style scoped>
.selection-summary, .selection-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--rt-space-2) var(--rt-space-3);
  font-size: var(--rt-fs-sm);
}
.selection-bar { padding-block: var(--rt-space-1); }
</style>
