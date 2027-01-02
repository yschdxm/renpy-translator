<script setup lang="ts">
import { tr } from '../i18n'
import RevisionField from './RevisionField.vue'
import ReviewModal from './ReviewModal.vue'
import PersistentConfirm from './PersistentConfirm.vue'
/** 失败条目核验对话框：批次翻译中未译出/存疑的条目，
 *  AI 曾返回但被拒的译文默认填进译文框（像翻译页一样行内直接修改），
 *  点「采用」或按 Enter 才落库——不自动保存，改错了关掉也不会误写。 */
import { computed, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
import {
  NButton, NEmpty, NPagination, NSpace, NTag,
  NText, useMessage,
} from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import { patchText, type TextBaseline } from '../api/textEdits'
import { useJobTask } from '../composables/useJobTask'
import { jobReissue } from '../lib/jobMeta'

interface FailedItem extends TextBaseline {
  batch_id: number
  character: string
  original_text: string
  reason: string
  rejected: string  // AI 返回过但校验被拒的译文（预填进译文框）
  created_at: string
  draft: string     // 行内译文框内容（默认 = rejected）
  edited?: boolean
}

const props = defineProps<{ show: boolean; contentType: 'ui' | 'dialogue' }>()
const emit = defineEmits<{
  'update:show': [boolean]
  changed: []
}>()

const message = useMessage()
const { runJob, isRunning } = useJobTask()

const items = ref<FailedItem[]>([])
const detached = ref<FailedItem[]>([])
function draftKey(it: FailedItem) {
  return JSON.stringify([it.id, it.batch_id, it.source_version, it.tl_language, it.row_revision,
    it.original_text, it.character, it.translated_text])
}

// 以响应到达时的输入为准，避免覆盖请求期间的编辑。换页或版本变化后
// 仅保留可供对照的副本，不能用新基线提交旧输入。
function mergeItems(rows: FailedItem[]) {
  const edits = new Map(detached.value.map(it => [draftKey(it), it]))
  for (const it of items.value) if (it.edited) edits.set(draftKey(it), it)
  items.value = rows.map(row => {
    const key = draftKey(row)
    const prior = edits.get(key)
    edits.delete(key)
    return { ...row, draft: prior?.draft ?? (row.rejected || ''), edited: !!prior }
  })
  detached.value = [...edits.values()]
}

const loading = ref(false)
interface RetrySource {
  id: string
  kind: string
  status: string
  label: string
  created_at: string
  remaining: number
  payload: {resume_version: number}
}
const choices = ref<RetrySource[] | null>(null)
const selected = ref<RetrySource>()
const checking = ref(false)
const unassigned = ref(0)
function closeChoices() {
  choices.value = null
  selected.value = undefined
  checking.value = false
}
const translatingIds = ref<Set<number>>(new Set())
const savingIds = ref<Set<number>>(new Set())
// 分页：失败量可达数万条，全量渲染（每条带 textarea）会卡死对话框
const page = ref(1)
const PAGE_SIZE = 50
const total = ref(0)
let version = 0
const adopting = ref(false)
const clearing = ref(false)
const writing = computed(() => adopting.value || clearing.value || !!savingIds.value.size || !!translatingIds.value.size)
function invalidate() {
  version++
  closeChoices()
  items.value = []
  detached.value = []
  loading.value = false
}
onBeforeUnmount(invalidate)
onDeactivated(() => {
  invalidate()
  if (props.show) emit('update:show', false)
})

async function load() {
  const request = ++version
  closeChoices()
  loading.value = true
  try {
    const data = await api.get<{ items: FailedItem[]; count: number }>(
      `/api/current/texts/${props.contentType}/failed-batches?page=${page.value - 1}&size=${PAGE_SIZE}`)
    if (request !== version) return
    total.value = data.count
    mergeItems(data.items)
    // 当前页被清空且还有前页 → 回退一页
    if (!items.value.length && page.value > 1 && total.value > 0) {
      page.value--
    }
  } catch (e) {
    if (request === version) toastError(message, e)
  } finally {
    if (request === version) loading.value = false
  }
}

watch(() => [props.show, props.contentType], () => {
  invalidate()
  if (!props.show) return
  if (page.value !== 1) page.value = 1
  else void load()
}, { immediate: true })
watch(page, () => { if (props.show) load() })

/** 条目已译出（单翻/采用/重试成功）后从列表移除并通知父页刷新 */
function onItemDone(id: number) {
  items.value = items.value.filter((it) => it.id !== id)
  total.value = Math.max(0, total.value - 1)
  if (!items.value.length && page.value > 1) page.value--
  emit('changed')
}

// 核对全部暂存的来源。点击“全部重试”只查询，不使用暂存行 ID 发起付费操作。
async function retryAll() {
  if (!props.show || !total.value || checking.value || loading.value || isRunning.value) return
  const request = version
  checking.value = true
  try {
    const data = await api.get<{jobs:RetrySource[]; unassigned:number}>(
      `/api/current/texts/${props.contentType}/failed-batches/tasks`)
    if (request !== version) return
    choices.value = data.jobs.filter(job => job.remaining > 0 && job.kind.endsWith('.' + props.contentType)
      && jobReissue(job.kind,api.post,job))
    unassigned.value = data.unassigned
  } catch (e) {
    if (request === version) toastError(message,e)
  } finally {
    if (request === version) checking.value = false
  }
}

async function retrySelected() {
  const job = selected.value
  if (!props.show || !job || !choices.value?.includes(job) || isRunning.value) return
  const resume = jobReissue(job.kind, api.post, job)
  if (!resume) return
  const request = version
  closeChoices()
  await runJob(async () => {
    const result = await resume() as {job_id:string|null; message?:string}
    if (!result.job_id && request === version) { await load(); emit('changed') }
    return result
  }, async () => {
    if (request === version) { await load(); emit('changed') }
  })
}

// ---- 单句 AI 翻译 ----
async function translateOne(it: FailedItem) {
  if (it.edited || clearing.value || adopting.value || loading.value || !items.value.includes(it) || savingIds.value.has(it.id) || translatingIds.value.has(it.id)) return
  const request = version
  translatingIds.value.add(it.id)
  try {
    await api.post(`/api/current/texts/${props.contentType}/${it.id}/translate`)
    if (request === version) onItemDone(it.id)
  } catch (e) {
    if (request === version) toastError(message, e)
  } finally {
    translatingIds.value.delete(it.id)
  }
}

// ---- 采用译文（显式确认才落库；Enter 同效） ----
async function commitEdit(it: FailedItem, draft = it.draft) {
  const value = draft.trim()
  if (!value || clearing.value || loading.value || !items.value.includes(it) || draft !== it.draft ||
    savingIds.value.has(it.id) || translatingIds.value.has(it.id)) return
  const request = version
  savingIds.value.add(it.id)
  try {
    await patchText(props.contentType, it, value)
    if (request !== version || draft !== it.draft) return
    toastOk(message, tr('已保存'))
    onItemDone(it.id)
  } catch (e) {
    if (request === version) toastError(message, e)
  } finally {
    savingIds.value.delete(it.id)
  }
}

function acceptOnEnter(event: KeyboardEvent, it: FailedItem) {
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  void commitEdit(it)
}

/** 可采用的条数（译文框非空），用于「全部采用」按钮 */
function adoptableCount(): number {
  return items.value.filter((it) => it.draft.trim()).length
}

// ---- 采用本页：把当前页非空译文框的内容落库（逐条复用采用逻辑） ----
// 清空暂存由后端全量处理；采用是逐条 PATCH，只作用于当前页
async function adoptAll() {
  if (writing.value || loading.value) return
  const request = version
  const entries = items.value.map(it => ({ it, draft: it.draft }))
  adopting.value = true
  try {
    for (const { it, draft } of entries) {
      if (request !== version) return
      await commitEdit(it, draft)
    }
  } finally {
    adopting.value = false
  }
}

// ---- 清空暂存 ----
async function clearAll() {
  if (!props.show || writing.value || loading.value || !total.value) return
  clearing.value = true
  const request = version
  try {
    await api.del(`/api/current/texts/${props.contentType}/failed-batches`)
    if (request !== version) return
    items.value = []
    detached.value = []
    total.value = 0
    emit('changed')
    toastOk(message, tr('暂存已清空，条目保持未翻译'))
  } catch (e) {
    if (request === version) toastError(message, e)
  } finally { clearing.value = false }
}
</script>

<template>
  <review-modal refreshable :refresh-disabled="writing || loading" @refresh="load"
    kind="revision" :show="show" :title="tr('翻译失败的条目')" :block-escape="!!choices"
    @close="emit('update:show', false)">
    <n-text depth="3" style="font-size: 12px; display: block; margin-bottom: 10px">
      {{ tr('以下条目在批次翻译中未译出（模型未返回或译文存疑）。AI 曾返回的译文已填进译文框， 可直接修改，点击「采用」或按回车后保存，不会自动保存。 直接关闭则保持未翻译，下次「全部翻译」会重新拾起。') }}
    </n-text>

    <n-space align="center" style="margin-bottom: 10px" wrap>
      <n-button size="small" type="primary" :loading="checking"
                :disabled="total === 0 || loading || isRunning || writing" @click="retryAll">
        {{ tr('全部重试（') }}{{ total }} {{ tr('条）') }}
      </n-button>
      <n-button size="small" type="primary" secondary :loading="adopting" :disabled="writing || loading || adoptableCount() === 0" @click="adoptAll">
        {{ tr('采用本页（') }}{{ adoptableCount() }} {{ tr('条）') }}
      </n-button>
      <PersistentConfirm @positive-click="clearAll">
        <template #trigger>
          <n-button size="small" quaternary :disabled="writing || loading || total === 0">{{ tr('清空暂存') }}</n-button>
        </template>
        {{ tr('清空后这些条目保持未翻译，可被下次「全部翻译」重新拾起。确定清空？') }}
      </PersistentConfirm>
    </n-space>

    <review-modal kind="preview" :show="!!choices" :title="tr('失败条目重试')" @close="closeChoices">
      <n-space vertical>
        <n-text>{{ tr('请从原任务恢复未完成条目') }}</n-text>
        <n-text v-if="unassigned || !choices?.length" type="warning">
          {{ tr('无法核实原范围，请打开页面重新选择。') }}
          <template v-if="unassigned">（{{ unassigned }} {{ tr('条') }}）</template>
        </n-text>
        <div class="modal-scroll">
          <n-button v-for="job in choices" :key="job.id" block secondary
                    :aria-pressed="selected?.id === job.id" :type="selected?.id === job.id ? 'primary' : 'default'"
                    style="height:auto; padding:10px; margin-bottom:6px" @click="selected = job">
            <span style="white-space:normal; overflow-wrap:anywhere">
              {{ job.label }} · {{ job.created_at }} · #{{ job.id }} · {{ job.remaining }} {{ tr('条') }}
            </span>
          </n-button>
        </div>
        <n-text v-if="selected">{{ tr('重试未完成条目') }} · #{{ selected.id }} · {{ selected.remaining }} {{ tr('条') }}</n-text>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button @click="closeChoices">{{ tr('取消') }}</n-button>
          <n-button type="primary" :disabled="!selected || isRunning" @click="retrySelected">{{ tr('重试未完成条目') }}</n-button>
        </n-space>
      </template>
    </review-modal>
    <n-empty v-if="!loading && total === 0" :description="tr('没有翻译失败的条目')" />

    <div class="revision-list">
      <details v-if="detached.length" open style="margin-bottom: 10px">
        <summary>{{ tr('未保存') }} · {{ tr('草稿') }} · {{ tr('差异对照') }} ({{ detached.length }})</summary>
        <div v-for="row in detached" :key="draftKey(row)"
             style="white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; margin-top: 8px">
          <div>#{{ row.id }} · {{ row.tl_language }} {{ row.original_text }}</div>
          <div>{{ tr('草稿') }} · {{ row.draft }}</div>
        </div>
      </details>
      <div v-for="it in items" :key="it.id" class="revision-row">
        <n-space align="center" justify="space-between" wrap style="margin-bottom: 4px">
          <n-space align="center">
            <n-text depth="3" style="font-size: 12px">#{{ it.id }}</n-text>
            <n-tag v-if="it.character" size="small" type="info">{{ it.character }}</n-tag>
            <n-tag size="small" type="warning">{{ it.reason }}</n-tag>
          </n-space>
        </n-space>
        <div style="font-size: 13px; white-space: pre-wrap">{{ it.original_text }}</div>
        <revision-field
          :value="it.draft" :input-props="{ 'aria-label': tr('修订译文') + ' #' + it.id }"
          @update:value="value => { it.draft = value; it.edited = value !== (it.rejected || '') }"
          :placeholder="it.rejected ? tr('AI 译文（未通过校验），可直接修改') : tr('输入译文')"
          :disabled="adopting || clearing || savingIds.has(it.id) || translatingIds.has(it.id)"
          @keydown.enter="acceptOnEnter($event, it)"
        >
          <n-button
            size="small"
            :disabled="it.edited || clearing || adopting || loading || savingIds.has(it.id)" :loading="translatingIds.has(it.id)" @click="translateOne(it)"
          >{{ tr('AI翻译') }}</n-button>
          <n-button
            size="small" type="primary" :disabled="adopting || clearing || loading || translatingIds.has(it.id) || !it.draft.trim()"
            :loading="savingIds.has(it.id)" @click="commitEdit(it)"
          >{{ tr('采用') }}</n-button>
        </revision-field>
      </div>
    </div>
    <template v-if="total > PAGE_SIZE" #footer>
      <n-pagination v-model:page="page" :disabled="writing || loading" :item-count="total" :page-size="PAGE_SIZE"
        size="small" style="justify-content:center" />
    </template>
  </review-modal>
</template>
