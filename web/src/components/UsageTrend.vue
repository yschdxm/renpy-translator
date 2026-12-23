<script setup lang="ts">
import { tr } from '../i18n'
import { computed, onActivated, onBeforeUnmount, onDeactivated, ref, watchPostEffect } from 'vue'
import { NButton, NButtonGroup } from 'naive-ui'
import { ChevronDownOutline, ChevronUpOutline, GridOutline } from '@vicons/ionicons5'
import { renderIcon } from './icons'
import { makeChart } from './echarts-utils'
import { useThemeStore } from '../theme/theme'
import { formatNumber, money, type UsageBucket } from '../lib/usage'

const props = defineProps<{
  series: UsageBucket[]
  bucket: 'hour' | 'day'
  start: string
  end: string
}>()
const emit = defineEmits<{
  pick: [value: string]
  'update:bucket': [value: 'hour' | 'day']
}>()
const theme = useThemeStore()
const collapsed = ref(false)
const showTable = ref(false)
const canvas = ref<HTMLElement>()
const metrics = { tokens: 'Token', input: '输入', output: '输出', cache_read: '缓存读取', count: '请求次数' }
const metric = ref<keyof typeof metrics | `cost:${string}`>('tokens')
const currencies = computed(() => [...new Set(props.series.flatMap(row => Object.keys(row.costs)))])
const currency = computed(() => metric.value.startsWith('cost:') ? metric.value.slice(5) : '')

const points = computed(() => {
  const byTime = new Map<string, UsageBucket | undefined>()
  const hourly = props.bucket === 'hour'
  for (const row of props.series) {
    const time = row.bucket.replace(' ', 'T')
    // 历史日汇总没有小时信息，禁止把它放在零点。
    if (hourly && time.length < 13) continue
    byTime.set(time.slice(0, hourly ? 13 : 10), row)
  }
  // 只补齐坐标轴，不填补用量。用 UTC 递增日历标签，避免夏令时偏移。
  const start = Date.parse(props.start)
  const days = (Date.parse(props.end) - start) / 86400000 + 1
  const hours = hourly ? 24 : 1
  if (byTime.size && days * hours <= 744) {
    for (let i = 0; i < days * hours; i++) {
      const key = new Date(start + i * 86400000 / hours).toISOString().slice(0, hourly ? 13 : 10)
      if (!byTime.has(key)) byTime.set(key, undefined)
    }
  }
  return [...byTime.keys()].sort().map(time => {
    const row = byTime.get(time)
    const raw = row && (currency.value ? row.costs[currency.value] : row[metric.value as keyof typeof metrics])
    const value = raw == null ? null : Number(raw)
    const label = hourly && props.start === props.end ? time.slice(11) + ':00'
      : time.slice(5).replace('T', ' ') + (hourly ? ':00' : '')
    const text = currency.value ? money(currency.value, raw == null ? null : String(raw)) : formatNumber(value)
    return { time, label, value, text, count: row?.count }
  })
})
const peak = computed(() => {
  let best: typeof points.value[number] | undefined
  for (const item of points.value) {
    if (item.value != null && item.value > (best?.value ?? -1)) best = item
  }
  return best
})
const active = ref(true)
let chart: ReturnType<typeof makeChart> | undefined
function dispose() {
  chart?.dispose()
  chart = undefined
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
  const compact = new Intl.NumberFormat('en', { notation: 'compact' })
  chart.setOption({
    animation: false,
    grid: { top: 12, bottom: 5, left: 4, right: 12, containLabel: true },
    tooltip: {
      trigger: 'axis', renderMode: 'richText', confine: true,
      backgroundColor: p.surface2, borderColor: p.borderStrong, textStyle: { color: p.text1 },
      axisPointer: { type: 'shadow', shadowStyle: { color: p.primaryBg } },
      formatter: ([item]: { dataIndex: number }[]) => {
        const point = item && data[item.dataIndex]
        return point ? point.label + '   ' + point.text : ''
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
    series: [{
      type: 'bar', barMaxWidth: 38, barWidth: '66%', data: data.map(item => item.value),
      itemStyle: {
        borderRadius: [4, 4, 0, 0],
        color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [{ offset: 0, color: p.primary }, { offset: 1, color: p.primaryHover + 'aa' }] },
      },
      emphasis: { itemStyle: { color: p.info } },
    }],
  }, true)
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
      <n-button-group size="small">
        <n-button v-for="unit in (['hour', 'day'] as const)" :key="unit" :aria-pressed="bucket === unit"
                    :type="bucket === unit ? 'primary' : 'default'" secondary @click="emit('update:bucket', unit)">
          {{ unit === 'hour' ? tr('小时') : tr('日') }}
        </n-button>
      </n-button-group>
      <span v-if="peak && !collapsed" class="rt-t2">{{ tr('峰值') }} {{ peak.label }} · <b class="rt-primary">{{ peak.text }}</b></span>
      <n-button v-if="!collapsed" size="small" quaternary :render-icon="renderIcon(GridOutline)"
                :aria-expanded="showTable" style="margin-inline-start:auto" @click="showTable = !showTable">{{ tr('趋势读数') }}</n-button>
      <n-button size="small" quaternary :style="collapsed ? { marginLeft: 'auto' } : {}"
                :render-icon="renderIcon(collapsed ? ChevronDownOutline : ChevronUpOutline)"
                :aria-expanded="!collapsed" @click="collapsed = !collapsed">
        {{ collapsed ? tr('展开趋势') : tr('收起趋势') }}
      </n-button>
    </div>
    <template v-if="!collapsed">
      <div v-if="peak" ref="canvas" class="usage-chart" aria-hidden="true" />
      <div v-else class="rt-t2 no-data">{{ tr('暂无可绘制的趋势数据，请切换指标或时间粒度。') }}</div>
      <table v-if="showTable" :aria-label="tr('趋势读数')">
        <thead><tr><th>{{ tr('时段') }}</th><th>{{ tr('请求次数') }}</th><th>{{ currency || tr(metrics[metric as keyof typeof metrics]) }}</th></tr></thead>
        <tbody>
          <tr v-for="point in points.filter(item => item.count)" :key="point.time">
            <td><button type="button" @click="emit('pick', point.time)">{{ point.label }}</button></td>
            <td>{{ formatNumber(point.count!) }}</td><td>{{ point.text }}</td>
          </tr>
        </tbody>
      </table>
    </template>
  </section>
</template>

<style scoped>
.trend { padding: var(--rt-space-3) var(--rt-space-4); }
.trend-tools { display: flex; align-items: center; flex-wrap: wrap; gap: var(--rt-space-2); }
.usage-chart { height: clamp(144px, 20vh, 220px); }
.no-data { text-align: center; padding: var(--rt-space-5); }
table { width: 100%; text-align: end; }
th:first-child, td:first-child { text-align: start; }
td button { cursor: pointer; font: inherit; border: none; background: transparent; color: var(--rt-primary); }
</style>
