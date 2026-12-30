<script setup lang="ts">
import { ref } from 'vue'
import { NButton, NModal, NSpace, NText } from 'naive-ui'
import { tr } from '../i18n'
import { draftStatus, conflictResource, conflictCopy, discardConflict,
  readDraft, persistDrafts } from '../lib/workspaceDraft'

const show = ref(false)
const current = ref('')
function compare() {
  current.value = JSON.stringify(readDraft(conflictResource.value) ?? null, null, 2)
  show.value = true
}
async function retry() {
  try { await persistDrafts() } catch { /* Keep the failure visible. */ }
}
function discard() {
  discardConflict()
  location.reload()
}
</script>

<template>
  <span role="status" class="rt-fs12">
    <n-button v-if="draftStatus === 'conflict'" size="tiny" type="warning" quaternary @click="compare">
      {{ tr('草稿') }} · {{ tr('冲突') }} · {{ tr('差异对照') }}
    </n-button>
    <n-button v-else-if="draftStatus === 'failed'" size="tiny" type="error" quaternary @click="retry">
      {{ tr('草稿') }} · {{ tr('保存失败，') }}{{ tr('重试') }}
    </n-button>
    <n-text v-else-if="draftStatus !== 'idle'" depth="3">
      {{ tr('草稿') }} · {{ draftStatus === 'saved' ? tr('已保存') : tr('未保存') }}
    </n-text>
  </span>
  <n-modal v-model:show="show" :mask-closable="false" preset="card" :title="tr('差异对照')"
           style="width:min(96vw, 900px)">
    {{ tr('保存版本已变化，已保留原草稿，请先对照差异再保存。') }}
    <div class="copies">
      <label>{{ tr('未保存') }}<textarea readonly :value="current" /></label>
      <label>{{ tr('已保存') }}<textarea readonly :value="conflictCopy" /></label>
    </div>
    <template #footer>
      <n-space justify="end">
        <n-button @click="show = false">{{ tr('关闭') }}</n-button>
        <n-button type="warning" @click="discard">{{ tr('放弃草稿并重新加载') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<style scoped>
.copies { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr)); gap: var(--rt-space-3); margin-top: var(--rt-space-3); }
textarea { display: block; box-sizing: border-box; width: 100%; height: 44vh; padding: var(--rt-space-2); background: var(--rt-surface1); color: inherit; border: 1px solid var(--rt-border); }
</style>
