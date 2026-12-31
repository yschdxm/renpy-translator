<script setup lang="ts">
import { onDeactivated, onBeforeUnmount, ref } from 'vue'
import { NButton, NEmpty, NInput, NModal, NSpace, NText, useMessage } from 'naive-ui'
import { api, toastError, type OperationReceipt } from '../api/client'
import { useJobsStore } from '../stores/jobs'
import { tr } from '../i18n'
import { transferCount } from '../lib/progress'

const show = ref(false)
const input = ref('')
const loading = ref(false)
const rows = ref<OperationReceipt[]>([])
const jobs = useJobsStore()
const message = useMessage()
let sequence = 0

function close() {
  sequence++
  show.value = false
  loading.value = false
  rows.value = []
  input.value = ''
}
onDeactivated(close)
onBeforeUnmount(close)

async function query(id = '', cancel = false) {
  if (loading.value) return
  const current = ++sequence
  show.value = loading.value = true
  try {
    if (!id) {
      const data = await api.recentOperations(true)
      if (current === sequence) rows.value = data.operations
    } else {
      const result = await (cancel ? api.cancelOperation(id) : api.operation(id))
      if (current !== sequence) return
      const index = rows.value.findIndex(row => row.operation_id === id)
      if (index < 0) rows.value.unshift(result)
      else rows.value[index] = result
    }
  } catch (error) {
    if (current === sequence) toastError(message, error)
  } finally {
    if (current === sequence) loading.value = false
  }
}

function describe(row: OperationReceipt) {
  const kinds: Record<string, string> = {
    create: tr('新建项目'), update: tr('更新版本'), import: tr('导入项目'),
    backup: tr('备份'), font: tr('字体'), texts: tr('导入文本'),
  }
  const states: Record<string, string> = {
    ready: tr('等待上传'), receiving: tr('正在上传'), committing: tr('正在处理'),
    cancelled: tr('已取消'), cancelling: tr('正在取消'), rejected: tr('失败'),
    interrupted: tr('中断'), expired: tr('已过期'), succeeded: row.job_id ? tr('已登记任务') : tr('已完成'),
  }
  return [kinds[row.kind ?? ''], states[row.status] ?? tr('结果未知'),
    row.received == null ? '' : transferCount(row.received),
    row.created_at ? new Date(row.created_at * 1000).toLocaleString() : ''].filter(Boolean).join(' · ')
}
</script>

<template>
  <n-button size="small" @click="query()">{{ tr('上传记录') }}</n-button>
  <n-modal class="rt-modal-standard rt-detail-modal" :show="show" :mask-closable="false" preset="card" :title="tr('上传记录')"
           @update:show="close">
    <n-space vertical>
      <n-input v-model:value="input" :placeholder="tr('操作编号')" clearable
               @keyup.enter="query(input.trim())" />
      <n-space>
        <n-button size="small" :disabled="loading" @click="query(input.trim())">{{ tr('查询') }}</n-button>
        <n-button size="small" :loading="loading" @click="query()">{{ tr('刷新') }}</n-button>
      </n-space>
      <n-empty v-if="!loading && !rows.length" />
      <div class="records">
        <div v-for="row in rows" :key="row.operation_id" :data-operation="row.operation_id">
          <n-text>{{ describe(row) }}</n-text>
          <div><n-text depth="3" code>{{ row.operation_id }}</n-text></div>
          <n-space>
            <n-button size="small" :disabled="loading" data-test="query-operation"
                      @click="query(row.operation_id)">{{ tr('查询') }}</n-button>
            <n-button v-if="row.cancellable" size="small" type="warning" :disabled="loading"
                      data-test="cancel-operation" @click="query(row.operation_id, true)">
              {{ row.job_id ? tr('取消任务') : tr('取消上传') }}
            </n-button>
            <n-button v-if="row.job_id" size="small" @click="jobs.track(row.job_id); close()">{{ tr('查看任务') }}</n-button>
          </n-space>
        </div>
      </div>
    </n-space>
  </n-modal>
</template>

<style scoped>
.records { max-height: 55vh; overflow: auto; overflow-wrap: anywhere; }
.records > div { margin-bottom: 16px; }
</style>
