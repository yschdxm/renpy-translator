<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
/** 统一错误块：每条错误至少给三个出口——复制 / 打开对应页面 / 重新发起
 *  （可重发 kind 由 jobMeta 白名单决定，未知 kind 不瞎猜） */
import { computed, ref } from 'vue'
import { projectId, projectRoutes } from '../workspace'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NSpace, useMessage } from 'naive-ui'
import { api, copyWithFeedback, toastError, toastOk } from '../api/client'
import { useJobsStore, type JobView } from '../stores/jobs'
import { jobKindMeta, jobReissue, needsNewSelection } from '../lib/jobMeta'

const props = defineProps<{ job: JobView }>()
const emit = defineEmits<{ handled: [] }>()

const jobsStore = useJobsStore()
const router = useRouter()
const message = useMessage()

/** job.error 可能携带完整堆栈（任务记录与 SSE 合并形态）：按
 *  Traceback 头拆分——默认只展示用户可读的错误信息，堆栈折叠进
 *  「技术详情」，可展开与复制（文案审计 A5） */
const errParts = computed(() => {
  const raw = props.job.error || ''
  const idx = raw.indexOf('Traceback (most recent call last):')
  const summary = idx < 0 ? raw : raw.slice(0, idx).trimEnd()
  const prefix = '任务收尾失败:'
  const msg = summary.startsWith(prefix)
    ? tr(prefix) + summary.slice(prefix.length)
    : tr(summary || '任务失败')
  return { msg, detail: idx < 0 ? '' : raw.slice(idx) }
})
const title = computed(() => props.job.status !== 'interrupted' ? tr('任务失败')
  : uiLocale.value === 'zh-Hans' ? '任务失败（服务重启中断）' : tr('服务重启导致任务中断'))
const showDetail = ref(false)

const meta = () => jobKindMeta(props.job.kind || '')
const reissue = () => jobReissue(props.job.kind || '', api.post, props.job)

async function onReissue() {
  const fn = reissue()
  if (!fn) return
  try {
    const data = await jobsStore.prepare(fn) as { job_id: string | null; message?: string }
    if (!data?.job_id) {
      message.info(data?.message || tr('没有需要处理的内容'))
    } else {
      jobsStore.track(data.job_id, undefined, true)
      toastOk(message, tr('已重新发起任务'))
      emit('handled')
    }
  } catch (e) {
    toastError(message, e)
  }
}

function gotoPage() {
  const route = meta().route
  if (!route) return
  jobsStore.closeDialog(props.job.id)
  emit('handled')
  const { project, project_id } = props.job
  if (!projectId && window.rtWorkspace && project && project_id && projectRoutes.has(route)) {
    void window.rtWorkspace.open(project, route, project_id).catch(e => toastError(message, e))
  } else void router.push(route)
}
</script>

<template>
  <n-alert type="error" :title="title">
    <pre style="white-space: pre-wrap; font-size: 12px; max-height: 200px; overflow: auto; margin: 0">{{ errParts.msg }}</pre>
    <div v-if="errParts.detail" style="margin-top: 6px">
      <n-button size="tiny" quaternary @click="showDetail = !showDetail">
        {{ showDetail ? tr('隐藏技术详情') : tr('技术详情') }}
      </n-button>
      <pre v-if="showDetail"
           style="white-space: pre-wrap; font-size: 12px; max-height: 240px; overflow: auto; margin: 6px 0 0">{{ errParts.detail }}</pre>
    </div>
    <n-space size="small" style="margin-top: 8px">
      <n-button size="tiny" @click="copyWithFeedback(message, errParts.msg)">
        {{ tr('复制错误信息') }}
      </n-button>
      <n-button v-if="showDetail && errParts.detail" size="tiny"
                @click="copyWithFeedback(message, errParts.detail)">
        {{ tr('复制技术详情') }}
      </n-button>
      <n-button size="tiny" tag="a" href="/api/logs/report" download="diagnostics.zip">{{ tr('导出脱敏诊断包') }}</n-button>
      <n-button v-if="!job.history_only && meta().route" size="tiny" @click="gotoPage">{{ tr('打开页面') }}</n-button>
      <n-button v-if="reissue()" size="tiny"
                @click="onReissue">{{ tr('重试未完成条目') }}</n-button>
      <span v-else-if="job.history_only">{{ tr('只读') }}</span>
      <span v-else-if="needsNewSelection(job.kind)">{{ tr('无法核实原范围，请打开页面重新选择。') }}</span>
    </n-space>
  </n-alert>
</template>
