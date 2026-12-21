<script setup lang="ts">
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 术语表：服务端分页/排序/筛选，译文行内编辑，手动新增/删除术语 */
import { computed, h, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  NButton, NDataTable, NEmpty, NInput, NInputGroup, NModal,
  NSelect, NSpace, NTag, useMessage,
} from 'naive-ui'
import type { DataTableColumns, DataTableSortState } from 'naive-ui'
import { AddOutline, DownloadOutline, RefreshOutline, ShareOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import ExportTextsDialog from '../components/ExportTextsDialog.vue'
import ImportTextsDialog from '../components/ImportTextsDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import Pager from '../components/Pager.vue'
import { useInlineEdit } from '../composables/useInlineEdit'
import { usePageScroll } from '../composables/usePageScroll'
import { hasActiveTextSelection } from '../lib/textSelection'

const message = useMessage()
const route = useRoute()

interface Row {
  en_term: string
  cn_term: string
  term_type: string
  source: string
  created_at: string
}

const rows = ref<Row[]>([])
const total = ref(0)
const loading = ref(false)
const exportVisible = ref(false)
const importVisible = ref(false)
const query = reactive({
  page: 0, size: 50, search: '', source: route.query.source === 'candidate' ? 'candidate' : '',
  sort_by: 'en_term', sort_order: 'asc' as 'asc' | 'desc',
})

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

async function load() {
  loading.value = true
  try {
    const params = new URLSearchParams({
      page: String(query.page), size: String(query.size),
      search: query.search, source: query.source,
      sort_by: query.sort_by, sort_order: query.sort_order,
    })
    const data = await api.get<{ rows: Row[]; total: number }>(
      `/api/current/glossary?${params}`)
    rows.value = data.rows
    total.value = data.total
  } catch (e) {
    toastError(message, e)
  } finally {
    loading.value = false
  }
}

// ---- 行内编辑（译文） ----
const { editingText, isEditing, startEdit, commitEdit } = useInlineEdit<Row>(
  (row) => row.en_term,
  (row) => row.cn_term || '',
  async (row, value) => {
    await api.patch(`/api/current/glossary/${encodeURIComponent(row.en_term)}`, {
      cn_term: value, term_type: row.term_type,
    })
    row.cn_term = value
    if (query.source === 'candidate' && value.trim()) {
      if (rows.value.length === 1 && query.page > 0) query.page--
      await load()
    }
  })

async function onCommit(row: Row) {
  try {
    await commitEdit(row)
  } catch (e) {
    toastError(message, e)
  }
}

// ---- 删除 ----
async function deleteTerm(row: Row) {
  try {
    await api.del(`/api/current/glossary/${encodeURIComponent(row.en_term)}`)
    toastOk(message, `已删除术语「${row.en_term}」`)
    // 删的是本页最后一条且不在第一页时，回退一页避免空白页
    if (rows.value.length === 1 && query.page > 0) query.page--
    await load()
  } catch (e) {
    toastError(message, e)
  }
}

// ---- 新增术语 ----
const createVisible = ref(false)
const createForm = reactive({ en_term: '', cn_term: '', term_type: 'other' })
const creating = ref(false)

function openCreate() {
  createForm.en_term = ''
  createForm.cn_term = ''
  createForm.term_type = 'other'
  createVisible.value = true
}

async function submitCreate() {
  if (!createForm.en_term.trim()) {
    message.warning('请填写原文')
    return
  }
  creating.value = true
  try {
    await api.post('/api/current/glossary', {
      en_term: createForm.en_term.trim(),
      cn_term: createForm.cn_term.trim(),
      term_type: createForm.term_type,
    })
    toastOk(message, `已添加术语「${createForm.en_term.trim()}」`)
    createVisible.value = false
    await load()
  } catch (e) {
    toastError(message, e)
  } finally {
    creating.value = false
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

// ---- 表格列 ----
const columns = computed<DataTableColumns<Row>>(() => [
  {
    title: '原文', key: 'en_term', ellipsis: { tooltip: true },
    sorter: true, sortOrder: sortOrderOf('en_term'),
  },
  {
    title: '译文（点击编辑）', key: 'cn_term', ellipsis: { tooltip: true },
    sorter: true, sortOrder: sortOrderOf('cn_term'),
    render: (r) => {
      if (isEditing(r)) {
        return h(NInput, {
          value: editingText.value,
          'onUpdate:value': (v: string) => { editingText.value = v },
          onBlur: () => onCommit(r),
          onKeydown: (e: KeyboardEvent) => {
            if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) onCommit(r)
          },
          autofocus: true,
          size: 'small',
        })
      }
      return h('span', {
        class: r.cn_term ? undefined : 'rt-t3',
        style: 'cursor: text; display: block; min-height: 20px',
        onClick: () => { if (!hasActiveTextSelection()) startEdit(r) },
      }, r.cn_term || '（点击输入译文）')
    },
  },
  {
    title: '来源', key: 'source', width: 90,
    sorter: true, sortOrder: sortOrderOf('source'),
    render: (r) => {
      if (r.source === 'ai') return h(NTag, { size: 'small' }, () => 'AI')
      if (r.source === 'manual') return h(NTag, { size: 'small', type: 'info' }, () => '手动')
      if (r.source === 'discovery') return h(NTag, { size: 'small' }, () => r.cn_term ? '人名审查' : '术语候选')
      return r.source
    },
  },
  {
    title: '类型', key: 'term_type', width: 90,
    render: (r) => r.term_type === 'ui' ? 'UI' : '游戏',
  },
  {
    title: '创建时间', key: 'created_at', width: 140,
    sorter: true, sortOrder: sortOrderOf('created_at'),
    render: (r) => fmtTime(r.created_at),
  },
  {
    title: '操作', key: 'actions', width: 80,
    render: (r) => h(PersistentConfirm, {
      onPositiveClick: () => deleteTerm(r),
    }, {
      trigger: () => h(NButton, {
        type: 'error', quaternary: true, size: 'tiny',
      }, () => '删除'),
      default: () => `确定删除术语「${r.en_term}」？`,
    }),
  },
])

onMounted(load)
usePageScroll(load)  // keep-alive：返回保留页码/筛选并后台刷新

watch(() => query.source, () => { query.page = 0; load() })
watch(() => route.fullPath, () => {
  if (route.path !== '/glossary' || route.query.source !== 'candidate') return
  query.page = 0
  query.search = ''
  if (query.source === 'candidate') void load()
  else query.source = 'candidate'
})
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header title="术语表" help-section="7,8" />
        </template>
        <template #actions>
          <n-button size="small" type="primary" :render-icon="renderIcon(AddOutline)" @click="openCreate">新增术语</n-button>
          <n-button size="small" :render-icon="renderIcon(ShareOutline)" @click="exportVisible = true">导出</n-button>
          <n-button size="small" :render-icon="renderIcon(DownloadOutline)" @click="importVisible = true">导入</n-button>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)" title="刷新" @click="load" />
        </template>
      </page-toolbar>
    </template>

    <n-space align="center" style="margin-bottom: 10px" wrap>
      <n-select
        v-model:value="query.source" size="small" style="width: 130px"
        :options="[
          { label: '全部', value: '' },
          { label: '术语候选', value: 'candidate' },
          { label: 'AI 添加', value: 'ai' },
          { label: '手动添加', value: 'manual' },
        ]"
      />
      <n-input-group style="width: 280px">
        <n-input
          v-model:value="query.search" size="small" placeholder="搜索原文/译文"
          @keydown.enter="!$event.isComposing && $event.keyCode !== 229 && (query.page = 0, load())"
        />
        <n-button size="small" @click="query.page = 0; load()">搜索</n-button>
      </n-input-group>
    </n-space>

    <p v-if="query.source === 'candidate'" class="rt-t2">
      这里列出从“疑似新名”转入、尚未填写译文的词。点击译文即可编辑，保存后可在“全部”中查看，翻译时会作为术语参考。
    </p>
    <n-data-table
      :columns="columns" :data="rows" :loading="loading"
      :row-key="(r: Row) => r.en_term" size="small" :scroll-x="900"
      :render-empty="() => h(NEmpty, { description: '暂无术语' })"
      @update:sorter="onSorterChange"
    />

    <!-- 导出翻译文本对话框 -->
    <export-texts-dialog v-model:show="exportVisible" :preset-types="['glossary']" />

    <!-- 导入翻译文本对话框 -->
    <import-texts-dialog v-model:show="importVisible" :preset-types="['glossary']" @imported="load" />

    <!-- 新增术语 -->
    <n-modal :mask-closable="false" v-model:show="createVisible" preset="card" title="新增术语" style="width: min(480px, 96vw)">
      <n-space vertical>
        <n-input v-model:value="createForm.en_term" placeholder="原文（必填）" />
        <n-input v-model:value="createForm.cn_term" placeholder="译文" />
        <n-select
          v-model:value="createForm.term_type"
          :options="[
            { label: '游戏术语', value: 'other' },
            { label: 'UI 术语', value: 'ui' },
          ]"
        />
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="creating" @click="createVisible = false">取消</n-button>
          <n-button type="primary" :loading="creating" @click="submitCreate">保存</n-button>
        </n-space>
      </template>
    </n-modal>

    <template #foot>
      <pager :page="query.page + 1" :page-size="query.size" :item-count="total"
             @update:page="onPageChange" @update:page-size="onPageSizeChange" />
    </template>
  </page-shell>
</template>
