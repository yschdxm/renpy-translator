<script setup lang="ts">
import { tr } from '../i18n'
/** 全局上传进度对话框：zip 上传是前端传输，服务端任务在上传完成后才
 *  建立。顶栏任务列表点开本对话框——进度 + 可中断；关闭不中断上传。 */
import { computed } from 'vue'
import { NAlert, NButton, NModal, NSpace, NTag, NText } from 'naive-ui'
import { useUploadsStore } from '../stores/uploads'
import ProgressLine from './ProgressLine.vue'

const uploadsStore = useUploadsStore()

const task = computed(() => uploadsStore.dialogTask)
const running = computed(() => task.value?.status === 'uploading')

function onCancel() {
  if (task.value) uploadsStore.cancel(task.value.id)
}

function onClose() {
  uploadsStore.closeDialog()
}
</script>

<template>
  <n-modal class="rt-modal-compact rt-detail-modal"
    :show="!!task"
    preset="card"
    :title="task?.label || '上传任务'"

    :mask-closable="false"
    @update:show="(v: boolean) => { if (!v) onClose() }"
  >
    <n-space v-if="task" vertical>
      <n-space align="center">
        <n-tag :type="running ? 'info' : task.status === 'cancelled' ? 'warning' : 'error'"
               size="small">
          {{ running ? tr('上传中') : task.status === 'cancelled' ? tr('已取消') : tr('失败') }}
        </n-tag>
        <span class="rt-fs13 rt-t2">
          {{ running ? tr('正在上传项目包——关闭对话框不会中断') : '' }}
          {{ running ? task.transfer : '' }}
        </span>
      </n-space>

      <progress-line :value="task.pct" :processing="running"
                     :status="running ? 'default' : task.status === 'cancelled' ? 'warning' : 'error'" />

      <n-alert v-if="!running && task.error" type="warning" :title="tr('上传未完成')">
        {{ task.error }}
      </n-alert>

      <n-text v-if="running" depth="3" style="font-size: 12px">
        {{ tr('中断后不会创建项目/任务，可回表单重新发起。') }}
      </n-text>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button v-if="running" type="error" quaternary @click="onCancel">
          {{ tr('取消上传') }}
        </n-button>
        <n-button @click="onClose">{{ running ? tr('关闭（后台继续）') : tr('关闭') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>
