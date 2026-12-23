import { afterEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { defineComponent, h } from 'vue'
import UsageTrend from '../src/components/UsageTrend.vue'
import { useUsageReport } from '../src/composables/useUsageReport'
import { api } from '../src/api/client'
import { applyPreferences, tr } from '../src/i18n'
import { dateRange, type UsageBucket, type UsageReport } from '../src/lib/usage'

const { chart, create } = vi.hoisted(() => {
  const chart = { on: vi.fn(), setOption: vi.fn(), dispatchAction: vi.fn(), dispose: vi.fn() }
  return { chart, create: vi.fn(() => chart) }
})
vi.mock('../src/components/echarts-utils', () => ({ makeChart: create }))
vi.mock('echarts', () => ({ init: vi.fn() }))
vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/usage', query: {} }) }))
enableAutoUnmount(afterEach)
afterEach(() => { vi.clearAllMocks(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

const metrics = { count: 2, failed: 0, input: 80, output: 20, tokens: 100, cache_read: 30,
  cache_write: 10, cache_rate: 0.375, measured: 2, cache_measured: 2, priced: 2, costs: { USD: '0.00001' } }
const first = { ...metrics, key: 'a', label: 'Alpha', tokens: 70, input: 50 }
const second = { ...metrics, key: 'b', label: 'Beta', tokens: 30, input: 30, output: 0, costs: {} }
const point = { ...metrics, bucket: '2024-02', models: [first, second], projects: [
  { ...metrics, key: 'p1', label: 'Demo' },
] }
const option = () => chart.setOption.mock.lastCall![0]
function open(series: UsageBucket[] = [point]) {
  return mount(UsageTrend, { props: { start: '2024-01-01', end: '2024-03-31', bucket: 'month', series },
    global: { plugins: [createPinia()] } })
}

it('切换分组引发布局通知时，尺寸未变或容器不可见不重复绘制', async () => {
  const { init } = await import('echarts')
  const { makeChart } = await vi.importActual<typeof import('../src/components/echarts-utils')>('../src/components/echarts-utils')
  const resize = vi.fn()
  const disconnect = vi.fn()
  let notify!: (width: number) => void
  vi.stubGlobal('ResizeObserver', class {
    constructor(cb: ResizeObserverCallback) {
      notify = width => cb([{ contentRect: { width, height: 180 } } as ResizeObserverEntry], this)
    }
    disconnect = disconnect
    observe = vi.fn()
    unobserve = vi.fn()
  })
  vi.mocked(init).mockReturnValue({ resize, isDisposed: () => false, dispose: vi.fn() } as unknown as ReturnType<typeof init>)
  const el = document.createElement('div')
  Object.defineProperties(el, { clientWidth: { value: 600 }, clientHeight: { value: 180 } })
  const instance = makeChart(el)
  notify(600)
  notify(0)
  notify(600)
  expect(resize).not.toHaveBeenCalled()
  notify(480)
  notify(480)
  expect(resize).toHaveBeenCalledTimes(1)
  instance.dispose()
  expect(disconnect).toHaveBeenCalledOnce()
})

it('年柱按日历补齐，空档不可点击，时间粒度切换以返回的快照为准', async () => {
  const w = open()
  await w.setProps({ start: '2023-12-20', end: '2025-01-01', bucket: 'year', series: [{ ...point, bucket: '2024' }] })
  expect(option().xAxis.data).toEqual(['2023', '2024', '2025'])
  expect(option().series[0].data).toEqual([null, 70, null])
  const click = chart.on.mock.lastCall![1]
  click({ dataIndex: 0 })
  click({ dataIndex: 1 })
  expect(w.emitted('pick')).toEqual([['2024']])
  const units = w.findAll('.n-button-group button')
  for (const unit of units) await unit.trigger('click')
  expect(w.emitted('update:bucket')).toEqual([['hour'], ['day'], ['month'], ['year']])
  expect(units.map(b => b.attributes('aria-pressed'))).toEqual(['false', 'false', 'false', 'true'])
  await w.setProps({ start: '2024-02-28', end: '2024-03-01', bucket: 'hour',
    series: [{ ...point, bucket: '2024-02-29T03:00' }, { ...point, bucket: '2024-02-28' }] })
  expect(option().xAxis.data).toHaveLength(72)
  expect(option().xAxis.data[27]).toBe('02-29 03:00')
  expect(option().series[0].data[0]).toBeNull()
  expect(option().series[0].data[27]).toBe(70)
})

it('按键而非返回顺序堆叠，图例可切换，更新期间复用图表且相同读数不重绘', async () => {
  const series = [point, { ...point, bucket: '2024-03', models: [second, first] }]
  const w = open(series)
  await flushPromises()
  expect(option().series.map((s: any) => [s.name, s.data])).toEqual([
    ['Alpha', [null, 70, 70]], ['Beta', [null, 30, 30]],
  ])
  const [a, b] = option().series
  expect(a.stack).toBeTruthy()
  expect(b.stack).toBe(a.stack)
  expect(a.itemStyle.color).not.toEqual(b.itemStyle.color)
  const hover = () => option().tooltip.formatter([{ dataIndex: 1 }])
  expect(hover()).toMatch(/Alpha.*70/)
  const marked = option().tooltip.formatter([{ dataIndex: 1, seriesIndex: 1, marker: '◆' }])
  expect(marked).toContain('◆ Beta')
  expect(hover()).toMatch(/Beta.*30/)
  await w.setProps({ series: structuredClone(series) })
  expect(chart.setOption).toHaveBeenCalledTimes(1)
  expect(chart.dispatchAction).not.toHaveBeenCalled()
  const legend = w.get('.trend-legend button')
  await legend.trigger('click')
  expect(chart.dispatchAction.mock.calls).toEqual([
    [{ type: 'updateAxisPointer', currTrigger: 'leave' }], [{ type: 'hideTip' }],
  ])
  expect(chart.dispatchAction.mock.invocationCallOrder[1]).toBeLessThan(chart.setOption.mock.invocationCallOrder[1])
  expect(chart.setOption.mock.lastCall![1]).toMatchObject({ notMerge: true })
  expect(legend.attributes('aria-pressed')).toBe('false')
  expect(hover()).not.toContain('Alpha')
  expect(hover()).toContain('Beta')
  await legend.trigger('click')
  await w.get('[aria-label="趋势分组"]').setValue('project')
  expect(option().series.map((s: any) => s.name)).toEqual(['Demo'])
  expect(hover()).toMatch(/Demo.*100/)
  expect(create).toHaveBeenCalledTimes(1)
  expect(chart.dispose).not.toHaveBeenCalled()
})

it('禁止隐藏最后一个系列，切换到只剩隐藏项的时间范围时自动恢复', async () => {
  const w = open()
  const buttons = w.findAll('.trend-legend button')
  await buttons[0].trigger('click')
  expect(buttons[1].element).toHaveProperty('disabled', true)
  await buttons[1].trigger('click')
  expect(option().series.map((s: any) => s.name)).toEqual(['Beta'])
  await w.setProps({ start: '2024-02-01', end: '2024-02-29', series: [{ ...point, models: [first] }] })
  expect(option().series.map((s: any) => s.name)).toEqual(['Alpha'])
  expect(w.get('.trend-legend button').attributes('aria-pressed')).toBe('true')
  expect(chart.setOption.mock.lastCall![1]).toMatchObject({ notMerge: true })
})

it('只翻译内置项目标签，保留同名用户项目', async () => {
  const w = open([{ ...point, projects: [
    { ...metrics, key: 'none', label: '非项目请求' },
    { ...metrics, key: 'legacy', label: '历史未知项目' },
    { ...metrics, key: 'p1', label: '非项目请求' },
  ] }])
  try {
    await applyPreferences({ ui_locale: 'en' })
    await w.get('.trend-tools select:nth-of-type(2)').setValue('project')
    expect(tr('非项目请求')).not.toBe('非项目请求')
    expect(option().series.map((s: any) => s.name)).toEqual([tr('非项目请求'), tr('历史未知项目'), '非项目请求'])
  } finally {
    await applyPreferences({ ui_locale: 'zh-Hans' })
  }
})

it('缓存读写已包含在输入中，未知与显式零分开，费用保留原精度', async () => {
  const w = open([point, { ...point, bucket: '2024-03', cache_read: null, cache_write: 0 }])
  await w.get('[aria-label="趋势分组"]').setValue('token')
  const breakdown = (i: number) => Object.fromEntries(option().series.map((s: any) => [s.name, s.data[i]]))
  expect(breakdown(1)).toMatchObject({ 普通输入: 40, 缓存读取: 30, 缓存写入: 10, 输出: 20 })
  expect(breakdown(2)).toMatchObject({ 普通输入: null, 缓存读取: null, 缓存写入: 0, 未细分输入: 80 })
  expect(option().tooltip.formatter([{ dataIndex: 2 }])).toMatch(/缓存读取.*未知/)
  await w.get('[aria-label="趋势指标"]').setValue('input')
  expect(Object.values(breakdown(1)).reduce<number>((n, v) => n + Number(v), 0)).toBe(80)
  await w.get('[aria-label="趋势指标"]').setValue('count')
  expect(option().series.map((s: any) => s.data[1])).toEqual([2])
  await w.get('[aria-label="趋势分组"]').setValue('model')
  await w.get('[aria-label="趋势指标"]').setValue('cost:USD')
  expect(option().tooltip.formatter([{ dataIndex: 1 }])).toMatch(/Alpha.*USD 0\.00001/)
  expect(option().tooltip.formatter([{ dataIndex: 1 }])).toMatch(/Beta.*未知/)
  await w.findAll('button').find(b => b.text() === '趋势读数')!.trigger('click')
  expect(w.get('table').text()).toContain('Beta')
  expect(w.get('tbody').text()).toContain('未知')
  await w.get('tbody button').trigger('click')
  expect(w.emitted('pick')).toEqual([['2024-02']])
})

it('保留费用币种，未知费用不当免费，旧版汇总不重复显示读数', async () => {
  const w = open()
  await w.get('[aria-label="趋势指标"]').setValue('cost:USD')
  await w.setProps({ series: [{ ...metrics, bucket: '2024-02', costs: {} }] })
  expect(w.find('.usage-chart').exists()).toBe(false)
  expect(w.get('.no-data').text()).toContain('未知')
  await w.findAll('button').find(b => b.text() === '趋势读数')!.trigger('click')
  expect(w.get('tbody').text()).toContain('未知')
  await w.setProps({ series: [{ ...metrics, bucket: '2024-02', costs: { USD: '0' } }] })
  expect(option().series[0].data).toEqual([null, 0, null])
  expect(w.get('tbody').text().match(/USD 0\.00/g)).toHaveLength(1)
  expect(option().tooltip.formatter([{ dataIndex: 1 }]).match(/USD 0\.00/g)).toHaveLength(1)
})

it('不完整缓存统计和不一致的旧汇总不多算输入', async () => {
  const w = open([{ ...point, cache_measured: 1, measured: 1 },
    { ...point, bucket: '2024-03', cache_read: 80, cache_write: 5 }])
  await w.get('[aria-label="趋势分组"]').setValue('token')
  const values = (index: number) => option().series.map((s: any) => s.data[index])
  expect(values(1)).toEqual([null, 30, 10, 20, 40])
  expect(values(2)).toEqual([null, null, null, 20, 80])
})

function startReport() {
  let state!: ReturnType<typeof useUsageReport>
  mount(defineComponent({ setup() {
    state = useUsageReport()
    return () => h('div')
  } }))
  return state
}
const response: UsageReport = { summary: metrics, series: [point], groups: [], requests: [], total: 0,
  filters: { providers: [], models: [], projects: [], tasks: [] } }

it('快捷范围随月年扩展，自定义范围保持，年和闰月下钻可以逐层撤销', async () => {
  const get = vi.spyOn(api, 'get').mockResolvedValue(response)
  const state = startReport()
  const { filters, history, switchBucket, pickTime, range } = state
  const query = () => new URL(get.mock.lastCall![0], 'http://localhost').searchParams
  await flushPromises()
  switchBucket('month')
  await flushPromises()
  expect(query().get('bucket')).toBe('month')
  expect(filters).toMatchObject({ ...dateRange(365), days: 365 })
  switchBucket('year')
  await flushPromises()
  expect(filters).toMatchObject({ ...dateRange(1825), days: 1825, bucket: 'year' })
  const custom = { start: '2023-01-03', end: '2025-06-15' }
  Object.assign(filters, custom)
  range(0)
  switchBucket('year')
  await flushPromises()
  expect(filters).toMatchObject({ ...custom, days: 0, bucket: 'year' })
  pickTime('2024')
  await flushPromises()
  expect(filters).toMatchObject({ start: '2024-01-01', end: '2024-12-31', bucket: 'month' })
  pickTime('2024-02')
  await flushPromises()
  expect(filters).toMatchObject({ start: '2024-02-01', end: '2024-02-29', bucket: 'day' })
  expect(query().has('hour')).toBe(false)
  Object.assign(filters, history.value.pop())
  expect(filters.bucket).toBe('month')
  Object.assign(filters, history.value.pop())
  expect(filters).toMatchObject({ ...custom, days: 0, bucket: 'year' })
})

it('仅匹配当前查询的成功快照能替换图表与日期，慢响应和失败均保留旧数据', async () => {
  const get = vi.spyOn(api, 'get').mockResolvedValue(response)
  const state = startReport()
  await flushPromises()
  const firstRange = { ...dateRange(1), bucket: 'hour' }
  let resolve!: (value: unknown) => void
  get.mockReturnValueOnce(new Promise(r => { resolve = r }))
  state.range(365)
  await flushPromises()
  expect(state.report.value).toBe(response)
  expect(state.shownRange.value).toEqual(firstRange)
  expect(state.filters.bucket).toBe('month')
  const next = { ...response, series: [], bucket: 'day' }
  get.mockResolvedValueOnce(next)
  state.range(1825)
  await flushPromises()
  expect(state.filters.bucket).toBe('year')
  expect(state.shownRange.value).toEqual({ ...dateRange(1825), bucket: 'day' })
  resolve(response)
  await flushPromises()
  expect(state.report.value).toBe(next)
  get.mockRejectedValueOnce(new Error('timeout'))
  state.range(7)
  await flushPromises()
  expect(state.error.value).toContain('timeout')
  expect(state.report.value).toBe(next)
  expect(state.shownRange.value).toEqual({ ...dateRange(1825), bucket: 'day' })
})


it('无独立缓存写入时保留已知普通输入，混合样本仅把未归属部分单列', async () => {
  const bucket = { ...point, input: 4865, output: 5345, uncached: 4481,
    cache_read: 384, cache_write: null, tokens: 10210 }
  const w = open([bucket])
  await w.get('[aria-label="趋势分组"]').setValue('token')
  const breakdown = () => Object.fromEntries(option().series.map((s: any) => [s.name, s.data[1]]))
  expect(breakdown()).toEqual({ 普通输入: 4481, 缓存读取: 384, 缓存写入: null, 输出: 5345 })
  await w.setProps({ series: [{ ...bucket, count: 3, input: 4900, tokens: 10245 }] })
  expect(breakdown()).toMatchObject({ 普通输入: 4481, 未细分输入: 35 })
  expect(option().tooltip.formatter([{ dataIndex: 1 }])).toMatch(/缓存读取.*384/)
})
