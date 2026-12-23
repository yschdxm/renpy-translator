<script setup lang="ts">
import { tr } from '../i18n'
import { computed, nextTick, onActivated, onDeactivated, onMounted, ref, watch } from 'vue'
import { NButton, NSelect } from 'naive-ui'
import { api, ApiError } from '../api/client'
import { localTime, units, type Price } from '../lib/usage'

const props = defineProps<{ targets?: Pick<Price, 'config' | 'model'>[] }>()
const emit = defineEmits<{ repriced: [] }>()
const items = ref<Price[]>([])
const index = ref(0)
const draft = ref<Price>()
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
const dirty = computed(() => !!draft.value && (overwrite.value || draft.value.currency !== current.value.currency
  || fields.some(k => (draft.value![k] || '') !== (current.value[k] || ''))))
defineExpose({ dirty, saving })

function select(value: number) {
  index.value = value
  draft.value = current.value && { ...current.value }
  error.value = ''
  confirming.value = overwrite.value = false
  historyUpdated.value = historySkipped.value = undefined
  conflict.value = success.value = false
}
let loadedFor = props.targets
async function load() {
  if (loading.value || saving.value) return
  loadedFor = props.targets
  loading.value = true
  error.value = ''
  try {
    const { items: list } = await api.get<{ items: Price[] }>('/api/usage/prices')
    if (loadedFor !== props.targets) return
    const previous = draft.value
    const found = list.findIndex(p => p.config === previous?.config && p.model === previous.model)
    items.value = list
    select(Math.max(found, 0))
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
const invalidPrice = computed(() => !draft.value || fields.some(k => invalid(draft.value![k])))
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
  const price = { ...draft.value, ...(confirmed && { overwrite_history: true }) }
  for (const key of fields) price[key] = price[key]?.trim() || null
  delete price.effective_at
  saving.value = true
  error.value = ''
  try {
    const { history_updated, history_skipped, ...saved } = await api.put<Price & {
      history_updated?: number
      history_skipped?: number
    }>('/api/usage/prices', price)
    items.value[index.value] = saved
    select(index.value)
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
