<script setup lang="ts">
import { tr } from '../i18n'
/** 跨项目导入已翻译文段：选源项目 → 分组预览（直接导入/冲突对比/疑似匹配）→ 落库
 *
 * 冲突（双方译文不同）逐条对比选择 + 批量操作；模糊匹配（相似但差距较大）
 * 一律人工确认，默认不导入。两段式：apply 带预览 digest，数据变化需重预览。
 */
import { computed, h, reactive, ref, watch } from 'vue'
import {
  NButton, NCheckbox, NCheckboxGroup, NDataTable, NEmpty, NModal, NRadioButton,
  NRadioGroup, NSelect, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import { useSessionStore } from '../stores/session'

type ImportType = 'dialogue' | 'ui' | 'names'

const props = defineProps<{
  show: boolean
  presetTypes: ImportType[]
}>()
const emit = defineEmits<{ 'update:show': [boolean]; imported: [] }>()

const message = useMessage()
const session = useSessionStore()

const TYPE_LABELS: Record<ImportType, string> = {
  get dialogue() { return tr('对话') },
  get ui() { return tr('UI 字符串') },
  get names() { return tr('人名') },
}

interface PreviewRow {
  type: ImportType
  key: number
  original: string
  source_original: string
  current: string
  incoming: string
  score: number
  kind: string
}

interface TargetInfo {
  locale: string
  name: string
  native: string
  layer: string
  directory: string
  rtl?: boolean
}

interface SourceProjectOption {
  label: string
  value: string
  disabled?: boolean
}

const step = ref<1 | 2>(1)
const projects = ref<SourceProjectOption[]>([])
const currentTarget = ref<TargetInfo | null>(null)
const previewTarget = ref<TargetInfo | null>(null)
const source = ref('')
const types = ref<ImportType[]>([])
const loading = ref(false)
const digest = ref('')
const direct = ref<PreviewRow[]>([])
const conflict = ref<PreviewRow[]>([])
const review = ref<PreviewRow[]>([])
const same = ref<Record<string, number>>({})
// 选择状态：direct/review 用勾选；conflict 用 'source' | 'keep'
const picked = reactive<Record<string, boolean>>({})
const conflictChoice = reactive<Record<string, 'source' | 'keep'>>({})

const keyOf = (r: PreviewRow) => `${r.type}:${r.key}`

let generation = 0
watch(() => [props.show, session.currentProject], async () => {
  const current = ++generation
  loading.value = false
  projects.value = []
  if (!props.show) return
  step.value = 1
  source.value = ''
  types.value = [...props.presetTypes]
  digest.value = ''
  currentTarget.value = null
  previewTarget.value = null
  direct.value = conflict.value = review.value = []
  same.value = {}
  try {
    const data = await api.get<{
      projects: Array<{
        name: string
        target_locale?: string
        target_name?: string
        compatible?: boolean
        target_error?: string
      }>
      current_target?: TargetInfo
    }>('/api/current/import/from-projects')
    if (current !== generation) return
    currentTarget.value = data.current_target || null
    projects.value = data.projects.map((p) => {
      const targetText = p.target_name && p.target_locale
        ? `${p.target_name} · ${p.target_locale}`
        : (p.target_error ? tr('目标语言异常') : '')
      const incompatible = p.compatible === false
      const suffix = targetText
        ? `（${targetText}${incompatible ? '，不兼容' : ''}）`
        : ''
      return {
        label: `${p.name}${suffix}`,
        value: p.name,
        disabled: incompatible,
      }
    })
  } catch (e) {
    if (current === generation) toastError(message, e)
  }
}, { immediate: true })

function close() {
  if (!loading.value) emit('update:show', false)
}

async function preview() {
  if (loading.value || !props.show) return
  const current = generation
  if (!source.value) {
    message.warning(tr('请选择源项目'))
    return
  }
  if (!types.value.length) {
    message.warning(tr('请选择内容类型'))
    return
  }
  loading.value = true
  try {
    const data = await api.post<{
      direct: PreviewRow[]; conflict: PreviewRow[]; review: PreviewRow[]
      same: Record<string, number>; digest: string
      target?: TargetInfo
    }>('/api/current/import/from-project/preview', {
      source_project: source.value, types: types.value,
    })
    if (current !== generation) return
    direct.value = data.direct
    conflict.value = data.conflict
    review.value = data.review
    same.value = data.same || {}
    digest.value = data.digest
    previewTarget.value = data.target || currentTarget.value
    for (const r of direct.value) picked[keyOf(r)] = true       // 默认导入
    for (const r of review.value) picked[keyOf(r)] = false      // 疑似默认不导
    for (const r of conflict.value) conflictChoice[keyOf(r)] = 'keep'
    step.value = 2
  } catch (e) {
    if (current === generation) toastError(message, e)
  } finally {
    if (current === generation) loading.value = false
  }
}

const selectedCount = computed(() =>
  direct.value.filter((r) => picked[keyOf(r)]).length
  + review.value.filter((r) => picked[keyOf(r)]).length
  + conflict.value.filter((r) => conflictChoice[keyOf(r)] === 'source').length)

function batchDirect(v: boolean) {
  for (const r of direct.value) picked[keyOf(r)] = v
}
function batchConflict(v: 'source' | 'keep') {
  for (const r of conflict.value) conflictChoice[keyOf(r)] = v
}
function batchReview(v: boolean, minScore = 0) {
  for (const r of review.value) {
    picked[keyOf(r)] = v && r.score >= minScore
  }
}

async function apply() {
  if (loading.value || !props.show || step.value !== 2 || !digest.value) return
  const current = generation
  const selections = [
    ...direct.value.filter((r) => picked[keyOf(r)]),
    ...review.value.filter((r) => picked[keyOf(r)]),
    ...conflict.value.filter((r) => conflictChoice[keyOf(r)] === 'source'),
  ].map((r) => ({ type: r.type, key: r.key }))
  if (!selections.length) {
    message.warning(tr('没有选择任何条目'))
    return
  }
  loading.value = true
  try {
    const data = await api.post<{ counts: Record<string, number> }>(
      '/api/current/import/from-project/apply', {
        source_project: source.value, types: types.value,
        expected_digest: digest.value, selections,
      })
    if (current !== generation) return
    const n = Object.values(data.counts).reduce((a, b) => a + b, 0)
    toastOk(message, `${tr('已导入 ')}${n}${tr(' 条译文')}`)
    emit('update:show', false)
    emit('imported')
    await session.refresh()
  } catch (e) {
    if (current === generation) toastError(message, e)
  } finally {
    if (current === generation) loading.value = false
  }
}

const conflictColumns = computed<DataTableColumns<PreviewRow>>(() => [
  { get title() { return tr('原文') }, key: 'original', ellipsis: { tooltip: true },
    render: (r) => h('span', { style: 'white-space: pre-wrap' }, r.original) },
  { get title() { return tr('当前译文') }, key: 'current', ellipsis: { tooltip: true } },
  { title: `${tr('源项目译文（')}${source.value}）`, key: 'incoming', ellipsis: { tooltip: true } },
  {
    get title() { return tr('采用') }, key: 'choice', width: 190,
    render: (r) => h(NRadioGroup, {
      value: conflictChoice[keyOf(r)], disabled: loading.value,
      'onUpdate:value': (v: 'source' | 'keep') => { conflictChoice[keyOf(r)] = v },
    }, () => [
      h(NRadioButton, { value: 'source' }, () => tr('用源')),
      h(NRadioButton, { value: 'keep' }, () => tr('保留当前')),
    ]),
  },
])
</script>

<template>
  <n-modal class="rt-modal-panel rt-form-modal" :show="props.show" preset="card" :title="tr('从其他项目导入译文')"
           :closable="!loading" :close-on-esc="!loading" :mask-closable="false"
           @update:show="(v: boolean) => !v && close()">
    <div class="modal-scroll">
    <!-- 第一步：选源 -->
    <n-space v-if="step === 1" vertical>
      <n-space v-if="currentTarget" align="center">
        <n-text>{{ tr('当前目标') }}</n-text>
        <n-tag size="small" type="info">
          {{ currentTarget.name }}（{{ currentTarget.locale }}）
        </n-tag>
        <n-text depth="3" style="font-size: 12px">
          {{ tr('仅可从同目标语言项目导入，异目标（含简繁）已禁用') }}
        </n-text>
      </n-space>
      <n-space align="center">
        <n-text>{{ tr('源项目') }}</n-text>
        <n-select v-model:value="source" :disabled="loading" style="width: min(360px, 78vw)"
                  :options="projects" :placeholder="tr('选择要复用译文的项目')" />
      </n-space>
      <n-space align="center">
        <n-text>{{ tr('内容类型') }}</n-text>
        <n-checkbox-group v-model:value="types" :disabled="loading">
          <n-space>
            <n-checkbox v-for="(label, t) in TYPE_LABELS" :key="t"
                        :value="t" :label="label" />
          </n-space>
        </n-checkbox-group>
      </n-space>
      <n-text depth="3" style="font-size: 12px">
        {{ tr('按原文匹配复用源项目的已翻译条目（术语表不在范围内）。 匹配时忽略标记、变量名与空格的差异；相似但无法确定的条目归入疑似匹配，由人工筛选。') }}
      </n-text>
    </n-space>

    <!-- 第二步：分组预览 -->
    <n-space v-else vertical>
      <n-space align="center">
        <n-tag v-if="previewTarget" size="small" type="info">
          {{ previewTarget.name }}（{{ previewTarget.locale }}）
        </n-tag>
        <n-tag size="small" type="success">{{ tr('可直接导入') }} {{ direct.length }}</n-tag>
        <n-tag size="small" type="warning">{{ tr('冲突') }} {{ conflict.length }}</n-tag>
        <n-tag size="small">{{ tr('疑似匹配') }} {{ review.length }}</n-tag>
        <n-text depth="3" style="font-size: 12px">
          {{ tr('相同跳过') }} {{ Object.values(same).reduce((a, b) => a + b, 0) }} {{ tr('条 · 已选') }} {{ selectedCount }} {{ tr('条') }}
        </n-text>
      </n-space>

      <template v-if="direct.length">
        <n-space align="center">
          <n-text strong>{{ tr('可直接导入（当前未译）') }}</n-text>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchDirect(true)">{{ tr('全选') }}</n-button>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchDirect(false)">{{ tr('全不选') }}</n-button>
        </n-space>
        <div v-for="r in direct" :key="keyOf(r)" class="row">
          <n-checkbox v-model:checked="picked[keyOf(r)]" :aria-label="tr('选择') + ' ' + r.original" :disabled="loading" />
          <span class="orig">{{ r.original }}</span>
          <span class="inc">→ {{ r.incoming }}</span>
        </div>
      </template>

      <template v-if="conflict.length">
        <n-space align="center">
          <n-text strong>{{ tr('冲突对比（双方译文不同，默认保留当前）') }}</n-text>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchConflict('source')">{{ tr('全部用源') }}</n-button>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchConflict('keep')">{{ tr('全部保留当前') }}</n-button>
        </n-space>
        <n-data-table size="small" :columns="conflictColumns" :data="conflict"
                      :row-key="(r: PreviewRow) => keyOf(r)" :max-height="240" />
      </template>

      <template v-if="review.length">
        <n-space align="center">
          <n-text strong>{{ tr('疑似匹配（相似但差距较大，请逐条确认）') }}</n-text>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchReview(true, 0.9)">{{ tr('≥90% 全部导入') }}</n-button>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchReview(true)">{{ tr('全部导入') }}</n-button>
          <n-button size="tiny" quaternary :disabled="loading" @click="batchReview(false)">{{ tr('全部不导') }}</n-button>
        </n-space>
        <div v-for="r in review" :key="keyOf(r)" class="row">
          <n-checkbox v-model:checked="picked[keyOf(r)]" :aria-label="tr('选择') + ' ' + r.original" :disabled="loading" />
          <n-tag size="tiny" style="margin: 0 6px">{{ (r.score * 100).toFixed(0) }}%</n-tag>
          <div style="min-width: 0">
            <div class="orig">{{ r.original }}</div>
            <div class="orig">{{ r.source_original }}</div>
            <div class="inc">→ {{ r.incoming }}</div>
          </div>
        </div>
      </template>

      <n-empty v-if="!direct.length && !conflict.length && !review.length"
               :description="tr('没有可导入的条目')" />
    </n-space>
    </div>

    <template #footer>
      <n-space v-if="step === 1" justify="end">
        <n-button :disabled="loading" @click="close">{{ tr('取消') }}</n-button>
        <n-button type="primary" :loading="loading" @click="preview">{{ tr('预览') }}</n-button>
      </n-space>
      <n-space v-else justify="end">
        <n-button :disabled="loading" @click="step = 1">{{ tr('返回') }}</n-button>
        <n-button type="primary" :loading="loading" :disabled="!selectedCount || !digest"
                  @click="apply">
          {{ tr('导入') }} {{ selectedCount }} {{ tr('条') }}
        </n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<style scoped>
.row {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  padding: 3px 0;
  font-size: 12px;
}
.orig {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  flex: 1;
  min-width: 0;
}
.inc {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  flex: 1;
  min-width: 0;
  opacity: 0.85;
}
</style>
