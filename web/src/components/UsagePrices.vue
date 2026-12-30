<script setup lang="ts">
import { tr } from '../i18n'
import { computed, nextTick, onActivated, onDeactivated, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NSelect, NSwitch } from 'naive-ui'
import { api, ApiError } from '../api/client'
import { localTime, units, type Price, type PricePeriod } from '../lib/usage'
import { readDraft, writeDraft } from '../lib/workspaceDraft'

interface PeriodDraft extends PricePeriod {
  id: number
}
const MAX_PERIODS = 24
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/
const baseOffsetValues = Array.from({ length: (840 + 720) / 15 + 1 }, (_, i) => -720 + i * 15)
let nextPeriodId = 1

const props = defineProps<{ targets?: Pick<Price, 'config' | 'model'>[] }>()
type ScopedPrice = Price & { scope?: number }
interface SavedPrice {
  price: ScopedPrice
  tiered: boolean
  offset: number | null
  periods: PricePeriod[]
  overwrite: boolean
}
// 两个入口可同时处于 KeepAlive，不能互相清除尚未提交的输入。
const resource = props.targets ? 'models.prices' : 'usage.prices'
let restore = readDraft<SavedPrice>(resource)
const emit = defineEmits<{ repriced: [] }>()
const items = ref<ScopedPrice[]>([])
const index = ref(0)
const draft = ref<ScopedPrice>()
const tiered = ref(false)
const draftOffset = ref<number | null>(null)
const draftPeriods = ref<PeriodDraft[]>([])
const current = computed(() => items.value[index.value])
const options = computed(() => items.value.map((p, value) => ({
  label: p.config + ' · ' + p.model, value,
})))
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const success = ref(false)
const conflict = ref(false)
const overwrite = ref(false)
const confirming = ref(false)
const historyUpdated = ref<number>()
const historySkipped = ref<number>()
const cancelButton = ref<InstanceType<typeof NButton>>()
const saveButton = ref<InstanceType<typeof NButton>>()
const locked = computed(() => saving.value || loading.value || confirming.value)
const currencies = computed(() => [...new Set([
  'CNY', 'USD', 'EUR', 'JPY', 'HKD', 'TWD', 'GBP', 'SGD', 'KRW', 'CAD', 'AUD', 'CHF', 'INR',
  ...(Intl.supportedValuesOf?.('currency') ?? []), current.value?.currency,
])].filter(Boolean))
const fields = Object.keys(units) as (keyof typeof units)[]

function formatOffset(minutes: number) {
  const sign = minutes < 0 ? '-' : '+'
  const abs = Math.abs(minutes)
  return `UTC${sign}${String(Math.floor(abs / 60)).padStart(2, '0')}:${String(abs % 60).padStart(2, '0')}`
}
const offsetOptions = computed(() => {
  const currentOffset = current.value?.utc_offset
  const values = currentOffset != null && !baseOffsetValues.includes(currentOffset)
    ? [...baseOffsetValues, currentOffset].sort((a, b) => a - b)
    : baseOffsetValues
  return values.map(value => ({ value: String(value), label: formatOffset(value) }))
})
const offsetValue = computed(() => draftOffset.value == null ? '' : String(draftOffset.value))

function samePeriod(a: PricePeriod, b: PricePeriod) {
  return a.start.trim() === b.start.trim()
    && a.end.trim() === b.end.trim()
    && fields.every(k => (a[k]?.trim() || '') === (b[k]?.trim() || ''))
}
const periodsDirty = computed(() => {
  const basePeriods = current.value?.periods ?? []
  const baseTiered = basePeriods.length > 0
  if (tiered.value !== baseTiered) return true
  if (!tiered.value) return false
  const baseOffset = current.value?.utc_offset ?? null
  if (draftOffset.value !== baseOffset) return true
  if (draftPeriods.value.length !== basePeriods.length) return true
  return draftPeriods.value.some((p, i) => !samePeriod(p, basePeriods[i]))
})
const dirty = computed(() => !!draft.value && !!current.value && (conflict.value || overwrite.value || draft.value.currency !== current.value.currency
  || fields.some(k => (draft.value![k] || '') !== (current.value[k] || '')) || periodsDirty.value))
defineExpose({ dirty, saving })

function rates({ input, output, cache_read, cache_write }: Price | PricePeriod) {
  return { input, output, cache_read, cache_write }
}
function snapshot(): SavedPrice | null {
  if (!dirty.value || !draft.value) return null
  const { config, model, version, scope, currency } = draft.value
  return {
    price: { config, model, version, scope, currency, ...rates(draft.value) },
    tiered: tiered.value, offset: draftOffset.value, overwrite: overwrite.value,
    periods: draftPeriods.value.map(p => ({ start: p.start, end: p.end, ...rates(p) })),
  }
}
function clearDraft() {
  if (readDraft(resource)) writeDraft(resource, null, false)
}
watch(snapshot, value => {
  if (loading.value || saving.value) return
  if (value) writeDraft(resource, value, true)
  else clearDraft()
}, { flush: 'sync' })

function select(value: number) {
  index.value = value
  draft.value = current.value && { ...current.value }
  tiered.value = !!current.value?.periods?.length
  draftOffset.value = current.value?.utc_offset ?? null
  draftPeriods.value = (current.value?.periods ?? []).map(p => ({ ...p, id: nextPeriodId++ }))
  error.value = ''
  confirming.value = overwrite.value = false
  historyUpdated.value = historySkipped.value = undefined
  conflict.value = success.value = false
}
function toggleTiered(enabled: boolean) {
  if (locked.value) return
  success.value = false
  tiered.value = enabled
  if (enabled && draftPeriods.value.length === 0) addPeriod()
}
function addPeriod() {
  if (locked.value || draftPeriods.value.length >= MAX_PERIODS) return
  success.value = false
  draftPeriods.value.push({
    id: nextPeriodId++, start: '', end: '',
    input: null, output: null, cache_read: null, cache_write: null,
  })
}
function removePeriod(id: number) {
  if (locked.value) return
  success.value = false
  draftPeriods.value = draftPeriods.value.filter(p => p.id !== id)
}
function onOffsetChange(event: Event) {
  success.value = false
  const raw = (event.target as HTMLSelectElement).value
  draftOffset.value = raw === '' ? null : Number(raw)
}
let loadedFor = props.targets
let disposed = false
onBeforeUnmount(() => { disposed = true })
async function load() {
  if (loading.value || saving.value) return
  loadedFor = props.targets
  loading.value = true
  error.value = ''
  try {
    const { items: list } = await api.get<{ items: ScopedPrice[] }>('/api/usage/prices')
    if (disposed || loadedFor !== props.targets) return
    const previous = restore?.price ?? draft.value
    const found = list.findIndex(p => p.config === previous?.config && p.model === previous.model)
    // 目标已删除时仍显示原配置名称和输入，禁止落到列表中的其他配置。
    items.value = restore && found < 0 ? [restore.price, ...list] : list
    if (!restore) {
      select(Math.max(found, 0))
      clearDraft()
    } else {
      const saved = restore
      restore = undefined
      select(Math.max(found, 0))
      draft.value = saved.price
      tiered.value = saved.tiered
      draftOffset.value = saved.offset
      draftPeriods.value = saved.periods.map(p => ({ ...p, id: nextPeriodId++ }))
      overwrite.value = saved.overwrite
      // 不恢复覆盖历史的确认授权。配置重建时即便价格版本相同，scope 也会变化。
      if (found < 0 || current.value.version !== saved.price.version ||
          (current.value.scope ?? 0) !== (saved.price.scope ?? 0)) {
        conflict.value = true
        error.value = tr('价格版本已变化，请核对草稿后重新加载。')
      }
    }
  } catch (e) {
    error.value = tr('读取价格失败，') + String(e)
  } finally {
    loading.value = false
  }
}
// 设置页刷新时保留正在编辑的配置和价格版本，保存或放弃后再同步最新列表。
watch([() => props.targets, dirty, saving, loading], ([targets, edited, writing, reading]) => {
  if (!targets || targets === loadedFor || writing || reading) return
  if (!edited) {
    void load()
  } else if (!targets.some(p => p.config === draft.value?.config && p.model === draft.value.model)) {
    confirming.value = false
    conflict.value = true
    error.value = tr('价格版本已变化，请核对草稿后重新加载。')
  }
})
let inactive = false
onMounted(load)
onDeactivated(() => {
  inactive = true
  confirming.value = false
})
onActivated(() => {
  if (inactive && !props.targets && !dirty.value) void load()
  inactive = false
})

function invalid(value: string | null) {
  return !!value?.trim() && !/^\d{1,12}(\.\d{1,12})?$/.test(value.trim())
}
function toMinutes(time: string) {
  const [h, m] = time.trim().split(':').map(Number)
  return h * 60 + m
}
function toSegments(start: string, end: string): [number, number][] {
  const a = toMinutes(start)
  const b = toMinutes(end)
  return a < b ? [[a, b]] : [[a, 1440], [0, b]]
}
function overlaps(a: [number, number][], b: [number, number][]) {
  return a.some(([a1, a2]) => b.some(([b1, b2]) => a1 < b2 && b1 < a2))
}
const periodErrors = computed(() => {
  if (!tiered.value) return []
  const list = draftPeriods.value
  const errors = list.map(p => {
    const start = p.start.trim()
    const end = p.end.trim()
    if (!TIME_RE.test(start) || !TIME_RE.test(end)) return tr('时间格式须为 HH:MM。')
    if (start === end) return tr('起止时间不能相同。')
    return ''
  })
  const segments = list.map((p, i) => (errors[i] ? null : toSegments(p.start, p.end)))
  for (let i = 0; i < list.length; i++) {
    if (!segments[i]) continue
    for (let j = i + 1; j < list.length; j++) {
      if (!segments[j]) continue
      if (overlaps(segments[i]!, segments[j]!)) {
        errors[i] = tr('时段区间重叠。')
        errors[j] = tr('时段区间重叠。')
      }
    }
  }
  return errors
})
const invalidPeriods = computed(() => tiered.value && (
  draftPeriods.value.length === 0
  || draftPeriods.value.length > MAX_PERIODS
  || periodErrors.value.some(Boolean)
  || draftPeriods.value.some(p => fields.some(k => invalid(p[k])))
))
const invalidPrice = computed(() => !draft.value || fields.some(k => invalid(draft.value![k])) || invalidPeriods.value)
function cancelConfirmation() {
  if (!confirming.value || saving.value) return
  confirming.value = false
  void nextTick(() => saveButton.value?.$el.focus())
}
async function save(confirmed = false) {
  if (!draft.value || loading.value || saving.value || !dirty.value || conflict.value) return
  if (invalidPrice.value || confirmed !== confirming.value) return
  if (overwrite.value && !confirmed) {
    confirming.value = true
    error.value = ''
    await nextTick()
    cancelButton.value?.$el.focus()
    return
  }
  const price: Price & { overwrite_history?: true } = {
    ...draft.value,
    ...(confirmed && { overwrite_history: true }),
  }
  for (const key of fields) price[key] = draft.value[key]?.trim() || null
  delete price.effective_at
  if (tiered.value) {
    price.periods = draftPeriods.value.map(p => ({
      start: p.start.trim(),
      end: p.end.trim(),
      input: p.input?.trim() || null,
      output: p.output?.trim() || null,
      cache_read: p.cache_read?.trim() || null,
      cache_write: p.cache_write?.trim() || null,
    }))
    price.utc_offset = draftOffset.value
  } else {
    delete price.periods
    delete price.utc_offset
  }
  saving.value = true
  error.value = ''
  try {
    const { history_updated, history_skipped, ...saved } = await api.put<Price & {
      history_updated?: number
      history_skipped?: number
    }>('/api/usage/prices', price)
    if (disposed) return
    items.value[index.value] = saved
    select(index.value)
    clearDraft()
    historyUpdated.value = history_updated
    historySkipped.value = history_skipped
    success.value = true
    if (history_updated) emit('repriced')
  } catch (e) {
    conflict.value = e instanceof ApiError && e.status === 409
    error.value = conflict.value ? tr('价格版本已变化，请核对草稿后重新加载。') : tr('保存失败，') + String(e)
  } finally {
    confirming.value = false
    saving.value = false
  }
}
</script>

<template>
  <form class="usage-prices rt-fs13" @submit.stop.prevent="save()" @input="success = false">
    <div class="rt-t2">
      {{ tr('每百万 Token 的单价。留空表示未配置，填 0 表示免费。默认仅对保存后发出的请求生效。') }}
    </div>
    <template v-if="draft">
      <div class="price-target">
        <label>{{ tr('配置与实际模型') }}
          <n-select size="small" :value="index" :options="options" filterable
                    :disabled="dirty || saving || loading" @update:value="select" />
        </label>
        <label>{{ tr('币种') }}
          <select v-model="draft.currency" :aria-label="tr('币种')" :disabled="locked">
            <option v-for="code in currencies" :key="code" :value="code">{{ code }}</option>
          </select>
        </label>
      </div>
      <div class="rt-t2 rt-fs12">
        {{ current.version ? tr('版本 ') + current.version : tr('尚未配置') }}
        <span v-if="current.effective_at"> · {{ localTime(current.effective_at) }} {{ tr('生效') }}</span>
        {{ tr('· 更换模型后请重新核对价格。') }}
        {{ tr('更换供应商或 API 地址后，请重新设置单价。') }}
      </div>
      <div class="price-fields">
        <label v-for="key in fields" :key="key">{{ tr(units[key]) }}
          <input v-model="draft[key]" :aria-label="tr(units[key])" inputmode="decimal" :placeholder="tr('未配置')"
                 :disabled="locked" :aria-invalid="invalid(draft[key])" />
          <span v-if="invalid(draft[key])" class="rt-error rt-fs12">{{ tr('请输入非负数，整数和小数各最多 12 位。') }}</span>
        </label>
      </div>
      <div class="period-switch">
        <n-switch :value="tiered" size="small" :disabled="locked" :aria-label="tr('分时计价')"
                  @update:value="toggleTiered" />
        <span>{{ tr('分时计价') }}</span>
        <span v-if="tiered" class="rt-t2 rt-fs12">{{ tr('按请求开始时间计价。含开始、不含结束，可跨午夜，其余时间使用默认单价。') }}</span>
      </div>
      <section v-if="tiered" class="price-periods">
        <div class="period-toolbar">
          <label class="period-offset">{{ tr('时间基准') }}
            <select :value="offsetValue" :aria-label="tr('时间基准')" :disabled="locked" @change="onOffsetChange">
              <option value="">{{ tr('本地时间') }}</option>
              <option v-for="opt in offsetOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </label>
          <n-button size="small" attr-type="button" :disabled="locked || draftPeriods.length >= MAX_PERIODS"
                    @click="addPeriod">{{ tr('添加时段') }}</n-button>
        </div>
        <div v-if="draftPeriods.length === 0" class="rt-error rt-fs12" role="alert">
          {{ tr('请至少添加一个时段，或关闭分时计价。') }}
        </div>
        <div v-else-if="draftPeriods.length > MAX_PERIODS" class="rt-error rt-fs12" role="alert">
          {{ tr('最多支持 24 个时段。') }}
        </div>
        <div v-for="(period, i) in draftPeriods" :key="period.id" class="period-card">
          <div class="period-row-head">
            <span class="period-title">{{ tr('时段') }} {{ i + 1 }}</span>
            <span v-if="fields.every(key => !period[key]?.trim())" class="rt-t2 rt-fs12">{{ tr('尚未配置') }}</span>
            <div class="period-times">
              <input v-model="period.start" type="time"
                     :aria-label="tr('时段') + ' ' + (i + 1) + ' ' + tr('开始')" :disabled="locked"
                     :aria-invalid="!!periodErrors[i]" />
              <span class="rt-t2">–</span>
              <input v-model="period.end" type="time"
                     :aria-label="tr('时段') + ' ' + (i + 1) + ' ' + tr('结束')" :disabled="locked"
                     :aria-invalid="!!periodErrors[i]" />
            </div>
            <n-button size="tiny" quaternary attr-type="button" :disabled="locked"
                      :aria-label="tr('删除') + ' ' + tr('时段') + ' ' + (i + 1)"
                      @click="removePeriod(period.id)">{{ tr('删除') }}</n-button>
          </div>
          <div v-if="periodErrors[i]" class="rt-error rt-fs12">{{ periodErrors[i] }}</div>
          <div class="price-fields">
            <label v-for="key in fields" :key="key">{{ tr(units[key]) }}
              <input v-model="period[key]" :aria-label="tr('时段') + ' ' + (i + 1) + ' ' + tr(units[key])"
                     inputmode="decimal" :placeholder="tr('未配置')" :disabled="locked"
                     :aria-invalid="invalid(period[key])" />
              <span v-if="invalid(period[key])" class="rt-error rt-fs12">{{ tr('请输入非负数，整数和小数各最多 12 位。') }}</span>
            </label>
          </div>
        </div>
      </section>
      <label class="price-history">
        <input v-model="overwrite" type="checkbox" :disabled="locked" />
        {{ tr('覆盖历史费用') }}
      </label>
      <div v-if="overwrite" class="rt-t2 rt-fs12">
        {{ tr('仅重算当前配置、端点和模型下已记录且可准确计价的请求。无法确认归属、用量或单价的记录保持原样。') }}
      </div>
    </template>
    <div v-else-if="loading" role="status">{{ tr('正在读取价格…') }}</div>
    <div v-else-if="!error">{{ tr('请先保存模型配置，再设置价格。') }}</div>
    <div v-if="error" role="alert" class="rt-error">{{ error }}</div>
    <div v-if="confirming && draft" @keydown.esc.stop.prevent="cancelConfirmation">
      <p role="alert">
        {{ draft.config }} · {{ draft.model }} · {{ draft.currency }}
        {{ tr('确认用以上单价和币种覆盖历史费用？报表将显示重算结果，保留原始计价记录。') }}
      </p>
      <div class="price-actions">
        <n-button ref="cancelButton" size="small" attr-type="button" :disabled="saving" @click="cancelConfirmation">{{ tr('取消') }}</n-button>
        <n-button size="small" type="primary" attr-type="button" :loading="saving" @click="save(true)">{{ tr('确认覆盖') }}</n-button>
      </div>
    </div>
    <div v-else class="price-actions">
      <span v-if="success" role="status" class="rt-success">
        {{ tr('已保存') }}
        <template v-if="historyUpdated != null"> · {{ tr('已重算请求数') }} {{ historyUpdated }}</template>
        <template v-if="historySkipped != null"> · {{ tr('未重算请求数') }} {{ historySkipped }}</template>
      </span>
      <span v-else-if="dirty && !conflict" class="rt-t2 rt-fs12">{{ tr('切换前请保存或放弃修改') }}</span>
      <n-button v-if="dirty && !conflict" size="small" :disabled="saving" @click="select(index)">{{ tr('放弃修改') }}</n-button>
      <n-button v-else size="small" :loading="loading" @click="load">
        {{ conflict ? tr('放弃草稿并重新加载') : tr('刷新配置') }}
      </n-button>
      <n-button v-if="draft" ref="saveButton" size="small" type="primary" attr-type="submit" :loading="saving"
                :disabled="!dirty || conflict || loading || invalidPrice">
        {{ tr('保存价格') }}
      </n-button>
    </div>
  </form>
</template>

<style scoped>
.usage-prices {
  display: grid;
  gap: var(--rt-space-3);
  grid-template-columns: minmax(0, 1fr);
  overflow-wrap: anywhere;
}
.price-target, .price-fields { display: grid; gap: var(--rt-space-3); }
.price-target { grid-template-columns: minmax(0, 1fr) 90px; }
.price-fields { grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); }
.period-switch {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
}
.price-periods {
  display: grid;
  gap: var(--rt-space-2);
  min-width: 0;
}
.period-toolbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
}
.period-offset {
  flex: 1 1 180px;
  max-width: 240px;
}
.period-card {
  display: grid;
  gap: var(--rt-space-2);
  min-width: 0;
  padding: var(--rt-space-2) var(--rt-space-3);
  border: 1px solid var(--rt-inputBorder);
  border-radius: var(--rt-radius-sm);
}
.period-row-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
}
.period-title { font-weight: 500; white-space: nowrap; }
.period-times {
  display: flex;
  align-items: center;
  gap: var(--rt-space-1);
  min-width: 0;
}
.period-times input { width: 134px; text-align: center; }
.period-row-head > :last-child { margin-left: auto; }
.price-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
}
label { min-width: 0; display: grid; gap: var(--rt-space-1); align-content: start; }
.price-history { display: flex; align-items: center; gap: var(--rt-space-2); }
input:not([type="checkbox"]), select {
  height: 28px;
  min-width: 0;
  font: inherit;
  color: var(--rt-text1);
  background: var(--rt-inputBg);
  padding: 0 var(--rt-space-2);
  border-radius: var(--rt-radius-sm);
  border: 1px solid var(--rt-inputBorder);
}
input[aria-invalid="true"] { border-color: var(--rt-error); }
</style>
