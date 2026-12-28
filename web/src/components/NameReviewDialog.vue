<script setup lang="ts">
import { tr } from '../i18n'
import { jobTitle } from '../i18n/jobTitle'
import { jobStage } from '../i18n/jobStage'
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NAlert, NButton, NCheckbox, NIcon, NInput, NModal, NPagination,
  NSelect, NSpace, NSpin, NTag, NText, useDialog, useMessage } from 'naive-ui'
import { ArrowForwardOutline, CheckmarkOutline, LinkOutline, RefreshOutline, SearchOutline,
  OptionsOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { useJobTask } from '../composables/useJobTask'
import NameAdvice from './NameAdvice.vue'
import ReviewAI from './ReviewAI.vue'
import NameDecisionHistory from './NameDecisionHistory.vue'
import NameHighlight from './NameHighlight.vue'
import NameReviewPositionEditor from './NameReviewPositionEditor.vue'
import NameRolePolicyWorkspace from './NameRolePolicyWorkspace.vue'
import { useSessionStore } from '../stores/session'
import './nameReview.css'
import LiveActivityLine from './LiveActivityLine.vue'
import ProgressLine from './ProgressLine.vue'
import {
  buildContextHighlights,
  buildDiscoverySpans,
  buildRowHighlights,
  legacyDiscoverySpans,
  type HighlightSegment,
  type HighlightSpan,
  type HighlightablePosition,
  type UnknownSpan,
} from '../lib/nameHighlights'
import { type NameReviewLink as Link, type NameReviewPosition } from '../lib/nameReviewPositions'

interface ExcludedSpan { start: number; end: number; text: string; source_n: number; reason_code: string; rule_detail: string }
interface Entry {
  discovery?: DiscoveryAction
  source_parts?: {text:string; marked:boolean}[]
  target_parts?: {text:string; marked:boolean}[]
  key: string; fingerprint: string; kind: string; file: string; line: number
  original: string; raw: string; before: string; after: string; speaker: string
  status: string; confidence: string; reason: string; name?: string; proposed?: Record<number, string>
  bound?: number[]; candidates: number[]; links: Link[]; context: string[]; hits: string[]; linked: boolean
  reason_codes?: string[]; action_scope?: string; discovery_refs?: string[]
  unknown_spans?: UnknownSpan[]
  excluded_spans?: ExcludedSpan[]
  positions?: HighlightablePosition[]
  invalid_binding?: boolean
  is_translated?: boolean
  source_lang?: string; lang_source?: string; tl_language?: string
}
interface RoleSample { key: string; kind: string; original: string; raw: string; speaker: string; file: string; line: number }
interface RoleItem {
  speaker_kind?: 'occupation' | 'generic' | 'individual'
  id: number; variable: string; display_name: string; cn_name: string; keep_original: boolean
  effective_name: string; is_dynamic: boolean; dynamic_source_var?: string; aliases: string[]; lines_count: number
  is_anonymous: boolean; mention_rows: number; pending_rows?: number
  case_counts: { exact: number; lower: number; upper: number; other: number }
  samples: RoleSample[]; spoken_samples: string[]
  policy_mode: 'auto' | 'speaker_only' | 'proper' | 'review'
  auto_confirmed?: boolean; policy_paused: boolean; policy_paused_reason: string
  identity_primary_id: number | null; identity_is_primary: boolean
  identity_paused: boolean; identity_paused_reason: string
  suggested_mode: string; suggest_reason: string
}
interface SharedDynamicGroup {
  source_var: string; display_name: string; pending?: boolean; status: 'confirmed' | 'blocked' | 'suggested'
  primary_id: number; can_confirm_spelling: boolean; block_reasons: string[]
  has_hidden_state: boolean; has_player_input: boolean
  impact_rows: number; pending_rows?: number; samples: RoleSample[]
  members: { id: number; variable: string; display_name: string; cn_name: string; lines_count: number; def_file: string; def_line: number }[]
}
interface DuplicateGroup {
  display_name: string; pending?: boolean; status: 'grouped' | 'paused' | 'distinct' | 'suggested'
  primary_id: number | null; can_group: boolean; block_reasons: string[]
  impact_rows: number; pending_rows?: number; samples: RoleSample[]
  members: {
    id: number; variable: string; display_name: string; cn_name: string
    keep_original: boolean; effective_name: string; is_dynamic: boolean
    aliases: string[]; lines_count: number; policy_mode: string; spoken_samples: string[]
  }[]
}
interface ReadinessInfo {
  status: string; persisted_status?: string; preparing: boolean; stale: boolean
  needs_prepare?: boolean; job_id?: string; generation: number; scanned?: boolean
  last_success_generation?: number; last_success_at?: string; last_error?: string
  issues?: { code: string; message: string }[]
}
interface RoleReport {
  revision: number
  project_language?: string; role_issues_count: number
  speaker_suggestions: RoleItem[]; duplicate_groups: DuplicateGroup[]
  shared_dynamic_groups?: SharedDynamicGroup[]
  paused_alerts: { kind: string; message: string; character_id?: number; primary_id?: number }[]
  roles: RoleItem[]
  history: { id: number; revision: number; action: string; summary: string; created_at: string }[]
}
interface LanguageSettings {
  mode: 'auto' | 'locked' | 'und'
  project_language: string
  tl_target_language: string
  target?: {
    locale: string
    name: string
    native: string
    layer: string
    directory: string
    rtl?: boolean
  }
  detected: { summary: string; project: { language: string; confidence: string } }
  supported_languages: { code: string; name_zh: string; support_tier: string }[]
}
interface DiscoveryItem {
  word: string; norm: string; variants: string[]; count: number; row_count: number
  speakers: Record<string, number>; row_keys: string[]
  samples?: { key: string; kind: string; original: string; raw: string; speaker: string; file: string; line: number; spans?: UnknownSpan[] }[]
}
interface DiscoveryAction {
  id?: number; word: string; norm_word: string; updated_at: string
  kind?: 'add' | 'dismiss' | 'to-glossary'; created?: boolean
}
interface DiscoverySummary {
  compact?: boolean
  sentences: Record<string, { original: string; kind: string; speaker: string; hits: Record<string, number>; spans?: UnknownSpan[] }>
  word_count: number; row_count: number; items: DiscoveryItem[]
  dismissed: { norm_word: string; word: string; updated_at: string }[]
}

const props = defineProps<{
  initialCheck?: boolean
  initialConflict?: boolean
  initialView?: '' | 'roles' | 'discovery'
  characters: { id: number; original: string; variable: string; translated: string; keep_original: boolean }[]
}>()
const emit = defineEmits<{ close: []; changed: []; openCandidates: [] }>()
const dialog = useDialog()
const message = useMessage()
const session = useSessionStore()
const { runJob, isRunning, activeJob, showProgress } = useJobTask()

const tabs = [
  { key: 'ready', get title() { return tr('可直接关联') }, get hint() { return tr('翻译时自动使用，确认可固定。核对右侧预览，确认后名字会随人名表和原名开关变化。') } },
  { key: 'check', get title() { return tr('需要判断') }, get hint() { return tr('核对原文中提到的人物及其译名。相同称呼反复出现时，可先到“角色与称呼”统一设置。') } },
  { key: 'conflict', get title() { return tr('存在冲突') }, get hint() { return tr('疑似错译或关联失效，请核对原文、现有译文及角色。') } },
  { key: 'ignore', get title() { return tr('建议忽略') }, get hint() { return tr('AI 高置信判断为普通词、代词或省略。确认忽略后可在已处理中撤销。') } },
  { key: 'more', get title() { return tr('其他线索') }, get hint() { return tr('包含规则已排除的普通词、设置为正文不关联的名称，以及未发现人名的句子。未收录的名称可在“疑似新名”中查看。') } },
  { key: 'done', get title() { return tr('已处理') }, get hint() { return tr('疑似新名、已关联和已忽略的文本都在这里。名称可逐项撤销，文本可跨页批量撤销。') } },
] as const
type Tab = typeof tabs[number]['key']
type Choice = Pick<Entry, 'key' | 'fingerprint' | 'links' | 'proposed' | 'linked' | 'status'>
interface Result {
  selectable_total?: number
  chosen: Choice[]
  rows: Entry[]; total: number; page: number; tab: Tab; counts: Record<Tab, number>
  buckets?: Record<string, number>; occurrence_check?: number; role_check?: number
  role_issues?: number | null; discovery_words?: number | null
  reason_counts?: Record<string, number>; policy_revision?: number
  proposed: Record<number, string>; digest: string; ai_count: number; smart_count: number
  readiness?: ReadinessInfo; preparing?: boolean; stale?: boolean; job_id?: string; generation?: number
}
const scopes = [
  { value: 0, get label() { return tr('已译文本 · 人名候选') } }, { value: 1, get label() { return tr('含待翻译 · 人名候选') } },
  { value: 2, get label() { return tr('已译文本 · 全量') } }, { value: 3, get label() { return tr('全部文本（含待翻译）') } },
]
const labels: Record<string, string> = {
  discovery: '疑似新名处理', rule: '规则匹配', partial: '部分匹配', uncertain: '待核对', unknown: '未匹配',
  linked: '已关联', bind: 'AI 建议', ordinary: '普通词', omit: '代词或省略',
  wrong: '疑似错译', missing: '未收录角色', approved: '已确认', ignored: '已忽略',
}
const reasonLabels: Record<string, string> = {
  legacy_coverage: '旧关联覆盖不全', position_pending: '位置待核对',
  invalid_binding: '关联失效', duplicate_name: '重名未分组', duplicate_name_distinct: '重名不同人',
  shared_dynamic_name_ref: '动态名称待确认', shared_dynamic_confirmed: '已指定动态名称的译名',
  short_full_name_conflict: '短称与全名冲突', confirmed_surface_form: '已确认的姓名写法',
  spaceless_boundary_uncertain: '无法确定姓名范围',
  compound_name_boundary: '复合词边界待核对', cross_layer_unit: '跨翻译层单元',
  name_collision: '多个角色共用此名称', speaker_label_candidate: '可能是通用称呼', ambiguous_word: '也可能是普通词',
  case_variant: '大小写不同', alias_match: '角色别名', short_name: '短人名',
  policy_review: '需逐句确认', target_mismatch: '译名不匹配', reverse_only: '仅译文命中',
  linked_incomplete: '仍有未绑定', ui_speaker_label: '界面文字与角色同名',
  ui_identity_conflict: '界面文字对应多个角色',
  speaker_only_excluded: '已排除正文关联', ordinary_word_excluded: '普通词已排除',
  unknown_proper_noun: '含疑似新名', exact_unique: '规则精确匹配',
}
const projectEntry = ref(!props.initialCheck && !props.initialConflict && !props.initialView)
const viewMode = ref<'rows' | 'roles' | 'discovery'>(props.initialView || 'rows')
const roleReport = shallowRef<RoleReport | null>(null)
const roleKeys = ref<string[]>([])
const roleLoading = ref(false)
const langSettings = ref<LanguageSettings | null>(null)
const layerAudit = ref<{db_summary: {layers: {tl_language:string}[]}} | null>(null)
const policyBusy = ref(false)
const readiness = ref<ReadinessInfo | null>(null)
// The task window owns progress until the user sends the job to the background.
const inlineJob = computed(() =>
  isRunning.value && !activeJob.value?.dialogOpen ? activeJob.value : undefined)
const inlineJobLabel = computed(() => {
  const job = inlineJob.value
  return jobStage(job?.stage) || (job?.label ? jobTitle(job) : '')
})
const isInitialPreparing = computed(() => Boolean(readiness.value?.preparing &&
  (result.value?.preparing || !(readiness.value.scanned ?? readiness.value.generation))))
let trackedPrepJobId = ''

const discoveryData = shallowRef<DiscoverySummary | null>(null)
const discoveryLoading = ref(false)
const discoverySearch = ref('')
const discoveryKind = ref('')
const discoveryPage = ref(1)
const discoverySize = 30
const discoveryBusy = ref(false)
const discoveryIndex = ref(0)
const discoveryQueue = ref<HTMLElement>()
const discoveryDetail = ref<HTMLElement>()
const sentencePage = ref(1)
const sentenceSize = 20
const visibleDiscovery = computed(() => {
  const data = discoveryData.value
  if (!data) return { items: [], rows: 0 }
  const search = discoverySearch.value.trim().toLowerCase()
  const kind = data.compact ? '' : discoveryKind.value
  const seen = new Set<string>()
  const items: DiscoveryItem[] = []
  for (const item of data.items) {
    if (search && !item.variants.some(v => v.toLowerCase().includes(search))) continue
    const keys = kind ? item.row_keys.filter(k => data.sentences[k]?.kind === kind) : item.row_keys
    if (!keys.length) continue
    for (const key of keys) seen.add(key)
    items.push(kind ? { ...item, row_keys: keys, row_count: keys.length,
      count: keys.reduce((sum, k) => sum + (data.sentences[k]?.hits[item.norm] ?? 1), 0) } : item)
  }
  return { items, rows: seen.size }
})
const discoverySlice = computed(() => visibleDiscovery.value.items.slice(
  (discoveryPage.value - 1) * discoverySize, discoveryPage.value * discoverySize,
))
const discoverySummaries = computed(() => discoverySlice.value.map(discoverySummarySentence))
function discoverySummarySentence(item: DiscoveryItem) {
  const firstKey = item.row_keys[0]
  const sent = firstKey ? discoveryData.value?.sentences[firstKey] : undefined
  if (sent) {
    return {
      text: sent.original,
      spans: sent.spans !== undefined
        ? buildDiscoverySpans(sent.spans, item.norm)
        : legacyDiscoverySpans(sent.original, item.variants),
    }
  }
  const sample = item.samples?.[0]
  if (sample) {
    return {
      text: sample.original,
      spans: sample.spans !== undefined
        ? buildDiscoverySpans(sample.spans, item.norm)
        : legacyDiscoverySpans(sample.original, item.variants),
    }
  }
  return { text: '', spans: [] as HighlightSpan[] }
}
function sentencesFor(item: DiscoveryItem) {
  const sentences = new Map<string, { text: string; repeats: number; spans: HighlightSpan[] }>()
  for (const key of item.row_keys) {
    const sent = discoveryData.value?.sentences[key]
    const text = sent?.original
    if (!text) continue
    const existing = sentences.get(text)
    if (existing) {
      existing.repeats += 1
    } else {
      sentences.set(text, {
        text,
        repeats: 1,
        spans: sent.spans !== undefined
          ? buildDiscoverySpans(sent.spans, item.norm)
          : legacyDiscoverySpans(text, item.variants),
      })
    }
  }
  return Array.from(sentences.values())
}
const inspected = computed(() => discoverySlice.value[discoveryIndex.value])
const exampleRows = shallowRef<Entry[]>([])
const example = shallowRef<Entry>()
const exampleLoading = ref(false)
const exampleCount = computed(() => discoveryData.value?.compact ? inspected.value?.row_count || 0 : oldExamples.value.length)
const oldExamples = computed(() => inspected.value && !discoveryData.value?.compact ? sentencesFor(inspected.value) : [])
const inspectedSentences = computed(() => {
  if (discoveryData.value?.compact) {
    return exampleRows.value.map(r => ({
      text: r.original, repeats: 1, entry: r as Entry | undefined,
      spans: buildDiscoverySpans(r.unknown_spans || [], inspected.value?.norm),
    }))
  }
  return oldExamples.value.slice((sentencePage.value - 1) * sentenceSize, sentencePage.value * sentenceSize)
    .map(s => ({ ...s, entry: undefined as Entry | undefined }))
})
async function readExamples(keys: string[], pending: boolean) {
  const project = session.currentProject
  const rows = await api.post<Entry[]>('/api/current/names/review/examples', { keys, pending })
  return closed || project !== session.currentProject ? [] : rows
}
let exampleRequest = 0
const exampleFocus = shallowRef<{ start: number; end: number }>()
async function openExample(key: string, focus?: { start: number; end: number }) {
  const request = ++exampleRequest
  try {
    const rows = await readExamples([key], true)
    if (request !== exampleRequest || closed) return
    if (rows.length) {
      exampleFocus.value = focus
      example.value = rows[0]
    }
    else message.warning(tr('原句已变化，请刷新'))
  } catch (e) { toastError(message, e) }
}
watch([inspected, sentencePage], async ([item, page], _, onCleanup) => {
  let active = true
  onCleanup(() => { active = false })
  exampleRows.value = []
  exampleLoading.value = false
  if (!item || !discoveryData.value?.compact) return
  const keys = item.row_keys.slice((page - 1) * sentenceSize, page * sentenceSize)
  if (!keys.length) return
  exampleLoading.value = true
  try {
    const rows = await readExamples(keys, !!(scope.value % 2))
    if (active) exampleRows.value = rows
  } catch (e) { if (active) toastError(message, e) }
  finally { if (active) exampleLoading.value = false }
})
function actionLabel(entry: DiscoveryAction) {
  if (entry.kind === 'add') return tr('已加入角色')
  if (entry.kind === 'to-glossary') return entry.created ? tr('已转为术语候选') : tr('已保留已有术语')
  return entry.kind === 'dismiss' ? tr('已标为非人名') : tr('已忽略（旧记录）')
}
watch(() => inspected.value?.norm, () => { sentencePage.value = 1 })
watch([sentencePage, () => inspected.value?.norm], () => {
  if (discoveryDetail.value) discoveryDetail.value.scrollTop = 0
})
watch(discoveryPage, () => {
  discoveryIndex.value = 0
  if (discoveryQueue.value) discoveryQueue.value.scrollTop = 0
})
function openCandidates() {
  emit('close')
  emit('openCandidates')
}

const roles = computed(() => props.characters.filter(c => c.original).map(c => ({
  label: c.original + (c.variable ? ' (' + c.variable + ')' : '') + ' → ' + (c.keep_original ? c.original : c.translated || c.original),
  value: c.id,
})))
const people = computed(() => new Map(props.characters.map(c => [c.id, c])))
const result = shallowRef<Result>()
const selected = ref(new Map<string, Choice>())
const index = ref(0)
const row = computed(() => result.value?.rows[index.value])
const active = computed(() => tabs.find(t => t.key === result.value?.tab))
const categories = [
  ...tabs.slice(0, 2),
  { key: 'roles', get title() { return tr('角色与称呼') } },
  { key: 'discovery', get title() { return tr('疑似新名') } },
  ...tabs.slice(2),
] as const
type Category = typeof categories[number]['key']
function categoryCount(key: Category) {
  if (isInitialPreparing.value) return '…'
  const data = result.value
  if (!data) return '–'
  if (key === 'roles') {
    const count = data.role_issues ?? roleReport.value?.role_issues_count
    return count == null ? '–' : count + tr(' 组')
  }
  if (key === 'discovery') {
    const count = data.discovery_words ?? discoveryData.value?.word_count
    return count == null ? '–' : count + tr(' 词')
  }
  return (key === 'check' ? data.occurrence_check : undefined) ?? data.counts[key]
}
const list = ref<HTMLElement>()
const panel = ref<HTMLElement>()
const filters = ref(false)
const scope = ref(3)
const search = ref('')
const kind = ref('')
const status = ref('')
const confidence = ref('')
const reasonCode = ref('')
const sourceLang = ref('')
const tlLanguage = ref('')
const editing = ref('')
const saving = ref(false)
const fetching = ref(false)
const slow = ref(false)
const error = ref(false)
const hasActiveFilters = computed(() => Boolean(
  search.value || kind.value || status.value || confidence.value || reasonCode.value
  || sourceLang.value || tlLanguage.value,
))
function clearFilters() {
  kind.value = status.value = confidence.value = reasonCode.value = sourceLang.value = tlLanguage.value = search.value = ''
}
const locked = computed(() => discoveryBusy.value || saving.value || fetching.value || isRunning.value || error.value)
const scopeFlags = () => ({ pending: !!(scope.value % 2), deep: scope.value >= 2 })
let resetting = false
const query = () => ({
  ...scopeFlags(), search: search.value.trim(), kind: kind.value,
  confidence: confidence.value, status: status.value, reason_code: reasonCode.value,
  source_lang: sourceLang.value, tl_language: tlLanguage.value,
})
const eligible = computed(() => result.value?.tab === 'ready')
const selectableTotal = computed(() => result.value?.selectable_total ?? result.value?.total ?? 0)
const allSelected = computed(() => selected.value.size > 0 && selected.value.size === selectableTotal.value)
let generation = 0
let debounce: ReturnType<typeof setTimeout>
let wait: ReturnType<typeof setTimeout>
let closed = false

const activeHighlightKeys = ref<string[] | null>(null)
const hoveredHighlightKeys = ref<string[] | null>(null)
const detailHighlights = computed(() =>
  row.value ? buildRowHighlights(row.value, { targetMode: 'before' }) : { source: [], target: [] },
)
const highlightCache = new WeakMap<Entry, ReturnType<typeof buildRowHighlights>>()
function rowHighlights(r: Entry) {
  let spans = highlightCache.get(r)
  if (!spans) {
    spans = buildRowHighlights(r, { targetMode: 'before' })
    highlightCache.set(r, spans)
  }
  return spans
}
const speakerNames = computed(() => new Map(props.characters.filter(c => c.variable && c.original)
  .map(c => [c.variable, c.original])))
function speakerName(variable: string) {
  return speakerNames.value.get(variable) || variable
}
function contextHighlights(line: string, r: Entry) {
  return buildContextHighlights(line, r)
}
function onDetailHighlightSelect(seg: HighlightSegment) {
  const keys = seg.pairKeys.length ? seg.pairKeys : (seg.id ? [seg.id] : [])
  if (!keys.length) return
  const same = activeHighlightKeys.value?.length === keys.length
    && activeHighlightKeys.value.every((k, idx) => k === keys[idx])
  activeHighlightKeys.value = same ? null : keys
}

function focus(i: number) {
  index.value = i
  editing.value = ''
  activeHighlightKeys.value = null
  hoveredHighlightKeys.value = null
  if (panel.value) panel.value.scrollTop = 0
}

async function loadSettings() {
  const projectAtStart = session.currentProject
  const [lang, layers] = await Promise.all([
    api.get<LanguageSettings>('/api/current/names/language').catch(() => null),
    api.get<typeof layerAudit.value>('/api/current/names/layers').catch(() => null),
  ])
  if (closed || session.currentProject !== projectAtStart) return
  langSettings.value = lang
  layerAudit.value = layers
}
watch(filters, shown => {
  if (shown && !readiness.value?.preparing && !langSettings.value) void loadSettings()
})

let roleRequest = 0
async function loadRoleReport() {
  if (readiness.value?.preparing || viewMode.value !== 'roles') return
  const projectAtStart = session.currentProject
  const id = ++roleRequest
  roleLoading.value = true
  try {
    const data = await api.get<RoleReport>('/api/current/names/policy/report')
    if (id !== roleRequest || closed || session.currentProject !== projectAtStart) return
    roleReport.value = data
  } catch (e) {
    if (!closed && session.currentProject === projectAtStart) toastError(message, e)
  } finally {
    if (id === roleRequest) roleLoading.value = false
  }
}

let discoveryRequest = 0
async function loadDiscovery() {
  if (readiness.value?.preparing || viewMode.value !== 'discovery') return
  const project = session.currentProject
  const id = ++discoveryRequest
  discoveryLoading.value = true
  try {
    const data = await api.post<DiscoverySummary>('/api/current/names/review/discovery', {
      pending: !!(scope.value % 2), compact: true, kind: discoveryKind.value,
    })
    if (!closed && project === session.currentProject && id === discoveryRequest) {
      discoveryData.value = data
      if (result.value) result.value = { ...result.value, discovery_words: data.items.length }
      discoveryPage.value = 1
      discoveryIndex.value = 0
    }
  } catch (e) { if (!closed && project === session.currentProject) toastError(message, e) }
  finally { if (id === discoveryRequest) discoveryLoading.value = false }
}

function onRolePolicyChanged() {
  emit('changed')
  void load(result.value?.tab || '', 1)
}

// 一次写入只移除当前候选。进入逐句视图时再读取最新关联，避免连续操作逐次重扫。
function updateDiscovery(items: DiscoveryItem[]) {
  const data = discoveryData.value!
  discoveryData.value = { ...data, items, word_count: items.length,
    row_count: new Set(items.flatMap(i => i.row_keys)).size }
  if (result.value) result.value = { ...result.value, discovery_words: items.length }
  discoveryPage.value = Math.min(discoveryPage.value, Math.max(1, Math.ceil(visibleDiscovery.value.items.length / discoverySize)))
  discoveryIndex.value = Math.max(0, Math.min(discoveryIndex.value, discoverySlice.value.length - 1))
}
async function processDiscovery(item: DiscoveryItem, action: 'add' | 'dismiss' | 'to-glossary') {
  if (discoveryBusy.value || discoveryLoading.value || !discoveryData.value) return
  const project = session.currentProject
  discoveryBusy.value = true
  try {
    const word = item.word
    const reply = action === 'add'
      ? await api.post<{ candidate?: boolean; action?: DiscoveryAction }>('/api/current/names/review/add', { name: word, discovery: true })
      : await api.post<{ candidate?: boolean; action?: DiscoveryAction }>('/api/current/names/review/discovery/' + action, { word })
    if (closed || project !== session.currentProject) return
    const data = discoveryData.value
    const original = data.items.find(i => i.norm === item.norm)
    if (!original) return
    updateDiscovery(data.items.filter(i => i.norm !== item.norm))
    const current = result.value
    if (current && !hasActiveFilters.value) {
      result.value = { ...current, counts: { ...current.counts, done: (current.counts.done || 0) + 1 } }
    }
    if (action === 'add') {
      emit('changed')
      toastOk(message, tr('已将「') + word + tr('」加入角色'))
    } else if (action === 'to-glossary') {
      toastOk(message, reply.candidate === false ? tr('术语表已有「') + word + tr('」，已保留原记录') :
        tr('已转入“术语表 → 术语候选”，填写译文后即可使用'))
    } else toastOk(message, tr('已将「') + word + tr('」标为非人名'))
  } catch (e) { if (!closed && project === session.currentProject) toastError(message, e) }
  finally { discoveryBusy.value = false }
}

async function restoreDiscoveryWord(entry: DiscoveryAction) {
  if (discoveryBusy.value || locked.value) return
  const project = session.currentProject
  discoveryBusy.value = true
  try {
    const reply = entry.id
      ? await api.post<{ kept?: boolean }>('/api/current/names/review/discovery/undo', { action_id: entry.id })
      : await api.post<{ kept?: boolean }>('/api/current/names/review/discovery/restore', { word: entry.word })
    if (closed || project !== session.currentProject) return
    if (entry.kind === 'add') emit('changed')
    void load('done', result.value?.page, true)
    toastOk(message, tr('已撤销对「') + entry.word + tr('」的处理') + (reply.kept ? tr('，已修改的术语已保留') : ''))
  } catch (e) { toastError(message, e) }
  finally { discoveryBusy.value = false }
}

function switchView(v: Category) {
  projectEntry.value = false
  if (v === 'roles' || v === 'discovery') {
    if (fetching.value && result.value && !readiness.value?.preparing) {
      ++generation
      clearTimeout(debounce)
      clearTimeout(wait)
      fetching.value = slow.value = false
    }
    if (v === viewMode.value && (v === 'roles' ? roleReport.value || roleLoading.value : discoveryData.value || discoveryLoading.value)) return
    selected.value.clear()
    viewMode.value = v
    if (v === 'roles') void loadRoleReport()
    else if (!discoveryLoading.value) void loadDiscovery()
    return
  }
  if ((v === 'done' && viewMode.value === 'discovery' && hasActiveFilters.value)
      || (v !== 'done' && status.value === 'discovery')) {
    resetting = true
    if (v === 'done') clearFilters()
    else status.value = ''
    void nextTick(() => { resetting = false })
  }
  viewMode.value = 'rows'
  void load(v)
}

async function loadCurrentView(tab: Tab | '' = '', page = 1, retain = false) {
  const project = session.currentProject
  await load(tab, page, retain)
  if (closed || session.currentProject !== project || !result.value || readiness.value?.preparing || error.value) return
  if (viewMode.value === 'roles') await loadRoleReport()
  else if (viewMode.value === 'discovery') await loadDiscovery()
  else if (filters.value) await loadSettings()
}

async function load(tab: Tab | '' = '', page = 1, retain = false, rescan = false, pick: 'all' | '' = '') {
  if (closed) return
  if (tab && tab !== result.value?.tab) selected.value.clear()
  clearTimeout(debounce)
  clearTimeout(wait)
  const id = ++generation
  const projectAtStart = session.currentProject
  fetching.value = true
  error.value = false
  wait = setTimeout(() => { slow.value = true }, 280)
  const key = row.value?.key
  try {
    const data = await api.post<Result>('/api/current/names/review/page', {
      ...query(), tab, page, selection: !!pick, background_refresh: !result.value,
      ...(rescan ? { rescan } : {}),
    })
    if (id !== generation || closed || session.currentProject !== projectAtStart) return
    if (pick === 'all') {
      selected.value = new Map(data.chosen.map(r => [r.key, r]))
    }
    result.value = data
    if (data.readiness) {
      readiness.value = data.readiness
      if (data.readiness.preparing && data.readiness.job_id && data.readiness.job_id !== trackedPrepJobId) {
        trackedPrepJobId = data.readiness.job_id
        void runJob(
          async () => ({ job_id: data.readiness!.job_id || null }),
          async (st) => {
            if (closed || session.currentProject !== projectAtStart) return
            trackedPrepJobId = ''
            if (st === 'succeeded') {
              emit('changed')
              await loadCurrentView(tab, page, true)
            } else {
              await loadReadiness()
            }
          },
        )
      }
    }
    const same = retain ? data.rows.findIndex(r => r.key === key) : -1
    focus(Math.max(0, same >= 0 ? same : retain ? Math.min(index.value, data.rows.length - 1) : 0))
    await nextTick()
    if (!retain && list.value) list.value.scrollTop = 0
    else list.value?.querySelector('.current')?.scrollIntoView?.({ block: 'nearest' })
    return true
  } catch (e) {
    if (id === generation && !closed && session.currentProject === projectAtStart) { error.value = true; toastError(message, e) }
  } finally {
    if (id === generation) { clearTimeout(wait); fetching.value = false; slow.value = false }
  }
}
async function reviewed(_keys?: string[], all = false) {
  selected.value.clear()
  if (all && scope.value !== 3) {
    resetting = true
    scope.value = 3
    await nextTick()
    resetting = false
  }
  emit('changed')
  return loadCurrentView(result.value?.tab || '', result.value?.page || 1, true)
}
function refresh() {
  selected.value.clear()
  return load(result.value?.tab, result.value?.page, true)
}
async function loadReadiness() {
  const projectAtStart = session.currentProject
  try {
    const data = await api.get<ReadinessInfo>('/api/current/names/readiness')
    if (!closed && session.currentProject === projectAtStart) readiness.value = data
  } catch { /* ignore */ }
}

async function rescan() {
  selected.value.clear()
  const projectAtStart = session.currentProject
  let requested = false
  let scheduledAsync = false
  await runJob(
    async () => {
      const res = await api.post<{ job_id: string | null; generation: number; reused: boolean; state: string }>('/api/current/names/rescan')
      requested = true
      if (res.job_id) {
        scheduledAsync = true
        trackedPrepJobId = res.job_id
        readiness.value = {
          ...(readiness.value || { status: 'preparing', preparing: true, stale: true, generation: res.generation }),
          status: 'preparing',
          preparing: true,
          stale: true,
          job_id: res.job_id,
        }
      }
      return { job_id: res.job_id || null, message: res.state === 'ready' ? tr('人名数据已完成核验') : undefined }
    },
    async (st) => {
      if (closed || session.currentProject !== projectAtStart) return
      trackedPrepJobId = ''
      if (st === 'succeeded') {
        emit('changed')
        await loadCurrentView(result.value?.tab || '', result.value?.page || 1, true)
      } else {
        await loadReadiness()
      }
    },
  )
  if (requested && !scheduledAsync && !closed && session.currentProject === projectAtStart) {
    emit('changed')
    await loadCurrentView(result.value?.tab || '', result.value?.page || 1, true)
  }
}
onMounted(() => {
  void loadCurrentView(props.initialConflict ? 'conflict' : props.initialCheck ? 'check' : '')
})
onUnmounted(() => { closed = true; generation++; clearTimeout(debounce); clearTimeout(wait) })
watch([scope, search, kind, status, confidence, reasonCode, sourceLang, tlLanguage], (now, prev) => {
  if (resetting) return
  generation++
  clearTimeout(debounce)
  selected.value.clear()
  fetching.value = true
  debounce = setTimeout(() => load(result.value?.tab === 'done' ? 'done' : ''), now[1] === prev[1] ? 0 : 220)
  if (viewMode.value === 'discovery') void loadDiscovery()
})
watch(discoveryKind, () => { void loadDiscovery() })
watch([discoverySearch, discoveryKind], () => {
  discoveryPage.value = 1
  discoveryIndex.value = 0
  if (discoveryQueue.value) discoveryQueue.value.scrollTop = 0
})

function select(r: Entry, v: boolean) {
  if (v) selected.value.set(r.key, r)
  else selected.value.delete(r.key)
}
function edit(r: Entry) {
  editing.value = r.key
}
async function reloadRestoredPosition() {
  const key = editing.value
  if (await refresh() && row.value?.key === key) editing.value = key
}

function displayName(id: number, proposed?: Record<number, string>) {
  const c = people.value.get(id)
  return c ? (c.keep_original ? c.original : c.translated || proposed?.[id] || c.original) : ''
}
function ignoreSelected() {
  const rows = [...selected.value.values()]
  const linked = rows.filter(r => r.linked).length
  dialog.warning({
    maskClosable: false,
    title: tr('忽略所选 ') + rows.length + tr(' 条文本？'),
    content: (linked ? tr('将解除其中 ') + linked + tr(' 条已有的关联，恢复保存的译文。') : '') +
      tr('所选文本将不再自动关联人名，可在已处理中撤销忽略。'),
    positiveText: tr('确认忽略'), negativeText: tr('取消'),
    onPositiveClick: () => apply(rows, true),
  })
}
function confirmRows(rows: Choice[], all = false) {
  const data = result.value!
  const fills: Record<number, string> = all ? data.proposed : {}
  if (!all) for (const r of rows) Object.assign(fills, r.proposed)
  const suggestions = Object.entries(fills).map(([k, v]) => people.value.get(Number(k))?.original + ' → ' + v)
  const count = all ? data.total : rows.length
  if (!all && count === 1 && !suggestions.length) return apply(rows)
  dialog.warning({
    maskClosable: false,
    title: tr('确认关联 ') + count + tr(' 条文本？'),
    content: (all ? tr('包含当前筛选下所有页面。') : tr('只处理已选条目。')) + tr('保留原始译文。') +
      (suggestions.length ? tr('同时根据独立人名译文补全空白译名：') + suggestions.join('、') : ''),
    positiveText: tr('确认关联'), negativeText: tr('取消'),
    onPositiveClick: () => apply(rows, false, all),
  })
}
async function apply(rows: Choice[], ignore = false, all = false) {
  if (locked.value) return
  const data = result.value!
  saving.value = true
  try {
    const changes = rows.map(r => ({
      key: r.key, fingerprint: r.fingerprint, ignore, links: r.links,
      proposed: ignore ? {} : r.proposed || {},
    }))
    const res = await api.post<{ updated: number }>('/api/current/names/review/apply',
      all ? { ...scopeFlags(), query: { ...query(), tab: data.tab }, digest: data.digest }
        : { ...scopeFlags(), changes })
    const filled = all ? Object.keys(data.proposed).length : changes.some(c => Object.keys(c.proposed).length)
    if (all || filled) selected.value.clear()
    else rows.forEach(r => selected.value.delete(r.key))
    if (filled) emit('changed')
    if (res.updated > 1) toastOk(message, (ignore ? tr('已忽略 ') : tr('已关联 ')) + res.updated + tr(' 条'))
    void load(data.tab, data.page, true)
  } catch (e) { toastError(message, e) }
  finally { saving.value = false }
}
async function savePositions(positions: NameReviewPosition[], partialSave: boolean, fromExample = false) {
  const r = fromExample ? example.value : row.value
  const data = result.value
  if (locked.value || !data || !r?.positions || (!fromExample && editing.value !== r.key)) return
  saving.value = true
  try {
    const res = await api.post<{ updated: number }>('/api/current/names/review/apply', {
      ...(fromExample ? { pending: true, deep: true } : scopeFlags()),
      changes: [{ key: r.key, fingerprint: r.fingerprint, positions, partial_save: partialSave }],
    })
    if (res.updated !== 1) throw new Error(tr('这条文本未更新，审查草稿已保留。'))
    selected.value.delete(r.key)
    toastOk(message, partialSave ? tr('已保存审查进度') : tr('已确认本句'))
    if (fromExample) {
      example.value = undefined
      emit('changed')
      await loadCurrentView(data.tab, data.page, true)
    } else await load(data.tab, data.page, true)
  } catch (e) { toastError(message, e) }
  finally { saving.value = false }
}
function undoProcessed(rows: Choice[]) {
  const ignored = rows.filter(r => r.status === 'ignored').length
  dialog.warning({
    maskClosable: false,
    title: tr('撤销 ') + rows.length + tr(' 条人名处理？'),
    content: [rows.length > ignored ? tr('解除 ') + (rows.length - ignored) + tr(' 条关联，恢复保存的译文并重新判断。') : '',
      ignored ? tr('撤销 ') + ignored + tr(' 条忽略，尽可能恢复忽略前的关联。') : '',
      tr('保留角色表中的译名。')].join(''),
    positiveText: tr('确认撤销'), negativeText: tr('取消'),
    onPositiveClick: async () => {
      if (locked.value) return
      saving.value = true
      try {
        await api.post('/api/current/names/review/apply', { ...scopeFlags(),
          changes: rows.map(({ key, fingerprint }) => ({ key, fingerprint, undo_processed: true })) })
        selected.value.clear()
        toastOk(message, tr('已撤销 ') + rows.length + tr(' 条处理'))
        void load('done', result.value?.page, true)
      } catch (e) { toastError(message, e) }
      finally { saving.value = false }
    },
  })
}
async function undoIgnore(r: Entry) {
  saving.value = true
  try {
    await api.post('/api/current/names/review/apply', {
      ...scopeFlags(), changes: [{ key: r.key, fingerprint: r.fingerprint, undo_ignore: true }],
    })
    toastOk(message, tr('已撤销忽略，保留当前保存的译文'))
    void load(result.value?.tab, result.value?.page, true)
  } catch (e) { toastError(message, e) }
  finally { saving.value = false }
}
function detach(r: Entry) {
  dialog.warning({
    maskClosable: false,
    get title() { return tr('解除本条全部关联？') }, content: tr('将忽略本条人名并恢复保存的译文 “') + r.raw + '”',
    positiveText: tr('解除并忽略'), negativeText: tr('取消'), onPositiveClick: () => apply([r], true),
  })
}
function addRole(name: string, item?: DiscoveryItem) {
  dialog.warning({ maskClosable: false, get title() { return tr('添加角色') }, content: tr('将 ') + name + tr(' 加入人名表，译名留空，已有译文保持不变。'),
    positiveText: tr('添加'), negativeText: tr('取消'), onPositiveClick: async () => {
      try {
        if (item) return processDiscovery(item, 'add')
        await api.post('/api/current/names/review/add', { name })
        emit('changed')
        void refresh()
      } catch (e) { toastError(message, e) }
    } })
}
</script>

<template>
  <n-modal :show="true" preset="card" :title="tr('人名关联审查')" style="width: min(1160px, 96vw)"
    :content-style="{ padding: '0' }" :mask-closable="false" @update:show="v => { if (!v) emit('close') }">
    <template #header-extra>
      <div class="tools">
        <n-button size="small" quaternary :title="tr('重新扫描')" :disabled="fetching || saving || isRunning || readiness?.preparing" @click="rescan()">
          <template #icon><n-icon :component="RefreshOutline" /></template>{{ tr('重新扫描') }}
        </n-button>
        <NameAdvice :run-job="runJob" :disabled="locked || !!readiness?.preparing" @changed="reviewed()" />
        <ReviewAI v-if="viewMode !== 'rows' || result?.tab !== 'done'" domain="names"
          :workspace="viewMode === 'roles' ? 'role' : viewMode === 'discovery' ? 'discovery' : projectEntry && !hasActiveFilters && !selected.size ? 'project' : 'occurrence'"
          :filters="viewMode === 'discovery' ? {pending: !!(scope % 2), deep:true, kind:discoveryKind, search:discoverySearch}
            : viewMode === 'roles' ? { role_keys:roleKeys } : { ...query(), tab: result?.tab }" :selected="[...selected.keys()]"
          :disabled="locked || readiness?.preparing || !session.hasTranslator" :run-job="runJob" :finished="reviewed" />
      </div>
    </template>

    <div class="workspace">
      <div class="toolbar">
        <nav :aria-label="tr('人名审查分类')">
          <button v-for="category in categories" :key="category.key"
            :aria-pressed="category.key === (viewMode === 'rows' ? result?.tab : viewMode)"
            :disabled="!result || saving || readiness?.preparing || discoveryBusy || policyBusy"
            @click="switchView(category.key)">
            {{ category.title }} <span>{{ categoryCount(category.key) }}</span>
          </button>
        </nav>
      </div>
      <div v-if="viewMode === 'rows' && !isInitialPreparing" class="toolbar row-controls">
        <n-select v-model:value="scope" size="small" :options="scopes" style="width: 190px" :disabled="saving || isRunning" />
        <div class="tools find">
          <n-input v-model:value="search" size="small" :placeholder="tr('搜索人名、文本或文件')" clearable :disabled="saving">
            <template #prefix><n-icon :component="SearchOutline" /></template>
          </n-input>
          <n-button size="small" :type="filters || hasActiveFilters ? 'primary' : 'default'" @click="filters = !filters">
            <template #icon><n-icon :component="OptionsOutline" /></template>{{ tr('筛选') }}
          </n-button>
        </div>
      </div>
      <div v-if="readiness?.status === 'partial'" class="hint" role="status">
        <b>{{ tr('人名数据未完全核验') }}</b>
        <span v-for="issue in readiness.issues?.slice(0, 3)" :key="issue.code + issue.message">
          {{ issue.code === 'ruleset_legacy_unknown' ? tr('已保留项目原有的人名匹配设置。') : issue.message }}
        </span>
        <n-button size="tiny" text type="primary" :disabled="fetching || saving || isRunning" @click="rescan()">{{ tr('重新核验') }}</n-button>
      </div>
      <div v-if="!activeJob?.dialogOpen && (readiness?.preparing || inlineJob || slow || roleLoading || discoveryLoading)" class="scan-progress" :class="{ initial: isInitialPreparing }" role="status">
        <div class="loading-label"><n-spin size="small" />
        <span>{{ inlineJobLabel || (readiness?.preparing ? (isInitialPreparing ? tr('正在扫描人名关联…') : tr('正在重新扫描…'))
          : roleLoading ? tr('正在统计角色使用情况…') : discoveryLoading ? tr('正在整理疑似新名…')
          : tr('正在读取审查列表…')) }}</span>
          <n-button v-if="inlineJob" size="tiny" text type="primary" @click="showProgress">{{ tr('查看任务进度') }}</n-button>
        </div>
        <ProgressLine v-if="readiness?.preparing || inlineJob" :value="inlineJob?.progress ?? 0" processing />
        <LiveActivityLine v-if="inlineJob?.activity" :activity="inlineJob.activity" :active="inlineJob.status === 'running' && !inlineJob.aborting" />
        <span v-if="isInitialPreparing">{{ tr('完成后将自动刷新，不会调用 AI。') }}</span>
      </div>
      <div v-if="readiness?.status === 'failed'" class="hint" role="status">
        {{ tr('人名扫描失败，') }}{{ readiness.last_error || '请检查项目目录后重试' }}
      </div>
    <div v-if="!isInitialPreparing && viewMode === 'roles'" class="subview">
      <div class="subview-body role-subview-body">
        <div v-if="roleLoading && !roleReport" class="empty" aria-busy="true"></div>
        <template v-else-if="roleReport">
          <details class="policy-help">
            <summary>{{ tr('如何选择角色与称呼的处理方式？') }}</summary>
            <p>{{ tr('先确认原文语言，再检查通用称呼和重名角色。设置对整个项目生效，确认前可以预览受影响的句子。') }}</p>
            <p><b>{{ tr('自动判断') }}</b>{{ tr('适合大多数角色。系统结合原文语言、拼写和上下文判断哪些词指向角色。') }}</p>
            <p><b>{{ tr('正文不关联') }}</b>{{ tr('适合“守卫”“路人”等称呼。例如角色名称“守卫”仍可翻译，但“门口有两个守卫”中的“守卫”按普通词翻译，不随角色改名。') }}</p>
            <p><b>{{ tr('优先按人名识别') }}</b>{{ tr('适合经常被当作普通词的人名，例如名叫 Rose 的角色。系统仍会检查拼写、词语边界和重名冲突。') }}</p>
            <p><b>{{ tr('逐句确认') }}</b>{{ tr('适合既可能是人名、也可能是普通词的名称。遇到可能指向该角色的写法时，系统会保留相应句子供核对。') }}</p>
            <p><b>{{ tr('同名角色') }}</b>{{ tr('如果是同一人物的不同造型，可选一个主角色共用译名。如果是不同人物，请保留各自的译名，按上下文区分。') }}</p>
            <p><b>{{ tr('共用动态名称') }}</b>{{ tr('表示游戏从同一变量读取多个角色的名字。只需指定正文中该名字使用谁的译名。角色仍然独立，剧情中隐藏的姓名也会保留。') }}</p>
            <p><b>{{ tr('待处理数量') }}</b>{{ tr('汇总需要确认的称呼、重名、动态名称和暂停提示。“台词”是角色说的话，“正文出现”包含已排除的普通词，“待确认”只统计尚未处理的句子。') }}</p>
            <p><b>{{ tr('设置暂停') }}</b>{{ tr('表示角色信息发生变化，旧设置暂时失效。请核对成员后重新设置。已确认的关联和已有译文不会因切换设置而自动解除。') }}</p>
          </details>
          <div class="role-workspace-host">
            <NameRolePolicyWorkspace
              v-model:report="roleReport"
              :disabled="isRunning || roleLoading"
              :context-key="session.currentProject"
              @busy="policyBusy = $event"
              @changed="onRolePolicyChanged"
              @reload="loadRoleReport" @example="openExample" @scope="roleKeys = $event"
            />
          </div>
        </template>
      </div>
    </div>

    <!-- 独立未知专名发现视图 -->
    <div v-else-if="!isInitialPreparing && viewMode === 'discovery'" class="subview">
      <div class="toolbar row-controls">
        <div class="tools">
          <n-select v-model:value="discoveryKind" size="small" style="width: 120px"
            :options="[{ label: tr('全部类型'), value: '' }, { label: tr('对话'), value: 'dialogue' }, { label: tr('字符串'), value: 'ui' }]" />
        </div>
        <div class="tools">
          <n-input v-model:value="discoverySearch" size="small" :placeholder="tr('搜索名称')" clearable style="width: 210px">
            <template #prefix><n-icon><SearchOutline /></n-icon></template>
          </n-input>
          <n-button size="small" @click="openCandidates">{{ tr('查看术语候选') }}</n-button>
        </div>
      </div>
      <div v-if="discoveryLoading && !discoveryData" class="empty" aria-busy="true"></div>
      <template v-else-if="discoveryData">
        <div class="hint">{{ tr('这些名称尚未收录。请根据原句判断是人名、术语还是普通词。处理后可在顶部“已处理”中查看或撤销。') }}</div>
        <div v-if="visibleDiscovery.items.length" class="panes review-split">
          <aside>
            <div class="list-head"><b>{{ tr('待确认') }} {{ visibleDiscovery.items.length }} {{ tr('项') }}</b><span class="muted">{{ tr('涉及') }} {{ visibleDiscovery.rows }} {{ tr('行') }}</span></div>
            <div ref="discoveryQueue" class="queue">
              <div v-for="(item, i) in discoverySlice" :key="item.norm" class="entry" :class="{ current: i === discoveryIndex }">
                <button class="summary" :aria-current="i === discoveryIndex" :disabled="discoveryBusy" @click="discoveryIndex = i">
                  <span class="mini"><strong>{{ item.word }}</strong><span>{{ item.row_count }} {{ tr('行 ·') }} {{ item.count }} {{ tr('次') }}</span></span>
                  <span><NameHighlight :text="discoverySummaries[i].text" :spans="discoverySummaries[i].spans" :max-length="72" /></span>
                </button>
              </div>
            </div>
            <div class="list-foot review-pages">
              <n-pagination size="small" v-model:page="discoveryPage" :page-slot="5" :page-size="discoverySize"
                :item-count="visibleDiscovery.items.length" :disabled="discoveryBusy" />
            </div>
          </aside>
          <main v-if="inspected">
            <div class="list-head">
              <b>{{ inspected.word }}</b>
              <span class="muted">{{ tr('共') }} {{ exampleCount }} {{ tr('条例句') }}</span>
            </div>
            <div ref="discoveryDetail" class="detail">
              <div v-if="inspected.variants.length > 1" class="muted">{{ tr('原文写法：') }}{{ inspected.variants.join('、') }}</div>
              <div v-if="exampleLoading" class="loading-label" role="status"><n-spin size="small" />{{ tr('正在加载例句…') }}</div>
              <div v-for="s in inspectedSentences" :key="s.entry?.key || s.text" class="discovery-sentence review-example">
                <NameHighlight :text="s.text" :spans="s.spans" />
                <template v-if="s.entry">
                  <div v-if="s.entry.raw">{{ s.entry.raw }}</div>
                  <n-button text size="small" type="primary" @click="openExample(s.entry.key)">{{ tr('审查本句 ·') }} {{ s.entry.file }}<template v-if="s.entry.line">:{{ s.entry.line }}</template></n-button>
                </template>
                <n-tag v-if="s.repeats > 1" size="tiny" style="margin-left: 8px">{{ tr('相同原文') }} {{ s.repeats }} {{ tr('行') }}</n-tag>
              </div>
            </div>
            <div v-if="exampleCount > sentenceSize" class="list-foot review-pages">
              <n-pagination v-model:page="sentencePage" size="small" :page-size="sentenceSize" :item-count="exampleCount" />
            </div>
            <footer class="review-actions">
              <n-button :disabled="discoveryBusy" @click="processDiscovery(inspected, 'dismiss')">{{ tr('标为非人名') }}</n-button>
              <n-button :disabled="discoveryBusy" @click="processDiscovery(inspected, 'to-glossary')">{{ tr('转术语候选') }}</n-button>
              <n-button type="primary" :disabled="discoveryBusy" @click="addRole(inspected.word, inspected)">{{ tr('加入角色') }}</n-button>
            </footer>
          </main>
        </div>
        <div v-else class="empty">{{ discoverySearch || discoveryKind ? tr('没有符合筛选条件的名称') : tr('没有待确认的名称') }}</div>
      </template>
      <div v-else class="empty">{{ tr('读取失败。') }}<n-button @click="loadDiscovery">{{ tr('重试') }}</n-button></div>
    </div>

    <!-- 主逐句审查视图 -->
    <div v-else-if="!isInitialPreparing" class="subview">
      <div v-if="filters" class="tools filters">
        <n-select v-model:value="kind" size="small" :options="[
          {label:tr('全部类型'), value:''}, {label:tr('对话'),value:'dialogue'}, {label:tr('字符串'),value:'ui'}]" />
        <n-select v-model:value="status" size="small" :options="[{label:tr('全部判定'),value:''},
          ...Object.entries(labels).filter(([value]) => value !== 'discovery' || result?.tab === 'done').map(([value,label]) => ({value,label}))]" />
        <n-select v-model:value="confidence" size="small" :options="[{label:tr('全部来源'),value:''},
          {label:tr('本地规则'),value:'rule'}, {label:tr('AI 高置信'),value:'high'}, {label:tr('AI 低置信'),value:'low'}]" />
        <n-select v-model:value="reasonCode" size="small" :options="[{label:tr('全部原因'),value:''},
          ...Object.entries(reasonLabels).map(([value,label]) => ({value,label}))]" />
        <n-select v-model:value="sourceLang" size="small" filterable :options="[
          {label:tr('全部语种'), value:''}, {label:tr('未知 (und)'), value:'und'},
          ...(langSettings?.supported_languages || []).map(l => ({label:`${l.name_zh} (${l.code})`, value:l.code}))]" />
        <n-select v-if="layerAudit?.db_summary?.layers?.length" v-model:value="tlLanguage" size="small" :options="[
          {label:tr('全部翻译层'), value:''},
          ...layerAudit.db_summary.layers.map(l => ({label:l.tl_language, value:l.tl_language}))]" />
        <n-button size="small" text @click="clearFilters">{{ tr('清除筛选') }}</n-button>
      </div>
      <div class="hint" role="status">
        <template v-if="error">{{ tr('更新失败，已保留当前页面。') }}<n-button text type="primary" @click="refresh">{{ tr('重试') }}</n-button></template>
        <template v-else-if="!result">{{ tr('正在本地查找人名，不会调用 AI。') }}</template>
        <template v-else>{{ active?.hint }}</template>
      </div>

      <div v-if="result && row" class="panes review-split">
        <aside>
          <div class="list-head">
            <n-checkbox v-if="selectableTotal" :checked="allSelected" :indeterminate="selected.size > 0 && !allSelected" :disabled="locked"
              @update:checked="v => v ? load(result?.tab,result?.page,true,false,'all') : selected.clear()">{{ tr('全选') }}{{ result.tab === 'done' ? tr('文本') : tr('筛选结果') }}（{{ selectableTotal }} {{ tr('条）') }}</n-checkbox>
            <span v-else>{{ tr('已处理') }} {{ result.total }} {{ tr('项') }}</span>
            <n-button v-if="eligible && !selected.size" size="small" text type="primary" :disabled="locked" @click="confirmRows([],true)">
              {{ tr('关联全部') }} {{ result.total }} {{ tr('条') }}
            </n-button>
          </div>
          <div ref="list" class="queue">
            <div v-for="(r,i) in result.rows" :key="r.key" class="entry" :class="{ current: i === index, picked:selected.has(r.key) }">
              <button v-if="r.discovery" class="summary" :aria-current="i === index" @click="focus(i)">
                <span class="mini"><span>{{ tr('疑似新名') }}</span><n-tag size="small">{{ actionLabel(r.discovery) }}</n-tag></span>
                <b>{{ r.discovery.word }}</b>
                <span>{{ r.discovery.updated_at ? new Date(r.discovery.updated_at).toLocaleString() : tr('旧记录') }}</span>
              </button>
              <template v-else>
              <n-checkbox :checked="selected.has(r.key)" :disabled="locked"
                :aria-label="tr('选择第') + (i+1) + tr('条')" @update:checked="v => select(r,v)" />
              <button class="summary" :aria-current="i === index" @click="focus(i)">
                <span class="mini"><span>{{ r.kind === 'ui' ? tr('字符串') : tr('对话') }}</span>
                  <n-tag size="small" :type="eligible ? 'success' : result.tab==='conflict' ? 'error' : result.tab==='check' ? 'warning' : 'default'">{{ ['approved','ignored'].includes(r.status) ? tr('人工') : r.confidence==='rule' ? tr('规则') : 'AI' }} · {{ r.status==='bind' ? tr('建议关联') : r.status==='rule' ? tr('匹配') : labels[r.status] }}</n-tag></span>
                <b><NameHighlight :text="r.original" :spans="rowHighlights(r).source" :max-length="72" /></b>
                <span><NameHighlight v-if="r.before" :text="r.before" :spans="rowHighlights(r).target" :max-length="72" /><template v-else>{{ tr('待翻译') }}</template></span>
              </button>
              </template>
            </div>
          </div>
          <div class="list-foot review-pages">
            <n-pagination size="small" :page="result.page" :page-size="30" :page-slot="5"
                          :item-count="result.total" :disabled="saving || fetching" @update:page="p => load(result?.tab,p)" />
          </div>
        </aside>

        <main>
          <div v-if="row.discovery" class="detail" :key="row.key">
            <div class="meta"><n-tag size="small">{{ tr('疑似新名') }}</n-tag>{{ actionLabel(row.discovery) }}</div>
            <h3>{{ row.discovery.word }}</h3>
            <p v-if="row.discovery.kind === 'add'">{{ tr('撤销将移除本次新增的角色。角色资料已修改或已有文本关联时，系统会保留角色并提示原因。') }}</p>
            <p v-else-if="row.discovery.kind === 'to-glossary'">{{ tr('撤销将恢复人名提示，并移除本次新建且未修改的术语候选。已有术语和已修改的术语会保留。') }}</p>
            <p v-else>{{ tr('恢复后，此名称可以再次出现在“疑似新名”中。已有术语不受影响。') }}</p>
          </div>
          <div v-else ref="panel" class="detail" :key="row.key">
            <div class="meta">
              <n-tag size="small" :type="eligible ? 'success' : result.tab === 'done' ? 'default' : 'warning'">{{ labels[row.status] }}</n-tag>
              <span v-if="row.kind === 'dialogue' && row.speaker">{{ tr('说话人') }} {{ speakerName(row.speaker) }}</span>
              <n-tag v-if="row.source_lang" size="small" type="info">{{ row.source_lang }}</n-tag>
              <n-tag v-if="row.tl_language" size="small">{{ row.tl_language }}</n-tag>
              <n-tag v-for="rc in (row.reason_codes || []).filter(c => c !== 'exact_unique')" :key="rc" size="small">
                {{ reasonLabels[rc] || rc }}
              </n-tag>
              <span v-if="row.confidence !== 'rule'">AI {{ row.confidence === 'high' ? tr('高') : tr('低') }}{{ tr('置信') }}</span>
              <span>{{ row.file }}<template v-if="row.line"> {{ tr('· 第') }} {{ row.line }} {{ tr('行') }}</template></span>
              <ReviewAI v-if="result.tab !== 'done' && !['approved','ignored'].includes(row.status) && !(row.reason_codes || []).includes('ui_identity_conflict')" domain="names" :one="row.key"
                :filters="query()" :selected="[]" :disabled="locked || !!editing || !session.hasTranslator"
                :run-job="runJob" :finished="reviewed" />
              <n-text v-else-if="result.tab !== 'done' && (row.reason_codes || []).includes('ui_identity_conflict')" depth="3" style="font-size: 12px">
                {{ tr('身份冲突需手动指定角色，不支持 AI 裁定') }}
              </n-text>
            </div>
            <div v-if="!editing" class="example">
              <div><label>{{ tr('原文') }}</label><p dir="auto"><NameHighlight :text="row.original" :spans="detailHighlights.source" :selected-key="activeHighlightKeys" :hovered-key="hoveredHighlightKeys" interactive @select="onDetailHighlightSelect" @hover="hoveredHighlightKeys = $event" /></p></div>
              <div v-if="row.raw"><label>{{ tr('当前译文') }}</label><p dir="auto"><NameHighlight :text="row.before" :spans="detailHighlights.target" :selected-key="activeHighlightKeys" :hovered-key="hoveredHighlightKeys" interactive @select="onDetailHighlightSelect" @hover="hoveredHighlightKeys = $event" /></p></div>
              <div v-if="row.links.length" class="after">
                <label>{{ row.raw ? tr('关联后') : tr('人名预览') }}</label>
                <p dir="auto">{{ row.after }}</p>
              </div>
            </div>
            <template v-if="!editing">
              <template v-if="row.bound?.length">
                <h4>{{ tr('已关联角色') }}</h4>
                <div v-for="id in row.bound" :key="id" class="relation">
                  <b>{{ people.get(id)?.original || '角色已失效' }}</b>
                  <n-icon :component="ArrowForwardOutline" />
                  <strong>{{ displayName(id) || '请重新指定角色' }}</strong>
                </div>
              </template>
              <h4 v-if="row.links.length">{{ row.linked ? tr('建议的对应关系') : tr('人名对应关系') }}</h4>
              <div v-for="(l,i) in row.links" :key="i" class="relation">
                <b>{{ l.source }}</b><span v-if="l.target">{{ tr('译作「') }}{{ l.target }}」</span>
                <n-icon :component="ArrowForwardOutline" />
                <strong>{{ displayName(l.id, row.proposed) }}</strong>
                <small v-if="row.proposed?.[l.id]">{{ tr('将补全译名') }} {{ row.proposed[l.id] }}</small>
                <small v-else-if="people.get(l.id)?.keep_original">{{ tr('保留原名') }}</small>
              </div>
              <p v-if="eligible && row.raw && row.before === row.after" class="muted">{{ tr('当前显示不变。翻译时已自动生效，确认可固定，以后修改角色名时会同步更新。') }}</p>
              <p v-if="!eligible || row.confidence !== 'rule'" class="explain">{{ row.reason }}</p>
              <div v-if="row.action_scope === 'role'" style="margin-top: 8px">
                <n-button size="small" secondary type="primary" @click="switchView('roles')">{{ tr('前往角色与称呼一次性设置') }}</n-button>
              </div>
              <div v-if="row.excluded_spans?.length" class="excluded-box">
                <div class="muted">{{ tr('已按规则排除的位置（如需例外可点击下方“手动关联”覆盖）：') }}</div>
                <div v-for="(ex, i) in row.excluded_spans" :key="i" class="sample-line">
                  <b>{{ ex.text }}</b>{{ tr('（第') }} {{ ex.source_n }} {{ tr('处）—') }} {{ ex.rule_detail }}
                </div>
              </div>
              <div v-if="row.discovery_refs?.length" class="excluded-box">
                <div class="muted">{{ tr('原文中还有以下未收录的名称，可按需加入角色。') }}</div>
                <n-space size="small" style="margin-top: 4px">
                  <n-button v-for="w in row.discovery_refs" :key="w" size="tiny" dashed @click="addRole(w)">{{ tr('补录角色') }} {{ w }}</n-button>
                </n-space>
              </div>
              <n-button v-if="row.name && row.status === 'missing'" size="small" :disabled="locked" @click="addRole(row.name)">{{ tr('补录角色') }} {{ row.name }}</n-button>
            </template>
            <details v-if="row.context.length"><summary>{{ tr('查看上下文') }}</summary>
              <p v-for="(line,i) in row.context" :key="i" dir="auto"><NameHighlight :text="line" :spans="contextHighlights(line, row)" /></p>
            </details>
            <template v-if="editing && row.positions">
              <NameDecisionHistory :row="row" :pending="scopeFlags().pending" :deep="scopeFlags().deep"
                :disabled="locked" @restored="reloadRestoredPosition" />
              <name-review-position-editor :key="row.fingerprint"
                :original="row.original" :raw="row.is_translated === false ? '' : row.raw" :positions="row.positions"
                :existing-links="row.linked || row.status === 'approved' ? row.links : []"
                :roles="roles" :display-name="displayName" :disabled="locked" :saving="saving"
                :confirmed="row.linked || row.status === 'approved'"
                @cancel="editing = ''" @save="savePositions" />
            </template>
            <n-alert v-else-if="editing" type="warning">
              {{ tr('这条文本缺少位置数据，请重新扫描后再编辑。') }}
              <n-button size="small" @click="editing = ''">{{ tr('返回') }}</n-button>
            </n-alert>
          </div>
          <footer v-if="!editing" class="review-actions">
            <n-button v-if="row.discovery && !selected.size" type="primary" :disabled="locked" :loading="discoveryBusy"
              @click="restoreDiscoveryWord(row.discovery)">{{ row.discovery.id ? tr('撤销处理') : tr('恢复提示') }}</n-button>
            <template v-else-if="selected.size">
              <span class="muted">{{ tr('已选') }} {{ selected.size }} {{ tr('条（含跨页）') }}</span>
              <n-button @click="selected.clear()">{{ tr('清空选择') }}</n-button>
              <n-button v-if="result.tab==='done'" type="primary" :disabled="locked" @click="undoProcessed([...selected.values()])">{{ tr('撤销所选') }}</n-button>
              <n-button v-else :type="result.tab==='ignore' ? 'primary':'default'" :disabled="locked" @click="ignoreSelected">{{ tr('忽略所选') }}</n-button>
              <n-button v-if="eligible" type="primary" :disabled="locked" @click="confirmRows([...selected.values()])">{{ tr('关联所选') }} {{ selected.size }} {{ tr('条') }}</n-button>
            </template>
            <template v-else>
              <n-button v-if="result.tab==='done' && row.status!=='ignored'" :disabled="locked" @click="undoProcessed([row])">{{ tr('撤销关联') }}</n-button>
              <n-button v-if="row.status === 'ignored'" type="primary" :disabled="locked" @click="undoIgnore(row)">{{ tr('撤销忽略') }}</n-button>
              <n-button v-else-if="row.linked || row.status === 'approved'" :disabled="locked" @click="detach(row)">{{ tr('解除并忽略') }}</n-button>
              <n-button v-else :disabled="locked" :title="tr('保留原文和译文，本句不再自动关联人名')" @click="apply([row],true)">{{ tr('忽略本句') }}</n-button>
              <n-button :type="eligible || row.status === 'ignored' ? 'default' : 'primary'" :disabled="locked" @click="edit(row)">
                {{ row.linked || row.bound?.length || row.links.length ? tr('修改关联') : tr('手动关联') }}
              </n-button>
              <n-button v-if="eligible" type="primary" :disabled="locked" @click="confirmRows([row])">
                <template #icon><n-icon :component="CheckmarkOutline" /></template>{{ tr('确认关联') }}
              </n-button>
            </template>
          </footer>
        </main>
      </div>
      <div v-else class="empty">
        <n-spin v-if="!result && !error && !slow" />
        <n-icon v-else-if="result || error" size="30" :component="LinkOutline" />
        <template v-if="result">
          <strong>{{ hasActiveFilters ? tr('没有符合筛选条件的文本') : tr('这里没有待处理的文本') }}</strong>
          <n-button v-if="hasActiveFilters" @click="clearFilters">{{ tr('清除筛选') }}</n-button>
          <template v-else>
            <n-button v-for="t in tabs.filter(t => categoryCount(t.key))" :key="t.key" @click="load(t.key)">
              {{ tr('查看') }}{{ t.title }} · {{ categoryCount(t.key) }}
            </n-button>
            <span v-if="!Object.values(result.counts).some(Boolean)">{{ tr('可在上方切换范围，检查待翻译文本或全部内容。') }}</span>
          </template>
        </template>
        <span v-else-if="!slow">{{ error ? tr('未能读取文本') : tr('正在整理人名候选…') }}</span>
      </div>
    </div>
    </div>

  </n-modal>
  <n-modal :show="!!example" preset="card" :title="tr('审查本句')" :mask-closable="false" :closable="!saving" :close-on-esc="!saving" style="width:min(840px,95vw)" @update:show="v => { if (!v) example = undefined }">
    <template v-if="example">
      <div class="sentence-review">
        <div class="muted">{{ example.kind === 'ui' ? tr('字符串') : tr('对话') }}
          <span v-if="example.speaker"> {{ tr('· 说话人') }} {{ speakerName(example.speaker) }}</span>
          · {{ example.file }}<span v-if="example.line">:{{ example.line }}</span>
        </div>
        <details v-if="example.context?.length" open>
          <summary>{{ tr('相邻原文') }}</summary>
          <p v-for="(line,i) in example.context" :key="i"><NameHighlight :text="line" :spans="contextHighlights(line, example)" /></p>
        </details>
        <p class="muted">{{ tr('这里只修改本句的人名关联。要修改整个项目，请返回列表处理。') }}</p>
        <NameDecisionHistory :row="example" :pending="true" :deep="true" :disabled="locked" @restored="openExample(example.key)" />
        <NameReviewPositionEditor v-if="example.positions" :key="example.fingerprint"
          :focus-span="exampleFocus"
          :discovery-spans="viewMode === 'discovery' ? example.unknown_spans?.filter(s => s.norm === inspected?.norm) : undefined"
          :original="example.original" :raw="example.is_translated === false ? '' : example.raw" :positions="example.positions"
          :existing-links="example.linked || example.status === 'approved' ? example.links : []"
          :roles="roles" :display-name="displayName" :disabled="locked" :saving="saving"
          :confirmed="example.linked || example.status === 'approved'"
          @cancel="example = undefined" @save="(positions, partial) => savePositions(positions, partial, true)" />
        <n-alert v-else type="warning">{{ tr('原句位置已变化，请重新扫描后再审查。') }}</n-alert>
      </div>
    </template>
  </n-modal>
</template>

<style scoped>
.sentence-review { max-height:70dvh; overflow:auto; padding-right:8px; }
.scan-progress { flex:none; display: grid; gap: 6px; padding: 10px 22px; font-size: 13px; color: var(--rt-text2); }
.scan-progress.initial { flex:1; align-content:center; width:min(460px, 85%); margin-inline:auto; text-align:center; gap:14px; }
.loading-label { display:flex; align-items:center; gap:8px; }
.scan-progress.initial .loading-label { justify-content:center; color:var(--rt-text1); font-size:16px; }
.workspace { height: min(760px, calc(100dvh - 104px)); display: flex; flex-direction: column; color: var(--rt-text1); }
.subview { flex:1; min-height:0; display:flex; flex-direction:column; }
.tools, .toolbar, nav, .meta, .list-head, .list-foot, footer, .relation, .mini { display:flex; align-items:center; gap:10px; }
.tools { gap: 6px; }
.find { width: 260px; }
.toolbar.row-controls { padding-block: 8px; }
.toolbar, nav, .list-head, footer { flex-wrap:wrap; }
nav { gap:3px; }
nav button { white-space:nowrap; }
.toolbar, .list-head, .mini { justify-content: space-between; }
.toolbar, .filters { padding: 0 22px; border-bottom:1px solid var(--rt-border); }
.filters { padding-block: 9px; gap: 12px; flex-wrap: wrap; }
.filters .n-select { width: 152px; }
nav button, .summary { font: inherit; color: inherit; cursor: pointer; }
.marked { color: var(--rt-primary); font-weight: 650; background: var(--rt-surfaceActive); border-radius: 3px; }
nav button, .summary { background: transparent; border: none; }
nav button { padding: 11px 7px; border-bottom: 3px solid transparent; }
nav button[aria-pressed=true] { color: var(--rt-primary); font-weight: 600; border-color: currentColor; }
nav span { padding: 2px 7px; background: var(--rt-surface3); border-radius: 10px; font-size: 12px; }
.hint { padding: 9px 24px; background: var(--rt-surface1); color: var(--rt-text2); font-size: 13px; }

aside, main { display:flex; flex-direction:column; min-height:0; min-width:0; }
aside { background:var(--rt-surface1); border-right:1px solid var(--rt-border); }
.list-head, .list-foot { min-height:46px; padding-inline:16px; border-bottom:1px solid var(--rt-border); font-size:13px; }
.list-foot { border-bottom:0; }
.queue, .detail { overflow:auto; flex:1; min-height:0; }
.entry { display:flex; gap:10px; padding-inline:16px; align-items:center; border-bottom:1px solid var(--rt-border); }
.entry.picked { background:color-mix(in srgb,var(--rt-primary) 8%,transparent); }
.entry:hover { background:var(--rt-surface3); }
.entry.current, .entry.current:hover { background:var(--rt-surfaceActive); box-shadow:inset 3px 0 var(--rt-primary); }
.summary { text-align:left; padding:12px 0; min-width:0; flex:1; }
.summary > span, .summary > b { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.summary > .mini { display:flex; font-size:12px; color:var(--rt-text3); }
.summary b { font-size:14px; font-weight:550; margin-block:3px; }
.summary > span:last-child { font-size:13px; color:var(--rt-text2); }
.detail { padding:22px 26px; overflow-wrap:anywhere; }
.meta { font-size:12px; color:var(--rt-text3); flex-wrap:wrap; }
.meta .n-button { margin-left:auto; }
.example { margin-block:18px; border:1px solid var(--rt-border); border-radius:8px; overflow:hidden; }
.example > div { display:grid; grid-template-columns:84px 1fr; padding:14px 16px; }
.example > div + div { border-top:1px solid var(--rt-border); }
.example .after { background:var(--rt-surfaceActive); }
.example p { font-size:16px; white-space:pre-wrap; margin:0; }
label, .muted, details, small { color:var(--rt-text3); font-size:13px; }
label { line-height:24px; }
h4 { margin:18px 0 8px; }
.relation { flex-wrap:wrap; padding:8px 0; }
.relation strong { color:var(--rt-primary); }
.explain { background:var(--rt-surface1); padding:12px; border-radius:6px; }
.excluded-box { margin-top: 12px; padding: 10px 12px; border-radius: 6px; background: var(--rt-surface1); border: 1px solid var(--rt-border); }
.sample-line { font-size: 12px; color: var(--rt-text2); margin-top: 4px; overflow-wrap: anywhere; }
details { margin-top:18px; }
summary { cursor:pointer; }

footer .muted { margin-right:auto; }
.empty { flex:1; display:grid; justify-items:center; align-content:center; gap:16px; color:var(--rt-text2); }

.subview-body { flex: 1; overflow: auto; padding: 16px 22px; }
.card-sec { margin-bottom: 20px; }
.policy-help { margin: 0 0 18px; padding: 10px 14px; line-height: 1.7; background: var(--rt-surface1); border-radius: 8px; }
.policy-help summary { color: var(--rt-primary); }
.policy-help p { margin: 8px 0 0; }
.sec-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 10px; }
.sec-head h4 { margin: 0; }
.role-card { display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; padding: 12px 14px; border: 1px solid var(--rt-border); border-radius: 8px; margin-bottom: 10px; background: var(--rt-surface1); }
.role-card__main { flex: 1; min-width: 0; }
.member-list { margin-top: 6px; display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.member-item { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.warn-text { margin-top: 6px; font-size: 12px; color: var(--rt-warning, #e6a23c); }
.role-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 12px; border-bottom: 1px solid var(--rt-border); }
.role-row__info { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.discovery-sentence { margin-bottom:8px; white-space:pre-wrap; }
.summary .mini strong { color: var(--rt-text1); font-size: 15px; overflow: hidden; text-overflow: ellipsis; }
.summary .mini span { flex: none; }
.preview-samples { max-height: 260px; overflow: auto; margin-top: 8px; }
.sample-card { padding: 8px 10px; border: 1px solid var(--rt-border); border-radius: 6px; margin-bottom: 6px; font-size: 13px; }

.role-subview-body { display:flex; flex-direction:column; gap:0; overflow:hidden; padding:0; }
.role-subview-body .policy-help { flex:none; margin:0; padding:7px 12px; line-height:1.65; }
.role-language { flex:none; margin:0; }
.role-language .role-card { margin-bottom:0; padding:9px 12px; }
.role-workspace-host { flex:1; min-height:0; display:flex; overflow:hidden; background:var(--rt-surface0); }

@media (max-width: 940px) {
  .toolbar { flex-wrap:wrap; gap:8px; padding-bottom:8px; }

  .detail { padding:12px; }
}
</style>
