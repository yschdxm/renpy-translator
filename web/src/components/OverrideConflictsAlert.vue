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
  <n-alert v-if="count > 0" type="warning" size="small" style="margin: 0 0 16px">
    <div style="margin-bottom: 6px">
      {{ tr('术语表/人名表有') }} {{ count }} {{ tr('条与已译条目同名且译名不同，导出以条目译文为准。') }}
      <n-button size="tiny" type="warning" secondary
        style="margin-left: 8px" @click="emit('review')">
        {{ tr('逐条修订') }}
      </n-button>
    </div>
    <div
      v-for="(s, i) in samples" :key="i"
      style="font-size: 12px; opacity: 0.85; margin-top: 4px"
    >
      · {{ s.label }}「{{ s.original }}{{ tr('」：条目「') }}{{ s.entry }}」，{{ s.label }}「{{ s.injected }}{{ tr('」未生效') }}
    </div>
    <div v-if="count > samples.length" style="font-size: 12px; opacity: 0.75; margin-top: 4px">
      {{ tr('…其余') }} {{ count - samples.length }} {{ tr('条同理，点「逐条修订」查看完整清单') }}
    </div>
  </n-alert>
</template>
