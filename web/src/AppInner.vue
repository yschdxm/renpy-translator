<script setup lang="ts">
import { followWorkspaceLanguage, tr } from './i18n'
import DraftStatus from './components/DraftStatus.vue'
import { useJobStream } from './composables/useJobStream'
import { projectId } from './workspace'
import { jobTitle } from './i18n/jobTitle'
import { jobStage } from './i18n/jobStage'
/** 应用主体（在 message/dialog provider 内，可用 useMessage）
 *
 * 骨架是流式 CSS Grid：侧栏 | 顶栏 / 内容区 / 状态栏，全部占位、没有 fixed
 * 叠放——状态栏不再压内容区，页面滚动区由各页 PageShell 自己提供。
 */
import { computed, defineAsyncComponent, h, nextTick, onMounted, onUnmounted, ref, shallowReactive, watch, watchEffect } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NBadge, NButton, NDropdown, NEllipsis, NIcon, NMenu, NModal, NSpace, NSpin,
  NTag, NText, useMessage,
} from 'naive-ui'
import type { DropdownOption, MenuOption } from 'naive-ui'
import {
  BarChartOutline, AddOutline, BookOutline, ChatbubblesOutline, ChevronBackOutline, ChevronDownOutline,
  ChevronForwardOutline, CloseOutline, CloudUploadOutline, ColorPaletteOutline,
  DocumentTextOutline, DownloadOutline, ExtensionPuzzleOutline, FolderOpenOutline,
  ArchiveOutline, SettingsOutline, FolderOutline, GitBranchOutline, GridOutline, HeartOutline, LanguageOutline,
  NotificationsOutline, PeopleOutline, PulseOutline, ShareSocialOutline,
  SparklesOutline, TextOutline, TimeOutline, WarningOutline,
} from '@vicons/ionicons5'
import { useSessionStore } from './stores/session'
import { useProjectsStore } from './stores/projects'
import { JOB_TERMINAL_STATUS, useJobsStore, type JobView } from './stores/jobs'
import { activeProgress, percent } from './lib/progress'
import { useUploadsStore } from './stores/uploads'
import TargetPromptConfirm from './components/TargetPromptConfirm.vue'
import JobProgressDialog from './components/JobProgressDialog.vue'
import JobsDrawer from './components/JobsDrawer.vue'
import UploadProgressDialog from './components/UploadProgressDialog.vue'
import EmbeddedReviewDialog from './components/EmbeddedReviewDialog.vue'
import TranslationCandidates from './components/TranslationCandidates.vue'
import { renderIcon } from './components/icons'
import { api, copyWithFeedback, toastError } from './api/client'
import { openUrl } from './api/native'
import { clearPageScrollPositions, recordActiveScrollPosition } from './composables/usePageScroll'
import { loadPreferences, watchRuntimeLocale } from './i18n/sync'
import type { Setup } from './composables/preferences'
// 更新日志与仓库 CHANGELOG.md 同源（构建时 ?raw 打入 web/dist，随包发布）
import changelogMd from '../../CHANGELOG.md?raw'
import { renderMd } from './helpContent'

const message = useMessage()
const session = useSessionStore()
function modelChanged() {
  void session.refresh().catch(e => toastError(message, e))
}
const projectsStore = useProjectsStore()
const jobsStore = useJobsStore()
const uploadsStore = useUploadsStore()
const route = useRoute()
const router = useRouter()

// ---- 页面状态保留（keep-alive 全页面） ----
// key = path + 项目 + 项目epoch：/strings 与 /dialogue 各自缓存实例；
// 切项目重挂载且 epoch 递增（A→B→A 不取回 A 的旧缓存）
const projectEpoch = ref(0)
watch(() => session.currentProject, () => {
  projectEpoch.value++
  clearPageScrollPositions()
})
const pageInstanceKey = computed(
  () => `${route.path}|${session.currentProject}|${projectEpoch.value}`)

// 路由离开前（DOM 未变）保存当前活动页的滚动位置——滚动元素是各页 PageShell 的 body
router.beforeEach((to, from) => {
  if (from.path !== to.path) recordActiveScrollPosition(from.path)
  return true
})

// ---- 侧栏：品牌 + 三段式菜单（流程 / 分析 / 设置） ----
const SIDER_KEY = 'rt.sider.collapsed'
const siderCollapsed = ref(
  (() => { try { return localStorage.getItem(SIDER_KEY) === '1' } catch { return false } })())
function toggleSider() {
  siderCollapsed.value = !siderCollapsed.value
  try { localStorage.setItem(SIDER_KEY, siderCollapsed.value ? '1' : '0') } catch { /* 忽略 */ }
}

/** 菜单项（extra 传右侧标记，如「实验」/「未配置」） */
function nav(label: string, key: string, icon: object, extra?: MenuOption['extra']): MenuOption {
  return { label, key, icon: renderIcon(icon), extra }
}

/** 无项目时流程组退化为单个「项目库」入口 */
const projectPage = computed(() => !!projectId || !!session.currentProject)
const menuOptions = computed<MenuOption[]>(() => {
  const hasProject = projectPage.value
  const flowChildren: MenuOption[] = hasProject
    ? [
        nav(tr('概览'), '/overview', GridOutline),
        nav(tr('项目语言'), '/project-language', LanguageOutline),
        nav(tr('人名与角色'), '/names', PeopleOutline),
        nav(tr('UI 字符串'), '/strings', TextOutline),
        nav(tr('对话'), '/dialogue', ChatbubblesOutline),
        nav(tr('术语表'), '/glossary', BookOutline),
        nav(tr('字体配置'), '/font-config', LanguageOutline),
        nav(tr('导出游戏'), '/export', DownloadOutline),
        ...(!window.rtWorkspace ? [nav(tr('定时任务'), '/schedule', TimeOutline)] : []),
      ]
    : [nav(tr('项目库'), '/projects', FolderOpenOutline), nav(tr('定时任务'), '/schedule', TimeOutline)]
  if (!hasProject) flowChildren.push(nav(tr('任务中心'), '/jobs', NotificationsOutline))
  const groups: MenuOption[] = [
    { type: 'group', key: 'g-flow', get label() { return tr('流程') }, children: flowChildren },
  ]
  if (hasProject) {
    groups.push({
      type: 'group', key: 'g-analysis', get label() { return tr('分析') }, children: [
        nav(tr('剧情分支图'), '/story-graph', GitBranchOutline, tr('实验')),
        nav(tr('人物关系图谱'), '/relations', ShareSocialOutline, tr('实验')),
      ],
    })
  }
  if (projectId) {
    groups.push({ type: 'group', key: 'g-project', get label() { return tr('设置') },
      children: [nav(tr('翻译模式'), '/translation', SettingsOutline),
        nav(tr('提示词设置'), '/prompts', DocumentTextOutline)] })
    return groups
  }
  groups.push({
    type: 'group', key: 'g-settings', get label() { return tr('设置') }, children: [
      // 未配置 = 提示标（可点击性由主操作禁用+本页入口承担）
      nav(tr('偏好设置'), '/preferences', SettingsOutline),
      nav(tr('游戏备份'), '/backups', ArchiveOutline),
      nav(tr('模型配置'), '/models', SparklesOutline, session.hasTranslator ? undefined
        : () => h(NTag, { size: 'tiny', type: 'warning' }, () => tr('未配置'))),
      nav(tr('路径配置'), '/paths', FolderOutline),
      nav(tr('软件内字体'), '/fonts', ColorPaletteOutline),
      nav(tr('MCP 接入'), '/mcp-access', ExtensionPuzzleOutline),
      nav(tr('提示词设置'), '/prompts', DocumentTextOutline),
      nav(tr('用量统计'), '/usage', BarChartOutline),
      nav(tr('应用日志'), '/logs', PulseOutline),
    ],
  })
  // 支持：与项目无关的独立入口（无项目时也可见）
  groups.push({
    type: 'group', key: 'g-support', get label() { return tr('支持') }, children: [
      nav(tr('赞助开发'), '/sponsor', HeartOutline),
    ],
  })
  return groups
})

const activeKey = computed(() => route.path)

/** 折叠态给菜单项补原生 title（悬停显示名称）。
 *  naive 自带的折叠提示只对 root 项生效，分组里的项拿不到，这里补一层。 */
watch([siderCollapsed, menuOptions], async () => {
  await nextTick()
  document.querySelectorAll<HTMLElement>('.app-sider .n-menu-item-content').forEach((el) => {
    const label = el.querySelector('.n-menu-item-content-header')?.textContent?.trim()
    if (siderCollapsed.value && label) el.title = label
    else el.removeAttribute('title')
  })
}, { immediate: true })

// ---- 顶栏：项目上下文（切换/新建/导入/管理/关闭全收进下拉） ----
const projectMenuOptions = computed<DropdownOption[]>(() => {
  const list: DropdownOption[] = projectsStore.list.map((p) => ({
    label: p.name === session.currentProject ? `${p.name}${tr('（当前）')}` : p.name,
    key: 'open:' + p.name,
    disabled: p.name === session.currentProject,
  }))
  const actions: DropdownOption[] = [
    { type: 'divider', key: 'd1' },
    { get label() { return tr('新建项目…') }, key: 'create', icon: renderIcon(AddOutline) },
    { get label() { return tr('导入项目包…') }, key: 'import', icon: renderIcon(CloudUploadOutline) },
    { get label() { return tr('管理项目（项目库）') }, key: 'manage', icon: renderIcon(FolderOpenOutline) },
  ]
  if (session.currentProject) {
    actions.push({ get label() { return tr('关闭当前项目') }, key: 'close', icon: renderIcon(CloseOutline) })
  }
  return [...list, ...actions]
})

function projectMenuVisible(show: boolean) {
  if (show && projectId) void projectsStore.refresh().catch(e => toastError(message, e))
}

async function onProjectMenuSelect(key: string) {
  if (key.startsWith('open:')) await onProjectChange(key.slice(5))
  else if (key === 'create') await gotoProjectsDialog('create')
  else if (key === 'import') await gotoProjectsDialog('import')
  else if (key === 'manage') await router.push('/projects')
  else if (key === 'close') await closeProject()
}

/** 新建/导入：跳项目库并用 query 触发对应弹窗 */
async function gotoProjectsDialog(dialog: 'create' | 'import') {
  if (route.path !== '/projects') {
    await router.push({ path: '/projects', query: { dialog } })
  } else {
    await router.replace({ path: '/projects', query: { dialog } })
  }
}

async function closeProject() {
  try {
    await session.close()
    if (window.rtWorkspace) return
    await projectsStore.refresh()
    await router.push('/projects')
  } catch (e) {
    toastError(message, e)
  }
}

/** 项目进度：只显示有内容的类别，点进对应页面 */
const progressItems = computed(() => {
  const s = session.stats
  const items: { label: string; done: number; total: number; to: string }[] = []
  if (s.dialogue?.total) {
    items.push({ get label() { return tr('对话') }, done: s.dialogue.translated, total: s.dialogue.total, to: '/dialogue' })
  }
  if (s.ui?.total) {
    items.push({ get label() { return tr('字符串') }, done: s.ui.translated, total: s.ui.total, to: '/strings' })
  }
  if (s.names?.total) {
    items.push({ get label() { return tr('人物') }, done: s.names.translated, total: s.names.total, to: '/names' })
  }
  return items
})
function progressPct(it: { done: number; total: number }) {
  return `${percent(it.done / it.total)}%`
}

const appVersion = ref('')

// ---- 任务中心（状态栏 + 铃铛 + 抽屉） ----
const jobsDrawerOpen = ref(false)
watch(() => session.currentProject, () => { jobsStore.clearActivities() })

/** 状态栏「现在正在发生什么」：等待确认 > 运行摘要 > 就绪 */
const preparationHidden = ref(false)
watch(() => jobsStore.startingCount, (count, previous) => {
  if (count > previous) preparationHidden.value = false
})
const waitingJobs = computed(() => jobsStore.waitingJobs)
const failedInView = computed(() => jobsStore.failedInView)
const activeCount = computed(() =>
  jobsStore.activeJobs.length + uploadsStore.backgroundTasks.length)

/** 正在跑的任务（进度条与状态栏摘要共用） */
const runningJob = computed(() =>
  jobsStore.activeJobs.find((x) => x.status === 'running'))

const runningSummary = computed(() => {
  const j = runningJob.value
  if (!j) return ''
  return `${jobTitle(j)} ${activeProgress(j.progress)}${j.stage ? ' · ' + jobStage(j.stage) : ''}`
})

/** 铃铛徽标：等待确认/本会话失败（红）；否则进行中任务数（蓝）——运行中也要可见 */
const bellBadge = computed(() => {
  if (waitingJobs.value.length) return waitingJobs.value.length
  if (failedInView.value.length) return failedInView.value.length
  return activeCount.value
})
const bellType = computed<'error' | 'info'>(() =>
  (waitingJobs.value.length || failedInView.value.length) ? 'error' : 'info')

function openJobsDrawer() {
  if (!projectPage.value) { void router.push('/jobs'); return }
  jobsDrawerOpen.value = true
}

function openFirstWaiting() {
  const j = waitingJobs.value[0]
  if (j) jobsStore.openDialog(j.id)
  else openJobsDrawer()
}

function missingProject() { message.warning(tr('项目已变化，请打开原项目并核对范围')) }
function toggleJobs() {
  if (projectPage.value) jobsDrawerOpen.value = !jobsDrawerOpen.value
  else openJobsDrawer()
}
function onDrawerKeydown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'j') {
    e.preventDefault()
    if (!e.repeat) toggleJobs()
  }
}

/** 打开对话框的任务（含刷新后恢复的） */
const dialogJobs = computed(() =>
  [...jobsStore.jobs.values()].filter((j) => j.dialogOpen))

const needsProjectAlert = (kind: string) => kind === 'project.create' || kind === 'project.update'
// 只有顶层文档弹出建项提醒。NModal 挂到 body，主页隐藏时仍可答复，无需切走编辑中的项目。
// 以已核对的快照为准。收起同一个问题后不再打扰，其他待答任务等当前弹窗关闭。
if (!projectId) {
  const shown = new WeakMap<JobView, string>()
  watchEffect(() => {
    const current = dialogJobs.value[0]
    for (const job of current ? [current] : jobsStore.jobs.values()) {
      if (!needsProjectAlert(job.kind)) continue
      const question = !job.cancelling && job.status === 'waiting_input' && job.question?.question_id
      const alert = question ? 'question:' + question
        : job.status === 'failed' && !jobsStore.seenFailures.has(job.id) ? 'failed' : ''
      if (!alert || shown.get(job) === alert) continue
      shown.set(job, alert)
      if (!current) jobsStore.openDialog(job.id)
      break
    }
  })
}

async function onProjectChange(name: string | null) {
  if (!name) return
  try {
    await session.open(name)
    if (!window.rtWorkspace) await projectsStore.refresh()
  } catch (e) {
    // 打开失败（项目被删/db 损坏）：提示并刷新会话与列表，
    // 选择器绑定 session.currentProject，刷新后自动回退到实际当前项目
    toastError(message, e)
    await session.refresh()
    await projectsStore.refresh()
  }
}

function onMenu(key: string) {
  router.push(key)
}

// HTTP 成功和 answered 快照之间仍可能再次点击，按原问题去重。
const submitted = shallowReactive(new WeakMap<JobView, string>())
async function answerConfirm(job: JobView, action: string | boolean | Record<string, unknown>,
                             questionId = job.question?.question_id) {
  if (!questionId || job.question?.question_id !== questionId || submitted.get(job) === questionId) return
  submitted.set(job, questionId)
  try {
    const answer = typeof action === 'boolean' ? { ok: action }
      : typeof action === 'string' ? { action } : action
    await jobsStore.answer(job.id, questionId, answer)
  } catch (e) {
    if (submitted.get(job) === questionId) submitted.delete(job)
    if (job.question?.question_id === questionId) toastError(message, e)
  }
}

// ---- 检查更新（GitHub Release） ----

interface UpdateInfo {
  current: string
  latest: string
  has_update: boolean
  url: string
  notes: string
}

const updateInfo = ref<UpdateInfo | null>(null)
const updateVisible = ref(false)
const checkingUpdate = ref(false)
const PreferencesForm = defineAsyncComponent(() => import('./components/PreferencesForm.vue'))
const initialSetup = ref<Setup>()
let stopLocaleSync: (() => void) | undefined
const reportLocaleError = (error: unknown) => toastError(message, error)
function checkFromSettings() { void checkUpdate(false) }
function finishSetup(enabled: boolean) {
  initialSetup.value = undefined
  if (enabled) void checkUpdate(true)
}

/** silent=true：自动检查，失败/无更新不提示；手动检查给出反馈 */
async function checkUpdate(silent: boolean) {
  if (checkingUpdate.value) return
  checkingUpdate.value = true
  try {
    const info = await api.get<UpdateInfo>('/api/updates/check')
    if (info.has_update) {
      updateInfo.value = info
      updateVisible.value = true
    } else if (!silent) {
      message.success(`${tr('已是最新版本（v')}${info.current}）`)
    }
  } catch (e) {
    if (!silent) toastError(message, e)
  } finally {
    checkingUpdate.value = false
  }
}

async function gotoDownload() {
  if (updateInfo.value?.url) await openUrl(updateInfo.value.url)
  updateVisible.value = false
}

// ---- 升级后首次启动：更新日志弹窗（看过写回版本，跨客户端只弹一次） ----
const changelogVisible = ref(false)
const changelogVersion = ref('')
const changelogHtml = ref('')

/** 从 CHANGELOG.md 取当前版本小节（## [vX.Y.Z] 起、下一个 ## [ 前）。
 * 小节头行去掉（标题已在弹窗 title）；CHANGELOG 条目是硬换行的
 *  2 空格续行——并回上一条列表项，否则渲染成游离段落 */
function changelogSection(version: string): string | null {
  const md = changelogMd.replace(/\r\n/g, '\n')
  const parts = md.split(/^(?=## \[)/m)
  const sec = parts.find((p) => p.startsWith(`## [v${version}]`))?.trim()
  if (!sec) return null
  const out: string[] = []
  let lastLi = -1
  for (const line of sec.split('\n').slice(1)) {
    if (/^\s*[-*]\s/.test(line)) {
      out.push(line)
      lastLi = out.length - 1
    } else if (/^\s{2,}\S/.test(line) && lastLi >= 0) {
      out[lastLi] += ' ' + line.trim()
    } else {
      out.push(line)
      if (line.trim()) lastLi = -1
    }
  }
  return out.join('\n').trim()
}

async function dismissChangelog() {
  changelogVisible.value = false
  try {
    await api.put('/api/updates/changelog-shown', { version: changelogVersion.value })
  } catch { /* 写回失败下次启动再弹一次，不阻塞关闭 */ }
}

// ---- 服务心跳：连续失败显示「服务已停止」遮罩（浏览器无法自动关页） ----
const serverDown = ref(false)
// 迁移后自动重启中：显示「正在重启」遮罩，服务恢复后整页刷新
const restarting = ref(false)
let heartbeatTimer: number | undefined
let heartbeatFails = 0
useJobStream(onAppEvent)
const fetching = new Set<string>()
const completed = new Set<string>()
let historyQueued = false
function refreshTerminal(id: string) {
  if (completed.has(id)) return
  completed.add(id)
  if (historyQueued) return
  historyQueued = true
  void nextTick(() => {
    historyQueued = false
    void jobsStore.refreshHistory()
  })
}

// 应用摘要可能断流。重连补查与终态通知共用持久状态，查看历史不重复刷新。
watch(() => jobsStore.activeJobs.map(job => job.id), (_, previous) => {
  for (const id of previous) {
    const job = jobsStore.jobs.get(id)
    if (job && JOB_TERMINAL_STATUS.includes(job.status)) refreshTerminal(id)
  }
})

function onJobSummary(event: Event) {
  const { job_id, status, event: kind, project_id, kind: task } = (event as CustomEvent).detail
  if (!window.rtWorkspace || (projectId && project_id !== projectId)) return
  if (typeof job_id !== 'string' || !/^[a-zA-Z0-9_-]{1,64}$/.test(job_id) || completed.has(job_id)) return
  const tracked = jobsStore.jobs.get(job_id)
  const terminal = JOB_TERMINAL_STATUS.includes(status)
  const critical = terminal || kind === 'question' || kind === 'answered' || kind === 'stopping'
  if (tracked && (critical || (window.rtPageVisible !== false && !document.hidden) ||
      (!projectId && tracked.dialogOpen))) {
    jobsStore.invalidate(job_id)
  }
  if (!projectId && needsProjectAlert(task) && (kind === 'question' || status === 'failed')) {
    // 快速失败时活跃列表已不含该任务。按 ID 回放，摘要本身不携带问题和错误详情。
    const job = jobsStore.jobs.get(job_id)
    if (!job || job.sseFailed) jobsStore.track(job_id, undefined, false)
  }
  if (terminal) return refreshTerminal(job_id)
  if (!['log','question'].includes(kind) || jobsStore.jobs.has(job_id) || fetching.has(job_id)) return
  fetching.add(job_id)
  void jobsStore.restore().catch(() => {}).finally(() => fetching.delete(job_id))
}

interface PortChange {
  port: number
  actual_port: number
}
interface PortChanges {
  local?: PortChange
  lan?: PortChange & { host: string }
}
// 仅检查首次成功的心跳。运行中应用局域网设置时由设置窗口提示。
let startupPortsChecked = false
const portNotices = ref<(PortChange & { address: string; local: boolean })[]>([])
function checkStartupPorts(changes?: PortChanges) {
  if (startupPortsChecked) return
  startupPortsChecked = true
  if (session.remote || !changes) return
  const { local, lan } = changes
  if (local) portNotices.value.push({ ...local, local: true, address: `http://127.0.0.1:${local.actual_port}` })
  if (lan) portNotices.value.push({ ...lan, local: false, address: `https://${lan.host}:${lan.actual_port}` })
}

// 数据根失效/重建警告（启动器 rt_home.ensure_usable_home 自愈旗标，
// 经 /api/health 上报）：每次页面加载只弹一次，点「知道了」关闭
const homeNoticeVisible = ref(false)
const homeNotice = ref<{ title: string; body: string } | null>(null)
let homeNoticeShown = false

function maybeShowHomeNotice(data: {
  home?: string; home_broken?: string | null; home_recreated?: string | null
}) {
  if (homeNoticeShown) return
  if (data.home_broken) {
    homeNoticeShown = true
    homeNotice.value = {
      get title() { return tr('数据目录不可用') },
      body: `程序找不到原数据文件夹 ${data.home_broken}。该文件夹可能已被移动或删除，`
        + `也可能所在磁盘未连接。程序已临时改用 ${data.home || '默认数据目录'} 作为数据位置，`
        + tr('该位置当前没有项目。若原有数据仍在，请将文件夹恢复至原位置后重新启动程序。'),
    }
    homeNoticeVisible.value = true
  } else if (data.home_recreated) {
    homeNoticeShown = true
    homeNotice.value = {
      get title() { return tr('数据目录已重建') },
      body: `数据文件夹 ${data.home_recreated} 不存在，程序已创建该文件夹。`
        + `若项目数据位于其他位置，请将其移动至 ${data.home_recreated} 后重新启动程序；`
        + tr('若无需恢复数据，关闭本提示即可继续使用。'),
    }
    homeNoticeVisible.value = true
  }
}

let restartIdentity: {root:string; service:string} | undefined
let restartDisposed = false
function healthIdentity(data: {ok?:boolean; data_root_id?:unknown; service_id?:unknown}) {
  if (data?.ok === true && typeof data.data_root_id === 'string' && data.data_root_id.trim() &&
      typeof data.service_id === 'string' && data.service_id.trim()) {
    return {root:data.data_root_id, service:data.service_id}
  }
}

async function heartbeat() {
  if (restarting.value) return  // 重启期间由 pollRestart 负责探测
  try {
    const resp = await fetch('/api/health', {
      signal: AbortSignal.timeout(5000),
    })
    if (!resp.ok) throw new Error(String(resp.status))
    heartbeatFails = 0
    serverDown.value = false
    // 顺带取版本号（关于菜单展示）
    try {
      const data = await resp.json()
      if (!restarting.value) restartIdentity ??= healthIdentity(data)
      if (typeof data.version === 'string') appVersion.value = data.version
      checkStartupPorts(data.port_changes)
      maybeShowHomeNotice(data)
    } catch { /* 版本号拿不到不影响心跳 */ }
  } catch {
    heartbeatFails++
    if (heartbeatFails >= 2) serverDown.value = true
  }
}

/** 桌面只走原生身份探测。浏览器只在同一数据根出现新实例后请求外壳保护全部编辑器。 */
async function restartProbe() {
  const resp = await fetch('/api/health', {signal: AbortSignal.timeout(3000), cache:'no-store'})
  return resp.ok ? healthIdentity(await resp.json()) : undefined
}
async function pollRestart() {
  if (projectId || window.pywebview || restarting.value || restartDisposed) return
  const previous = restartIdentity
  if (!previous) {
    serverDown.value = true
    return
  }
  restarting.value = true
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => setTimeout(r, 2000))
    if (restartDisposed || window.pywebview) { restarting.value = false; return }
    try {
      const current = await restartProbe()
      if (!current || current.root !== previous.root || current.service === previous.service) continue
      restarting.value = false
      if (restartDisposed || window.pywebview) return
      serverDown.value = false
      // 用户确认和草稿保存可能耗时，导航前再次核对刚才探测到的实例。
      const verify = async () => {
        const latest = await restartProbe()
        return !restartDisposed && !window.pywebview && latest?.root === current.root &&
          latest.service === current.service
      }
      window.dispatchEvent(new CustomEvent('rt-window-closing',
        {detail:{reason:'browser-restart', retry:pollRestart, verify}}))
      return
    } catch { /* 服务还没起来 */ }
  }
  // 超时：按服务停止处理，让用户手动重连
  restarting.value = false
  serverDown.value = true
}

/** 后端优雅退出时广播 shutdown：GUI 自行关窗；浏览器显示遮罩 */
function onAppEvent(ev: MessageEvent) {
  const data = JSON.parse(ev.data)
  if (data.type === 'shutdown') {
    if (window.pywebview) {
      // The shell flushes every document and arbitrates close, including --mode stop.
      window.dispatchEvent(new CustomEvent('rt-window-closing', { detail:{ reason:'shutdown' } }))
    } else {
      serverDown.value = true
    }
  } else if (data.type === 'restarting') {
    void pollRestart()
  }
}

const sessionFailed = ref(false)
async function startEditor() {
  sessionFailed.value = false
  try {
    const count = await session.refresh()
    // 活跃任务仍需带实时取消状态的快照。空列表已由本会话确认。
    if (count !== 0) await jobsStore.restore()
  } catch (e) {
    sessionFailed.value = !session.loaded
    toastError(message, e)
  } finally {
    window.dispatchEvent(new Event('rt:session-rendered'))
  }
}
if (projectId) stopLocaleSync = followWorkspaceLanguage()

onMounted(async () => {
  // 看门狗提示（服务异常死亡）：仅提示，不关窗
  window.addEventListener('rt-server-lost', () => { serverDown.value = true })

  // 任务中心入口：toast「查看任务」与 Ctrl+J
  window.addEventListener('keydown', onDrawerKeydown)
  window.addEventListener('rt:open-jobs', openJobsDrawer)
  window.addEventListener('rt:toggle-jobs', toggleJobs)
  window.addEventListener('rt:project-not-found', missingProject)

  window.addEventListener('rt:model-changed', modelChanged)
  if (!projectId) window.addEventListener('rt:check-update', checkFromSettings)
  window.addEventListener('rt:job-summary', onJobSummary)
  if (projectId) return startEditor()
  stopLocaleSync = watchRuntimeLocale(reportLocaleError)
  heartbeatTimer = setInterval(heartbeat, 5000)
  // 首次路由的异步组件可能晚于会话返回，等重定向完成再分流。
  await Promise.all([session.refresh(), router.isReady()])
  if (!session.currentProject && route.path === '/overview') await router.replace('/projects')
  await projectsStore.refresh()
  await jobsStore.restore()
  // 首次设置结束前不向外部发起更新检查。
  try {
    const setup = await loadPreferences(reportLocaleError)
    if (!setup.completed) initialSetup.value = setup
    else if (setup.values.auto_check) void checkUpdate(true)
  } catch (e) { toastError(message, e) }
  // 中断任务只给一条汇总提示（不逐条弹窗；翻译类重发即自动跳过已完成部分）
  if (session.interruptedJobs > 0) {
    message.warning(
      `上次服务退出时有 ${session.interruptedJobs} 个任务未跑完，已标记为中断。`
      + tr('重新发起即可（已翻译的部分会自动跳过）'),
      { duration: 8000 })
  }
  if (initialSetup.value) {
    // 首次设置占用本次启动的提示位，避免与更新日志重叠。
    const wasNew = !initialSetup.value.existing
    if (wasNew && !appVersion.value) await heartbeat()
    if (wasNew && appVersion.value) {
      try { await api.put('/api/updates/changelog-shown', {version: appVersion.value}) } catch { /* 可重试 */ }
    }
    return
  }
  // 升级后首次启动：展示当前版本更新日志（未看过才弹；看完写回版本号）。
  // onMounted 没等首跳心跳，版本号可能未到——补一次 heartbeat 拿 /api/health
  try {
    if (!appVersion.value) await heartbeat()
    const { version: shown } = await api.get<{ version: string }>(
      '/api/updates/changelog-shown')
    const cur = appVersion.value
    const sec = cur ? changelogSection(cur) : null
    // 全新安装优先展示项目库，后续版本仍正常提示更新日志。
    if (!shown && !projectsStore.list.length && !session.hasTranslator && sec) {
      await api.put('/api/updates/changelog-shown', { version: cur })
    } else if (sec && shown !== cur) {
      changelogVersion.value = cur
      changelogHtml.value = renderMd(sec)
      changelogVisible.value = true
    }
  } catch { /* 检查失败静默，不影响启动 */ }
})

onUnmounted(() => {
  stopLocaleSync?.()
  window.removeEventListener('rt:model-changed', modelChanged)
  if (!projectId) window.removeEventListener('rt:check-update', checkFromSettings)
  restartDisposed = true
  clearInterval(heartbeatTimer)
  window.removeEventListener('rt:job-summary', onJobSummary)
  window.removeEventListener('keydown', onDrawerKeydown)
  window.removeEventListener('rt:open-jobs', openJobsDrawer)
  window.removeEventListener('rt:toggle-jobs', toggleJobs)
  window.removeEventListener('rt:project-not-found', missingProject)
})
</script>

<template>
  <TargetPromptConfirm />
  <div class="app-shell" :class="{ 'app-shell--collapsed': siderCollapsed, 'app-shell--home': !projectPage }">
    <!-- 侧栏：品牌 + 导航；可折叠为纯图标 -->
    <aside class="app-sider">
      <div class="sider-brand">
        <svg class="sider-logo" viewBox="0 0 128 128" fill="none" aria-hidden="true">
          <rect x="4" y="4" width="120" height="120" rx="26" fill="#2563EB" />
          <path d="M62 63H78.5L96 96H79.5L62 63Z" fill="#93C5FD" />
          <path d="M36 32H69C82.8 32 92 40.2 92 52.5C92 63.6 84.5 71 72.5 72.5H51V96H36V32ZM51 44.5V60H67.5C73.4 60 77 57 77 52.3C77 47.5 73.4 44.5 67.5 44.5H51Z" fill="#FFFFFF" />
        </svg>
        <span v-show="!siderCollapsed" class="sider-name">{{ tr('Ren\'Py 翻译工具') }}</span>
      </div>
      <div class="sider-menu">
        <n-menu
          :value="activeKey" :options="menuOptions"
          :collapsed="siderCollapsed" :collapsed-width="64" :collapsed-icon-size="20"
          @update:value="onMenu"
        />
      </div>
      <!-- 折叠开关放底部：折叠态品牌区只留居中的 logo，不再挤两个控件 -->
      <div class="sider-foot">
        <n-button quaternary size="small" class="sider-toggle"
                  :title="siderCollapsed ? tr('展开侧栏') : tr('收起侧栏')" @click="toggleSider">
          <template #icon>
            <n-icon><chevron-forward-outline v-if="siderCollapsed" /><chevron-back-outline v-else /></n-icon>
          </template>
          <template v-if="!siderCollapsed">{{ tr('收起侧栏') }}</template>
        </n-button>
      </div>
    </aside>

    <!-- 顶栏：项目上下文 + 进度 + 全局动作 -->
    <header v-if="projectPage" class="app-header">
      <n-dropdown trigger="click" :options="projectMenuOptions" @select="onProjectMenuSelect" @update:show="projectMenuVisible">
        <n-button size="small" class="project-btn">
          <template #icon><n-icon><folder-open-outline /></n-icon></template>
          <n-ellipsis style="max-width: 220px">
            {{ session.currentProject || tr('选择项目') }}
          </n-ellipsis>
          <n-icon style="margin-left: 4px; opacity: 0.6"><chevron-down-outline /></n-icon>
        </n-button>
      </n-dropdown>
      <div v-if="progressItems.length" class="header-progress">
        <button v-for="it in progressItems" :key="it.to" class="progress-chip"
                :title="`${it.label} ${it.done}/${it.total}`" @click="router.push(it.to)">
          <span class="progress-chip__label">{{ it.label }}</span>
          <span class="progress-chip__num">{{ it.done }}/{{ it.total }}</span>
          <span class="progress-chip__bar"><i :style="{ width: progressPct(it) }" /></span>
        </button>
      </div>
      <n-tag v-if="session.currentProject && !session.hasTranslator" size="small" type="warning"
             class="header-warn" @click="router.push('/settings?new=1')">
        {{ tr('未配置模型 · 去配置') }}
      </n-tag>
      <span style="flex: 1" />
      <!-- 铃铛：入口常驻（才能被学会），徽标=等待确认/失败数 -->
      <n-badge :value="bellBadge" :max="99" :show="bellBadge > 0" :type="bellType">
        <n-button size="small" quaternary :render-icon="renderIcon(NotificationsOutline)"
                  @click="openJobsDrawer">{{ tr('任务中心') }}</n-button>
      </n-badge>
    </header>

    <!-- 内容区：每页 PageShell 自带滚动区；这里不滚动 -->
    <main class="app-main">
      <div v-if="runningJob" class="app-progress" :title="runningSummary">
        <div class="app-progress__bar" :style="{ width: activeProgress(runningJob.progress) }" />
      </div>
      <!-- keep-alive 全页面：切走保留页码/筛选/滚动位置，返回时按当前查询
           后台刷新（usePageScroll）；key=path+项目+epoch 保证 /strings 与
           /dialogue 各自实例、切项目重挂载；max 限制缓存内存增长 -->
      <n-button v-if="sessionFailed" @click="startEditor">{{ tr('重试') }}</n-button>
      <router-view v-if="!projectId || session.loaded" v-slot="{ Component }">
        <keep-alive :max="12">
          <component :is="Component" :key="pageInstanceKey" />
        </keep-alive>
      </router-view>
    </main>

    <!-- 状态栏：全局「现在正在发生什么」（详情进任务中心）；流内一行，不压内容 -->
    <footer class="app-statusbar">
      <n-space align="center" size="small" :wrap="false">
        <template v-if="waitingJobs.length">
          <n-button size="tiny" quaternary type="warning" :render-icon="renderIcon(WarningOutline)"
                    @click="openFirstWaiting">
            {{ waitingJobs.length }} {{ tr('个任务等待确认') }}
          </n-button>
        </template>
        <n-button v-else-if="jobsStore.startingCount" size="tiny" quaternary type="info"
                  @click="preparationHidden = false">{{ tr('任务准备中') }}</n-button>
        <template v-else-if="activeCount">
          <n-tag size="tiny" type="info">{{ activeCount }} {{ tr('进行中') }}</n-tag>
          <n-text depth="3" class="rt-fs12">{{ runningSummary || tr('后台运行中') }}</n-text>
        </template>
        <template v-else>
          <n-text depth="3" class="rt-fs12">{{ tr('就绪') }}</n-text>
        </template>
        <n-button v-if="failedInView.length" size="tiny" quaternary class="rt-error"
                  @click="openJobsDrawer">
          {{ failedInView.length }} {{ tr('个任务失败') }}
        </n-button>
        <n-button v-if="session.interruptedJobs" size="tiny" quaternary class="rt-warning"
                  @click="openJobsDrawer">
          {{ session.interruptedJobs }} {{ tr('个任务被中断') }}
        </n-button>
      </n-space>
      <span style="flex: 1" />
      <draft-status />
      <n-text v-if="appVersion" depth="3" class="rt-fs12">v{{ appVersion }}</n-text>
      <template v-if="projectPage">
        <n-text depth="3" class="rt-fs12">Ctrl+J</n-text>
        <n-button size="tiny" quaternary @click="openJobsDrawer">{{ tr('任务中心') }}</n-button>
      </template>
    </footer>
  </div>

  <!-- 抽屉及遮罩只占项目内容区。主页任务统一进入侧栏对应的页面。 -->
  <jobs-drawer v-if="projectPage" v-model:show="jobsDrawerOpen" to=".app-main" />

  <!-- 自动重启遮罩（迁移后清理占用文件）：服务恢复后自动刷新页面 -->
  <n-modal class="rt-modal-compact rt-detail-modal" :show="restarting" preset="card" :title="tr('正在重启服务')"
           :mask-closable="false" :closable="false" :close-on-esc="false">
    <n-space vertical>
      <span class="rt-fs13 rt-t2">
        {{ tr('为释放被占用的文件并完成迁移清理，服务正在自动重启。') }}<br>
        {{ tr('恢复后页面会自动刷新，请稍候...') }}
      </span>
    </n-space>
  </n-modal>

  <!-- 服务停止遮罩（浏览器模式；GUI 窗口由看门狗自动关闭） -->
  <n-modal class="rt-modal-compact rt-detail-modal" :show="serverDown && !restarting" preset="card" :title="tr('服务已停止')"
           :mask-closable="false" :closable="false" :close-on-esc="false">
    <n-space vertical>
      <span class="rt-fs13 rt-t2">
        {{ tr('后台服务已退出，可能的原因是在托盘菜单中执行了退出操作。请点击下方按钮重新连接；若仍无法连接，请重新启动本工具。') }}
      </span>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button type="primary" @click="heartbeat">{{ tr('重新连接') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 更新可用弹窗（手动/自动检查命中；下载在 GitHub Release 页） -->
  <n-modal class="rt-modal-compact rt-detail-modal" :mask-closable="false" v-model:show="updateVisible" preset="card" :title="tr('发现新版本')">
    <n-space vertical size="medium">
      <n-text>{{ tr('当前版本 v') }}{{ updateInfo?.current }}{{ tr('，最新版本') }} {{ updateInfo?.latest }}</n-text>
      <n-text depth="3" style="font-size: 12px">
        {{ tr('前往 GitHub Release 下载最新安装包，直接安装即可沿用原路径与数据。') }}
      </n-text>
      <div v-if="updateInfo?.notes">
        <div style="font-weight: 600; margin: 8px 0 4px">{{ tr('更新说明') }}</div>
        <div class="modal-scroll rt-fs13 rt-t2" style="white-space: pre-line">
          {{ updateInfo.notes }}
        </div>
      </div>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button @click="updateVisible = false">{{ tr('稍后再说') }}</n-button>
        <n-button type="primary" @click="gotoDownload">{{ tr('前往下载') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 升级后首次启动：更新日志（内容与 CHANGELOG.md 同源，构建时打包） -->
  <n-modal class="rt-modal-compact rt-detail-modal" :mask-closable="false" v-model:show="changelogVisible" preset="card"
           :title="`${tr('更新日志 v')}${changelogVersion}`">
    <div class="modal-scroll rt-fs13 rt-t2" v-html="changelogHtml" />
    <template #footer>
      <n-space justify="end">
        <n-button type="primary" @click="dismissChangelog">{{ tr('知道了') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <n-modal class="rt-modal-compact rt-detail-modal" :show="portNotices.length > 0 && !initialSetup && !homeNoticeVisible && !changelogVisible && !updateVisible"
           preset="card" :title="tr('端口已更换')"
           :mask-closable="false" @update:show="portNotices = []">
    <n-space vertical size="large">
      <div v-for="notice in portNotices" :key="notice.address">
        <n-text strong>{{ notice.local ? tr('本机服务') : tr('局域网服务') }}</n-text>
        <div>{{ tr('端口 {port} 不可用，已自动改用 {actual}。')
          .replace('{port}', String(notice.port)).replace('{actual}', String(notice.actual_port)) }}</div>
        <n-space align="center">
          <code dir="ltr">{{ notice.address }}</code>
          <n-button size="small" @click="copyWithFeedback(message, notice.address)">{{ tr('复制') }}</n-button>
        </n-space>
      </div>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button type="primary" @click="portNotices = []">{{ tr('知道了') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 数据根失效/重建警告（启动器自愈后的应用内提示，替代外置崩溃框） -->
  <n-modal class="rt-modal-compact rt-detail-modal" :mask-closable="false" v-model:show="homeNoticeVisible" preset="card"
           :title="homeNotice?.title">
    <n-text depth="2" style="white-space: pre-line">{{ homeNotice?.body }}</n-text>
    <template #footer>
      <n-space justify="end">
        <n-button type="primary" @click="homeNoticeVisible = false">{{ tr('知道了') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- NModal 会将首个子节点用作下拉菜单的挂载点。异步表单加载前是注释节点，
       因此始终提供一个同步、稳定的 DOM 容器。 -->
  <n-modal v-if="initialSetup" :show="true" :mask-closable="false" :close-on-esc="false">
    <div role="dialog" aria-modal="true" :aria-label="tr('初始设置')" style="width:min(620px,96vw)">
      <preferences-form :setup="initialSetup" initial @done="finishSetup" />
    </div>
  </n-modal>
  <!-- 全局上传进度对话框（zip 传输阶段；顶栏任务列表点开） -->
  <upload-progress-dialog />

  <n-modal class="rt-modal-compact rt-detail-modal" :show="jobsStore.startingCount > 0 && !preparationHidden" preset="card" :title="tr('正在准备任务')"
           :mask-closable="false" :closable="false" :close-on-esc="false"
          >
    <n-space align="center" role="status">
      <n-spin size="small" />
      <n-text>{{ tr('正在确认任务范围，创建后将显示实时进度。') }}</n-text>
    </n-space>
    <template #footer>
      <n-space justify="end">
        <n-button @click="preparationHidden = true">{{ tr('收起进度') }}</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 全局任务进度对话框（刷新/切路由后自动重开） -->
  <job-progress-dialog v-for="j in dialogJobs" :key="j.id" :job="j">
    <template #question="{ question }">
      <translation-candidates
        v-if="question?.type === 'confirm' && Array.isArray(question.payload.candidates)"
        :key="question.question_id" :payload="question.payload"
        :disabled="j.cancelling || submitted.get(j) === question.question_id"
        @answer="answerConfirm(j, $event, question.question_id)"
      />
      <div v-else-if="question && question.type === 'confirm'" style="border-top: 1px solid var(--rt-border); padding-top: 12px">
        <template v-if="question.payload.translation_choice">
          <strong>{{ tr('发现已有译文') }}</strong>
          <p class="translation-explanation">{{ question.payload.translation_choice === 'update'
            ? tr('新版本中已有目标语言的译文。您可以导入这些译文，或删除游戏副本中的译本，重新翻译。项目中已保存的人工译文和原游戏不受影响。')
            : tr('游戏中已有目标语言的译文。您可以导入这些译文，继续翻译剩余内容，也可以删除游戏副本中的译本，从头翻译。原游戏不受影响。') }}</p>
        </template>
        <template v-else-if="Array.isArray(question.payload.other_layers)">
          <strong>{{ tr('发现已有译文') }}</strong>
          <p class="translation-explanation">{{ question.payload.has_target === false
            ? tr('游戏和本项目使用的语言标识不同。继续后，已有译文会保留在游戏副本中，但不会导入本项目。')
            : tr('游戏中的部分译文使用了不同的语言标识。这些译文会保留在游戏副本中，但不会导入本项目。') }}</p>
          <details class="translation-identifiers rt-fs13 rt-t2">
            <summary>{{ tr('查看语言标识') }}</summary>
            <div>{{ tr('本项目使用的标识') }} <bdi>{{ question.payload.target_layer }}</bdi></div>
            <div>{{ tr('不会导入的译文标识') }} <bdi>{{ question.payload.other_layers.join('、') }}</bdi></div>
          </details>
        </template>
        <template v-else>
          <div style="font-weight: 600; margin-bottom: 6px">{{ question.payload.title }}</div>
          <div class="rt-fs13 rt-t2" style="white-space: pre-line">{{ question.payload.body }}</div>
        </template>
        <n-space justify="end" style="margin-top: 10px">
          <!-- 官中三动作：keep_label 存在时展示 取消/保留/删除 -->
          <template v-if="question.payload.keep_label">
            <n-button size="small" @click="answerConfirm(j, 'cancel')">{{ tr('取消') }}</n-button>
            <n-button size="small" type="primary" @click="answerConfirm(j, 'keep')">
              {{ question.payload.translation_choice ? tr('导入已有译文')
                : question.payload.other_layers ? tr('保留译文并继续') : question.payload.keep_label }}
            </n-button>
            <n-button v-if="!question.payload.other_layers" size="small" type="error" @click="answerConfirm(j, 'delete')">
              {{ question.payload.translation_choice ? tr('删除译本并重新翻译') : tr('删除译本') }}
            </n-button>
          </template>
          <template v-else>
            <n-button size="small" @click="answerConfirm(j, false)">{{ tr('取消') }}</n-button>
            <n-button size="small" type="error" @click="answerConfirm(j, true)">{{ tr('确认') }}</n-button>
          </template>
        </n-space>
      </div>
      <embedded-review-dialog
        v-else-if="question && question.type === 'embedded_review'"
        :job="j" :question="question"
      />
    </template>
  </job-progress-dialog>
</template>

<style scoped>
.translation-explanation { margin: 6px 0; }
.translation-identifiers { overflow-wrap: anywhere; }
.translation-identifiers summary { cursor: pointer; color: var(--rt-primary); }
.translation-identifiers bdi { margin-inline-start: 6px; color: var(--rt-text1); }

/* 外壳：侧栏占满三行；右侧自上而下是顶栏 / 内容区 / 状态栏。
   全部在流内，没有 fixed 叠放——状态栏不再需要内容区让位。 */
.app-shell {
  display: grid;
  grid-template-columns: var(--rt-sider-w) minmax(0, 1fr);
  grid-template-rows: var(--rt-header-h) minmax(0, 1fr) var(--rt-statusbar-h);
  grid-template-areas:
    'sider header'
    'sider main'
    'sider status';
  height: calc(100vh - var(--workspace-bar, 0px));
  background: var(--rt-surface0);
}
.app-shell--home {
  grid-template-rows: minmax(0, 1fr) var(--rt-statusbar-h);
  grid-template-areas: 'sider main' 'sider status';
}
.app-shell--collapsed {
  grid-template-columns: var(--rt-sider-collapsed-w) minmax(0, 1fr);
}

/* ---- 侧栏 ---- */
.app-sider {
  grid-area: sider;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--rt-surface1);
  border-right: 1px solid var(--rt-border);
}
.sider-brand {
  flex: none;
  height: var(--rt-header-h);
  display: flex;
  align-items: center;
  gap: var(--rt-space-2);
  padding: 0 var(--rt-space-3);
}
.sider-logo {
  flex: none;
  width: 28px;
  height: 28px;
  display: block;
}
.sider-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text1);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.app-shell--collapsed .sider-brand {
  justify-content: center;
  padding: 0;
}
.sider-menu {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  padding: var(--rt-space-2) 0;
}
.sider-foot {
  flex: none;
  display: flex;
  padding: var(--rt-space-2);
  border-top: 1px solid var(--rt-border);
}
.sider-toggle { flex: 1; }
.app-shell--collapsed .sider-toggle { flex: none; margin: 0 auto; }

/* 折叠态修正：naive 按 (折叠宽-图标宽)/2 算左内边距，分组内的项还会再加一层
   缩进（indent/2），图标因此偏右 16px，窄侧栏里会被裁掉。改为整行居中。 */
.app-sider :deep(.n-menu--collapsed .n-menu-item-content) {
  display: flex;
  justify-content: center;
  padding-left: 0 !important;
  padding-right: 0 !important;
}
.app-sider :deep(.n-menu--collapsed .n-menu-item-content__icon) {
  margin-right: 0 !important;
}
.app-sider :deep(.n-menu--collapsed .n-menu-item-content-header),
.app-sider :deep(.n-menu--collapsed .n-menu-item-content__extra) {
  display: none;
}
/* 分组标题在折叠态改成分隔线（保留分组感，不占一整行文字） */
.app-sider :deep(.n-menu--collapsed .n-menu-item-group-title) {
  height: 1px;
  margin: var(--rt-space-2) 14px;
  padding: 0 !important;
  font-size: 0;
  background: var(--rt-border);
  overflow: hidden;
}

/* ---- 顶栏 ---- */
.app-header {
  grid-area: header;
  display: flex;
  align-items: center;
  gap: var(--rt-space-3);
  min-width: 0;
  padding: 0 var(--rt-space-6);
  background: var(--rt-surface0);
  border-bottom: 1px solid var(--rt-border);
}
.project-btn { flex: none; max-width: 300px; }
.header-progress {
  display: flex;
  align-items: center;
  gap: var(--rt-space-4);
  min-width: 0;
  overflow: hidden;
}
.progress-chip {
  appearance: none;
  border: 0;
  background: none;
  padding: 4px 6px;
  margin: 0;
  border-radius: var(--rt-radius-md);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font: inherit;
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
  white-space: nowrap;
  cursor: pointer;
}
.progress-chip:hover { background: var(--rt-surface3); }
.progress-chip__num {
  color: var(--rt-text2);
  font-variant-numeric: tabular-nums;
}
.progress-chip:hover .progress-chip__num { color: var(--rt-text1); }
.progress-chip__bar {
  width: 44px;
  height: 4px;
  border-radius: 2px;
  background: var(--rt-surface3);
  overflow: hidden;
}
.progress-chip__bar i {
  display: block;
  height: 100%;
  border-radius: 2px;
  background: var(--rt-primary);
}
.header-warn { flex: none; cursor: pointer; }

/* ---- 内容区 ---- */
.app-main {
  grid-area: main;
  position: relative;
  isolation: isolate;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}
/* 有任务在跑时内容区顶部的全局进度线 */
.app-progress {
  overflow: hidden;
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 2px;
  z-index: var(--rt-z-header);
}
.app-progress__bar {
  height: 100%;
  background: var(--rt-primary);
  transition: width 0.3s ease;
}

/* ---- 状态栏 ---- */
.app-statusbar {
  grid-area: status;
  display: flex;
  align-items: center;
  gap: var(--rt-space-2);
  min-width: 0;
  padding: 0 var(--rt-space-4);
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
  background: var(--rt-surface1);
  border-top: 1px solid var(--rt-border);
}
</style>
