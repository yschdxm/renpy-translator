<script lang="ts">
// 建项/更新成功的收尾全局只做一次：外壳会缓存多个本页面实例（见 usePageActivation）
const handledJobs = new Set<string>()
</script>

<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
import { computed, onActivated, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton, NCard, NEmpty, NInput, NInputGroup, NModal,
  NRadioButton, NRadioGroup, NSelect, NSpace, NTag, NText,
  useMessage,
} from 'naive-ui'
import { useSessionStore } from '../stores/session'
import { useProjectsStore, type ProjectItem } from '../stores/projects'
import { useJobsStore } from '../stores/jobs'
import { useUploadsStore } from '../stores/uploads'
import { AddOutline, DownloadOutline } from '@vicons/ionicons5'
import { api, isUploadCancelled, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import { nativeReady, pickDirectory } from '../api/native'
import { newOperationId, type PackageSelection } from '../api/operationId'
import UploadHistory from '../components/UploadHistory.vue'
import FileDropSelect from '../components/FileDropSelect.vue'
import ProgressLine from '../components/ProgressLine.vue'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import { bytes, type Original, type Inventory, type Setup } from '../composables/preferences'
import { useTranslationTargets } from '../composables/useTranslationTargets'
import { defaultTarget, uiLocale, languageLabel } from '../i18n'
import type { TranslationTarget } from '../lib/languageSwitch'
import BackupChoice from '../components/BackupChoice.vue'
import UpdateReportDialog from '../components/UpdateReportDialog.vue'
import { usePageScroll } from '../composables/usePageScroll'
import { legacyDestination, handledLegacyDestination } from '../lib/workspaceNavigation'
import { draftProfile } from '../lib/workspaceDraft'
import { usePageActivation } from '../composables/pageActivation'


const message = useMessage()
const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const store = useProjectsStore()
const jobsStore = useJobsStore()
const uploadsStore = useUploadsStore()
const guiMode = ref(false)
const local = computed(() => !session.remote && ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname))

/** 各表单对话框当前对应的上传任务（内联进度 + 取消） */
function usePackageUpload(clearPaths: () => void) {
  const id = ref('')
  const selection = ref<PackageSelection>()
  const active = computed(() => uploadsStore.active(id.value))
  function detach() {
    uploadsStore.setDialogOpen(id.value, false)
    id.value = ''
    selection.value = undefined
  }
  function start(native: boolean) {
    const chosen = native ? selection.value : undefined
    const operation = chosen?.operationId ?? newOperationId()
    let attempted = false
    let rejected = false
    const validSelection = () => id.value === operation && selection.value === chosen && local.value
    id.value = operation
    return {
      operation,
      hasTicket: !!chosen,
      current: () => id.value === operation,
      async claim(paths: string[]) {
        if (!chosen) return
        if (!validSelection()) throw new Error(tr('文件选择已失效，请重新选择'))
        attempted = true
        const valid = await window.pywebview?.api.claim_package?.(chosen.ticket, operation, [...paths])
        if (!valid || !validSelection()) {
          rejected = true
          throw new Error(tr('文件选择已失效，请重新选择'))
        }
      },
      finish() {
        if (id.value !== operation) return
        id.value = ''
        // 成功后关闭表单会先 detach。失败或回包丢失时不能再次使用已尝试核销的票据。
        if (attempted && chosen && selection.value?.ticket === chosen.ticket) {
          clearPaths()
          selection.value = undefined
          if (!rejected) message.warning(tr('文件选择已失效，请重新选择'))
        }
      },
    }
  }
  return { active, selection, start, detach, busy: computed(() => !!id.value) }
}
const createTransfer = usePackageUpload(() => { createPaths.value = [] })
const updateTransfer = usePackageUpload(() => { updatePaths.value = [] })
const importTransfer = usePackageUpload(() => { importPaths.value = [] })
const { active: createUpload, selection: createSelection, busy: creating } = createTransfer
const { active: updateUpload, selection: updateSelection, busy: updating } = updateTransfer
const { active: importUpload, selection: importSelection, busy: importingLocal } = importTransfer

async function browseDir() {
  const dir = await pickDirectory()
  if (dir) createDir.value = dir
}

interface PackageInfo {
  file: string
  size: number
  mtime: string
}

const packages = ref<Record<string, PackageInfo[]>>({})

type ProjectRow = ProjectItem & { target?: TranslationTarget }

function targetLabel(target: TranslationTarget) {
  return uiLocale.value === 'zh-Hans' ? target.name : languageLabel(target.locale, target.native)
}
function projectTarget(p: ProjectItem): TranslationTarget | undefined {
  return (p as ProjectRow).target
}

// ---- 新建项目 ----
const createVisible = ref(false)
const createName = ref('')
const createMethod = ref<'path' | 'zip' | 'archive'>('path')
const createDir = ref('')
const createZip = ref<File | null>(null)
const createParts = ref<File[]>([])
const createPaths = ref<string[]>([])
const {
  targets: targetOptions, options: targetSelectOptions, loading: targetLoading,
  failed: targetError, load: loadTargets,
} = useTranslationTargets()
// 直接进入建项路由时，启动偏好可能晚于弹窗。手选后只使用本次选择。
const targetOverride = ref<string>()
const createTargetLocale = computed({
  get: () => targetOverride.value ?? defaultTarget.value,
  set: (locale: string) => { targetOverride.value = locale },
})

const selectedTarget = computed(() =>
  targetOptions.value.find(t => t.locale === createTargetLocale.value),
)
function includeTargetLocale(): boolean {
  return targetOptions.value.length > 0 || createTargetLocale.value !== 'zh-Hans'
}

const backup = ref(false)
const versionLabel = ref('')
const original = ref<Original>()
const loadingSource = ref(false)
const estimate = ref('')
let sourceRequest = 0
async function loadSource(name = '', id = '') {
  const seq = ++sourceRequest
  original.value = undefined
  versionLabel.value = ''
  loadingSource.value = true
  backup.value = false
  try {
    const setup = await api.get<Setup>('/api/preferences')
    if (seq !== sourceRequest) return
    backup.value = setup.values.backup
    if (name || id) {
      const data = await api.get<Inventory>('/api/backups')
      if (seq !== sourceRequest) return
      const row = data.items.find(r => id ? r.id === id : r.current.includes(name))
      if (row && !row.missing && row.verified !== false) {
        original.value = row
        if (name) updateMethod.value = 'archive'
        else createMethod.value = 'archive'
      } else if (row || id) message.warning(tr('原游戏备份不可用，请重新选择游戏来源'))
    }
  } catch (e) { toastError(message,e) }
  finally { if (seq === sourceRequest) loadingSource.value = false }
}

function openCreate(id = '') {
  createTransfer.detach()
  targetOverride.value = undefined
  void loadSource('', id)
  void loadTargets()
  createName.value = ''
  createDir.value = ''
  createZip.value = null
  createParts.value = []
  createPaths.value = []
  createMethod.value = local.value ? 'path' : 'zip'
  createVisible.value = true
}

async function submitCreate() {
  if (createUpload.value || creating.value || targetLoading.value || loadingSource.value) return
  if (!createName.value.trim()) {
    message.warning(tr('请填写项目名称'))
    return
  }
  const request = createTransfer.start(createMethod.value === 'zip' && !!createPaths.value.length)
  try {
    let jobId: string
    if (createMethod.value === 'archive' && original.value) {
      const backupId = original.value.id
      const payload: Record<string, unknown> = {
        name: createName.value,
        backup_id: backupId,
      }
      if (includeTargetLocale()) payload.target_locale = createTargetLocale.value
      const data = await jobsStore.prepare(() => api.post<{job_id:string}>('/api/projects/create', payload))
      jobId = data.job_id
    } else if (local.value && (createMethod.value === 'path' || (createMethod.value === 'zip' && createPaths.value.length))) {
      const packageSelected = createMethod.value === 'zip'
      if (!packageSelected && !createDir.value.trim()) {
        message.warning(tr('请填写游戏目录'))
        return
      }
      const payload: Record<string, unknown> = {
        name: createName.value,
        ...(packageSelected ? { game_files: createPaths.value } : { game_dir: createDir.value }),
        backup: backup.value,
        version: versionLabel.value,
      }
      if (includeTargetLocale()) payload.target_locale = createTargetLocale.value
      const data = await jobsStore.prepare(async () => {
        if (packageSelected && request.hasTicket) {
          await request.claim(createPaths.value)
          return api.post<{ job_id: string }>('/api/projects/create', payload, request.operation)
        }
        return api.post<{ job_id: string }>('/api/projects/create', payload)
      })
      jobId = data.job_id
    } else {
      if (!createZip.value) {
        message.warning(tr('请先选择 zip 文件'))
        return
      }
      // 大 zip 上传是主要等待段：任务化——对话框内联进度，关闭对话框
      // 不中断（转顶栏后台任务列表），可随时取消
      const form = new FormData()
      form.append('name', createName.value)
      form.append('file', createZip.value)
      for (const part of createParts.value) form.append('companions', part)
      form.append('backup', String(backup.value))
      form.append('version', versionLabel.value)
      if (includeTargetLocale()) form.append('target_locale', createTargetLocale.value)
      const data = await uploadsStore.upload<{ job_id: string }>(
        'create', `${tr('上传 ')}${createZip.value.name}${tr('（新建项目）')}`,
        '/api/projects/create-zip', form, request.operation)
      jobId = data.job_id
    }
    if (request.current()) createVisible.value = false
    jobsStore.track(jobId)
  } catch (e) {
    if (isUploadCancelled(e)) return // 用户取消，无需报错
    toastError(message, e)
  } finally {
    request.finish()
  }
}

// ---- 导入项目 ----
const importVisible = ref(false)
const importName = ref('')
const importZip = ref<File | null>(null)
const importPaths = ref<string[]>([])

// ---- 更新版本 ----
const updateVisible = ref(false)
type Target = Pick<ProjectItem, 'project_id' | 'generation'>
function targetQuery(p: Target) {
  if (!p.project_id || !p.generation) return ''
  return '?' + new URLSearchParams({ project_id: p.project_id, generation: String(p.generation) })
}
const updateName = ref('')
const updateGuard = ref('')
const updateTarget = ref<Target>()
const updatePurpose = ref<'upgrade' | 'repair'>('upgrade')
const updateMethod = ref<'path' | 'zip' | 'archive'>('path')
const updateDir = ref('')
const previousDir = ref('')
const updateZip = ref<File | null>(null)
const updateParts = ref<File[]>([])
const updatePaths = ref<string[]>([])
const reportVisible = ref(false)
const reportName = ref('')
const reportTarget = ref<Target>()

// 对话框开合 ⇄ 上传任务可见性：开着内联展示，关了转顶栏「后台任务」列表
watch(createVisible, v => { if (!v) createTransfer.detach() }, { flush: 'sync' })
watch(updateVisible, v => { if (!v) updateTransfer.detach() }, { flush: 'sync' })
watch(importVisible, (v) => {
  if (!v) {
    importTransfer.detach()
    importPaths.value = []
    importZip.value = null
  }
}, { flush: 'sync' })

// 外壳按「路径 + 当前项目 + 切换计数」缓存本页实例，keep-alive 不停掉缓存
// 实例的监听：路由触发的弹窗与任务刷新只在激活时响应，停用时关掉弹窗
// （弹窗渲染在 body 下，不随实例 DOM 一起被摘掉）
const { isActive } = usePageActivation(() => {
  createVisible.value = false
  updateVisible.value = false
  importVisible.value = false
  editVersion++
  editVisible.value = false
  reportVisible.value = false
})

let maintenanceIntent = 0
async function openProjectUpdate(p: ProjectItem, purpose: 'upgrade' | 'repair') {
  const intent = ++maintenanceIntent
  const prepare = window.rtWorkspace?.prepareMaintenance
  if (prepare) {
    try {
      if (!await prepare(p.name, p.project_id, p.generation) || intent !== maintenanceIntent || !isActive.value) return
    } catch (error) { toastError(message, error); return }
  }
  updateTransfer.detach()
  void loadSource(purpose === 'repair' ? p.name : '')
  previousDir.value = purpose === 'repair' ? p.game_dir : ''
  updateName.value = p.name
  updateGuard.value = targetQuery(p)
  updateTarget.value = {project_id:p.project_id, generation:p.generation}
  updatePurpose.value = purpose
  updateDir.value = ''
  updateZip.value = null
  updateParts.value = []
  updatePaths.value = []
  updateMethod.value = local.value ? 'path' : 'zip'
  updateVisible.value = true
}

function openUpdate(p: ProjectItem) {
  openProjectUpdate(p, 'upgrade')
}

function openRepair(p: ProjectItem) {
  openProjectUpdate(p, 'repair')
}

function openReport(name: string, expected: Target) {
  reportTarget.value = expected
  reportName.value = name
  reportVisible.value = true
}

async function browseUpdateDir() {
  const dir = await pickDirectory()
  if (dir) updateDir.value = dir
}

async function submitUpdate() {
  if (updating.value || loadingSource.value) return
  const method = updateMethod.value
  const paths = [...updatePaths.value]
  const request = updateTransfer.start(method === 'zip' && !!paths.length)
  // 维护预检和原生核销都可能等待用户操作。即使切换后又切回，也需重新确认提交。
  let changed = false
  const stop = watch(
    [updateMethod, updateDir, updatePaths, updateSelection, updateZip, updateParts,
      backup, versionLabel, local, updateTarget, () => original.value?.id],
    () => { changed = true },
    { flush: 'sync', deep: true, once: true },
  )
  try {
    let jobId: string
    const prepare = window.rtWorkspace?.prepareMaintenance
    if (prepare && !await prepare(updateName.value, updateTarget.value?.project_id, updateTarget.value?.generation)) return
    if (!request.current() || !isActive.value) return
    if (changed) { message.warning(tr('已取消') + ' · ' + tr('重试')); return }
    const encName = encodeURIComponent(updateName.value)
    if (method === 'archive' && original.value) {
      const backupId = original.value.id
      const data = await jobsStore.prepare(() => api.post<{job_id:string}>(
        `/api/projects/${encName}/update${updateGuard.value}`, {backup_id: backupId}))
      jobId = data.job_id
    } else if (local.value && (method === 'path' || (method === 'zip' && paths.length))) {
      const packageSelected = method === 'zip'
      if (!packageSelected && !updateDir.value.trim()) {
        message.warning(updatePurpose.value === 'repair'
          ? tr('请选择原始游戏目录') : tr('请填写新版本游戏目录'))
        return
      }
      const url = `/api/projects/${encName}/update${updateGuard.value}`
      const payload = { ...(packageSelected ? { game_files: paths } : { game_dir: updateDir.value }),
        backup: backup.value, version: versionLabel.value }
      const data = await jobsStore.prepare(async () => {
        if (packageSelected && request.hasTicket) {
          await request.claim(paths)
          // 已核销的票据由 finish 清理并提示重选，不能继续提交旧请求。
          if (changed || !request.current() || !isActive.value) return
          return api.post<{ job_id: string }>(url, payload, request.operation)
        }
        return api.post<{ job_id: string }>(url, payload)
      })
      if (!data) return
      jobId = data.job_id
    } else {
      if (!updateZip.value) {
        message.warning(updatePurpose.value === 'repair'
          ? tr('请先选择原始游戏 zip 文件') : tr('请先选择 zip 文件'))
        return
      }
      const form = new FormData()
      form.append('file', updateZip.value)
      for (const part of updateParts.value) form.append('companions', part)
      form.append('backup', String(backup.value))
      form.append('version', versionLabel.value)
      const actionLabel = updatePurpose.value === 'repair' ? tr('修复项目') : tr('更新版本')
      const data = await uploadsStore.upload<{ job_id: string }>(
        'update', `${tr('上传 ')}${updateZip.value.name}（${actionLabel}）`,
        `/api/projects/${encName}/update-zip${updateGuard.value}`, form, request.operation)
      jobId = data.job_id
    }
    if (request.current()) updateVisible.value = false
    jobsStore.track(jobId)
  } catch (e) {
    if (isUploadCancelled(e)) return // 用户取消，无需报错
    toastError(message, e)
  } finally { stop(); request.finish() }
}

async function submitImport() {
  if (importingLocal.value || importUpload.value) return
  if (local.value && importPaths.value.length) {
    const request = importTransfer.start(true)
    try {
      const form = new FormData()
      form.append('name', importName.value)
      form.append('local_file', importPaths.value[0])
      const data = await jobsStore.prepare(async () => {
        if (request.hasTicket) {
          await request.claim(importPaths.value)
          return api.postForm<{ job_id: string }>('/api/projects/import', form, request.operation)
        }
        return api.postForm<{ job_id: string }>('/api/projects/import', form)
      })
      if (request.current()) importVisible.value = false
      jobsStore.track(data.job_id)
    } catch (e) { toastError(message, e) }
    finally { request.finish() }
    return
  }
  if (!importZip.value) {
    message.warning(tr('请先选择 zip 文件'))
    return
  }
  const request = importTransfer.start(false)
  try {
    const form = new FormData()
    form.append('name', importName.value)
    form.append('file', importZip.value)
    const data = await uploadsStore.upload<{ job_id: string }>(
      'import', `${tr('上传 ')}${importZip.value.name}${tr('（导入项目）')}`,
      '/api/projects/import', form, request.operation)
    if (request.current()) importVisible.value = false
    jobsStore.track(data.job_id)
  } catch (e) {
    if (isUploadCancelled(e)) return // 用户取消，无需报错
    toastError(message, e)
  } finally { request.finish() }
}

// 项目类任务终结 → 刷新列表/会话/项目包；建项目成功 → 自动打开（对齐旧版）
// export.game 也会产生项目包（{项目名}-translated.zip），一并触发刷新。
// 只在实例激活时响应：缓存实例的监听也活着，重复刷新/提示/打开会叠加。
watch(
  () => [...jobsStore.jobs.values()]
    .filter((j) => j.kind.startsWith('project.') || j.kind === 'export.game')
    .map((j) => `${j.id}:${j.status}`).join(','),
  async () => {
    if (!isActive.value) return
    await store.refresh()
    await session.refresh()
    for (const p of store.list) await loadPackages(p.name)
    await handleTerminalJobs()
  })

/** 只接受发布回执。更新任务自身的 generation 仍是更新前的代次。 */
function publishedTarget(name: string, result: Record<string, unknown> | null) {
  const id = result?.project_id
  const generation = result?.generation
  if (typeof id !== 'string' || !id || typeof generation !== 'number' ||
      !Number.isSafeInteger(generation) || generation < 1) return
  if (store.list.some(p => p.name === name && p.project_id === id && p.generation === generation)) {
    return { project_id: id, generation }
  }
}

/** 建项/更新成功的收尾（handledJobs 模块级共享：多个缓存实例只处理一次） */
async function handleTerminalJobs() {
  if (!isActive.value || route.path !== '/projects') return
  for (const j of jobsStore.jobs.values()) {
    if (j.status !== 'succeeded' || handledJobs.has(j.id)) continue
    if (j.kind === 'project.create') {
      handledJobs.add(j.id)
      const name = (j.payload?.name as string) || ''
      if (name) {
        const success = `${tr('项目 "')}${name}${tr('" 创建成功！')}`
        const target = publishedTarget(name, j.result)
        // 新表单优先。后台完成时切换项目会让 KeepAlive 换掉正在填写的页面。
        if (!target || !window.rtWorkspace || route.query.dialog || route.query.original || route.query.repair ||
            createVisible.value || importVisible.value || updateVisible.value || editVisible.value ||
            jobsStore.activeJobs.some(job => job.kind !== 'embedded.auto')) {
          toastOk(message, success)
          continue
        }
        try {
          // 工作区同步从同一项目列表取得已核对的代次，打开会话时由服务端再校验。
          await window.rtWorkspace.open(name, '/overview', target.project_id)
          await store.refresh()
          toastOk(message, success)
        } catch (e) {
          toastError(message, e)
        }
      }
    } else if (j.kind === 'project.update') {
      // 版本更新成功 → 弹出更新报告（继承/新增/复核/失效统计）
      handledJobs.add(j.id)
      const name = (j.payload?.name as string) || ''
      const target = publishedTarget(name, j.result)
      if (target) openReport(name, target)
      else toastOk(message, tr('更新完成'))
    }
  }
}

// 页面不在前台时终结的项目任务，回到本页时补处理
onActivated(async () => {
  if ([...jobsStore.jobs.values()].some(j => j.status === 'succeeded' && !handledJobs.has(j.id)
      && (j.kind === 'project.create' || j.kind === 'project.update'))) await store.refresh()
  await handleTerminalJobs()
  for (const p of store.list) await loadPackages(p.name)
})

// ---- 重命名对话框 ----
const editVisible = ref(false)
const editOldName = ref('')
const editName = ref('')
const editGuard = ref('')

let editVersion = 0
const renaming = ref(false)
async function openEdit(p: ProjectItem) {
  if (renaming.value) return
  const ticket = ++editVersion
  try {
    const meta = await api.get<Target & { name: string }>(
      `/api/projects/${encodeURIComponent(p.name)}/meta`)
    if (ticket !== editVersion || !isActive.value) return
    if (p.project_id && (p.project_id !== meta.project_id || p.generation !== meta.generation)) {
      message.warning(tr('项目已变化，请打开原项目并核对范围'))
      return
    }
    editGuard.value = targetQuery(meta)
    editOldName.value = p.name
    editName.value = meta.name
    editVisible.value = true
  } catch (e) {
    toastError(message, e)
  }
}

async function saveEdit() {
  if (renaming.value || !editVisible.value) return
  renaming.value = true
  try {
    await api.patch(`/api/projects/${encodeURIComponent(editOldName.value)}${editGuard.value}`, {
      new_name: editName.value,
    })
    editVisible.value = false
    toastOk(message, tr('项目已重命名'))
    await session.refresh()
    await store.refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    renaming.value = false
  }
}

// ---- 操作 ----
async function openProject(p: ProjectItem) {
  try {
    if (window.rtWorkspace && p.project_id) {
      await window.rtWorkspace.open(p.name, legacyDestination(), p.project_id)
      handledLegacyDestination()
    } else {
      await session.open(p.name)
      await store.refresh()
    }
    toastOk(message, `${tr('已打开项目: ')}${p.name}`)
  } catch (e) {
    toastError(message, e)
  }
}

async function deleteProject(p: ProjectItem, retain = '') {
  try {
    const guard = targetQuery(p)
    const decision = retain ? (guard ? '&' : '?') + 'retain_drafts=' + encodeURIComponent(retain) : ''
    const data = await jobsStore.prepare(() => api.del<{ job_id: string }>(
      `/api/projects/${encodeURIComponent(p.name)}${guard}${decision}`))
    jobsStore.track(data.job_id)  // 进度/失败走任务对话框（含 traceback）
  } catch (e) {
    const error = e as { code?:string; detail?:string }
    if (!retain && error.code === 'DRAFTS_PRESENT' && error.detail) {
      if (window.confirm(tr('项目有未提交的草稿。删除项目并保留草稿？'))) await deleteProject(p, error.detail)
      return
    }
    toastError(message, e)
  }
}

async function exportDrafts() {
  try {
    const data = await api.post<{records: unknown[]}>('/api/home/drafts/archive', {profile:draftProfile()})
    if (!data.records.length) { message.info(tr('当前草稿为空')); return }
    const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:'application/json'}))
    const link = document.createElement('a')
    link.download = 'drafts.json'
    link.href = url
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 60000)
  } catch (e) { toastError(message, e) }
}

async function exportZip(p: ProjectItem) {
  try {
    const data = await jobsStore.prepare(() => api.post<{ job_id: string }>(
      `/api/projects/${encodeURIComponent(p.name)}/export-zip${targetQuery(p)}`))
    jobsStore.track(data.job_id)
  } catch (e) {
    toastError(message, e)
  }
}

const packageRequests = new Map<string, number>()
async function loadPackages(name: string) {
  const ticket = (packageRequests.get(name) ?? 0) + 1
  packageRequests.set(name, ticket)
  const list = await api.get<PackageInfo[]>(
    `/api/projects/${encodeURIComponent(name)}/packages`)
  if (ticket === packageRequests.get(name)) packages.value[name] = list
}

async function revealPackages(name: string) {
  try {
    await api.post(`/api/projects/${encodeURIComponent(name)}/packages/reveal`)
  } catch (e) {
    toastError(message, e)
  }
}

const repairQuery = computed(() => isActive.value && route.path === '/projects' &&
  route.query.repair !== undefined ? route.query : null)
const duplicateNames = ref<string[]>([])
watch(() => isActive.value && route.path === '/projects' ? store.list : null, async (list, _, onCleanup) => {
  if (!list) return
  let current = true
  onCleanup(() => { current = false })
  try {
    const result = await api.get<{duplicates:string[]}>('/api/projects/conflicts')
    if (current) duplicateNames.value = result.duplicates ?? []
  } catch (e) {
    if (current) toastError(message, e)
  }
})
async function loadCatalogPackages(projects: ProjectItem[]) {
  for (const p of projects) await loadPackages(p.name)
}
const failed = ref(false)
const catalogLoading = ref(false)
async function refreshCatalog() {
  if (catalogLoading.value) return
  catalogLoading.value = true
  try {
    await store.refresh()
    await loadCatalogPackages(store.list)
    failed.value = false
  } catch (e) {
    failed.value = true
    toastError(message, e)
  } finally { catalogLoading.value = false }
}
onMounted(async () => {
  const repairing = !!repairQuery.value
  guiMode.value = await nativeReady()
  if (!repairing) await refreshCatalog()
})
usePageScroll(() => { if (!repairQuery.value) return refreshCatalog() })

// 顶栏项目菜单的「新建/导入…」经 ?dialog=create|import 触发本页弹窗
watch(() => [isActive.value, route.path, route.query.dialog] as const, ([active, path, dialog]) => {
  if (!active || path !== '/projects') return
  if (dialog === 'create') openCreate()
  else if (dialog === 'import') importVisible.value = true
  else return
  const query = { ...route.query }
  delete query.dialog
  void router.replace({ query })
}, { immediate: true })

// 概览与备份入口都要核对新目录，不能用缓存里的同名项目补全旧链接。
watch(repairQuery, async (link, _, cleanup) => {
  if (!link) return
  let stale = false
  cleanup(() => { stale = true })
  const { repair, project_id, generation, ...query } = link
  try {
    const projects = await api.get<ProjectItem[]>('/api/projects')
    if (stale) return
    store.list = projects
    const project = projects.find(p => p.name === repair && p.project_id && p.project_id === project_id &&
      p.generation && Number.isSafeInteger(p.generation) && p.generation > 0 && String(p.generation) === generation)
    if (project) openRepair(project)
    else message.warning(tr('项目身份或版本已变化，请刷新项目列表'))
    void loadCatalogPackages(projects).catch(e => toastError(message, e))
  } catch (e) {
    if (!stale) toastError(message, e)
  } finally {
    if (!stale) void router.replace({ query })
  }
}, { immediate: true })

watch(() => [isActive.value, route.query.original] as const, ([active,id]) => {
  if (!active || route.path !== '/projects' || typeof id !== 'string') return
  openCreate(id)
  void router.replace({query:{}})
}, {immediate:true})

watch(() => {
  if (!backup.value || !(createVisible.value || updateVisible.value)) return ''
  const create = createVisible.value
  const method = create ? createMethod.value : updateMethod.value
  return method === 'path' ? (create ? createDir.value : updateDir.value).trim() : ''
}, (dir, _, cleanup) => {
  estimate.value = ''
  if (!dir) return
  let stale = false
  const timer = setTimeout(async () => {
    try {
      const data = await api.post<{size:number;free:number}>('/api/backups/estimate',{game_dir:dir})
      if (!stale) estimate.value = tr('预计额外占用 ') + bytes(data.size) + tr('，磁盘可用 ') + bytes(data.free)
        + (data.size > data.free ? tr('，空间不足') : '')
    } catch { if (!stale) estimate.value = tr('无法预估，请检查游戏路径和备份目录') }
  }, 450)
  cleanup(() => {stale = true; clearTimeout(timer)})
})

</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('项目管理')" help-section="3,12" />
        </template>
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)" @click="openCreate()">{{ tr('新建项目') }}</n-button>
          <n-button size="small" :render-icon="renderIcon(DownloadOutline)" @click="importVisible = true">{{ tr('导入项目') }}</n-button>
          <upload-history />
          <n-button v-if="draftProfile()" size="small" @click="exportDrafts">{{ tr('草稿') }} · {{ tr('导出') }}</n-button>
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="catalogLoading" @refresh="refreshCatalog" /></template>
      </page-toolbar>
    </template>

    <n-card v-if="duplicateNames.length" size="small" role="alert" style="margin-bottom: 10px">
      <n-text type="warning">{{ tr('项目标识重复，请重新导入副本') }}</n-text>
      <ul><li v-for="name in duplicateNames" :key="name">{{ name }}</li></ul>
    </n-card>
    <n-empty v-else-if="!catalogLoading && !failed && !store.list.length" :description="tr('暂无项目')" style="margin-top: 40px" />

    <n-card v-for="p in store.list" :key="p.name" size="small" style="margin-bottom: 10px">
      <n-space align="center" justify="space-between">
        <n-space align="center">
          <n-text strong style="font-size: 15px">{{ p.name }}</n-text>
          <n-tag v-if="p.is_current" size="small" type="success">{{ tr('当前项目') }}</n-tag>
          <n-tag v-if="projectTarget(p)" size="small" type="info" data-testid="project-target-tag">
            {{ tr('译成') }} {{ targetLabel(projectTarget(p)!) }}
          </n-tag>
          <n-tag v-if="p.sdk_version" size="small"
                 :type="p.sdk_exact === false ? 'warning' : 'default'">
            SDK {{ p.sdk_version }}{{ p.sdk_exact === false ? tr(' · 与游戏引擎版本不一致') : '' }}
          </n-tag>
        </n-space>
        <n-space>
          <n-button size="small" type="primary" :disabled="p.is_current" @click="openProject(p)">
            {{ tr('打开') }}
          </n-button>
          <n-button size="small" @click="openEdit(p)">{{ tr('重命名') }}</n-button>
          <n-button size="small" @click="openUpdate(p)">{{ tr('更新版本') }}</n-button>
          <n-button size="small" @click="openRepair(p)">{{ tr('修复项目') }}</n-button>
          <n-button size="small" @click="exportZip(p)">{{ tr('导出') }}</n-button>
          <PersistentConfirm @positive-click="deleteProject(p)">
            <template #trigger>
              <n-button size="small" type="error" quaternary>{{ tr('删除') }}</n-button>
            </template>
            {{ tr('确定删除项目「') }}{{ p.name }}{{ tr('」？此操作不可撤销。') }}
          </PersistentConfirm>
        </n-space>
      </n-space>

      <n-space align="center" style="margin-top: 8px">
        <progress-line
          :value="p.progress_percent / 100"
          style="width: 280px"
        />
        <n-text depth="3" class="rt-fs12">{{ p.progress_text }}</n-text>
      </n-space>

      <div style="margin-top: 8px">
        <n-button v-if="packages[p.name]?.length" size="small" quaternary @click="revealPackages(p.name)">
          {{ tr('打开导出目录（') }}{{ packages[p.name].length }} {{ tr('个包）') }}
        </n-button>
        <n-button size="small" quaternary @click="openReport(p.name, p)">{{ tr('更新报告') }}</n-button>
      </div>
    </n-card>

    <n-modal class="rt-modal-compact rt-form-modal" :mask-closable="false" v-model:show="editVisible" :closable="!renaming" :close-on-esc="!renaming" preset="card" :title="tr('重命名项目')">
      <n-input :disabled="renaming" v-model:value="editName" :placeholder="tr('项目名称')" />
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="renaming" @click="editVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="renaming" @click="saveEdit">{{ tr('保存') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <!-- 新建项目 -->
    <n-modal class="rt-modal-compact rt-form-modal" :mask-closable="false" v-model:show="createVisible" preset="card" :title="tr('新建项目')">
      <n-space vertical>
        <n-input v-model:value="createName" :placeholder="tr('项目名称')" />
        <div style="display: flex; align-items: center; gap: 8px">
          <label for="create-target-locale" style="flex: none; font-size: 13px">{{ tr('译成') }}</label>
          <n-select
            id="create-target-locale"
            v-model:value="createTargetLocale"
            filterable
            size="small"
            style="flex: 1; min-width: 0"
            data-testid="create-target-select"
            :loading="targetLoading"
            :options="targetSelectOptions"
            :disabled="creating || !!createUpload || targetLoading || targetError"
            :placeholder="tr('搜索或选择目标语言')"
          />
        </div>
        <n-text v-if="selectedTarget" depth="3" class="rt-fs12">
          {{ tr('目标：') }}{{ targetLabel(selectedTarget) }}（{{ selectedTarget.native }} · {{ selectedTarget.locale }}{{ tr('），写入层') }} {{ selectedTarget.layer }}{{ tr('，建项后固定不可修改。') }}
        </n-text>
        <n-text v-else-if="targetError" type="warning" class="rt-fs12">
          {{ tr('无法加载目标语言列表，本次将使用') }} {{ createTargetLocale }}。
          <n-button text type="primary" :disabled="creating || !!createUpload" @click="loadTargets">{{ tr('重试') }}</n-button>
        </n-text>
        <n-radio-group v-model:value="createMethod" size="small">
          <n-radio-button v-if="original" value="archive">{{ tr('原游戏备份') }}</n-radio-button>
          <n-radio-button v-if="local" value="path">{{ tr('路径输入') }}</n-radio-button>
          <n-radio-button value="zip">{{ tr('选择文件') }}</n-radio-button>
        </n-radio-group>
        <n-input-group v-if="createMethod === 'path'">
          <n-input
            v-model:value="createDir"
            :placeholder="tr('游戏目录（含 game/ 的上一级或游戏根目录）')"
          />
          <n-button v-if="guiMode" size="small" @click="browseDir">{{ tr('浏览…') }}</n-button>
        </n-input-group>
        <file-drop-select
          v-else-if="createVisible && createMethod === 'zip'" v-model:paths="createPaths" v-model:selection="createSelection" :local="local" :system-picker="session.localPicker"
          v-model="createZip" v-model:companions="createParts"
          accept=".zip,.apk,.obb,.xapk,.apks,.rpa"
          :placeholder="tr('点击或拖拽选择游戏 zip') + ' / APK (+ OBB / RPA) / XAPK / APKS'"
        />
        <backup-choice v-model:backup="backup" v-model:version="versionLabel" :loading="loadingSource"
                       :original="createMethod === 'archive' ? original : undefined"
                       :zip="createMethod === 'zip' ? createZip : null" :parts="createParts" :estimate="estimate" />
        <div v-if="createUpload">
          <n-space align="center" justify="space-between">
            <n-text depth="3" class="rt-fs12">
              {{ session.remote ? tr('正在上传项目包——关闭对话框不会中断') : tr('正在上传 zip（本地传输，大文件需等待）——关闭对话框不会中断') }}
              {{ createUpload.transfer }}
            </n-text>
            <n-button size="tiny" type="error" quaternary
                      @click="uploadsStore.cancel(createUpload.id)">{{ tr('取消上传') }}</n-button>
          </n-space>
          <progress-line :value="createUpload.pct" processing />
          <n-text depth="3" class="rt-fs12 rt-path-text">{{ tr('操作编号') }} · {{ createUpload.id }}</n-text>
        </div>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button @click="createVisible = false">
            {{ createUpload ? tr('关闭（后台继续）') : tr('取消') }}
          </n-button>
          <n-button type="primary" :loading="creating || !!createUpload" :disabled="loadingSource || targetLoading || creating || !!createUpload"
                    @click="submitCreate">{{ tr('创建') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <!-- 更新版本 / 修复项目：共用更新管线，来源说明按用途区分 -->
    <n-modal class="rt-modal-compact rt-form-modal" :mask-closable="false"
      v-model:show="updateVisible" preset="card"
      :title="`${updatePurpose === 'repair' ? tr('修复项目') : tr('更新版本')} — ${updateName}`"

    >
      <n-space vertical>
        <n-text v-if="updatePurpose === 'repair'" depth="3" class="rt-fs12">
          {{ original ? tr('已找到关联备份，可直接修复。') : tr('请提供同版本原游戏目录或 ZIP，没有原游戏可取消并继续翻译。') }}
          {{ tr('不要使用本工具导出的游戏。修复前自动备份项目，沿用译文、人名、术语和风格指南。') }}
        </n-text>
        <n-text v-else depth="3" class="rt-fs12">
          {{ tr('选择新版本游戏（目录或 zip）。现有译文、人名、术语、风格指南都会保留， 已翻译文本按原文自动继承，只有新增/改动的文本需要翻译。更新前会自动备份，可回滚。') }}
        </n-text>
        <n-radio-group v-model:value="updateMethod" size="small">
          <n-radio-button v-if="original" value="archive">{{ tr('原游戏备份') }}</n-radio-button>
          <n-radio-button v-if="local" value="path">{{ tr('路径输入') }}</n-radio-button>
          <n-radio-button value="zip">{{ tr('选择文件') }}</n-radio-button>
        </n-radio-group>
        <n-text v-if="previousDir && updateMethod === 'path'" depth="3" class="rt-fs12" style="overflow-wrap:anywhere">
          {{ tr('上次目录 ·') }} {{ previousDir }}
          <n-button text type="primary" @click="updateDir = previousDir">{{ tr('确认版本相同并填入') }}</n-button>
        </n-text>
        <n-input-group v-if="updateMethod === 'path'">
          <n-input
            v-model:value="updateDir"
            :placeholder="updatePurpose === 'repair'
              ? tr('原始游戏目录（含 game/ 的上一级或游戏根目录）')
              : tr('新版本游戏目录（含 game/ 的上一级或游戏根目录）')"
          />
          <n-button v-if="guiMode" size="small" @click="browseUpdateDir">{{ tr('浏览…') }}</n-button>
        </n-input-group>
        <file-drop-select
          v-else-if="updateVisible && updateMethod === 'zip'" v-model:paths="updatePaths" v-model:selection="updateSelection" :local="local" :system-picker="session.localPicker"
          v-model="updateZip" v-model:companions="updateParts"
          accept=".zip,.apk,.obb,.xapk,.apks,.rpa"
          :placeholder="(updatePurpose === 'repair'
            ? tr('点击或拖拽选择原始游戏 zip') : tr('点击或拖拽选择新版本 zip')) + ' / APK (+ OBB / RPA) / XAPK / APKS'"
        />
        <backup-choice v-model:backup="backup" v-model:version="versionLabel" :loading="loadingSource"
                       :original="updateMethod === 'archive' ? original : undefined"
                       :zip="updateMethod === 'zip' ? updateZip : null" :parts="updateParts" :estimate="estimate" />
        <div v-if="updateUpload">
          <n-space align="center" justify="space-between">
            <n-text depth="3" class="rt-fs12">
              {{ session.remote ? tr('正在上传项目包——关闭对话框不会中断') : tr('正在上传 zip（本地传输，大文件需等待）——关闭对话框不会中断') }}
              {{ updateUpload.transfer }}
            </n-text>
            <n-button size="tiny" type="error" quaternary
                      @click="uploadsStore.cancel(updateUpload.id)">{{ tr('取消上传') }}</n-button>
          </n-space>
          <progress-line :value="updateUpload.pct" processing />
          <n-text depth="3" class="rt-fs12 rt-path-text">{{ tr('操作编号') }} · {{ updateUpload.id }}</n-text>
        </div>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button @click="updateVisible = false">
            {{ updateUpload ? tr('关闭（后台继续）') : tr('取消') }}
          </n-button>
          <n-button type="primary" :loading="updating" :disabled="loadingSource || updating"
                    @click="submitUpdate">
            {{ updatePurpose === 'repair' ? tr('开始修复') : tr('开始更新') }}
          </n-button>
        </n-space>
      </template>
    </n-modal>

    <update-report-dialog v-model:show="reportVisible" :project-name="reportName"
                          :project-id="reportTarget?.project_id" :generation="reportTarget?.generation" />

    <!-- 导入项目 -->
    <n-modal class="rt-modal-compact rt-form-modal" :mask-closable="false" v-model:show="importVisible" preset="card" :title="tr('导入项目')">
      <n-space vertical>
        <n-input v-model:value="importName" :placeholder="tr('项目名称（留空则用包内名称）')" />
        <file-drop-select v-if="importVisible" v-model:paths="importPaths" v-model:selection="importSelection" :local="local" :system-picker="session.localPicker"
          v-model="importZip" accept=".zip"
          :placeholder="tr('点击或拖拽选择项目包 zip')"
        />
        <div v-if="importUpload">
          <n-space align="center" justify="space-between">
            <n-text depth="3" class="rt-fs12">
              {{ tr('正在上传项目包——关闭对话框不会中断') }}
              {{ importUpload.transfer }}
            </n-text>
            <n-button size="tiny" type="error" quaternary
                      @click="uploadsStore.cancel(importUpload.id)">{{ tr('取消上传') }}</n-button>
          </n-space>
          <progress-line :value="importUpload.pct" processing />
          <n-text depth="3" class="rt-fs12 rt-path-text">{{ tr('操作编号') }} · {{ importUpload.id }}</n-text>
        </div>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button @click="importVisible = false">
            {{ importUpload ? tr('关闭（后台继续）') : tr('取消') }}
          </n-button>
          <n-button type="primary" :loading="!!importUpload || importingLocal" :disabled="!!importUpload || importingLocal"
                    @click="submitImport">{{ tr('导入') }}</n-button>
        </n-space>
      </template>
    </n-modal>
  </page-shell>
</template>
