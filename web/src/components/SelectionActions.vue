<script setup lang="ts">
import { computed } from 'vue'
import { NButton } from 'naive-ui'
import { tr } from '../i18n'

const props = defineProps<{ count: number; people?: boolean; disabled?: boolean }>()
defineEmits<{ clear: [] }>()
const pattern = computed(() => props.people ? tr('已选 {count} 人（跨页）') : tr('已选 {count} 条（跨页）'))
const label = computed(() => props.count ? pattern.value.replace('{count}', String(props.count)) : '')
</script>

<template>
  <!-- 两组共用同一个网格位置，保留最大高度。隐藏组不参与键盘或读屏操作。 -->
  <div class="toolbar-actions-stack">
    <span class="selection-announcement" role="status" aria-live="polite">{{ label }}</span>
    <div class="toolbar-actions-group" :class="{ 'toolbar-actions-group--inactive': !count }"
         :aria-hidden="!count || undefined" :inert="!count || undefined">
      <div class="batch-primary">
        <span class="selection-count rt-primary rt-fs12" aria-hidden="true"
              :data-reserve="pattern.replace('{count}', '8888')">
          <strong v-if="count">{{ label }}</strong>
        </span>
        <slot name="primary" />
      </div>
      <slot name="selected" />
      <n-button size="small" quaternary :disabled="disabled" @click="$emit('clear')">{{ tr('取消选择（Esc）') }}</n-button>
    </div>
    <div class="toolbar-actions-group" :class="{ 'toolbar-actions-group--inactive': !!count }"
         :aria-hidden="!!count || undefined" :inert="!!count || undefined">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.batch-primary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--rt-space-2);
  min-inline-size: 0;
  max-inline-size: 100%;
}
</style>
