<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NButton } from 'naive-ui'
import { api, ApiError } from '../api/client'
import { tr } from '../i18n'
import { localTime } from '../lib/usage'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import Pager from './Pager.vue'

defineProps<{ models?: string[] }>()

interface Rates { concurrency: number, rpm: number, tpm: number }
interface Limit extends Rates { scope: 'model' | 'group', key: string, input_cap?: number | null }
interface Budget {
  scope: 'global' | 'group' | 'project' | 'job'
  key: string
  period: 'day' | 'month' | 'all'
  mode: 'strict' | 'warn'
  currency: string
  utc_offset: number
  limit: string
}
interface Policy extends Rates {
  version: number
  groups: Record<string, string>
  limits: Limit[]
  budgets: (Budget & { remaining?: string | null, warning?: boolean })[]
  active: number
  waiting: number
  blocked: boolean
}
interface Entry {
  send_id: string
  ts: string
  config: string
  model: string
  job_id: string
  reserved: string | null
  actual: string | null
  currency: string
  version: number
  status: string
  overrun: boolean
}
interface Ledger { items: Entry[], page: number, total: number, size: number }

const endpoint = '/api/quota/policies'
const amount = (v: string) => /^\d{1,18}(\.\d{1,18})?$/.test(v.trim())
const currency = (v: string) => /^[A-Z]{3}$/.test(v.trim().toUpperCase())
const integer = (v: number, min: number, max: number) => Number.isInteger(v) && v >= min && v <= max
const rates = [
  { key: 'concurrency', min: 1, max: 512 },
  { key: 'rpm', min: 0, max: 1_000_000 },
  { key: 'tpm', min: 0, max: 1_000_000_000_000 },
] as const
const offsets = Array.from({ length: 105 }, (_, i) => {
  const value = i * 15 - 720
  const clock = new Date(Math.abs(value) * 60000).toISOString().slice(11, 16)
  return { value, label: 'UTC' + (value < 0 ? '−' : '+') + clock }
})
const daily = (b: Budget) => b.scope === 'global' && b.period === 'day'
// GET 含有余额、预警和实时计数，PUT 只接受策略字段。
function writable({ scope, key, period, currency, mode, utc_offset, limit }: Budget): Budget {
  return { scope, key, period, currency, mode, utc_offset, limit }
}
function edit(p: Policy) {
  const { concurrency, rpm, tpm } = p
  return {
    concurrency, rpm, tpm,
    days: p.budgets.flatMap((b, id) => daily(b) ? [{ ...writable(b), id }] : []),
    caps: p.limits.flatMap((l, id) => l.scope === 'model' && l.input_cap != null
      ? [{ key: l.key, cap: l.input_cap, id }] : []),
  }
}
const policy = shallowRef<Policy>()
type Form = ReturnType<typeof edit>
const resource = 'usage.quota'
let restore = readDraft<{ version: number; form: Form }>(resource)
let baseVersion = 0
let disposed = false
const draft = ref<Form>()
const original = ref('')
const edited = computed(() => !!draft.value && JSON.stringify(draft.value) !== original.value)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const conflict = ref(false)
const saved = ref(false)
const reviewing = ref(false)
let nextId = -1
// 编辑字段均来自 edit()，不保存整份策略、账本、核实依据或重试键。
watch(draft, form => {
  if (loading.value || saving.value || !form || disposed) return
  if (edited.value || conflict.value) {
    writeDraft(resource, { version: baseVersion, form: JSON.parse(JSON.stringify(form)) }, true)
  } else clearDraft()
}, { deep: true, flush: 'sync' })
function clearDraft() {
  if (readDraft(resource)) writeDraft(resource, null, false)
}
function addDay() {
  draft.value!.days.push({ id: nextId--, scope: 'global', key: '', period: 'day', currency: '',
    limit: '', mode: 'warn', utc_offset: -new Date().getTimezoneOffset() })
}
function addCap() {
  draft.value!.caps.push({ id: nextId--, key: '', cap: 0 })
}
function reset(p: Policy) {
  policy.value = p
  baseVersion = p.version
  const form = edit(p)
  original.value = JSON.stringify(form)
  conflict.value = saved.value = false
  draft.value = form
  error.value = ''
}
async function load(discard = false) {
  if (loading.value || saving.value) return
  loading.value = true
  error.value = ''
  try {
    const latest = await api.get<Policy>(endpoint)
    if (disposed) return
    if (restore) {
      reset(latest)
      baseVersion = restore.version
      conflict.value = latest.version !== baseVersion
      draft.value = restore.form
      nextId = Math.min(0, ...restore.form.days.map(d => d.id), ...restore.form.caps.map(c => c.id)) - 1
      restore = undefined
    } else if (discard || (!edited.value && !conflict.value)) {
      reset(latest)
      if (discard) clearDraft()
    } else if (latest.version !== baseVersion) conflict.value = true
    else policy.value = latest
  } catch (e) {
    error.value = String(e)
  } finally {
    loading.value = false
  }
}
function payload(p: Policy, d: ReturnType<typeof edit>) {
  const { concurrency, rpm, tpm } = d
  // 以原索引保留其他作用域、周期及顺序。修改币种不迁移任何费用。
  const byIndex = new Map(d.days.map(b => [b.id, b]))
  const budgets = p.budgets.flatMap((b, i) => {
    if (!daily(b)) return [writable(b)]
    const row = byIndex.get(i)
    return row ? [writable(row)] : []
  })
  for (const b of d.days) if (b.id < 0) budgets.push(writable(b))
  for (const b of budgets) if (daily(b)) b.currency = b.currency.trim().toUpperCase()
  // 一个模型共用一条限速规则。清除上界时保留已配置的并发、RPM、TPM。
  const caps = new Map(d.caps.map(c => [c.key.trim(), c.cap]))
  const limits = p.limits.map(l => {
    if (l.scope !== 'model' || (!caps.has(l.key) && l.input_cap == null)) return l
    const input_cap = caps.get(l.key) ?? null
    caps.delete(l.key)
    return { ...l, input_cap }
  })
  for (const [key, input_cap] of caps) {
    limits.push({ scope: 'model', key, input_cap, concurrency: 0, rpm: 0, tpm: 0 })
  }
  return { version: p.version, groups: p.groups, concurrency, rpm, tpm, budgets, limits }
}
const duplicate = (items: string[]) => new Set(items).size !== items.length
const invalid = computed(() => {
  const d = draft.value
  if (!d || !policy.value) return true
  const { limits, budgets } = payload(policy.value, d)
  return limits.length > 256 || budgets.length > 256
    || rates.some(f => !integer(d[f.key], f.min, f.max))
    || d.days.some(b => !currency(b.currency) || !amount(b.limit))
    || d.caps.some(c => !c.key.trim() || !integer(c.cap, 1, 100_000_000))
    || duplicate(d.days.map(b => b.currency.trim().toUpperCase()))
    || duplicate(d.caps.map(c => c.key.trim()))
})
async function save() {
  if (saving.value || loading.value || conflict.value || !edited.value || invalid.value) return
  saving.value = true
  error.value = ''
  try {
    const result = await api.put<Policy>(endpoint, payload(policy.value!, draft.value!))
    if (disposed) return
    reset(result)
    clearDraft()
    saved.value = true
  } catch (e) {
    conflict.value = e instanceof ApiError && e.status === 409
    if (!conflict.value) error.value = String(e)
  } finally {
    saving.value = false
  }
}

const status = ref<'pending' | 'settled'>('pending')
const ledger = shallowRef<Ledger>()
const reading = ref(false)
const ledgerError = ref('')
const confirmed = ref(false)
const correction = ref<{ row: Entry, actual: string, currency: string, evidence: string }>()
const dirty = computed(() => edited.value || conflict.value || !!correction.value)
defineExpose({ dirty, saving })

// 核账输入仅存在当前窗口，须先获得明确放弃许可，再交由外壳检查其余草稿。
watch(correction, (value, _, cleanup) => {
  if (!value) return
  function protect(event: BeforeUnloadEvent) {
    event.preventDefault()
    event.returnValue = true
  }
  function confirmClose(event: Event) {
    if (saving.value || !window.confirm(tr('放弃未保存的修改？'))) event.stopImmediatePropagation()
  }
  window.addEventListener('beforeunload', protect)
  window.addEventListener('rt-window-closing', confirmClose, true)
  cleanup(() => {
    window.removeEventListener('beforeunload', protect)
    window.removeEventListener('rt-window-closing', confirmClose, true)
  })
}, { flush: 'sync' })

let sequence = 0
async function list(page = 1) {
  if (correction.value || saving.value) return
  const seq = ++sequence
  reading.value = true
  ledgerError.value = ''
  try {
    const data = await api.get<Ledger>('/api/quota/ledger?status=' + status.value + '&page=' + page + '&size=10')
    if (seq !== sequence) return
    const last = Math.max(1, Math.ceil(data.total / data.size))
    if (page > last) return void list(last)
    ledger.value = data
  } catch (e) {
    if (seq === sequence) ledgerError.value = String(e)
  } finally {
    if (seq === sequence) reading.value = false
  }
}
function filter(value: 'pending' | 'settled') {
  if (saving.value || correction.value) return
  reviewing.value = true
  status.value = value
  ledger.value = undefined
  confirmed.value = false
  void list()
}
const actualInput = ref<HTMLInputElement>()
async function select(row?: Entry) {
  if (saving.value || reading.value) return
  retry = undefined
  correction.value = row && { row, actual: '', currency: row.currency, evidence: '' }
  ledgerError.value = ''
  confirmed.value = false
  await nextTick()
  actualInput.value?.focus()
}
const ready = computed(() => {
  const c = correction.value
  return c && amount(c.actual) && currency(c.currency) && !!c.evidence.trim()
})
// 仅对同一笔、同一版本、相同内容的手动重试复用提交键；不持久化核实依据。
let retry: { body: string, key: string } | undefined
async function reconcile() {
  const c = correction.value
  if (!c || !ready.value || saving.value || loading.value) return
  const path = '/api/quota/ledger/' + encodeURIComponent(c.row.send_id) + '/reconcile'
  const values = { version: c.row.version, actual: c.actual.trim(),
    currency: c.currency.trim().toUpperCase(), evidence: c.evidence.trim() }
  const page = currentPage.value
  const body = path + JSON.stringify(values)
  saving.value = true
  ledgerError.value = ''
  try {
    if (retry?.body !== body) retry = { body, key: crypto.randomUUID() }
    await api.post<Entry>(path, { ...values, idempotency_key: retry.key })
    retry = undefined
    correction.value = undefined
    confirmed.value = true
    ledger.value = undefined
  } catch (e) {
    ledgerError.value = String(e)
    return
  } finally {
    saving.value = false
  }
  await Promise.all([list(page), load()])
}
const currentPage = computed(() => ledger.value?.page ?? 1)
onMounted(() => { void load(); void list() })
onUnmounted(() => { disposed = true; sequence++ })
</script>

<template>
  <div class="quota rt-fs13">
    <div class="bar">
      <n-button size="small" :aria-pressed="!reviewing" :type="!reviewing ? 'primary' : 'default'"
                :disabled="saving" @click="reviewing = false">{{ tr('设置') }}</n-button>
      <n-button size="small" :aria-pressed="reviewing" :type="reviewing ? 'primary' : 'default'"
                :disabled="saving" @click="reviewing = true">
        {{ tr('待核对') }}{{ status === 'pending' && ledger ? ' (' + ledger.total + ')' : '' }}
      </n-button>
      <span v-if="policy" class="rt-t2 rt-fs12">{{ tr('运行中') }} {{ policy.active }} · {{ tr('待处理') }} {{ policy.waiting }}</span>
    </div>
    <div v-if="policy?.blocked" role="alert" class="bar rt-error">
      {{ tr('实际费用超出预留，请先核对预算') }}
      <n-button v-if="!correction && (!reviewing || status !== 'settled')" size="small" :disabled="saving"
                @click="filter('settled')">{{ tr('已结算') }} · {{ tr('核实费用') }}</n-button>
    </div>
    <form v-show="!reviewing" class="stack" @submit.prevent="save" @input="saved = false">
      <div v-if="draft && policy" class="modal-scroll">
        <fieldset class="stack" :disabled="loading || saving">
          <div class="fields">
            <label v-for="f in rates" :key="f.key">
              {{ f.key === 'concurrency' ? tr('共享并发上限') : f.key.toUpperCase() }}
              <input v-model.number="draft[f.key]" type="number" :min="f.min" :max="f.max" required
                     :aria-label="f.key === 'concurrency' ? tr('共享并发上限') : f.key.toUpperCase()"
                     :aria-invalid="!integer(draft[f.key], f.min, f.max)" />
            </label>
          </div>
          <div class="rt-t2 rt-fs12">{{ tr('所有项目共享。RPM 和 TPM 分别限制每分钟请求数和 Token 数，0 表示不限。') }}</div>
          <div class="bar line">
            <strong>{{ tr('每日费用上限') }}</strong>
            <n-button size="small" :disabled="saving || loading" @click="addDay">{{ tr('添加') }} · {{ tr('每日费用上限') }}</n-button>
          </div>
          <div v-if="!draft.days.length" class="rt-t2">{{ tr('未配置') }}</div>
          <div v-for="(b, i) in draft.days" :key="b.id" class="row">
            <div class="fields">
              <label>{{ tr('币种') }}
                <input v-model.trim="b.currency" :aria-label="tr('币种')" :aria-invalid="!currency(b.currency)"
                       placeholder="CNY / USD" maxlength="3" required />
              </label>
              <label>{{ tr('每日费用上限') }}
                <input v-model.trim="b.limit" :aria-label="tr('每日费用上限')" inputmode="decimal"
                       :aria-invalid="!amount(b.limit)" required />
              </label>
              <label>{{ tr('模式') }}
                <select v-model="b.mode" :aria-label="tr('模式')">
                  <option value="warn">{{ tr('预算预警') }}</option>
                  <option value="strict">{{ tr('严格预算') }}</option>
                </select>
              </label>
              <label>UTC
                <select v-model="b.utc_offset" aria-label="UTC">
                  <option v-for="o in offsets" :key="o.value" :value="o.value">{{ o.label }}</option>
                </select>
              </label>
            </div>
            <div class="bar">
              <span v-if="!conflict && b.id >= 0" class="rt-fs12" :class="policy.budgets[b.id]?.warning ? 'rt-error' : 'rt-t2'">
                {{ tr('已保存') }} · {{ tr('剩余预算') }} {{ policy.budgets[b.id]?.remaining ?? tr('未知') }} {{ policy.budgets[b.id]?.currency }}
              </span>
              <n-button size="small" :disabled="saving || loading" @click="draft.days.splice(i, 1)">{{ tr('删除') }}</n-button>
            </div>
          </div>
          <div v-if="draft.days.length" class="rt-t2 rt-fs12">
            {{ tr('预算预警仅作提醒。严格预算会阻止余额不足、缺少单价或未核实计费上界的请求。') }}
          </div>
          <div class="bar line">
            <strong>{{ tr('模型计费输入上界') }}</strong>
            <n-button size="small" :disabled="saving || loading" @click="addCap">{{ tr('添加') }} · {{ tr('模型') }}</n-button>
          </div>
          <div class="rt-t2 rt-fs12">{{ tr('按供应商核实的单次请求上限填写，包含消息、工具和缓存。') }}</div>
          <datalist id="quota-models"><option v-for="m in models" :key="m" :value="m" /></datalist>
          <div v-for="(c, i) in draft.caps" :key="c.id" class="cap">
            <label>{{ tr('模型') }}
              <input v-model="c.key" :aria-label="tr('模型')" :readonly="c.id >= 0" list="quota-models"
                     maxlength="256" :aria-invalid="!c.key.trim()" required />
            </label>
            <label>{{ tr('模型计费输入上界') }} · Token
              <input v-model.number="c.cap" type="number" min="1" max="100000000" required
                     :aria-label="tr('模型计费输入上界')" :aria-invalid="!integer(c.cap, 1, 100000000)" />
            </label>
            <n-button size="small" :disabled="saving || loading" @click="draft.caps.splice(i, 1)">{{ tr('删除') }}</n-button>
          </div>
        </fieldset>
      </div>
      <div v-if="error" role="alert" class="rt-error">{{ error }}</div>
      <div v-if="conflict" role="alert" class="rt-error">{{ tr('配额策略已更新，请刷新') }}</div>
      <div v-else-if="edited && invalid" role="alert" class="rt-error">{{ tr('请检查输入范围，币种和模型不能重复。') }}</div>
      <div class="bar actions">
        <span v-if="saved && !edited" role="status" class="rt-success">{{ tr('已保存') }}</span>
        <n-button v-if="edited && !conflict" size="small" :disabled="loading || saving" @click="reset(policy!)">{{ tr('放弃修改') }}</n-button>
        <n-button v-else size="small" :loading="loading" :disabled="saving" @click="load(true)">
          {{ conflict ? tr('放弃草稿并重新加载') : error ? tr('重试') : tr('刷新') }}
        </n-button>
        <n-button type="primary" attr-type="submit" size="small" :loading="saving"
                  :disabled="loading || !edited || invalid || conflict">{{ tr('保存配置') }}</n-button>
      </div>
    </form>
    <section v-if="reviewing" class="stack">
      <div v-if="ledgerError" role="alert" class="rt-error">{{ ledgerError }}</div>
      <div v-if="confirmed" role="status" class="rt-success">{{ tr('已确认') }}</div>
      <form v-if="correction" class="stack" @submit.prevent="reconcile">
        <div class="modal-scroll stack">
          <strong>{{ correction.row.config }} · {{ correction.row.model }}</strong>
          <span class="rt-t2">{{ localTime(correction.row.ts) }} · {{ correction.row.send_id }}</span>
          <span>{{ tr('预留费用') }} {{ correction.row.reserved ?? tr('未知') }} · {{ tr('实际费用') }}
            {{ correction.row.actual ?? tr('未知') }} {{ correction.row.currency }}</span>
          <div class="fields">
            <label>{{ tr('实际费用') }}
              <input ref="actualInput" v-model.trim="correction.actual" :aria-label="tr('实际费用')" :disabled="saving"
                     :aria-invalid="!amount(correction.actual)" inputmode="decimal" required />
            </label>
            <label>{{ tr('币种') }}
              <input v-model.trim="correction.currency" :aria-label="tr('币种')" :readonly="!!correction.row.currency"
                     :aria-invalid="!currency(correction.currency)" :disabled="saving" maxlength="3" required />
            </label>
          </div>
          <label>{{ tr('核实依据') }}
            <input v-model="correction.evidence" :aria-label="tr('核实依据')" maxlength="1024" autocomplete="off" :disabled="saving" required />
          </label>
          <span class="rt-t2 rt-fs12">{{ tr('请按供应商账单填写，未知费用不要填 0。请勿输入密钥或正文。') }}</span>
        </div>
        <div class="bar actions">
          <n-button size="small" :disabled="saving" @click="select()">{{ tr('取消') }}</n-button>
          <n-button size="small" type="primary" attr-type="submit" :loading="saving" :disabled="loading || !ready">{{ tr('确认') }}</n-button>
        </div>
      </form>
      <template v-else>
        <div class="bar">
          <select :value="status" :aria-label="tr('状态')" @change="filter(($event.target as HTMLSelectElement).value as 'pending' | 'settled')">
            <option value="pending">{{ tr('待核对') }}</option>
            <option value="settled">{{ tr('已结算') }}</option>
          </select>
          <n-button size="small" :loading="reading" @click="list(currentPage)">{{ tr('刷新') }}</n-button>
        </div>
        <div v-if="reading" role="status">{{ tr('加载中…') }}</div>
        <div v-else-if="ledger && !ledger.items.length" class="rt-t2">{{ tr('暂无数据') }}</div>
        <div v-if="ledger?.items.length" class="modal-scroll">
          <div v-for="r in ledger.items" :key="r.send_id" class="bar line">
            <div class="entry">
              <strong>{{ r.config }} · {{ r.model }}</strong>
              <div class="rt-t2 rt-fs12">{{ localTime(r.ts) }} · {{ r.send_id }}</div>
              <div v-if="r.job_id" class="rt-t2 rt-fs12">{{ tr('任务') }} {{ r.job_id }}</div>
              <span v-if="r.overrun" class="rt-error">{{ tr('超出预留') }} · </span>
              {{ tr('预留费用') }} {{ r.reserved ?? tr('未知') }} · {{ tr('实际费用') }} {{ r.actual ?? tr('未知') }} {{ r.currency }}
            </div>
            <n-button v-if="r.status === 'pending' || r.overrun" size="small" :disabled="reading || !!ledgerError"
                      @click="select(r)">{{ tr('核实费用') }}</n-button>
          </div>
        </div>
        <pager v-if="ledger" :page="ledger.page" :item-count="ledger.total" :page-size="ledger.size"
               :show-size-picker="false" @update:page="list" />
      </template>
    </section>
  </div>
</template>

<style scoped>
.quota, .stack, .row, label { display: grid; min-width: 0; grid-template-columns: minmax(0, 1fr); gap: var(--rt-space-3); }
.quota { overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.bar, .cap { display: flex; align-items: center; flex-wrap: wrap; gap: var(--rt-space-2); }
.bar > span:last-child, .bar > button:last-child:not([aria-pressed]) { margin-inline-start: auto; }
.actions { justify-content: end; }
.actions > button:last-child:not([aria-pressed]) { margin-inline-start: 0; }
.entry { flex: 1 1 260px; min-width: 0; }
.line { border-top: 1px solid var(--rt-border); padding-block: var(--rt-space-2); }
.row { gap: var(--rt-space-2); padding: var(--rt-space-3); background: var(--rt-surface1); border-radius: var(--rt-radius-md); }
.cap { align-items: end; }
.cap label { flex: 1 1 160px; }
fieldset { border: 0; padding: 2px; margin: 0; }
.fields { display: grid; gap: var(--rt-space-2); grid-template-columns: repeat(auto-fit, minmax(min(135px, 100%), 1fr)); align-items: end; }
label { gap: var(--rt-space-1); }
input, select {
  height: 30px;
  min-width: 0;
  font: inherit;
  color: var(--rt-text1);
  background: var(--rt-inputBg);
  padding: 0 var(--rt-space-2);
  border: 1px solid var(--rt-inputBorder);
  border-radius: var(--rt-radius-sm);
}
input[aria-invalid=true] { border-color: var(--rt-error); }
input:read-only { color: var(--rt-text2); }
</style>
