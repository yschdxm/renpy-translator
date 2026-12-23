import { flushPromises, mount } from '@vue/test-utils'
import { h, KeepAlive, nextTick, ref } from 'vue'
import LogsPage from '../src/pages/LogsPage.vue'
import PageHelp from '../src/components/PageHelp.vue'
import Pager from '../src/components/Pager.vue'
import { afterEach, beforeEach, expect, it, onTestFinished, vi } from 'vitest'
import { NSelect, NSwitch } from 'naive-ui'
import LogSettings from '../src/components/LogSettings.vue'
import { api, toastError } from '../src/api/client'

vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), put: vi.fn() }, copyWithFeedback: vi.fn(), toastError: vi.fn(),
}))
vi.mock('naive-ui', async original => ({
  ...await original<typeof import('naive-ui')>(), useMessage: () => ({}),
}))

const status = { production: true, verbose: false, warning: '', path: '' }
const rows = [
  { time: '12:00:00', level: 'ERROR', panel: 'web', message: 'Alpha\nsecond line' },
  { time: '12:00:00', level: 'INFO', panel: 'web', message: 'Beta' },
  { time: '12:00:01', level: 'INFO', panel: '', message: 'Gamma' },
]
const snapshot = vi.fn()
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
  snapshot.mockReset().mockResolvedValue(rows)
  vi.mocked(api.get).mockImplementation(url => {
    if (url === '/api/logs/status') return Promise.resolve(status) as never
    if (url === '/api/logs?limit=500') return snapshot()
    throw new Error(url)
  })
})
afterEach(() => { vi.clearAllMocks(); vi.useRealTimers() })

it('按级别、模块和文本交叉筛选，时间轴定位详情并暂停跟随', async () => {
  // jsdom 缺少 Naive UI 展开下拉菜单后使用的滚动 API。
  if (!Element.prototype.scrollTo) {
    Element.prototype.scrollTo = vi.fn()
    onTestFinished(() => { Reflect.deleteProperty(Element.prototype, 'scrollTo') })
  }
  const w = mount(LogsPage)
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Gamma')
  const [level, panel] = w.findAllComponents(NSelect)
  async function pick(select: typeof level, label: string) {
    await select.get('.n-base-selection').trigger('click')
    await flushPromises()
    const option = Array.from(document.querySelectorAll<HTMLElement>('.n-base-select-option'))
      .find(node => node.textContent?.trim() === label)
    expect(option).toBeDefined()
    option!.click()
    await flushPromises()
  }
  await pick(level, 'INFO')
  await pick(panel, 'web')
  await flushPromises()
  expect(w.findAll('.log-row')).toHaveLength(1)
  expect(w.get('.log-detail').text()).toContain('Beta')
  await w.get('input[aria-label="搜索日志"]').setValue('ALPHA')
  expect(w.text()).toContain('没有匹配的日志')
  level.vm.$emit('update:value', null)
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('second line')
  await w.get('input[aria-label="搜索日志"]').setValue('')
  await w.get('button[title*="Alpha"]').trigger('click')
  expect(w.get('.log-detail').text()).toContain('Alpha')
  expect(w.get('[aria-label="跟随最新日志"]').attributes('aria-checked')).toBe('false')
  await vi.advanceTimersByTimeAsync(6000)
  expect(snapshot).toHaveBeenCalledTimes(1)
  w.unmount()
})

it('日志页保留第 14 节帮助，仅展开设置时请求状态，收起后卸载并在重开时刷新', async () => {
  const w = mount(LogsPage)
  await flushPromises()
  const toggle = w.get('[aria-label="日志设置"]')
  const requests = () => vi.mocked(api.get).mock.calls.filter(([url]) => url === '/api/logs/status')
  expect(w.getComponent(PageHelp).props('section')).toBe('14')
  expect(requests()).toHaveLength(0)
  expect(w.findComponent(LogSettings).exists()).toBe(false)

  await toggle.trigger('click')
  await flushPromises()
  expect(requests()).toHaveLength(1)
  expect(toggle.attributes('aria-expanded')).toBe('true')
  expect(w.get('a[href="/api/logs/report"]').isVisible()).toBe(true)
  await toggle.trigger('click')
  expect(toggle.attributes('aria-expanded')).toBe('false')
  expect(w.findComponent(LogSettings).exists()).toBe(false)
  expect(requests()).toHaveLength(1)

  vi.mocked(api.get).mockResolvedValueOnce({ ...status, verbose: true })
  await toggle.trigger('click')
  await flushPromises()
  expect(requests()).toHaveLength(2)
  expect(w.getComponent(LogSettings).getComponent(NSwitch).props('value')).toBe(true)
  w.unmount()
})

it('暂停时丢弃过期轮询，刷新失败保留选中行，可重试和恢复跟随', async () => {
  const w = mount(LogsPage)
  await flushPromises()
  let finish!: (data: unknown) => void
  snapshot.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  await vi.advanceTimersByTimeAsync(6500)
  expect(snapshot).toHaveBeenCalledTimes(2)
  await w.findAll('.log-row')[1].trigger('click')
  finish([])
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Beta')
  snapshot.mockRejectedValueOnce(new Error('offline'))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.text()).toContain('日志加载失败')
  expect(w.get('.log-detail').text()).toContain('Beta')
  snapshot.mockResolvedValueOnce([])
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.text()).toContain('暂无日志')
  await w.get('[aria-label="跟随最新日志"]').trigger('click')
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Gamma')
  w.unmount()
  const count = snapshot.mock.calls.length
  await vi.advanceTimersByTimeAsync(6500)
  expect(snapshot).toHaveBeenCalledTimes(count)
})

it('同秒重复项独立可选，跨页定位、刷新和重置筛选时页码与详情一致', async () => {
  const many = Array.from({ length: 54 }, (_, i) => ({ ...rows[1], message: 'row ' + i }))
  snapshot.mockResolvedValue([...many, rows[1], rows[1]])
  const w = mount(LogsPage)
  await flushPromises()
  const pager = w.getComponent(Pager)
  expect(w.findAll('.log-row')).toHaveLength(50)
  expect(w.findAll('button[title*="Beta"]')).toHaveLength(2)
  await w.findAll('button[title*="Beta"]')[0].trigger('click')
  expect(w.findAll('.log-row')[1].attributes('aria-pressed')).toBe('true')
  await w.get('button[title$="row 0"]').trigger('click')
  expect(pager.props('page')).toBe(2)
  expect(w.get('.log-detail').text()).toContain('row 0')
  pager.vm.$emit('update:pageSize', 20)
  await nextTick()
  expect(pager.props('page')).toBe(3)
  pager.vm.$emit('update:page', 2)
  await nextTick()
  expect(w.get('.log-detail').text()).toContain('row 35')
  snapshot.mockResolvedValueOnce([...many, rows[2]])
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('row 35')
  await w.get('input[aria-label="搜索日志"]').setValue('gamma')
  expect(pager.props('page')).toBe(1)
  expect(w.findAll('.log-row')).toHaveLength(1)
  await w.get('.page-filters button').trigger('click')
  expect(pager.props('itemCount')).toBe(55)
  w.unmount()
})

it('同毫秒相同日志滚动后按稳定 ID 保留选择，已淘汰项不能冒用新记录', async () => {
  const entry = (id: string | number) => ({ ...rows[1], id, ts: '2026-12-21T12:00:00.123+08:00' })
  snapshot.mockResolvedValueOnce([entry('a'), entry(0), entry('c')])
  const w = mount(LogsPage)
  await flushPromises()
  await w.findAll('.log-row')[1].trigger('click')
  snapshot.mockResolvedValueOnce([entry(0), entry('c'), entry('d')])
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.findAll('.log-row')[2].attributes('aria-pressed')).toBe('true')
  expect(w.findAll('.timeline-event')[0].attributes('aria-pressed')).toBe('true')
  expect(w.get('.log-detail time').attributes('datetime')).toBe(entry(0).ts)
  expect(w.get('.log-detail time').text()).toContain('12:00:00.123')
  snapshot.mockResolvedValueOnce([entry('c'), entry('d'), entry('e')])
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.findAll('[aria-pressed="true"]')).toHaveLength(0)
  expect(w.text()).toContain('已过期')
  await w.findAll('.timeline-event')[1].trigger('click')
  expect(w.findAll('.log-row')[1].attributes('aria-pressed')).toBe('true')
  expect(w.text()).not.toContain('已过期')
  w.unmount()
})

it('时间线和筛选按 ISO 毫秒区分同秒记录', async () => {
  snapshot.mockResolvedValueOnce(['100', '200', '500'].map(ms => ({
    ...rows[1], id: ms, ts: '2026-12-21T12:00:00.' + ms + '+08:00',
  })))
  const w = mount(LogsPage)
  await flushPromises()
  expect((w.findAll('.timeline-event')[1].element as HTMLElement).style.left).toBe('25%')
  await w.get('input[aria-label="搜索日志"]').setValue('12:00:00.200')
  expect(w.findAll('.log-row')).toHaveLength(1)
  expect(w.get('.log-row time').text()).toBe('12:00:00.200')
  w.unmount()
})

it('KeepAlive 切走停止轮询并丢弃过期快照，重新激活只刷新一次', async () => {
  const active = ref(true)
  let finish!: (rows: unknown) => void
  snapshot.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  const w = mount({ render: () => h(KeepAlive, null, { default: () => active.value ? h(LogsPage) : null }) })
  await flushPromises()
  expect(snapshot).toHaveBeenCalledTimes(1)
  active.value = false
  await nextTick()
  await vi.advanceTimersByTimeAsync(6500)
  expect(snapshot).toHaveBeenCalledTimes(1)
  active.value = true
  await flushPromises()
  expect(snapshot).toHaveBeenCalledTimes(2)
  finish([])
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Gamma')
  w.unmount()
})

it('详细日志切换防重复，写入失败恢复控件并保留服务端值', async () => {
  const w = mount(LogSettings)
  await flushPromises()
  vi.mocked(api.put).mockRejectedValue(new Error('offline'))
  const sw = w.getComponent(NSwitch)
  sw.vm.$emit('update:value', true)
  sw.vm.$emit('update:value', true)
  await flushPromises()
  expect(api.put).toHaveBeenCalledTimes(1)
  expect(toastError).toHaveBeenCalledTimes(1)
  expect(sw.props('value')).toBe(false)
  expect(sw.props('disabled')).toBe(false)
  w.unmount()
})
