<script setup lang="ts">
import { NButton } from 'naive-ui'
import { tr } from '../i18n'
import type { useDraftBatch } from '../composables/useDraftBatch'
import PersistentConfirm from './PersistentConfirm.vue'
import SelectionBar from './SelectionBar.vue'

defineProps<{ batch: ReturnType<typeof useDraftBatch>['controls']['value'] }>()
</script>

<template>
  <selection-bar :page="batch.page" :total="batch.total" :count="batch.labels.length" :disabled="batch.disabled"
    @toggle="batch.togglePage" @filtered="batch.selectFiltered" @clear="batch.clear">
    <persistent-confirm v-if="!batch.disabled && batch.labels.length" :key="JSON.stringify(batch.labels)"
      :on-positive-click="batch.confirm">
      <template #trigger>
        <n-button size="small" type="primary" secondary>{{ tr('AI 重译') }} ({{ batch.labels.length }})</n-button>
      </template>
      {{ tr('仅生成草稿，可能产生费用') }} ({{ batch.labels.length }})
      <div class="modal-scroll rt-prewrap" style="max-width:min(380px,70vw)">{{ batch.labels.join(' · ') }}</div>
    </persistent-confirm>
    <n-button v-if="batch.progress" size="small" :disabled="batch.stopping" @click="batch.stop">
      {{ batch.stopping ? tr('正在等待当前批次') : tr('停止') }} {{ batch.progress }}
    </n-button>
  </selection-bar>
</template>
