<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 术语表：服务端分页/排序/筛选，译文行内编辑 */
import { computed, h, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  NButton, NDataTable, NEmpty, NInput, NModal,
  NSelect, NSpace, NTag, useMessage,
} from 'naive-ui'
import type { DataTableColumns, DataTableSortState } from 'naive-ui'
import { AddOutline, DownloadOutline, RefreshOutline, ShareOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import ExportTextsDialog from '../components/ExportTextsDialog.vue'
import ImportTextsDialog from '../components/ImportTextsDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import ListSearch from '../components/ListSearch.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import Pager from '../components/Pager.vue'
import { useSessionStore } from '../stores/session'
import { useTranslationSelection } from '../composables/useTranslationSelection'
import { useInlineEdit } from '../composables/useInlineEdit'
import { usePageActivation } from '../composables/pageActivation'
import InlineDraftActions from '../components/InlineDraftActions.vue'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { projectId } from '../workspace'
import { usePageScroll } from '../composables/usePageScroll'
import { hasActiveTextSelection } from '../lib/textSelection'

const message = useMessage()
const route = useRoute()

interface Row {
  id: string
  en_term: string
  cn_term: string
  term_type: string
  source: string
  created_at: string
}

const session = useSessionStore()
const rows = ref<Row[]>([])
const total = ref(0)
const loading = ref(false)
const exportVisible = ref(false)
const importVisible = ref(false)
const initialQuery = {
  page: 0, size: 50, search: '', source: route.query.source === 'candidate' ? 'candidate' : '',
  sort_by: 'en_term', sort_order: 'asc' as 'asc' | 'desc',
}
const listState = readDraft<{ query: typeof initialQuery; input: string }>('glossary.list')
const query = reactive({ ...initialQuery, ...listState?.query })
const searchInput = ref(listState?.input ?? '')
watch([query, searchInput], () => {
  writeDraft('glossary.list', { query: { ...query }, input: searchInput.value }, false)
}, { flush: 'sync' })

type BatchAction = 'clear' | 'delete'
const pending = ref<BatchAction | null>(null)
const writing = ref(false)
let projectVersion = 0
const { selectedIds, selectionColumn, resetSelection, beginSelection } = useTranslationSelection<Row>({
  pageRows: () => rows.value,
  label: row => tr('选择') + ' ' + row.en_term,
  selectable: row => !!row.id,
  disabled: () => loading.value || writing.value || !!pending.value,
  escapeBlocked: () => !!pending.value || writing.value || !!editingKey.value,
  unit: '条',
  async filteredIds() {
    const params = new URLSearchParams({ search: query.search, source: query.source })
    const data = await api.get<{ project: string; ids: string[] }>(`/api/current/glossary/selection?${params}`)
    if (data.project !== session.currentProject) throw new Error(tr('选中条目已变化，请刷新后重新选择'))
    return data.ids
  },
})
const selectionLabel = computed(() => selectedIds.value.length
  ? tr('已选 {count} 条（跨页）').replace('{count}', String(selectedIds.value.length)) : '')

function clearScope() {
  pending.value = null
  resetSelection()
  if (!dirty.value) cancelEdit()
}
function submitSearch() {
  query.search = searchInput.value
  query.page = 0
  clearScope()
  void load()
}
function confirmBatch(action: BatchAction) {
  if (!selectedIds.value.length || loading.value || writing.value) return
  beginSelection() // 冻结待确认的选区，丢弃迟到的筛选全选结果。
  pending.value = action
}

async function applyBatch() {
  const action = pending.value
  const version = projectVersion
  const project = session.currentProject
  const ids = selectedIds.value
  if (!action || !project || !ids.length || writing.value) return false
  writing.value = true
  try {
    await api.post('/api/current/glossary/batch', { project, action, ids })
    if (projectVersion !== version || ids !== selectedIds.value) return
    toastOk(message, action === 'clear' ? tr('译文已清空') : tr('已删除所选条目'))
    clearScope()
    await load()
  } catch (e) {
    if (projectVersion !== version || ids !== selectedIds.value) return
    pending.value = null
    if ((e as { code?: string })?.code === 'SCOPE_CHANGED') {
      message.error(tr('选中条目已变化，请刷新后重新选择'))
      clearScope()
      await load()
    } else toastError(message, e)
  } finally {
    if (version === projectVersion) writing.value = false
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

let loadVersion = 0
async function load(): Promise<void> {
  const version = ++loadVersion
  loading.value = true
  try {
    const params = new URLSearchParams({
      page: String(query.page), size: String(query.size),
      search: query.search, source: query.source,
      sort_by: query.sort_by, sort_order: query.sort_order,
    })
    const data = await api.get<{ rows: Row[]; total: number; project: string }>(
      `/api/current/glossary?${params}`)
    if (version !== loadVersion) return
    if (data.project && data.project !== session.currentProject) {
      clearScope()
      rows.value = []
      total.value = 0
      return
    }
    const last = Math.max(0, Math.ceil(data.total / query.size) - 1)
    if (!data.rows.length && query.page > last) {
      query.page = last
      return await load()
    }
    rows.value = data.rows
    total.value = data.total
  } catch (e) {
    if (version === loadVersion) {
      rows.value = []
      total.value = 0
      clearScope()
      toastError(message, e)
    }
  } finally {
    if (version === loadVersion) loading.value = false
  }
}

// ---- 行内编辑（译文） ----
const { editingKey, editingText, editingLabel, isEditing, startEdit, commitEdit, cancelEdit,
  dirty, committing, shouldCommitBlur } = useInlineEdit<Row>(
  (row) => row.en_term,
  (row) => row.cn_term || '',
  async (row, value) => {
    const version = projectVersion
    await api.patch(`/api/current/glossary/${encodeURIComponent(row.en_term)}`, {
      cn_term: value, term_type: row.term_type,
      ...(row.id ? { expected_id: row.id } : {}),
    })
    if (version !== projectVersion) return false
    // 编辑会产生新的选择标识，重新获取快照后才允许批量操作。
    if (query.source === 'candidate' && value.trim() && rows.value.length === 1 && query.page > 0) query.page--
    await load()
  }, {
    resource: 'glossary.edit',
    rows: () => rows.value,
    submit: onCommit,
    label: row => row.en_term,
    revision: row => row.id,
  })
const editingRow = computed(() => rows.value.find(isEditing))

async function onCommit(row: Row) {
  if (!isEditing(row) || writing.value) return
  const version = projectVersion
  writing.value = true
  try {
    await commitEdit(row)
  } catch (e) {
    if (version === projectVersion) {
      toastError(message, e)
      if ((e as { code?: string })?.code === 'SCOPE_CHANGED') await load()
    }
  } finally {
    if (version === projectVersion) writing.value = false
  }
}

// ---- 删除 ----
async function deleteTerm(row: Row) {
  try {
    await api.del(`/api/current/glossary/${encodeURIComponent(row.en_term)}`)
    toastOk(message, `${tr('已删除术语「')}${row.en_term}」`)
    // 删的是本页最后一条且不在第一页时，回退一页避免空白页
    if (rows.value.length === 1 && query.page > 0) query.page--
    await load()
  } catch (e) {
    toastError(message, e)
  }
}

// ---- 添加 ----
const emptyTerm = { en_term: '', cn_term: '', term_type: 'other' }
const restoredTerm = readDraft<typeof emptyTerm | null>('glossary.create')
const createVisible = ref(!!restoredTerm)
const createForm = reactive({ ...emptyTerm, ...restoredTerm })
const creating = ref(false)
watch([createVisible, createForm], () => {
  const form = createVisible.value ? { ...createForm } : null
  writeDraft('glossary.create', form, !!form && !!(form.en_term || form.cn_term || form.term_type !== 'other'))
}, { flush: 'sync' })

function openCreate() {
  createForm.en_term = ''
  createForm.cn_term = ''
  createForm.term_type = 'other'
  createVisible.value = true
}

async function submitCreate() {
  if (creating.value || !createVisible.value || !isActive.value) return
  if (!createForm.en_term.trim()) {
    message.warning(tr('请填写原文'))
    return
  }
  const version = projectVersion
  const submitted = { ...createForm }
  creating.value = true
  try {
    await api.post('/api/current/glossary', {
      en_term: submitted.en_term.trim(),
      cn_term: submitted.cn_term.trim(),
      term_type: submitted.term_type,
      ...(projectId ? { create_only: true } : {}),
    })
    if (version !== projectVersion) return
    toastOk(message, `${tr('已添加术语「')}${submitted.en_term.trim()}」`)
    if (submitted.en_term === createForm.en_term && submitted.cn_term === createForm.cn_term &&
      submitted.term_type === createForm.term_type) createVisible.value = false
    await load()
  } catch (e) {
    if (version === projectVersion) toastError(message, e)
  } finally {
    if (version === projectVersion) creating.value = false
  }
}

// ---- 服务端排序（单列受控） ----
function onSorterChange(sorter: DataTableSortState | null) {
  if (sorter && sorter.order) {
    query.sort_by = String(sorter.columnKey)
    query.sort_order = sorter.order === 'descend' ? 'desc' : 'asc'
  } else {
    query.sort_by = 'en_term'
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

function fmtTime(s: string): string {
  return s ? s.slice(0, 16).replace('T', ' ') : ''
}

// 自动翻译沿用 other 记录对话来源。手动、导入和历史分类缺少来源时不作推断。
function extractionOrigin(row: Row) {
  if (row.term_type === 'ui') return tr('UI 字符串')
  if (row.term_type === 'dialogue' || (row.term_type === 'other' && row.source === 'ai')) return tr('对话')
  return tr('未指定')
}

// ---- 表格列 ----
const columns = computed<DataTableColumns<Row>>(() => [
  selectionColumn,
  {
    get title() { return tr('原文') }, key: 'en_term', ellipsis: { tooltip: true },
    sorter: true, sortOrder: sortOrderOf('en_term'),
  },
  {
    get title() { return tr('译文（点击编辑）') }, key: 'cn_term', ellipsis: { tooltip: true },
    sorter: true, sortOrder: sortOrderOf('cn_term'),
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
      return h('span', {
        class: r.cn_term ? undefined : 'rt-t3',
        style: selectedIds.value.length ? '' : 'cursor: text; display: block; min-height: 20px',
        onClick: () => { if (!selectedIds.value.length && (!writing.value || committing.value) && !hasActiveTextSelection()) startEdit(r) },
      }, r.cn_term || (selectedIds.value.length ? '—' : tr('（点击输入译文）')))
    },
  },
  {
    get title() { return tr('录入方式') }, key: 'source', width: 120, ellipsis: { tooltip: true },
    sorter: true, sortOrder: sortOrderOf('source'),
    render: (r) => {
      if (r.source === 'ai') return h(NTag, { size: 'small' }, () => 'AI')
      if (r.source === 'import') return tr('导入')
      if (r.source === 'manual') return h(NTag, { size: 'small', type: 'info' }, () => tr('手动'))
      if (r.source === 'discovery') return h(NTag, { size: 'small' }, () => r.cn_term ? tr('人名审查') : tr('术语候选'))
      return r.source
    },
  },
  {
    get title() { return tr('提取来源') }, key: 'term_type', width: 128, ellipsis: { tooltip: true },
    render: extractionOrigin,
  },
  {
    get title() { return tr('创建时间') }, key: 'created_at', width: 140,
    sorter: true, sortOrder: sortOrderOf('created_at'),
    render: (r) => fmtTime(r.created_at),
  },
  {
    get title() { return tr('操作') }, key: 'actions', width: 80,
    render: (r) => selectedIds.value.length ? null : h(PersistentConfirm, {
      onPositiveClick: () => deleteTerm(r),
    }, {
      trigger: () => h(NButton, {
        type: 'error', quaternary: true, size: 'tiny',
      }, () => tr('删除')),
      default: () => `${tr('确定删除术语「')}${r.en_term}」？`,
    }),
  },
])

onMounted(load)
usePageScroll(load)  // keep-alive：返回保留页码/筛选并后台刷新

function pausePage() {
  ++loadVersion
  ++projectVersion
  creating.value = loading.value = writing.value = false
  clearScope()
}
const { isActive } = usePageActivation(pausePage)
onBeforeUnmount(pausePage)
watch(() => session.currentProject, project => {
  pausePage()
  if (!projectId) createVisible.value = false
  rows.value = []
  total.value = 0
  if (!projectId) query.page = 0
  if (project && route.path === '/glossary') void load()
}, { flush: 'sync' })
watch(() => query.source, () => { clearScope(); query.page = 0; load() })
watch(() => route.fullPath, () => {
  if (route.path !== '/glossary' || route.query.source !== 'candidate') return
  query.page = 0
  clearScope()
  searchInput.value = query.search = ''
  if (query.source === 'candidate') void load()
  else query.source = 'candidate'
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('术语表')" help-section="7,8" />
        </template>
        <template #actions>
          <div class="toolbar-actions-stack">
            <span class="selection-announcement" role="status" aria-live="polite">{{ selectionLabel }}</span>
            <div class="toolbar-actions-group" :class="{ 'toolbar-actions-group--inactive': !selectedIds.length }"
                 :inert="!selectedIds.length || undefined" :aria-hidden="!selectedIds.length || undefined">
              <span class="selection-count rt-primary" aria-hidden="true"
                    :data-reserve="tr('已选 {count} 条（跨页）').replace('{count}', '8888')"><strong>{{ selectionLabel }}</strong></span>
              <n-button size="small" type="warning" :disabled="loading || writing" @click="confirmBatch('clear')">{{ tr('清空所选译文') }}</n-button>
              <n-button size="small" type="error" :disabled="loading || writing" @click="confirmBatch('delete')">{{ tr('删除所选条目') }}</n-button>
              <n-button size="small" quaternary :disabled="writing" @click="resetSelection">{{ tr('取消选择（Esc）') }}</n-button>
            </div>
            <div class="toolbar-actions-group" :class="{ 'toolbar-actions-group--inactive': !!selectedIds.length }"
                 :inert="!!selectedIds.length || undefined" :aria-hidden="!!selectedIds.length || undefined">
              <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)" @click="openCreate">{{ tr('添加') }}</n-button>
              <n-button size="small" :render-icon="renderIcon(ShareOutline)" @click="exportVisible = true">{{ tr('导出') }}</n-button>
              <n-button size="small" :render-icon="renderIcon(DownloadOutline)" @click="importVisible = true">{{ tr('导入') }}</n-button>
              <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)" :title="tr('刷新')" :aria-label="tr('刷新')" @click="load" />
            </div>
          </div>
        </template>
      </page-toolbar>
      <div class="page-filters">
        <n-select
          v-model:value="query.source" :aria-label="tr('录入方式')" size="small" style="width: 130px"
          :options="[
            { label: tr('录入方式') + ' · ' + tr('全部'), value: '' },
            { label: tr('术语候选'), value: 'candidate' },
            { label: tr('AI 添加'), value: 'ai' },
            { label: tr('手动添加'), value: 'manual' },
            { label: tr('导入'), value: 'import' },
            { label: tr('人名审查'), value: 'discovery' },
          ]"
        />
        <list-search v-model:value="searchInput" explicit :placeholder="tr('搜索原文/译文')"
                     @submit="submitSearch" />
      </div>
      <inline-draft-actions v-if="dirty" :label="editingLabel" :text="editingText"
                            :conflict="!editingRow && rows.some(r => r.en_term === editingKey)"
                            :available="!!editingRow" :saving="committing"
                            @save="editingRow && onCommit(editingRow)" @cancel="cancelEdit" />
    </template>

    <p v-if="query.source === 'candidate'" class="rt-t2">
      {{ tr('这里列出从“疑似新名”转入、尚未填写译文的词。点击译文即可编辑，保存后可在“全部”中查看，翻译时会作为术语参考。') }}
    </p>
    <n-data-table
      :columns="columns" :data="rows" :loading="loading"
      :row-key="(r: Row) => r.en_term" size="small" :scroll-x="900"
      @update:sorter="onSorterChange"
    >
      <template #empty><n-empty :description="tr('暂无数据')" /></template>
    </n-data-table>

    <n-modal :show="!!pending" preset="dialog" :mask-closable="false" :closable="!writing"
             :close-on-esc="!writing" :loading="writing"
             :type="pending === 'delete' ? 'error' : 'warning'"
             :title="pending === 'delete' ? tr('删除所选条目') : tr('清空所选译文')"
             :positive-text="pending === 'delete' ? tr('确认删除') : tr('确认清空')"
             :negative-text="tr('取消')" :negative-button-props="{ disabled: writing }"
             @update:show="v => { if (!v && !writing) pending = null }" @positive-click="applyBatch">
      <strong>{{ selectionLabel }}</strong>
      <p>{{ pending === 'delete' ? tr('将永久删除所选条目及其译文，此操作无法撤销。') : tr('仅清空所选条目的译文，保留原文、提取来源和录入方式。') }}</p>
    </n-modal>

    <!-- 导出翻译文本对话框 -->
    <export-texts-dialog v-model:show="exportVisible" :preset-types="['glossary']" />

    <!-- 导入翻译文本对话框 -->
    <import-texts-dialog v-model:show="importVisible" :preset-types="['glossary']" @imported="load" />

    <!-- 添加 -->
    <n-modal v-if="isActive" :mask-closable="false" v-model:show="createVisible"
             :closable="!creating" :close-on-esc="!creating" preset="card" :title="tr('添加')" style="width: min(480px, 96vw)">
      <n-space vertical>
        <n-input v-model:value="createForm.en_term" :placeholder="tr('原文（必填）')" />
        <n-input v-model:value="createForm.cn_term" :placeholder="tr('译文')" />
        <div>{{ tr('提取来源') }}</div>
        <n-select
          v-model:value="createForm.term_type" :aria-label="tr('提取来源')"
          :options="[
            { label: tr('未指定'), value: 'other' },
            { label: tr('对话'), value: 'dialogue' },
            { label: tr('UI 字符串'), value: 'ui' },
          ]"
        />
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="creating" @click="createVisible = false">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="creating" @click="submitCreate">{{ tr('保存') }}</n-button>
        </n-space>
      </template>
    </n-modal>

    <template #foot>
      <pager :page="query.page + 1" :page-size="query.size" :item-count="total"
             @update:page="onPageChange" @update:page-size="onPageSizeChange" />
    </template>
  </page-shell>
</template>
