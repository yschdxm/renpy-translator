<script setup lang="ts">
import { tr, uiLocale } from '../i18n'
import { computed, onActivated, onBeforeUnmount, onDeactivated, ref, watch, watchPostEffect } from 'vue'
import { NButton, NButtonGroup } from 'naive-ui'
import { ChevronDownOutline, ChevronUpOutline, GridOutline } from '@vicons/ionicons5'
import { renderIcon } from './icons'
import { makeChart } from './echarts-utils'
import { useThemeStore } from '../theme/theme'
import type { BucketUnit, UsageBucket } from '../lib/usage'
import { calendar, display, metrics, reading, stacks, type TrendGroup, type TrendMetric } from '../lib/usageTrend'

const props = defineProps<{
  series: UsageBucket[]
  bucket: BucketUnit
  start: string
  end: string
}>()
const emit = defineEmits<{
  pick: [value: string]
  'update:bucket': [value: BucketUnit]
}>()
const theme = useThemeStore()
const collapsed = ref(false)
const showTable = ref(false)
const canvas = ref<HTMLElement>()
const units = computed(() => ({ hour: tr('小时'), day: tr('日'), month: tr('月'), year: tr('年') }))
const group = ref<TrendGroup>('model')
const metric = ref<TrendMetric>('tokens')
const currencies = computed(() => [...new Set(props.series.flatMap(row => Object.keys(row.costs)))])
const currency = computed(() => metric.value.startsWith('cost:') ? metric.value.slice(5) : '')

const title = computed(() => currency.value || tr(metrics[metric.value as keyof typeof metrics]))
const times = computed(() => calendar(props.series, props.bucket, props.start, props.end))
const points = computed(() => times.value.map(({ time, label, row }, index) => {
  const raw = row ? reading(row, metric.value) : null
  return { time, label, index, value: raw == null ? null : Number(raw), text: display(raw, currency.value), count: row?.count }
}))
const populated = computed(() => points.value.filter(item => item.count))
const hidden = ref(new Set<string>())
function toggle(id: string) {
  if (hidden.value.has(id)) hidden.value.delete(id)
  else hidden.value.add(id)
}
const legend = computed(() => {
  const p = theme.palette
  const colors = [p.primary, p.success, p.warning, p.syntaxFunc, p.info, p.error, p.syntaxString, p.text3]
  return stacks(times.value, metric.value, group.value, title.value)
    .map((item, i) => ({ ...item, color: colors[i % colors.length] }))
})
const visible = computed(() => legend.value.filter(item => !hidden.value.has(item.id)))
// 缩小范围可能只剩先前隐藏的系列，恢复当前范围的图例。
watch(legend, layers => {
  if (layers.length && !visible.value.length) {
    for (const layer of layers) hidden.value.delete(layer.id)
  }
})
const hasBreakdown = computed(() => legend.value.some(item => !item.id.startsWith('total:')))
const totalLabel = computed(() => hasBreakdown.value ? tr('总计') + ' · ' + title.value : title.value)
const peak = computed(() => {
  let best: typeof points.value[number] | undefined
  for (const item of points.value) {
    if (item.value != null && item.value > (best?.value ?? -1)) best = item
  }
  return best
})
const active = ref(true)
let chart: ReturnType<typeof makeChart> | undefined
let snapshot = ''
function dispose() {
  chart?.dispose()
  chart = undefined
  snapshot = ''
}
onActivated(() => { active.value = true })
onDeactivated(() => { active.value = false; dispose() })
onBeforeUnmount(dispose)

watchPostEffect(() => {
  if (!active.value || !canvas.value) return dispose()
  if (!chart) {
    chart = makeChart(canvas.value)
    chart.on('click', ({ dataIndex }) => {
      const item = points.value[dataIndex]
      if (item?.count) emit('pick', item.time)
    })
  }
  const p = theme.palette
  const data = points.value
  const layers = visible.value
  const code = currency.value
  const heading = totalLabel.value
  const detail = hasBreakdown.value
  // 翻页和明细排序都会返回新的数组，读数相同则保留当前悬停和画布。
  const next = JSON.stringify([uiLocale.value, theme.resolved, heading, data, layers])
  if (snapshot === next) return
  // 悬停恢复会复用旧的系列下标。先清理轴指针和提示，再在原画布上整体替换配置。
  if (snapshot) {
    chart.dispatchAction?.({ type: 'updateAxisPointer', currTrigger: 'leave' })
    chart.dispatchAction?.({ type: 'hideTip' })
  }
  const compact = new Intl.NumberFormat(uiLocale.value, { notation: 'compact' })
  chart.setOption({
    animation: false,
    grid: { top: 12, bottom: 5, left: 4, right: 12, containLabel: true },
    tooltip: {
      trigger: 'axis', renderMode: 'richText', confine: true, showDelay: 0, hideDelay: 0,
      backgroundColor: p.surface2, borderColor: p.borderStrong,
      textStyle: { color: p.text1, rich: Object.fromEntries(layers.map((s, i) => ['dot' + i, { color: s.color }])) },
      axisPointer: { type: 'shadow', shadowStyle: { color: p.primaryBg } },
      formatter: (params: unknown) => {
        const point = Array.isArray(params) && data[params[0]?.dataIndex]
        if (!point) return ''
        const total = point.label + '   ' + heading + '   ' + point.text
        if (!detail) return total
        const lines = [total]
        layers.forEach(({ name, values }, i) => {
          const label = name.replace(/[{}\r\n]/g, ' ')
          lines.push(`{dot${i}|●} ${label}   ${display(values[point.index], code)}`)
        })
        return lines.join('\n')
      },
    },
    xAxis: {
      type: 'category', data: data.map(item => item.label), axisTick: { show: false },
      axisLabel: { color: p.text2, hideOverlap: true }, axisLine: { lineStyle: { color: p.borderStrong } },
    },
    yAxis: {
      type: 'value', splitNumber: 3, minInterval: currency.value ? 0 : 1,
      axisLabel: { color: p.text2, formatter: (v: number) => compact.format(v) },
      splitLine: { lineStyle: { type: 'dashed', color: p.border } },
    },
    series: layers.map(({ id, name, values, color }) => ({
      id, name, type: 'bar' as const, stack: 'usage', barMaxWidth: 38, barWidth: '66%',
      data: values.map(value => value == null ? null : Number(value)),
      itemStyle: { color }, emphasis: { focus: 'series' as const },
    })),
  }, { notMerge: true })
  snapshot = next
})
</script>

<template>
  <section class="trend rt-fs13" :aria-label="tr('用量趋势')">
    <div class="trend-tools">
      <select v-model="metric" :aria-label="tr('趋势指标')">
        <option v-for="(label, key) in metrics" :key="key" :value="key">{{ tr(label) }}</option>
        <option v-for="code in currencies" :key="code" :value="'cost:' + code">{{ tr('费用 ·') }} {{ code }}</option>
        <option v-if="currency && !currencies.includes(currency)" :value="metric">{{ tr('费用 ·') }} {{ currency }}</option>
      </select>
      <select v-model="group" :aria-label="tr('趋势分组')">
        <option value="model">{{ tr('模型') }}</option>
        <option value="token">{{ tr('Token 类型') }}</option>
        <option value="project">{{ tr('项目') }}</option>
      </select>
      <n-button-group size="small">
        <n-button v-for="(label, unit) in units" :key="unit" :aria-pressed="bucket === unit"
                    :type="bucket === unit ? 'primary' : 'default'" secondary @click="emit('update:bucket', unit)">
          {{ label }}
        </n-button>
      </n-button-group>
      <span v-if="peak && !collapsed" class="rt-t2">{{ tr('峰值') }} {{ peak.label }} · <b class="rt-primary">{{ peak.text }}</b></span>
      <n-button v-if="!collapsed" size="small" quaternary :render-icon="renderIcon(GridOutline)"
                :aria-expanded="showTable" style="margin-inline-start:auto" @click="showTable = !showTable">{{ tr('趋势读数') }}</n-button>
      <n-button size="small" quaternary :style="collapsed ? { marginInlineStart: 'auto' } : {}"
                :render-icon="renderIcon(collapsed ? ChevronDownOutline : ChevronUpOutline)"
                :aria-expanded="!collapsed" @click="collapsed = !collapsed">
        {{ collapsed ? tr('展开趋势') : tr('收起趋势') }}
      </n-button>
    </div>
    <template v-if="!collapsed">
      <div v-if="hasBreakdown" class="trend-legend">
        <button v-for="layer in legend" :key="layer.id" type="button"
                :disabled="visible.length === 1 && visible[0].id === layer.id"
                :aria-pressed="!hidden.has(layer.id)" @click="toggle(layer.id)">
          <i :style="{ backgroundColor: layer.color }" />{{ layer.name }}
        </button>
      </div>
      <div v-if="peak" ref="canvas" class="usage-chart" aria-hidden="true" />
      <div v-else class="rt-t2 no-data">
        <span v-if="populated.length">{{ title }} · {{ tr('未知') }}</span>
        {{ tr('暂无可绘制的趋势数据，请切换指标或时间粒度。') }}
      </div>
      <div v-if="showTable" class="trend-readings">
        <table :aria-label="tr('趋势读数')">
          <thead><tr>
            <th>{{ tr('时段') }}</th>
            <th v-if="metric !== 'count'">{{ tr('请求次数') }}</th>
            <th>{{ totalLabel }}</th>
            <th v-for="layer in hasBreakdown ? visible : []" :key="layer.id">{{ layer.name }}</th>
          </tr></thead>
          <tbody>
            <tr v-for="point in populated" :key="point.time">
              <td><button type="button" @click="emit('pick', point.time)">{{ point.label }}</button></td>
              <td v-if="metric !== 'count'">{{ display(point.count!, '') }}</td>
              <td>{{ point.text }}</td>
              <td v-for="layer in hasBreakdown ? visible : []" :key="layer.id">{{ display(layer.values[point.index], currency) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>

<style scoped>
.trend { padding: var(--rt-space-3) var(--rt-space-4); }
.trend-tools { display: flex; align-items: center; flex-wrap: wrap; gap: var(--rt-space-2); }
.trend-tools select { max-width: 100%; }
.trend-tools :deep(.n-button-group) { flex-wrap: wrap; }
.trend-legend { display: flex; flex-wrap: wrap; gap: var(--rt-space-1); max-height: 6em; overflow: auto; margin-block: var(--rt-space-2); }
.trend-legend button { font: inherit; color: var(--rt-text2); cursor: pointer; border: none; background: transparent; overflow-wrap: anywhere; }
.trend-legend button[aria-pressed=false] { text-decoration: line-through; opacity: .6; }
.trend-legend button:disabled { cursor: default; }
.trend-legend i { display: inline-block; width: .8em; height: .8em; border-radius: 50%; margin-inline-end: .4em; }
.usage-chart { height: clamp(144px, 20vh, 220px); }
.no-data { text-align: center; padding: var(--rt-space-5); }
.trend-readings { max-height: 35vh; overflow: auto; }
table { width: 100%; text-align: end; white-space: nowrap; }
th, td { padding-inline: var(--rt-space-2); }
th:first-child, td:first-child { text-align: start; }
td button { cursor: pointer; font: inherit; border: none; background: transparent; color: var(--rt-primary); }
</style>
