<script setup lang="ts">
import QualitySummary from '../components/QualitySummary.vue'
import type { QualitySummary as Summary } from '../lib/quality'
import { jobTitle } from '../i18n/jobTitle'
import { tr, uiLocale } from '../i18n'
import { projectLanguageName } from '../i18n/projectLanguage'
/** 项目概览：现在到哪了、下一步做什么、最近发生了什么 */
import { computed, onMounted, onUnmounted, onDeactivated, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton, NCard, NEmpty, NIcon, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import ProgressLine from '../components/ProgressLine.vue'
import UpdateReportDialog from '../components/UpdateReportDialog.vue'
import { ArrowForwardOutline, RefreshOutline } from '@vicons/ionicons5'
import { renderIcon } from '../components/icons'
import { api, toastError } from '../api/client'
import { NEXT_STEP_META, nextStep } from '../composables/onboarding'
import { useJobsStore } from '../stores/jobs'
import { projectId } from '../workspace'
import { useSessionStore } from '../stores/session'
import { usePageScroll } from '../composables/usePageScroll'
import { projectRepairRoute } from '../composables/projectRepairPrompt'

const session = useSessionStore()
const jobsStore = useJobsStore()
const router = useRouter()
const message = useMessage()

const frame = (window.frameElement as HTMLIFrameElement | null)?.dataset
const repairId = frame?.project
const repairGeneration = Number(frame?.generation)
function goRepair() {
  const target = projectRepairRoute(session.currentProject, repairId, repairGeneration)
  if (target) void router.push(target)
  else message.warning(tr('项目标识缺失，请重新打开项目'))
}

// ---- 数据：导出信息（markup 计数）/ 项目包 / 最近任务 ----
const markupCount = ref(0)
const quality = ref<Summary>()
const qualityFailed = ref(false)
let qualityRequest = 0
watch(() => session.currentProject, () => {
  ++qualityRequest
  quality.value = undefined
  qualityFailed.value = false
  markupCount.value = 0
})
const packageCount = ref(0)
const reportVisible = ref(false)
type LanguageSummary = { source: string; mode: 'auto' | 'locked' | 'und'; layer: string }
const language = ref<LanguageSummary>()
const languageMode = computed(() => language.value?.mode === 'locked' ? tr('手动指定')
  : language.value?.mode === 'und' ? tr('通用规则') : tr('自动识别'))
const languageLayerLabel = computed(() => tr('） · 写入层'))
const languageOpenParen = computed(() => languageLayerLabel.value.startsWith('）') ? '（' : ' (')
watch(() => session.currentProject, () => { language.value = undefined })
const sdkVersion = ref('')
const sdkExact = ref<boolean | null>(null)

interface JobRow {
  history_only?: boolean
  id: string
  kind: string
  label: string
  status: string
  progress: number
  stage?: string
  created_at?: string
  error?: string | null
}
const recentJobs = ref<JobRow[]>([])
const recentJobsFailed = ref(false)
const recentJobsLoading = ref(false)
let recentRequest = 0

// 项目文档的任务列表和概览使用同一个会话。终态刷新后废弃更早发出的概览请求。
if (projectId) watch(() => jobsStore.history, rows => {
  ++recentRequest
  recentJobs.value = rows.slice(0, 5)
  recentJobsFailed.value = false
  recentJobsLoading.value = false
})

async function loadRecentJobs() {
  const version = ++recentRequest
  recentJobsLoading.value = true
  recentJobsFailed.value = false
  try {
    const rows = await api.get<JobRow[]>('/api/jobs?limit=5')
    if (version === recentRequest) recentJobs.value = rows
  } catch {
    if (version === recentRequest) recentJobsFailed.value = true
  } finally {
    if (version === recentRequest) recentJobsLoading.value = false
  }
}

const sideLoading = ref(false)
const embeddedCounts = ref<Record<string, number>>({})
const scanning = ref(false)
let timer: ReturnType<typeof setTimeout>
let request = 0
let nameTimer: ReturnType<typeof setTimeout>
let nameRequest = 0
function stopEmbeddedPolling() { ++request; clearTimeout(timer) }
function stopNamePolling() { ++nameRequest; clearTimeout(nameTimer) }
function stopPolling() { stopEmbeddedPolling(); stopNamePolling() }
onUnmounted(stopPolling)
onDeactivated(stopPolling)
async function loadEmbedded(project: string) {
  stopEmbeddedPolling()
  const seq = request
  try {
    const res = await api.get<{counts:Record<string,number>;scanning:boolean}>('/api/current/embedded/review/count')
    if (seq !== request || session.currentProject !== project) return
    scanning.value = res.scanning
    embeddedCounts.value = res.counts
    if (res.scanning) timer = setTimeout(() => loadEmbedded(project),2500)
  } catch { /* 非阻塞提醒 */ }
}

const nameScanned = ref(false)
const occurrenceChecks = ref(0)
const roleIssues = ref(0)
const discoveryWords = ref(0)
const conflicts = ref(0)
const historicalRisk = ref(0)
const namePreparing = ref(false)
const nameStale = ref(false)
async function loadNameChecks(project: string, isPoll = false) {
  stopNamePolling()
  const seq = nameRequest
  if (!isPoll) {
    nameScanned.value = false
    occurrenceChecks.value = roleIssues.value = discoveryWords.value = conflicts.value = historicalRisk.value = 0
    namePreparing.value = false
    nameStale.value = false
  }
  try {
    const res = await api.get<{
      count: number; conflict: number; historical_risk?: number; occurrence_check?: number
      role_check?: number; role_affected_rows?: number
      role_issues?: number; discovery_words?: number
      scanned?: boolean
      language_summary?: LanguageSummary
      preparing?: boolean; stale?: boolean
    }>('/api/current/names/review/count')
    if (seq !== nameRequest || session.currentProject !== project) return
    nameScanned.value = res.scanned !== false
    language.value = res.language_summary
    occurrenceChecks.value = res.occurrence_check ?? res.count
    roleIssues.value = res.role_issues ?? 0
    discoveryWords.value = res.discovery_words ?? 0
    conflicts.value = res.conflict
    historicalRisk.value = res.historical_risk ?? 0
    namePreparing.value = Boolean(res.preparing)
    nameStale.value = Boolean(res.stale)
    if (res.preparing) {
      nameTimer = setTimeout(() => loadNameChecks(project, true), 2500)
    }
  } catch { /* 项目切换或统计暂不可用 */ }
}

async function loadSideData() {
  if (!session.currentProject) return
  const version = ++qualityRequest
  void loadRecentJobs()
  void loadEmbedded(session.currentProject)
  void loadNameChecks(session.currentProject)
  try {
    const info = await api.get<{ markup_issues: { count: number }; quality?: Summary }>(
      '/api/current/export/info')
    if (version !== qualityRequest) return
    qualityFailed.value = false
    quality.value = info.quality
    markupCount.value = info.markup_issues.count
  } catch { if (version === qualityRequest) qualityFailed.value = true }
  try {
    const pkgs = await api.get<unknown[]>(
      `/api/projects/${encodeURIComponent(session.currentProject)}/packages`)
    packageCount.value = pkgs.length
  } catch { /* 同上 */ }
  try {
    const meta = await api.get<{ sdk_version: string; sdk_exact: boolean | null }>(
      `/api/projects/${encodeURIComponent(session.currentProject)}/meta`)
    sdkVersion.value = meta.sdk_version
    sdkExact.value = meta.sdk_exact
  } catch { /* 同上 */ }
}

onMounted(loadSideData)
usePageScroll(loadSideData)
// 切换项目后重载侧数据
watch(() => session.currentProject, () => {
  ++recentRequest
  recentJobs.value = []
  void loadSideData()
})

/** 手动刷新：会话统计 + 概览侧数据 */
async function reload() {
  sideLoading.value = true
  try {
    await session.refresh()
    await loadSideData()
  } finally {
    sideLoading.value = false
  }
}

// ---- 下一步 ----
const step = computed(() => nextStep(session, markupCount.value))
const stepMeta = computed(() => NEXT_STEP_META[step.value])
const stepTitle = computed(() => {
  const prefix = tr('下一步：').trimEnd()
  return prefix + (prefix.endsWith('：') ? '' : ' ') + stepMeta.value.title
})

function runStepAction() {
  if (step.value === 'done') {
    void revealPackages()
    return
  }
  const route = stepMeta.value.route
  if (route) void router.push(route)
}

async function revealPackages() {
  if (!session.currentProject) return
  try {
    await api.post(`/api/projects/${encodeURIComponent(session.currentProject)}/packages/reveal`)
  } catch (e) { toastError(message, e) }
}

function openJob(row: JobRow) {
  jobsStore.track(row.id, row as never, true)
}

function jobAge(iso?: string) {
  if (!iso) return ''
  const t = Date.parse(iso)
  if (!Number.isFinite(t)) return ''
  const min = Math.floor((Date.now() - t) / 60000)
  if (min < 1) return tr('刚刚')
  if (uiLocale.value !== 'zh-Hans') {
    const relative = new Intl.RelativeTimeFormat(uiLocale.value)
    if (min < 60) return relative.format(-min, 'minute')
    if (min < 1440) return relative.format(-Math.floor(min / 60), 'hour')
    return relative.format(-Math.floor(min / 1440), 'day')
  }
  if (min < 60) return `${min}${tr(' 分钟前')}`
  const h = Math.floor(min / 60)
  if (h < 24) return `${h}${tr(' 小时前')}`
  return `${Math.floor(h / 24)}${tr(' 天前')}`
}

// ---- 统计行 ----
const progressRows = computed(() => {
  const s = session.stats
  return [
    { get label() { return tr('人名与角色') }, st: s.names },
    { get label() { return tr('UI 字符串') }, st: s.ui },
    { get label() { return tr('对话') }, st: s.dialogue },
  ].filter((r) => !!r.st?.total)
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header help-section="22" :title="session.currentProject || tr('项目概览')" />
        </template>
        <template #actions>
          <n-button size="small" :loading="sideLoading" :render-icon="renderIcon(RefreshOutline)"
                    :title="tr('刷新')" :aria-label="tr('刷新')" @click="reload" />
        </template>
      </page-toolbar>
    </template>

    <n-empty v-if="!session.currentProject" :description="tr('未打开项目')">
      <template #extra>
        <n-button type="primary" @click="router.push('/projects')">{{ tr('前往项目库') }}</n-button>
      </template>
    </n-empty>

    <div v-else class="overview-grid">
      <div class="overview-col">
        <!-- 下一步 -->
        <n-card size="small" :title="stepTitle">
          <div class="next-step">
            <n-text depth="2" class="rt-fs13">{{ stepMeta.desc }}</n-text>
            <n-button type="primary" size="small" @click="runStepAction">
              {{ stepMeta.cta }}<n-icon style="margin-left: 4px"><arrow-forward-outline /></n-icon>
            </n-button>
          </div>
        </n-card>

        <n-card size="small">
          <n-space align="center" justify="space-between">
            <span>{{ tr('原文') }} {{ projectLanguageName(language?.source) }}{{ languageOpenParen }}{{ languageMode }}{{ languageLayerLabel }} <bdi>{{ language?.layer || tr('未指定') }}</bdi></span>
            <n-button size="small" @click="router.push('/project-language')">{{ tr('项目语言') }}</n-button>
          </n-space>
        </n-card>

        <n-card v-if="quality || qualityFailed" size="small">
          <n-text v-if="qualityFailed" type="warning">{{ quality ? tr('刷新失败，仍显示上次结果') : tr('检查失败') }}</n-text>
          <quality-summary v-if="quality" :summary="quality" @changed="reload" />
        </n-card>

        <n-card size="small" :title="tr('翻译前检查')">
          <div class="checks">
            <div><span>{{ tr('人名翻译') }}</span><b>{{ Math.max(0, (session.stats.names?.total || 0) - (session.stats.names?.translated || 0)) }} {{ tr('个待翻译') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names')">{{ tr('查看人名') }}</n-button></div>
            <div><span>{{ tr('人名关联') }}</span><b>{{ namePreparing ? tr('扫描中…') : !nameScanned ? tr('未扫描') : nameStale ? tr('结果待更新') : occurrenceChecks + tr(' 条需要判断') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names?review=check')">{{ tr('人名关联审查') }}</n-button></div>
            <div v-if="roleIssues && !nameStale"><span>{{ tr('角色与称呼') }}</span><b>{{ roleIssues }} {{ tr('组待处理') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names?review=roles')">{{ tr('查看策略') }}</n-button></div>
            <div v-if="historicalRisk && !nameStale"><span>{{ tr('历史误绑风险') }}</span><b class="rt-warning">{{ historicalRisk }} {{ tr('条需核对') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names?review=conflict')">{{ tr('核对风险') }}</n-button></div>
            <div v-else-if="conflicts && !nameStale"><span>{{ tr('人名冲突') }}</span><b class="rt-warning">{{ conflicts }} {{ tr('条存在冲突') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names?review=conflict')">{{ tr('查看冲突') }}</n-button></div>
            <div v-if="discoveryWords && !nameStale"><span>{{ tr('疑似新名') }}</span><b>{{ discoveryWords }} {{ tr('个词条') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/names?review=discovery')">{{ tr('查看发现') }}</n-button></div>
            <div><span>{{ tr('内嵌文本') }}</span><b>{{ scanning ? tr('正在本地扫描…') : (embeddedCounts.check || 0) + tr(' 条需要判断') }}</b>
              <n-button size="small" text type="primary" @click="router.push(embeddedCounts.check ? '/strings?review=check' : '/strings?review=open')">{{ tr('查看候选') }}</n-button></div>
            <div><span>{{ tr('内嵌风险') }}</span><b :class="embeddedCounts.risk ? 'rt-warning' : ''">{{ embeddedCounts.risk || 0 }} {{ tr('条存在风险') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/strings?review=risk')">{{ tr('查看风险') }}</n-button></div>
            <div v-if="embeddedCounts.selected"><span>{{ tr('待应用') }}</span><b>{{ embeddedCounts.selected }} {{ tr('条已选') }}</b>
              <n-button size="small" text type="primary" @click="router.push('/strings?review=selected')">{{ tr('核对清单') }}</n-button></div>
          </div>
        </n-card>
        <!-- 进度 -->
        <n-card size="small" :title="tr('进度')">
          <n-empty v-if="!progressRows.length" :description="tr('还没有可翻译的内容')" size="small" />
          <div v-else class="progress-list">
            <div v-for="r in progressRows" :key="r.label" class="progress-row">
              <span class="progress-row__label">{{ r.label }}</span>
              <progress-line class="progress-row__bar"
                             :value="r.st!.total ? r.st!.translated / r.st!.total : 0" />
              <span class="progress-row__num">{{ r.st!.translated }}/{{ r.st!.total }}</span>
            </div>
          </div>
        </n-card>
      </div>

      <div class="overview-col">
        <!-- 最近任务 -->
        <n-card size="small" :title="tr('最近任务')">
          <n-space v-if="recentJobsFailed" align="center" role="alert">
            <n-text type="warning">{{ tr('加载失败') }}</n-text>
            <n-button size="tiny" @click="loadRecentJobs">{{ tr('重试') }}</n-button>
          </n-space>
          <n-empty v-if="!recentJobs.length && !recentJobsFailed && !recentJobsLoading"
                   :description="tr('还没有任务记录')" size="small" />
          <div v-if="recentJobs.length" class="job-list">
            <div v-for="j in recentJobs" :key="j.id" class="job-row">
              <n-tag size="tiny"
                     :type="j.status === 'failed' ? 'error'
                       : j.status === 'running' ? 'info' : 'success'">
                {{ j.status === 'failed' ? tr('失败') : j.status === 'running' ? tr('进行中') : tr('完成') }}
              </n-tag>
              <n-text class="job-row__label rt-truncate">{{ jobTitle(j) }}</n-text>
              <n-text v-if="j.history_only" depth="3" class="rt-fs12">{{ tr('只读') }}</n-text>
              <n-text depth="3" class="rt-fs12 rt-nowrap">{{ jobAge(j.created_at) }}</n-text>
              <n-button size="tiny" quaternary @click="openJob(j)">{{ tr('详情') }}</n-button>
            </div>
          </div>
        </n-card>

        <!-- 项目操作 -->
        <n-card size="small" :title="tr('项目操作')">
          <n-text depth="3" class="rt-fs12" style="display: block; margin-bottom: 8px">
            {{ tr('使用的 SDK：') }}{{ sdkVersion || tr('未记录') }}{{ sdkExact === false ? tr(' · 与游戏引擎版本不一致') : '' }}
          </n-text>
          <n-text v-if="session.projectUpdateNeeded" type="warning" class="rt-fs12"
                  style="display: block; margin-bottom: 10px">
            {{ tr('此项目可能使用旧资源布局。没有原游戏也可继续翻译，建议先导出并试运行。 若游戏无法启动或缺少资源，可用同版本原游戏修复。') }}
          </n-text>
          <n-space>
            <n-button size="small" @click="router.push('/export')">{{ tr('导出游戏') }}</n-button>
            <n-button size="small" @click="router.push('/projects')">{{ tr('更新版本 / 管理') }}</n-button>
            <n-button size="small" @click="goRepair">{{ tr('修复项目') }}</n-button>
            <n-button v-if="packageCount" size="small" @click="revealPackages">
              {{ tr('打开导出目录（') }}{{ packageCount }} {{ tr('个包）') }}
            </n-button>
            <n-button size="small" @click="reportVisible = true">{{ tr('更新报告') }}</n-button>
          </n-space>
        </n-card>
      </div>
    </div>

    <update-report-dialog v-model:show="reportVisible"
                          :project-name="session.currentProject" />
  </page-shell>
</template>

<style scoped>
/* 主栏（下一步/进度）+ 侧栏（最近任务/项目操作）；窄窗单列 */
.overview-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr);
  gap: var(--rt-space-4);
  align-items: start;
}
@media (max-width: 1100px) {
  .overview-grid { grid-template-columns: minmax(0, 1fr); }
}
.overview-col {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-4);
  min-width: 0;
}
.next-step {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--rt-space-4);
}
.progress-list,
.job-list {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-3);
}
.progress-row {
  display: flex;
  align-items: center;
  gap: var(--rt-space-3);
}
.progress-row__label { width: 90px; flex: none; }
.progress-row__bar { flex: 1; min-width: 0; }
.progress-row__num {
  width: 110px;
  flex: none;
  text-align: right;
  color: var(--rt-text3);
  font-size: var(--rt-fs-xs);
  font-variant-numeric: tabular-nums;
}
.job-row {
  display: flex;
  align-items: center;
  gap: var(--rt-space-2);
}
.job-row__label { flex: 1; min-width: 0; }
</style>

<style scoped>
.checks > div { display:grid; align-items:center; grid-template-columns: 1fr 1.5fr auto; gap:8px; padding:6px 0; }
.checks b { font-weight:500; }
</style>
