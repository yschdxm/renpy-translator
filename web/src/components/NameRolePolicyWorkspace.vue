<script setup lang="ts">
import { tr } from '../i18n'
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import NameHighlight from './NameHighlight.vue'
import { buildReverseHighlights, type HighlightSpan, type ReverseSpan } from '../lib/nameHighlights'
import './nameReview.css'
import { NButton, NPagination, NSpin, useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'

type PolicyMode = 'auto' | 'speaker_only' | 'proper' | 'review'
type PolicyItemKind = 'addressing' | 'shared' | 'duplicate' | 'individual'
type PolicyGroupKey = 'occupation' | 'generic' | 'shared' | 'duplicate' | 'individual'
type ViewFilter = 'pending' | 'processed' | 'all'
type Disposition = 'pending' | 'processed' | 'inactive'
type DuplicateAction = 'group' | 'distinct' | 'ungroup'

interface ExampleHighlight { start: number; end: number; text?: string }
interface RoleSample {
  key?: string; kind?: string; original: string; raw?: string; speaker?: string
  file?: string; line?: number; highlights?: ExampleHighlight[]; reverse_spans?: ReverseSpan[]
}
interface RoleItem {
  speaker_kind?: 'occupation' | 'generic' | 'individual'
  id: number; variable: string; display_name: string; cn_name: string; keep_original: boolean
  effective_name: string; is_dynamic: boolean; dynamic_source_var?: string; aliases: string[]
  lines_count: number; is_anonymous: boolean; mention_rows: number; pending_rows?: number; reverse_rows?: number
  case_counts: { exact: number; lower: number; upper: number; other: number }
  samples: RoleSample[]; spoken_samples: string[]
  policy_mode: PolicyMode; auto_confirmed?: boolean; policy_paused: boolean; policy_paused_reason: string
  identity_primary_id: number | null; identity_is_primary: boolean
  identity_paused: boolean; identity_paused_reason: string
  suggested_mode: string; suggest_reason: string
}
interface SharedDynamicGroup {
  source_var: string; display_name: string; pending?: boolean; status: 'confirmed' | 'blocked' | 'suggested'
  primary_id: number; can_confirm_spelling: boolean; block_reasons: string[]
  has_hidden_state: boolean; has_player_input: boolean; impact_rows: number; pending_rows?: number
  samples: RoleSample[]
  members: { id: number; variable: string; display_name: string; cn_name: string; lines_count: number; def_file: string; def_line: number }[]
}
interface DuplicateGroup {
  display_name: string; pending?: boolean; status: 'grouped' | 'paused' | 'distinct' | 'suggested'
  primary_id: number | null; can_group: boolean; block_reasons: string[]; impact_rows: number; pending_rows?: number
  samples: RoleSample[]
  members: {
    id: number; variable: string; display_name: string; cn_name: string; keep_original: boolean
    effective_name: string; is_dynamic: boolean; aliases: string[]; lines_count: number
    policy_mode: string; spoken_samples: string[]
  }[]
}
interface RoleReport {
  revision: number; project_language?: string; role_issues_count: number
  speaker_suggestions: RoleItem[]; duplicate_groups: DuplicateGroup[]
  shared_dynamic_groups?: SharedDynamicGroup[]
  paused_alerts: { kind: string; message: string; character_id?: number; primary_id?: number }[]
  roles: RoleItem[]
  history: { id: number; revision: number; action: string; summary: string; created_at: string }[]
}
interface PolicyPreview {
  revision: number; summary: string; conflicts: string[]; can_apply: boolean; digest: string; history_id?: number
  impact: {
    affected_rows: number; source_refreshed: number; historical_bound_count: number
    historical_bound_warnings?: { key: string; original: string; raw: string; note: string }[]
    samples: { key: string; original: string; before_source: string; after_source: string; before_unresolved: number; after_unresolved: number }[]
  }
}
interface PolicyItem {
  key: string; kind: PolicyItemKind; title: string; variable: string; status: Disposition
  statusLabel: string; impact: number; pendingRows: number; impactRows: number
  mentionRows: number; linesCount: number; searchText: string
  role?: RoleItem; speaker?: RoleItem; shared?: SharedDynamicGroup; duplicate?: DuplicateGroup
}
interface PreviewState {
  mode: 'apply' | 'bulk' | 'undo'; data: PolicyPreview; itemKey?: string
  ops?: Record<string, unknown>[]; signature?: string; historyId?: number | null
}

const props = withDefaults(defineProps<{
  report: RoleReport
  disabled?: boolean
  contextKey?: string | number
}>(), { disabled: false, contextKey: '' })
const emit = defineEmits<{
  (event: 'update:report', value: RoleReport): void
  (event: 'changed'): void
  (event: 'reload'): void
  (event: 'example', key: string, focus?: ExampleHighlight): void
  (event: 'scope', keys: string[]): void
  (event: 'busy', value: boolean): void
}>()
const message = useMessage()

const GROUPS: { key: PolicyGroupKey; label: string; hint: string }[] = [
  { key: 'occupation', get label() { return tr('职业') }, get hint() { return tr('判断正文中的职业名称是指特定角色，还是泛指该职业。') } },
  { key: 'generic', get label() { return tr('称呼与通用标签') }, get hint() { return tr('检查代词、群体称呼、亲属称谓和系统标签等是否指向特定角色。') } },
  { key: 'shared', get label() { return tr('共用名字') }, get hint() { return tr('几个角色从同一变量取名，先确定正文使用谁的译名。') } },
  { key: 'duplicate', get label() { return tr('重名角色') }, get hint() { return tr('确认同名角色是否共用译名。') } },
  { key: 'individual', get label() { return tr('需要单独处理') }, get hint() { return tr('逐个设置角色名称在正文中的识别方式。') } },
]
const MODES: { value: PolicyMode; label: string; description: string }[] = [
  { value: 'auto', get label() { return tr('自动判断') }, get description() { return tr('按语言、拼写和上下文判断。确认后不再提示该称呼，歧义仍逐句核对。') } },
  { value: 'speaker_only', get label() { return tr('正文不关联') }, get description() { return tr('角色名仍可翻译，正文中的称呼或普通词不随角色改名。') } },
  { value: 'proper', get label() { return tr('优先按人名识别') }, get description() { return tr('适合常被当作普通词的人名，仍会检查拼写边界与重名。') } },
  { value: 'review', get label() { return tr('逐句确认') }, get description() { return tr('遇到可能指向该角色的写法时，保留句子供人工核对。') } },
]
const MODE_LABEL: Record<PolicyMode, string> = {
  auto: '自动判断', speaker_only: '正文不关联', proper: '优先按人名识别', review: '逐句确认',
}
const GROUP_INDEX = new Map(GROUPS.map((group, index) => [group.key, index]))

// 只拆分展示，批量操作和 AI 建议仍按 addressing:id 匹配。旧报告不推断职业。
function displayGroup(item: PolicyItem): PolicyGroupKey {
  if (item.kind !== 'addressing') return item.kind
  const kind = item.speaker?.speaker_kind ?? item.role?.speaker_kind
  return kind === 'occupation' || kind === 'individual' ? kind : 'generic'
}

const currentReport = shallowRef<RoleReport>(props.report)
const viewFilter = ref<ViewFilter>('pending')
const search = ref('')
const selectedKey = ref<string | null>(null)
const modeChoice = ref<Record<string, PolicyMode>>({})
const primaryChoice = ref<Record<string, number>>({})
const actionChoice = ref<Record<string, DuplicateAction>>({})
const activePreview = ref<PreviewState | null>(null)
const previewError = ref('')
const detail = ref<HTMLElement>()
const previewPanel = ref<HTMLElement>()
watch(selectedKey, () => {
  if (detail.value) detail.value.scrollTop = 0
}, { flush: 'post' })
watch([activePreview, previewError], ([preview, error]) => {
  if (preview || error) previewPanel.value?.scrollIntoView?.({ block: 'nearest' })
}, { flush: 'post' })
const busyKind = ref<'' | 'preview' | 'bulk-preview' | 'apply' | 'undo-preview' | 'undo' | 'refresh'>('')
const lastAction = ref<{ kind: 'apply' | 'undo'; summary: string } | null>(null)
let actionToken = 0
let closed = false

const busy = computed(() => Boolean(busyKind.value))
const locked = computed(() => props.disabled || busy.value)
watch(busy, value => emit('busy', value), { immediate: true })

function normalizedSearch(value: unknown) { return String(value ?? '').toLocaleLowerCase() }

function hasPolicy(role: RoleItem) {
  return role.policy_paused || role.auto_confirmed || role.policy_mode !== 'auto'
}

function compareItems(a: PolicyItem, b: PolicyItem) {
  return GROUP_INDEX.get(displayGroup(a))! - GROUP_INDEX.get(displayGroup(b))!
    || b.impact - a.impact
    || b.mentionRows - a.mentionRows
    || b.linesCount - a.linesCount
    || a.title.localeCompare(b.title, 'zh-CN')
    || a.key.localeCompare(b.key)
}

const items = computed<PolicyItem[]>(() => {
  const data = currentReport.value
  const byRole = new Map((data.roles || []).map(role => [role.id, role]))
  const grouped = new Set<number>()
  const seen = new Set<string>()
  const result: PolicyItem[] = []
  const add = (item: PolicyItem) => {
    if (seen.has(item.key)) return
    seen.add(item.key)
    result.push(item)
  }

  for (const s of data.speaker_suggestions || []) {
    const role = byRole.get(s.id) || s
    if (hasPolicy(role)) continue
    const pendingRows = s.pending_rows ?? s.mention_rows
    add({
      key: 'addressing:' + s.id, kind: 'addressing', title: s.display_name,
      variable: s.variable, status: 'pending', statusLabel: tr('待确认'), impact: pendingRows || s.mention_rows,
      pendingRows, impactRows: s.mention_rows, mentionRows: s.mention_rows, linesCount: s.lines_count,
      role, speaker: s,
      searchText: normalizedSearch([s.display_name, s.variable, s.cn_name, s.effective_name, ...(s.aliases || []), s.suggest_reason].join(' ')),
    })
  }

  for (const dg of data.shared_dynamic_groups || []) {
    ;(dg.members || []).forEach(member => grouped.add(member.id))
    const pending = dg.status === 'suggested' && dg.pending !== false
    const pendingRows = dg.pending_rows ?? dg.impact_rows
    const statusLabel = dg.status === 'confirmed' ? tr('已指定译名来源')
      : dg.status === 'blocked' ? tr('暂不能统一设置') : pending ? tr('待确认') : tr('无需处理')
    add({
      key: 'shared:' + dg.source_var, kind: 'shared', title: dg.display_name || dg.source_var,
      variable: dg.source_var, status: pending ? 'pending' : dg.status === 'confirmed' ? 'processed' : 'inactive', statusLabel,
      impact: pending ? (pendingRows || dg.impact_rows) : (dg.impact_rows || (dg.members || []).reduce((n, m) => n + m.lines_count, 0)),
      pendingRows, impactRows: dg.impact_rows, mentionRows: dg.impact_rows,
      linesCount: (dg.members || []).reduce((n, m) => n + (m.lines_count || 0), 0), shared: dg,
      searchText: normalizedSearch([dg.display_name, dg.source_var, statusLabel, MODE_LABEL.auto,
        ...(dg.members || []).flatMap(m => [m.display_name, m.variable, m.cn_name])].join(' ')),
    })
  }

  for (const g of data.duplicate_groups || []) {
    ;(g.members || []).forEach(member => grouped.add(member.id))
    const pending = g.status === 'paused' || (g.status === 'suggested' && g.pending !== false)
    const pendingRows = g.pending_rows ?? g.impact_rows
    const statusLabel = g.status === 'grouped' ? tr('已确认同一人') : g.status === 'paused' ? tr('已暂停待复核')
      : g.status === 'distinct' ? tr('已标为不同人') : pending ? tr('待确认') : tr('无需处理')
    add({
      key: 'duplicate:' + g.display_name, kind: 'duplicate', title: g.display_name,
      variable: '', status: pending ? 'pending' : g.status === 'suggested' ? 'inactive' : 'processed', statusLabel,
      impact: pending ? (pendingRows || g.impact_rows) : (g.impact_rows || (g.members || []).reduce((n, m) => n + m.lines_count, 0)),
      pendingRows, impactRows: g.impact_rows, mentionRows: g.impact_rows,
      linesCount: (g.members || []).reduce((n, m) => n + (m.lines_count || 0), 0), duplicate: g,
      searchText: normalizedSearch([g.display_name, statusLabel,
        ...(g.members || []).flatMap(m => [m.display_name, m.variable, m.cn_name, m.effective_name, ...(m.aliases || [])])].join(' ')),
    })
  }

  for (const r of data.roles || []) {
    // 组任务只覆盖尚无单独策略的成员。已设置或暂停的策略仍须能单独查看和定位。
    const configured = hasPolicy(r)
    if (seen.has('addressing:' + r.id) || (grouped.has(r.id) && !configured)) continue
    const addressing = r.speaker_kind == null
      ? r.auto_confirmed || r.policy_mode === 'speaker_only'
      : r.speaker_kind === 'generic' || r.speaker_kind === 'occupation'
    const kind = addressing ? 'addressing' : 'individual'
    const paused = r.policy_paused
    const anonymous = r.is_anonymous && !configured
    const modeLabel = tr(MODE_LABEL[r.policy_mode])
    const statusLabel = paused ? tr('设置暂停') : anonymous ? tr('匿名符号 · 自动排除') : modeLabel
    add({
      key: kind + ':' + r.id, kind, title: r.display_name, variable: r.variable,
      status: paused ? 'pending' : configured ? 'processed' : 'inactive', statusLabel,
      impact: paused ? Math.max(r.mention_rows, r.lines_count, 1) : (r.mention_rows || r.lines_count),
      pendingRows: paused ? Math.max(r.mention_rows, 1) : (r.pending_rows ?? 0), impactRows: r.mention_rows,
      mentionRows: r.mention_rows, linesCount: r.lines_count, role: r,
      searchText: normalizedSearch([r.display_name, r.variable, r.cn_name, r.effective_name, ...(r.aliases || []),
        r.policy_paused_reason, r.suggest_reason, MODE_LABEL[r.policy_mode], modeLabel].join(' ')),
    })
  }
  return result.sort(compareItems)
})

const pendingCount = computed(() => items.value.filter(item => item.status === 'pending').length)
const processedCount = computed(() => items.value.filter(item => item.status === 'processed').length)
const viewCounts = computed(() => ({ pending: pendingCount.value, processed: processedCount.value, all: items.value.length }))
const viewItems = computed(() => items.value.filter(item => viewFilter.value === 'all' || item.status === viewFilter.value))
const visibleItems = computed(() => {
  const keyword = normalizedSearch(search.value.trim())
  if (!keyword) return viewItems.value
  const tokens = keyword.split(/\s+/).filter(Boolean)
  return viewItems.value.filter(item => tokens.every(token => item.searchText.includes(token)))
})
watch(visibleItems, entries => emit('scope', entries.filter(e => e.status === 'pending').map(e => e.key)), { immediate: true })
const pageSize = 30
const page = ref(1)
const pageItems = computed(() => visibleItems.value.slice((page.value - 1) * pageSize, page.value * pageSize))
watch([visibleItems, selectedKey], ([entries, key]) => {
  page.value = 1 + Math.floor(Math.max(0, entries.findIndex(e => e.key === key)) / pageSize)
}, { immediate: true })
function changePage(value: number) {
  const first = visibleItems.value[(value - 1) * pageSize]
  if (first) {
    chooseItem(first.key)
  }
}
const groupedSections = computed(() => GROUPS.map(group => ({
  ...group, count: visibleItems.value.filter(item => displayGroup(item) === group.key).length,
  items: pageItems.value.filter(item => displayGroup(item) === group.key),
})).filter(section => section.items.length > 0))

function syncSelection() {
  const visible = visibleItems.value
  if (selectedKey.value && visible.some(item => item.key === selectedKey.value)) return
  selectedKey.value = visible[0]?.key || null
  invalidatePendingPreview()
}
watch([
  () => visibleItems.value.map(item => item.key).join('\u0001'),
  viewFilter,
  () => normalizedSearch(search.value.trim()),
], syncSelection, { immediate: true })

const selectedItem = computed(() => items.value.find(item => item.key === selectedKey.value) || null)
const canUndo = computed(() => Boolean(currentReport.value.history?.length))
const undoLabel = computed(() => lastAction.value?.kind === 'apply' ? tr('撤销刚应用的变更') : tr('撤销上次策略'))
const busyText = computed(() => {
  if (busyKind.value === 'preview' || busyKind.value === 'bulk-preview' || busyKind.value === 'undo-preview') return tr('正在计算影响范围…')
  if (busyKind.value === 'apply' || busyKind.value === 'undo') return tr('正在保存策略…')
  if (busyKind.value === 'refresh') return tr('正在更新角色列表…')
  return ''
})
const activeNotice = computed(() => {
  if (lastAction.value?.kind === 'apply') return tr('已应用：') + lastAction.value.summary
  if (lastAction.value?.kind === 'undo') return tr('已撤销：') + lastAction.value.summary
  return ''
})

function clearPreview() {
  activePreview.value = null
  previewError.value = ''
}
function invalidatePendingPreview() {
  if (busyKind.value === 'preview' || busyKind.value === 'bulk-preview' || busyKind.value === 'undo-preview') {
    actionToken++
    busyKind.value = ''
  }
  clearPreview()
}
watch([viewFilter, search], () => {
  if (activePreview.value?.mode === 'bulk' || busyKind.value === 'bulk-preview') invalidatePendingPreview()
})
function chooseItem(key: string) {
  if (selectedKey.value === key) return
  selectedKey.value = key
  invalidatePendingPreview()
}
function resetChoices() {
  modeChoice.value = {}
  primaryChoice.value = {}
  actionChoice.value = {}
  invalidatePendingPreview()
}
function adoptReport(next: RoleReport) {
  currentReport.value = next
  resetChoices()
}
watch(() => props.report, next => {
  if (!next || next === currentReport.value) return
  adoptReport(next)
})
watch(() => props.contextKey, () => {
  actionToken++
  busyKind.value = ''
  lastAction.value = null
  resetChoices()
  selectedKey.value = null
  if (!closed) emit('busy', false)
})

function defaultMode(item: PolicyItem | null): PolicyMode {
  const role = item?.role
  if (!role) return 'auto'
  if (role.policy_mode === 'auto' && !role.auto_confirmed) {
    const suggested = item?.speaker?.suggested_mode || role.suggested_mode
    if (suggested && suggested in MODE_LABEL) return suggested as PolicyMode
  }
  return role.policy_mode
}
const selectedMode = computed<PolicyMode>(() => {
  const item = selectedItem.value
  if (!item) return 'auto'
  return modeChoice.value[item.key] ?? defaultMode(item)
})
function setMode(mode: PolicyMode) {
  const item = selectedItem.value
  if (!item || locked.value) return
  modeChoice.value = { ...modeChoice.value, [item.key]: mode }
  invalidatePendingPreview()
}
const selectedPrimaryId = computed(() => {
  const item = selectedItem.value
  if (!item) return null
  if (item.kind === 'shared' && item.shared) {
    return primaryChoice.value[item.key] ?? item.shared.primary_id ?? item.shared.members[0]?.id ?? null
  }
  if (item.kind === 'duplicate' && item.duplicate) {
    return primaryChoice.value[item.key] ?? item.duplicate.primary_id ?? item.duplicate.members[0]?.id ?? null
  }
  return null
})
function setPrimary(id: number) {
  const item = selectedItem.value
  if (!item || locked.value) return
  primaryChoice.value = { ...primaryChoice.value, [item.key]: id }
  invalidatePendingPreview()
}
function defaultDuplicateAction(g: DuplicateGroup): DuplicateAction | '' {
  if (g.status === 'grouped' || g.status === 'paused') return 'ungroup'
  if (g.can_group) return 'group'
  if (g.status !== 'distinct') return 'distinct'
  return ''
}
const selectedDuplicateAction = computed<DuplicateAction | ''>(() => {
  const item = selectedItem.value
  if (!item?.duplicate) return ''
  return actionChoice.value[item.key] ?? defaultDuplicateAction(item.duplicate)
})
function setDuplicateAction(action: DuplicateAction) {
  const item = selectedItem.value
  if (!item?.duplicate || locked.value) return
  if (action === 'group' && !item.duplicate.can_group) return
  if (action === 'distinct' && item.duplicate.status === 'distinct') return
  actionChoice.value = { ...actionChoice.value, [item.key]: action }
  invalidatePendingPreview()
}

const selectedOps = computed<Record<string, unknown>[] | null>(() => {
  const item = selectedItem.value
  if (!item) return null
  if (item.kind === 'addressing' || item.kind === 'individual') {
    const role = item.role
    if (!role) return null
    const mode = selectedMode.value
    if (mode === 'auto' && item.kind === 'addressing' && displayGroup(item) !== 'individual'
      && item.status !== 'inactive' && !role.auto_confirmed) {
      return [{ op: 'set_policy', character_id: role.id, mode, confirm_auto: true }]
    }
    if (mode === role.policy_mode && !role.policy_paused) return null
    return [{ op: 'set_policy', character_id: role.id, mode }]
  }
  if (item.kind === 'shared' && item.shared) {
    const dg = item.shared
    if (dg.status === 'confirmed') {
      return [{ op: 'clear_shared_dynamic_spelling', surface_form: dg.display_name }]
    }
    if (dg.can_confirm_spelling && selectedPrimaryId.value != null) {
      return [{ op: 'set_shared_dynamic_spelling', primary_id: selectedPrimaryId.value, surface_form: dg.display_name }]
    }
    return null
  }
  if (item.kind === 'duplicate' && item.duplicate) {
    const g = item.duplicate
    const action = selectedDuplicateAction.value
    if (action === 'ungroup' && g.primary_id != null) return [{ op: 'ungroup_identity', primary_id: g.primary_id }]
    if (action === 'group' && g.can_group && selectedPrimaryId.value != null) {
      return [{ op: 'set_identity_group', primary_id: selectedPrimaryId.value, member_ids: g.members.map(m => m.id) }]
    }
    if (action === 'distinct' && g.status !== 'distinct') {
      return [{ op: 'mark_distinct', display_name: g.display_name, member_ids: g.members.map(m => m.id) }]
    }
  }
  return null
})
const selectedSignature = computed(() => selectedOps.value ? JSON.stringify(selectedOps.value) : '')
// 只处理筛选结果中服务端明确建议的待办，跨页但不包含暂停策略。
const bulkOps = computed(() => {
  const ids = new Set<number>()
  for (const item of visibleItems.value) {
    if (item.status === 'pending' && item.speaker && item.speaker.suggested_mode !== 'auto'
      && displayGroup(item) !== 'individual') ids.add(item.speaker.id)
  }
  // 已确认同一人的策略会由服务端应用到整组，缺少任一成员时整组退出批量范围。
  for (const group of currentReport.value.duplicate_groups || []) {
    if (group.status !== 'grouped' || group.members.every(member => ids.has(member.id))) continue
    for (const member of group.members) ids.delete(member.id)
  }
  return Array.from(ids, character_id => ({ op: 'set_policy', character_id, mode: 'speaker_only' }))
})
const bulkSignature = computed(() => bulkOps.value.length ? JSON.stringify(bulkOps.value) : '')
const freshApplyPreview = computed<PreviewState | null>(() => {
  const pv = activePreview.value
  const item = selectedItem.value
  if (!pv || pv.mode !== 'apply' || !item || pv.itemKey !== item.key || pv.signature !== selectedSignature.value) return null
  return pv
})
const freshBulkPreview = computed<PreviewState | null>(() => {
  const pv = activePreview.value
  if (!pv || pv.mode !== 'bulk' || !bulkSignature.value || pv.signature !== bulkSignature.value) return null
  return pv
})
const canApplyPreview = computed(() => Boolean(freshApplyPreview.value?.data.can_apply))
const primaryActionLabel = computed(() => selectedItem.value?.status === 'pending' ? tr('应用并下一项') : tr('应用修改'))
const safeExamples = computed<RoleSample[]>(() => {
  const item = selectedItem.value
  if (!item) return []
  const source = item.speaker?.samples?.length ? item.speaker.samples
    : item.role?.samples?.length ? item.role.samples
    : item.shared?.samples?.length ? item.shared.samples
      : item.duplicate?.samples?.length ? item.duplicate.samples
        : (item.role?.spoken_samples || []).map(original => ({ original }))
  const seen = new Set<string>()
  const examples: RoleSample[] = []
  for (const sample of source) {
    const original = String(sample.original || '')
    const key = original.normalize('NFC').replace(/\s+/g, ' ').trim()
    if (!key || seen.has(key)) continue
    seen.add(key)
    examples.push({ ...sample, original })
    if (examples.length >= 6) break
  }
  return examples
})
function exampleSpans(sample: RoleSample): HighlightSpan[] {
  return (sample.highlights || []).map(({start, end}, i) => ({
    start, end, id: String(i), state: selectedItem.value?.status === 'processed' ? 'confirmed' : 'pending',
  }))
}

const roleNameById = computed(() => {
  const names = new Map<number, string>()
  for (const role of currentReport.value.roles || []) names.set(role.id, role.effective_name || role.display_name)
  for (const g of currentReport.value.duplicate_groups || []) {
    for (const member of g.members || []) names.set(member.id, member.effective_name || member.display_name)
  }
  return names
})
function previewNames(template: string) {
  const ids = [...String(template || '').matchAll(/@@RTN(\d+)@@/g)].map(match => Number(match[1]))
  return [...new Set(ids.map(id => roleNameById.value.get(id) || tr('原角色已变更')))].join('、') || tr('无')
}

function isCurrent(token: number, context: string | number) {
  return !closed && token === actionToken && props.contextKey === context
}
function onRequestError(error: unknown, token: number, context: string | number) {
  if (!isCurrent(token, context)) return
  busyKind.value = ''
  previewError.value = tr('操作未完成，请检查项目状态后重试。')
  toastError(message, error)
}

async function loadApplyPreview() {
  if (locked.value) return
  const item = selectedItem.value
  const ops = selectedOps.value
  if (!item || !ops) return
  const token = ++actionToken
  const context = props.contextKey
  const signature = JSON.stringify(ops)
  busyKind.value = 'preview'
  clearPreview()
  try {
    const data = await api.post<PolicyPreview>('/api/current/names/policy/preview', { operations: ops })
    if (!isCurrent(token, context)) return
    activePreview.value = { mode: 'apply', data, itemKey: item.key, ops, signature }
  } catch (error) { onRequestError(error, token, context); return }
  if (isCurrent(token, context)) busyKind.value = ''
}

async function loadUndoPreview(historyId: number | null = null) {
  if (locked.value || !canUndo.value) return
  const token = ++actionToken
  const context = props.contextKey
  busyKind.value = 'undo-preview'
  clearPreview()
  try {
    const data = await api.post<PolicyPreview>('/api/current/names/policy/undo/preview', { history_id: historyId })
    if (!isCurrent(token, context)) return
    activePreview.value = { mode: 'undo', data, historyId: data.history_id ?? historyId }
  } catch (error) { onRequestError(error, token, context); return }
  if (isCurrent(token, context)) busyKind.value = ''
}

async function loadBulkPreview() {
  if (locked.value || !bulkOps.value.length) return
  const token = ++actionToken
  const context = props.contextKey
  const ops = bulkOps.value
  const signature = bulkSignature.value
  busyKind.value = 'bulk-preview'
  clearPreview()
  try {
    const data = await api.post<PolicyPreview>('/api/current/names/policy/preview', { operations: ops })
    if (!isCurrent(token, context)) return
    activePreview.value = { mode: 'bulk', data, ops, signature }
  } catch (error) { onRequestError(error, token, context); return }
  if (isCurrent(token, context)) busyKind.value = ''
}

function chooseAfterApply(currentKey: string, pendingIndex: number, preferredKey: string | null) {
  if (pendingIndex < 0) return
  const pendingKeys = items.value.filter(item => item.status === 'pending').map(item => item.key)
  if (!pendingKeys.length) {
    if (!items.value.some(item => item.key === currentKey)) selectedKey.value = null
    return
  }
  if (preferredKey && pendingKeys.includes(preferredKey)) {
    selectedKey.value = preferredKey
    return
  }
  selectedKey.value = pendingKeys[Math.min(Math.max(pendingIndex, 0), pendingKeys.length - 1)] || pendingKeys[0]
}

async function refreshAfterChange(token: number, context: string | number, after: (fresh: RoleReport) => void) {
  busyKind.value = 'refresh'
  try {
    const fresh = await api.get<RoleReport>('/api/current/names/policy/report')
    if (!isCurrent(token, context)) return
    adoptReport(fresh)
    after(fresh)
    emit('update:report', fresh)
    emit('changed')
  } catch (error) {
    if (!isCurrent(token, context)) return
    toastError(message, error)
    emit('reload')
    emit('changed')
  }
  if (isCurrent(token, context)) busyKind.value = ''
}

async function applyPreview() {
  const pv = freshApplyPreview.value
  if (!pv?.data.can_apply || locked.value) return
  const item = selectedItem.value
  if (!item || !pv.ops) return
  const token = ++actionToken
  const context = props.contextKey
  const currentKey = item.key
  const pendingBefore = items.value.filter(entry => entry.status === 'pending')
  const pendingIndex = pendingBefore.findIndex(entry => entry.key === currentKey)
  const preferredKey = pendingIndex >= 0
    ? (pendingBefore[pendingIndex + 1]?.key || pendingBefore[0]?.key || null) : null
  busyKind.value = 'apply'
  previewError.value = ''
  try {
    const applied = await api.post<{ revision: number; summary?: string }>('/api/current/names/policy/apply', {
      operations: pv.ops, digest: pv.data.digest,
    })
    if (!isCurrent(token, context)) return
    const summary = applied.summary || pv.data.summary || tr('完成')
    lastAction.value = { kind: 'apply', summary }
    activePreview.value = null
    toastOk(message, tr('已应用角色策略：') + summary)
  } catch (error) {
    if (isCurrent(token, context)) activePreview.value = null
    onRequestError(error, token, context)
    return
  }
  await refreshAfterChange(token, context, () => chooseAfterApply(currentKey, pendingIndex, preferredKey))
}

async function applyBulkPreview() {
  const pv = freshBulkPreview.value
  if (!pv?.data.can_apply || !pv.ops?.length || locked.value) return
  const token = ++actionToken
  const context = props.contextKey
  const currentKey = selectedKey.value || ''
  const bulkKeys = new Set(pv.ops.map(op => 'addressing:' + String(op.character_id)))
  const pendingBefore = visibleItems.value.filter(entry => entry.status === 'pending')
  const pendingIndex = pendingBefore.findIndex(entry => entry.key === currentKey)
  const ordered = pendingIndex >= 0
    ? [...pendingBefore.slice(pendingIndex + 1), ...pendingBefore.slice(0, pendingIndex)]
    : pendingBefore
  const preferredKey = ordered.find(entry => !bulkKeys.has(entry.key))?.key || null
  busyKind.value = 'apply'
  previewError.value = ''
  try {
    const applied = await api.post<{ revision: number; summary?: string }>('/api/current/names/policy/apply', {
      operations: pv.ops, digest: pv.data.digest,
    })
    if (!isCurrent(token, context)) return
    const summary = applied.summary || pv.data.summary || tr('完成')
    lastAction.value = { kind: 'apply', summary }
    activePreview.value = null
    toastOk(message, tr('已应用批量角色策略：') + summary)
  } catch (error) {
    if (isCurrent(token, context)) activePreview.value = null
    onRequestError(error, token, context)
    return
  }
  await refreshAfterChange(token, context, () => {
    if (preferredKey && items.value.some(item => item.key === preferredKey && item.status === 'pending')) {
      selectedKey.value = preferredKey
    } else if (pendingIndex >= 0) {
      chooseAfterApply(currentKey, pendingIndex, preferredKey)
    }
  })
}

async function confirmUndo() {
  const pv = activePreview.value
  if (!pv || pv.mode !== 'undo' || !pv.data.can_apply || locked.value) return
  const token = ++actionToken
  const context = props.contextKey
  busyKind.value = 'undo'
  previewError.value = ''
  try {
    await api.post('/api/current/names/policy/undo/apply', { history_id: pv.historyId ?? null, digest: pv.data.digest })
    if (!isCurrent(token, context)) return
    lastAction.value = { kind: 'undo', summary: pv.data.summary || tr('完成') }
    activePreview.value = null
    toastOk(message, tr('已撤销策略变更'))
  } catch (error) {
    if (isCurrent(token, context)) activePreview.value = null
    onRequestError(error, token, context)
    return
  }
  await refreshAfterChange(token, context, () => {
    if (selectedKey.value && !items.value.some(item => item.key === selectedKey.value)) selectedKey.value = null
  })
}

function focusAlert(alert: { kind: string; character_id?: number; primary_id?: number }) {
  let target: PolicyItem | undefined
  if (alert.character_id != null) {
    target = items.value.find(item => item.role?.id === alert.character_id || item.speaker?.id === alert.character_id)
  }
  if (!target && alert.primary_id != null) {
    target = items.value.find(item => item.duplicate?.primary_id === alert.primary_id
      || item.duplicate?.members.some(member => member.id === alert.primary_id)
      || item.shared?.members.some(member => member.id === alert.primary_id))
  }
  if (!target) return
  viewFilter.value = 'all'
  search.value = ''
  selectedKey.value = target.key
  invalidatePendingPreview()
}

onBeforeUnmount(() => {
  closed = true
  actionToken++
  emit('busy', false)
})
</script>

<template>
  <section class="role-policy" :aria-label="tr('角色与称呼工作台')">
    <div class="role-status-bar">
      <div class="role-status-copy" role="status" aria-live="polite">
        <span v-if="busyText"><n-spin size="small" /> {{ busyText }}</span>
        <span v-else-if="activeNotice">{{ activeNotice }}</span>
        <span v-else>{{ tr('按影响从高到低排列。先在右侧选择处理方式并预览，再应用到下一项。') }}</span>
      </div>
      <div class="role-status-actions">
        <NButton v-if="bulkOps.length" size="small" secondary class="bulk-action" :title="tr('包含当前筛选下所有页面。')" :disabled="locked" @click="loadBulkPreview">
          {{ tr('批量预览：正文不关联（') }}{{ bulkOps.length }}）
        </NButton>
        <NButton size="small" secondary class="undo-global" :disabled="!canUndo || locked" @click="loadUndoPreview(null)">
          {{ undoLabel }}
        </NButton>
      </div>
    </div>

    <div v-if="currentReport.paused_alerts?.length" class="alert-strip" :aria-label="tr('暂停与复核提示')">
      <div v-for="(alert, index) in currentReport.paused_alerts" :key="index" class="alert-item">
        <span>{{ alert.message }}</span>
        <NButton size="small" text type="primary" class="link-button" :disabled="locked" @click="focusAlert(alert)">{{ tr('前往处理') }}</NButton>
      </div>
    </div>

    <div class="role-layout review-split">
      <aside class="role-list" :aria-label="tr('角色与称呼列表')">
        <div class="search-box">
          <label class="sr-only" for="role-policy-search">{{ tr('搜索角色、称呼、变量或别名') }}</label>
          <input id="role-policy-search" v-model="search" type="search" :placeholder="tr('搜索角色、称呼、变量或别名')" autocomplete="off" />
        </div>
        <div class="view-tabs" role="group" :aria-label="tr('处理状态')">
          <button type="button" :aria-pressed="viewFilter === 'pending'" @click="viewFilter = 'pending'">
            {{ tr('待处理') }} <span>{{ viewCounts.pending }}</span>
          </button>
          <button type="button" :aria-pressed="viewFilter === 'processed'" @click="viewFilter = 'processed'">
            {{ tr('已处理') }} <span>{{ viewCounts.processed }}</span>
          </button>
          <button type="button" :aria-pressed="viewFilter === 'all'" @click="viewFilter = 'all'">
            {{ tr('全部角色') }} <span>{{ viewCounts.all }}</span>
          </button>
        </div>
        <div class="role-queue" :key="page">
          <div v-if="!groupedSections.length" class="role-empty">
            <strong>{{ tr('这里没有符合条件的项目') }}</strong>
            <span>{{ tr('可以切换处理状态或清空搜索词。') }}</span>
          </div>
          <section v-for="section in groupedSections" :key="section.key" class="role-group" :aria-labelledby="'role-group-' + section.key">
            <div class="role-group__head">
              <h3 :id="'role-group-' + section.key">{{ section.label }} <span>{{ section.count }}</span></h3>
              <p>{{ section.hint }}</p>
            </div>
            <button v-for="item in section.items" :key="item.key" type="button" class="role-entry"
              :class="{ current: item.key === selectedKey }" :aria-current="item.key === selectedKey ? 'true' : undefined"
              @click="chooseItem(item.key)">
              <span class="entry-main">
                <strong>{{ item.title }}</strong>
                <small v-if="item.variable">{{ item.variable }}</small>
                <small v-if="item.kind === 'shared'">{{ tr('共用变量') }}</small>
                <small v-if="item.kind === 'duplicate'">{{ item.duplicate?.members.length || 0 }} {{ tr('个角色') }}</small>
                <small v-if="item.kind === 'addressing' && item.role?.cn_name">{{ tr('译名') }} {{ item.role.cn_name }}</small>
              </span>
              <span class="entry-meta">
                <em :class="'state-' + item.status">{{ item.statusLabel }}</em>
                <small v-if="item.pendingRows">{{ tr('待处理') }} {{ item.pendingRows }} {{ tr('行 ·') }} </small>
                <small>{{ tr('影响') }} {{ item.impactRows }} {{ tr('行 ·') }} {{ item.linesCount }} {{ tr('句台词') }}</small>
              </span>
            </button>
          </section>
        </div>
        <div v-if="visibleItems.length > pageSize" class="review-pages">
          <NPagination size="small" :page="page" :page-size="pageSize" :page-slot="5"
            :item-count="visibleItems.length" :disabled="locked" @update:page="changePage" />
        </div>
      </aside>

      <main class="role-main">
        <div ref="detail" class="role-detail" aria-live="polite">
        <div v-if="!selectedItem" class="role-empty detail-empty">
          <strong>{{ viewFilter === 'pending' ? tr('待处理项已清空') : tr('请选择左侧项目') }}</strong>
          <span v-if="viewFilter === 'pending'">{{ tr('可以查看“已处理”回顾设置，或在“全部角色”中逐项检查。') }}</span>
          <span v-else>{{ tr('选中后会在右侧显示例句、依据和可用处理方式。') }}</span>
        </div>
        <template v-else>
          <header class="detail-head">
            <div>
              <h3>{{ selectedItem.title }}</h3>
              <div class="detail-subtitle">
                <span v-if="selectedItem.role">{{ tr('变量') }} {{ selectedItem.variable || tr('（无）') }}</span>
                <span v-if="selectedItem.role?.cn_name">{{ tr('译名') }} {{ selectedItem.role.cn_name }}</span>
                <span v-if="selectedItem.kind === 'shared'">{{ tr('共用变量') }} {{ selectedItem.variable }}</span>
                <span v-if="selectedItem.kind === 'duplicate'">{{ selectedItem.duplicate?.members.length || 0 }} {{ tr('个同名角色') }}</span>
              </div>
            </div>
            <span class="detail-state" :class="'state-' + selectedItem.status">{{ selectedItem.statusLabel }}</span>
          </header>

          <section class="detail-section" aria-labelledby="role-example-title">
            <div class="section-title">
              <h4 id="role-example-title">{{ tr('正文例句') }}</h4>
              <span>{{ safeExamples.length }} {{ tr('条真实语料') }}</span>
            </div>
            <div v-if="safeExamples.length" class="example-list">
              <article v-for="(sample, index) in safeExamples" :key="sample.key || index" class="example-card review-example">
                <p class="example-source">
                  <NameHighlight :text="sample.original" :spans="exampleSpans(sample)" />
                </p>
                <p v-if="sample.raw" class="example-translation">
                  <span class="example-label">{{ tr('现有译文') }}</span><NameHighlight
                    :text="sample.raw" :spans="buildReverseHighlights(sample.raw, sample.reverse_spans)" />
                </p>
                <footer>
                  <NButton v-if="sample.key" size="small" text type="primary" @click="emit('example', sample.key, sample.highlights?.[0])">{{ tr('审查本句') }}</NButton>
                  <span v-if="sample.speaker">{{ tr('说话人') }} {{ sample.speaker }}</span>
                  <span v-if="sample.file">{{ sample.file }}{{ sample.line ? ':' + sample.line : '' }}</span>
                  <span v-if="!sample.speaker && !sample.file">{{ sample.kind || tr('角色语料') }}</span>
                </footer>
              </article>
            </div>
            <p v-else class="muted-note">{{ tr('这个角色暂时没有可展示的正文命中例句，可参考下方台词与统计。') }}</p>
          </section>

          <section class="detail-section" aria-labelledby="role-evidence-title">
            <div class="section-title">
              <h4 id="role-evidence-title">{{ tr('判断依据') }}</h4>
            </div>

            <template v-if="selectedItem.kind === 'addressing' && selectedItem.role && displayGroup(selectedItem) !== 'individual'
              && !selectedItem.role.policy_paused && selectedItem.status !== 'inactive'">
              <p v-if="selectedItem.speaker?.reverse_rows" class="reason-text">
                {{ tr('仅译文命中') }} · {{ selectedItem.speaker.reverse_rows }} {{ tr('行') }} · {{ tr('需人工判断') }}
              </p>
              <p v-else class="reason-text">{{ selectedItem.speaker?.suggest_reason || selectedItem.role.suggest_reason
                || (selectedItem.status === 'processed' ? tr('已为这个称呼设置正文处理方式。') : tr('待确认')) }}</p>
              <div class="metric-grid">
                <div><strong>{{ selectedItem.pendingRows }}</strong><span>{{ tr('待确认行') }}</span></div>
                <div><strong>{{ selectedItem.mentionRows }}</strong><span>{{ tr('正文出现行') }}</span></div>
                <div><strong>{{ selectedItem.linesCount }}</strong><span>{{ tr('台词句数') }}</span></div>
                <div><strong>{{ selectedItem.role.case_counts.exact + selectedItem.role.case_counts.lower + selectedItem.role.case_counts.upper + selectedItem.role.case_counts.other }}</strong><span>{{ tr('正文命中次数') }}</span></div>
              </div>
              <p class="case-note">{{ tr('写法分布：原样') }} {{ selectedItem.role.case_counts.exact }} {{ tr('· 小写') }} {{ selectedItem.role.case_counts.lower }} {{ tr('· 大写') }} {{ selectedItem.role.case_counts.upper }} {{ tr('· 其他') }} {{ selectedItem.role.case_counts.other }}</p>
            </template>

            <template v-else-if="selectedItem.kind === 'shared' && selectedItem.shared">
              <p class="reason-text">{{ tr('游戏从同一个变量读取这些角色的名字。指定正文中使用谁的译名即可，角色仍保持独立，剧情中隐藏的姓名也会保留。') }}</p>
              <div class="metric-grid">
                <div><strong>{{ selectedItem.pendingRows }}</strong><span>{{ tr('待确认行') }}</span></div>
                <div><strong>{{ selectedItem.impactRows }}</strong><span>{{ tr('正文出现行') }}</span></div>
                <div><strong>{{ selectedItem.shared.members.length }}</strong><span>{{ tr('绑定变量数') }}</span></div>
              </div>
              <ul class="member-list">
                <li v-for="member in selectedItem.shared.members" :key="member.id">
                  <b>#{{ member.id }} {{ member.variable }}</b>
                  <span>{{ tr('台词') }} {{ member.lines_count }} {{ tr('句') }}</span>
                  <small v-if="member.def_file">{{ member.def_file }}{{ member.def_line ? ':' + member.def_line : '' }}</small>
                </li>
              </ul>
              <p v-if="selectedItem.shared.has_hidden_state" class="info-note">{{ tr('剧情揭示姓名前会保留隐藏称呼，例如“???”。') }}</p>
              <p v-if="selectedItem.shared.has_player_input" class="info-note">{{ tr('这个名称还包含玩家输入内容。') }}</p>
              <p v-if="selectedItem.shared.block_reasons.length" class="warning-note">{{ tr('暂不能统一设置：') }}{{ selectedItem.shared.block_reasons.join('；') }}</p>
            </template>

            <template v-else-if="selectedItem.kind === 'duplicate' && selectedItem.duplicate">
              <p class="reason-text">{{ tr('同名角色可能是同一人物的不同造型，也可能是不同人物。共用译名后角色记录仍会保留，不同人物则分别按上下文确认。') }}</p>
              <div class="metric-grid">
                <div><strong>{{ selectedItem.pendingRows }}</strong><span>{{ tr('待确认行') }}</span></div>
                <div><strong>{{ selectedItem.impactRows }}</strong><span>{{ tr('正文出现行') }}</span></div>
                <div><strong>{{ selectedItem.duplicate.members.length }}</strong><span>{{ tr('同名角色') }}</span></div>
              </div>
              <ul class="member-list">
                <li v-for="member in selectedItem.duplicate.members" :key="member.id">
                  <b>#{{ member.id }} {{ member.variable || member.display_name }}</b>
                  <span>→ {{ member.effective_name }} {{ tr('· 台词') }} {{ member.lines_count }} {{ tr('句') }}</span>
                  <small v-if="member.is_dynamic">{{ tr('动态名') }}</small>
                  <small v-if="member.spoken_samples[0]">「{{ member.spoken_samples[0] }}」</small>
                </li>
              </ul>
              <p v-if="selectedItem.duplicate.block_reasons.length" class="warning-note">{{ tr('暂不可建组：') }}{{ selectedItem.duplicate.block_reasons.join('；') }}</p>
            </template>

            <template v-else-if="selectedItem.role">
              <p class="reason-text">{{ selectedItem.role.policy_paused_reason || selectedItem.role.suggest_reason || tr('按项目需要设置这个角色名称在正文中的识别方式。') }}</p>
              <div class="metric-grid">
                <div><strong>{{ selectedItem.role.mention_rows }}</strong><span>{{ tr('正文出现行') }}</span></div>
                <div><strong>{{ selectedItem.linesCount }}</strong><span>{{ tr('台词句数') }}</span></div>
                <div><strong>{{ selectedItem.role.case_counts.exact }}</strong><span>{{ tr('原样写法') }}</span></div>
                <div><strong>{{ selectedItem.role.case_counts.lower }}</strong><span>{{ tr('小写写法') }}</span></div>
              </div>
              <p class="case-note">{{ tr('有效名称：') }}{{ selectedItem.role.effective_name || selectedItem.role.display_name }}
                <span v-if="selectedItem.role.is_dynamic"> {{ tr('· 动态名称') }}{{ selectedItem.role.dynamic_source_var ? '（' + selectedItem.role.dynamic_source_var + '）' : '' }}</span>
                <span v-if="selectedItem.role.aliases.length"> {{ tr('· 别名：') }}{{ selectedItem.role.aliases.join('、') }}</span>
              </p>
              <p v-if="selectedItem.role.is_anonymous" class="info-note">{{ tr('匿名符号标签，系统默认不把它当作正文人名。') }}</p>
              <p v-if="selectedItem.role.identity_paused_reason" class="warning-note">{{ selectedItem.role.identity_paused_reason }}</p>
              <p v-if="selectedItem.role.policy_paused_reason" class="warning-note">{{ selectedItem.role.policy_paused_reason }}</p>
            </template>
          </section>

          <section class="detail-section option-section" aria-labelledby="role-option-title">
            <div class="section-title">
              <h4 id="role-option-title">{{ tr('处理方式') }}</h4>
              <span>{{ tr('选项改变后需重新预览') }}</span>
            </div>

            <div v-if="selectedItem.kind === 'addressing' || selectedItem.kind === 'individual'" :key="selectedItem.key"
              class="option-list" role="radiogroup" :aria-label="tr('正文识别策略')">
              <label v-for="mode in MODES" :key="mode.value" class="option-card" :class="{ selected: selectedMode === mode.value, disabled: locked }">
                <input type="radio" :name="'role-mode-' + selectedItem.key" :value="mode.value"
                  :checked="selectedMode === mode.value" :disabled="locked" @change="setMode(mode.value)" />
                <span>
                  <b>{{ mode.label }}</b>
                  <small>{{ mode.description }}</small>
                </span>
              </label>
            </div>

            <template v-else-if="selectedItem.kind === 'shared' && selectedItem.shared">
              <template v-if="selectedItem.shared.status === 'confirmed'">
                <p class="reason-text">{{ tr('当前正文中的「') }}{{ selectedItem.shared.display_name }}{{ tr('」使用角色 #') }}{{ selectedItem.shared.primary_id }} {{ tr('的译名。取消后，这个名字会重新进入待确认。') }}</p>
              </template>
              <template v-else-if="selectedItem.shared.can_confirm_spelling">
                <label class="select-field" :for="'shared-primary-' + selectedItem.key">
                  <span>{{ tr('正文中这个名字使用谁的译名') }}</span>
                  <select :id="'shared-primary-' + selectedItem.key" :value="selectedPrimaryId ?? undefined" :disabled="locked"
                    @change="setPrimary(Number(($event.target as HTMLSelectElement).value))">
                    <option v-for="member in selectedItem.shared.members" :key="member.id" :value="member.id">
                      {{ member.variable }} (#{{ member.id }}{{ tr(') · 台词') }} {{ member.lines_count }} {{ tr('句') }}
                    </option>
                  </select>
                </label>
                <p class="info-note">{{ tr('只决定正文显示哪份译名，不会合并角色记录。') }}</p>
              </template>
              <p v-else class="warning-note">{{ tr('当前条件不足以统一指定译名，请先处理上方阻塞原因。') }}</p>
            </template>

            <template v-else-if="selectedItem.kind === 'duplicate' && selectedItem.duplicate">
              <label v-if="selectedItem.duplicate.can_group && !['grouped', 'paused'].includes(selectedItem.duplicate.status)"
                class="select-field" :for="'duplicate-primary-' + selectedItem.key">
                <span>{{ tr('共用译名时以谁为主角色') }}</span>
                <select :id="'duplicate-primary-' + selectedItem.key" :value="selectedPrimaryId ?? undefined" :disabled="locked"
                  @change="setPrimary(Number(($event.target as HTMLSelectElement).value))">
                  <option v-for="member in selectedItem.duplicate.members" :key="member.id" :value="member.id">
                    {{ member.variable || member.display_name }} (#{{ member.id }}) · {{ member.effective_name }}
                  </option>
                </select>
              </label>
              <div class="option-list" role="radiogroup" :aria-label="tr('同名角色处理方式')">
                <label v-if="selectedItem.duplicate.can_group" class="option-card"
                  :class="{ selected: selectedDuplicateAction === 'group', disabled: locked || ['grouped', 'paused'].includes(selectedItem.duplicate.status) }">
                  <input type="radio" :name="'duplicate-action-' + selectedItem.key" value="group"
                    :checked="selectedDuplicateAction === 'group'" :disabled="locked || ['grouped', 'paused'].includes(selectedItem.duplicate.status)"
                    @change="setDuplicateAction('group')" />
                  <span><b>{{ tr('同一人，共用译名') }}</b><small>{{ tr('这些造型视为同一人物，正文统一使用主角色译名。') }}</small></span>
                </label>
                <label v-if="selectedItem.duplicate.status !== 'distinct'" class="option-card"
                  :class="{ selected: selectedDuplicateAction === 'distinct', disabled: locked || ['grouped', 'paused'].includes(selectedItem.duplicate.status) }">
                  <input type="radio" :name="'duplicate-action-' + selectedItem.key" value="distinct"
                    :checked="selectedDuplicateAction === 'distinct'" :disabled="locked || ['grouped', 'paused'].includes(selectedItem.duplicate.status)"
                    @change="setDuplicateAction('distinct')" />
                  <span><b>{{ tr('不同人，分别确认') }}</b><small>{{ tr('保留各自译名，正文中同名处按上下文或逐句核对。') }}</small></span>
                </label>
                <label v-if="['grouped', 'paused'].includes(selectedItem.duplicate.status)" class="option-card"
                  :class="{ selected: selectedDuplicateAction === 'ungroup', disabled: locked }">
                  <input type="radio" :name="'duplicate-action-' + selectedItem.key" value="ungroup"
                    :checked="selectedDuplicateAction === 'ungroup'" :disabled="locked" @change="setDuplicateAction('ungroup')" />
                  <span><b>{{ tr('解除同名组') }}</b><small>{{ tr('取消当前共用关系，让每个角色重新独立决定正文关联。') }}</small></span>
                </label>
              </div>
              <p v-if="selectedItem.duplicate.status === 'distinct'" class="info-note">{{ tr('当前已标为不同人。若确认是同一人物，仍可改回共用译名。') }}</p>
            </template>
          </section>

        </template>
          <section v-if="selectedItem || activePreview || previewError" ref="previewPanel" class="action-section">
            <p v-if="!selectedOps && selectedItem?.status === 'processed'" class="muted-note">{{ tr('当前选项已是生效设置。调整选项后可预览新的影响。') }}</p>
            <p v-else-if="selectedItem && !selectedOps" class="muted-note">{{ tr('请选择一个可执行的处理方式。') }}</p>
            <p v-if="previewError" class="error-note" role="alert">{{ previewError }}</p>

            <div v-if="activePreview" class="preview-panel" :class="'preview-' + activePreview.mode" role="region" aria-live="polite" aria-labelledby="role-preview-title">
              <div class="preview-head">
                <h4 id="role-preview-title">{{ activePreview.mode === 'undo' ? tr('撤销预览') : activePreview.mode === 'bulk' ? tr('批量预览') : tr('变更预览') }}</h4>
                <NButton size="small" text type="primary" class="link-button" :disabled="busy" @click="clearPreview">{{ tr('收起') }}</NButton>
              </div>
              <p class="preview-summary"><b>{{ activePreview.data.summary }}</b></p>
              <p v-for="conflict in activePreview.data.conflicts" :key="conflict" class="error-note" role="alert">{{ conflict }}</p>
              <p class="impact-line">
                {{ tr('影响') }} {{ activePreview.data.impact.affected_rows }} {{ tr('行 · 其中') }} {{ activePreview.data.impact.source_refreshed }} {{ tr('条将更新自动关联。已确认的关联和已有译文保持不变。') }}
              </p>
              <p v-if="activePreview.data.impact.historical_bound_count" class="warning-note">
                {{ tr('有') }} {{ activePreview.data.impact.historical_bound_count }} {{ tr('条已有译文仍与这些角色关联，请核对是否需要手动解除。') }}
              </p>
              <ul v-if="activePreview.data.impact.historical_bound_warnings?.length" class="warning-list">
                <li v-for="warning in activePreview.data.impact.historical_bound_warnings.slice(0, 3)" :key="warning.key">{{ warning.note }}</li>
              </ul>
              <div v-if="activePreview.data.impact.samples.length" class="preview-samples">
                <span class="samples-caption">{{ tr('变更前后示例（最多 10 条）') }}</span>
                <div v-for="sample in activePreview.data.impact.samples" :key="sample.key" class="preview-sample">
                  <p>{{ sample.original }}</p>
                  <small>{{ tr('关联角色：') }}{{ previewNames(sample.before_source) }} → {{ previewNames(sample.after_source) }} {{ tr('· 待确认：') }}{{ sample.before_unresolved }} {{ tr('处 →') }} {{ sample.after_unresolved }} {{ tr('处') }}</small>
                </div>
              </div>
              <div class="preview-footer">
                <span v-if="!activePreview.data.can_apply" class="error-note">{{ tr('存在冲突，当前不可应用。') }}</span>
                <NButton v-if="activePreview.mode === 'bulk'" size="small" type="primary" class="primary" :disabled="!freshBulkPreview?.data.can_apply || locked" @click="applyBulkPreview">
                  {{ tr('确认批量应用') }}
                </NButton>
                <NButton v-else-if="activePreview.mode === 'undo'" size="small" type="error" class="danger" :disabled="!activePreview.data.can_apply || locked" @click="confirmUndo">
                  {{ tr('确认撤销') }}
                </NButton>
                <span v-else-if="freshApplyPreview" class="ready-note">{{ tr('预览已是最新，可') }}{{ primaryActionLabel }}。</span>
                <span v-else class="muted-note">{{ tr('选项已变化，请重新预览。') }}</span>
              </div>
            </div>
          </section>
        </div>
        <footer v-if="selectedItem" class="review-actions">
          <NButton :disabled="!selectedOps || locked" @click="loadApplyPreview">{{ tr('预览影响') }}</NButton>
          <NButton type="primary" :disabled="!canApplyPreview || locked" @click="applyPreview">{{ primaryActionLabel }}</NButton>
        </footer>
      </main>
    </div>
  </section>
</template>

<style scoped>
.role-policy { --rp-border: var(--rt-border); --rp-muted: var(--rt-text3); min-height: 0; height: 100%; flex: 1; display: flex; flex-direction: column; color: var(--rt-text1); overflow: hidden; }
.role-status-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 14px; border-bottom: 1px solid var(--rp-border); background: var(--rt-surface1); font-size: 13px; }
.role-status-copy { min-width: 0; color: var(--rt-text2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.role-status-actions { display: flex; align-items: center; gap: 7px; flex: none; }
.alert-strip { display: grid; gap: 4px; padding: 7px 14px; border-bottom: 1px solid var(--rp-border); background: var(--rt-warningBg, color-mix(in srgb, var(--rt-warning, #e6a23c) 10%, transparent)); font-size: 12px; max-height: 94px; overflow: auto; }
.alert-item { display: flex; align-items: center; justify-content: space-between; gap: 12px; color: var(--rt-text2); }

.role-list { min-width: 0; min-height: 0; display: flex; flex-direction: column; background: var(--rt-surface1); border-right: 1px solid var(--rp-border); }
.search-box { padding: 10px 12px 8px; }
.search-box input { box-sizing: border-box; width: 100%; border: 1px solid var(--rp-border); border-radius: 7px; padding: 7px 10px; color: inherit; background: var(--rt-surface0, var(--rt-surface1)); font: inherit; font-size: 13px; outline: none; }
.search-box input:focus-visible { border-color: var(--rt-primary); box-shadow: 0 0 0 2px color-mix(in srgb, var(--rt-primary) 20%, transparent); }
.view-tabs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; padding: 0 12px 9px; }
.view-tabs button { border: 1px solid var(--rp-border); border-radius: 7px; padding: 6px 4px; color: var(--rt-text2); background: transparent; font: inherit; font-size: 12px; cursor: pointer; white-space: nowrap; }
.view-tabs button span { display: inline-block; min-width: 18px; padding: 0 4px; margin-left: 2px; border-radius: 9px; background: var(--rt-surface3); font-size: 11px; }
.view-tabs button[aria-pressed=true] { color: var(--rt-primary); border-color: color-mix(in srgb, var(--rt-primary) 55%, var(--rp-border)); background: color-mix(in srgb, var(--rt-primary) 9%, transparent); font-weight: 650; }
.role-queue { flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain; border-top: 1px solid var(--rp-border); }
.role-group__head { position: sticky; top: 0; z-index: 1; padding: 8px 12px 6px; background: color-mix(in srgb, var(--rt-surface1) 94%, var(--rt-primary)); border-bottom: 1px solid var(--rp-border); }
.role-group__head h3 { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 0; font-size: 12px; color: var(--rt-text2); letter-spacing: .02em; }
.role-group__head h3 span { padding: 1px 7px; border-radius: 10px; background: var(--rt-surface3); color: var(--rt-text2); font-size: 11px; font-weight: 500; }
.role-group__head p { margin: 3px 0 0; font-size: 11px; color: var(--rp-muted); line-height: 1.4; }
.role-entry { box-sizing: border-box; display: flex; flex-direction: column; align-items: stretch; gap: 6px; width: 100%; padding: 10px 12px 10px 14px; border: 0; border-bottom: 1px solid var(--rp-border); border-left: 3px solid transparent; background: transparent; color: inherit; text-align: left; cursor: pointer; font: inherit; }
.role-entry:hover { background: var(--rt-surface3); }
.role-entry:focus-visible { outline: 2px solid var(--rt-primary); outline-offset: -2px; }
.role-entry.current, .role-entry.current:hover { background: var(--rt-surfaceActive); border-left-color: var(--rt-primary); }
.entry-main { display: flex; align-items: baseline; flex-wrap: wrap; gap: 5px 7px; min-width: 0; }
.entry-main strong { font-size: 14px; font-weight: 600; overflow-wrap: anywhere; }
.entry-main small { font-size: 11px; color: var(--rp-muted); }
.entry-main small:first-of-type { color: var(--rt-text2); }
.entry-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 5px; font-size: 11px; color: var(--rp-muted); }
.entry-meta em, .detail-state { font-style: normal; border-radius: 9px; padding: 1px 7px; background: var(--rt-surface3); color: var(--rt-text2); }
.entry-meta .state-pending, .detail-state.state-pending { color: var(--rt-warning, #e6a23c); background: var(--rt-warningBg, color-mix(in srgb, var(--rt-warning, #e6a23c) 12%, transparent)); }
.entry-meta .state-processed, .detail-state.state-processed { color: var(--rt-primary); background: color-mix(in srgb, var(--rt-primary) 10%, transparent); }
.role-main { display:flex; flex-direction:column; min-width:0; min-height:0; }
.role-detail { flex:1; min-width: 0; min-height: 0; overflow: auto; overscroll-behavior: contain; padding: 18px 22px 24px; overflow-wrap: anywhere; }
.role-empty { display: grid; justify-items: center; gap: 7px; padding: 36px 20px; color: var(--rt-text2); text-align: center; font-size: 13px; }
.role-empty span { color: var(--rp-muted); font-size: 12px; }
.detail-empty { height: 100%; align-content: center; }
.detail-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.detail-head h3 { margin: 0; font-size: 21px; line-height: 1.3; }
.detail-subtitle { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 4px; color: var(--rp-muted); font-size: 12px; }
.detail-state { flex: none; font-size: 12px; padding: 3px 9px; }
.detail-section { padding: 14px 0; border-top: 1px solid var(--rp-border); }
.section-title { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin-bottom: 9px; }
.section-title h4 { margin: 0; font-size: 14px; }
.section-title > span { color: var(--rp-muted); font-size: 11px; }
.example-list { display: grid; gap: 8px; }

.example-source { margin: 0; font-size: 15px; line-height: 1.75; white-space: pre-wrap; }
.example-translation { margin: 6px 0 0; color: var(--rt-text2); font-size: 13px; line-height: 1.6; white-space: pre-wrap; }
.example-translation .example-label { display: inline-block; margin-right: 7px; padding: 0 5px; border-radius: 4px; background: var(--rt-surface3); color: var(--rp-muted); font-size: 10px; vertical-align: 1px; }
.example-card footer { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 7px; color: var(--rp-muted); font-size: 11px; }
.reason-text { margin: 0 0 10px; color: var(--rt-text2); font-size: 13px; line-height: 1.7; }
.metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(86px, 1fr)); gap: 6px; margin: 8px 0; }
.metric-grid > div { display: grid; gap: 1px; padding: 8px 9px; border-radius: 7px; background: var(--rt-surface1); border: 1px solid var(--rp-border); }
.metric-grid strong { font-size: 17px; font-weight: 650; }
.metric-grid span { color: var(--rp-muted); font-size: 11px; }
.case-note, .info-note, .muted-note, .warning-note, .error-note, .ready-note { margin: 7px 0 0; font-size: 12px; line-height: 1.6; color: var(--rt-text2); }
.info-note { color: var(--rt-text2); }
.muted-note { color: var(--rp-muted); }
.warning-note { color: var(--rt-warning, #e6a23c); }
.error-note { color: var(--rt-error, #d03050); }
.ready-note { color: var(--rt-success, #18a058); }
.member-list { list-style: none; display: grid; gap: 5px; margin: 8px 0 0; padding: 0; }
.member-list li { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 8px; padding: 6px 9px; border-radius: 6px; background: var(--rt-surface1); font-size: 12px; }
.member-list span, .member-list small { color: var(--rp-muted); font-size: 11px; }
.option-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px; }
.option-card { box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; padding: 9px 10px; border: 1px solid var(--rp-border); border-radius: 8px; background: var(--rt-surface1); cursor: pointer; }
.option-card:hover { border-color: color-mix(in srgb, var(--rt-primary) 45%, var(--rp-border)); }
.option-card.selected { border-color: var(--rt-primary); background: color-mix(in srgb, var(--rt-primary) 8%, var(--rt-surface1)); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--rt-primary) 25%, transparent); }
.option-card.disabled { cursor: not-allowed; opacity: .65; }
.option-card input { margin: 3px 0 0; accent-color: var(--rt-primary); flex: none; }
.option-card span { display: grid; gap: 3px; min-width: 0; }
.option-card b { font-size: 13px; font-weight: 600; }
.option-card small { color: var(--rp-muted); font-size: 11px; line-height: 1.5; }
.select-field { display: grid; gap: 5px; margin-bottom: 9px; color: var(--rt-text2); font-size: 12px; }
.select-field select { max-width: 100%; padding: 7px 9px; border: 1px solid var(--rp-border); border-radius: 7px; background: var(--rt-surface0, var(--rt-surface1)); color: var(--rt-text1); font: inherit; }
.action-section { padding-top: 13px; border-top: 1px solid var(--rp-border); }
.preview-panel { margin-top: 11px; padding: 11px 12px; border: 1px solid color-mix(in srgb, var(--rt-primary) 38%, var(--rp-border)); border-radius: 9px; background: var(--rt-surface1); }
.preview-panel.preview-undo { border-color: color-mix(in srgb, var(--rt-warning, #e6a23c) 42%, var(--rp-border)); }
.preview-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.preview-head h4 { margin: 0; font-size: 13px; }
.preview-summary { margin: 7px 0 4px; font-size: 13px; line-height: 1.6; }
.impact-line { margin: 6px 0 0; color: var(--rt-text2); font-size: 12px; line-height: 1.65; }
.warning-list { margin: 5px 0 0; padding-left: 18px; color: var(--rt-warning, #e6a23c); font-size: 11px; line-height: 1.6; }
.preview-samples { max-height: 185px; overflow: auto; margin-top: 9px; padding-top: 8px; border-top: 1px solid var(--rp-border); }
.samples-caption { display: block; margin-bottom: 5px; color: var(--rp-muted); font-size: 11px; }
.preview-sample { padding: 6px 8px; margin-bottom: 5px; border-radius: 6px; background: var(--rt-surface0, var(--rt-surface3)); font-size: 12px; line-height: 1.55; }
.preview-sample p { margin: 0 0 3px; }
.preview-sample small { color: var(--rp-muted); font-size: 11px; }
.preview-footer { display: flex; align-items: center; justify-content: flex-end; flex-wrap: wrap; gap: 7px 10px; margin-top: 10px; padding-top: 9px; border-top: 1px solid var(--rp-border); }
.preview-footer > span { margin-right: auto; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
@media (max-width: 900px) {

  .role-detail { padding: 14px 15px 20px; }
  .option-list { grid-template-columns: 1fr; }
}
@media (max-width: 620px) {
  .role-status-bar { align-items: flex-start; flex-direction: column; gap: 5px; }
  .role-status-copy { white-space: normal; }
  .role-layout { display: flex; flex-direction: column; overflow: auto; }
  .role-list { flex: none; max-height: 42%; border-right: 0; border-bottom: 1px solid var(--rp-border); }
  .role-detail { flex: 1; overflow: visible; }
}
</style>
