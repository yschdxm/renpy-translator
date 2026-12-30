<script setup lang="ts">
import QualityCheck from '../components/QualityCheck.vue'
import { tr } from '../i18n'
/** 人名翻译页：翻译+分析融合流程 */
import { computed, h, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton, NDataTable, NDropdown, NEmpty, NIcon, NInput, NModal,
  NSelect, NSpace, NSwitch, NTag, NText, useDialog, useMessage,
} from 'naive-ui'
import type { DropdownOption } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  ChevronDownOutline, DownloadOutline, EllipsisHorizontalOutline, LanguageOutline,
  RefreshOutline, ShareOutline,
} from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import NameReviewDialog from '../components/NameReviewDialog.vue'
import ExportTextsDialog from '../components/ExportTextsDialog.vue'
import ImportFromProjectDialog from '../components/ImportFromProjectDialog.vue'
import ImportTextsDialog from '../components/ImportTextsDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import ListSearch from '../components/ListSearch.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import Pager from '../components/Pager.vue'
import ContextHint from '../components/ContextHint.vue'
import { useInlineEdit } from '../composables/useInlineEdit'
import InlineDraftActions from '../components/InlineDraftActions.vue'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { projectId } from '../workspace'
import { useTranslationSelection } from '../composables/useTranslationSelection'
import { useJobTask } from '../composables/useJobTask'
import { usePageActivation } from '../composables/pageActivation'
import { usePageScroll } from '../composables/usePageScroll'
import { JOB_TERMINAL_STATUS, useJobsStore } from '../stores/jobs'
import { useSessionStore } from '../stores/session'
import { hasActiveTextSelection } from '../lib/textSelection'

const message = useMessage()
const router = useRouter()
const session = useSessionStore()
const dialog = useDialog()
const { runJob, isRunning, activeJobId } = useJobTask()
const jobs = useJobsStore()
const starting = ref(false)
const batchBusy = computed(() => starting.value || isRunning.value ||
  jobs.activeJobs.some(job => job.kind.startsWith('names.translate-all.')))

interface NameRow {
  id: number
  revision?: string
  keep_original: boolean
  variable: string
  original: string
  translated: string
  name_note?: boolean
  lines: number
  name_done: boolean
  analyzed: boolean
  /** dynamic=True（或由 kind 继承）：说话人名由运行时变量决定，导出不会汉化 */
  is_dynamic: boolean
  dynamic_source_var?: string
  has_hidden_state?: boolean
  has_player_input?: boolean
  /** 同一名字变量的其他取值（Spencer / Apollo / Solomon） */
  aliases: string[]
  policy_mode?: 'auto' | 'speaker_only' | 'proper' | 'review'
  policy_paused?: boolean
  identity_primary_id?: number | null
  identity_is_primary?: boolean
  identity_paused?: boolean
}

const rows = ref<NameRow[]>([])
const stats = ref({ total: 0, translated: 0, analyzed: 0 })
const reviewSummary = ref<{
  occurrence_check: number; role_issues: number; role_affected_rows: number
  scanned: boolean; preparing: boolean; stale: boolean
} | null>(null)
const metaSummaryText = computed(() => {
  const parts = [`${stats.value.total} ${tr('人名，已处理')} ${stats.value.translated}${tr('，分析')} ${stats.value.analyzed}`]
  const s = reviewSummary.value
  if (s) {
    if (s.preparing) parts.push(tr('· 人名关联扫描中…'))
    else if (!s.scanned) parts.push(tr('· 人名关联未扫描'))
    else if (s.stale) parts.push(tr('· 人名关联结果待更新'))
    else {
      if (s.role_issues) parts.push(`${tr('· 角色与称呼')} ${s.role_issues} ${tr('组')}`)
      parts.push(`${tr('· 需要判断')} ${s.occurrence_check} ${tr('条')}`)
    }
  }
  return parts.join(' ')
})
const loading = ref(false)
const processing = ref<Set<string>>(new Set())
const exportVisible = ref(false)
const importVisible = ref(false)
const crossImportVisible = ref(false)
async function onImported() {
  await load()
  await session.refresh()
}

// 处理状态按数据库 ID 区分同名角色
const rowKey = (r: NameRow) => String(r.id)

let loadVersion = 0
async function load() {
  const version = ++loadVersion
  loading.value = true
  const projAtStart = session.currentProject
  try {
    const [data, rSummary] = await Promise.all([
      api.get<{
        rows: NameRow[]; total: number; translated: number; analyzed: number
      }>('/api/current/names'),
      api.get<{
        occurrence_check?: number; count?: number; role_issues?: number; role_affected_rows?: number; role_check?: number
        scanned?: boolean; preparing?: boolean; stale?: boolean
      }>('/api/current/names/review/count').catch(() => null),
    ])
    if (version !== loadVersion || session.currentProject !== projAtStart) return
    if (selected.value.length) {
      const before = new Map(rows.value.map(r => [r.id, r]))
      const after = new Map(data.rows.map(r => [r.id, r]))
      if (selected.value.some(id => {
        const old = selectedSnapshots.value.get(id) ?? before.get(id)
        const row = after.get(id)
        return !row || old?.original !== row.original || old.variable !== row.variable
          || (old?.revision ?? '') !== (row.revision ?? '')
      })) {
        resetSelection()
        message.warning(tr('选中的角色已变化，请重新选择'))
      }
    }
    rows.value = data.rows
    stats.value = { total: data.total, translated: data.translated, analyzed: data.analyzed }
    reviewSummary.value = null
    if (rSummary) {
      reviewSummary.value = {
        occurrence_check: rSummary.occurrence_check ?? rSummary.count ?? 0,
        role_issues: rSummary.role_issues ?? 0,
        role_affected_rows: rSummary.role_affected_rows ?? rSummary.role_check ?? 0,
        scanned: rSummary.scanned !== false,
        preparing: Boolean(rSummary.preparing),
        stale: Boolean(rSummary.stale),
      }
    }
  } catch (e) {
    if (version === loadVersion && session.currentProject === projAtStart) toastError(message, e)
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

// ---- 筛选（客户端：数据量小） ----
const listState = readDraft<{ search: string; status: string; page: number; size: number }>('names.list')
const searchText = ref(listState?.search ?? '')
const searchPlaceholder = computed(() => tr('搜索人名/变量名/译名'))
const statusFilter = ref(listState?.status ?? '')

const filteredRows = computed(() => {
  const kw = searchText.value.trim().toLowerCase()
  return rows.value.filter((r) => {
    if (kw) {
      const hit = [r.original, r.translated, r.variable, ...(r.aliases || [])]
        .some((s) => (s || '').toLowerCase().includes(kw))
      if (!hit) return false
    }
    if (statusFilter.value === 'untranslated') return !!r.original && !r.name_done
    if (statusFilter.value === 'note') return r.name_note
    if (statusFilter.value === 'legacy') return !!r.original && r.original === r.translated
    if (statusFilter.value === 'kept') return r.keep_original
    if (statusFilter.value === 'translated') return !!r.translated.trim()
    if (statusFilter.value === 'unanalyzed') return !r.analyzed
    return true
  })
})

// ---- 分页（客户端切片；分页条在 PageShell 的 #foot，永不遮挡表格） ----
const page = ref(listState?.page ?? 1)
const pageSize = ref(listState?.size ?? 50)
watch([searchText, statusFilter, page, pageSize], ([search, status, page, size]) => {
  writeDraft('names.list', { search, status, page, size }, false)
}, { flush: 'sync' })
const pagedRows = computed(() =>
  filteredRows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
// 筛选/每页条数变化后当前页可能越界，钳回最后一页
watch([filteredRows, pageSize], () => {
  const max = Math.max(1, Math.ceil(filteredRows.value.length / pageSize.value))
  if (page.value > max) page.value = max
})

// ---- 行内编辑（译名） ----
let editEpoch = 0
let closeGroup: (() => void) | undefined
function pauseEditing() {
  editEpoch++
  loadVersion++
  closeGroup?.()
}
onBeforeUnmount(pauseEditing)
async function askGroupAction(row: NameRow, label: string): Promise<{ action: 'sync' | 'ungroup' | 'cancel' | ''; digest: string }> {
  if (!row.identity_primary_id) return { action: '', digest: '' }
  const epoch = editEpoch
  try {
    const info = await api.post<{
      in_group: boolean; affected_rows: number; digest?: string
      members: { id: number; variable: string; display_name: string; is_primary: boolean; token_rows: number }[]
    }>('/api/current/names/policy/rename-check', { character_id: row.id })
    if (epoch !== editEpoch) return { action: 'cancel', digest: '' }
    if (!info.in_group) {
      // P2-2：旧页面认为角色仍在同名组而后端已失效/暂停时，中止操作并自动刷新列表，绝不退化为单人修改
      message.warning(tr('该角色的同名组状态已变化，已自动刷新列表，请确认后重试'))
      await load()
      return { action: 'cancel', digest: '' }
    }
    const digest = info.digest || ''
    const memberDesc = info.members
      .map(m => {
        const primary = m.is_primary ? ` [${tr('同名主角色')}]` : ''
        const markers = m.token_rows ? ` · ${tr('历史标记')}: ${m.token_rows}` : ''
        return `${m.display_name}${m.variable ? ` (${m.variable})` : ''}${primary}${markers}`
      })
      .join(' / ')
    const action = await new Promise<'sync' | 'ungroup' | 'cancel'>((resolve) => {
      let settled = false
      const done = (v: 'sync' | 'ungroup' | 'cancel') => {
        if (!settled) { settled = true; closeGroup = undefined; resolve(v) }
      }
      const prompt = dialog.warning({
        maskClosable: false,
        title: `${tr('同名组内')} · ${tr(label)}`,
        content: `${tr('该角色属于已确认同名组（成员：')}${memberDesc}${tr('；共涉及 ')}${info.affected_rows}${tr(' 行模板）。请选择同步更新全部成员，或先解组后仅修改当前角色。')}`,
        positiveText: tr('同步全部成员'),
        negativeText: tr('解组后仅改此人'),
        onPositiveClick: () => done('sync'),
        onNegativeClick: () => done('ungroup'),
        onClose: () => done('cancel'),
        onEsc: () => done('cancel'),
        onMaskClick: () => done('cancel'),
      })
      if (!settled) closeGroup = () => { done('cancel'); prompt?.destroy() }
    })
    return { action: epoch === editEpoch ? action : 'cancel', digest }
  } catch (e) {
    // P2-4：检查失败时绝不静默降级为单人改名，中止本次保存并提示重试
    if (epoch === editEpoch) toastError(message, e)
    return { action: 'cancel', digest: '' }
  }
}

const { editingKey, editingText, editingLabel, isEditing, startEdit, commitEdit, cancelEdit,
  dirty, committing, shouldCommitBlur } = useInlineEdit<NameRow>(
  rowKey,
  (row) => row.translated || '',
  async (row, value) => {
    const epoch = editEpoch
    const { action, digest } = await askGroupAction(row, '修改译名')
    if (action === 'cancel' || epoch !== editEpoch) return false
    const body: Record<string, unknown> = {
      cn_name: value,
      variable: row.variable,
      character_id: row.id,
      expected_display_name: row.original,
    }
    if (row.revision) body.expected_revision = row.revision
    if (action) {
      body.group_action = action
      if (digest) body.group_digest = digest
    }
    await api.patch(`/api/current/names/${encodeURIComponent(row.original || row.variable)}`, body)
    if (epoch !== editEpoch) return false
    await load()
    if (epoch === editEpoch) await session.refresh().catch(e => toastError(message, e))
  }, {
    resource: 'names.edit',
    rows: () => pagedRows.value,
    submit: onCommit,
    label: row => row.original + (row.variable ? ' · ' + row.variable : ''),
    revision: row => JSON.stringify([row.revision, row.original, row.variable, row.identity_primary_id]),
  })
const editingRow = computed(() => pagedRows.value.find(isEditing))

async function onCommit(row: NameRow) {
  const epoch = editEpoch
  try {
    await commitEdit(row)
  } catch (e) {
    if (epoch === editEpoch) {
      toastError(message, e)
      if ((e as { code?: string })?.code === 'SCOPE_CHANGED') await load()
    }
  }
}

type RunMode = 'both' | 'name' | 'analyze'

async function runOne(row: NameRow, mode: RunMode) {
  if (batchBusy.value || processing.value.has(rowKey(row))) return
  if (!session.hasTranslator) {
    void router.push('/settings?new=1')
    return
  }
  processing.value.add(rowKey(row))
  try {
    const data = await api.post<{ cn_name: string; profile: object }>(
      `/api/current/names/${encodeURIComponent(row.original || row.variable)}/translate`,
      { variable: row.variable, mode })
    if (mode !== 'analyze') {
      row.translated = data.cn_name || row.translated
      row.name_done = row.keep_original || !!row.translated.trim()
    }
    if (mode !== 'name') {
      row.analyzed = !!data.profile
    }
    if (mode === 'name') {
      toastOk(message, `${row.original} → ${data.cn_name}`)
    } else if (mode === 'analyze') {
      toastOk(message, `${row.original || row.variable}${tr(' 分析完成')}`)
    } else if (data.cn_name) {
      toastOk(message, `${row.original} → ${data.cn_name}${tr('（已分析）')}`)
    } else {
      // 占位符/无显示名角色不译名，仅出画像
      toastOk(message, `${row.original || row.variable}${tr(' 分析完成')}`)
    }
    await load()
    await session.refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    processing.value.delete(rowKey(row))
  }
}

function identities(ids: number[]) {
  const byId = new Map(rows.value.map(r => [r.id, r]))
  const result: Record<string, { display_name: string; variable: string }> = {}
  for (const id of ids) {
    const row = byId.get(id)
    if (!row) {
      resetSelection()
      message.warning(tr('选中的角色已变化，请刷新后重新选择'))
      void load()
      return
    }
    result[String(id)] = { display_name: row.original, variable: row.variable }
  }
  return result
}

async function translateAll(mode: RunMode, onlySelected: boolean) {
  if (batchBusy.value || processing.value.size || loading.value || onlySelected !== Boolean(selected.value.length)) return
  // 模型门禁：没配模型不发请求，点击去配置
  if (!session.hasTranslator) {
    void router.push('/settings?new=1')
    return
  }
  const ids = [...selected.value]
  const expected = onlySelected ? identities(ids) : undefined
  if (onlySelected && (!expected || !session.currentProject)) return
  const body = onlySelected
    ? { mode, ids, project: session.currentProject, expected_identities: expected }
    : { mode }
  starting.value = true
  try {
    await runJob(() => api.post('/api/current/names/translate-all', body),
      async () => { if (isActive.value) await load() })
  } finally {
    starting.value = false
  }
}

const saving = ref(false)
type ClearField = 'translation' | 'analysis'
interface ClearTarget {
  id: number
  revision: string
  original: string
  variable: string
}
const selectedSnapshots = shallowRef(new Map<number, ClearTarget>())
let clearEpoch = 0
let clearDialogActive = false

function snapshotClearTargets(singleRow?: NameRow): ClearTarget[] | null {
  if (singleRow) {
    if (!singleRow.revision) {
      message.warning(tr('角色已变化或正在处理，请刷新后重试。'))
      return null
    }
    return [{
      id: singleRow.id,
      revision: singleRow.revision,
      original: singleRow.original,
      variable: singleRow.variable,
    }]
  }
  const targets: ClearTarget[] = []
  for (const id of selected.value) {
    const snap = selectedSnapshots.value.get(id)
    if (!snap || !snap.revision) {
      resetSelection()
      message.warning(tr('选中的角色已变化，请刷新后重新选择'))
      void load()
      return null
    }
    targets.push({ ...snap })
  }
  return targets.length ? targets : null
}

function isTargetsStillCurrent(targets: ClearTarget[], projectAtStart: string, epochAtStart: number): boolean {
  if (session.currentProject !== projectAtStart || clearEpoch !== epochAtStart) return false
  const byId = new Map(rows.value.map(r => [r.id, r]))
  return targets.every(t => {
    const row = byId.get(t.id)
    return !!row && (row.revision ?? '') === t.revision
      && row.original === t.original && row.variable === t.variable
  })
}

async function executeClear(field: ClearField, targets: ClearTarget[], projectAtStart: string, epochAtStart: number) {
  if (!isTargetsStillCurrent(targets, projectAtStart, epochAtStart)) {
    message.warning(tr('角色已变化或正在处理，请刷新后重试。'))
    return
  }
  if (saving.value || batchBusy.value || loading.value || processing.value.size > 0) return
  saving.value = true
  try {
    const data = await api.post<{ updated: number }>('/api/current/names/clear', {
      project: projectAtStart,
      field,
      targets: targets.map(({ id, revision }) => ({ id, revision })),
    })
    if (session.currentProject !== projectAtStart || clearEpoch !== epochAtStart) return
    resetSelection()
    toastOk(message, `${tr('已更新')} ${data.updated} ${tr('个角色')}`)
    await onImported()
  } catch (e) {
    if (session.currentProject !== projectAtStart || clearEpoch !== epochAtStart) return
    const code = (e && typeof e === 'object' && 'code' in e) ? String((e as { code?: unknown }).code) : ''
    if (code === 'SCOPE_CHANGED') {
      resetSelection()
      message.warning(tr('角色已变化或正在处理，请刷新后重试。'))
      await load()
    } else if (code === 'GROUP_ACTION_REQUIRED') {
      message.warning(tr('请选中同名组的全部成员后再清除翻译。'))
    } else {
      toastError(message, e)
    }
  } finally {
    if (clearEpoch === epochAtStart) saving.value = false
  }
}

function confirmClear(field: ClearField, singleRow?: NameRow) {
  if (saving.value || batchBusy.value || loading.value || processing.value.size > 0 || clearDialogActive) return
  if (singleRow && processing.value.has(rowKey(singleRow))) return
  const projectAtOpen = session.currentProject
  if (!projectAtOpen) {
    message.warning(tr('角色已变化或正在处理，请刷新后重试。'))
    return
  }
  const targets = snapshotClearTargets(singleRow)
  if (!targets) return
  const epochAtOpen = clearEpoch
  const label = field === 'translation' ? tr('清除翻译') : tr('清除分析')
  const detail = field === 'translation'
    ? tr('清除所选角色的译名，包括手工译名。保留原名开关、分析和已有对话译文不变。')
    : tr('清除所选角色的分析档案。译名和已有对话译文不变。')
  clearDialogActive = true
  dialog.warning({
    maskClosable: false,
    title: `${label}（${targets.length} ${tr('人')}）`,
    content: `${tr('已选')} ${targets.length} ${tr('人')}。${detail}`,
    positiveText: tr('确认'),
    negativeText: tr('取消'),
    onPositiveClick: () => {
      clearDialogActive = false
      return executeClear(field, targets, projectAtOpen, epochAtOpen)
    },
    onNegativeClick: () => { clearDialogActive = false },
    onClose: () => { clearDialogActive = false },
    onEsc: () => { clearDialogActive = false },
  })
}

async function setKeep(enabled: boolean, untranslatedOnly = false, ids?: number[]) {
  let groupAction = ''
  let groupDigest = ''
  if (ids && ids.length === 1) {
    const targetRow = rows.value.find(r => r.id === ids[0])
    if (targetRow?.identity_primary_id) {
      const picked = await askGroupAction(targetRow, '切换保留原名')
      if (picked.action === 'cancel') return
      groupAction = picked.action
      groupDigest = picked.digest
    }
  }
  saving.value = true
  try {
    const body: Record<string, unknown> = {
      enabled, untranslated_only: untranslatedOnly, ids,
    }
    if (groupAction) {
      body.group_action = groupAction
      if (groupDigest) body.group_digest = groupDigest
    } else if (ids && ids.length) {
      const expectedIdentities = identities(ids)
      if (!expectedIdentities) return
      body.expected_identities = expectedIdentities
    }
    const data = await api.post<{ updated: number }>('/api/current/names/keep-original-all', body)
    toastOk(message, tr('已更新 ') + data.updated + tr(' 个角色的原名开关'))
    await onImported()
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

interface BindingPreview {
  count: number
  skipped: number
  digest: string
  legacy: string[]
  proposed: string[]
  samples: { original: string; before: string; after: string }[]
}
const reviewVisible = ref(false)
const initialCheck = ref(false)
const initialConflict = ref(false)
const initialView = ref<'' | 'roles' | 'discovery'>('')
const { isActive } = usePageActivation(() => {
  pauseEditing()
  clearDialogActive = false
  reviewVisible.value = false
  initialCheck.value = initialConflict.value = false
  initialView.value = ''
})
watch(() => isActive.value && router?.currentRoute?.value?.fullPath, path => {
  if (typeof path === 'string' && path.startsWith('/names?review=')) {
    const mode = path.slice('/names?review='.length)
    initialConflict.value = mode === 'conflict'
    initialCheck.value = mode === 'check'
    initialView.value = (mode === 'roles' || mode === 'discovery') ? mode : ''
    reviewVisible.value = true
    void router.replace('/names')
  }
}, { immediate: true })
const preview = ref<BindingPreview | null>(null)
const legacyIds = ref<number[]>([])
async function convertLegacy(digest = '') {
  const current = beginSelection()
  if (!digest) legacyIds.value = [...selected.value]
  saving.value = true
  try {
    const data = await api.post<BindingPreview>('/api/current/names/bind-history', { digest, legacy_ids: legacyIds.value })
    if (!digest) {
      if (current()) preview.value = data
      return
    }
    preview.value = null
    if (current()) resetSelection()
    toastOk(message, tr('已关联 ') + data.count + tr(' 条译文'))
    await onImported()
  } catch (e) {
    preview.value = null
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

// ---- 工具栏收纳：L1 批量菜单 / L3 更多 / 行内 ⋯ ----
const batchMenuOptions = computed<DropdownOption[]>(() => selected.value.length ? [
  { key: 'selected-both', get label() { return tr('翻译并分析选中角色') } },
  { key: 'selected-name', get label() { return tr('仅翻译选中人名') } },
  { key: 'selected-analyze', get label() { return tr('仅分析选中角色') } },
] : [
  { key: 'both', get label() { return tr('全部翻译+分析') } },
  { key: 'analyze', get label() { return tr('全部分析') } },
])

function onBatchMenu(key: string) {
  const mode = key.replace(/^selected-/, '')
  if (mode === 'both' || mode === 'name' || mode === 'analyze') {
    void translateAll(mode, key.startsWith('selected-'))
  }
}

const moreMenuOptions: DropdownOption[] = [
  { key: 'keepMissing', get label() { return tr('仅未翻译角色开启保留原名…') } },
  { key: 'keepAll', get label() { return tr('全部开启保留原名…') } },
  { key: 'disableAll', get label() { return tr('全部关闭保留原名…') } },
  { type: 'divider', key: 'd' },
  { key: 'rebuild', get label() { return tr('重新提取角色') } },
  { key: 'importFrom', get label() { return tr('从其他项目导入…') } },
]

function onMoreMenu(key: string) {
  if (['keepAll', 'keepMissing', 'disableAll'].includes(key)) {
    const enabled = key !== 'disableAll'
    const missing = key === 'keepMissing'
    dialog.warning({
      maskClosable: false,
      title: missing ? tr('仅未翻译角色开启保留原名') : enabled ? tr('全部开启保留原名') : tr('全部关闭保留原名'),
      content: tr('保留已填写的译名。已关联的对话和字符串会随开关切换。旧项目可在“人名关联审查”中确认关联。'),
      positiveText: tr('确认'),
      negativeText: tr('取消'),
      onPositiveClick: () => setKeep(enabled, missing),
    })
  } else if (key === 'rebuild') void refreshCharacters()
  else if (key === 'importFrom') crossImportVisible.value = true
}

const selectedMoreMenuOptions = computed<DropdownOption[]>(() => [
  {
    key: 'clear-translation',
    get label() { return tr('清除翻译') },
    disabled: batchBusy.value || saving.value || processing.value.size > 0 || loading.value || !selected.value.length,
  },
  {
    key: 'clear-analysis',
    get label() { return tr('清除分析') },
    disabled: batchBusy.value || saving.value || processing.value.size > 0 || loading.value || !selected.value.length,
  },
])

function onSelectedMoreMenu(key: string) {
  if (key === 'clear-translation') confirmClear('translation')
  else if (key === 'clear-analysis') confirmClear('analysis')
}

function rowMenu(r: NameRow): DropdownOption[] {
  return [
    { key: 'analyze', get label() { return tr('仅分析') }, disabled: batchBusy.value || !session.hasTranslator },
    { key: 'rename', get label() { return tr('重译名') }, disabled: batchBusy.value || !r.original || !session.hasTranslator },
    { key: 'view', get label() { return tr('查看画像') }, disabled: !r.analyzed },
    { type: 'divider', key: 'clear-divider' },
    {
      key: 'clear-translation',
      get label() { return tr('清除翻译') },
      disabled: batchBusy.value || saving.value || processing.value.has(rowKey(r)) || !r.original || !r.translated.trim() || !r.revision,
    },
    {
      key: 'clear-analysis',
      get label() { return tr('清除分析') },
      disabled: batchBusy.value || saving.value || processing.value.has(rowKey(r)) || !r.analyzed || !r.revision,
    },
  ]
}

function onRowMenu(key: string, r: NameRow) {
  if (key === 'analyze') void runOne(r, 'analyze')
  else if (key === 'rename') void runOne(r, 'name')
  else if (key === 'view') void viewProfile(r)
  else if (key === 'clear-translation') confirmClear('translation', r)
  else if (key === 'clear-analysis') confirmClear('analysis', r)
}

// 重新提取角色：修复引号说话人（"Ricardo" "..." 匿名角色）历史上
// 被误判为泛指变量、display_name 缺失显示「无需翻译」的存量数据。
// 走任务中心：大游戏上逐文件解析源码要花时间，进度与取消都在任务列表里
async function refreshCharacters() {
  await runJob(
    () => api.post<{ job_id: string }>('/api/current/names/refresh-characters'),
    async (status) => {
      if (status === 'succeeded') await load()
    },
  )
}

// ---- 画像对话框 ----
const profileVisible = ref(false)
const profileName = ref('')
const profileData = ref<Record<string, string>>({})

async function viewProfile(row: NameRow) {
  try {
    const data = await api.get<{ profile: Record<string, string> }>(
      `/api/current/names/${encodeURIComponent(row.original || row.variable)}/profile`)
    profileName.value = row.original
    profileData.value = data.profile
    profileVisible.value = true
  } catch (e) {
    toastError(message, e)
  }
}

const canSelect = (row: NameRow) => !!row.original
const { selectedIds: selected, selectionColumn, resetSelection, beginSelection } = useTranslationSelection<NameRow>({
  unit: '人',
  pageRows: () => pagedRows.value,
  selectable: canSelect,
  filteredIds: () => filteredRows.value.filter(canSelect).map(row => row.id),
  escapeBlocked: () => editingKey.value !== null || clearDialogActive || !!(reviewVisible.value || preview.value ||
    profileVisible.value || exportVisible.value || importVisible.value || crossImportVisible.value),
})
watch(selected, (ids) => {
  const next = new Map<number, ClearTarget>()
  const byId = new Map(rows.value.map(r => [r.id, r]))
  for (const id of ids) {
    const frozen = selectedSnapshots.value.get(id)
    if (frozen) {
      next.set(id, frozen)
      continue
    }
    const row = byId.get(id)
    if (row) {
      next.set(id, {
        id: row.id,
        revision: row.revision ?? '',
        original: row.original,
        variable: row.variable,
      })
    }
  }
  selectedSnapshots.value = next
}, { flush: 'sync' })
watch([searchText, statusFilter], () => {
  page.value = 1
  resetSelection()
})
watch(pageSize, () => { page.value = 1 })

const columns: DataTableColumns<NameRow> = [
  selectionColumn,
  { title: '#', key: 'index', width: 42, render: (_, i) => i + 1 },
  { get title() { return tr('变量名') }, key: 'variable', width: 125 },
  {
    get title() { return tr('原文人名') }, key: 'original', width: 124,
    sorter: (a, b) => a.original.localeCompare(b.original),
    render: (r) => {
      const children: Array<string | ReturnType<typeof h>> = [r.original]
      if (r.is_dynamic) {
        children.push(h(NTag, {
          size: 'small', type: 'info', style: 'margin-left: 6px',
          title: r.dynamic_source_var
            ? `${tr('名字由运行时变量 ')}${r.dynamic_source_var}${tr(' 决定，导出时说话人名保持原名')}`
            : tr('名字由运行时变量决定，导出时说话人名保持原名'),
        }, () => r.dynamic_source_var ? `${tr('动态名 · ')}${r.dynamic_source_var}` : tr('动态名')))
      }
      if (r.has_hidden_state) {
        children.push(h(NTag, {
          size: 'small', type: 'default', style: 'margin-left: 4px',
          get title() { return tr('该角色在脚本中存在 ??? 等隐藏姓名阶段') },
        }, () => tr('含隐藏态')))
      }
      if (r.has_player_input) {
        children.push(h(NTag, {
          size: 'small', type: 'warning', style: 'margin-left: 4px',
          get title() { return tr('该动态变量可能允许玩家自定义输入，正文拼写保持待定') },
        }, () => tr('玩家可改名')))
      }
      if (r.policy_mode && r.policy_mode !== 'auto') {
        const pmLabel = r.policy_mode === 'speaker_only' ? tr('正文不关联') : r.policy_mode === 'proper' ? tr('优先按人名识别') : tr('逐句确认')
        children.push(h(NTag, {
          size: 'small', type: r.policy_mode === 'speaker_only' ? 'default' : 'success',
          style: 'margin-left: 6px',
        }, () => pmLabel))
      }
      if (r.policy_paused || r.identity_paused) {
        children.push(h(NTag, {
          size: 'small', type: 'warning', style: 'margin-left: 6px',
          get title() { return tr('角色信息已变化，策略或同名组已暂停待复核') },
        }, () => tr('策略暂停')))
      } else if (r.identity_primary_id) {
        children.push(h(NTag, {
          size: 'small', type: 'info', style: 'margin-left: 6px',
        }, () => r.identity_is_primary ? tr('同名主角色') : tr('同名成员')))
      }
      if (r.aliases?.length) {
        children.push(h('div', { class: 'rt-t3', style: 'font-size: 12px' },
          `${tr('别名：')}${r.aliases.join('、')}`))
      }
      return h('div', {}, children)
    },
  },
  {
    get title() { return tr('译名（点击编辑）') }, key: 'translated', width: 122,
    render: (r) => {
      if (isEditing(r)) {
        return h(NInput, {
          value: editingText.value,
          'onUpdate:value': (v: string) => { editingText.value = v },
          disabled: committing.value,
          onBlur: (event: FocusEvent) => { if (shouldCommitBlur(event)) void onCommit(r) },
          onKeydown: (e: KeyboardEvent) => {
            if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) onCommit(r)
          },
          autofocus: true,
          size: 'small',
        })
      }
      // 无显示名角色没有可翻译的名字：不允许手动输入翻译
      if (!r.original) {
        return h('span', { class: 'rt-t3', style: 'display: block; min-height: 20px' },
          tr('（无需翻译）'))
      }
      return h('span', {
        class: r.translated ? undefined : 'rt-t3',
        style: 'cursor: text; display: block; min-height: 20px',
        onClick: () => { if (!hasActiveTextSelection()) startEdit(r) },
      }, [
        r.name_note ? h(NText, { type: 'warning', style: 'display: block' },
          () => '⚠ ' + tr('疑似译注')) : null,
        r.translated || tr('（点击输入译名）'),
      ])
    },
  },
  {
    get title() { return tr('保留原名') }, key: 'keep_original', width: 74,
    render: r => r.original ? h(NSwitch, {
      value: r.keep_original, size: 'small', disabled: saving.value,
      'onUpdate:value': (v: boolean) => setKeep(v, false, [r.id]),
    }) : null,
  },
  { get title() { return tr('实际使用') }, key: 'effective', width: 98,
    render: r => r.keep_original ? r.original : r.translated || r.original },
  { get title() { return tr('台词数') }, key: 'lines', width: 114, sorter: (a, b) => a.lines - b.lines },
  {
    get title() { return tr('翻译') }, key: 'name_status', width: 74,
    render: (r) => h(NTag, {
      size: 'small', class: 'name-status',
      type: processing.value.has(rowKey(r)) ? 'warning' : r.name_done ? 'success' : 'default',
    }, () => {
      // 无显示名角色（泛指形参/玩家命名主角）没有可翻译的名字，不算待翻译
      if (!r.original) return tr('无需翻译')
      if (r.keep_original) return tr('原名')
      return processing.value.has(rowKey(r)) ? tr('处理中') : r.name_done ? tr('完成') : tr('待翻译')
    }),
  },
  {
    get title() { return tr('分析') }, key: 'analysis_status', width: 74,
    render: (r) => h(NTag, {
      size: 'small', class: 'name-status',
      type: processing.value.has(rowKey(r)) ? 'warning' : r.analyzed ? 'success' : 'default',
    }, () => processing.value.has(rowKey(r)) ? tr('处理中') : r.analyzed ? tr('已完成') : tr('未分析')),
  },
  {
    get title() { return tr('操作') }, key: 'actions', width: 152, fixed: 'right', align: 'right',
    render: (r) => selected.value.length ? null : h(NSpace, { size: 4, wrap: false, align: 'center', justify: 'end' }, () => [
      // 主操作：译名+画像一次出（名字带台词上下文，质量高于单独盲译）
      h(NButton, {
        size: 'tiny', type: 'primary', quaternary: true,
        disabled: batchBusy.value || (!r.original && !r.variable) || !session.hasTranslator,
        loading: processing.value.has(rowKey(r)),
        onClick: () => runOne(r, 'both'),
      }, () => tr('翻译+分析')),
      // 其余操作收进「⋯」（频率低，且多数字对模型门禁敏感）
      h(NDropdown, { options: rowMenu(r), onSelect: (k: string) => onRowMenu(k, r) }, () =>
        h(NButton, {
          size: 'tiny', quaternary: true,
          renderIcon: renderIcon(EllipsisHorizontalOutline), get title() { return tr('更多') },
        })),
    ]),
  },
]

// 重载页面后任务由全局 store 接管，发起任务的组件回调已不存在。
watch(() => [...jobs.jobs.values()]
  .filter(job => job.kind.startsWith('names.translate-all.') && JOB_TERMINAL_STATUS.includes(job.status))
  .map(job => job.id), (done, previous) => {
  if (!isActive.value || !done.some(id => id !== activeJobId.value && !previous.includes(id))) return
  void load()
  void session.refresh().catch(e => toastError(message, e))
})
watch(() => session.currentProject, () => {
  pauseEditing()
  if (!projectId) cancelEdit()
  clearEpoch++
  clearDialogActive = false
  saving.value = false
  resetSelection()
  rows.value = []
  stats.value = { total: 0, translated: 0, analyzed: 0 }
  reviewSummary.value = null
  if (isActive.value && session.currentProject) void load()
})
onMounted(load)
usePageScroll(load)  // keep-alive：返回保留分页/筛选并后台刷新
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar class="names-toolbar">
        <template #title>
          <page-header :title="tr('人名与角色')" help-section="4,8" />
        </template>
        <template #actions>
          <div class="toolbar-actions-row">
            <div class="toolbar-actions-stack">
              <span class="selection-announcement" role="status" aria-live="polite">
                {{ selected.length ? tr('已选 {count} 人（跨页）').replace('{count}', String(selected.length)) : '' }}
              </span>
              <!-- 选区态与默认态共享同一网格槽，避免隐藏操作组撑开主按钮与导出间距，且切换时不跳动高度 -->
              <div
                class="toolbar-actions-group"
                :class="{ 'toolbar-actions-group--inactive': !selected.length }"
                :aria-hidden="!selected.length ? 'true' : undefined"
                :inert="!selected.length || undefined"
              >
                <div class="batch-primary">
                  <span class="selection-count rt-primary rt-fs12" aria-hidden="true"
                        :data-reserve="tr('已选 {count} 人（跨页）').replace('{count}', '8888')">
                    <strong v-if="selected.length">{{ tr('已选 {count} 人（跨页）').replace('{count}', String(selected.length)) }}</strong>
                  </span>
                  <!-- L1 主操作（选区态） -->
                  <n-dropdown :disabled="batchBusy || loading || processing.size > 0" :options="batchMenuOptions" @select="onBatchMenu">
                    <n-button size="small" type="primary" :render-icon="renderIcon(LanguageOutline)"
                      :loading="starting" :disabled="batchBusy || loading || processing.size > 0">
                      <span class="primary-label" :data-default="tr('全部翻译+分析')" :data-selected="tr('翻译选中（') + '8888）'">
                        <span>{{ `${tr('翻译选中（')}${selected.length}）` }}</span>
                      </span><n-icon style="margin-left: 4px"><chevron-down-outline /></n-icon>
                    </n-button>
                  </n-dropdown>
                </div>
                <n-button size="small" :disabled="saving" @click="setKeep(true, false, selected)">{{ tr('开启保留原名') }}</n-button>
                <n-button size="small" :disabled="saving" @click="setKeep(false, false, selected)">{{ tr('关闭保留原名') }}</n-button>
                <n-button size="small" :disabled="saving" @click="convertLegacy()">{{ tr('转换旧版保留原名…') }}</n-button>
                <n-dropdown :disabled="batchBusy || saving || loading || processing.size > 0" :options="selectedMoreMenuOptions" @select="onSelectedMoreMenu">
                  <n-button size="small" quaternary :disabled="batchBusy || saving || loading || processing.size > 0"
                    :render-icon="renderIcon(EllipsisHorizontalOutline)" :title="tr('更多')" :aria-label="tr('更多')" />
                </n-dropdown>
                <n-button size="small" quaternary @click="resetSelection">{{ tr('取消选择（Esc）') }}</n-button>
              </div>
              <div
                class="toolbar-actions-group"
                :class="{ 'toolbar-actions-group--inactive': Boolean(selected.length) }"
                :aria-hidden="selected.length ? 'true' : undefined"
                :inert="Boolean(selected.length) || undefined"
              >
                <!-- L1 主操作（默认态） -->
                <n-dropdown :disabled="batchBusy || loading || processing.size > 0" :options="batchMenuOptions" @select="onBatchMenu">
                  <n-button size="small" type="primary" :render-icon="renderIcon(LanguageOutline)"
                    :loading="starting" :disabled="batchBusy || loading || processing.size > 0">
                    <span class="primary-label" :data-default="tr('全部翻译+分析')" :data-selected="tr('翻译选中（') + '8888）'">
                      <span>{{ tr('全部翻译+分析') }}</span>
                    </span><n-icon style="margin-left: 4px"><chevron-down-outline /></n-icon>
                  </n-button>
                </n-dropdown>
                <!-- L2 次操作 -->
                <n-button size="small" :render-icon="renderIcon(ShareOutline)" @click="exportVisible = true">{{ tr('导出') }}</n-button>
                <n-button size="small" :render-icon="renderIcon(DownloadOutline)" @click="importVisible = true">{{ tr('导入') }}</n-button>
                <n-button size="small" type="primary" secondary @click="reviewVisible = true">{{ tr('人名关联审查') }}</n-button>
                <quality-check kind="name" @changed="onImported" />
                <!-- L3 更多 -->
                <n-dropdown :options="moreMenuOptions" @select="onMoreMenu">
                  <n-button size="small" quaternary :render-icon="renderIcon(EllipsisHorizontalOutline)" :title="tr('更多')" :aria-label="tr('更多')" />
                </n-dropdown>
              </div>
            </div>
            <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)" :title="tr('刷新')" :aria-label="tr('刷新')" @click="load" />
          </div>
        </template>
      </page-toolbar>
      <div class="page-filters">
        <div class="names-search" :data-placeholder="searchPlaceholder" :title="searchPlaceholder">
          <list-search v-model:value="searchText" :placeholder="searchPlaceholder" />
        </div>
        <n-select
          v-model:value="statusFilter" size="small" style="width: 130px"
          :options="[
            { label: tr('全部'), value: '' },
            { label: tr('未翻译'), value: 'untranslated' },
            { label: tr('疑似译注'), value: 'note' },
            { label: tr('译名等于原名'), value: 'legacy' },
            { label: tr('保留原名'), value: 'kept' },
            { label: tr('已翻译'), value: 'translated' },
            { label: tr('未分析'), value: 'unanalyzed' },
          ]"
        />
        <span class="name-summary rt-t3 rt-fs12" :title="metaSummaryText">{{ metaSummaryText }}</span>
      </div>
      <inline-draft-actions v-if="dirty" :label="editingLabel" :text="editingText"
                            :conflict="rows.some(r => rowKey(r) === editingKey && !isEditing(r))"
                            :available="!!editingRow" :saving="committing"
                            @save="editingRow && onCommit(editingRow)" @cancel="cancelEdit" />
    </template>

    <context-hint
      v-if="stats.total && stats.translated < stats.total"
      storage-key="rt.hint.names.first"
      :text="tr('先翻译主要角色即可开始对话翻译，不必等全部角色完成——人名将用于之后的所有翻译。')"
    />

    <n-data-table class="names-table"
      :columns="columns" :data="pagedRows" :loading="loading"
      :row-key="(r: NameRow) => r.id" size="small" :scroll-x="1046"
    >
      <template #empty><n-empty :description="tr('暂无人名')" /></template>
    </n-data-table>

    <n-modal :mask-closable="false" :show="!!preview" preset="card" :title="tr('转换旧版保留原名')"
             style="width: min(740px, 96vw)" @update:show="v => { if (!v) preview = null }">
      <div v-if="preview" class="modal-scroll">
        <p>{{ tr('可关联') }} {{ preview.count }} {{ tr('条，跳过') }} {{ preview.skipped }} {{ tr('条无法确认的候选。保留原始文本和已有译名。') }}</p>
        <n-button v-if="preview.skipped" size="small" @click="preview = null; reviewVisible = true">{{ tr('查看审查明细') }}</n-button>
        <template v-if="preview.legacy.length">
          <p>{{ tr('以下选中角色的译名等于原名，可能包含手工设置。确认后将清空这些同名值并开启原名开关，同时关联全项目已有译文。') }}</p>
          <div v-for="(name, i) in preview.legacy" :key="i">{{ name }}</div>
        </template>
        <p v-if="preview.proposed.length">{{ tr('将根据独立人名译文补全以下空白译名（请核对）') }}</p>
        <div v-for="name in preview.proposed" :key="name">{{ name }}</div>
        <p>{{ tr('下方最多展示 20 条。关联后将随人名表和原名开关变化。') }}</p>
        <div v-for="(row, i) in preview.samples" :key="i" style="margin-bottom: 12px; overflow-wrap: anywhere">
          <n-text depth="3">{{ row.original }}</n-text>
          <div>{{ row.before }} → {{ row.after }}</div>
        </div>
        <n-space justify="end">
          <n-button @click="preview = null">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="saving" :disabled="!preview.count && !preview.legacy.length"
                    @click="convertLegacy(preview.digest)">{{ tr('确认应用') }}</n-button>
        </n-space>
      </div>
    </n-modal>

    <name-review-dialog v-if="reviewVisible" :characters="rows" :initial-check="initialCheck" :initial-conflict="initialConflict" :initial-view="initialView" @close="reviewVisible = false; initialCheck = initialConflict = false; initialView = ''; load()" @changed="onImported"
      @open-candidates="router.push({ path: '/glossary', query: { source: 'candidate' } })" />

    <!-- 导出翻译文本对话框 -->
    <export-texts-dialog v-model:show="exportVisible" :preset-types="['names']" />

    <!-- 导入翻译文本对话框 -->
    <import-texts-dialog v-model:show="importVisible" :preset-types="['names']" @imported="onImported" />
    <import-from-project-dialog
      v-model:show="crossImportVisible" :preset-types="['names']" @imported="onImported"
    />

    <n-modal :mask-closable="false" v-model:show="profileVisible" preset="card"
             :title="`${profileName}${tr(' - 人物特征')}`" style="width: min(640px, 96vw)">
      <div class="modal-scroll">
        <div v-for="(value, key) in profileData" :key="key" style="margin-bottom: 10px">
          <n-text strong class="rt-info">【{{ key }}】</n-text>
          <div style="padding-left: 12px; white-space: pre-wrap; font-size: 13px">{{ value }}</div>
        </div>
      </div>
    </n-modal>

    <template #foot>
      <pager v-model:page="page" v-model:page-size="pageSize" :item-count="filteredRows.length" />
    </template>
  </page-shell>
</template>

<style scoped>
.names-toolbar { align-items: center; }
.primary-label { display: grid; }
.primary-label span, .primary-label::before, .primary-label::after { grid-area: 1 / 1; }
.primary-label::before { content: attr(data-default); visibility: hidden; }
.primary-label::after { content: attr(data-selected); visibility: hidden; }
.toolbar-actions-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--rt-space-2);
  inline-size: 100%;
}
.batch-primary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--rt-space-2);
  min-inline-size: 0;
  max-inline-size: 100%;
}
.name-summary {
  flex: 1 1 0;
  min-inline-size: 0;
  text-align: end;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.names-search {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  min-inline-size: min(280px, 100%);
}
.names-search::before, .names-search .list-search { grid-area: 1 / 1; }
.names-search::before {
  /* 输入框按本地化提示取宽，预留清除图标和输入框内边距。 */
  content: attr(data-placeholder);
  visibility: hidden;
  white-space: nowrap;
  padding-inline: 12px 34px;
}
.names-search .list-search { inline-size: 100%; }
.names-table :deep(.n-data-table-th),
.names-table :deep(.n-data-table-td) { padding-inline: 4px; }
.names-table :deep(.n-data-table-td) { overflow-wrap: anywhere; }
.names-table :deep(.name-status .n-tag__content),
.names-table :deep(.n-button__content) { white-space: nowrap; }
</style>
