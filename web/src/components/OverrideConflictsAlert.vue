<script setup lang="ts">
import { tr } from '../i18n'
/** 同名冲突提示：术语表/人名表与已译条目同名且译名不同，导出以条目译文为准。
 *  只展示条目，逐条处理在「逐条修订」对话框里做。 */
import { NAlert, NButton } from 'naive-ui'

export interface OverrideConflict {
  kind: string
  label: string
  original: string
  entry: string
  injected: string
}

defineProps<{ count: number; samples: OverrideConflict[] }>()
const emit = defineEmits<{ review: [] }>()
</script>

<template>
  <n-alert v-if="count > 0" type="warning" size="small">
    <div>
      {{ tr('术语表/人名表有') }} {{ count }} {{ tr('条与已译条目同名且译名不同，导出以条目译文为准。') }}
      <n-button size="small" type="primary" text @click="emit('review')">
        {{ tr('逐条修订') }}
      </n-button>
    </div>
    <details v-if="samples.length" class="rt-fs13 rt-t2">
      <summary class="rt-primary">{{ tr('详情') }}</summary>
      <div v-for="(s, i) in samples" :key="i">
        · {{ tr(s.label || '') }}「{{ s.original }}{{ tr('」：条目「') }}{{ s.entry }}」，{{ tr(s.label || '') }}「{{ s.injected }}{{ tr('」未生效') }}
      </div>
      <div v-if="count > samples.length">
        {{ tr('…其余') }} {{ count - samples.length }} {{ tr('条同理，点「逐条修订」查看完整清单') }}
      </div>
    </details>
  </n-alert>
</template>

<style scoped>
summary { cursor: pointer; margin-block-start: var(--rt-space-2); }
</style>
