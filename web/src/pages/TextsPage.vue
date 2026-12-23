<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 文本翻译页（UI 字符串 / 对话共用，contentType 区分） */
import { computed, h, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton, NCard, NDataTable, NDropdown, NEmpty, NIcon, NInput, NInputNumber, NModal,
  NRadioButton, NRadioGroup, NSelect, NSpace, NSwitch,
  NText, NTooltip, useDialog, useMessage,
} from 'naive-ui'
import type { DataTableColumns, DataTableSortState } from 'naive-ui'
import type { DropdownOption } from 'naive-ui'
import {
  ChevronDownOutline, DownloadOutline, EllipsisHorizontalOutline, LanguageOutline,
  RefreshOutline, ShareOutline, SparklesOutline, WarningOutline,
} from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import ExportTextsDialog from '../components/ExportTextsDialog.vue'
import EmbeddedWorkspace from '../components/EmbeddedWorkspace.vue'
import FailedBatchesDialog from '../components/FailedBatchesDialog.vue'
import ImportFromProjectDialog from '../components/ImportFromProjectDialog.vue'
import ImportTextsDialog from '../components/ImportTextsDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import ListSearch from '../components/ListSearch.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import Pager from '../components/Pager.vue'
import ContextHint from '../components/ContextHint.vue'
import ProjectLanguagePanel from '../components/ProjectLanguagePanel.vue'
import { useTranslationSelection } from '../composables/useTranslationSelection'
import { useJobTask } from '../composables/useJobTask'
import { usePageActivation } from '../composables/pageActivation'
import { usePageScroll } from '../composables/usePageScroll'
import { useSessionStore } from '../stores/session'
import { hasActiveTextSelection } from '../lib/textSelection'

const props = defineProps<{ contentType: 'ui' | 'dialogue' }>()
const message = useMessage()
const router = useRouter()
const session = useSessionStore()
const { runJob, isRunning } = useJobTask()

interface Row {
  id: number
  character?: string
  original_text: string
  translated_text: string
  label?: string
  file_path?: string
  line_number?: number
  context_hint?: string
}

const rows = ref<Row[]>([])
const total = ref(0)
const loading = ref(false)
const query = reactive({
  page: 0, size: 50, filter_mode: 'all', search: '', character: '',
  sort_by: '', sort_order: 'asc' as 'asc' | 'desc',
})
const characters = ref<Array<{ label: string; value: string }>>([])
const translatingIds = ref<Set<number>>(new Set())
const failedBatchCount = ref(0)
const failedDialogVisible = ref(false)
const crossImportVisible = ref(false)

const isDialogue = computed(() => props.contentType === 'dialogue')
const title = computed(() => (isDialogue.value ? tr('对话翻译') : tr('字符串翻译')))
let loadVersion = 0
onUnmounted(() => {
  loadVersion++
  window.clearTimeout(searchTimer)
})

async function load() {
  const version = ++loadVersion
  loading.value = true
  try {
    const params = new URLSearchParams({
      page: String(query.page), size: String(query.size),
      filter_mode: query.filter_mode, search: query.search,
      character: query.character,
      sort_by: query.sort_by, sort_order: query.sort_order,
    })
    const data = await api.get<{ rows: Row[]; total: number }>(
      `/api/current/texts/${props.contentType}?${params}`, AbortSignal.timeout(30000))
    if (version !== loadVersion) return
    rows.value = data.rows
    total.value = data.total
    void loadFailedCount()
  } catch (e) {
    if (version === loadVersion) toastError(message, e)
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

// 分页条（Pager 受控、页码从 1 起；服务端分页，改页即重查）
function onPageChange(p: number) {
  query.page = p - 1
  load()
}
function onPageSizeChange(size: number) {
  query.size = size
  query.page = 0
  load()
}

async function loadFailedCount() {
  const version = loadVersion
  try {
    const data = await api.get<{ count: number }>(
      `/api/current/texts/${props.contentType}/failed-batches/count`, AbortSignal.timeout(30000))
    if (version === loadVersion) failedBatchCount.value = data.count
  } catch { /* 计数失败不挡主流程 */ }
}

async function loadCharacters() {
  if (!isDialogue.value) return
  const data = await api.get<{ characters: string[]; variable_map: Record<string, string> }>(
    `/api/current/texts/${props.contentType}/characters`)
  characters.value = [
    { get label() { return tr('全部角色') }, value: '' },
    ...data.characters.map((v) => ({
      label: data.variable_map[v] ? `${data.variable_map[v]} (${v})` : v,
      value: v,
    })),
  ]
}

// 独立编辑窗：输入状态不参与表格列重建，中文输入/失焦不触发保存。
const editRow = ref<Row | null>(null)
const editingText = ref('')
const saving = ref(false)
function startEdit(row: Row) {
  editRow.value = row
  editingText.value = row.translated_text || ''
}
async function saveEdit() {
  if (!editRow.value || saving.value) return
  saving.value = true
  try {
    await api.patch(`/api/current/texts/${props.contentType}/${editRow.value.id}`, {
      translated_text: editingText.value,
    })
    editRow.value.translated_text = editingText.value
    editRow.value = null
    toastOk(message, tr('译文已保存'))
    await load()
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}
function editKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing && e.keyCode !== 229) {
    e.preventDefault()
    saveEdit()
  }
}

// 行内一键清空译文：空串 PATCH 即清空，后端会把 is_translated 回退 0。
async function clearText(row: Row) {
  try {
    await api.patch(`/api/current/texts/${props.contentType}/${row.id}`, {
      translated_text: '',
    })
    row.translated_text = ''
    toastOk(message, tr('译文已清空'))
    await load()
  } catch (e) {
    toastError(message, e)
  }
}

const { selectedIds, selectionColumn, resetSelection, beginSelection } = useTranslationSelection<Row>({
  unit: '条',
  pageRows: () => rows.value,
  filteredIds: async () => {
    const params = new URLSearchParams({
      filter_mode: query.filter_mode, search: query.search, character: query.character,
    })
    const data = await api.get<{ ids: number[] }>(
      `/api/current/texts/${props.contentType}/ids?${params}`)
    return data.ids
  },
  escapeBlocked: () => !!(editRow.value || selectionConfirm.value || roleModalVisible.value || replaceVisible.value ||
    contextVisible.value || guideVisible.value || failedDialogVisible.value ||
    crossImportVisible.value || importVisible.value || exportVisible.value ||
    embeddedDialogVisible.value || languageRow.value),
})

const selectionConfirm = ref(false)
const startingSelected = ref(false)
const selectionLabel = computed(() => selectedIds.value.length
  ? `${tr('已选')} ${selectedIds.value.length} ${tr('条（跨页）')}` : '')
watch(selectedIds, () => { selectionConfirm.value = false })
watch(() => session.currentProject, resetSelection)

function confirmSelected() {
  if (!selectedIds.value.length || startingSelected.value || isRunning.value || !ensureModel()) return
  beginSelection() // 使之前尚未返回的「全选筛选结果」失效
  selectionConfirm.value = true
}

async function translateSelected() {
  if (!selectionConfirm.value || startingSelected.value || !selectedIds.value.length) return
  selectionConfirm.value = false
  if (!ensureModel()) return
  const body = { project: session.currentProject, ids: [...selectedIds.value] }
  startingSelected.value = true
  try {
    await runJob(
      () => api.post(`/api/current/texts/${props.contentType}/translate-selected`, body),
      onTranslateJobDone,
      { emptyMessage: '选中项中没有待翻译的内容' })
  } finally {
    startingSelected.value = false
  }
}

async function clearSelected() {
  if (!selectedIds.value.length) return
  const current = beginSelection()
  try {
    const data = await api.post<{ cleared: number }>(
      `/api/current/texts/${props.contentType}/clear`,
      { ids: selectedIds.value })
    toastOk(message, `${tr('已清空 ')}${data.cleared}${tr(' 条译文')}`)
    if (current()) resetSelection()
    await load()
  } catch (e) {
    toastError(message, e)
  }
}

function submitSearch() {
  window.clearTimeout(searchTimer)
  query.page = 0
  resetSelection()  // 搜索范围变了，旧选择作废
  void load()
}

// ---- 翻译模式（深度/轻量/纯批量 + 细粒度开关，存项目 meta） ----
interface TranslateFlags {
  term_extract: boolean
  glossary: boolean
  names: boolean
  style_guide: boolean
  character_profile: 'full' | 'advice_only' | 'off'
  context: boolean
}
interface TranslateOptionsResponse {
  preset: string
  flags: TranslateFlags
  context_lines: number
}
const translatePreset = ref('deep')
const translateFlags = ref<TranslateFlags>({
  term_extract: true, glossary: true, names: true, style_guide: true,
  character_profile: 'full', context: true,
})
const contextLines = ref(3)
const tuneOpen = ref(false)
const savingOptions = ref(false)

const contextLinesLabel = computed(() => isDialogue.value ? tr('参考台词数') : tr('参考文本数'))
const batchLinesLabel = computed(() => isDialogue.value ? tr('每批句数') : tr('每批条数'))

const presetLabels: Record<string, string> = {
  deep: '深度', light: '轻量', bulk: '纯批量', custom: '自定义',
}
const presetHints: Record<string, string> = {
  deep: '全效果：人物特征 + 术语提取 + 风格指南 + 上下文（质量优先）',
  light: '轻量：仅术语表与「翻译建议」注入（成本减半）',
  bulk: '纯批量：无任何附加效果（最快最省）',
  custom: '自定义：手动微调了开关',
}
const presetOptions = computed(() => [
  { get label() { return tr('深度') }, value: 'deep' },
  { get label() { return tr('轻量') }, value: 'light' },
  { get label() { return tr('纯批量') }, value: 'bulk' },
  ...(translatePreset.value === 'custom'
    ? [{ get label() { return tr('自定义') }, value: 'custom' }] : []),
])
const profileOptions = [
  { get label() { return tr('全量') }, value: 'full' },
  { get label() { return tr('仅翻译建议') }, value: 'advice_only' },
  { get label() { return tr('关闭') }, value: 'off' },
]

async function loadTranslateOptions() {
  try {
    const data = await api.get<TranslateOptionsResponse>(
      '/api/current/translate-options')
    translatePreset.value = data.preset
    translateFlags.value = data.flags
    if (typeof data.context_lines === 'number') {
      contextLines.value = data.context_lines
    }
  } catch { /* 无项目/接口失败不挡页面 */ }
}

async function applyPreset(v: string) {
  if (v === 'custom' || savingOptions.value) return
  savingOptions.value = true
  try {
    const data = await api.put<TranslateOptionsResponse>(
      '/api/current/translate-options', { preset: v })
    translatePreset.value = data.preset
    translateFlags.value = data.flags
    if (typeof data.context_lines === 'number') {
      contextLines.value = data.context_lines
    }
    toastOk(message, `${tr('翻译模式：')}${tr(presetLabels[v] || v)}`)
  } catch (e) {
    toastError(message, e)
  } finally {
    savingOptions.value = false
  }
}

async function setFlag(key: keyof TranslateFlags, value: boolean | string) {
  if (savingOptions.value) return
  savingOptions.value = true
  try {
    const data = await api.put<TranslateOptionsResponse>(
      '/api/current/translate-options', { flags: { [key]: value } })
    translatePreset.value = data.preset
    translateFlags.value = data.flags
    if (typeof data.context_lines === 'number') {
      contextLines.value = data.context_lines
    }
  } catch (e) {
    toastError(message, e)
    await loadTranslateOptions()
  } finally {
    savingOptions.value = false
  }
}

async function setContextLines(value: number | null) {
  if (savingOptions.value || value === null) return
  const next = Math.max(0, Math.trunc(value))
  const prev = contextLines.value
  if (next === prev) return
  contextLines.value = next
  savingOptions.value = true
  try {
    const data = await api.put<TranslateOptionsResponse>(
      '/api/current/translate-options', { context_lines: next })
    translatePreset.value = data.preset
    translateFlags.value = data.flags
    contextLines.value = data.context_lines
  } catch (e) {
    contextLines.value = prev
    toastError(message, e)
  } finally {
    savingOptions.value = false
  }
}

// 字面替换：当前筛选范围的全部页；预览签名防止后台翻译变化后误改。
interface ReplacementPreview {
  count: number
  occurrences: number
  digest: string
  samples: Array<{ id: number; original_text: string; before: string; after: string }>
}
const replaceVisible = ref(false)
const replaceForm = reactive({ find: '', replacement: '' })
const replacePreview = ref<ReplacementPreview | null>(null)
const replacing = ref(false)
watch(() => [replaceForm.find, replaceForm.replacement, query.search,
  query.filter_mode, query.character, props.contentType], () => { replacePreview.value = null })
async function replaceTexts(apply = false) {
  if (replacing.value || !replaceForm.find || (apply && !replacePreview.value)) return
  replacing.value = true
  const request = {
    ...replaceForm, filter_mode: query.filter_mode,
    search: query.search, character: query.character,
    expected_digest: apply ? replacePreview.value!.digest : '',
  }
  try {
    const data = await api.post<ReplacementPreview>(
      `/api/current/texts/${props.contentType}/replace`, request)
    if (apply) {
      toastOk(message, `${tr('已替换 ')}${data.count}${tr(' 条译文中的 ')}${data.occurrences}${tr(' 处文字')}`)
      replacePreview.value = null
      await load()
    } else {
      replacePreview.value = data
    }
  } catch (e) {
    replacePreview.value = null
    toastError(message, e)
  } finally {
    replacing.value = false
  }
}

// ---- 导出翻译文本（快照当前筛选，避免导出期间改动造成歧义） ----
const exportVisible = ref(false)
const importVisible = ref(false)
const exportFilter = ref<{
  content_type: 'dialogue' | 'ui'; filter_mode: string; search: string; character: string
} | null>(null)
function openExport() {
  exportFilter.value = {
    content_type: props.contentType,
    filter_mode: query.filter_mode,
    search: query.search,
    character: query.character,
  }
  exportVisible.value = true
}
function openImport() {
  exportFilter.value = {
    content_type: props.contentType,
    filter_mode: query.filter_mode,
    search: query.search,
    character: query.character,
  }
  importVisible.value = true
}
async function onImported() {
  await load()
  await session.refresh()
}

// ---- 服务端排序（单列受控） ----
const sortableKeys = computed(() =>
  isDialogue.value ? ['original_text', 'character'] : ['original_text'])

function onSorterChange(sorter: DataTableSortState | null) {
  if (sorter && sorter.order && sortableKeys.value.includes(String(sorter.columnKey))) {
    query.sort_by = String(sorter.columnKey)
    query.sort_order = sorter.order === 'descend' ? 'desc' : 'asc'
  } else {
    query.sort_by = ''
    query.sort_order = 'asc'
  }
  query.page = 0
  load()
}

/** 列的受控排序态 */
function sortOrderOf(key: string): 'ascend' | 'descend' | false {
  if (query.sort_by !== key) return false
  return query.sort_order === 'desc' ? 'descend' : 'ascend'
}

// ---- 单条翻译 ----
async function translateOne(row: Row) {
  if (!ensureModel()) return
  translatingIds.value.add(row.id)
  try {
    const data = await api.post<{ translated_text: string }>(
      `/api/current/texts/${props.contentType}/${row.id}/translate`)
    row.translated_text = data.translated_text
    await session.refresh()
  } catch (e) {
    toastError(message, e)
  } finally {
    translatingIds.value.delete(row.id)
  }
}

// ---- 批量翻译（任务）：终态后刷新表格与统计；有失败条目时自动打开核验对话框 ----
async function onTranslateJobDone() {
  await load()
  await loadFailedCount()
  if (failedBatchCount.value > 0) failedDialogVisible.value = true
}

// ---- 模型门禁：没配模型的翻译动作一律不发请求，点击去配置 ----
function ensureModel(): boolean {
  if (session.hasTranslator) return true
  void router.push('/settings?new=1')
  return false
}

async function translatePage() {
  if (!ensureModel()) return
  await runJob(
    () => api.post(`/api/current/texts/${props.contentType}/translate-page`, { ...query }),
    onTranslateJobDone,
    { emptyMessage: '本页没有待翻译的内容' })
}

// ---- 全部翻译二级菜单：全部 / 当前筛选 / 指定角色，启动前先确认 ----
//（已发出的请求可能计费，点错代价大——确认框是主要防呆）
const dialog = useDialog()
const roleModalVisible = ref(false)
const rolePick = ref('')

const roleOptions = computed(() =>
  characters.value.filter((c) => c.value))

const translateMenuOptions = computed(() => [
  { key: 'all', get label() { return tr('翻译全部未翻译') } },
  { key: 'filtered', label: `${tr('翻译当前筛选（共 ')}${total.value}${tr(' 条）')}`, disabled: total.value === 0 },
  ...(isDialogue.value ? [{ key: 'role', get label() { return tr('翻译指定角色…') } }] : []),
  { key: 'page', label: `${tr('翻译本页（')}${rows.value.length}${tr(' 条）')}` },
])

// ---- 导出/导入/更多（L2/L3 收纳） ----
function onTranslateExtra(key: string) {
  if (key === 'page') void translatePage()
  else if (key === 'tune') tuneOpen.value = !tuneOpen.value
}

const exportMenuOptions = [
  { key: 'texts', get label() { return tr('导出译文…') } },
  { key: 'game', get label() { return tr('去导出游戏') } },
]

function onExportMenu(key: string) {
  if (key === 'texts') openExport()
  else void router.push('/export')
}

const importMenuOptions = [
  { key: 'texts', get label() { return tr('导入译文…') } },
  { key: 'project', get label() { return tr('从其他项目导入…') } },
]

function onImportMenu(key: string) {
  if (key === 'texts') openImport()
  else crossImportVisible.value = true
}

const moreMenuOptions = computed<DropdownOption[]>(() => [
  ...(isDialogue.value ? [{ key: 'style', get label() { return tr('风格指南') } }] : []),
  { key: 'replace', get label() { return tr('查找并替换译文') } },
  ...(isDialogue.value ? [] : [
    { type: 'divider', key: 'd-more' },
    { key: 'hints', get label() { return tr('高级：重建上下文') } },
  ]),
])

function onMoreMenu(key: string) {
  if (key === 'style') openStyleGuide()
  else if (key === 'replace') { replacePreview.value = null; replaceVisible.value = true }
  else if (key === 'hints') void rebuildHints()
}

// ---- 行内「更多」（上下文/源语言详情/清空；选区态下行内动作整体隐藏） ----
const languageRow = ref<Row | null>(null)
function rowMenu(r: Row): DropdownOption[] {
  return [
    { key: 'context', get label() { return tr('上下文') } },
    { key: 'language', get label() { return tr('语言详情 / 纠正源语言') } },
    ...(r.translated_text ? [{ key: 'clear', get label() { return tr('清空译文') } }] : []),
  ]
}

function onRowMenu(key: string, r: Row) {
  if (key === 'context') {
    void showContext(r)
  } else if (key === 'language') {
    languageRow.value = r
  } else if (key === 'clear') {
    dialog.warning({
      maskClosable: false,
      get title() { return tr('清空译文') },
      content: `${tr('确定清空「')}${r.original_text.slice(0, 24)}${r.original_text.length > 24 ? '…' : ''}${tr('」的译文？清空后回到未翻译。')}`,
      positiveText: tr('清空'),
      negativeText: tr('取消'),
      onPositiveClick: () => clearText(r),
    })
  }
}

// 搜索防抖（输入即搜，替代独立搜索按钮）
let searchTimer: number | undefined
watch(() => query.search, () => {
  resetSelection()
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    query.page = 0
    resetSelection()
    void load()
  }, 300)
})

function confirmTranslate(title: string, content: string, request: () => Promise<{ job_id: string | null; message?: string }>, emptyMessage: string) {
  if (!ensureModel()) return
  dialog.warning({
    maskClosable: false,
    title,
    content,
    positiveText: tr('开始翻译'),
    negativeText: tr('取消'),
    onPositiveClick: () => void runJob(request, onTranslateJobDone, { emptyMessage }),
  })
}

function onTranslateMenu(key: string) {
  if (key === 'all') {
    confirmTranslate(
      '全部翻译',
      '将翻译所有未翻译的文本。可在任务进度中选择「本批完成后停止」或「立即中止」。已发出的请求可能计费。',
      () => api.post(`/api/current/texts/${props.contentType}/translate-all`),
      '没有待翻译的内容')
  } else if (key === 'filtered') {
    confirmTranslate(
      '翻译当前筛选',
      `${tr('将翻译当前筛选结果（共 ')}${total.value}${tr(' 条）中未翻译的部分。确定开始？')}`,
      () => api.post(`/api/current/texts/${props.contentType}/translate-all`, {
        filter_mode: query.filter_mode, search: query.search, character: query.character,
      }),
      '筛选范围内没有待翻译的内容')
  } else if (key === 'role') {
    rolePick.value = ''
    roleModalVisible.value = true
  } else {
    onTranslateExtra(key)  // page / tune
  }
}

async function startRoleTranslate() {
  if (!ensureModel()) return
  if (!rolePick.value) {
    message.warning(tr('请选择角色'))
    return
  }
  roleModalVisible.value = false
  await runJob(
    () => api.post(`/api/current/texts/${props.contentType}/translate-all`, {
      character: rolePick.value,
    }),
    onTranslateJobDone,
    { emptyMessage: '该角色没有待翻译的台词' })
}

// ---- 上下文对话框 ----
const contextVisible = ref(false)
const contextRows = ref<{ before: Row[]; after: Row[] }>({ before: [], after: [] })
const contextTarget = ref<Row | null>(null)

async function showContext(row: Row) {
  try {
    contextRows.value = await api.get(
      `/api/current/texts/${props.contentType}/${row.id}/context?n=5`)
    contextTarget.value = row
    contextVisible.value = true
  } catch (e) {
    toastError(message, e)
  }
}

// ---- 重建上下文（UI 字符串） ----
async function rebuildHints() {
  await runJob(
    () => api.post(`/api/current/texts/ui/hints/rebuild`),
    () => load())
}

// ---- 提取内嵌文本（UI 字符串） ----
const embeddedDialogVisible = ref(false)
const initialTab = ref<'risk' | 'check' | 'selected'>()
const { isActive } = usePageActivation()
watch(() => isActive.value && !isDialogue.value && router.currentRoute.value, route => {
  if (!route || route.path !== '/strings') return
  const target = route.query.review
  if (target === 'risk' || target === 'check' || target === 'selected' || target === 'open') {
    initialTab.value = target === 'open' ? undefined : target
    embeddedDialogVisible.value = true
    void router.replace('/strings')
  }
}, { immediate: true })
// ---- 风格指南（对话） ----
const guideVisible = ref(false)
const guideText = ref('')
const guideGenerating = ref(false)

async function openStyleGuide() {
  const data = await api.get<{ style_guide: string }>('/api/current/style-guide')
  guideText.value = data.style_guide
  guideVisible.value = true
}

async function generateGuide() {
  guideGenerating.value = true
  try {
    const data = await api.post<{ style_guide: string }>(
      '/api/current/style-guide/generate')
    guideText.value = data.style_guide
    toastOk(message, tr('风格指南已生成，可编辑后保存'))
  } catch (e) {
    toastError(message, e)
  } finally {
    guideGenerating.value = false
  }
}

async function saveGuide() {
  await api.put('/api/current/style-guide', { style_guide: guideText.value })
  toastOk(message, tr('风格指南已保存，后续翻译将按此风格执行'))
  guideVisible.value = false
}

// ---- 表格列 ----
const columns = computed<DataTableColumns<Row>>(() => {
  const cols: DataTableColumns<Row> = [
    selectionColumn,
    { title: '#', key: 'id', width: 60 },
  ]
  if (isDialogue.value) {
    cols.push({ get title() { return tr('角色') }, key: 'character', width: 90,
                sorter: true, sortOrder: sortOrderOf('character'),
                render: (r) => r.character || tr('旁白') })
  }
  cols.push({
    get title() { return tr('原文') }, key: 'original_text',
    sorter: true, sortOrder: sortOrderOf('original_text'),
    render: (r) => h('span', { style: 'white-space: pre-wrap' }, r.original_text),
  })
  cols.push({
    get title() { return tr('译文（点击编辑）') }, key: 'translated_text',
    render: (r) => {
      return h('span', {
        class: r.translated_text ? undefined : 'rt-t3',
        style: 'cursor: text; display: block; min-height: 20px; white-space: pre-wrap',
        onClick: () => { if (!hasActiveTextSelection()) startEdit(r) },
      }, r.translated_text || '（点击输入译文）')
    },
  })
  cols.push({
    get title() { return tr('操作') }, key: 'actions', width: 130,
    render: (r) => {
      // 选区态隐藏行内动作（避免与批量操作混淆）
      if (selectedIds.value.length) return null
      return h(NSpace, { size: 4 }, () => [
        h(NButton, {
          size: 'tiny', type: 'primary', quaternary: true,
          loading: translatingIds.value.has(r.id),
          disabled: !session.hasTranslator,
          onClick: () => translateOne(r),
        }, () => tr('AI翻译')),
        h(NDropdown, { options: rowMenu(r), onSelect: (k: string) => onRowMenu(k, r) }, () =>
          h(NButton, {
            size: 'tiny', quaternary: true,
            renderIcon: renderIcon(EllipsisHorizontalOutline), get title() { return tr('更多') },
          })),
      ])
    },
  })
  return cols
})

onMounted(() => {
  load()
  loadCharacters()
  void loadTranslateOptions()
})

// 切走时清防抖，返回时保留查询和分页。
onActivated(() => {
  void loadTranslateOptions()
})
onDeactivated(() => {
  selectionConfirm.value = false
  embeddedDialogVisible.value = false
  languageRow.value = null
  window.clearTimeout(searchTimer)
})
usePageScroll(load)

watch(() => [query.filter_mode, query.character], () => {
  query.page = 0
  resetSelection()  // 筛选范围变了，旧选择作废
  load()
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="title" :help-section="isDialogue ? '6,8' : '5,8'" />
        </template>
        <template #actions>
          <div class="toolbar-actions-stack">
            <span class="selection-announcement" role="status" aria-live="polite">{{ selectionLabel }}</span>
            <!-- L4 选区态：与默认操作共享同一网格槽位，避免窄宽/中英文下高度跳动 -->
            <div
              class="toolbar-actions-group"
              :class="{ 'toolbar-actions-group--inactive': !selectedIds.length }"
              :aria-hidden="!selectedIds.length ? 'true' : undefined"
              :inert="!selectedIds.length || undefined"
            >
              <span class="selection-count rt-primary" aria-hidden="true"
                    :data-reserve="`${tr('已选')} 8888 ${tr('条（跨页）')}`">
                <strong>{{ selectionLabel }}</strong>
              </span>
              <n-button size="small" type="primary" :render-icon="renderIcon(LanguageOutline)"
                        :loading="startingSelected" :disabled="isRunning || loading" @click="confirmSelected">
                {{ tr('翻译选中（') }}{{ selectedIds.length }}）
              </n-button>
              <PersistentConfirm @positive-click="clearSelected">
                <template #trigger>
                  <n-button size="small" type="warning">{{ tr('清空所选译文') }}</n-button>
                </template>
                {{ tr('确认清空所选') }} {{ selectedIds.length }} {{ tr('条译文？清空后回到「未翻译」，可重新翻译。') }}
              </PersistentConfirm>
              <n-button size="small" quaternary @click="resetSelection">{{ tr('取消选择（Esc）') }}</n-button>
            </div>

            <div
              class="toolbar-actions-group"
              :class="{ 'toolbar-actions-group--inactive': Boolean(selectedIds.length) }"
              :aria-hidden="selectedIds.length ? 'true' : undefined"
              :inert="Boolean(selectedIds.length) || undefined"
            >
              <!-- L1 主操作：开始翻译（带作用域菜单）+ 当前模式 chip -->
              <n-tooltip v-if="!session.hasTranslator" trigger="hover">
                <template #trigger>
                  <n-button size="small" type="warning"
                            :render-icon="renderIcon(LanguageOutline)"
                            @click="router.push('/settings?new=1')">
                    {{ tr('开始翻译') }}
                  </n-button>
                </template>
                {{ tr('还没配置模型，点击去配置（翻译质量与成本都由模型决定）') }}
              </n-tooltip>
              <n-dropdown v-else :options="translateMenuOptions" @select="onTranslateMenu">
                <n-button size="small" type="primary" :render-icon="renderIcon(LanguageOutline)">
                  {{ tr('开始翻译') }}<n-icon style="margin-left: 4px"><chevron-down-outline /></n-icon>
                </n-button>
              </n-dropdown>
              <!-- 翻译模式：可见可点（藏进菜单会被当成纯文本标签） -->
              <n-select
                :value="translatePreset" size="small" style="width: 104px"
                :options="presetOptions" :disabled="savingOptions"
                @update:value="applyPreset"
              />
              <n-button size="small" quaternary @click="tuneOpen = !tuneOpen">
                {{ tuneOpen ? tr('收起微调') : tr('微调') }}
              </n-button>

              <!-- L2 次操作：数据交换与事件 -->
              <n-dropdown :options="exportMenuOptions" @select="onExportMenu">
                <n-button size="small" :render-icon="renderIcon(ShareOutline)">
                  {{ tr('导出') }}<n-icon style="margin-left: 4px"><chevron-down-outline /></n-icon>
                </n-button>
              </n-dropdown>
              <n-dropdown :options="importMenuOptions" @select="onImportMenu">
                <n-button size="small" :render-icon="renderIcon(DownloadOutline)">
                  {{ tr('导入') }}<n-icon style="margin-left: 4px"><chevron-down-outline /></n-icon>
                </n-button>
              </n-dropdown>
              <n-button v-if="!isDialogue" size="small" type="primary" secondary @click="embeddedDialogVisible = true">{{ tr('内嵌文本审查') }}</n-button>
              <n-button
                v-if="failedBatchCount > 0" size="small" type="warning"
                :render-icon="renderIcon(WarningOutline)" @click="failedDialogVisible = true"
              >{{ tr('失败条目 (') }}{{ failedBatchCount }})</n-button>

              <!-- 手动刷新（每页常驻可见） -->
              <n-button size="small" quaternary :loading="loading"
                        :render-icon="renderIcon(RefreshOutline)" :title="tr('刷新')" :aria-label="tr('刷新')" @click="load" />

              <!-- L3 更多：低频/高级 -->
              <n-dropdown :options="moreMenuOptions" @select="onMoreMenu">
                <n-button size="small" quaternary :render-icon="renderIcon(EllipsisHorizontalOutline)"
                          :title="tr('更多')" :aria-label="tr('更多')" />
              </n-dropdown>
            </div>
          </div>
        </template>
      </page-toolbar>
      <div class="page-filters">
        <list-search v-model:value="query.search" :placeholder="tr('搜索原文/译文（输入即搜）')"
                     @submit="submitSearch" />
        <n-radio-group v-model:value="query.filter_mode" size="small">
          <n-radio-button value="all">{{ tr('全部') }}</n-radio-button>
          <n-radio-button value="untranslated">{{ tr('未翻译') }}</n-radio-button>
          <n-radio-button value="translated">{{ tr('已翻译') }}</n-radio-button>
        </n-radio-group>
        <n-select
          v-if="isDialogue"
          v-model:value="query.character" size="small" style="width: 200px"
          :options="characters" :placeholder="tr('角色筛选')"
        />
      </div>
    </template>

    <n-text v-if="isDialogue" depth="3" class="page-hint">
      {{ tr('人名和角色分析可逐步补充，不必全员完成即可翻译；建议先设定主要角色的译名，减少人名不一致。') }}
    </n-text>

    <context-hint
      v-if="isDialogue && session.hasTranslator && (session.stats.dialogue?.untranslated ?? 0) > 0"
      storage-key="rt.hint.dialogue.trial"
      :text="tr('建议先「翻译指定角色」或试译 10 条确认效果，再用「全部翻译」批量推进——先花几分钱验证，避免一次性大量消耗。')"
    />

    <!-- 本次翻译设置（L1 菜单/模式 chip 打开；模式选择已并入 L1 菜单底部） -->
    <n-card v-if="tuneOpen" size="small" style="margin-bottom: 10px">
      <n-space vertical>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('模式') }}</n-text>
          <n-select
            :value="translatePreset" size="small" style="width: 110px"
            :options="presetOptions" :disabled="savingOptions"
            @update:value="applyPreset"
          />
          <n-text depth="3" class="rt-fs12">{{ tr(presetHints[translatePreset]) }}</n-text>
        </n-space>
        <n-space align="center" wrap>
          <n-space align="center">
            <n-text class="rt-fs12">{{ tr('术语提取') }}</n-text>
            <n-switch :value="translateFlags.term_extract" size="small"
                      :disabled="savingOptions"
                      @update:value="(v: boolean) => setFlag('term_extract', v)" />
          </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('术语表注入') }}</n-text>
          <n-switch :value="translateFlags.glossary" size="small"
                    :disabled="savingOptions"
                    @update:value="(v: boolean) => setFlag('glossary', v)" />
        </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('人名表') }}</n-text>
          <n-switch :value="translateFlags.names" size="small"
                    :disabled="savingOptions"
                    @update:value="(v: boolean) => setFlag('names', v)" />
        </n-space>
        <n-space align="center">
          <n-text class="rt-fs12">{{ tr('风格指南') }}</n-text>
          <n-switch :value="translateFlags.style_guide" size="small"
                    :disabled="savingOptions"
                    @update:value="(v: boolean) => setFlag('style_guide', v)" />
        </n-space>
          <n-space align="center">
            <n-text class="rt-fs12">{{ tr('角色特征') }}</n-text>
            <n-select
              :value="translateFlags.character_profile" size="small" style="width: 120px"
              :options="profileOptions" :disabled="savingOptions"
              @update:value="(v: string) => setFlag('character_profile', v)"
            />
          </n-space>
        </n-space>
        <n-space align="center" wrap>
          <n-space align="center">
            <n-text class="rt-fs12">{{ tr('上下文') }}</n-text>
            <n-switch :value="translateFlags.context" size="small"
                      :disabled="savingOptions"
                      @update:value="(v: boolean) => setFlag('context', v)" />
          </n-space>
          <n-space align="center">
            <n-text class="rt-fs12">{{ contextLinesLabel }}</n-text>
            <n-input-number
              :value="contextLines" size="small" style="width: 96px"
              :min="0" :max="200" :precision="0"
              :disabled="!translateFlags.context || savingOptions"
              @update:value="setContextLines"
            />
          </n-space>
          <n-space align="center">
            <n-text class="rt-fs12">{{ batchLinesLabel }}</n-text>
            <n-text depth="3" class="rt-fs12">{{ tr('自动调整') }}</n-text>
          </n-space>
        </n-space>
        <n-text depth="3" class="rt-fs12">
          {{ tr('单句取前后各最多') }} {{ contextLines }} {{ tr('条，批量只取批首前文。可用空间不足时会减少。') }}
        </n-text>
      </n-space>
    </n-card>

    <n-data-table
      :columns="columns" :data="rows" :loading="loading"
      :row-key="(r: Row) => r.id" size="small" :scroll-x="900"
      @update:sorter="onSorterChange"
    >
      <template #empty><n-empty :description="tr('暂无文本')" /></template>
    </n-data-table>

    <embedded-workspace v-if="embeddedDialogVisible" :initial-tab="initialTab" @close="embeddedDialogVisible = false; initialTab = undefined" @changed="load" />

    <n-modal :show="!!languageRow" preset="card" :title="tr('本行语言详情')"
             style="width: min(1040px, 96vw)" :mask-closable="false"
             @update:show="v => { if (!v) languageRow = null }">
      <project-language-panel v-if="languageRow"
        :focus-row="{
          contentType: props.contentType, id: languageRow.id, original: languageRow.original_text,
          file: languageRow.file_path, line: languageRow.line_number, label: languageRow.label,
        }"
        @changed="load" />
    </n-modal>

    <n-modal v-model:show="selectionConfirm" preset="dialog" :title="tr('翻译选中')"
             :mask-closable="false" :positive-text="tr('开始翻译')" :negative-text="tr('取消')"
             @positive-click="translateSelected">
      {{ tr('仅翻译选中的') }} {{ selectedIds.length }} {{ tr('条') }}{{ isDialogue ? tr('对话') : tr('字符串') }}{{ tr('中尚未翻译的内容，保留已有译文。') }}
    </n-modal>

    <n-modal :mask-closable="false" v-model:show="roleModalVisible" preset="card" :title="tr('翻译指定角色')"
             style="width: min(420px, 96vw)">
      <n-space vertical>
        <n-text depth="3" class="rt-fs12">
          {{ tr('只翻译该角色的未翻译台词，其他角色与页面筛选都不受影响。') }}
        </n-text>
        <n-select v-model:value="rolePick" :options="roleOptions" filterable
                  :placeholder="tr('选择角色')" />
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button @click="roleModalVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" :disabled="!rolePick" @click="startRoleTranslate">
            {{ tr('开始翻译') }}
          </n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal :show="!!editRow" preset="card" :title="tr('编辑译文')"
             style="width: min(960px, 96vw)" :mask-closable="false" :close-on-esc="false"
             :closable="false">
      <n-space vertical>
        <n-text depth="3">{{ tr('原文 · #') }}{{ editRow?.id }}</n-text>
        <div style="white-space: pre-wrap; overflow-wrap: anywhere; max-height: 25vh; overflow: auto">{{ editRow?.original_text }}</div>
        <n-input v-model:value="editingText" type="textarea" autofocus :disabled="saving"
                 :autosize="{ minRows: 8, maxRows: 18 }" @keydown="editKeydown" />
        <n-text depth="3">{{ tr('Enter 换行，Ctrl / ⌘ + Enter 保存。保存失败时保留草稿。') }}</n-text>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="saving" @click="editRow = null">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="saving" @click="saveEdit">{{ tr('保存') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal v-model:show="replaceVisible" preset="card" :title="tr('查找并替换译文')"
             style="width: min(960px, 96vw)" :mask-closable="false" :closable="!replacing"
             :close-on-esc="!replacing">
      <n-space vertical>
        <n-text>{{ tr('范围：当前') }}{{ title }}{{ tr('的筛选结果（所有页）。只替换译文，按字面匹配、区分大小写。') }}</n-text>
        <n-input v-model:value="replaceForm.find" :disabled="replacing" :placeholder="tr('查找，例如：阿米')" />
        <n-input v-model:value="replaceForm.replacement" :disabled="replacing" :placeholder="tr('替换为，例如：亚美（留空即删除匹配文字）')" />
        <n-text v-if="replacePreview">{{ tr('匹配') }} {{ replacePreview.count }} {{ tr('条译文，共') }} {{ replacePreview.occurrences }} {{ tr('处。下方预览前 30 条，请检查人名、变量和标签是否会被误改。') }}</n-text>
        <div v-if="replacePreview" class="modal-scroll">
          <div v-for="sample in replacePreview.samples" :key="sample.id"
               style="padding: 10px 0; border-bottom: 1px solid var(--rt-border); white-space: pre-wrap; overflow-wrap: anywhere">
            <div>#{{ sample.id }} · {{ sample.original_text }}</div>
            <div>{{ tr('替换前：') }}{{ sample.before }}</div>
            <div>{{ tr('替换后：') }}{{ sample.after }}</div>
          </div>
        </div>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="replacing" @click="replaceVisible = false">{{ tr('关闭') }}</n-button>
          <n-button :loading="replacing" :disabled="!replaceForm.find" @click="replaceTexts()">{{ tr('预览') }}</n-button>
          <n-button type="primary" :loading="replacing" :disabled="!replacePreview?.count"
                    @click="replaceTexts(true)">{{ tr('确认替换') }} {{ replacePreview?.count || 0 }} {{ tr('条') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <!-- 上下文对话框 -->
    <n-modal :mask-closable="false" v-model:show="contextVisible" preset="card" :title="tr('上下文')" style="width: min(640px, 96vw)">
      <div v-if="contextTarget" class="rt-fs13">
        <div v-for="r in contextRows.before" :key="'b' + r.id" class="rt-t3" style="padding: 2px 0">
          {{ r.character || tr('旁白') }}: {{ r.original_text }}
          <span v-if="r.translated_text" class="rt-primary">→ {{ r.translated_text }}</span>
        </div>
        <div style="background: var(--rt-warningBg); padding: 4px 6px; border-radius: 4px; margin: 4px 0">
          <b>{{ contextTarget.character || tr('旁白') }}: {{ contextTarget.original_text }}</b>
        </div>
        <div v-for="r in contextRows.after" :key="'a' + r.id" class="rt-t3" style="padding: 2px 0">
          {{ r.character || tr('旁白') }}: {{ r.original_text }}
          <span v-if="r.translated_text" class="rt-primary">→ {{ r.translated_text }}</span>
        </div>
      </div>
    </n-modal>

    <!-- 导出翻译文本对话框 -->
    <export-texts-dialog
      v-model:show="exportVisible" :preset-types="[contentType]"
      :filter-scope="exportFilter"
    />

    <!-- 导入翻译文本对话框 -->
    <import-texts-dialog
      v-model:show="importVisible" :preset-types="[contentType]"
      :filter-scope="exportFilter" @imported="onImported"
    />

    <import-from-project-dialog
      v-model:show="crossImportVisible" :preset-types="[contentType]"
      @imported="onImported"
    />

    <!-- 失败批次核验对话框 -->
    <failed-batches-dialog
      v-model:show="failedDialogVisible" :content-type="contentType"
      @changed="load"
    />

    <!-- 风格指南对话框 -->
    <n-modal :mask-closable="false" v-model:show="guideVisible" preset="card" :title="tr('翻译风格指南')" style="width: min(720px, 96vw)">
      <n-input
        v-model:value="guideText" type="textarea" :autosize="{ minRows: 12, maxRows: 24 }"
        :placeholder="tr('描述译文的整体风格要求，AI 翻译时会遵循...')"
      />
      <template #footer>
        <n-space justify="end">
          <n-button :loading="guideGenerating" :render-icon="renderIcon(SparklesOutline)" @click="generateGuide">{{ tr('AI 生成') }}</n-button>
          <n-button @click="guideVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" @click="saveGuide">{{ tr('保存') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <template #foot>
      <pager :page="query.page + 1" :page-size="query.size" :item-count="total"
             @update:page="onPageChange" @update:page-size="onPageSizeChange" />
    </template>
  </page-shell>
</template>

<style scoped>
.selection-announcement {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.selection-count {
  display: grid;
  font-size: var(--rt-fs-xs);
  text-align: end;
  font-weight: bold;
}
.selection-count::before, .selection-count strong { grid-area: 1 / 1; }
.selection-count::before { content: attr(data-reserve); visibility: hidden; }
</style>
