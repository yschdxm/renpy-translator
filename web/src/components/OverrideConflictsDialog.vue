<script setup lang="ts">
import { tr } from '../i18n'
import { computed, getCurrentInstance, onBeforeUnmount, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import PersistentConfirm from './PersistentConfirm.vue'
import {
  NButton, NEmpty, NInput, NModal, NPagination, NSpace, NSpin, NTag, NText,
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
function confirmDiscard() {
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
    requestClose()
    return false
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
  discard.value = busy.value = loading.value = false
  modelRevision.value = ''
  drafts.detach()
  page.value = 1
  if (props.show) void load()
}, { immediate: true, flush: 'sync' })
onBeforeUnmount(() => { ++epoch })

function canEdit(r: Row) {
  return !busy.value && !loading.value && !r.stale && !!r.revision && !!r.entry_kind && !!r.entry_id
}

function confirmSuggestion(r: Row) {
  const model = modelRevision.value
  return () => revise(r, 'suggest', model)
}

async function revise(r: Row, action: 'save' | 'save_reference' | 'suggest', model?: string) {
  if (!canEdit(r) || !rows.value.includes(r)) return
  const suggest = action === 'suggest'
  const entry = action === 'save'
  if (suggest && (!props.hasTranslator || edited(r) || !model || model !== modelRevision.value)) return
  const translation = suggest ? '' : entry ? r.draftEntry : r.draftInjected
  if (!suggest && !translation.trim()) return
  const token = epoch
  busy.value = true
  try {
    const result = await api.post<{ draft: string }>(
      '/api/current/quality/' + r.entry_kind + '/' + r.entry_id,
      { action, project: props.project, revision: r.revision, reference: r.kind,
        ...(suggest ? { model_revision: model } : {}),
        variable: r.variable ?? '', translation })
    if (token !== epoch) return
    if (suggest) {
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
    const code = (e as { code?: string })?.code
    if (code === 'SCOPE_CHANGED') {
      modelRevision.value = ''
    } else if (code === 'QUALITY_CONFLICT') {
      r.stale = true
      toastError(message, tr('选中条目已变化，请刷新后重新选择'))
    } else toastError(message, code === 'QUALITY_INVALID' ? tr('校验失败') : e)
  } finally {
    if (token === epoch) busy.value = false
  }
}
</script>

<template>
  <n-modal
    :show="show" preset="card" style="width: min(900px, 96vw)"
    :title="tr('修订同名冲突')" role="dialog" :aria-label="tr('修订同名冲突')" :mask-closable="false"
    :closable="!busy" :close-on-esc="!busy" @update:show="requestClose"
  >
    <n-space vertical size="medium">
      <n-text depth="3" style="font-size: 12px">
        {{ tr('以下参考译文与同原文的条目译文不同，导出以条目译文为准。可以编辑任一侧并保存，也可让 AI 重译条目。两侧一致后，该行会从清单移除。') }}
      </n-text>

      <n-spin :show="loading">
        <n-space v-if="failed || (!loading && hasTranslator && rows.length && !modelRevision)" align="center">
          <n-text v-if="failed" type="warning">{{ rows.length ? tr('刷新失败，仍显示上次结果') : tr('检查失败') }}</n-text>
          <n-text v-else type="warning" role="alert">{{ tr('审查范围或配置已变化，请重新预览') }}</n-text>
          <n-button size="small" :disabled="busy || loading" @click="load">{{ tr('刷新') }}</n-button>
        </n-space>
        <n-empty
          v-if="!failed && !loading && rows.length === 0"
          :description="tr('没有同名冲突，可以直接导出')"
        />
        <div v-else class="modal-scroll">
        <n-space vertical size="medium">
          <div
            v-for="r in pageRows" :key="key(r)"
            style="border: 1px solid var(--rt-border); border-radius: var(--rt-radius-md); padding: 10px"
          >
            <n-space align="center" size="small" style="margin-bottom: 6px">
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
            <n-space align="center" size="small" style="margin-bottom: 6px">
              <n-text depth="3" style="font-size: 12px">{{ tr('条目译文') }}</n-text>
              <n-input
                v-model:value="r.draftEntry" size="small" style="min-width: 480px"
                :input-props="{ 'aria-label': tr('条目译文') + ' #' + r.entry_id }"
                :readonly="!canEdit(r) || r.injected !== r.draftInjected"
              />
              <n-button
                size="small" type="primary" :disabled="!canEdit(r) || !r.draftEntry.trim() || r.draftEntry === r.entry"
                @click="revise(r, 'save')"
              >{{ tr('保存') }}</n-button>
              <persistent-confirm v-if="hasTranslator && !loading && !busy" :key="r.revision + ':' + modelRevision"
                :on-positive-click="confirmSuggestion(r)">
                <template #trigger>
                  <n-button size="small" :disabled="!modelRevision || !canEdit(r) || edited(r)">{{ tr('AI 重译') }}</n-button>
                </template>
                {{ tr('仅生成草稿，可能产生费用') }} #{{ r.entry_id }}
              </persistent-confirm>
            </n-space>
            <n-space align="center" size="small">
              <n-text depth="3" style="font-size: 12px">{{ tr(r.label || '') }}{{ tr('译名') }}</n-text>
              <n-input
                v-model:value="r.draftInjected" size="small" style="min-width: 480px"
                :input-props="{ 'aria-label': tr(r.label) + ' #' + r.entry_id }"
                :readonly="!canEdit(r) || r.entry !== r.draftEntry"
              />
              <n-button
                size="small" type="primary" :disabled="!canEdit(r) || !r.draftInjected.trim() || r.draftInjected === r.injected"
                @click="revise(r, 'save_reference')"
              >{{ tr('保存') }}</n-button>
            </n-space>
          </div>
        </n-space>
        </div>
        <n-space justify="center" style="margin-top: 8px">
          <n-pagination
            v-if="pageCount > 1" v-model:page="page" :page-count="pageCount"
            size="small"
          />
        </n-space>
      </n-spin>
    </n-space>
  </n-modal>
  <n-modal v-model:show="discard" preset="dialog" :closable="false" :mask-closable="false" :title="tr('放弃未保存的修改？')"
    :positive-text="tr('确认')" :negative-text="tr('取消')" @positive-click="confirmDiscard" />
</template>
