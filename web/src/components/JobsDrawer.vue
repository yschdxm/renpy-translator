<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import { jobNumber, jobTitle } from '../i18n/jobTitle'
import { jobStage } from '../i18n/jobStage'
/** 任务中心抽屉：等待确认 / 进行中 / 按天历史 + 行操作
 *  数据：活跃任务走现有 SSE（jobs store），历史 GET /api/jobs?limit=50
 *  （仅打开抽屉/终态/手动刷新时拉取，不轮询）。 */
import PageHeader from './PageHeader.vue'
import PageToolbar from './PageToolbar.vue'
import PageRefresh from './PageRefresh.vue'
import PageShell from './PageShell.vue'
import { usePageScroll } from '../composables/usePageScroll'
import { useWorkspaceVisible } from '../composables/useWorkspaceVisible'
import { computed, onActivated, onDeactivated, ref, watch } from 'vue'
import { projectId, projectRoutes } from '../workspace'
import { useRouter } from 'vue-router'
import {
  NButton, NDrawer, NDrawerContent, NEmpty, NIcon, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import {
  ArrowForwardOutline, WarningOutline,
} from '@vicons/ionicons5'
import { api, copyWithFeedback, toastError, toastOk } from '../api/client'
import LiveActivityLine from './LiveActivityLine.vue'
import ProgressLine from './ProgressLine.vue'
import { activeProgress } from '../lib/progress'
import { JOB_TERMINAL_STATUS, useJobsStore, type JobRecord, type JobView } from '../stores/jobs'
import { useUploadsStore } from '../stores/uploads'
import { formatJobSummary, jobKindMeta, jobReissue, needsNewSelection } from '../lib/jobMeta'

const props = defineProps<{ show: boolean; embedded?: boolean }>()
const emit = defineEmits<{ 'update:show': [boolean] }>()

const jobsStore = useJobsStore()
const uploadsStore = useUploadsStore()
const router = useRouter()
const message = useMessage()
const loading = computed(() => jobsStore.historyLoading)
const home = projectId ? window.rtWorkspace?.home : undefined

type Row = Partial<JobRecord> & { id: string; activity?: JobView['activity']; aborting?: boolean }

/** 活跃 + 历史合并去重，上传任务同列展示。 */
const rows = computed<Row[]>(() => {
  // 同秒任务保留服务端的登记倒序。已结束的记录不能被旧的运行中快照盖掉。
  const records = new Map<string, Row>(jobsStore.history.map(row => [row.id, row]))
  for (const live of jobsStore.jobs.values()) {
    const saved = records.get(live.id)
    if (saved?.history_only || (saved?.status && JOB_TERMINAL_STATUS.includes(saved.status)
      && saved.last_seq != null && saved.last_seq >= (live.last_seq ?? 0))) continue
    records.set(live.id, { ...saved, ...live, created_at: live.created_at ?? saved?.created_at })
  }
  const uploads: Row[] = uploadsStore.backgroundTasks.map((t) => ({
    id: 'up:' + t.id, kind: 'upload', label: `${t.label}${tr('（上传中）')}`,
    status: 'running', progress: t.pct, stage: [tr('上传中'), t.transfer].filter(Boolean).join(' '), payload: null,
    error: null,
  }))
  return [...uploads, ...records.values()]
})

const waiting = computed(() => rows.value.filter((r) => r.status === 'waiting_input'))
const running = computed(() => rows.value.filter((r) => r.status === 'running'))
const rest = computed(() => rows.value.filter(
  (r) => r.status !== 'waiting_input' && r.status !== 'running'))

/** 按天分组：today / yesterday / 更早 */
function dayKey(iso?: string): 'today' | 'yesterday' | 'earlier' {
  if (!iso) return 'earlier'
  const t = Date.parse(iso)
  if (!Number.isFinite(t)) return 'earlier'
  const now = new Date()
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  if (t >= startToday) return 'today'
  if (t >= startToday - 86400_000) return 'yesterday'
  return 'earlier'
}

const historyGroups = computed(() => {
  const groups: Record<string, Row[]> = { today: [], yesterday: [], earlier: [] }
  const sorted = [...rest.value].sort(
    (a, b) => (Date.parse(b.created_at || '') || 0) - (Date.parse(a.created_at || '') || 0))
  for (const r of sorted) groups[dayKey(r.created_at)].push(r)
  return groups
})

const statusTag = (s?: string) =>
  (({ succeeded: 'success', failed: 'error', interrupted: 'warning',
      cancelled: 'default', waiting_input: 'warning' } as Record<string, 'success' | 'error' | 'warning' | 'default'>)[s ?? ''] ?? 'default')
const statusLabels: Record<string, string> = {
  succeeded: '完成', failed: '失败', interrupted: '中断', cancelled: '已取消',
  running: '进行中', waiting_input: '等待确认',
}
const statusText = (s = '') => Object.hasOwn(statusLabels, s) ? tr(statusLabels[s]) : s

function historyProject(row: Row) {
  if (projectId) return ''
  if (row.history_only && !row.project_id) return row.history_project || tr('未归属')
  return row.history_project || row.project
}

function sectionTitle(key: string, count: number) {
  const label = tr(key)
  const number = jobNumber(String(count))
  if (label.endsWith('（')) return `${label}${number}）`
  if (label.endsWith('(')) return `${label}${number})`
  return `${label} (${number})`
}

function timeOf(iso?: string): string {
  if (!iso) return ''
  const t = Date.parse(iso)
  if (!Number.isFinite(t)) return ''
  return new Date(t).toLocaleTimeString(uiLocale.value, { hour: '2-digit', minute: '2-digit' })
}

function refresh() {
  return jobsStore.refreshHistory()
}

if (props.embedded) usePageScroll()

const visible = useWorkspaceVisible()
const active = ref(true)
onActivated(() => { active.value = true })
onDeactivated(() => { active.value = false })
const readable = computed(() => props.show && active.value && visible.value)
watch(readable, value => {
  if (!value) return
  jobsStore.markTasksSeen()
  void jobsStore.refreshHistory()
}, { immediate: props.embedded })
watch(() => jobsStore.failedInView.length, count => {
  if (readable.value && count) jobsStore.markTasksSeen()
})

function openDetail(r: Row) {
  if (r.id.startsWith('up:')) {
    uploadsStore.openDialog(r.id.slice(3))
    emit('update:show', false)
    return
  }
  jobsStore.track(r.id, r as Partial<JobView>, true)
}

function openPage(r: Row) {
  const meta = jobKindMeta(r.kind || '')
  if (!meta.route) return
  if (!projectId && window.rtWorkspace && r.project && r.project_id && projectRoutes.has(meta.route)) {
    void window.rtWorkspace.open(r.project, meta.route, r.project_id).catch(e => toastError(message, e))
  } else void router.push(meta.route)
  emit('update:show', false)
}

function copyError(r: Row) {
  if (r.error) void copyWithFeedback(message, r.error)
}

const resuming = ref(new Set<string>())
async function reissue(r: Row) {
  if (resuming.value.has(r.id)) return
  const fn = jobReissue(r.kind || '', api.post, r)
  if (!fn) return
  resuming.value.add(r.id)
  try {
    const data = await jobsStore.prepare(fn) as { job_id: string | null; message?: string }
    if (!data?.job_id) {
      message.info(data?.message || tr('没有需要处理的内容'))
    } else {
      jobsStore.track(data.job_id, undefined, true)
      toastOk(message, tr('已重新发起任务'))
      emit('update:show', false)
    }
    await refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    resuming.value.delete(r.id)
  }
}
</script>

<template>
  <component :is="embedded ? PageShell : NDrawer" :mask-closable="false" :show="props.show" :width="460" placement="right"
            @update:show="(v: boolean) => emit('update:show', v)">
    <template v-if="embedded" #head>
      <page-toolbar>
        <template #title><page-header :title="tr('任务中心')" /></template>
        <template #refresh><page-refresh :loading="loading" @refresh="refresh" /></template>
        <template #meta>
          <n-text depth="3" class="rt-fs12">{{ tr('关闭进度框不会停止任务，历史记录在刷新后仍然保留') }}</n-text>
        </template>
      </page-toolbar>
    </template>
    <component :is="embedded ? 'section' : NDrawerContent" :title="tr('任务中心')" closable>
      <div v-if="!embedded" class="drawer-top">
        <n-text depth="3" class="rt-fs12">{{ tr('关闭进度框不会停止任务，历史记录在刷新后仍然保留') }}</n-text>
        <page-refresh :loading="loading" @refresh="refresh" />
      </div>

      <n-button v-if="home" text size="small" @click="home('/jobs')">
        {{ tr('在主页查看全部任务和未归属的历史记录') }}
      </n-button>
      <div v-if="jobsStore.historyFailed" role="alert" class="drawer-top">
        <n-text type="warning">{{ tr('加载失败') }}</n-text>
        <n-button size="small" @click="jobsStore.loadHistory(jobsStore.historyRetryMore)">{{ tr('重试') }}</n-button>
      </div>

      <!-- 等待你确认 -->
      <template v-if="waiting.length">
        <div class="section-title">{{ sectionTitle('等待你确认（', waiting.length) }}</div>
        <div v-for="r in waiting" :key="r.id" class="task-row task-row--waiting">
          <n-tag size="tiny" type="warning">
            <template #icon><n-icon><warning-outline /></n-icon></template>
          </n-tag>
          <div class="task-label">
            <span class="task-label__name"><bdi v-if="!projectId && r.project">{{ r.project }} · </bdi>{{ jobTitle(r) }}</span>
            <span v-if="timeOf(r.created_at)" class="task-label__meta">{{ timeOf(r.created_at) }}</span>
          </div>
          <n-button size="tiny" type="primary" @click="openDetail(r)">
            {{ tr('打开确认') }}<n-icon style="margin-left: 4px"><arrow-forward-outline /></n-icon>
          </n-button>
        </div>
      </template>

      <!-- 进行中 -->
      <template v-if="running.length">
        <div class="section-title">{{ sectionTitle('进行中（', running.length) }}</div>
        <div v-for="r in running" :key="r.id" class="task-row">
          <n-spin size="small" />
          <div class="task-label">
            <span class="task-label__name"><bdi v-if="!projectId && r.project">{{ r.project }} · </bdi>{{ jobTitle(r) }}</span>
            <span class="task-label__meta">
              {{ activeProgress(r.progress ?? 0) }}<template v-if="r.stage"> · {{ jobStage(r.stage) }}</template>
            </span>
            <progress-line :value="r.progress ?? 0" :show-text="false" :processing="true" />
            <live-activity-line
              :activity="r.activity"
              :active="r.status === 'running' && !r.aborting"
            />
          </div>
          <n-button size="tiny" quaternary @click="openDetail(r)">{{ tr('详情') }}</n-button>
        </div>
      </template>

      <!-- 历史（按天） -->
      <template v-for="group in ['today', 'yesterday', 'earlier']" :key="group">
        <template v-if="historyGroups[group].length">
          <div class="section-title">
            {{ group === 'today' ? tr('今天') : group === 'yesterday' ? tr('昨天') : tr('更早') }}
          </div>
          <div v-for="r in historyGroups[group]" :key="r.id" class="task-row">
            <n-tag size="tiny" :type="statusTag(r.status)">{{ statusText(r.status) }}</n-tag>
            <div class="task-label">
              <span class="task-label__name"><bdi v-if="historyProject(r)">{{ historyProject(r) }} · </bdi>{{ jobTitle(r) }}</span>
              <span v-if="timeOf(r.created_at) || formatJobSummary(r.result)" class="task-label__meta">
                <template v-if="timeOf(r.created_at)">{{ timeOf(r.created_at) }}</template>
                <template v-if="timeOf(r.created_at) && formatJobSummary(r.result)"> · </template>
                <template v-if="formatJobSummary(r.result)">{{ formatJobSummary(r.result) }}</template>
              </span>
            </div>
            <div class="task-actions">
              <n-button size="tiny" quaternary @click="openDetail(r)">{{ tr('详情') }}</n-button>
              <n-text v-if="r.history_only" depth="3">{{ tr('只读') }}</n-text>
              <n-button v-else-if="jobKindMeta(r.kind || '').route" size="tiny" quaternary
                        @click="openPage(r)">{{ tr('页面') }}</n-button>
              <n-button v-if="r.status === 'failed' && r.error" size="tiny" quaternary
                        @click="copyError(r)">{{ tr('复制') }}</n-button>
              <n-button v-if="jobReissue(r.kind || '', api.post, r)"
                        size="tiny" quaternary :loading="resuming.has(r.id)" @click="reissue(r)">{{ tr('重试未完成条目') }}</n-button>
              <n-text v-else-if="!r.history_only && (r.status === 'failed' || r.status === 'interrupted') && needsNewSelection(r.kind)" depth="3">{{ tr('请在原页面重新选择范围') }}</n-text>
            </div>
          </div>
        </template>
      </template>

      <n-button v-if="jobsStore.historyMore && !loading && !jobsStore.historyFailed" block quaternary
                @click="jobsStore.loadHistory(true)">{{ tr('更多') }}</n-button>
      <n-empty v-if="!rows.length && !loading && !jobsStore.historyFailed" :description="tr('还没有任务记录')" size="small"
               style="margin-top: 48px" />
      <n-spin v-if="loading" style="width: 100%; text-align: center; margin-top: 24px" />
    </component>
  </component>
</template>

<style scoped>
.drawer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--rt-space-2);
  margin-bottom: var(--rt-space-3);
}
.section-title {
  margin: var(--rt-space-4) 0 var(--rt-space-2);
  font-size: var(--rt-fs-xs);
  font-weight: 600;
  color: var(--rt-text3);
}
.drawer-top + .section-title { margin-top: 0; }
/* 行卡片：比抽屉底色深一档，hover 提亮描边 */
.task-row {
  display: flex;
  align-items: center;
  gap: var(--rt-space-2);
  padding: 8px 10px;
  margin-bottom: 6px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface0);
  font-size: var(--rt-fs-sm);
  transition: border-color 0.15s ease;
}
.task-row:hover { border-color: var(--rt-borderStrong); }
/* 等待确认：整行用警告底，一眼可辨 */
.task-row--waiting {
  background: var(--rt-warningBg);
  border-color: transparent;
}
.task-label {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.task-label__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.task-label__meta {
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
  font-variant-numeric: tabular-nums;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.task-actions {
  flex: none;
  display: flex;
  align-items: center;
  gap: 2px;
}
</style>
