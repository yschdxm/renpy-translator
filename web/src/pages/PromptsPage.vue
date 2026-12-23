<script setup lang="ts">
/** 提示词工作台：搜索筛选 / 版本与影响范围 / 只读规则 / 协议高级编辑与校验 /
 *  变量高亮 / 差异对照 / 离线请求预览 / 历史恢复 / 单模板 JSON 导入导出 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert, NButton, NCard, NDivider, NEmpty, NInput, NModal, NScrollbar,
  NSelect, NSpace, NTabPane, NTabs, NTag, NText, NTooltip, useMessage,
} from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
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
import PromptImportModal from '../components/prompt/PromptImportModal.vue'
import PromptPreviewPanel from '../components/prompt/PromptPreviewPanel.vue'
import {
  buildPromptExport,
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
import { useSessionStore } from '../stores/session'

const message = useMessage()
const session = useSessionStore()

const prompts = ref<PromptItem[]>([])
const categories = ref<string[]>([])
const hasProject = ref(false)
const loading = ref(false)
const loadedOnce = ref(false)

const previewLocale = ref<string | null>(null)
const languageOptions = computed(() => prompts.value.filter(p => p.id.startsWith('target.'))
  .map(p => ({ label: p.name, value: p.id.slice(7) })))
const selectedId = ref('')
const scope = ref<PromptScope>('global')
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

// 底部辅助面板 Tab
const activeTab = ref<'highlight' | 'diff' | 'preview' | 'history'>('highlight')

// 离线预览状态
const previewResult = ref<PromptPreviewResult | null>(null)
const previewLoading = ref(false)
const previewError = ref('')

// 历史记录状态
const historyItems = ref<PromptHistoryItem[]>([])
const historyLoading = ref(false)
const historyError = ref('')

// 单模板 JSON 导入弹窗
const importModalShow = ref(false)

// 未保存修改确认弹窗
const unsavedModalShow = ref(false)
const unsavedReason = ref('')
let pendingAction: (() => void) | null = null

// 项目切换监测
const loadedProject = ref(session.currentProject)
const projectStale = ref(false)
const revision = ref<string>()
const writing = computed(() => saving.value || resettingAll.value)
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
  { label: '全部分类', value: '__all__' },
  ...categories.value.map(c => ({ label: c, value: c })),
])

const kindOptions = [
  { label: '全部类型', value: '__all__' },
  { label: '业务模板', value: 'business' },
  { label: '协议模板', value: 'protocol' },
  { label: '只读规则', value: 'protected' },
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
  { label: '全局（所有项目）', value: 'global' },
  {
    label: `本项目${session.currentProject ? `（${session.currentProject}）` : ''}`,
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

function applySelection(p: PromptItem) {
  selectedId.value = p.id
  protocolUnlocked.value = false
  warnings.value = []
  editText.value = getScopeBaseline(p, scope.value)
  clearAuxState()
  if (activeTab.value === 'history') void loadHistory()
}

function refreshEdit(preserveWarnings = false) {
  const p = selected.value
  if (!p) return
  editText.value = getScopeBaseline(p, scope.value)
  if (!preserveWarnings) warnings.value = []
  clearAuxState()
  if (activeTab.value === 'history') void loadHistory()
}

function guardDirty(reason: string, action: () => void) {
  if (!isDirty.value) {
    action()
    return
  }
  unsavedReason.value = reason
  pendingAction = action
  unsavedModalShow.value = true
}

function confirmDiscard() {
  unsavedModalShow.value = false
  const action = pendingAction
  pendingAction = null
  action?.()
}

function cancelDiscard() {
  unsavedModalShow.value = false
  pendingAction = null
}

function selectPrompt(p: PromptItem) {
  if (writing.value || p.id === selectedId.value) return
  guardDirty(`切换到「${p.name}」`, () => applySelection(p))
}

function onScopeChange(nextScope: PromptScope) {
  if (writing.value || nextScope === scope.value) return
  guardDirty(`切换到${nextScope === 'project' ? '本项目' : '全局'}作用域`, () => {
    scope.value = nextScope
    refreshEdit()
  })
}

async function load(opts?: { preserveWarnings?: boolean; force?: boolean }) {
  loadAbort?.abort()
  const controller = new AbortController()
  loadAbort = controller
  const seq = ++loadSeq
  loading.value = true
  try {
    const data = await api.get<{
      prompts: PromptItem[]
      categories: string[]
      has_project: boolean
      project?: string
      revision?: string
    }>('/api/prompts', controller.signal)
    if (seq !== loadSeq) return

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
  guardDirty('刷新列表', () => { void load({ force: true }) })
}

async function save() {
  const p = selected.value
  if (!p) return
  if (blocked.value || (isProtocol.value && (!protocolUnlocked.value || liveIssues.value.length))) return
  if (isProtected.value) {
    toastError(message, new Error('只读规则不可保存修改'))
    return
  }
  if (!editText.value.trim()) {
    toastError(message, new Error('提示词不能为空；要恢复默认请点「恢复默认」'))
    return
  }
  saving.value = true
  try {
    const body: {
      scope: PromptScope
      text: string
      expected: string | null
      project?: string
    } = {
      scope: scope.value,
      text: editText.value,
      expected: getScopeExpected(p, scope.value),
    }
    if (scope.value === 'project' && loadedProject.value) {
      body.project = loadedProject.value
    }
    const data = await api.put<{ ok: boolean; warnings?: PromptWarning[] }>(
      `/api/prompts/${encodeURIComponent(p.id)}`,
      body,
    )
    if (projectStale.value || selectedId.value !== p.id) return
    const nextWarnings = data.warnings || []
    warnings.value = nextWarnings
    toastOk(message, nextWarnings.length
      ? `已保存（${nextWarnings.length} 条警告）` : '已保存')
    await load({ preserveWarnings: true })
  } catch (e) {
    toastError(message, e)
  } finally {
    saving.value = false
  }
}

function resetGuard() {
  return revision.value ? { revision: revision.value } : {}
}

async function resetOne() {
  if (blocked.value) return
  const p = selected.value
  if (!p) return
  if (isProtected.value) {
    toastError(message, new Error('只读规则不可恢复默认'))
    return
  }
  saving.value = true
  try {
    await api.post(`/api/prompts/${encodeURIComponent(p.id)}/reset`, resetGuard())
    toastOk(message, `${p.name} 已恢复默认`)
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
  try {
    await api.post('/api/prompts/reset', resetGuard())
    toastOk(message, '全部提示词已恢复默认')
    await load()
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
      { text: editText.value, ...(!reqId.startsWith('target.') && previewLocale.value
        ? { target_locale: previewLocale.value } : {}) },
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
  const projectParam = reqScope === 'project' ? '&project=' + encodeURIComponent(loadedProject.value) : ''
  historyLoading.value = true
  historyError.value = ''
  try {
    const data = await api.get<{ history: PromptHistoryItem[] }>(
      `/api/prompts/${encodeURIComponent(reqId)}/history?scope=${encodeURIComponent(reqScope)}${projectParam}`,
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
    toastOk(message, '已加载历史版本，点击「保存」后生效')
  })
}

function exportJson() {
  const p = selected.value
  if (!p) return
  const payload = buildPromptExport(p, editText.value, scope.value)
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${p.id.replace(/[^a-zA-Z0-9_-]/g, '_')}-v${payload.version}.json`
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
  toastOk(message, `已导出 ${p.name}（v${payload.version}）`)
}

function applyImportedDraft(text: string) {
  if (isProtected.value) return
  if (blocked.value) return
  guardDirty('导入模板', () => {
    if (isProtocol.value) protocolUnlocked.value = true
    editText.value = text
    toastOk(message, '已导入到草稿，点击「保存」后生效')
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
  if (next === prev || !loadedOnce.value) return
  cancelDiscard()
  importModalShow.value = false
  clearAuxState()
  if (isDirty.value) {
    projectStale.value = true
    return
  }
  void load({ force: true })
})

onMounted(() => { void load() })
onBeforeUnmount(() => {
  loadAbort?.abort()
  historyAbort?.abort()
})
usePageScroll(() => {
  if (!isDirty.value) void load()
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header title="提示词设置" help-section="13" />
        </template>
        <template #actions>
          <PersistentConfirm @positive-click="resetAll">
            <template #trigger>
              <n-button size="small" type="error" quaternary
                        :disabled="blocked" :loading="resettingAll">全部恢复默认</n-button>
            </template>
            将清除全部自定义提示词（全局 + 项目覆盖），回到内置默认。确定？
          </PersistentConfirm>
          <n-button size="small" quaternary :disabled="writing" :render-icon="renderIcon(RefreshOutline)"
                    title="刷新" aria-label="刷新提示词列表" @click="requestRefresh" />
        </template>
        <template #meta>
          保存后从下次请求起生效。协议模板需解锁高级编辑。
        </template>
      </page-toolbar>
    </template>

    <div class="prompts-layout">
      <!-- 左栏：搜索筛选 + 分类清单 -->
      <n-card size="small" class="prompts-sidebar">
        <div class="prompts-filters">
          <list-search v-model:value="searchQuery" placeholder="搜索名称 / 分类 / 场景" />
          <div class="prompts-filters__row">
            <n-select v-model:value="categoryFilter" :options="categoryOptions"
                      size="small" aria-label="按分类筛选" />
            <n-select v-model:value="kindFilter" :options="kindOptions"
                      size="small" aria-label="按模板类型筛选" />
          </div>
          <n-text depth="3" class="rt-fs12">共 {{ filteredCount }} / {{ prompts.length }} 项</n-text>
        </div>

        <n-scrollbar style="max-height: min(66vh, calc(100vh - 300px))">
          <div v-for="g in grouped" :key="g.category" class="prompts-group">
            <n-text depth="3" class="prompts-group__title rt-fs12">{{ g.category }}</n-text>
            <div v-for="p in g.items" :key="p.id"
                 role="button" tabindex="0" :aria-pressed="p.id === selectedId" :title="p.name"
                 class="prompts-item"
                 :class="{ 'is-selected': p.id === selectedId }"
                 @click="selectPrompt(p)"
                 @keydown.enter="selectPrompt(p)"
                 @keydown.space.prevent="selectPrompt(p)">
              <div class="prompts-item__top">
                <n-text class="rt-fs13 prompts-item__name">{{ p.name }}</n-text>
                <n-tag size="tiny" :bordered="false">v{{ getPromptVersion(p) }}</n-tag>
              </div>
              <div class="prompts-item__tags">
                <n-tag v-if="getPromptKind(p) !== 'business'" size="tiny"
                       :type="promptKindMeta(getPromptKind(p)).type">
                  {{ promptKindMeta(getPromptKind(p)).label }}
                </n-tag>
                <n-tag v-if="p.source !== 'default'" size="tiny"
                       :type="promptSourceMeta(p.source).type">
                  {{ promptSourceMeta(p.source).text }}
                </n-tag>
                <n-tag v-if="p.id === selectedId && isDirty" size="tiny" type="warning">
                  未保存
                </n-tag>
              </div>
            </div>
          </div>
          <n-empty v-if="loadedOnce && !grouped.length" size="small"
                   description="无匹配的提示词模板" />
        </n-scrollbar>
      </n-card>

      <!-- 右栏：编辑器与辅助工具 -->
      <div class="prompts-main">
        <n-card v-if="selected" size="small">
          <div class="prompts-head">
            <div class="prompts-head__info">
              <n-space size="small" align="center" wrap>
                <n-text strong class="rt-fs16">{{ selected.name }}</n-text>
                <n-tag size="small" :bordered="false">v{{ getPromptVersion(selected) }}</n-tag>
                <n-tag size="small" :type="promptKindMeta(selectedKind).type">
                  {{ promptKindMeta(selectedKind).label }}
                </n-tag>
                <n-tag size="small" :type="promptSourceMeta(selected.source).type">
                  {{ promptSourceMeta(selected.source).text }}
                </n-tag>
                <n-tag v-if="isDirty" size="small" type="warning">未保存</n-tag>
              </n-space>
              <n-text depth="3" class="rt-fs12 prompts-head__desc">
                {{ selected.description }}
                <template v-if="selected.impact && selected.impact !== selected.description && selected.impact !== selected.cache_note"> · 影响范围：{{ selected.impact }}</template>
              </n-text>
            </div>
            <n-select v-if="languageOptions.length && selected.placeholders.some(t => t.token === 'target_language')"
                      v-model:value="previewLocale" :options="languageOptions" size="small" clearable filterable
                      placeholder="预览语言（默认）" aria-label="仅切换预览语言" style="width: 176px" />
            <n-select :value="scope" :options="scopeOptions" size="small"
                      aria-label="选择编辑作用域" class="prompts-scope"
                      @update:value="onScopeChange" />
          </div>

          <n-alert v-if="projectStale" type="warning" class="prompts-alert">
            <div class="prompts-alert__row">
              <span class="rt-fs12">
                项目已切换为「{{ session.currentProject || '未打开' }}」，当前草稿仍基于旧项目。
              </span>
              <n-button size="tiny" @click="requestRefresh">重新加载当前项目</n-button>
            </div>
          </n-alert>

          <n-alert v-if="isProtected" type="info" class="prompts-alert">
            该条目属于只读规则，仅供查看、对比与离线预览，不可保存或恢复默认。
          </n-alert>

          <n-alert v-else-if="isProtocol" type="warning" class="prompts-alert">
            <div class="prompts-alert__row">
              <span class="rt-fs12">
                修改协议可能影响解析和缓存。保存前请保留必填变量和固定标记。
              </span>
              <n-button size="tiny" @click="protocolUnlocked = !protocolUnlocked">
                {{ protocolUnlocked ? '锁定编辑' : '解锁高级编辑' }}
              </n-button>
            </div>
          </n-alert>

          <div ref="editorBox" class="prompts-editor">
            <n-input v-model:value="editText" type="textarea" :rows="12"
                     :readonly="isEditorReadonly"
                     :input-props="{ 'aria-label': '提示词正文编辑区' }"
                     class="rt-mono" />
          </div>

          <n-space size="small" wrap class="prompts-actions">
            <n-button size="small" type="primary" :loading="saving"
                      :disabled="isEditorReadonly || (isProtocol && !!liveIssues.length)"
                      @click="save">
              保存{{ scope === 'project' ? '（本项目）' : '（全局）' }}
            </n-button>
            <PersistentConfirm @positive-click="resetOne">
              <template #trigger>
                <n-button size="small" :disabled="isProtected || blocked">恢复默认</n-button>
              </template>
              清除该条的全局与项目覆盖，回到内置默认。确定？
            </PersistentConfirm>
            <n-button size="small" quaternary :disabled="!isDirty || writing" @click="refreshEdit()">
              撤销修改
            </n-button>
            <n-divider vertical />
            <n-button size="small" quaternary :disabled="projectStale" @click="openPreview">预览请求</n-button>
            <n-button size="small" quaternary @click="exportJson">导出 JSON</n-button>
            <n-button size="small" quaternary :disabled="isProtected || blocked"
                      @click="importModalShow = true">
              导入 JSON
            </n-button>
          </n-space>

          <!-- 保存警告（不阻断） -->
          <n-alert v-if="warnings.length" type="warning" title="保存警告"
                   class="prompts-alert">
            <div v-for="(w, i) in warnings" :key="i" class="rt-fs12">
              · {{ w.message }}
            </div>
          </n-alert>

          <!-- 实时校验提示 -->
          <n-alert v-if="liveIssues.length" type="warning" title="草稿校验提示"
                   class="prompts-alert">
            <div v-for="(issue, i) in liveIssues" :key="i" class="rt-fs12">
              · {{ issue.message }}
            </div>
          </n-alert>

          <!-- 占位符 / 固定标记 / 缓存说明 -->
          <div class="prompts-meta">
            <n-text depth="3" class="rt-fs12 prompts-meta__label">
              占位符（点击插入到光标处）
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
                  纯注入：{{ ph.desc }}——值为空就填空，周围文字照常发
                </n-tooltip>
                <n-divider vertical />
                <n-tooltip v-for="ph in selected.placeholders" :key="'o' + ph.token" trigger="hover">
                  <template #trigger>
                    <n-button size="tiny" quaternary :disabled="isEditorReadonly"
                              @click="insertOpt(ph.token)">
                      [[?{{ ph.token }}]]
                    </n-button>
                  </template>
                  可选段落：{{ ph.desc }}——值为空时整个自然段连同一个空行消失
                </n-tooltip>
                <n-divider vertical />
                <n-tooltip trigger="hover">
                  <template #trigger>
                    <n-button size="tiny" quaternary :disabled="isEditorReadonly"
                              @click="insertComment">
                      # 注释
                    </n-button>
                  </template>
                  插入注释行：发送给 AI 前自动剔除（## 开头为正文小标题）
                </n-tooltip>
              </n-space>
              <n-text v-else depth="3" class="rt-fs12">（无占位符）</n-text>
            </div>

            <div v-if="selected.contract_anchors.length" class="prompts-meta__block">
              <n-text depth="3" class="rt-fs12 prompts-meta__label">固定标记</n-text>
              <n-space size="small" wrap>
                <n-tag v-for="a in selected.contract_anchors" :key="a"
                       size="small" type="warning">{{ a }}</n-tag>
              </n-space>
            </div>

            <div v-if="selected.cache_note" class="prompts-meta__block">
              <n-text depth="3" class="rt-fs12 prompts-meta__label">缓存说明</n-text>
              <n-text depth="3" class="rt-fs12">{{ selected.cache_note }}</n-text>
            </div>
          </div>

          <!-- 辅助工作台面板 -->
          <n-tabs :value="activeTab" type="line" size="small" class="prompts-tabs"
                  @update:value="onTabChange">
            <n-tab-pane name="highlight" tab="变量高亮">
              <prompt-highlight :text="editText"
                                :placeholders="selected.placeholders"
                                :required="getPromptRequired(selected)"
                                :contract-anchors="selected.contract_anchors" />
            </n-tab-pane>
            <n-tab-pane name="diff" tab="差异对照">
              <prompt-diff-panel :prompt="selected" :draft="editText" />
            </n-tab-pane>
            <n-tab-pane name="preview" tab="请求预览">
              <prompt-preview-panel :result="previewResult"
                                    :loading="previewLoading"
                                    :error="previewError"
                                    @refresh="loadPreview" />
            </n-tab-pane>
            <n-tab-pane name="history" tab="历史记录">
              <prompt-history-panel :scope="scope"
                                    :items="historyItems"
                                    :loading="historyLoading"
                                    :error="historyError"
                                    :readonly="isProtected || blocked"
                                    @refresh="loadHistory"
                                    @restore="restoreFromHistory" />
            </n-tab-pane>
          </n-tabs>
        </n-card>
        <n-empty v-else :description="loadedOnce ? '暂无可用提示词' : '加载中...'" />
      </div>
    </div>

    <prompt-import-modal v-model:show="importModalShow" :prompt="selected"
                         @apply="applyImportedDraft" />

    <n-modal :show="unsavedModalShow" preset="card" :mask-closable="false"
             title="存在未保存修改" style="width: min(440px, 96vw)"
             @update:show="v => { if (!v) cancelDiscard() }">
      <n-text class="rt-fs13">
        当前草稿有未保存的修改。继续「{{ unsavedReason }}」将丢弃这些改动，确定吗？
      </n-text>
      <n-space justify="end" style="margin-top: var(--rt-space-4)">
        <n-button size="small" @click="cancelDiscard">继续编辑</n-button>
        <n-button size="small" type="warning" @click="confirmDiscard">放弃修改并继续</n-button>
      </n-space>
    </n-modal>
  </page-shell>
</template>

<style scoped>
.prompts-layout {
  display: flex;
  gap: var(--rt-space-3);
  align-items: flex-start;
}
.prompts-sidebar {
  width: 268px;
  position: sticky;
  top: 0;
  flex-shrink: 0;
}
.prompts-filters {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: var(--rt-space-2);
}
.prompts-filters__row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.prompts-group { margin-bottom: var(--rt-space-2); }
.prompts-group__title { font-weight: 600; display: block; margin-bottom: 2px; }
.prompts-item {
  padding: 5px 8px;
  border-radius: var(--rt-radius-sm);
  cursor: pointer;
  margin-top: 2px;
  border: 1px solid transparent;
}
.prompts-item:focus-visible { outline: 2px solid var(--rt-focus); }
.prompts-item:hover { background: var(--rt-surface3); }
.prompts-item.is-selected {
  background: var(--rt-primaryBg);
  border-color: var(--rt-focus);
}
.prompts-item__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.prompts-item__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.prompts-item__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}
.prompts-main { flex: 1; min-width: 0; }
.prompts-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--rt-space-2);
}
.prompts-head__info { min-width: 0; flex: 1; }
.prompts-head__desc { display: block; margin-top: 4px; }
.prompts-scope { width: 220px; flex-shrink: 0; }
.prompts-alert { margin-top: var(--rt-space-2); }
.prompts-alert__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--rt-space-2);
}
.prompts-editor { margin-top: var(--rt-space-2); }
.prompts-actions { margin-top: var(--rt-space-2); }
.prompts-meta { margin-top: var(--rt-space-3); }
.prompts-meta__label { font-weight: 600; margin-right: 6px; }
.prompts-meta__row { margin-top: 4px; }
.prompts-meta__block { margin-top: 6px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.prompts-tabs { margin-top: var(--rt-space-3); }

@media (max-width: 900px) {
  .prompts-layout { flex-direction: column; }
  .prompts-sidebar { width: 100%; position: static; }
  .prompts-main { width: 100%; }
  .prompts-scope { width: 100%; }
}
</style>
