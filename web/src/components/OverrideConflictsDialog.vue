<script setup lang="ts">
import DiscardDraftDialog from './DiscardDraftDialog.vue'
import { tr } from '../i18n'
import { computed, getCurrentInstance, onBeforeUnmount, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import RevisionField from './RevisionField.vue'
import ReviewModal from './ReviewModal.vue'
import DraftBatchBar from './DraftBatchBar.vue'
import { useDraftBatch } from '../composables/useDraftBatch'
import PersistentConfirm from './PersistentConfirm.vue'
import {
  NButton, NCheckbox, NEmpty, NPagination, NSpace, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import { useReviewDraft } from '../composables/useReviewDraft'

export interface OverrideConflict {
  kind: string
  label: string
  original: string
  entry: string
  injected: string
  entry_kind?: string
  entry_id?: number
  variable?: string
  term_type?: string
  source?: string
  revision?: string
}

const props = defineProps<{ show: boolean; project: string; hasTranslator: boolean }>()
const emit = defineEmits<{
  'update:show': [boolean]
  changed: []
}>()

const message = useMessage()

interface Row extends OverrideConflict {
  draftEntry: string
  draftInjected: string
  stale?: boolean
  uncertain?: boolean
}

const rows = ref<Row[]>([])
const loading = ref(false)

// ---- 分页（冲突可能上百条，全渲染会卡） ----
const page = ref(1)
const pageSize = 20
const pageRows = computed(() =>
  rows.value.slice((page.value - 1) * pageSize, page.value * pageSize))
const pageCount = computed(() =>
  Math.max(1, Math.ceil(rows.value.length / pageSize)))

const busy = ref(false)
const failed = ref(false)
const modelRevision = ref('')
const discard = ref(false)
let epoch = 0

function key(row: OverrideConflict) {
  return JSON.stringify([row.kind, row.variable, row.entry_kind, row.entry_id, row.original])
}
function edited(row: Row) {
  return row.entry !== row.draftEntry || row.injected !== row.draftInjected
}
const dirty = computed(() => rows.value.some(edited))
const drafts = useReviewDraft(() => 'export.conflicts', rows, edited,
  ({ kind, label, original, entry, injected, entry_kind, entry_id, variable, revision, draftEntry, draftInjected }) =>
    ({ kind, label, original, entry, injected, entry_kind, entry_id, variable, revision, draftEntry, draftInjected }))
const { selected, select, controls: batch, clear, progress, stopping } = useDraftBatch<Row>({
  filtered: () => rows.value, shown: () => pageRows.value, enabled: () => props.hasTranslator,
  eligible: r => editable(r) && !edited(r),
  model: modelRevision, loading, busy, epoch: () => epoch, valid: token => token === epoch && props.show,
  label: r => tr(r.label) + ' · ' + r.entry_kind + ' #' + r.entry_id,
  request: (r, model) => post(r, 'suggest', '', model),
  receive(r, draft) { r.draftEntry = draft; r.uncertain = false },
  failed(r, error) { r.uncertain = true; reportError(r, error) },
})
let pendingLeave: ((allow: boolean) => void) | undefined
function resolveDiscard(allow: boolean) {
  discard.value = false
  pendingLeave?.(allow)
  pendingLeave = undefined
}
function confirmDiscard() {
  resolveDiscard(true)
  drafts.discard()
  emit('update:show', false)
}
function requestClose() {
  if (busy.value) return
  if (dirty.value) discard.value = true
  else emit('update:show', false)
}
if (getCurrentInstance()?.appContext.config.globalProperties.$router) {
  onBeforeRouteLeave(() => {
    if (!props.show || (!dirty.value && !busy.value)) return true
    if (busy.value) return false
    pendingLeave?.(false)
    discard.value = true
    return new Promise<boolean>(resolve => { pendingLeave = resolve })
  })
}
function protect(event: BeforeUnloadEvent) {
  event.preventDefault()
  event.returnValue = true
}
watch(() => props.show && (busy.value || dirty.value), (value, _, cleanup) => {
  if (value) {
    window.addEventListener('beforeunload', protect)
    cleanup(() => window.removeEventListener('beforeunload', protect))
  }
})

async function load() {
  if (busy.value || loading.value) return
  clear()
  const token = ++epoch
  loading.value = true
  failed.value = false
  modelRevision.value = ''
  try {
    const data = await api.get<{ project: string; rows: OverrideConflict[]; model_revision: string }>(
      '/api/current/export/override-conflicts')
    if (token !== epoch) return
    if (data.project !== props.project) { failed.value = true; return }
    const local = new Map(drafts.previous().map(r => [key(r), r]))
    const fresh = data.rows.map(r => {
      const previous = local.get(key(r))
      if (!previous) return { ...r, draftEntry: r.entry, draftInjected: r.injected }
      local.delete(key(r))
      return { ...previous, stale: previous.revision !== r.revision }
    })
    // 其他条目的人工草稿始终可复制。旧版本不得自动换用新版本号。
    rows.value = [...Array.from(local.values(), r => ({ ...r, stale: true })), ...fresh]
    modelRevision.value = data.model_revision || ''
    page.value = Math.min(page.value, pageCount.value)
  } catch (e) {
    if (token === epoch) { failed.value = true; toastError(message, e) }
  } finally {
    if (token === epoch) loading.value = false
  }
}

watch(() => [props.show, props.project], () => {
  ++epoch
  resolveDiscard(false)
  clear()
  progress.value = ''
  stopping.value = busy.value = loading.value = false
  modelRevision.value = ''
  drafts.detach()
  page.value = 1
  if (props.show) void load()
}, { immediate: true, flush: 'sync' })
onBeforeUnmount(() => { ++epoch; resolveDiscard(false) })

function canEdit(r: Row) {
  return !busy.value && !loading.value && editable(r)
}
function editable(r: Row) {
  return !r.stale && !!r.revision && !!r.entry_kind && !!r.entry_id
}

function post(r: Row, action: string, translation: string, model?: string) {
  return api.post<{ draft: string }>(
    '/api/current/quality/' + r.entry_kind + '/' + r.entry_id,
    { action, project: props.project, revision: r.revision, reference: r.kind,
      ...(action === 'suggest' ? { model_revision: model } : {}),
      variable: r.variable ?? '', translation })
}

function reportError(r: Row, error: unknown) {
  const code = (error as { code?: string } | null)?.code
  if (code === 'SCOPE_CHANGED') modelRevision.value = ''
  else if (code === 'QUALITY_CONFLICT') {
    select(r, false)
    r.stale = true
    toastError(message, tr('选中条目已变化，请刷新后重新选择'))
  } else toastError(message, code === 'QUALITY_INVALID' ? tr('校验失败') : error)
}

function confirmSuggestion(r: Row) {
  const model = modelRevision.value
  return () => revise(r, 'suggest', model)
}

async function revise(r: Row, action: 'save' | 'save_reference' | 'suggest', model?: string) {
  if (!canEdit(r) || !rows.value.includes(r)) return
  const suggest = action === 'suggest'
  const entry = action === 'save'
  if (suggest && (selected.size || !props.hasTranslator || edited(r) || !model || model !== modelRevision.value)) return
  const translation = suggest ? '' : entry ? r.draftEntry : r.draftInjected
  if (!suggest && !translation.trim()) return
  const token = epoch
  busy.value = true
  try {
    const result = await post(r, action, translation, model)
    if (token !== epoch) return
    if (suggest) {
      r.uncertain = false
      r.draftEntry = result.draft
      return
    }
    if (entry) r.entry = translation
    else r.injected = translation
    toastOk(message, entry ? tr('条目译文已保存') : tr('译名已保存'))
    emit('changed')
    busy.value = false
    await load()
  } catch (e) {
    if (token !== epoch) return
    if (suggest) r.uncertain = true
    reportError(r, e)
  } finally {
    if (token === epoch) busy.value = false
  }
}
</script>

<template>
  <review-modal refreshable :refresh-disabled="busy || loading" @refresh="load"
    kind="revision" :show="show" :title="tr('修订同名冲突')" :locked="busy"
    :block-escape="discard" @close="requestClose">
    <n-space vertical size="medium">
      <n-text depth="3" style="font-size: 12px">
        {{ tr('以下参考译文与同原文的条目译文不同，导出以条目译文为准。可以编辑任一侧并保存，也可让 AI 重译条目。两侧一致后，该行会从清单移除。') }}
      </n-text>

      <n-space align="center">
        <n-text>{{ rows.length }} {{ tr('条') }}</n-text>
      </n-space>
      <draft-batch-bar v-if="hasTranslator && rows.length" :batch="batch" />
      <n-spin :show="loading">
        <n-space v-if="failed || (!loading && hasTranslator && rows.length && !modelRevision)" align="center">
          <n-text v-if="failed" type="warning">{{ rows.length ? tr('刷新失败，仍显示上次结果') : tr('检查失败') }}</n-text>
          <n-text v-else type="warning" role="alert">{{ tr('审查范围或配置已变化，请重新预览') }}</n-text>
        </n-space>
        <n-empty
          v-if="!failed && !loading && rows.length === 0"
          :description="tr('没有同名冲突，可以直接导出')"
        />
        <div v-else class="revision-list" :key="page" :aria-busy="loading">
          <section v-for="r in pageRows" :key="key(r)" class="revision-row">
            <n-space align="center" size="small">
              <n-checkbox v-if="hasTranslator && editable(r)" :checked="selected.has(r)"
                :disabled="batch.disabled || edited(r)" :aria-label="tr('AI 重译') + ' #' + r.entry_id"
                @update:checked="v => select(r, v)" />
              <n-text v-if="r.uncertain" type="warning">{{ tr('AI 重译') }} · {{ tr('失败') }} #{{ r.entry_id }}</n-text>
              <n-tag size="small" :type="r.kind === 'name' ? 'info' : 'default'">
                {{ tr(r.label || '') }}
              </n-tag>
              <n-text depth="3" class="rt-fs12"><bdi>{{ r.original }}</bdi></n-text>
              <n-text v-if="r.stale" type="warning">{{ tr('原句已变化，请刷新') }}</n-text>
              <n-button v-if="edited(r) || r.stale" size="small" :disabled="busy || loading"
                @click="r.draftEntry = r.entry; r.draftInjected = r.injected; if (r.stale) load()">
                {{ tr('取消') }}
              </n-button>
            </n-space>
            <revision-field v-model:value="r.draftEntry" :label="tr('条目译文')"
              :input-props="{ 'aria-label': tr('条目译文') + ' #' + r.entry_id }"
              :readonly="!canEdit(r) || r.injected !== r.draftInjected" @update:value="select(r, false)">
              <persistent-confirm v-if="hasTranslator && !loading && !busy && !selected.size" :key="r.revision + ':' + modelRevision"
                :on-positive-click="confirmSuggestion(r)">
                <template #trigger>
                  <n-button size="small" :disabled="!modelRevision || !canEdit(r) || edited(r)">{{ tr('AI 重译') }}</n-button>
                </template>
                {{ tr('仅生成草稿，可能产生费用') }} #{{ r.entry_id }}
              </persistent-confirm>
              <n-button
                size="small" type="primary" :disabled="!canEdit(r) || !r.draftEntry.trim() || r.draftEntry === r.entry"
                @click="revise(r, 'save')"
              >{{ tr('保存') }}</n-button>
            </revision-field>
            <revision-field v-model:value="r.draftInjected" :label="tr(r.label || '') + tr('译名')"
              :input-props="{ 'aria-label': tr(r.label) + ' #' + r.entry_id }"
              :readonly="!canEdit(r) || r.entry !== r.draftEntry" @update:value="select(r, false)">
              <n-button
                size="small" type="primary" :disabled="!canEdit(r) || !r.draftInjected.trim() || r.draftInjected === r.injected"
                @click="revise(r, 'save_reference')"
              >{{ tr('保存') }}</n-button>
            </revision-field>
          </section>
        </div>
      </n-spin>
    </n-space>
    <template v-if="pageCount > 1" #footer>
      <n-space justify="center">
        <n-pagination v-model:page="page" :page-count="pageCount" :disabled="busy || loading" :page-slot="5" size="small" />
      </n-space>
    </template>
  </review-modal>
  <discard-draft-dialog :show="discard" @cancel="resolveDiscard(false)" @discard="confirmDiscard" />
</template>
