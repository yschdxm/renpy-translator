<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NAlert, NButton, NCheckbox, NIcon, NInput, NInputNumber, NModal, NPagination,
  NSelect, NSpace, NTag, NText, useDialog, useMessage } from 'naive-ui'
import { ArrowForwardOutline, CheckmarkOutline, LinkOutline, RefreshOutline, SearchOutline,
  OptionsOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { useJobTask } from '../composables/useJobTask'
import ReviewAI from './ReviewAI.vue'
import { useSessionStore } from '../stores/session'

interface Link { id: number; source: string; source_n: number; target: string; target_n: number }
interface ExcludedSpan { start: number; end: number; text: string; source_n: number; reason_code: string; rule_detail: string }
interface Entry {
  source_parts?: {text:string; marked:boolean}[]
  target_parts?: {text:string; marked:boolean}[]
  key: string; fingerprint: string; kind: string; file: string; line: number
  original: string; raw: string; before: string; after: string; speaker: string
  status: string; confidence: string; reason: string; name?: string; proposed?: Record<number, string>
  bound?: number[]; candidates: number[]; links: Link[]; context: string[]; hits: string[]; linked: boolean
  reason_codes?: string[]; action_scope?: string; discovery_refs?: string[]
  excluded_spans?: ExcludedSpan[]
}
interface RoleSample { key: string; kind: string; original: string; raw: string; speaker: string; file: string; line: number }
interface RoleItem {
  id: number; variable: string; display_name: string; cn_name: string; keep_original: boolean
  effective_name: string; is_dynamic: boolean; aliases: string[]; lines_count: number
  is_anonymous: boolean; mention_rows: number
  case_counts: { exact: number; lower: number; upper: number; other: number }
  samples: RoleSample[]; spoken_samples: string[]
  policy_mode: 'auto' | 'speaker_only' | 'proper' | 'review'
  policy_paused: boolean; policy_paused_reason: string
  identity_primary_id: number | null; identity_is_primary: boolean
  identity_paused: boolean; identity_paused_reason: string
  suggested_mode: string; suggest_reason: string
}
interface DuplicateGroup {
  display_name: string; status: 'grouped' | 'paused' | 'distinct' | 'suggested'
  primary_id: number | null; can_group: boolean; block_reasons: string[]
  impact_rows: number; samples: RoleSample[]
  members: {
    id: number; variable: string; display_name: string; cn_name: string
    keep_original: boolean; effective_name: string; is_dynamic: boolean
    aliases: string[]; lines_count: number; policy_mode: string; spoken_samples: string[]
  }[]
}
interface RoleReport {
  revision: number; ruleset: 'v2' | 'legacy'; role_issues_count: number
  speaker_suggestions: RoleItem[]; duplicate_groups: DuplicateGroup[]
  paused_alerts: { kind: string; message: string; character_id?: number; primary_id?: number }[]
  roles: RoleItem[]
  history: { id: number; revision: number; action: string; summary: string; created_at: string }[]
}
interface PolicyPreview {
  revision: number; summary: string; conflicts: string[]; can_apply: boolean; digest: string
  history_id?: number
  impact: {
    affected_rows: number; source_refreshed: number; historical_bound_count: number
    historical_bound_warnings: { key: string; original: string; raw: string; note: string }[]
    samples: { key: string; original: string; before_source: string; after_source: string; before_unresolved: number; after_unresolved: number }[]
  }
}
interface DiscoveryItem {
  word: string; norm: string; variants: string[]; count: number; row_count: number
  speakers: Record<string, number>; files: string[]; samples: RoleSample[]; row_keys: string[]
}
interface DiscoverySummary {
  word_count: number; row_count: number; items: DiscoveryItem[]
  dismissed: { norm_word: string; word: string; updated_at: string }[]
}

const props = defineProps<{
  initialCheck?: boolean
  initialConflict?: boolean
  initialView?: '' | 'roles' | 'discovery'
  characters: { id: number; original: string; variable: string; translated: string; keep_original: boolean }[]
}>()
const emit = defineEmits<{ close: []; changed: [] }>()
const dialog = useDialog()
const message = useMessage()
const session = useSessionStore()
const { runJob, isRunning } = useJobTask()

const tabs = [
  { key: 'ready', title: '可直接关联', hint: '翻译时自动使用，确认可固定。核对右侧预览，确认后名字会随人名表和原名开关变化。' },
  { key: 'check', title: '需要判断', hint: '指定这句话中的角色和译名，或选择忽略。可先在“角色策略”处理通用标签和重名，再对剩余歧义请 AI 建议。' },
  { key: 'conflict', title: '存在冲突', hint: '疑似错译或关联失效，请核对原文、现有译文及角色。' },
  { key: 'ignore', title: '建议忽略', hint: 'AI 高置信判断为普通词、代词或省略。确认忽略后可在已处理中撤销。' },
  { key: 'more', title: '其他线索', hint: '包含规则已排除的普通词/仅说话人句及无已知人名的行，无需逐条处理；未收录专名请在“疑似新名”按词查看。' },
  { key: 'done', title: '已处理', hint: '可跨页勾选并撤销处理。已关联项解除关联，已忽略项恢复忽略前的状态。' },
] as const
type Tab = typeof tabs[number]['key']
type Choice = Pick<Entry, 'key' | 'fingerprint' | 'links' | 'proposed' | 'linked' | 'status'>
interface Result {
  chosen: Choice[]
  rows: Entry[]; total: number; page: number; tab: Tab; counts: Record<Tab, number>
  reason_counts?: Record<string, number>; policy_revision?: number
  proposed: Record<number, string>; digest: string; ai_count: number; smart_count: number
}
const scopes = [
  { value: 0, label: '已译文本 · 人名候选' }, { value: 1, label: '含待翻译 · 人名候选' },
  { value: 2, label: '已译文本 · 全量' }, { value: 3, label: '全部文本（含待翻译）' },
]
const labels: Record<string, string> = {
  rule: '规则匹配', partial: '部分匹配', uncertain: '待核对', unknown: '未匹配',
  linked: '已关联', bind: 'AI 建议', ordinary: '普通词', omit: '代词或省略',
  wrong: '疑似错译', missing: '未收录角色', approved: '已确认', ignored: '已忽略',
}
const reasonLabels: Record<string, string> = {
  invalid_binding: '关联失效', duplicate_name: '重名未分组', duplicate_name_distinct: '重名不同人',
  name_collision: '名称碰撞', speaker_label_candidate: '疑似仅说话人', ambiguous_word: '普通词同形',
  case_variant: '大小写变体', alias_match: '角色别名', short_name: '短人名',
  policy_review: '策略逐处判断', target_mismatch: '译名不匹配', reverse_only: '仅译文命中',
  linked_incomplete: '仍有未绑定', ui_speaker_label: 'UI 同形标签',
  ui_identity_conflict: '独立 UI 身份冲突',
  speaker_only_excluded: '仅说话人已排除', ordinary_word_excluded: '普通词已排除',
  unknown_proper_noun: '含疑似新名', exact_unique: '规则精确匹配',
}
const policyOptions = [
  { label: '自动', value: 'auto' },
  { label: '仅作说话人', value: 'speaker_only' },
  { label: '明确人名', value: 'proper' },
  { label: '逐处判断', value: 'review' },
]

const viewMode = ref<'rows' | 'roles' | 'discovery'>(props.initialView || 'rows')
const roleReport = ref<RoleReport | null>(null)
const roleLoading = ref(false)
const roleSearch = ref('')
const dupPrimaryChoice = ref<Record<string, number>>({})
const policyPreview = ref<{ ops?: Record<string, unknown>[]; undoId?: number | null; data: PolicyPreview } | null>(null)
const policyBusy = ref(false)

const discoveryData = ref<DiscoverySummary | null>(null)
const discoveryLoading = ref(false)
const discoverySearch = ref('')
const discoveryKind = ref('')
const focusKeys = ref<string[] | null>(null)
const focusWord = ref('')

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
const list = ref<HTMLElement>()
const panel = ref<HTMLElement>()
const filters = ref(false)
const scope = ref(3)
const search = ref('')
const kind = ref('')
const status = ref('')
const confidence = ref('')
const reasonCode = ref('')
const editing = ref('')
const draft = ref<Link[]>([])
const saving = ref(false)
const fetching = ref(false)
const slow = ref(false)
const error = ref(false)
const locked = computed(() => saving.value || fetching.value || isRunning.value || error.value)
const scopeFlags = () => ({ pending: !!(scope.value % 2), deep: scope.value >= 2 })
let resetting = false
const query = () => ({
  ...scopeFlags(), search: search.value.trim(), kind: kind.value,
  confidence: confidence.value, status: status.value, reason_code: reasonCode.value,
  ...(focusKeys.value ? { result_keys: focusKeys.value } : {}),
})
const eligible = computed(() => result.value?.tab === 'ready')
const allSelected = computed(() => selected.value.size > 0 && selected.value.size === (result.value?.total ?? 0))
const filteredRoleRows = computed(() => {
  const kw = roleSearch.value.trim().toLowerCase()
  const listRows = roleReport.value?.roles || []
  if (!kw) return listRows
  return listRows.filter(r =>
    r.display_name.toLowerCase().includes(kw) || r.variable.toLowerCase().includes(kw)
    || r.cn_name.toLowerCase().includes(kw))
})
let generation = 0
let debounce: ReturnType<typeof setTimeout>
let wait: ReturnType<typeof setTimeout>
let closed = false

function focus(i: number) {
  index.value = i
  editing.value = ''
  if (panel.value) panel.value.scrollTop = 0
}

async function loadRoleReport() {
  roleLoading.value = true
  try {
    const data = await api.get<RoleReport>('/api/current/names/policy/report')
    roleReport.value = data
    for (const g of data.duplicate_groups) {
      if (g.primary_id && !dupPrimaryChoice.value[g.display_name]) {
        dupPrimaryChoice.value[g.display_name] = g.primary_id
      }
    }
  } catch (e) { toastError(message, e) }
  finally { roleLoading.value = false }
}

async function loadDiscovery() {
  discoveryLoading.value = true
  try {
    discoveryData.value = await api.post<DiscoverySummary>('/api/current/names/review/discovery', {
      pending: !!(scope.value % 2), kind: discoveryKind.value, search: discoverySearch.value.trim(),
    })
  } catch (e) { toastError(message, e) }
  finally { discoveryLoading.value = false }
}

async function openPolicyPreview(operations: Record<string, unknown>[]) {
  policyBusy.value = true
  try {
    const data = await api.post<PolicyPreview>('/api/current/names/policy/preview', { operations })
    policyPreview.value = { ops: operations, data }
  } catch (e) { toastError(message, e) }
  finally { policyBusy.value = false }
}

async function openUndoPreview(historyId?: number) {
  policyBusy.value = true
  try {
    const data = await api.post<PolicyPreview>('/api/current/names/policy/undo/preview', {
      history_id: historyId ?? null,
    })
    policyPreview.value = { undoId: data.history_id ?? historyId ?? null, data }
  } catch (e) { toastError(message, e) }
  finally { policyBusy.value = false }
}

async function confirmPolicyPreview() {
  const pv = policyPreview.value
  if (!pv || !pv.data.can_apply || policyBusy.value) return
  policyBusy.value = true
  try {
    if (pv.ops) {
      await api.post('/api/current/names/policy/apply', { operations: pv.ops, digest: pv.data.digest })
      toastOk(message, '已应用角色策略：' + (pv.data.summary || '完成'))
    } else {
      await api.post('/api/current/names/policy/undo/apply', { history_id: pv.undoId ?? null, digest: pv.data.digest })
      toastOk(message, '已撤销策略变更')
    }
    policyPreview.value = null
    emit('changed')
    await Promise.all([loadRoleReport(), load(result.value?.tab || '', 1, false, true)])
  } catch (e) { toastError(message, e) }
  finally { policyBusy.value = false }
}

async function dismissDiscoveryWord(word: string) {
  try {
    await api.post('/api/current/names/review/discovery/dismiss', { word })
    toastOk(message, `已将「${word}」标为非人名`)
    await Promise.all([loadDiscovery(), load(result.value?.tab || '', result.value?.page || 1, true)])
  } catch (e) { toastError(message, e) }
}

async function restoreDiscoveryWord(word: string) {
  try {
    await api.post('/api/current/names/review/discovery/restore', { word })
    toastOk(message, `已恢复发现词条「${word}」`)
    await Promise.all([loadDiscovery(), load(result.value?.tab || '', result.value?.page || 1, true)])
  } catch (e) { toastError(message, e) }
}

async function toGlossary(word: string) {
  try {
    await api.post('/api/current/names/review/discovery/to-glossary', { word })
    toastOk(message, `已将「${word}」加入术语候选`)
    await Promise.all([loadDiscovery(), load(result.value?.tab || '', result.value?.page || 1, true)])
  } catch (e) { toastError(message, e) }
}

function inspectDiscoveryWord(item: DiscoveryItem) {
  focusKeys.value = item.row_keys
  focusWord.value = item.word
  viewMode.value = 'rows'
  void load('', 1, false)
}

function clearDiscoveryFocus() {
  focusKeys.value = null
  focusWord.value = ''
  void load(result.value?.tab || '', 1, false)
}

function switchView(v: 'rows' | 'roles' | 'discovery') {
  viewMode.value = v
  if (v === 'roles') void loadRoleReport()
  else if (v === 'discovery') void loadDiscovery()
}

async function load(tab: Tab | '' = '', page = 1, retain = false, rescan = false, pick: 'all' | '' = '') {
  if (closed) return
  if (tab && tab !== result.value?.tab) selected.value.clear()
  clearTimeout(debounce)
  clearTimeout(wait)
  const id = ++generation
  fetching.value = true
  error.value = false
  wait = setTimeout(() => { slow.value = true }, 280)
  const key = row.value?.key
  try {
    const data = await api.post<Result>('/api/current/names/review/page', { ...query(), tab, page, selection: !!pick, ...(rescan ? { rescan } : {}) })
    if (id !== generation) return
    if (pick === 'all') {
      selected.value = new Map(data.chosen.map(r => [r.key, r]))
    }
    result.value = data
    const same = retain ? data.rows.findIndex(r => r.key === key) : -1
    focus(Math.max(0, same >= 0 ? same : retain ? Math.min(index.value, data.rows.length - 1) : 0))
    await nextTick()
    if (!retain && list.value) list.value.scrollTop = 0
    else list.value?.querySelector('.current')?.scrollIntoView?.({ block: 'nearest' })
  } catch (e) {
    if (id === generation) { error.value = true; toastError(message, e) }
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
  return load(result.value?.tab || '', result.value?.page || 1, true)
}
function refresh() {
  selected.value.clear()
  return load(result.value?.tab, result.value?.page, true)
}
function rescan() {
  selected.value.clear()
  if (viewMode.value === 'roles') return loadRoleReport()
  if (viewMode.value === 'discovery') return loadDiscovery()
  return load('', 1, false, true)
}
onMounted(() => {
  void load(props.initialConflict ? 'conflict' : props.initialCheck ? 'check' : '')
  void loadRoleReport()
  if (viewMode.value === 'discovery') void loadDiscovery()
})
onUnmounted(() => { closed = true; generation++; clearTimeout(debounce); clearTimeout(wait) })
watch([scope, search, kind, status, confidence, reasonCode], (now, prev) => {
  if (resetting) return
  generation++
  clearTimeout(debounce)
  selected.value.clear()
  fetching.value = true
  debounce = setTimeout(() => load(result.value?.tab === 'done' ? 'done' : ''), now[1] === prev[1] ? 0 : 220)
  if (viewMode.value === 'discovery') void loadDiscovery()
})
watch([discoverySearch, discoveryKind], () => {
  if (viewMode.value === 'discovery') void loadDiscovery()
})

function select(r: Entry, v: boolean) {
  if (v) selected.value.set(r.key, r)
  else selected.value.delete(r.key)
}
function edit(r: Entry) {
  editing.value = r.key
  draft.value = r.links.map(l => ({ ...l }))
  if (!draft.value.length) {
    for (const hit of r.hits) {
      const matches = props.characters.filter(c => c.original.toLowerCase() === hit.toLowerCase())
      const role = matches.length === 1 ? matches[0] : undefined
      const n = draft.value.filter(l => l.source === hit).length + 1
      const target = [role?.translated, hit].find(t => t && r.raw.includes(t)) || ''
      draft.value.push({ id: role?.id || (r.candidates.length === 1 ? r.candidates[0]! : 0), source: hit, source_n: n,
        target, target_n: target ? draft.value.filter(l => l.target === target).length + 1 : 1 })
    }
    if (!draft.value.length) addLink(r)
  }
}
function addLink(r: Entry) {
  draft.value.push({ id: r.candidates.length === 1 ? r.candidates[0]! : 0, source: r.hits[0] || r.name || '',
    source_n: 1, target: '', target_n: 1 })
}

function displayName(id: number, proposed?: Record<number, string>) {
  const c = people.value.get(id)
  return c ? (c.keep_original ? c.original : c.translated || proposed?.[id] || c.original) : ''
}
const preview = computed(() => {
  const r = row.value
  if (!r || !editing.value) return r?.after || ''
  let text = r.raw || r.original
  const spans: { start: number; end: number; value: string }[] = []
  for (const l of draft.value) {
    const word = r.raw ? l.target : l.source
    const n = r.raw ? l.target_n : l.source_n
    if (!word || !n || !displayName(l.id)) return ''
    const parts = text.split(word)
    if (n >= parts.length) return ''
    const pos = parts.slice(0, n).join(word).length
    spans.push({ start: pos, end: pos + word.length, value: displayName(l.id) })
  }
  let last = text.length
  for (const part of spans.sort((a, b) => b.start - a.start)) {
    if (part.end > last) return ''
    text = text.slice(0, part.start) + part.value + text.slice(part.end)
    last = part.start
  }
  return text
})
function segments(text: string, field: 'source' | 'target') {
  if (!editing.value) {
    const saved = field === 'source' ? row.value?.source_parts : row.value?.target_parts
    if (saved?.length) return saved
  }
  const links = editing.value ? draft.value : row.value?.links || []
  const spans = []
  for (const link of links) {
    const word = link[field]
    const n = field === 'source' ? link.source_n : link.target_n
    if (!word || !n) continue
    const parts = text.split(word)
    if (n >= parts.length) continue
    const start = parts.slice(0, n).join(word).length
    spans.push({ start, end: start + word.length })
  }
  let cursor = 0
  const out = []
  for (const span of spans.sort((a, b) => a.start - b.start)) {
    if (span.start < cursor) continue
    out.push({ text: text.slice(cursor, span.start), marked: false },
      { text: text.slice(span.start, span.end), marked: true })
    cursor = span.end
  }
  out.push({ text: text.slice(cursor), marked: false })
  return out
}
function ignoreSelected() {
  const rows = [...selected.value.values()]
  const linked = rows.filter(r => r.linked).length
  dialog.warning({
    title: '忽略所选 ' + rows.length + ' 条文本？',
    content: (linked ? '将解除其中 ' + linked + ' 条已有的关联，恢复保存的译文。' : '') +
      '所选文本将不再自动关联人名，可在已处理中撤销忽略。',
    positiveText: '确认忽略', negativeText: '取消',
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
    title: '确认关联 ' + count + ' 条文本？',
    content: (all ? '包含当前筛选下所有页面。' : '只处理已选条目。') + '保留原始译文。' +
      (suggestions.length ? '同时根据独立人名译文补全空白中文名：' + suggestions.join('、') : ''),
    positiveText: '确认关联', negativeText: '取消',
    onPositiveClick: () => apply(rows, false, undefined, all),
  })
}
async function apply(rows: Choice[], ignore = false, custom?: Link[], all = false) {
  if (locked.value) return
  const data = result.value!
  saving.value = true
  try {
    const changes = rows.map(r => ({
      key: r.key, fingerprint: r.fingerprint, ignore, links: custom || r.links,
      proposed: ignore || custom ? {} : r.proposed || {},
    }))
    const res = await api.post<{ updated: number }>('/api/current/names/review/apply',
      all ? { ...scopeFlags(), query: { ...query(), tab: data.tab }, digest: data.digest }
        : { ...scopeFlags(), changes })
    const filled = all ? Object.keys(data.proposed).length : changes.some(c => Object.keys(c.proposed).length)
    if (all || filled) selected.value.clear()
    else rows.forEach(r => selected.value.delete(r.key))
    if (filled) emit('changed')
    if (res.updated > 1) toastOk(message, (ignore ? '已忽略 ' : '已关联 ') + res.updated + ' 条')
    await load(data.tab, data.page, true)
  } catch (e) { toastError(message, e) }
  finally { saving.value = false }
}
function undoProcessed(rows: Choice[]) {
  const ignored = rows.filter(r => r.status === 'ignored').length
  dialog.warning({
    title: '撤销 ' + rows.length + ' 条人名处理？',
    content: [rows.length > ignored ? '解除 ' + (rows.length - ignored) + ' 条关联，恢复保存的译文并重新判断。' : '',
      ignored ? '撤销 ' + ignored + ' 条忽略，尽可能恢复忽略前的关联。' : '',
      '保留角色表中的中文名。'].join(''),
    positiveText: '确认撤销', negativeText: '取消',
    onPositiveClick: async () => {
      if (locked.value) return
      saving.value = true
      try {
        await api.post('/api/current/names/review/apply', { ...scopeFlags(),
          changes: rows.map(({ key, fingerprint }) => ({ key, fingerprint, undo_processed: true })) })
        selected.value.clear()
        toastOk(message, '已撤销 ' + rows.length + ' 条处理')
        await load('done', result.value?.page, true)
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
    toastOk(message, '已撤销忽略，保留当前保存的译文')
    await load(result.value?.tab, result.value?.page, true)
  } catch (e) { toastError(message, e) }
  finally { saving.value = false }
}
function detach(r: Entry) {
  dialog.warning({
    title: '解除本条全部关联？', content: '将忽略本条人名并恢复保存的译文 “' + r.raw + '”',
    positiveText: '解除并忽略', negativeText: '取消', onPositiveClick: () => apply([r], true),
  })
}
function addRole(name: string) {
  dialog.warning({ title: '添加角色', content: '将 ' + name + ' 加入人名表，中文名留空，已有译文保持不变。',
    positiveText: '添加', negativeText: '取消', onPositiveClick: async () => {
      try {
        await api.post('/api/current/names/review/add', { name })
        emit('changed')
        await Promise.all([refresh(), loadRoleReport(), viewMode.value === 'discovery' ? loadDiscovery() : Promise.resolve()])
      } catch (e) { toastError(message, e) }
    } })
}
</script>

<template>
  <n-modal :show="true" preset="card" title="人名关联审查" style="width: min(1160px, 96vw)"
    :content-style="{ padding: '0' }" :mask-closable="false" @update:show="v => { if (!v) emit('close') }">
    <template #header-extra>
      <div class="tools">
        <span v-if="slow && result" role="status" class="muted">正在更新…</span>
        <n-button size="small" :type="viewMode === 'roles' ? 'primary' : 'default'" secondary @click="switchView(viewMode === 'roles' ? 'rows' : 'roles')">
          角色策略<template v-if="roleReport?.role_issues_count"> ({{ roleReport.role_issues_count }})</template>
        </n-button>
        <n-button size="small" :type="viewMode === 'discovery' ? 'primary' : 'default'" secondary @click="switchView(viewMode === 'discovery' ? 'rows' : 'discovery')">
          疑似新名<template v-if="discoveryData"> ({{ discoveryData.word_count }})</template>
        </n-button>
        <n-select v-model:value="scope" size="small" :options="scopes" style="width: 184px" :disabled="saving || isRunning" />
        <n-button size="small" quaternary title="重新扫描" :disabled="fetching || saving || isRunning" @click="rescan()">
          <template #icon><n-icon :component="RefreshOutline" /></template>重新扫描
        </n-button>
        <ReviewAI v-if="viewMode === 'rows' && result?.tab !== 'done'" domain="names" :filters="{ ...query(), tab: result?.tab }" :selected="[...selected.keys()]"
          :disabled="locked || !session.hasTranslator" :run-job="runJob" :finished="reviewed" />
      </div>
    </template>

    <!-- 角色策略与同名组视图 -->
    <div v-if="viewMode === 'roles'" class="workspace subview">
      <div class="subview-head">
        <div class="tools">
          <strong>项目级角色策略</strong>
          <span class="muted">先一次性处理常见说话人标签与同名变量，剩余语义歧义再逐句判断（零模型调用）。</span>
        </div>
        <div class="tools">
          <n-select v-if="roleReport" size="small" style="width: 148px" :value="roleReport.ruleset"
            :options="[{ label: '规则：新版 (v2)', value: 'v2' }, { label: '规则：旧版回退', value: 'legacy' }]"
            @update:value="(v: string) => openPolicyPreview([{ op: 'set_ruleset', ruleset: v }])" />
          <n-button v-if="roleReport?.history?.length" size="small" :disabled="policyBusy" @click="openUndoPreview()">撤销上次策略</n-button>
          <n-button size="small" @click="switchView('rows')">返回逐句列表</n-button>
        </div>
      </div>

      <div class="subview-body">
        <div v-if="roleLoading && !roleReport" class="empty">正在本地统计角色使用情况…</div>
        <template v-else-if="roleReport">
          <n-alert v-for="(al, i) in roleReport.paused_alerts" :key="i" type="warning" style="margin-bottom: 10px">
            <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap">
              <span>{{ al.message }}</span>
              <n-button v-if="al.kind === 'identity_group' && al.primary_id" size="tiny" :disabled="policyBusy"
                @click="openPolicyPreview([{ op: 'ungroup_identity', primary_id: al.primary_id }])">
                解除该暂停组
              </n-button>
            </div>
          </n-alert>

          <section v-if="roleReport.speaker_suggestions.length" class="card-sec">
            <div class="sec-head">
              <h4>系统建议：可能仅作说话人（按影响行数排序）</h4>
              <n-button size="small" type="primary" secondary :disabled="policyBusy"
                @click="openPolicyPreview(roleReport.speaker_suggestions.map(s => ({ op: 'set_policy', character_id: s.id, mode: 'speaker_only' })))">
                预览全部设为仅说话人（{{ roleReport.speaker_suggestions.length }}）
              </n-button>
            </div>
            <div v-for="s in roleReport.speaker_suggestions" :key="s.id" class="role-card">
              <div class="role-card__main">
                <div>
                  <b>{{ s.display_name }}</b> <span class="muted">{{ s.variable ? `(${s.variable})` : '' }}</span>
                  <n-tag size="small" style="margin-left: 6px">正文 {{ s.mention_rows }} 行</n-tag>
                  <n-tag size="small" style="margin-left: 4px">台词 {{ s.lines_count }} 句</n-tag>
                  <span class="muted" style="margin-left: 8px">精确 {{ s.case_counts.exact }} / 小写 {{ s.case_counts.lower }} / 全大写 {{ s.case_counts.upper }}</span>
                </div>
                <div class="muted" style="margin-top: 4px">{{ s.suggest_reason }}</div>
                <div v-for="(smp, j) in s.samples.slice(0, 2)" :key="j" class="sample-line">示例：{{ smp.original }}</div>
              </div>
              <n-space>
                <n-button size="small" type="primary" :disabled="policyBusy"
                  @click="openPolicyPreview([{ op: 'set_policy', character_id: s.id, mode: 'speaker_only' }])">设为仅说话人</n-button>
                <n-button size="small" :disabled="policyBusy"
                  @click="openPolicyPreview([{ op: 'set_policy', character_id: s.id, mode: 'review' }])">保持逐句判断</n-button>
              </n-space>
            </div>
          </section>

          <section v-if="roleReport.duplicate_groups.length" class="card-sec">
            <div class="sec-head">
              <h4>同名角色变量组</h4>
              <span class="muted">仅对显示名完全相同的静态角色提供分组建议，保留原变量与历史标记。</span>
            </div>
            <div v-for="g in roleReport.duplicate_groups" :key="g.display_name" class="role-card">
              <div class="role-card__main">
                <div>
                  <b>{{ g.display_name }}</b>
                  <n-tag size="small" style="margin-left: 6px" :type="g.status === 'grouped' ? 'success' : g.status === 'paused' ? 'warning' : 'default'">
                    {{ g.status === 'grouped' ? '已确认同一人' : g.status === 'paused' ? '已暂停待复核' : g.status === 'distinct' ? '已标为不同人' : '待确认' }}
                  </n-tag>
                  <span class="muted" style="margin-left: 8px">正文命中 {{ g.impact_rows }} 行 · {{ g.members.length }} 个变量</span>
                </div>
                <div class="member-list">
                  <div v-for="m in g.members" :key="m.id" class="member-item">
                    <span>#{{ m.id }} <b>{{ m.variable || m.display_name }}</b> → {{ m.effective_name }}（台词 {{ m.lines_count }}）</span>
                    <n-tag v-if="m.is_dynamic" size="tiny" type="info">动态名</n-tag>
                    <span v-if="m.spoken_samples[0]" class="muted">「{{ m.spoken_samples[0] }}」</span>
                  </div>
                </div>
                <div v-if="g.block_reasons.length" class="warn-text">暂不可建组：{{ g.block_reasons.join('；') }}</div>
              </div>
              <n-space vertical size="small" align="end">
                <template v-if="g.status === 'grouped' || g.status === 'paused'">
                  <n-button size="small" :type="g.status === 'paused' ? 'warning' : 'default'" :disabled="policyBusy"
                    @click="openPolicyPreview([{ op: 'ungroup_identity', primary_id: g.primary_id }])">
                    解除同名组
                  </n-button>
                </template>
                <template v-else>
                  <n-select v-if="g.can_group" size="small" style="width: 170px"
                    :value="dupPrimaryChoice[g.display_name] || g.primary_id"
                    :options="g.members.map(m => ({ label: `主角色：${m.variable || m.display_name} (#${m.id})`, value: m.id }))"
                    @update:value="(v: number) => dupPrimaryChoice[g.display_name] = v" />
                  <n-space>
                    <n-button v-if="g.can_group" size="small" type="primary" :disabled="policyBusy"
                      @click="openPolicyPreview([{ op: 'set_identity_group', primary_id: dupPrimaryChoice[g.display_name] || g.primary_id, member_ids: g.members.map(m => m.id) }])">
                      同一人（共用主角色）
                    </n-button>
                    <n-button v-if="g.status !== 'distinct'" size="small" :disabled="policyBusy"
                      @click="openPolicyPreview([{ op: 'mark_distinct', display_name: g.display_name, member_ids: g.members.map(m => m.id) }])">
                      不同人（分别判断）
                    </n-button>
                  </n-space>
                </template>
              </n-space>
            </div>
          </section>

          <section class="card-sec">
            <div class="sec-head">
              <h4>全部角色正文策略（{{ filteredRoleRows.length }}）</h4>
              <n-input v-model:value="roleSearch" size="small" placeholder="筛选角色或变量" clearable style="width: 220px" />
            </div>
            <div v-for="r in filteredRoleRows.slice(0, 80)" :key="r.id" class="role-row">
              <div class="role-row__info">
                <b>{{ r.display_name }}</b>
                <span class="muted">{{ r.variable ? `(${r.variable})` : '' }}</span>
                <n-tag v-if="r.is_anonymous" size="tiny">匿名符号</n-tag>
                <n-tag v-if="r.policy_paused" size="tiny" type="warning">策略暂停</n-tag>
                <span class="muted">台词 {{ r.lines_count }} · 正文 {{ r.mention_rows }} 行</span>
              </div>
              <n-select size="small" style="width: 132px" :value="r.policy_mode" :options="policyOptions"
                :disabled="policyBusy"
                @update:value="(v: string) => openPolicyPreview([{ op: 'set_policy', character_id: r.id, mode: v }])" />
            </div>
          </section>
        </template>
      </div>
    </div>

    <!-- 独立未知专名发现视图 -->
    <div v-else-if="viewMode === 'discovery'" class="workspace subview">
      <div class="subview-head">
        <div class="tools">
          <strong>可能漏收的人名</strong>
          <span v-if="discoveryData" class="muted">共 {{ discoveryData.word_count }} 个词条，涉及 {{ discoveryData.row_count }} 行（独立于已知人名判定）</span>
        </div>
        <div class="tools">
          <n-select v-model:value="discoveryKind" size="small" style="width: 120px"
            :options="[{ label: '全部类型', value: '' }, { label: '对话', value: 'dialogue' }, { label: '字符串', value: 'ui' }]" />
          <n-input v-model:value="discoverySearch" size="small" placeholder="搜索疑似新名" clearable style="width: 200px" />
          <n-button size="small" @click="switchView('rows')">返回逐句列表</n-button>
        </div>
      </div>

      <div class="subview-body">
        <div v-if="discoveryLoading && !discoveryData" class="empty">正在本地汇总未知专名…</div>
        <template v-else-if="discoveryData">
          <div v-if="!discoveryData.items.length" class="empty">当前没有待查看的疑似未收录专名。</div>
          <div v-for="item in discoveryData.items.slice(0, 120)" :key="item.norm" class="role-card">
            <div class="role-card__main">
              <div>
                <b>{{ item.word }}</b>
                <n-tag size="small" style="margin-left: 6px">{{ item.row_count }} 行 / {{ item.count }} 次</n-tag>
                <span v-if="item.variants.length > 1" class="muted" style="margin-left: 6px">变体：{{ item.variants.join('、') }}</span>
              </div>
              <div v-if="Object.keys(item.speakers).length" class="muted" style="margin-top: 3px">
                常见说话人：{{ Object.entries(item.speakers).slice(0, 4).map(([k, v]) => `${k}(${v})`).join('、') }}
              </div>
              <div v-for="(smp, j) in item.samples" :key="j" class="sample-line">
                [{{ smp.file }}:{{ smp.line }}] {{ smp.original }}
              </div>
            </div>
            <n-space vertical size="small" align="end">
              <n-space>
                <n-button size="small" @click="inspectDiscoveryWord(item)">查看全部出现位置</n-button>
                <n-button size="small" type="primary" secondary @click="addRole(item.word)">加入角色</n-button>
              </n-space>
              <n-space>
                <n-button size="small" quaternary @click="toGlossary(item.word)">转术语候选</n-button>
                <n-button size="small" quaternary @click="dismissDiscoveryWord(item.word)">标为非人名</n-button>
              </n-space>
            </n-space>
          </div>

          <details v-if="discoveryData.dismissed?.length" style="margin-top: 16px">
            <summary>已标为非人名的词条（{{ discoveryData.dismissed.length }}，不影响后续正式录入的角色）</summary>
            <div class="dismissed-list">
              <n-tag v-for="d in discoveryData.dismissed" :key="d.norm_word" closable size="small"
                @close="restoreDiscoveryWord(d.word)">{{ d.word }}</n-tag>
            </div>
          </details>
        </template>
      </div>
    </div>

    <!-- 主逐句审查视图 -->
    <div v-else class="workspace">
      <div class="toolbar">
        <nav aria-label="按处理进度筛选">
          <button v-for="tab in tabs" :key="tab.key" :aria-pressed="tab.key === result?.tab"
                  :disabled="!result || fetching || saving" @click="load(tab.key)">
            {{ tab.title }} <span>{{ result?.counts[tab.key] ?? '–' }}</span>
          </button>
        </nav>
        <div class="tools find">
          <n-input v-model:value="search" size="small" placeholder="搜索人名、文本或文件" clearable :disabled="saving">
            <template #prefix><n-icon :component="SearchOutline" /></template>
          </n-input>
          <n-button size="small" :type="filters || kind || confidence || status || reasonCode ? 'primary' : 'default'" @click="filters = !filters">
            <template #icon><n-icon :component="OptionsOutline" /></template>筛选
          </n-button>
        </div>
      </div>
      <div v-if="filters" class="tools filters">
        <n-select v-model:value="kind" size="small" :options="[
          {label:'全部类型', value:''}, {label:'对话',value:'dialogue'}, {label:'字符串',value:'ui'}]" />
        <n-select v-model:value="status" size="small" :options="[{label:'全部判定',value:''},
          ...Object.entries(labels).map(([value,label]) => ({value,label}))]" />
        <n-select v-model:value="confidence" size="small" :options="[{label:'全部来源',value:''},
          {label:'本地规则',value:'rule'}, {label:'AI 高置信',value:'high'}, {label:'AI 低置信',value:'low'}]" />
        <n-select v-model:value="reasonCode" size="small" :options="[{label:'全部原因',value:''},
          ...Object.entries(reasonLabels).map(([value,label]) => ({value,label}))]" />
        <n-button size="small" text @click="kind = status = confidence = reasonCode = search = ''">清除筛选</n-button>
      </div>
      <div class="hint" role="status">
        <template v-if="focusWord">
          正在查看疑似新名「<b>{{ focusWord }}</b>」的全部出现位置。
          <n-button text type="primary" size="small" @click="clearDiscoveryFocus">返回全部列表</n-button>
        </template>
        <template v-else-if="error">更新失败，已保留当前页面。<n-button text type="primary" @click="refresh">重试</n-button></template>
        <template v-else-if="!result">正在本地查找人名，不会调用 AI。</template>
        <template v-else>{{ active?.hint }}</template>
      </div>

      <div v-if="result && row" class="panes">
        <aside>
          <div class="list-head">
            <n-checkbox :checked="allSelected" :indeterminate="selected.size > 0 && !allSelected" :disabled="locked"
              @update:checked="v => v ? load(result?.tab,result?.page,true,false,'all') : selected.clear()">全选筛选结果（{{ result.total }} 条）</n-checkbox>
            <n-button v-if="eligible && !selected.size" size="small" text type="primary" :disabled="locked" @click="confirmRows([],true)">
              关联全部 {{ result.total }} 条
            </n-button>
          </div>
          <div ref="list" class="queue">
            <div v-for="(r,i) in result.rows" :key="r.key" class="entry" :class="{ current: i === index, picked:selected.has(r.key) }">
              <n-checkbox :checked="selected.has(r.key)" :disabled="locked"
                :aria-label="'选择第' + (i+1) + '条'" @update:checked="v => select(r,v)" />
              <button class="summary" :aria-current="i === index" @click="focus(i)">
                <span class="mini"><span>{{ r.kind === 'ui' ? '字符串' : r.speaker || '对话' }}</span>
                  <n-tag size="small" :type="eligible ? 'success' : result.tab==='conflict' ? 'error' : result.tab==='check' ? 'warning' : 'default'">{{ ['approved','ignored'].includes(r.status) ? '人工' : r.confidence==='rule' ? '规则' : 'AI' }} · {{ r.status==='bind' ? '建议关联' : r.status==='rule' ? '匹配' : labels[r.status] }}</n-tag></span>
                <b><template v-if="r.source_parts?.length"><span v-for="(part,j) in r.source_parts" :key="j" :class="{marked:part.marked}">{{ part.text }}</span></template>
                  <template v-else>{{ r.original }}</template></b>
                <span><template v-if="r.target_parts?.length"><span v-for="(part,j) in r.target_parts" :key="j" :class="{marked:part.marked}">{{ part.text }}</span></template>
                  <template v-else>{{ r.before || '待翻译' }}</template></span>
              </button>
            </div>
          </div>
          <div class="list-foot">
            <n-pagination size="small" :page="result.page" :page-size="30" :page-slot="5"
                          :item-count="result.total" :disabled="saving || fetching" @update:page="p => load(result?.tab,p)" />
          </div>
        </aside>

        <main>
          <div ref="panel" class="detail" :key="row.key">
            <div class="meta">
              <n-tag size="small" :type="eligible ? 'success' : result.tab === 'done' ? 'default' : 'warning'">{{ labels[row.status] }}</n-tag>
              <n-tag v-for="rc in (row.reason_codes || []).filter(c => c !== 'exact_unique')" :key="rc" size="small">
                {{ reasonLabels[rc] || rc }}
              </n-tag>
              <span v-if="row.confidence !== 'rule'">AI {{ row.confidence === 'high' ? '高' : '低' }}置信</span>
              <span>{{ row.file }}<template v-if="row.line"> · 第 {{ row.line }} 行</template></span>
              <ReviewAI v-if="result.tab !== 'done' && !['approved','ignored'].includes(row.status) && !(row.reason_codes || []).includes('ui_identity_conflict')" domain="names" :one="row.key"
                :filters="query()" :selected="[]" :disabled="locked || !session.hasTranslator"
                :run-job="runJob" :finished="reviewed" />
              <n-text v-else-if="result.tab !== 'done' && (row.reason_codes || []).includes('ui_identity_conflict')" depth="3" style="font-size: 12px">
                身份冲突需手动指定角色，不支持 AI 裁定
              </n-text>
            </div>
            <div class="example">
              <div><label>原文</label><p><span v-for="(part,i) in segments(row.original,'source')" :key="i" :class="{ marked: part.marked }">{{ part.text }}</span></p></div>
              <div v-if="row.raw"><label>{{ editing ? '保存的译文' : '当前译文' }}</label><p><span v-for="(part,i) in segments(editing ? row.raw : row.before,'target')" :key="i" :class="{ marked: part.marked }">{{ part.text }}</span></p></div>
              <div v-if="editing || row.links.length" class="after">
                <label>{{ row.raw ? '关联后' : '人名预览' }}</label>
                <p>{{ preview || '请检查下方的人名片段和出现次数' }}</p>
              </div>
            </div>
            <template v-if="!editing">
              <template v-if="row.bound?.length">
                <h4>已关联角色</h4>
                <div v-for="id in row.bound" :key="id" class="relation">
                  <b>{{ people.get(id)?.original || '角色已失效' }}</b>
                  <n-icon :component="ArrowForwardOutline" />
                  <strong>{{ displayName(id) || '请重新指定角色' }}</strong>
                </div>
              </template>
              <h4 v-if="row.links.length">{{ row.linked ? '建议的对应关系' : '人名对应关系' }}</h4>
              <div v-for="(l,i) in row.links" :key="i" class="relation">
                <b>{{ l.source }}</b><span v-if="l.target">译作「{{ l.target }}」</span>
                <n-icon :component="ArrowForwardOutline" />
                <strong>{{ displayName(l.id, row.proposed) }}</strong>
                <small v-if="row.proposed?.[l.id]">将补全中文名 {{ row.proposed[l.id] }}</small>
                <small v-else-if="people.get(l.id)?.keep_original">保留原名</small>
              </div>
              <p v-if="eligible && row.raw && row.before === row.after" class="muted">当前显示不变。翻译时已自动生效，确认可固定，以后修改角色名时会同步更新。</p>
              <p v-if="!eligible || row.confidence !== 'rule'" class="explain">{{ row.reason }}</p>
              <div v-if="row.action_scope === 'role'" style="margin-top: 8px">
                <n-button size="small" secondary type="primary" @click="switchView('roles')">前往角色策略一次性设置</n-button>
              </div>
              <div v-if="row.excluded_spans?.length" class="excluded-box">
                <div class="muted">已按规则排除的位置（如需例外可点击下方“手动关联”覆盖）：</div>
                <div v-for="(ex, i) in row.excluded_spans" :key="i" class="sample-line">
                  <b>{{ ex.text }}</b>（第 {{ ex.source_n }} 处）— {{ ex.rule_detail }}
                </div>
              </div>
              <div v-if="row.discovery_refs?.length" class="excluded-box">
                <div class="muted">附带发现疑似未收录专名（不影响已知人名关联）：</div>
                <n-space size="small" style="margin-top: 4px">
                  <n-button v-for="w in row.discovery_refs" :key="w" size="tiny" dashed @click="addRole(w)">补录角色 {{ w }}</n-button>
                </n-space>
              </div>
              <n-button v-if="row.name && row.status === 'missing'" size="small" :disabled="locked" @click="addRole(row.name)">补录角色 {{ row.name }}</n-button>
              <details v-if="row.context.length"><summary>查看上下文</summary>
                <p v-for="(line,i) in row.context" :key="i">{{ line }}</p>
              </details>
            </template>
            <template v-else>
              <h4>指定人名</h4>
              <p class="muted">填写句中实际出现的文字。只保留需要跟随人名表的部分，保存会替换本句原有关联。</p>
              <div v-for="(l,i) in draft" :key="i" class="edit">
                <div><label>对应角色</label><n-select filterable :value="l.id || null" @update:value="(id: number) => l.id = id" :options="roles" placeholder="选择角色" /></div>
                <div><label>原文片段</label><n-input v-model:value="l.source" @update:value="l.source_n = 1" placeholder="如 Alice" />
                  <n-input-number v-if="l.source && row.original.split(l.source).length > 2" v-model:value="l.source_n" :min="1" size="small">
                    <template #prefix>第</template><template #suffix>处</template>
                  </n-input-number>
                </div>
                <div v-if="row.raw"><label>译文片段</label><n-input v-model:value="l.target" @update:value="l.target_n = 1" placeholder="如 爱丽丝" />
                  <n-input-number v-if="l.target && row.raw.split(l.target).length > 2" v-model:value="l.target_n" :min="1" size="small">
                    <template #prefix>第</template><template #suffix>处</template>
                  </n-input-number>
                </div>
                <n-button text @click="draft.splice(i,1)">移除</n-button>
              </div>
              <n-button size="small" dashed @click="addLink(row)">＋ 添加一处</n-button>
            </template>
          </div>
          <footer>
            <template v-if="editing">
              <n-button @click="editing = ''">取消</n-button>
              <n-button type="primary" :disabled="locked || !draft.length || !preview" @click="apply([row], false, draft)">保存关联</n-button>
            </template>
            <template v-else-if="selected.size">
              <span class="muted">已选 {{ selected.size }} 条（含跨页）</span>
              <n-button @click="selected.clear()">清空选择</n-button>
              <n-button v-if="result.tab==='done'" type="primary" :disabled="locked" @click="undoProcessed([...selected.values()])">撤销所选</n-button>
              <n-button v-else :type="result.tab==='ignore' ? 'primary':'default'" :disabled="locked" @click="ignoreSelected">忽略所选</n-button>
              <n-button v-if="eligible" type="primary" :disabled="locked" @click="confirmRows([...selected.values()])">关联所选 {{ selected.size }} 条</n-button>
            </template>
            <template v-else>
              <n-button v-if="result.tab==='done' && row.status!=='ignored'" :disabled="locked" @click="undoProcessed([row])">撤销关联</n-button>
              <n-button v-if="row.status === 'ignored'" type="primary" :disabled="locked" @click="undoIgnore(row)">撤销忽略</n-button>
              <n-button v-else-if="row.linked || row.status === 'approved'" :disabled="locked" @click="detach(row)">解除并忽略</n-button>
              <n-button v-else :disabled="locked" title="保留原文和译文，本句不再自动关联人名" @click="apply([row],true)">忽略本句</n-button>
              <n-button :type="eligible || row.status === 'ignored' ? 'default' : 'primary'" :disabled="locked" @click="edit(row)">
                {{ row.linked || row.bound?.length || row.links.length ? '修改关联' : '手动关联' }}
              </n-button>
              <n-button v-if="eligible" type="primary" :disabled="locked" @click="confirmRows([row])">
                <template #icon><n-icon :component="CheckmarkOutline" /></template>确认关联
              </n-button>
            </template>
          </footer>
        </main>
      </div>
      <div v-else class="empty">
        <n-icon size="30" :component="LinkOutline" />
        <template v-if="result">
          <strong>{{ search || kind || status || confidence || reasonCode ? '没有符合筛选条件的文本' : '这里没有待处理的文本' }}</strong>
          <n-button v-if="search || kind || status || confidence || reasonCode" @click="kind = status = confidence = reasonCode = search = ''">清除筛选</n-button>
          <template v-else>
            <n-button v-for="t in tabs.filter(t => result?.counts[t.key])" :key="t.key" @click="load(t.key)">
              查看{{ t.title }} · {{ result.counts[t.key] }}
            </n-button>
            <span v-if="!Object.values(result.counts).some(Boolean)">可在右上角切换范围，检查待翻译文本或全部内容。</span>
          </template>
        </template>
        <span v-else>{{ error ? '未能读取文本' : '正在整理人名候选…' }}</span>
      </div>
    </div>

    <!-- 策略变更/撤销预览确认弹窗 -->
    <n-modal :show="!!policyPreview" preset="card" title="确认角色策略变更" style="width: min(680px, 95vw)"
      :mask-closable="false" @update:show="v => { if (!v) policyPreview = null }">
      <div v-if="policyPreview" class="preview-body">
        <p><b>{{ policyPreview.data.summary }}</b></p>
        <n-alert v-if="policyPreview.data.conflicts.length" type="error" style="margin-bottom: 10px">
          {{ policyPreview.data.conflicts.join('；') }}
        </n-alert>
        <p class="muted">
          影响 {{ policyPreview.data.impact.affected_rows }} 行 · 将刷新 {{ policyPreview.data.impact.source_refreshed }} 条未人工处理且未绑定的来源模板。已有译文绑定和人工决定保持不变。
        </p>
        <n-alert v-if="policyPreview.data.impact.historical_bound_count" type="warning" style="margin-bottom: 10px">
          检测到 {{ policyPreview.data.impact.historical_bound_count }} 条已有译文绑定指向受影响角色（不会自动解绑，可随后人工核对）。
        </n-alert>
        <div v-if="policyPreview.data.impact.samples.length" class="preview-samples">
          <div class="muted" style="margin-bottom: 6px">变更前后示例（最多 10 条）：</div>
          <div v-for="s in policyPreview.data.impact.samples" :key="s.key" class="sample-card">
            <div>{{ s.original }}</div>
            <div class="muted">模板：{{ s.before_source || '（无）' }} → {{ s.after_source || '（无）' }} · 未决：{{ s.before_unresolved }} → {{ s.after_unresolved }}</div>
          </div>
        </div>
        <n-space justify="end" style="margin-top: 14px">
          <n-button :disabled="policyBusy" @click="policyPreview = null">取消</n-button>
          <n-button type="primary" :loading="policyBusy" :disabled="!policyPreview.data.can_apply" @click="confirmPolicyPreview">确认应用</n-button>
        </n-space>
      </div>
    </n-modal>
  </n-modal>
</template>

<style scoped>
.workspace { height: min(760px, calc(100dvh - 104px)); display: flex; flex-direction: column; color: var(--rt-text1); }
.tools, .toolbar, nav, .meta, .list-head, .list-foot, footer, .relation, .mini { display:flex; align-items:center; gap:10px; }
.tools { gap: 6px; }
.find { width: 260px; }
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
.panes { flex:1; display:grid; min-height:0; grid-template-columns: 36% 1fr; border-top:1px solid var(--rt-border); }
aside, main { display:flex; flex-direction:column; min-height:0; min-width:0; }
aside { background:var(--rt-surface1); border-right:1px solid var(--rt-border); }
.list-head, .list-foot { min-height:46px; padding-inline:16px; border-bottom:1px solid var(--rt-border); font-size:13px; }
.list-foot { justify-content:center; border-top:1px solid var(--rt-border); border-bottom:0; }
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
.edit { display:flex; align-items:flex-start; gap:10px; margin-bottom:12px; }
.edit > div { min-width:0; flex:1; }
.edit > div:first-child { flex:1.5; }
.edit .n-button { margin-top:32px; }
footer { justify-content:flex-end; padding:14px 22px; border-top:1px solid var(--rt-border); }
footer .muted { margin-right:auto; }
.empty { flex:1; display:grid; justify-items:center; align-content:center; gap:16px; color:var(--rt-text2); }

.subview-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; padding: 12px 22px; border-bottom: 1px solid var(--rt-border); background: var(--rt-surface1); }
.subview-body { flex: 1; overflow: auto; padding: 16px 22px; }
.card-sec { margin-bottom: 20px; }
.sec-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 10px; }
.sec-head h4 { margin: 0; }
.role-card { display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; padding: 12px 14px; border: 1px solid var(--rt-border); border-radius: 8px; margin-bottom: 10px; background: var(--rt-surface1); }
.role-card__main { flex: 1; min-width: 0; }
.member-list { margin-top: 6px; display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
.member-item { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.warn-text { margin-top: 6px; font-size: 12px; color: var(--rt-warning, #e6a23c); }
.role-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 12px; border-bottom: 1px solid var(--rt-border); }
.role-row__info { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.dismissed-list { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.preview-samples { max-height: 260px; overflow: auto; margin-top: 8px; }
.sample-card { padding: 8px 10px; border: 1px solid var(--rt-border); border-radius: 6px; margin-bottom: 6px; font-size: 13px; }

@media (max-width: 940px) {
  .toolbar { flex-wrap:wrap; gap:8px; padding-bottom:8px; }
  .panes { grid-template-columns: 320px 1fr; }
  .detail { padding:12px; }
}
</style>
