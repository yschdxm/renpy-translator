import { afterEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { defineComponent } from 'vue'
import { NMessageProvider, NSelect } from 'naive-ui'
import { localDate } from '../src/lib/usage'
import { recordActiveScrollPosition } from '../src/composables/usePageScroll'
import UsagePage from '../src/pages/UsagePage.vue'
import SettingsPage from '../src/pages/SettingsPage.vue'
import UsagePrices from '../src/components/UsagePrices.vue'
import { api, ApiError } from '../src/api/client'

const { route, push, chart } = vi.hoisted(() => ({
  route: { path: '/usage', query: { task: 'ui' } }, push: vi.fn(),
  chart: { on: vi.fn(), setOption: vi.fn(), dispose: vi.fn() },
}))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => route }))
vi.mock('../src/components/echarts-utils', () => ({ makeChart: () => chart }))
const get = vi.spyOn(api, 'get')
const put = vi.spyOn(api, 'put')
enableAutoUnmount(afterEach)
afterEach(() => vi.resetAllMocks())

const summary = { count: 100, failed: 1, input: 1000, output: 200, tokens: 1200, cache_rate: 0.3,
  measured: 9, cache_measured: 7, priced: 2, costs: { CNY: '1.60', USD: '0' } }
const record = { id: 11, ts: '2026-12-18T12:05:00', ok: true, project: '甲', task: 'ui',
  model: 'mock', provider: 'local', input: 0, output: null, duration_ms: 100, config: '渠道一' }
const today = localDate(new Date())
const report = { summary, series: [{ ...summary, bucket: today + 'T12:00' }],
  groups: [{ ...summary, key: 'local', label: '本地' }], total: 12,
  requests: Array.from({ length: 12 }, (_, i) => ({ ...record, id: 11 + i })),
  filters: { providers: ['local'], models: ['mock'], projects: ['甲'], tasks: ['ui'] } }
const price = { config: '甲', model: 'mock', version: 0, currency: 'CNY',
  input: null, output: null, cache_read: null, cache_write: null }

async function openSettings() {
  let items = [price]
  get.mockImplementation(async url => {
    if (url === '/api/configs') return items.map(({ config, model }) => ({
      name: config, model, provider: 'custom', api_base: '', api_key: '', max_context: 8192, max_tokens: 1024,
    }))
    if (url === '/api/config-presets') return []
    if (url.endsWith('/key')) return { api_key: '' }
    if (url === '/api/usage/prices') return { items }
    throw new Error(url)
  })
  const page = mount(defineComponent({
    components: { NMessageProvider, SettingsPage },
    template: '<n-message-provider><settings-page /></n-message-provider>',
  }))
  await flushPromises()
  async function refresh(next: typeof items) {
    items = next
    await page.get('button[title="刷新"]').trigger('click')
    await flushPromises()
  }
  const input = () => page.get<HTMLInputElement>('.usage-prices [aria-label="普通输入"]')
  return { page, refresh, input }
}

it('配置新增和重排保留价格草稿，保存仍指向原配置，之后同步新列表', async () => {
  const { page, refresh, input } = await openSettings()
  await input().setValue('1.250')
  await refresh([{ ...price, config: '乙' }, price])
  expect(input().element.value).toBe('1.250')
  const saved = { ...price, input: '1.250', version: 1 }
  put.mockResolvedValueOnce(saved)
  get.mockResolvedValueOnce({ items: [{ ...price, config: '乙' }, saved] })
  await page.get('form.usage-prices').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledWith('/api/usage/prices', { ...price, input: '1.250' })
  const select = page.getComponent(UsagePrices).getComponent(NSelect)
  expect(select.props('options')).toHaveLength(2)
  expect(select.props('value')).toBe(1)
  expect(input().element.value).toBe('1.250')
})

it.each([[], [{ ...price, model: 'other' }]].map(items => ({ items })))(
  '最后一个配置删除或换模型时保留旧草稿，明确放弃前禁止提交 $items', async ({ items }) => {
    const { page, refresh, input } = await openSettings()
    await input().setValue('9')
    await refresh(items)
    expect(input().element.value).toBe('9')
    expect(page.get('.usage-prices').text()).toContain('甲 · mock')
    await page.get('form.usage-prices').trigger('submit')
    expect(put).not.toHaveBeenCalled()
    await page.get('.price-actions button').trigger('click')
    await flushPromises()
    if (items.length) {
      expect(page.get('.usage-prices').text()).toContain('甲 · other')
      expect(input().element.value).toBe('')
    } else {
      expect(page.find('.usage-prices').exists()).toBe(false)
    }
  })

it('编辑器切换实际模型后同时提示核对容量和价格', async () => {
  const { page } = await openSettings()
  await page.findAll('button').find(b => b.text() === '编辑')!.trigger('click')
  await flushPromises()
  const model = page.findAllComponents(NSelect).find(s => s.props('tag'))!
  model.vm.$emit('update:value', 'other')
  await flushPromises()
  const hint = document.querySelector('.settings-form .settings-alert')?.textContent
  expect(hint).toContain('上下文窗口')
  expect(hint).toContain('更换模型后请重新核对价格')
})

async function openPage() {
  const wrapper = mount(UsagePage, { global: { plugins: [createPinia()] } })
  await flushPromises()
  return wrapper
}
function query() { return new URL(get.mock.lastCall![0], 'http://localhost').searchParams }

it('任务入口保留口径、币种和明细覆盖，点击时间弹窗检查诊断并保持选中', async () => {
  get.mockResolvedValue(report)
  const page = await openPage()
  expect(query().get('task')).toBe('ui')
  expect(query().get('bucket')).toBe('hour')
  expect(page.text()).toContain('已计价 2/100')
  expect(page.text()).toContain('¥ 1.60')
  expect(page.text()).toContain('USD 0.00')
  expect(page.text()).toContain('30.0%')
  expect(page.text()).toContain('可查看 12 条明细')
  await page.get('.usage-requests tbody button').trigger('click')
  await flushPromises()
  expect(get).toHaveBeenLastCalledWith('/api/logs/api/11', expect.any(AbortSignal))
  expect(document.querySelector('.request-detail-modal .inspector')).not.toBeNull()
  const modal = page.findAllComponents({ name: 'Modal' }).find(m => String(m.props('title') || '').startsWith('请求详情'))!
  expect(modal.props('maskClosable')).toBe(false)
  document.querySelector<HTMLElement>('.request-detail-modal .n-base-close')!.click()
  await flushPromises()
  expect(document.querySelector('.request-detail-modal .inspector')).toBeNull()
  expect(page.get('.usage-requests tbody tr').attributes('aria-selected')).toBe('true')
  expect(page.get('option[value="ui"]').text()).toBe('字符串翻译')
  expect(push).not.toHaveBeenCalled()
})

it('普通输入显式零与未填分开，非法十进制不能提交，保存带版本', async () => {
  get.mockResolvedValue({ items: [price] })
  put.mockResolvedValue({ ...price, version: 1, input: '0' })
  const page = mount(UsagePrices)
  await flushPromises()
  const input = page.get('input[aria-label="普通输入"]')
  await input.setValue('-1')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  await input.setValue('0')
  await page.get('form').trigger('submit')
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledTimes(1)
  expect(put).toHaveBeenCalledWith('/api/usage/prices', { ...price, input: '0' })
  expect(page.text()).toContain('已保存')
})

async function click(page: Awaited<ReturnType<typeof openPage>>, label: string) {
  await page.findAll('button').find(element => element.text() === label)!.trigger('click')
  await flushPromises()
}

it('切换日期、任务和状态时回第一页，迟到的旧请求不覆盖新结果', async () => {
  let finish!: (result: unknown) => void
  const slow = new Promise(resolve => { finish = resolve })
  get.mockResolvedValue({ ...report, total: 41 })
  const page = await openPage()
  await page.findAll('.n-pagination-item').find(item => item.text() === '2')!.trigger('click')
  await flushPromises()
  expect(query().get('page')).toBe('2')
  get.mockReturnValueOnce(slow)
  await page.get('select[aria-label="统计范围"]').setValue(7)
  expect(query().get('bucket')).toBe('day')
  expect(query().get('page')).toBe('1')
  const signal = get.mock.lastCall![1]
  await page.get('select[aria-label="任务"]').setValue('')
  await page.get('select[aria-label="状态"]').setValue('error')
  await flushPromises()
  expect(signal?.aborted).toBe(true)
  expect(query().has('task')).toBe(false)
  expect(query().get('status')).toBe('error')
  finish({ ...report, total: 0, requests: [] })
  await flushPromises()
  expect(page.text()).toContain('可查看 41 条明细')
  await page.get('th.cost button').trigger('click')
  await flushPromises()
  expect(query().get('sort')).toBe('cost')
  await page.get('th.cost button').trigger('click')
  await flushPromises()
  expect(query().get('order')).toBe('asc')
  await page.get('select[aria-label="状态"]').setValue('http')
  await page.get('input[aria-label="HTTP 状态码"]').setValue('42')
  expect(page.text()).toContain('请核对')
  await page.get('input[aria-label="HTTP 状态码"]').setValue('429')
  expect(query().get('status')).toBe('429')
  await click(page, '重置')
  expect(query().has('status')).toBe(false)
})

it('查询失败能重试，刷新失败保留结果，已清理与没有请求各有提示', async () => {
  get.mockRejectedValueOnce(new Error('离线')).mockResolvedValueOnce(report)
    .mockRejectedValueOnce(new Error('超时'))
    .mockResolvedValueOnce({ ...report, requests: [], total: 0 })
    .mockResolvedValueOnce({ ...report, summary: { ...summary, count: 0 }, requests: [], total: 0, series: [] })
  const page = await openPage()
  expect(page.text()).toContain('查询失败')
  await click(page, '重试')
  await page.get('button[aria-label="刷新"]').trigger('click')
  expect(page.text()).toContain('刷新失败')
  expect(page.text()).toContain('可查看 12 条明细')
  await page.get('button[aria-label="刷新"]').trigger('click')
  expect(page.text()).toContain('请求明细已清理')
  expect(page.find('.usage-requests').exists()).toBe(false)
  expect(page.text()).toContain('已计价 2/100')
  await page.get('button[aria-label="刷新"]').trigger('click')
  expect(page.text()).toContain('当前范围没有请求')
})

it('切换主题重绘，点击小时柱和键盘读数按钮按原始时段筛选并允许撤销', async () => {
  get.mockResolvedValue(report)
  const page = await openPage()
  const { useThemeStore } = await import('../src/theme/theme')
  const before = chart.setOption.mock.lastCall![0].yAxis.axisLabel.color
  useThemeStore().toggle()
  await flushPromises()
  const option = chart.setOption.mock.lastCall![0]
  expect(option.yAxis.axisLabel.color).not.toBe(before)
  const index = option.series[0].data.indexOf(1200)
  expect(index).toBeGreaterThanOrEqual(0)
  expect(option.series[0].data.filter((v: number | null) => v === null).length).toBeGreaterThan(0)
  expect(option.tooltip.formatter([{ dataIndex: index }])).toContain('1,200')
  chart.on.mock.calls[0][1]({ dataIndex: index })
  await flushPromises()
  expect(query().get('hour')).toBe('12')
  expect(query().get('start')).toBe(today)
  await click(page, '撤销筛选')
  expect(query().has('hour')).toBe(false)
  await page.get('[aria-label="趋势指标"]').setValue('cost:CNY')
  expect(page.text()).toContain('峰值 12:00 · ¥ 1.60')
  await click(page, '趋势读数')
  await page.get('table[aria-label="趋势读数"] button').trigger('click')
  await flushPromises()
  expect(query().get('hour')).toBe('12')
  await click(page, '收起趋势')
  expect(chart.dispose).toHaveBeenCalled()
  await click(page, '展开趋势')
  expect(page.find('.usage-chart').exists()).toBe(true)
})

it('项目按稳定编号、模型按供应商、配置按展开行筛选，日汇总不均摊到小时', async () => {
  get.mockResolvedValue({ ...report, series: [{ ...summary, bucket: '2026-12-18' }], missing_hours: 100,
    groups: [{ ...summary, key: 'local', label: '本地', configs: [{ ...summary, key: '一', label: '渠道一' }] }] })
  const page = await openPage()
  expect(page.text()).toContain('100 次历史请求')
  expect(page.find('.usage-chart').exists()).toBe(false)
  await click(page, '供应商')
  await page.get('[aria-label="配置 · 本地"]').trigger('click')
  await click(page, '渠道一')
  expect(query().get('provider')).toBe('local')
  expect(query().get('config')).toBe('一')
  await click(page, '撤销筛选')
  get.mockResolvedValue({ ...report, groups: [{ ...summary, key: 'local/mock', label: 'local/mock' }] })
  await click(page, '模型')
  await click(page, 'local/mock')
  expect(query().get('model')).toBe('mock')
  expect(query().get('provider')).toBe('local')
  get.mockResolvedValue({ ...report, groups: [{ ...summary, key: 'project-id', label: '更名项目' }] })
  await click(page, '项目')
  await click(page, '更名项目')
  expect(query().get('project')).toBe('project-id')
  expect(page.text()).toContain('更名项目')
})

it('明细附加列区分未知、显式零和失效编号', async () => {
  get.mockResolvedValue({ ...report, requests: [{ ...record, id: null, ok: false, cost: '0', currency: 'CNY',
    duration_ms: 0, speed: 8, ttfb_ms: 0, first_text_ms: null }] })
  const page = await openPage()
  await page.get('summary').trigger('click')
  for (const input of page.findAll('.columns input')) await input.setValue(true)
  expect(page.get('td.input').text()).toBe('0')
  expect(page.get('td.output').text()).toBe('—')
  expect(page.get('td.cost').text()).toBe('¥ 0.00')
  expect(page.get('td.speed').text()).toBe('—')
  expect(page.get('td.ttfb_ms').text()).toBe('0 ms')
  expect(page.get('td.first_text_ms').text()).toBe('—')
  expect(page.find('td.time button').exists()).toBe(false)
})

it('价格校验币种与精度，冲突保留草稿，明确放弃后才重新加载新版本', async () => {
  get.mockResolvedValueOnce({ items: [price] }).mockResolvedValueOnce({ items: [{ ...price, version: 2, output: '6' }] })
  put.mockRejectedValueOnce(new ApiError(409, 'USAGE_PRICE_CONFLICT', '价格已变更', ''))
  const page = mount(UsagePrices)
  await flushPromises()
  const input = page.get('input[aria-label="输出"]')
  expect(page.find('input[aria-label="币种"]').exists()).toBe(false)
  const currency = page.get<HTMLSelectElement>('select[aria-label="币种"]')
  expect(currency.element.value).toBe('CNY')
  await currency.setValue('USD')
  await input.setValue('0.0000000000001')
  await page.get('form').trigger('submit')
  expect(page.text()).toContain('最多 12 位')
  expect(put).not.toHaveBeenCalled()
  await input.setValue('0.000000000001')
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledWith('/api/usage/prices', { ...price, output: '0.000000000001', currency: 'USD' })
  expect(page.text()).toContain('价格版本已变化')
  expect((input.element as HTMLInputElement).value).toBe('0.000000000001')
  await page.get('button').trigger('click')
  await flushPromises()
  expect((input.element as HTMLInputElement).value).toBe('6')
  expect(currency.element.value).toBe('CNY')
  expect(page.text()).toContain('版本 2')
})

it('覆盖历史需勾选和单独确认，取消不提交，保存后恢复仅未来', async () => {
  const original = { ...price, input: '10', version: 1, scope: 3 }
  get.mockResolvedValueOnce({ items: [original] })
  put.mockResolvedValueOnce({ ...original, version: 2, history_updated: 4, history_skipped: 2 })
    .mockResolvedValueOnce({ ...original, version: 3, currency: 'EUR' })
  const page = mount(UsagePrices, { attachTo: document.body })
  await flushPromises()
  const checkbox = page.get<HTMLInputElement>('input[type="checkbox"]')
  expect(checkbox.element.checked).toBe(false)
  await checkbox.setValue(true)
  const button = (label: string) => page.findAll('button').find(b => b.text() === label)!
  await button('保存价格').trigger('click')
  expect(page.get('[role="alert"]').text()).toContain('甲 · mock')
  expect(page.get<HTMLSelectElement>('select').element.disabled).toBe(true)
  expect(document.activeElement).toBe(button('取消').element)
  await page.get('form').trigger('submit')
  await button('取消').trigger('click')
  expect(document.activeElement).toBe(button('保存价格').element)
  expect(put).not.toHaveBeenCalled()
  await button('保存价格').trigger('click')
  await button('确认覆盖').trigger('click')
  await flushPromises()
  expect(put).toHaveBeenCalledExactlyOnceWith('/api/usage/prices', { ...original, overwrite_history: true })
  expect(page.emitted('repriced')).toHaveLength(1)
  expect(page.get('[role="status"]').text()).toContain('已重算请求数 4')
  expect(page.get('[role="status"]').text()).toContain('未重算请求数 2')
  expect(checkbox.element.checked).toBe(false)
  await page.get('select').setValue('EUR')
  await button('保存价格').trigger('click')
  await flushPromises()
  expect(put).toHaveBeenLastCalledWith('/api/usage/prices', { ...original, version: 2, currency: 'EUR' })
  expect(page.text()).not.toContain('未重算请求数')
  expect(page.emitted('repriced')).toHaveLength(1)
})

it('覆盖历史保存失败后保留币种和草稿，重试需要再次确认', async () => {
  get.mockResolvedValueOnce({ items: [{ ...price, currency: 'XYZ' }] })
  put.mockRejectedValueOnce(new Error('离线'))
  const page = mount(UsagePrices, { attachTo: document.body })
  await flushPromises()
  const currency = page.get<HTMLSelectElement>('select')
  expect(currency.element.value).toBe('XYZ')
  await currency.setValue('USD')
  await page.get('[aria-label="普通输入"]').setValue('0')
  await page.get('input[type="checkbox"]').setValue(true)
  await page.get('form').trigger('submit')
  await page.findAll('button').find(b => b.text() === '确认覆盖')!.trigger('click')
  await flushPromises()
  expect(page.get('[role="alert"]').text()).toContain('保存失败')
  expect(currency.element.value).toBe('USD')
  expect(page.get<HTMLInputElement>('[aria-label="普通输入"]').element.value).toBe('0')
  await page.get('form').trigger('submit')
  expect(page.get('[role="alert"]').text()).toContain('甲 · mock · USD')
  await page.findAll('button').find(b => b.text() === '取消')!.trigger('keydown', { key: 'Escape' })
  expect(page.find('[role="alert"]').exists()).toBe(false)
  expect(put).toHaveBeenCalledTimes(1)
})

it('日柱按日历下钻，撤销恢复原日期范围，自定义反向范围不查询', async () => {
  get.mockResolvedValue({ ...report, series: [{ ...summary, bucket: today }] })
  const page = await openPage()
  await page.get('[aria-label="统计范围"]').setValue(30)
  await flushPromises()
  const original = query().get('start')
  const points = chart.setOption.mock.lastCall![0].series[0].data
  expect(points).toHaveLength(30)
  expect(points.slice(0, 29).every((point: unknown) => point === null)).toBe(true)
  chart.on.mock.lastCall![1]({ dataIndex: 29 })
  await flushPromises()
  expect(query().get('start')).toBe(today)
  expect(query().get('bucket')).toBe('hour')
  expect(query().has('hour')).toBe(false)
  await click(page, '撤销筛选')
  expect(query().get('start')).toBe(original)
  await page.get('[aria-label="统计范围"]').setValue(0)
  await flushPromises()
  const calls = get.mock.calls.length
  await page.get('[aria-label="开始日期"]').setValue('2999-02-01')
  expect(page.text()).toContain('请核对起止日期')
  expect(get).toHaveBeenCalledTimes(calls)
  await page.get('[aria-label="结束日期"]').setValue('2999-02-02')
  expect(query().get('bucket')).toBe('day')
})

it('停用时释放图表，回到用量页刷新且恢复滚动、翻页与筛选', async () => {
  get.mockResolvedValue({ ...report, total: 42 })
  const host = mount(defineComponent({
    components: { UsagePage },
    data: () => ({ active: true }),
    template: '<keep-alive><usage-page v-if="active" /></keep-alive>',
  }), { attachTo: document.body, global: { plugins: [createPinia()] } })
  await flushPromises()
  await host.get('[aria-label="供应商"]').setValue('local')
  await flushPromises()
  await host.findAll('.n-pagination-item').find(item => item.text() === '2')!.trigger('click')
  await flushPromises()
  const target = host.get('.page-shell__body').element
  target.scrollTop = 90
  recordActiveScrollPosition('/usage')
  chart.dispose.mockClear()
  await host.setData({ active: false })
  expect(chart.dispose).toHaveBeenCalledTimes(1)
  target.scrollTop = 0
  get.mockClear()
  await host.setData({ active: true })
  await flushPromises()
  expect(get).toHaveBeenCalledTimes(1)
  expect(query().get('page')).toBe('2')
  expect(query().get('provider')).toBe('local')
  expect(target.scrollTop).toBe(90)
})

it('价格列表加载失败与空配置可重试，提交期间防重复，普通错误保留草稿', async () => {
  get.mockRejectedValueOnce(new Error('离线')).mockResolvedValueOnce({ items: [] })
    .mockResolvedValueOnce({ items: [price] })
  let fail!: (error: Error) => void
  put.mockReturnValueOnce(new Promise((_, reject) => { fail = reject }))
  const page = mount(UsagePrices)
  await flushPromises()
  expect(page.text()).toContain('读取价格失败')
  await page.get('button').trigger('click')
  await flushPromises()
  expect(page.text()).toContain('请先保存模型配置')
  await page.get('button').trigger('click')
  await flushPromises()
  const input = page.get('input[aria-label="普通输入"]')
  await input.setValue('12.300')
  await page.get('form').trigger('submit')
  await page.get('form').trigger('submit')
  expect(put).toHaveBeenCalledTimes(1)
  fail(new Error('离线'))
  await flushPromises()
  expect(page.text()).toContain('保存失败')
  expect((input.element as HTMLInputElement).value).toBe('12.300')
  await page.get('button').trigger('click')
  expect((input.element as HTMLInputElement).value).toBe('')
})

it('页面弹窗使用独立价格接口，要求明确放弃修改且不重算历史', async () => {
  get.mockResolvedValueOnce(report).mockResolvedValueOnce({ items: [price] })
  const page = await openPage()
  await click(page, '配置价格')
  expect(get.mock.lastCall![0]).toBe('/api/usage/prices')
  const editor = page.getComponent(UsagePrices)
  const input = editor.get('[aria-label="缓存写入"]')
  await input.setValue('1.5')
  const modal = page.findAllComponents({ name: 'Modal' }).find(m => m.props('title') === '用量计价')!
  const close = document.querySelector<HTMLElement>('.n-modal .n-base-close')!
  close.click()
  await flushPromises()
  close.click()
  await flushPromises()
  expect(modal.props('show')).toBe(true)
  const button = (name: string) => Array.from(document.querySelectorAll<HTMLButtonElement>('.n-modal button'))
    .find(item => item.textContent?.trim() === name)!
  expect(document.querySelector('.n-dialog__action .n-button--warning-type')?.textContent).toContain('放弃')
  button('继续编辑').click()
  await flushPromises()
  expect((input.element as HTMLInputElement).value).toBe('1.5')
  close.click()
  await flushPromises()
  button('放弃并关闭').click()
  await flushPromises()
  expect(modal.props('show')).toBe(false)
  expect(put).not.toHaveBeenCalled()
  expect(get).toHaveBeenCalledTimes(2)
})
