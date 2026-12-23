import { flushPromises, mount } from '@vue/test-utils'
import { h, KeepAlive, nextTick, ref } from 'vue'
import LogsPage from '../src/pages/LogsPage.vue'
import PageHelp from '../src/components/PageHelp.vue'
import Pager from '../src/components/Pager.vue'
import { afterEach, beforeEach, expect, it, onTestFinished, vi } from 'vitest'
import { NInputNumber, NSelect, NSwitch } from 'naive-ui'
import LogSettings from '../src/components/LogSettings.vue'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'
import { api, toastError } from '../src/api/client'

vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), put: vi.fn() }, copyWithFeedback: vi.fn(), toastError: vi.fn(),
}))
vi.mock('naive-ui', async original => ({
  ...await original<typeof import('naive-ui')>(), useMessage: () => ({}),
}))

const status = { production: true, verbose: false, warning: '', path: '', retention_days: 30 }
const rows = [
  { time: '12:00:00', level: 'ERROR', panel: 'web', message: 'Alpha\nsecond line' },
  { time: '12:00:00', level: 'INFO', panel: 'web', message: 'Beta' },
  { time: '12:00:01', level: 'INFO', panel: '', message: 'Gamma' },
]
const pageOf = (entries: unknown[], overrides: Partial<{ cursor: string; reset: boolean; retention_days: number }> = {}) => ({
  entries, cursor: 'c1', reset: true, retention_days: 30, ...overrides,
})
const history = vi.fn()
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] })
  history.mockReset().mockResolvedValue(pageOf(rows))
  vi.mocked(api.get).mockImplementation((url, signal) => {
    if (url === '/api/logs/status') return Promise.resolve(status) as never
    if (url === '/api/logs/history' || url.startsWith('/api/logs/history?cursor=')) return history(url, signal)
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
  expect(w.text()).not.toContain('最近 500 条')
  expect(w.text()).not.toContain('本次运行')
  expect(w.text()).toContain('在「应用日志」中搜索保留期内的日志，按级别和模块筛选。点时间线或列表中的事件查看详情。开启「跟随最新日志」可自动刷新。')
  expect(w.text()).toContain('日志保留天数：30 天')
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
  expect(history).toHaveBeenCalledTimes(1)
  expect(history).toHaveBeenCalledWith('/api/logs/history', expect.any(AbortSignal))
  w.unmount()
})

it('支持 cursor 增量追加、去重、空增量以及 reset 替换并更新保留天数', async () => {
  const e1 = { id: 'e1', ts: '2026-12-21T12:00:00.100+08:00', time: '12:00:00', level: 'INFO', panel: 'web', message: 'First' }
  const e2 = { id: 'e2', ts: '2026-12-21T12:00:01.200+08:00', time: '12:00:01', level: 'INFO', panel: 'web', message: 'Second' }
  const e3 = { id: 'e3', ts: '2026-12-21T12:00:02.300+08:00', time: '12:00:02', level: 'ERROR', panel: 'api', message: 'Third' }
  history.mockResolvedValueOnce(pageOf([e1], { cursor: 'cur+1/=', retention_days: 30 }))
  const w = mount(LogsPage)
  await flushPromises()
  expect(history.mock.calls[0][0]).toBe('/api/logs/history')
  expect(w.findAll('.log-row')).toHaveLength(1)

  // 增量追加含重复 ID
  history.mockResolvedValueOnce(pageOf([e1, e2, e2], { cursor: 'cur+2', reset: false, retention_days: 30 }))
  await vi.advanceTimersByTimeAsync(3000)
  await flushPromises()
  expect(history.mock.calls[1][0]).toBe('/api/logs/history?cursor=' + encodeURIComponent('cur+1/='))
  expect(w.findAll('.log-row')).toHaveLength(2)
  expect(w.get('.log-detail').text()).toContain('Second')

  // 空增量不改变列表和选择
  history.mockResolvedValueOnce(pageOf([], { cursor: 'cur+3', reset: false, retention_days: 30 }))
  await vi.advanceTimersByTimeAsync(3000)
  await flushPromises()
  expect(history.mock.calls[2][0]).toBe('/api/logs/history?cursor=cur%2B2')
  expect(w.findAll('.log-row')).toHaveLength(2)
  expect(w.get('.log-detail').text()).toContain('Second')

  // 暂停后增量追加保留原选中项
  await w.findAll('.log-row')[1].trigger('click')
  expect(w.get('.log-detail').text()).toContain('First')
  history.mockResolvedValueOnce(pageOf([e3], { cursor: 'cur+4', reset: false, retention_days: 30 }))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.findAll('.log-row')).toHaveLength(3)
  expect(w.get('.log-detail').text()).toContain('First')

  // reset=true 全量替换并去重、更新保留天数
  history.mockResolvedValueOnce(pageOf([e3, e3], { cursor: 'cur+5', reset: true, retention_days: 14 }))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.findAll('.log-row')).toHaveLength(1)
  expect(w.text()).toContain('日志保留天数：14 天')
  expect(w.text()).toContain('已过期')
  w.unmount()
})

it('跨日日志在列表中展示日期，同日日志仅展示时间毫秒', async () => {
  history.mockResolvedValueOnce(pageOf([
    { id: 'd1', ts: '2026-12-20T23:59:59.100+08:00', time: '23:59:59', level: 'INFO', panel: 'web', message: 'Yesterday' },
    { id: 'd2', ts: '2026-12-21T00:00:01.200+08:00', time: '00:00:01', level: 'INFO', panel: 'web', message: 'Today' },
  ]))
  const w = mount(LogsPage)
  await flushPromises()
  const times = w.findAll('.log-row time').map(n => n.text())
  expect(times).toEqual(['2026-12-21 00:00:01.200', '2026-12-20 23:59:59.100'])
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
  expect(w.text()).toContain('应用日志按天保存在本机。默认保留 30 天，可在日志设置中调整。')
  expect(w.text()).toContain('生产环境默认只保存错误日志。')
  await toggle.trigger('click')
  expect(toggle.attributes('aria-expanded')).toBe('false')
  expect(w.findComponent(LogSettings).exists()).toBe(false)
  expect(requests()).toHaveLength(1)

  vi.mocked(api.get).mockImplementationOnce(() => Promise.resolve({ ...status, verbose: true }) as never)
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
  history.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  await vi.advanceTimersByTimeAsync(6500)
  expect(history).toHaveBeenCalledTimes(2)
  await w.findAll('.log-row')[1].trigger('click')
  finish(pageOf([]))
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Beta')
  history.mockRejectedValueOnce(new Error('offline'))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.text()).toContain('日志加载失败')
  expect(w.get('.log-detail').text()).toContain('Beta')
  history.mockResolvedValueOnce(pageOf([]))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.text()).toContain('暂无日志')
  history.mockResolvedValueOnce(pageOf(rows))
  await w.get('[aria-label="跟随最新日志"]').trigger('click')
  await flushPromises()
  expect(w.get('.log-detail').text()).toContain('Gamma')
  w.unmount()
  const count = history.mock.calls.length
  await vi.advanceTimersByTimeAsync(6500)
  expect(history).toHaveBeenCalledTimes(count)
})

it('同秒重复项独立可选，跨页定位、刷新和重置筛选时页码与详情一致', async () => {
  const many = Array.from({ length: 54 }, (_, i) => ({ ...rows[1], message: 'row ' + i }))
  history.mockResolvedValue(pageOf([...many, rows[1], rows[1]]))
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
  history.mockResolvedValueOnce(pageOf([...many, rows[2]]))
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
  history.mockResolvedValueOnce(pageOf([entry('a'), entry(0), entry('c')]))
  const w = mount(LogsPage)
  await flushPromises()
  await w.findAll('.log-row')[1].trigger('click')
  history.mockResolvedValueOnce(pageOf([entry(0), entry('c'), entry('d')]))
  await w.get('[aria-label="刷新"]').trigger('click')
  await flushPromises()
  expect(w.findAll('.log-row')[2].attributes('aria-pressed')).toBe('true')
  expect(w.findAll('.timeline-event')[0].attributes('aria-pressed')).toBe('true')
  expect(w.get('.log-detail time').attributes('datetime')).toBe(entry(0).ts)
  expect(w.get('.log-detail time').text()).toContain('12:00:00.123')
  history.mockResolvedValueOnce(pageOf([entry('c'), entry('d'), entry('e')]))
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
  history.mockResolvedValueOnce(pageOf(['100', '200', '500'].map(ms => ({
    ...rows[1], id: ms, ts: '2026-12-21T12:00:00.' + ms + '+08:00',
  }))))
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
  let finish!: (data: unknown) => void
  history.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  const w = mount({ render: () => h(KeepAlive, null, { default: () => active.value ? h(LogsPage) : null }) })
  await flushPromises()
  expect(history).toHaveBeenCalledTimes(1)
  active.value = false
  await nextTick()
  await vi.advanceTimersByTimeAsync(6500)
  expect(history).toHaveBeenCalledTimes(1)
  active.value = true
  await flushPromises()
  expect(history).toHaveBeenCalledTimes(2)
  finish(pageOf([]))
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

it('开发环境隐藏详细日志开关和生产默认提示', async () => {
  vi.mocked(api.get).mockResolvedValueOnce({ ...status, production: false, verbose: true } as never)
  const w = mount(LogSettings)
  await flushPromises()
  expect(w.findComponent(NSwitch).exists()).toBe(false)
  expect(w.text()).toContain('开发环境已启用详细日志')
  expect(w.text()).not.toContain('生产环境默认只保存错误日志。')
  w.unmount()
})

it('保留天数校验 1-3650，延长直接保存，缩短需确认，成功强制刷新历史并中断旧请求', async () => {
  const w = mount(LogsPage)
  await flushPromises()
  await w.get('[aria-label="日志设置"]').trigger('click')
  await flushPromises()
  const settings = w.getComponent(LogSettings)
  const input = settings.getComponent(NInputNumber)
  const saveButton = () => settings.findAll('button').find(b => b.text() === '保存')!

  expect(input.props('value')).toBe(30)
  expect(saveButton().attributes('disabled')).toBeDefined()

  // 非法值禁用保存
  input.vm.$emit('update:value', 0)
  await nextTick()
  expect(saveButton().attributes('disabled')).toBeDefined()
  input.vm.$emit('update:value', 3651)
  await nextTick()
  expect(saveButton().attributes('disabled')).toBeDefined()

  // 延长天数无需确认，直接保存并触发强制刷新（无 cursor，中断在途请求）
  let pendingAbort!: AbortSignal
  history.mockImplementationOnce((_url: string, signal: AbortSignal) => {
    pendingAbort = signal
    return new Promise(() => {})
  })
  await vi.advanceTimersByTimeAsync(3000)
  expect(pendingAbort.aborted).toBe(false)

  vi.mocked(api.put).mockResolvedValueOnce({ ...status, retention_days: 60 } as never)
  history.mockResolvedValueOnce(pageOf(rows, { cursor: 'c-new', retention_days: 60 }))
  input.vm.$emit('update:value', 60)
  await nextTick()
  expect(settings.findComponent(PersistentConfirm).exists()).toBe(false)
  await saveButton().trigger('click')
  await flushPromises()

  expect(api.put).toHaveBeenCalledWith('/api/logs/retention', { days: 60 })
  expect(pendingAbort.aborted).toBe(true)
  expect(history.mock.lastCall![0]).toBe('/api/logs/history')
  expect(w.text()).toContain('日志保留天数：60 天')

  // 缩短天数需要确认
  input.vm.$emit('update:value', 7)
  await nextTick()
  const confirm = settings.getComponent(PersistentConfirm)
  await saveButton().trigger('click')
  await flushPromises()
  expect(document.body.textContent).toContain('缩短期限会删除过期的应用日志，无法撤销。')
  expect(api.put).toHaveBeenCalledTimes(1)
  vi.mocked(api.put).mockRejectedValueOnce(new Error('disk error'))
  const okAfterFail = await confirm.props('onPositiveClick')(new MouseEvent('click'))
  await flushPromises()
  expect(okAfterFail).toBe(false)
  expect(toastError).toHaveBeenCalledTimes(1)
  expect(input.props('value')).toBe(7)

  vi.mocked(api.put).mockResolvedValueOnce({ ...status, retention_days: 7 } as never)
  history.mockResolvedValueOnce(pageOf([rows[2]], { cursor: 'c-short', retention_days: 7 }))
  const okAfterSuccess = await confirm.props('onPositiveClick')(new MouseEvent('click'))
  await flushPromises()
  expect(okAfterSuccess).toBe(true)
  expect(api.put).toHaveBeenLastCalledWith('/api/logs/retention', { days: 7 })
  expect(history.mock.lastCall![0]).toBe('/api/logs/history')
  expect(w.text()).toContain('日志保留天数：7 天')
  expect(w.findAll('.log-row')).toHaveLength(1)
  w.unmount()
})


it('连续读完多批归档，刷新从最后一批的游标继续', async () => {
  history.mockResolvedValueOnce({ ...pageOf([rows[0]]), more: true })
    .mockResolvedValueOnce(pageOf([rows[2]], { cursor: 'last', reset: false }))
  const w = mount(LogsPage)
  await flushPromises()
  expect(w.text()).toContain('Alpha')
  expect(w.text()).toContain('Gamma')
  await vi.advanceTimersByTimeAsync(3000)
  expect(history.mock.calls[2][0]).toBe('/api/logs/history?cursor=last')
  w.unmount()
})

it('切换详细日志保留未提交的保留天数，未编辑时同步服务端新期限', async () => {
  const w = mount(LogSettings)
  await flushPromises()
  const days = w.getComponent(NInputNumber)
  const toggle = w.getComponent(NSwitch)
  vi.mocked(api.put).mockResolvedValueOnce({ ...status, verbose: true, retention_days: 45 } as never)
  toggle.vm.$emit('update:value', true)
  await flushPromises()
  expect(days.props('value')).toBe(45)
  days.vm.$emit('update:value', 15)
  vi.mocked(api.put).mockResolvedValueOnce({ ...status, verbose: false, retention_days: 45 } as never)
  toggle.vm.$emit('update:value', false)
  await flushPromises()
  expect(days.props('value')).toBe(15)
  expect(w.findComponent(PersistentConfirm).exists()).toBe(true)
  w.unmount()
})
