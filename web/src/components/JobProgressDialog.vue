<script setup lang="ts">
import { tr } from '../i18n'
import { jobTitle } from '../i18n/jobTitle'
import { jobStage } from '../i18n/jobStage'
/** 任务进度对话框：进度条 + 阶段 + 滚动日志 + 结果/traceback + 取消/继续 */
import { computed, ref, watch } from 'vue'
import { NAlert, NButton, NModal, NSpace, NSpin, NTag, useMessage } from 'naive-ui'
import { canDrainJob, useJobsStore, type JobView } from '../stores/jobs'
import { toastError } from '../api/client'
import { formatJobSummary } from '../lib/jobMeta'
import ErrorCard from './ErrorCard.vue'
import LiveActivityLine from './LiveActivityLine.vue'
import ProgressLine from './ProgressLine.vue'

const props = defineProps<{ job: JobView }>()
const logLabels: Record<string, string> = {
  start: '开始', stage: '进度', batch: '批次', detail: '详情', status: '状态', partial: '警告',
}
const jobsStore = useJobsStore()
const message = useMessage()

const TERMINAL = ['succeeded', 'failed', 'cancelled', 'interrupted']
const isTerminal = computed(() => TERMINAL.includes(props.job.status))
const platformErrors = computed(() => {
  const { kind, status, result } = props.job
  const errors = result?.platform_errors
  if (kind !== 'export.game' || status !== 'failed' || !errors || typeof errors !== 'object') return []
  return Object.entries(errors).map(([id, message]) => ({
    platform: ({ pc: 'PC', mac: 'macOS', android: 'Android' } as Record<string, string>)[id] ?? id,
    message: String(message),
  }))
})
// 内嵌复核的问答区内容很长：对话框限高到视口内，内容区整体滚动，
// 底部操作按钮吸底（否则整张卡撑出窗口，标题和按钮都看不到）
const isReview = computed(() => !isTerminal.value && props.job.question?.type === 'embedded_review')
const reviewContentStyle = {
  display: 'flex', flexDirection: 'column', minHeight: 0,
} as const

const statusType = computed(() => ({
  running: 'info', waiting_input: 'warning', succeeded: 'success',
  failed: 'error', cancelled: 'warning', interrupted: 'error',
}[props.job.status] ?? 'default') as 'info' | 'warning' | 'success' | 'error' | 'default')

const statusText = computed(() => tr({
  running: '运行中', waiting_input: '等待确认', succeeded: '已完成',
  failed: '失败', cancelled: '已取消', interrupted: '被中断（服务重启）',
}[props.job.status] ?? props.job.status))

// 首次打开（含后台已积累日志）直接定位末行。手动上翻时保留阅读位置。
const logRef = ref<HTMLElement>()
let followLog = true
function onLogScroll(event: Event) {
  const el = event.currentTarget as HTMLElement
  followLog = el.scrollHeight - el.clientHeight - el.scrollTop <= 1
}
watch([logRef, () => props.job.logs.length, isReview], ([el], [previous]) => {
  if (el !== previous) followLog = true
  if (el && followLog) el.scrollTo({ top: el.scrollHeight })
}, { flush: 'post' })

const canDrain = computed(() => canDrainJob(props.job.kind))
const draining = computed(() => canDrain.value && props.job.cancelling && !props.job.aborting)

async function onCancel(immediate = false) {
  try {
    if (immediate) await jobsStore.cancel(props.job.id, true)
    else await jobsStore.cancel(props.job.id)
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
  <n-modal class="rt-detail-modal"
    :show="job.dialogOpen"
    preset="card"
    :title="jobTitle(job)"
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
        <n-spin v-if="job.status === 'running'" size="small" />
        <n-tag :type="statusType" size="small">{{ statusText }}</n-tag>
        <span v-if="job.stage && (!isTerminal || (job.status === 'succeeded' && !job.stage.startsWith('正在')))"
              class="rt-fs13 rt-t2">{{ jobStage(job.stage) }}</span>
        <span v-if="isTerminal && formatJobSummary(job.result)" class="rt-fs12"
              :class="job.kind === 'export.game' ? 'rt-t2 rt-path-text' : 'rt-t3'">
          <template v-if="job.kind === 'export.game'">{{ tr('已导出：') }}</template>
          {{ formatJobSummary(job.result) }}
        </span>
      </n-space>

      <progress-line
        :value="job.status === 'succeeded' ? 1 : job.progress"
        :status="statusType === 'info' ? 'default' : statusType"
        :processing="job.status === 'running'"
      />
      <live-activity-line
        :activity="job.activity"
        :active="job.status === 'running' && !job.aborting"
      />

      <n-alert v-if="job.sseFailed" type="error" :title="tr('进度推送连接中断')">
        {{ tr('实时进度已断开（任务本身可能仍在运行）。') }}
        <n-button size="tiny" style="margin-left: 8px" @click="jobsStore.retry(job.id)">{{ tr('重连') }}</n-button>
      </n-alert>

      <n-alert v-if="draining && !isTerminal" type="warning" :title="tr('正在等待当前批次')">
        {{ tr('已停止后续批次和重试。当前请求返回后将保存有效结果，也可以立即中止。') }}
      </n-alert>
      <n-alert v-else-if="job.cancelling && !isTerminal" type="warning" :title="tr('正在取消')">
        {{ tr('取消请求已收到：正在主动中止当前模型请求并停止后续排队与重试，已校验并提交的结果会保留。 客户端断开不能保证服务端立即停止计费。') }}
      </n-alert>

      <n-alert v-if="canDrain && !job.cancelling && !isTerminal" type="info" :title="tr('停止与重试')">
        {{ tr('默认等待已发请求返回并保存，不再发起新批次和重试。立即中止会断开请求，服务商仍可能计费。') }}
      </n-alert>
      <n-alert v-if="job.status === 'cancelled' && job.kind.startsWith('texts.')" type="info">
        {{ tr('已保存的译文会保留。已暂存的条目可在「失败条目」中重试，尚未开始的文本请按原范围重新发起翻译。') }}
      </n-alert>

      <n-alert v-if="platformErrors.length" type="warning" size="small">
        <div v-for="row in platformErrors" :key="row.platform" class="rt-path-text">
          <strong>{{ row.platform }} · {{ tr('失败') }}</strong>　{{ row.message }}
        </div>
        <div class="rt-fs13">{{ tr('任务部分失败时，已保存的结果仍然有效。在任务中心重试原任务，只会补做原范围内未完成的内容。') }}</div>
      </n-alert>
      <error-card v-if="job.error" :job="job" @handled="onClose" />

      <n-alert v-if="job.status === 'interrupted'" type="warning" :title="tr('服务重启导致任务中断')">
        {{ tr('可重新发起同一操作——翻译类任务会自动跳过已完成部分继续。') }}
      </n-alert>

      <div v-if="job.logs.length" class="job-dialog__log-panel">
        <div ref="logRef" role="log" :aria-label="tr('进度')" tabindex="0"
             class="job-dialog__log rt-fs13 rt-t1" @scroll="onLogScroll">
          <template v-for="(line, i) in job.logs" :key="typeof line === 'string' ? i : 'log-' + line.seq">
            <div v-if="typeof line === 'string'" class="job-log__legacy" dir="auto">{{ line }}</div>
            <template v-else>
              <time class="rt-t2 rt-fs12" dir="ltr">{{ line.time }}</time>
              <span :class="line.category === 'partial' ? 'rt-warning' : 'rt-t2'">
                {{ tr(logLabels[line.category] ?? '详情') }}
              </span>
              <span dir="auto">{{ line.category === 'start' ? jobTitle({ kind: job.kind, label: line.text }) : jobStage(line.text) }}</span>
            </template>
          </template>
        </div>
      </div>

      <!-- 交互问题插槽（官中确认 / 内嵌复核等由具体页面渲染） -->
      <div v-if="$slots.question" class="job-dialog__question">
        <slot name="question" :question="isTerminal ? null : job.question" />
      </div>
    </div>

    <template #footer>
      <n-space justify="end">
        <template v-if="!isTerminal && job.status !== 'waiting_input'">
          <n-button v-if="canDrain" type="error" quaternary
                    :disabled="job.aborting || job.stopPending" @click="onCancel(true)">
            {{ tr('立即中止') }}
          </n-button>
          <n-button v-if="canDrain" :disabled="job.cancelling || job.stopPending" @click="onCancel()">
            {{ job.aborting ? tr('正在中止…') : draining ? tr('等待本批完成…') : tr('本批完成后停止') }}
          </n-button>
          <n-button v-else type="error" quaternary
                    :disabled="job.cancelling || job.stopPending" @click="onCancel()">
            {{ job.cancelling ? tr('取消中…') : tr('取消任务') }}
          </n-button>
        </template>
        <n-button v-if="isTerminal" @click="onClose">{{ tr('关闭') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<style scoped>
/* 内边距留在滚动区外，滚动到底时首尾各保留完整行。 */
.job-dialog__log-panel {
  background: var(--rt-surface0);
  border-radius: var(--rt-radius-sm);
  padding: var(--rt-space-2);
}
.job-dialog__log {
  overflow-y: auto;
  overscroll-behavior: contain;
  line-height: 1.6;
  max-height: min(10lh, 24vh);
  max-height: round(down, min(10lh, 24vh), 1lh);
  display: grid;
  grid-template-columns: max-content fit-content(25%) minmax(0, 1fr);
  column-gap: var(--rt-space-2);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.job-dialog__log time {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.job-dialog--review .job-dialog__log { max-height: 4lh; }
.job-log__legacy { grid-column: 1 / -1; }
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
