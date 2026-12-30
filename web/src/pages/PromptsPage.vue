<script setup lang="ts">
import { languageLabel, tr, uiLocale } from '../i18n'
/** 提示词工作台：搜索筛选 / 版本与影响范围 / 只读规则 / 协议高级编辑与校验 /
 *  变量高亮 / 差异对照 / 离线请求预览 / 历史恢复 / 单模板 JSON 导入导出 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert, NButton, NDivider, NDropdown, NEmpty, NInput, NModal,
  NSelect, NSpace, NTabPane, NTabs, NTag, NText, NTooltip, useMessage,
} from 'naive-ui'
import { ContractOutline, ExpandOutline, RefreshOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import ListSearch from '../components/ListSearch.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PersistentConfirm from '../components/PersistentConfirm.vue'
import PromptDiffPanel from '../components/prompt/PromptDiffPanel.vue'
import PromptHighlight from '../components/prompt/PromptHighlight.vue'
import PromptHistoryPanel from '../components/prompt/PromptHistoryPanel.vue'
import PromptPreviewPanel from '../components/prompt/PromptPreviewPanel.vue'
import {
  getPromptKind,
  getPromptRequired,
  getPromptVersion,
  getScopeBaseline,
  getScopeExpected,
  matchesPromptFilter,
  promptKindMeta,
  promptSourceMeta,
  validatePromptDraft,
  type PromptHistoryItem,
  type PromptItem,
  type PromptPreviewResult,
  type PromptScope,
  type PromptWarning,
} from '../components/prompt/promptUtils'
import { usePageScroll } from '../composables/usePageScroll'
import { usePromptTransfer } from '../composables/usePromptTransfer'
import { projectId } from '../workspace'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { useSessionStore } from '../stores/session'

const message = useMessage()
const session = useSessionStore()

const prompts = ref<PromptItem[]>([])
const categories = ref<string[]>([])
const hasProject = ref(false)
const loading = ref(false)
const loadedOnce = ref(false)

const previewLocale = ref<string | null>(null)
type Draft = { text: string; baseline: string }
type Saved = { id: string; locale: typeof uiLocale.value; entries: [string, Draft][] }
const restored = readDraft<Saved>('prompts')
const templateLocale = ref(restored?.locale ?? uiLocale.value)
const languageOptions = computed(() => prompts.value.filter(p => p.id.startsWith('target.'))
  .map(p => {
    const value = p.id.slice(7)
    // 目录中的语言规则名由中文名与自称组成。选择器按当前界面语言显示，避免重复。
    const [, native] = p.name.split(' · ')
    if (!native) return { value, label: p.name }
    return { value, label: value === uiLocale.value ? native : languageLabel(value, native) }
  }))
function languageName(code: string) {
  return languageOptions.value.find(o => o.value === code)?.label ?? code
}
const copyOptions = computed(() => languageOptions.value
  .filter(o => o.value !== templateLocale.value)
  .map(o => ({ key: o.value, label: `${tr('从')}${o.label}${tr('复制')}` })))
const selectedId = ref(restored?.id ?? '')
const scope = ref<PromptScope>(projectId ? 'project' : 'global')
const editText = ref('')
const saving = ref(false)
const resettingAll = ref(false)
const warnings = ref<PromptWarning[]>([])

// 筛选状态
const searchQuery = ref('')
const categoryFilter = ref('__all__')
const kindFilter = ref('__all__')

// 协议高级编辑解锁状态
const protocolUnlocked = ref(false)

// 辅助面板 Tab
const activeTab = ref<'highlight' | 'insert' | 'details' | 'diff' | 'preview' | 'history'>('highlight')
const expanded = ref(false)
const expandLabel = computed(() => expanded.value ? tr('还原编辑区') : tr('扩大编辑区'))
const noticeProps = {
  showIcon: false,
  themeOverrides: { padding: 'var(--rt-space-1) var(--rt-space-2)' },
}

// 离线预览状态
const previewResult = ref<PromptPreviewResult | null>(null)
const previewLoading = ref(false)
const previewError = ref('')

// 历史记录状态
const historyItems = ref<PromptHistoryItem[]>([])
const historyLoading = ref(false)
const historyError = ref('')

// 未保存修改确认弹窗
const unsavedModalShow = ref(false)
const unsavedReason = ref('')
const pendingLocale = ref('')
let pendingAction: (() => void) | null = null

// 项目切换监测
const loadedProject = ref(session.currentProject)
const projectStale = ref(false)
const revision = ref<string>()
const copying = ref(false)
const writing = computed(() => saving.value || resettingAll.value || copying.value)
const blocked = computed(() => projectStale.value || loading.value || writing.value)

// 请求序号与 AbortController（防迟到响应覆盖当前界面）
let loadSeq = 0
let loadAbort: AbortController | null = null
let previewSeq = 0
let historySeq = 0
let historyAbort: AbortController | null = null

function isAbortError(e: unknown): boolean {
  return (e instanceof DOMException && e.name === 'AbortError')
    || (typeof e === 'object' && e !== null && (e as { name?: string }).name === 'AbortError')
}

const selected = computed(() =>
  prompts.value.find(p => p.id === selectedId.value) || null)
const sharedRule = computed(() => selected.value?.id.startsWith('target.'))
const transfer = usePromptTransfer(selected, templateLocale, applyImportedDraft)
const { show: importModalShow, fileInput, raw: importJson, error: importError } = transfer

const selectedKind = computed(() =>
  selected.value ? getPromptKind(selected.value) : 'business')

const isProtected = computed(() => selectedKind.value === 'protected')
const isProtocol = computed(() => selectedKind.value === 'protocol')
const isEditorReadonly = computed(() =>
  blocked.value || isProtected.value || (isProtocol.value && !protocolUnlocked.value))

const baselineText = computed(() =>
  selected.value ? getScopeBaseline(selected.value, scope.value) : '')

const isDirty = computed(() =>
  Boolean(selected.value && !isProtected.value && editText.value !== baselineText.value))

const liveIssues = computed(() => {
  if (!selected.value || isProtected.value) return []
  return validatePromptDraft(selected.value, editText.value)
})

const categoryOptions = computed(() => [
  { get label() { return tr('全部分类') }, value: '__all__' },
  ...categories.value.map(c => ({ label: tr(c), value: c })),
])

const kindOptions = [
  { get label() { return tr('全部类型') }, value: '__all__' },
  { get label() { return tr('业务模板') }, value: 'business' },
  { get label() { return tr('协议模板') }, value: 'protocol' },
  { get label() { return tr('只读规则') }, value: 'protected' },
]

// 左栏按分类分组（保留后端分类顺序，过滤后隐藏空组）
const grouped = computed(() =>
  categories.value.map(c => ({
    category: c,
    items: prompts.value.filter(
      p => p.category === c && matchesPromptFilter(p, searchQuery.value, categoryFilter.value, kindFilter.value),
    ),
  })).filter(g => g.items.length))

const filteredCount = computed(() =>
  grouped.value.reduce((acc, g) => acc + g.items.length, 0))

const scopeOptions = computed(() => [
  { get label() { return tr('全局（所有项目）') }, value: 'global' },
  {
    label: `${tr('本项目')}${session.currentProject ? `（${session.currentProject}）` : ''}`,
    value: 'project',
    disabled: !hasProject.value,
  },
])

function clearAuxState() {
  previewSeq++
  previewLoading.value = false
  previewResult.value = null
  previewError.value = ''

  historyAbort?.abort()
  historyAbort = null
  historySeq++
  historyLoading.value = false
  historyItems.value = []
  historyError.value = ''
}

// 全局与项目模板各自使用所在文档的草稿作用域。
const drafts = new Map<string, Draft>(restored?.entries)
watch([editText, selectedId, templateLocale, loading, isDirty], () => {
  if (loading.value || !loadedOnce.value || projectStale.value) return
  const copy = new Map(drafts)
  if (isDirty.value) copy.set(draftKey(), { text: editText.value, baseline: baselineText.value })
  writeDraft('prompts', { id: selectedId.value, locale: templateLocale.value, entries: [...copy] }, !!copy.size)
})
function draftKey() {
  return JSON.stringify([loadedProject.value, sharedRule.value ? '*' : templateLocale.value,
    selectedId.value, scope.value])
}

function resumeDraft() {
  const key = draftKey()
  const draft = drafts.get(key)
  if (!draft) return
  drafts.delete(key)
  if (isProtocol.value) protocolUnlocked.value = true
  editText.value = draft.text
  if (baselineText.value !== draft.baseline) {
    message.warning(tr('保存版本已变化，已保留原草稿，请先对照差异再保存。'))
  }
}

function applySelection(p: PromptItem) {
  selectedId.value = p.id
  protocolUnlocked.value = false
  refreshEdit()
}

function refreshEdit(preserveWarnings = false) {
  const p = selected.value
  if (!p) return
  editText.value = getScopeBaseline(p, scope.value)
  if (!preserveWarnings) warnings.value = []
  resumeDraft()
  clearAuxState()
  if (activeTab.value === 'history') void loadHistory()
}

function guardDirty(reason: string, action: () => void) {
  if (!isDirty.value) {
    action()
    return
  }
  unsavedReason.value = tr(reason)
  pendingAction = action
  unsavedModalShow.value = true
}

function confirmDiscard() {
  pendingLocale.value = ''
  unsavedModalShow.value = false
  const action = pendingAction
  pendingAction = null
  action?.()
}

function cancelDiscard() {
  pendingLocale.value = ''
  unsavedModalShow.value = false
  pendingAction = null
}

function selectPrompt(p: PromptItem) {
  if (blocked.value || p.id === selectedId.value) return
  guardDirty(`${tr('切换到「')}${p.name}」`, () => applySelection(p))
}

function onScopeChange(nextScope: PromptScope) {
  if (blocked.value || nextScope === scope.value) return
  guardDirty(`${tr('切换到')}${nextScope === 'project' ? tr('本项目') : tr('全局')}${tr('作用域')}`, () => {
    scope.value = nextScope
    refreshEdit()
  })
}

function changeLocale(locale: string) {
  if (blocked.value || locale === templateLocale.value) return
  if (isDirty.value) pendingLocale.value = locale
  guardDirty(`${tr('切换到')}${languageName(locale)}${tr('模板')}`, () => { void load({ locale }) })
}

function keepAndSwitch() {
  const locale = pendingLocale.value
  cancelDiscard()
  void load({ locale, keepDraft: true })
}

interface Catalog {
  prompts: PromptItem[]
  categories: string[]
  has_project: boolean
  project?: string
  revision?: string
  template_locale?: string
}

async function fetchCatalog(locale: string, signal?: AbortSignal) {
  const query = locale === uiLocale.value ? '' : '?template_locale=' + encodeURIComponent(locale)
  const data = await api.get<Catalog>('/api/prompts' + query, signal)
  if (data.template_locale && data.template_locale !== locale) throw new Error(tr('软件语言已变化，请重新加载'))
  return data
}

async function load(opts?: { preserveWarnings?: boolean; locale?: string; keepDraft?: boolean }) {
  const locale = opts?.locale ?? templateLocale.value
  loadAbort?.abort()
  const controller = new AbortController()
  loadAbort = controller
  const seq = ++loadSeq
  loading.value = true
  try {
    const data = await fetchCatalog(locale, controller.signal)
    if (seq !== loadSeq) return

    if (opts?.keepDraft) {
      drafts.set(draftKey(), { text: editText.value, baseline: baselineText.value })
    }
    if (templateLocale.value !== locale) {
      protocolUnlocked.value = false
      templateLocale.value = locale
      if (!data.categories.includes(categoryFilter.value)) categoryFilter.value = '__all__'
    }
    prompts.value = data.prompts
    categories.value = data.categories
    hasProject.value = data.has_project
    loadedOnce.value = true
    loadedProject.value = data.project ?? session.currentProject
    revision.value = data.revision
    projectStale.value = loadedProject.value !== session.currentProject

    if (!hasProject.value && scope.value === 'project') scope.value = 'global'
    if (!selectedId.value && data.prompts.length) {
      const params = new URLSearchParams(window.location.hash.split('?')[1] || window.location.search)
      const requested = data.prompts.find(p => p.id === params.get('template'))
      if (requested && hasProject.value && params.get('scope') === 'project') scope.value = 'project'
      applySelection(requested ?? data.prompts[0])
    } else if (selectedId.value && !data.prompts.some(p => p.id === selectedId.value)) {
      if (data.prompts.length) applySelection(data.prompts[0])
      else {
        selectedId.value = ''
        editText.value = ''
        clearAuxState()
      }
    } else if (selectedId.value) {
      refreshEdit(opts?.preserveWarnings ?? false)
    }
  } catch (e) {
    if (seq !== loadSeq || isAbortError(e)) return
    toastError(message, e)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function requestRefresh() {
  guardDirty('刷新列表', () => { void load() })
}

async function save() {
  const p = selected.value
  if (!p) return
  if (blocked.value || (isProtocol.value && (!protocolUnlocked.value || liveIssues.value.length))) return
  if (isProtected.value) {
    toastError(message, new Error(tr('只读规则不可保存修改')))
    return
  }
  if (!editText.value.trim()) {
    toastError(message, new Error(tr('提示词不能为空；要恢复默认请点「恢复默认」')))
    return
  }
  saving.value = true
  const seq = loadSeq
  try {
    const body = {
      ...writeGuard(),
      scope: scope.value,
      text: editText.value,
      expected: getScopeExpected(p, scope.value),
      ...(scope.value === 'project' && loadedProject.value ? { project: loadedProject.value } : {}),
    }
    const data = await api.put<{ ok: boolean; warnings?: PromptWarning[] }>(
      `/api/prompts/${encodeURIComponent(p.id)}`,
      body,
    )
    if (seq !== loadSeq || projectStale.value || selectedId.value !== p.id) return
    const nextWarnings = data.warnings || []
    warnings.value = nextWarnings
    toastOk(message, nextWarnings.length
      ? `${tr('已保存（')}${nextWarnings.length}${tr(' 条警告）')}` : tr('已保存'))
    await load({ preserveWarnings: true })
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

function writeGuard() {
  return { ...(window.rtWorkspace ? { scope: scope.value } : {}), template_locale: templateLocale.value, ...(revision.value ? { revision: revision.value } : {}) }
}

async function resetOne() {
  if (blocked.value) return
  const p = selected.value
  if (!p) return
  if (isProtected.value) {
    toastError(message, new Error(tr('只读规则不可恢复默认')))
    return
  }
  saving.value = true
  const seq = loadSeq
  try {
    await api.post(`/api/prompts/${encodeURIComponent(p.id)}/reset`, writeGuard())
    if (seq !== loadSeq) return
    toastOk(message, `${p.name}${tr(' 已恢复默认')}`)
    await load()
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

async function resetAll() {
  if (blocked.value) return
  resettingAll.value = true
  const seq = loadSeq
  try {
    await api.post('/api/prompts/reset', writeGuard())
    if (seq !== loadSeq) return
    toastOk(message, `${languageName(templateLocale.value)}${tr('模板已恢复默认，保留共享语言规则')}`)
    await load({ keepDraft: sharedRule.value && isDirty.value })
  } catch (e) {
    toastError(message, e)
  } finally {
    resettingAll.value = false
  }
}

async function loadPreview() {
  const p = selected.value
  if (!p || projectStale.value) return
  const seq = ++previewSeq
  const reqId = p.id
  previewLoading.value = true
  previewError.value = ''
  try {
    const data = await api.post<PromptPreviewResult>(
      `/api/prompts/${encodeURIComponent(reqId)}/preview`,
      {
        text: editText.value,
        template_locale: templateLocale.value,
        ...(!sharedRule.value && previewLocale.value ? { target_locale: previewLocale.value } : {}),
      },
    )
    if (seq !== previewSeq || selectedId.value !== reqId) return
    previewResult.value = data
  } catch (e) {
    if (seq !== previewSeq || selectedId.value !== reqId) return
    previewError.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (seq === previewSeq) previewLoading.value = false
  }
}

function openPreview() {
  expanded.value = false
  activeTab.value = 'preview'
  void loadPreview()
  void nextTick(() => {
    editorBox.value?.closest('.prompts-main')?.querySelector('.prompts-tabs')
      ?.scrollIntoView?.({ block: 'nearest' })
  })
}

async function loadHistory() {
  const p = selected.value
  if (!p || projectStale.value) return
  historyAbort?.abort()
  const controller = new AbortController()
  historyAbort = controller
  const seq = ++historySeq
  const reqId = p.id
  const reqScope = scope.value
  const params = new URLSearchParams({ scope: reqScope, template_locale: templateLocale.value })
  if (reqScope === 'project') params.set('project', loadedProject.value)
  historyLoading.value = true
  historyError.value = ''
  try {
    const data = await api.get<{ history: PromptHistoryItem[] }>(
      `/api/prompts/${encodeURIComponent(reqId)}/history?${params}`,
      controller.signal,
    )
    if (seq !== historySeq || selectedId.value !== reqId || scope.value !== reqScope) return
    historyItems.value = data.history || []
  } catch (e) {
    if (seq !== historySeq || isAbortError(e)) return
    historyError.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (seq === historySeq) historyLoading.value = false
  }
}

function restoreFromHistory(item: PromptHistoryItem) {
  if (isProtected.value) return
  if (blocked.value) return
  guardDirty('恢复历史版本', () => {
    if (isProtocol.value) protocolUnlocked.value = true
    editText.value = item.text
    toastOk(message, tr('已加载历史版本，请检查后保存'))
  })
}

function exportJson() {
  const p = selected.value
  if (!p) return
  transfer.download(p, editText.value, scope.value)
  toastOk(message, `${tr('已导出 ')}${p.name}（${templateLocale.value}）`)
}

async function copyDraft(locale: string) {
  const target = selected.value
  if (!target || blocked.value || isProtected.value || sharedRule.value) return
  copying.value = true
  const seq = loadSeq
  try {
    const data = await fetchCatalog(locale)
    if (seq !== loadSeq || projectStale.value) return
    if (data.project !== undefined && data.project !== loadedProject.value) throw new Error(tr('项目已切换，请刷新'))
    const source = data.prompts.find(p => p.id === target.id)
    if (!source || getPromptVersion(source) !== getPromptVersion(target)) throw new Error(tr('模板版本不匹配'))
    guardDirty(`${tr('从')}${languageName(locale)}${tr('复制')}`, () => {
      if (isProtocol.value) protocolUnlocked.value = true
      editText.value = getScopeBaseline(source, scope.value)
      toastOk(message, tr('已复制为草稿，请检查后保存'))
    })
  } catch (e) {
    if (seq === loadSeq) toastError(message, e)
  } finally {
    copying.value = false
  }
}

function applyImportedDraft(text: string) {
  if (isProtected.value) return
  if (blocked.value) return
  guardDirty('导入模板', () => {
    if (isProtocol.value) protocolUnlocked.value = true
    editText.value = text
    toastOk(message, tr('已导入到草稿，请检查后保存'))
  })
}

function onTabChange(tab: string | number) {
  const next = tab as typeof activeTab.value
  activeTab.value = next
  if (next === 'history' && !historyItems.value.length && !historyLoading.value) {
    void loadHistory()
  }
}

// ---- 占位符按钮：点击插入到编辑框光标处 ----
const editorBox = ref<HTMLElement | null>(null)

function insertAtCursor(snippet: string) {
  if (isEditorReadonly.value) return
  const ta = editorBox.value?.querySelector('textarea')
  if (!ta) {
    editText.value += snippet
    return
  }
  const start = ta.selectionStart ?? editText.value.length
  const end = ta.selectionEnd ?? start
  editText.value =
    editText.value.slice(0, start) + snippet + editText.value.slice(end)
  nextTick(() => {
    ta.focus()
    const pos = start + snippet.length
    ta.setSelectionRange(pos, pos)
  })
}

const insertToken = (token: string) => insertAtCursor(`[[${token}]]`)
const insertOpt = (token: string) => insertAtCursor(`[[?${token}]]`)
const insertComment = () => insertAtCursor('# ')

watch([editText, previewLocale], () => {
  if (!saving.value) warnings.value = []
  previewSeq++
  previewResult.value = null
  previewLoading.value = false
  previewError.value = ''
}, { flush: 'sync' })

watch(() => session.currentProject, (next, prev) => {
  if (next === prev) return
  loadSeq++
  loadAbort?.abort()
  loading.value = false
  cancelDiscard()
  importModalShow.value = false
  clearAuxState()
  projectStale.value = loadedProject.value !== next
  if (isDirty.value) {
    return
  }
  void load()
})

watch(uiLocale, (locale, previous) => {
  if (templateLocale.value === previous && !isDirty.value && !writing.value && !importModalShow.value) {
    void load({ locale })
  }
})

onMounted(() => { void load() })
onBeforeUnmount(() => {
  loadSeq++
  loadAbort?.abort()
  historyAbort?.abort()
})
usePageScroll(() => {
  if (!isDirty.value && !writing.value && !loading.value && !importModalShow.value) void load()
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('提示词设置')" help-section="13" />
        </template>
        <template #actions>
          <template v-if="selected">
            <n-button size="small" :title="selected.name" @click="exportJson">{{ tr('导出 JSON') }}</n-button>
            <n-button size="small" :title="selected.name" :disabled="isProtected || blocked"
                      @click="importModalShow = true">{{ tr('导入 JSON') }}</n-button>
          </template>
          <PersistentConfirm :key="`all-${templateLocale}-${revision}`" @positive-click="resetAll">
            <template #trigger>
              <n-button size="small" type="error" quaternary
                        :disabled="blocked" :loading="resettingAll">{{ tr('全部恢复默认') }}</n-button>
            </template>
            {{ tr('仅清除「') }}{{ languageName(templateLocale) }}{{ tr('」的全局和当前项目覆盖，保留共享语言规则及其他语言模板。') }}
            <template v-if="isDirty && !sharedRule">{{ tr('当前草稿也将丢弃。') }}</template>{{ tr('确定？') }}
          </PersistentConfirm>
          <n-button size="small" quaternary :disabled="writing || loading" :render-icon="renderIcon(RefreshOutline)"
                    :title="tr('刷新')" :aria-label="tr('刷新提示词列表')" @click="requestRefresh" />
        </template>
        <template #meta>
          {{ tr('当前生效语言跟随软件语言（') }}{{ languageName(uiLocale) }}）
          <span>{{ tr('共') }} {{ filteredCount }} / {{ prompts.length }} {{ tr('项') }}</span>
        </template>
      </page-toolbar>
      <div class="page-filters prompts-filters">
        <list-search v-model:value="searchQuery" :placeholder="tr('搜索名称 / 分类 / 场景')" />
        <n-select v-model:value="categoryFilter" :options="categoryOptions"
                  size="small" :aria-label="tr('按分类筛选')" />
        <n-select v-model:value="kindFilter" :options="kindOptions"
                  size="small" :aria-label="tr('按模板类型筛选')" />
        <div v-if="languageOptions.length" class="prompts-language">
          <n-text class="rt-fs13">{{ tr('编辑模板语言') }}</n-text>
          <n-select :value="templateLocale" :options="languageOptions" size="small" filterable
                    :aria-label="tr('编辑模板语言')" :disabled="blocked" @update:value="changeLocale" />
        </div>
      </div>
    </template>

    <div class="prompts-layout">
      <aside class="prompts-sidebar">
        <div v-for="g in grouped" :key="g.category" class="prompts-group">
          <n-text depth="3" class="prompts-group__title rt-fs12">{{ tr(g.category) }}</n-text>
          <button v-for="p in g.items" :key="p.id" type="button"
                  :aria-pressed="p.id === selectedId" :title="p.name"
                  class="prompts-item" :class="{ 'is-selected': p.id === selectedId }"
                  @click="selectPrompt(p)">
            <span class="prompts-item__name rt-fs13">{{ p.name }}</span>
            <span class="prompts-item__tags">
              <n-tag v-if="getPromptKind(p) !== 'business'" size="tiny"
                     :type="promptKindMeta(getPromptKind(p)).type">
                {{ promptKindMeta(getPromptKind(p)).label }}
              </n-tag>
              <n-tag v-if="p.source !== 'default'" size="tiny"
                     :type="promptSourceMeta(p.source).type">
                {{ promptSourceMeta(p.source).text }}
              </n-tag>
              <n-tag v-if="p.id === selectedId && isDirty" size="tiny" type="warning">
                {{ tr('未保存') }}
              </n-tag>
            </span>
          </button>
        </div>
        <n-empty v-if="loadedOnce && !grouped.length" size="small"
                 :description="tr('无匹配的提示词模板')" />
      </aside>

      <div v-if="selected" class="prompts-main" :class="{ 'is-expanded': expanded }">
        <section class="prompts-workspace">
          <div class="prompts-head">
            <n-text strong class="rt-fs16 prompts-head__info">{{ selected.name }}</n-text>
            <n-tag size="small" :type="promptKindMeta(selectedKind).type">
              {{ promptKindMeta(selectedKind).label }}
            </n-tag>
            <n-tag size="small" :type="promptSourceMeta(selected.source).type">
              {{ promptSourceMeta(selected.source).text }}
            </n-tag>
            <n-tag v-if="isDirty" size="small" type="warning">{{ tr('未保存') }}</n-tag>
            <n-button size="small" quaternary class="prompts-expand"
                      :aria-label="expandLabel" :title="expandLabel"
                      :render-icon="renderIcon(expanded ? ContractOutline : ExpandOutline)"
                      @click="expanded = !expanded" />
          </div>
          <div class="prompts-tools">
            <n-select v-if="!projectId" :value="scope" :options="scopeOptions" :disabled="blocked" size="small"
                      :aria-label="tr('选择编辑作用域')" class="prompts-scope"
                      @update:value="onScopeChange" />
            <n-dropdown v-if="!sharedRule && !isProtected && copyOptions.length" trigger="click"
                        :disabled="blocked" :options="copyOptions" scrollable @select="copyDraft">
              <n-button size="small" quaternary :disabled="blocked" :loading="copying"
                        :title="tr('从其他语言复制同一作用域的模板')">{{ tr('复制为草稿') }}</n-button>
            </n-dropdown>
            <PersistentConfirm :key="`${selected.id}-${templateLocale}-${revision}`" @positive-click="resetOne">
              <template #trigger>
                <n-button size="small" quaternary :disabled="isProtected || blocked">{{ tr('恢复默认') }}</n-button>
              </template>
              {{ tr('清除') }}{{ sharedRule ? tr('所有模板语言共享的这条规则') : languageName(templateLocale) + tr('此模板') }}{{ tr('的全局与项目覆盖。') }}
              <template v-if="isDirty">{{ tr('当前草稿也将丢弃。') }}</template>{{ tr('确定？') }}
            </PersistentConfirm>
          </div>

          <n-alert v-if="sharedRule" type="info" v-bind="noticeProps" class="rt-fs12">
            {{ tr('这条目标语言规则及其历史由所有模板语言共享。仅翻译到该目标语言时使用。') }}
          </n-alert>
          <n-alert v-else-if="templateLocale !== uiLocale && !isProtected" type="warning" v-bind="noticeProps" class="rt-fs12">
            {{ tr('当前编辑「') }}{{ languageName(templateLocale) }}{{ tr('」，保存后仅当软件语言切换为该语言时生效。') }}
          </n-alert>
          <n-alert v-if="projectStale" type="warning" v-bind="noticeProps" class="rt-fs12">
            <div class="prompts-alert__row">
              <span class="rt-fs12">
                {{ tr('项目已切换为「') }}{{ session.currentProject || tr('未打开') }}{{ tr('」，当前草稿仍基于旧项目。') }}
              </span>
              <n-button size="tiny" @click="requestRefresh">{{ tr('重新加载当前项目') }}</n-button>
            </div>
          </n-alert>

          <n-alert v-if="isProtected" type="info" v-bind="noticeProps" class="rt-fs12">
            {{ tr('该条目属于只读规则，仅供查看、对比与离线预览，不可保存或恢复默认。') }}
          </n-alert>

          <n-alert v-else-if="isProtocol" type="warning" v-bind="noticeProps" class="rt-fs12">
            <div class="prompts-alert__row">
              <span class="rt-fs12">
                {{ tr('修改协议可能影响解析和缓存。保存前请保留必填变量和固定标记。') }}
              </span>
              <n-button size="tiny" @click="protocolUnlocked = !protocolUnlocked">
                {{ protocolUnlocked ? tr('锁定编辑') : tr('解锁高级编辑') }}
              </n-button>
            </div>
          </n-alert>

          <div ref="editorBox" class="prompts-editor">
            <n-input v-model:value="editText" type="textarea" :resizable="false"
                     :readonly="isEditorReadonly"
                     :input-props="{ 'aria-label': tr('提示词正文编辑区') }"
                     class="rt-mono" />
          </div>

          <div class="prompts-actions">
            <n-button size="small" type="primary" :loading="saving"
                      :disabled="isEditorReadonly || (isProtocol && !!liveIssues.length)"
                      @click="save">
              {{ tr('保存') }}{{ scope === 'project' ? tr('（本项目）') : tr('（全局）') }}
            </n-button>
            <n-button size="small" quaternary :disabled="!isDirty || blocked" @click="refreshEdit()">
              {{ tr('撤销修改') }}
            </n-button>
            <n-select v-if="languageOptions.length && selected.placeholders.some(t => t.token === 'target_language')"
                      v-model:value="previewLocale" :options="languageOptions" size="small" clearable filterable
                      :placeholder="tr('预览语言（默认）')" :aria-label="tr('仅切换预览语言')" class="prompts-preview-locale" />
            <n-button size="small" :disabled="projectStale" @click="openPreview">{{ tr('预览请求') }}</n-button>
          </div>

          <div v-if="warnings.length || liveIssues.length" class="prompts-issues rt-fs12" role="status">
            <div v-if="warnings.length">
              <strong>{{ tr('保存警告') }}</strong>
              <span v-for="(warning, i) in warnings" :key="i"> · {{ warning.message }}</span>
            </div>
            <div v-if="liveIssues.length">
              <strong>{{ tr('草稿校验提示') }}</strong>
              <span v-for="(issue, i) in liveIssues" :key="i"> · {{ issue.message }}</span>
            </div>
          </div>
        </section>

        <n-tabs v-show="!expanded" :key="selected.id" :value="activeTab" type="line" size="small" class="prompts-tabs"
                :theme-overrides="{ tabGapSmallLine: 'var(--rt-space-4)' }"
                :pane-style="{ overflow: 'auto', flex: '1', paddingTop: 'var(--rt-space-2)' }"
                @update:value="onTabChange">
          <n-tab-pane name="highlight" :tab="tr('变量高亮')">
            <prompt-highlight :text="editText"
                              :placeholders="selected.placeholders"
                              :required="getPromptRequired(selected)"
                              :contract-anchors="selected.contract_anchors" />
          </n-tab-pane>
          <n-tab-pane name="insert" :tab="tr('插入变量')">
            <n-text depth="3" class="rt-fs12 prompts-meta__label">
              {{ tr('占位符（点击插入到光标处）') }}
            </n-text>
            <div class="prompts-meta__row">
              <n-space v-if="selected.placeholders.length" size="small" wrap>
                <n-tooltip v-for="ph in selected.placeholders" :key="ph.token" trigger="hover">
                  <template #trigger>
                    <n-button size="tiny" quaternary :disabled="isEditorReadonly"
                              @click="insertToken(ph.token)">
                      [[{{ ph.token }}]]
                    </n-button>
                  </template>
                  {{ tr('纯注入：') }}{{ ph.desc }}{{ tr('——值为空就填空，周围文字照常发') }}
                </n-tooltip>
                <n-divider vertical />
                <n-tooltip v-for="ph in selected.placeholders" :key="'o' + ph.token" trigger="hover">
                  <template #trigger>
                    <n-button size="tiny" quaternary :disabled="isEditorReadonly"
                              @click="insertOpt(ph.token)">
                      [[?{{ ph.token }}]]
                    </n-button>
                  </template>
                  {{ tr('可选段落：') }}{{ ph.desc }}{{ tr('——值为空时整个自然段连同一个空行消失') }}
                </n-tooltip>
                <n-divider vertical />
                <n-tooltip trigger="hover">
                  <template #trigger>
                    <n-button size="tiny" quaternary :disabled="isEditorReadonly"
                              @click="insertComment">
                      {{ tr('# 注释') }}
                    </n-button>
                  </template>
                  {{ tr('插入注释行：发送给 AI 前自动剔除（## 开头为正文小标题）') }}
                </n-tooltip>
              </n-space>
              <n-text v-else depth="3" class="rt-fs12">{{ tr('（无占位符）') }}</n-text>
            </div>
          </n-tab-pane>
          <n-tab-pane name="details" :tab="tr('模板详情')">
            <div class="prompts-details">
              <n-text>{{ selected.description }}</n-text>
              <div class="prompts-version rt-fs12">
                <n-text strong>{{ tr('模板格式版本') }} v{{ getPromptVersion(selected) }}</n-text>
                <code class="rt-mono rt-t3">{{ selected.id }}</code>
                <div class="rt-t2">{{ tr('版本号用于校验导入文件是否兼容，也用于判断审查缓存能否复用。它不代表修改次数。') }}</div>
              </div>
              <n-text v-if="selected.impact && selected.impact !== selected.description && selected.impact !== selected.cache_note">
                {{ tr('影响范围') }} · {{ selected.impact }}
              </n-text>
              <div v-if="selected.contract_anchors.length" class="prompts-meta__block">
                <n-text depth="3" class="rt-fs12 prompts-meta__label">{{ tr('固定标记') }}</n-text>
                <n-space size="small" wrap>
                  <n-tag v-for="a in selected.contract_anchors" :key="a"
                         size="small" type="warning">{{ a }}</n-tag>
                </n-space>
              </div>

              <div v-if="selected.cache_note" class="prompts-meta__block">
                <n-text depth="3" class="rt-fs12 prompts-meta__label">{{ tr('缓存说明') }}</n-text>
                <n-text depth="3" class="rt-fs12">{{ selected.cache_note }}</n-text>
              </div>
            </div>
          </n-tab-pane>
          <n-tab-pane name="diff" :tab="tr('差异对照')">
            <prompt-diff-panel :key="templateLocale" :prompt="selected" :draft="editText" />
          </n-tab-pane>
          <n-tab-pane name="preview" :tab="tr('请求预览')">
            <prompt-preview-panel :result="previewResult"
                                  :loading="previewLoading"
                                  :error="previewError"
                                  @refresh="loadPreview" />
          </n-tab-pane>
          <n-tab-pane name="history" :tab="tr('历史记录')">
            <prompt-history-panel :scope="scope"
                                  :items="historyItems"
                                  :loading="historyLoading"
                                  :error="historyError"
                                  :readonly="isProtected || blocked"
                                  @refresh="loadHistory"
                                  @restore="restoreFromHistory" />
          </n-tab-pane>
        </n-tabs>
      </div>
      <n-empty v-else :description="loadedOnce ? tr('暂无可用提示词') : tr('加载中...')" />
    </div>

    <n-modal v-model:show="importModalShow" preset="card" :mask-closable="false"
             :title="tr('导入单模板 JSON')" style="width: min(560px, 96vw)">
      <n-space v-if="selected" vertical>
        <n-text depth="3" class="rt-fs12">
          {{ selected.name }}（{{ selected.id }} ·
          {{ sharedRule ? tr('共享语言规则') : templateLocale }}{{ tr('）。旧版无语言文件按简中处理，导入后请检查草稿再保存。') }}
        </n-text>
        <input ref="fileInput" type="file" accept=".json,application/json" hidden
               :aria-label="tr('选择模板 JSON 文件')" @change="transfer.readFile" />
        <n-button size="small" @click="fileInput?.click()">{{ tr('选择 JSON 文件') }}</n-button>
        <n-input :value="importJson" type="textarea" :rows="10" class="rt-mono"
                 :input-props="{ 'aria-label': tr('模板 JSON 内容') }"
                 :placeholder="tr('粘贴包含 id、version、template_locale 和 text 的 JSON')"
                 @update:value="transfer.update" />
        <n-alert v-if="importError" type="error">{{ importError }}</n-alert>
        <n-space justify="end">
          <n-button size="small" @click="importModalShow = false">{{ tr('取消') }}</n-button>
          <n-button size="small" type="primary" :disabled="!importJson.trim() || blocked" @click="transfer.submit">
            {{ tr('加载到草稿') }}
          </n-button>
        </n-space>
      </n-space>
    </n-modal>

    <n-modal :show="unsavedModalShow" preset="card" :mask-closable="false"
             :title="tr('存在未保存修改')" style="width: min(440px, 96vw)"
             @update:show="v => { if (!v) cancelDiscard() }">
      <n-text class="rt-fs13">
        {{ tr('当前草稿有未保存的修改。') }}
        <template v-if="pendingLocale">「{{ unsavedReason }}{{ tr('」前可在本页保留草稿，关闭页面后清除。') }}</template>
        <template v-else>{{ tr('继续「') }}{{ unsavedReason }}{{ tr('」将丢弃这些改动，确定吗？') }}</template>
      </n-text>
      <n-space justify="end" style="margin-block-start: var(--rt-space-4)">
        <n-button size="small" @click="cancelDiscard">{{ tr('继续编辑') }}</n-button>
        <n-button v-if="pendingLocale" size="small" type="primary" @click="keepAndSwitch">{{ tr('保留草稿并切换') }}</n-button>
        <n-button size="small" type="warning" @click="confirmDiscard">{{ tr('放弃修改并继续') }}</n-button>
      </n-space>
    </n-modal>
  </page-shell>
</template>

<style scoped>
.prompts-filters > .list-search { flex: 1 1 180px; max-inline-size: 360px; }
.prompts-filters > .n-select { flex: 0 1 128px; }
.prompts-language {
  display: flex;
  align-items: center;
  gap: var(--rt-space-2);
  margin-inline-start: auto;
  flex: 0 1 300px;
}
.prompts-language .n-select { flex: 1; min-inline-size: 128px; }

.prompts-layout {
  container-type: inline-size;
  display: grid;
  grid-template-columns: clamp(196px, 24%, 316px) minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  gap: var(--rt-space-3);
  block-size: 100%;
}
.prompts-sidebar,
.prompts-workspace,
.prompts-tabs {
  min-inline-size: 0;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface1);
}
.prompts-sidebar {
  overflow: auto;
  padding: var(--rt-space-2);
}
.prompts-group + .prompts-group { margin-block-start: var(--rt-space-2); }
.prompts-group__title {
  display: block;
  font-weight: 600;
  padding: var(--rt-space-1) var(--rt-space-2);
}
.prompts-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--rt-space-1) var(--rt-space-2);
  inline-size: 100%;
  padding: 6px var(--rt-space-2);
  border: 1px solid transparent;
  border-radius: var(--rt-radius-sm);
  color: var(--rt-text2);
  font: inherit;
  text-align: start;
  background: transparent;
  cursor: pointer;
}
.prompts-item:hover { background: var(--rt-surface3); }
.prompts-item.is-selected {
  color: var(--rt-primary);
  background: var(--rt-primaryBg);
  border-color: var(--rt-focus);
}
.prompts-item__name { overflow-wrap: anywhere; }
.prompts-item__tags { display: flex; flex-wrap: wrap; gap: var(--rt-space-1); }
.prompts-item__tags:empty { display: none; }

.prompts-main {
  display: grid;
  grid-template-rows: minmax(min-content, 5fr) minmax(112px, 3fr);
  grid-template-columns: minmax(0, 1fr);
  gap: var(--rt-space-3);
  overflow: auto;
}
.prompts-main.is-expanded { grid-template: minmax(min-content, 1fr) / minmax(0, 1fr); }
.prompts-workspace {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-2);
  padding: var(--rt-space-3);
}
.prompts-head,
.prompts-tools,
.prompts-actions,
.prompts-alert__row,
.prompts-meta__block {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
}
.prompts-head__info { overflow-wrap: anywhere; }
.prompts-expand { margin-inline-start: auto; }
.prompts-tools { gap: var(--rt-space-1); }
.prompts-scope { flex: 0 1 180px; margin-inline-end: auto; }
.prompts-preview-locale { flex: 0 1 192px; margin-inline-start: auto; }
.prompts-alert__row { justify-content: space-between; }
.prompts-alert__row > span { flex: 1 1 240px; }
.prompts-issues {
  max-block-size: 52px;
  overflow: auto;
  overflow-wrap: anywhere;
  color: var(--rt-warning);
  background: var(--rt-warningBg);
  padding: var(--rt-space-1) var(--rt-space-2);
  border-radius: var(--rt-radius-sm);
}
.prompts-editor { flex: 1; min-block-size: 132px; }
.prompts-editor .n-input { block-size: 100%; }

.prompts-tabs {
  min-block-size: 0;
  padding: 0 var(--rt-space-3) var(--rt-space-3);
  overflow-wrap: anywhere;
}
.prompts-details { display: grid; gap: var(--rt-space-2); }
.prompts-meta__label { font-weight: 600; }
.prompts-meta__row { margin-block-start: var(--rt-space-1); }
.prompts-version { padding: var(--rt-space-2); background: var(--rt-surface0); border-radius: var(--rt-radius-sm); }
.prompts-version code { margin-inline-start: var(--rt-space-2); }

@container (min-width: 1320px) {
  .prompts-main {
    grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
    grid-template-rows: 100%;
  }
}
@media (max-height: 740px) {
  .prompts-workspace { gap: var(--rt-space-1); padding-block: var(--rt-space-2); }
  .prompts-main { gap: var(--rt-space-2); }
  .prompts-editor { min-block-size: 120px; }
}
@media (max-width: 960px) {
  .prompts-layout { grid-template-rows: 160px auto; }
  .prompts-sidebar { grid-column: 1 / -1; max-block-size: 160px; }
  .prompts-main { grid-column: 1 / -1; min-block-size: 520px; }
}
</style>
