<script setup lang="ts">
import { tr } from '../i18n'
import NameHighlight from './NameHighlight.vue'
import { buildRowHighlights, type HighlightableRow } from '../lib/nameHighlights'
import { computed, ref } from 'vue'
import { NAlert, NButton, NCheckbox, NModal, NTag, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import type { useJobTask } from '../composables/useJobTask'

type Batch = { batch_id: string; created_at: string; status: string; conflict_count: number }
const history = ref<Batch[]>([])
type Advice = {
  id: string
  stale: boolean
  item: {
    kind: string
    action: string
    reason: string
    confidence: string
    applicable: boolean
    label?: string
    title?: string
    word?: string
    name?: string
    evidence?: { rows: HighlightableRow[]; row_count: number; impact?: number }
    payload?: Record<string, unknown>
  }
}
const props = defineProps<{ disabled: boolean; runJob: ReturnType<typeof useJobTask>['runJob'] }>()
const emit = defineEmits<{changed: []}>()
const visible = ref(false)
const busy = ref(false)
const list = ref<Advice[]>([])
const highlights = new WeakMap<HighlightableRow, ReturnType<typeof buildRowHighlights>>()
function evidenceHighlights(sample: HighlightableRow) {
  let spans = highlights.get(sample)
  if (!spans) {
    spans = buildRowHighlights(sample, { targetMode: 'raw' })
    highlights.set(sample, spans)
  }
  return spans
}
const selected = ref<string[]>([])
const batch = ref('')
const message = useMessage()
const actions: Record<string, string> = {
  add_character: '添加角色', dismiss: '标为非人名', to_glossary: '转为术语候选', add_alias: '添加别名',
  set_policy: '调整正文关联', set_identity_group: '同一角色共用译名', mark_distinct: '按不同角色处理',
  set_shared_dynamic_spelling: '共用动态名字', speaker_only: '正文不关联', proper: '优先按人名识别', review: '逐句确认',
  skip: '留待判断', manual: '逐句确认', auto: '自动判断', ignore: '正文不关联',
}
function title(a: Advice['item']) {
  return a.title || a.label || a.word || a.name || '角色建议'
}
const chosen = computed(() => list.value.filter(r => selected.value.includes(r.id)))
function usable(row: Advice) {
  return !row.stale && row.item.applicable
}
async function load() {
  busy.value = true
  selected.value = []
  try {
    const result = await api.get<{items:Advice[]; batches:Batch[]}>('/api/current/review/advice')
    list.value = result.items
    history.value = result.batches
    visible.value = true
  } catch (e) { toastError(message, e) }
  finally { busy.value = false }
}
async function resolve(dismiss: boolean) {
  busy.value = true
  try {
    const result = await api.post<{applied:number; skipped:number; batch_id:string}>('/api/current/review/advice', {ids:selected.value, dismiss})
    if (!dismiss) {
      if (result.applied) batch.value = result.batch_id
      message.info(`${tr('已应用 ')}${result.applied}${tr(' 项，跳过 ')}${result.skipped}${tr(' 项')}`)
      emit('changed')
    }
    await load()
  } catch (e) { toastError(message, e) }
  finally { busy.value = false }
}
async function undo() {
  busy.value = true
  try {
    await props.runJob(() => api.post('/api/current/review/undo', {batch_id:batch.value}), (status,result) => {
      if (status !== 'succeeded') return
      message.info(`${tr('已还原 ')}${result?.restored ?? 0}${tr(' 项，保留冲突 ')}${result?.conflicts ?? 0}${tr(' 项')}`)
      batch.value = ''
      emit('changed')
      void load()
    }, { customSuccess: true })
  } finally { busy.value = false }
}
</script>
<template>
  <n-button size="small" :loading="busy && !visible" :disabled="disabled || busy" @click="load">{{ tr('待确认建议') }}</n-button>
  <n-modal :mask-closable="false" v-model:show="visible" preset="card" :title="tr('角色与新名建议')" style="width:min(780px,95vw)">
    <n-alert type="warning">{{ tr('确认后会修改整个项目的角色或称呼规则，可能影响原先勾选范围外的句子。已过期或依据不足的建议请重新核对。') }}</n-alert>
    <div class="advice-list">
      <details v-if="history.length">
        <summary>{{ tr('最近可撤销批次（') }}{{ history.length }}）</summary>
        <article v-for="record in history" :key="record.batch_id">
          {{ new Date(record.created_at).toLocaleString() }} · {{ record.batch_id.slice(0,8) }}
          <span v-if="record.conflict_count">{{ tr('保留') }} {{ record.conflict_count }} {{ tr('项冲突') }}</span>
          <n-button size="small" :disabled="busy || disabled" @click="batch=record.batch_id; undo()">{{ tr('撤销该批次') }}</n-button>
        </article>
      </details>
      <p v-if="!list.length">{{ tr('暂无待确认建议') }}</p>
      <article v-for="row in list" :key="row.id">
        <n-checkbox :checked="selected.includes(row.id)" :disabled="busy"
          @update:checked="v => selected = v ? [...selected, row.id] : selected.filter(id => id !== row.id)">
          <b>{{ title(row.item) }}</b> · {{ actions[String(row.item.payload?.mode)] || actions[row.item.action] || row.item.action }}
        </n-checkbox>
        <n-tag v-if="!usable(row)" size="small">{{ row.stale ? tr('已过期') : tr('需人工判断') }}</n-tag>
        <p>{{ row.item.reason }}</p>
        <details>
          <summary>{{ tr('查看依据 · 范围内') }} {{ row.item.evidence?.row_count ?? 0 }} {{ tr('行') }}
            <span v-if="row.item.evidence?.impact != null"> {{ tr('· 全项目涉及') }} {{ row.item.evidence.impact }} {{ tr('行') }}</span>
          </summary>
          <div v-for="sample in row.item.evidence?.rows" :key="sample.key">
            <p><NameHighlight :text="sample.original" :spans="evidenceHighlights(sample).source" /></p>
            <p v-if="sample.raw"><NameHighlight :text="sample.raw" :spans="evidenceHighlights(sample).target" /></p>
          </div>
          <pre>{{ JSON.stringify(row.item.payload,null,2) }}</pre>
        </details>
      </article>
    </div>
    <template #footer>
      <div class="advice-actions">
        <n-button v-if="batch" :disabled="busy || disabled" @click="undo">{{ tr('撤销上次应用') }}</n-button>
        <n-button :disabled="!selected.length || busy || disabled" @click="resolve(true)">{{ tr('移除建议') }}</n-button>
        <n-button type="primary" :disabled="!selected.length || busy || disabled || !chosen.every(usable)" @click="resolve(false)">{{ tr('确认并应用到全项目（') }}{{ selected.length }}）</n-button>
      </div>
    </template>
  </n-modal>
</template>
<style scoped>
.advice-list { max-height: 55vh; overflow:auto; }
article { padding:14px 4px; border-bottom:1px solid var(--rt-border); }
p { margin:6px 0; }
pre { white-space:pre-wrap; overflow-wrap:anywhere; }
.advice-actions { display:flex; flex-wrap:wrap; gap:8px; justify-content:flex-end; }
</style>
