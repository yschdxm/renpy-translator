<script setup lang="ts">
/** 任务进度对话框：进度条 + 阶段 + 滚动日志 + 结果/traceback + 取消/继续 */
import { computed, nextTick, ref, watch } from 'vue'
import { NAlert, NButton, NModal, NScrollbar, NSpace, NTag, useMessage } from 'naive-ui'
import { useJobsStore, type JobView } from '../stores/jobs'
import { toastError } from '../api/client'
import ErrorCard from './ErrorCard.vue'
import ProgressLine from './ProgressLine.vue'

const props = defineProps<{ job: JobView }>()
const jobsStore = useJobsStore()
const message = useMessage()

const TERMINAL = ['succeeded', 'failed', 'cancelled', 'interrupted']
const isTerminal = computed(() => TERMINAL.includes(props.job.status))
// 内嵌复核的问答区内容很长：对话框限高到视口内，内容区整体滚动，
// 底部操作按钮吸底（否则整张卡撑出窗口，标题和按钮都看不到）
const isReview = computed(() => props.job.question?.type === 'embedded_review')
const reviewContentStyle = {
  display: 'flex', flexDirection: 'column', minHeight: 0,
} as const

const statusType = computed(() => ({
  running: 'info', waiting_input: 'warning', succeeded: 'success',
  failed: 'error', cancelled: 'warning', interrupted: 'error',
}[props.job.status] ?? 'default') as 'info' | 'warning' | 'success' | 'error' | 'default')

const statusText = computed(() => ({
  running: '运行中', waiting_input: '等待确认', succeeded: '已完成',
  failed: '失败', cancelled: '已取消', interrupted: '被中断（服务重启）',
}[props.job.status] ?? props.job.status))

// 日志自动滚动到底
const logRef = ref<InstanceType<typeof NScrollbar>>()
watch(() => props.job.logs.length, async () => {
  await nextTick()
  logRef.value?.scrollTo({ top: 1e8 })
})

async function onCancel() {
  try {
    await jobsStore.cancel(props.job.id)
  } catch (e) {
    toastError(message, e)
  }
}

function onClose() {
  jobsStore.closeDialog(props.job.id)
  if (isTerminal.value) jobsStore.dismiss(props.job.id)
}

const emit = defineEmits<{ finished: [job: JobView] }>()
watch(isTerminal, (v) => { if (v) emit('finished', props.job) })
</script>

<template>
  <n-modal
    :show="job.dialogOpen"
    preset="card"
    :title="job.label || '任务'"
    :class="{ 'job-dialog--review': isReview }"
    :content-scrollable="isReview"
    :content-style="isReview ? reviewContentStyle : undefined"
    :style="{
      width: isReview ? 'min(980px, 96vw)' : 'min(640px, 96vw)',
      height: isReview ? 'calc(100vh - 48px)' : undefined,
    }"
    :mask-closable="false"
    @update:show="onClose"
  >
    <div class="job-dialog__body">
      <n-space align="center">
        <n-tag :type="statusType" size="small">{{ statusText }}</n-tag>
        <span class="rt-fs13 rt-t2">{{ job.stage }}</span>
      </n-space>

      <progress-line
        :value="job.progress"
        :status="job.status === 'failed' ? 'error' : job.status === 'succeeded' ? 'success' : 'default'"
        :processing="job.status === 'running'"
      />

      <n-alert v-if="job.sseFailed" type="error" title="进度推送连接中断">
        实时进度已断开（任务本身可能仍在运行）。
        <n-button size="tiny" style="margin-left: 8px" @click="jobsStore.retry(job.id)">重连</n-button>
      </n-alert>

      <n-alert v-if="job.cancelling && !isTerminal" type="warning" title="正在取消">
        取消请求已收到，任务将在当前条目完成后停止
        当前批次可能仍需等待一段时间才会停止。
      </n-alert>

      <n-alert v-if="job.kind.startsWith('texts.translate')" type="info" title="停止与重试">
        成功译文会保存。取消会停止后续批次，也会跳过任务收尾的自动补跑；
        未译出的内容仍可在「失败条目」重试，或再次「全部翻译」继续。
        自动重试处理请求失败、漏译和校验错误，不能保证发现所有人名误译。
      </n-alert>

      <error-card v-if="job.error" :job="job" @handled="onClose" />

      <n-alert v-if="job.status === 'interrupted'" type="warning" title="服务重启导致任务中断">
        可重新发起同一操作——翻译类任务会自动跳过已完成部分继续。
      </n-alert>

      <n-scrollbar v-if="job.logs.length" ref="logRef"
                   :style="{ maxHeight: isReview ? '96px' : '220px', background: 'var(--rt-surface0)', borderRadius: '6px', padding: '8px' }">
        <div v-for="(line, i) in job.logs" :key="i" style="font-size: 12px; font-family: monospace; white-space: pre-wrap">{{ line }}</div>
      </n-scrollbar>

      <!-- 交互问题插槽（官中确认 / 内嵌复核等由具体页面渲染） -->
      <div v-if="$slots.question" class="job-dialog__question">
        <slot name="question" :question="job.question" />
      </div>
    </div>

    <template #footer>
      <n-space justify="end">
        <n-button
          v-if="!isTerminal && job.status !== 'waiting_input'"
          type="error" quaternary :disabled="job.cancelling" @click="onCancel"
        >
          {{ job.cancelling ? '取消中…' : '取消任务' }}
        </n-button>
        <n-button v-if="isTerminal" @click="onClose">关闭</n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<style scoped>
.job-dialog__body {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-3);
  min-width: 0;
}
/* 内嵌复核：内容区是唯一滚动区，问答区占满剩余高度 */
.job-dialog--review .job-dialog__body,
.job-dialog--review .job-dialog__question {
  flex: 1;
  min-height: 0;
}
</style>
