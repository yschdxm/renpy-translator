import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { defineComponent, reactive, ref } from 'vue'
import { createPinia } from 'pinia'
import UsagePage from '../src/pages/UsagePage.vue'
import { api } from '../src/api/client'

const route = reactive({ path: '/usage', query: {} as Record<string, unknown> })
vi.mock('vue-router', () => ({ useRoute: () => route }))
vi.mock('../src/components/echarts-utils', () => ({
  makeChart: () => ({ on: vi.fn(), setOption: vi.fn(), dispose: vi.fn() }),
}))
const get = vi.spyOn(api, 'get')
const del = vi.spyOn(api, 'del')
const entry = (id: number) => ({ id, ts: '2026-12-19T09:00:0' + id, task: 'ui', model: 'local',
  ok: true, duration_ms: 120, task_type: 'ui', attempt: 1, request: {}, response: {} })
const data = {
  timeline: [entry(1), entry(2)], requests: [entry(2)], total: 2,
  groups: [], series: [], filters: { providers: [], models: [], tasks: ['ui','name_review','custom'], projects: [] },
  summary: { count: 2, costs: {}, priced: 0, tokens: 24 },
}
enableAutoUnmount(afterEach)
beforeEach(() => {
  route.query = {}
  get.mockImplementation(async path => path.startsWith('/api/usage/report?') ? data : entry(Number(path.split('/').pop())))
})
afterEach(() => { vi.useRealTimers(); vi.resetAllMocks() })
async function open() {
  const wrapper = mount(UsagePage, { attachTo: document.body, global: { plugins: [createPinia()] } })
  await flushPromises()
  return wrapper
}
const detailModal = () => document.querySelector<HTMLElement>('.request-detail-modal')
const detailInspector = () => document.querySelector<HTMLElement>('.request-detail-modal .inspector')
const detailClose = () => document.querySelector<HTMLElement>('.request-detail-modal .n-base-close')

it('时间线可选跨页请求，仅请求选中项，迟到的响应不能覆盖下一次选择', async () => {
  const page = await open()
  expect(get).toHaveBeenCalledTimes(1)
  expect(page.findAll('.timeline-event')).toHaveLength(2)
  expect(page.get('option[value="name_review"]').text()).toBe('人名关联审查')
  expect(page.get('option[value="custom"]').text()).toBe('其他')
  expect(page.get('td.task').text()).toBe('字符串翻译')
  let finish!: (value: unknown) => void
  get.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
  await page.get('.timeline-event').trigger('click')
  const [url, signal] = get.mock.lastCall!
  expect(url).toBe('/api/logs/api/1')
  await page.get('.usage-requests tbody tr').trigger('click')
  await flushPromises()
  expect(signal?.aborted).toBe(true)
  finish(entry(1))
  await flushPromises()
  expect(detailModal()).not.toBeNull()
  expect(detailInspector()?.textContent).toContain('#2')
  const modal = page.findAllComponents({ name: 'Modal' }).find(m => String(m.props('title') || '').startsWith('请求详情'))!
  expect(modal.props('maskClosable')).toBe(false)
  expect(modal.props('closeOnEsc')).toBe(true)
  detailClose()!.click()
  await flushPromises()
  expect(detailInspector()).toBeNull()
  expect(page.get('.usage-requests tbody tr').attributes('aria-selected')).toBe('true')
  await page.get('select[aria-label="任务"]').setValue('name_review')
  expect(get.mock.lastCall![0]).toContain('task=name_review')
})

it('详情弹窗支持 Esc 与关闭按钮，禁止遮罩关闭，关闭后保持选中并恢复滚动位置', async () => {
  const page = await open()
  const scroller = page.get('.page-shell__body').element as HTMLElement
  scroller.scrollTop = 180
  await page.get('.usage-requests tbody tr').trigger('click')
  await flushPromises()
  expect(detailInspector()?.textContent).toContain('#2')
  document.querySelector<HTMLElement>('.n-modal-mask')?.click()
  await flushPromises()
  expect(detailInspector()?.textContent).toContain('#2')
  scroller.scrollTop = 0
  detailInspector()!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
  await flushPromises()
  expect(detailInspector()).toBeNull()
  expect(page.get('.usage-requests tbody tr').attributes('aria-selected')).toBe('true')
  expect(scroller.scrollTop).toBe(180)
  // 再次点击同一行可重新打开
  await page.get('.usage-requests tbody tr').trigger('click')
  await flushPromises()
  expect(detailInspector()?.textContent).toContain('#2')
  scroller.scrollTop = 25
  detailClose()!.click()
  await flushPromises()
  expect(detailInspector()).toBeNull()
  expect(scroller.scrollTop).toBe(180)
})

it('保留旧链接的跨页选中项，拒绝无效编号，筛选变化时收起详情', async () => {
  route.query.logId = ['42']
  const page = await open()
  expect(detailInspector()?.textContent).toContain('#42')
  route.query.logId = '3'
  await flushPromises()
  expect(detailInspector()?.textContent).toContain('#3')
  get.mockClear()
  route.query.logId = '-2'
  await flushPromises()
  expect(get).not.toHaveBeenCalled()
  await page.get('select[aria-label="状态"]').setValue('error')
  await flushPromises()
  expect(detailInspector()).toBeNull()
  expect(page.find('.usage-requests tbody tr[aria-selected="true"]').exists()).toBe(false)
  expect(get.mock.lastCall![0]).toContain('status=error')
})

it('保存警告、确认清理、失败重试与只剩汇总的状态', async () => {
  get.mockResolvedValueOnce({ ...data, warning: 'IOError' })
  const page = await open()
  const button = (label: string) => page.findAll('button').find(b => b.text() === label)!
  expect(page.text()).toContain('调用记录保存失败 · IOError')
  await page.get('.timeline-event').trigger('click')
  await button('清空详情').trigger('click')
  await button('取消').trigger('click')
  expect(del).not.toHaveBeenCalled()
  await button('清空详情').trigger('click')
  del.mockRejectedValueOnce(new Error('error'))
  await button('确认清空').trigger('click')
  await flushPromises()
  expect(page.text()).toContain('清空失败')
  expect(detailInspector()?.textContent).toContain('#1')
  del.mockResolvedValueOnce({})
  get.mockResolvedValueOnce({ ...data, requests: [], timeline: [], total: 0 })
  await button('确认清空').trigger('click')
  await flushPromises()
  expect(del).toHaveBeenCalledWith('/api/logs/api')
  expect(detailInspector()).toBeNull()
  expect(page.text()).toContain('请求明细已清理')
  expect(button('清空详情').attributes('disabled')).toBeDefined()
  expect(page.get('.overview').text()).toContain('24')
})

it('跟随最新仅在页面激活时轮询，手动选中后停止', async () => {
  vi.useFakeTimers({ toFake: ['setInterval','clearInterval'] })
  const show = ref(true)
  const wrapper = mount(defineComponent({
    components: { UsagePage }, setup: () => ({ show }),
    template: '<keep-alive><UsagePage v-if="show" /></keep-alive>',
  }), { global: { plugins: [createPinia()] } })
  await flushPromises()
  await wrapper.get('.inspect-tools input').setValue(true)
  get.mockClear()
  await vi.advanceTimersByTimeAsync(2500)
  expect(get).toHaveBeenCalledTimes(1)
  show.value = false
  await flushPromises()
  await vi.advanceTimersByTimeAsync(5000)
  expect(get).toHaveBeenCalledTimes(1)
  show.value = true
  await flushPromises()
  get.mockClear()
  await vi.advanceTimersByTimeAsync(2500)
  expect(get).toHaveBeenCalledTimes(1)
  await wrapper.get('.timeline-event').trigger('click')
  await flushPromises()
  get.mockClear()
  await vi.advanceTimersByTimeAsync(5000)
  expect(get).not.toHaveBeenCalled()
})


it('清空时废弃仍在传输的查询，旧时间线不得重新出现', async () => {
  const page = await open()
  const click = async (name: string) => page.findAll('button').find(b => b.text() === name)!.trigger('click')
  let finish!: (value: unknown) => void
  get.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
  await page.get('button[aria-label="刷新"]').trigger('click')
  await flushPromises()
  const signal = get.mock.lastCall![1]
  await click('清空详情')
  del.mockResolvedValueOnce({})
  get.mockResolvedValueOnce({ ...data, total: 0, requests: [], timeline: [] })
  await click('确认清空')
  await flushPromises()
  finish(data)
  await flushPromises()
  expect(signal?.aborted).toBe(true)
  expect(page.find('.timeline-event').exists()).toBe(false)
  expect(page.find('tbody').exists()).toBe(false)
  expect(page.get('.overview').text()).toContain('24')
})

it('轮询只更新内容，保留排序和下钻后的视口，并说明漏计的单价', async () => {
  vi.useFakeTimers({ toFake: ['setInterval','clearInterval'] })
  get.mockResolvedValue({ ...data, total: 41 })
  const page = await open()
  const scroll = vi.fn()
  Object.assign(page.get('.ledger').element, { scrollIntoView: scroll })
  page.getComponent({ name: 'UsageTrend' }).vm.$emit('pick', '2026-12-19T09:00')
  await flushPromises()
  await page.get('th.cost button').trigger('click')
  await flushPromises()
  await page.findAll('.n-pagination-item').find(item => item.text() === '2')!.trigger('click')
  await flushPromises()
  scroll.mockClear()
  await page.get('.inspect-tools input').setValue(true)
  await flushPromises()
  get.mockResolvedValueOnce({ ...data, total: 41, missing_prices: { cache_read: 1 },
    requests: [{ ...entry(3), model: 'fresh' }] })
  await vi.advanceTimersByTimeAsync(2500)
  await flushPromises()
  expect(page.get('td.model').text()).toBe('fresh')
  expect(get.mock.lastCall![0]).toContain('sort=cost')
  expect(get.mock.lastCall![0]).toContain('page=2')
  expect(scroll).not.toHaveBeenCalled()
  expect(page.get('.notes').text()).toContain('缓存读取')
  expect(page.get('.notes').text()).toContain('未配置')
})
