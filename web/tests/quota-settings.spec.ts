import { afterEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { api, ApiError } from '../src/api/client'
import QuotaSettings from '../src/components/QuotaSettings.vue'
import { useSessionStore } from '../src/stores/session'
import UsagePage from '../src/pages/UsagePage.vue'

vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/usage', query: {} }) }))
vi.mock('../src/components/echarts-utils', () => ({ makeChart: vi.fn() }))
const get = vi.spyOn(api, 'get')
const put = vi.spyOn(api, 'put')
const post = vi.spyOn(api, 'post')
enableAutoUnmount(afterEach)
afterEach(() => vi.resetAllMocks())

const rates = { concurrency: 5, rpm: 0, tpm: 0 }
const policy = { ...rates, version: 2, groups: {}, limits: [], budgets: [], active: 1, waiting: 2, blocked: false }
const ledger = { page: 1, size: 10, total: 0, items: [] }
const button = (page: VueWrapper, label: string) => page.findAll('button').find(b => b.text() === label)!
const field = (page: VueWrapper, label: string) => page.get<HTMLInputElement>('[aria-label="' + label + '"]')
const day = { scope: 'global', key: '', currency: 'USD', mode: 'strict', period: 'day', utc_offset: 345, limit: '10.20' }
const month = { ...day, scope: 'project', key: 'p', period: 'month' }
const balance = { remaining: null, settled: '0.1', pending: null, reserved: '0', warning: true }
const model = { scope: 'model', key: 'alpha', concurrency: 3, rpm: 7, tpm: 123456, input_cap: 8192 }
const group = { ...rates, scope: 'group', key: 'alpha', input_cap: null }
const other = { ...model, key: 'beta', input_cap: null }
const advanced = { ...policy, groups: { first: 'alpha' }, limits: [model, group, other],
  budgets: [{ ...month, ...balance }, { ...day, ...balance }, { ...day, currency: 'EUR', remaining: '9.1' }] }
const pending = { send_id: 'send/1', version: 7, ts: '2026-12-28T10:00:00Z', config: 'cfg', job_id: 'one',
  model: 'alpha', status: 'pending', reserved: null, actual: null, currency: '', overrun: false }
const entries = { ...ledger, total: 1, items: [pending] }

async function open(p: object = policy, rows: object = ledger) {
  get.mockImplementation(async path => path === '/api/quota/policies' ? p : rows)
  const view = mount(QuotaSettings, { props: { models: ['alpha', 'beta'] } })
  await flushPromises()
  return view
}

it('仅本机主页显示入口，打开后才读取配额，关闭弹窗保护未保存的修改', async () => {
  const pinia = createPinia()
  const session = useSessionStore(pinia)
  session.remote = true
  get.mockImplementation(async path => {
    if (path === '/api/quota/policies') return policy
    if (path.startsWith('/api/quota/ledger')) return ledger
    return { groups: [], requests: [], total: 0, filters: { models: [], projects: [], providers: [], tasks: [] } }
  })
  const page = mount(UsagePage, { global: { plugins: [pinia] } })
  await flushPromises()
  expect(button(page, '配额与预算')).toBeUndefined()
  session.remote = false
  await flushPromises()
  expect(get.mock.calls.some(([url]) => url.startsWith('/api/quota'))).toBe(false)
  await button(page, '配额与预算').trigger('click')
  await flushPromises()
  const modal = page.findAllComponents({ name: 'Modal' }).find(m => m.props('title') === '配额与预算')!
  expect(modal.props('maskClosable')).toBe(false)
  const editor = page.getComponent({ name: 'QuotaSettings' })
  await editor.get('[aria-label="RPM"]').setValue('90')
  document.querySelector<HTMLElement>('.n-modal .n-base-close')!.click()
  await flushPromises()
  expect(document.querySelector('.n-dialog__action .n-button--warning-type')?.textContent).toContain('放弃')
  expect(document.body.textContent).toContain('放弃未保存的修改？')
  Array.from(document.querySelectorAll<HTMLButtonElement>('.n-modal button'))
    .find(b => b.textContent?.trim() === '继续编辑')!.click()
  await flushPromises()
  expect(editor.get<HTMLInputElement>('[aria-label="RPM"]').element.value).toBe('90')
  expect(put).not.toHaveBeenCalled()
  expect(post).not.toHaveBeenCalled()
})

it('修改共享上限、日预算与模型上界保留高级策略和精确金额，过滤统计字段，以返回版本继续保存', async () => {
  const page = await open(advanced)
  expect(page.text()).toContain('未知 USD')
  await field(page, '共享并发上限').setValue('9')
  await field(page, 'RPM').setValue('61')
  await field(page, 'TPM').setValue('888888')
  await field(page, '每日费用上限').setValue('0.000000000000000001')
  await field(page, '模式').setValue('warn')
  await field(page, '模型计费输入上界').setValue('12000')
  put.mockResolvedValueOnce({ ...advanced, version: 3, concurrency: 8 })
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledExactlyOnceWith('/api/quota/policies', {
    concurrency: 9, rpm: 61, tpm: 888888, version: 2, groups: advanced.groups,
    limits: [{ ...model, input_cap: 12000 }, group, other],
    budgets: [month, { ...day, mode: 'warn', limit: '0.000000000000000001' }, { ...day, currency: 'EUR' }],
  })
  expect(field(page, '共享并发上限').element.value).toBe('8')
  expect(page.text()).toContain('已保存')
  await page.get('.cap button').trigger('click')
  await page.get('.row button').trigger('click')
  put.mockResolvedValueOnce(policy)
  await page.get('form').trigger('submit')
  expect(put.mock.lastCall![1]).toMatchObject({ version: 3, limits: [{ ...model, input_cap: null }, group, other],
    budgets: [month, { ...day, currency: 'EUR' }] })
})

it('设置多币种严格预算与模型上界，拒绝重复、无效或缺失值，新增上界合并已有模型限速', async () => {
  const page = await open(advanced)
  await button(page, '添加 · 每日费用上限').trigger('click')
  const last = (label: string) => page.findAll('[aria-label="' + label + '"]').at(-1)!
  await last('币种').setValue('usd')
  await last('每日费用上限').setValue('0')
  await last('模式').setValue('strict')
  await last('UTC').setValue('-480')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  await last('币种').setValue('cny')
  await button(page, '添加 · 模型').trigger('click')
  await last('模型').setValue('alpha')
  await last('模型计费输入上界').setValue('8000')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  await last('模型').setValue('beta')
  await button(page, '添加 · 模型').trigger('click')
  await last('模型').setValue('gamma')
  await last('模型计费输入上界').setValue('9000')
  for (const [key, bad] of [['共享并发上限', '513'], ['RPM', ''], ['TPM', '-1'], ['每日费用上限', '2e3'],
    ['币种', '12'], ['模型计费输入上界', '0'], ['模型', '  ']]) {
    const input = last(key)
    const valid = (input.element as HTMLInputElement).value
    await input.setValue(bad)
    expect(button(page, '保存配置').attributes('disabled')).toBeDefined()
    await page.get('form').trigger('submit')
    expect(put).not.toHaveBeenCalled()
    await input.setValue(valid)
  }
  put.mockResolvedValueOnce(advanced)
  await page.get('form').trigger('submit')
  expect(put.mock.calls[0][1]).toMatchObject({
    budgets: [month, day, { ...day, currency: 'EUR' }, { ...day, currency: 'CNY', utc_offset: -480, limit: '0' }],
    limits: [model, group, { ...other, input_cap: 8000 },
      { scope: 'model', key: 'gamma', concurrency: 0, rpm: 0, tpm: 0, input_cap: 9000 }],
  })
})

it('读取失败可重试，保存期间禁止重复提交，版本冲突保留输入直到明确重新加载', async () => {
  get.mockRejectedValueOnce(new Error('offline'))
  const page = await open()
  expect(page.text()).toContain('offline')
  await button(page, '重试').trigger('click')
  await flushPromises()
  await field(page, 'RPM').setValue('10')
  let fail!: (e: Error) => void
  put.mockReturnValueOnce(new Promise((_, reject) => { fail = reject }))
  await page.get('form').trigger('submit')
  await page.get('form').trigger('submit')
  expect(put).toHaveBeenCalledTimes(1)
  fail(new ApiError(409, 'QUOTA_CONFLICT', 'conflict', ''))
  await flushPromises()
  expect(field(page, 'RPM').element.value).toBe('10')
  expect(button(page, '保存配置').attributes('disabled')).toBeDefined()
  get.mockResolvedValueOnce({ ...policy, rpm: 11 })
  await button(page, '放弃草稿并重新加载').trigger('click')
  await flushPromises()
  expect(field(page, 'RPM').element.value).toBe('11')
})

it('未知费用留空，手动核实保留精度、原记录版本和失败重试键，成功后更新待核对并保留策略草稿', async () => {
  const page = await open(policy, entries)
  await field(page, 'TPM').setValue('32000')
  await button(page, '待核对 (1)').trigger('click')
  expect(page.text()).toContain('实际费用 未知')
  await button(page, '核实费用').trigger('click')
  expect(field(page, '实际费用').element.value).toBe('')
  await field(page, '币种').setValue('usd')
  await field(page, '实际费用').setValue('1.000000000000000001')
  await field(page, '核实依据').setValue(' ')
  await page.get('section form').trigger('submit')
  expect(post).not.toHaveBeenCalled()
  await field(page, '核实依据').setValue('账单 1')
  let fail!: (e: Error) => void
  post.mockReturnValueOnce(new Promise((_, reject) => { fail = reject }))
  await page.get('section form').trigger('submit')
  await page.get('section form').trigger('submit')
  expect(post).toHaveBeenCalledExactlyOnceWith('/api/quota/ledger/send%2F1/reconcile', {
    version: 7, currency: 'USD', actual: '1.000000000000000001', evidence: '账单 1', idempotency_key: expect.any(String),
  })
  fail(new Error('offline'))
  await flushPromises()
  expect(page.text()).toContain('offline')
  expect(field(page, '核实依据').element.value).toBe('账单 1')
  post.mockResolvedValueOnce({ ...pending, status: 'settled' })
  get.mockResolvedValueOnce(ledger)
  await page.get('section form').trigger('submit')
  await flushPromises()
  expect(post.mock.calls[1]).toEqual(post.mock.calls[0])
  expect(page.text()).toContain('暂无数据')
  await button(page, '设置').trigger('click')
  expect(field(page, 'TPM').element.value).toBe('32000')
  expect(put).not.toHaveBeenCalled()
})

it('过期响应不替换已结算记录，只有超出预留的已结算记录能核实，锁定已知币种', async () => {
  let finish!: (result: object) => void
  get.mockResolvedValueOnce({ ...policy, blocked: true }).mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  const page = await open()
  await button(page, '待核对').trigger('click')
  const row = { ...pending, status: 'settled', actual: '0.3', currency: 'CNY', overrun: true, send_id: 'bill-1' }
  get.mockResolvedValueOnce({ ...ledger, total: 2, items: [row, { ...row, send_id: 'bill-2', overrun: false }] })
  await field(page, '状态').setValue('settled')
  await flushPromises()
  finish(entries)
  await flushPromises()
  expect(page.text()).toContain('bill-1')
  expect(page.findAll('button').filter(b => b.text() === '核实费用')).toHaveLength(1)
  await button(page, '核实费用').trigger('click')
  expect(field(page, '币种').element.readOnly).toBe(true)
  expect(field(page, '币种').element.value).toBe('CNY')
  await button(page, '取消').trigger('click')
  expect(post).not.toHaveBeenCalled()
})

it('末页核实零费用后返回上一页，刷新失败保留上次数据并阻止使用过期记录', async () => {
  const page = await open(policy, { ...entries, total: 11 })
  await button(page, '待核对 (11)').trigger('click')
  get.mockResolvedValueOnce({ ...entries, total: 11, page: 2, items: [{ ...pending, send_id: 'last', currency: 'JPY' }] })
  await page.findAll('section .n-pagination-item').find(item => item.text() === '2')!.trigger('click')
  await flushPromises()
  expect(get.mock.lastCall![0]).toBe('/api/quota/ledger?status=pending&page=2&size=10')
  await button(page, '核实费用').trigger('click')
  await field(page, '实际费用').setValue('0')
  await field(page, '核实依据').setValue('账单已免除')
  post.mockResolvedValueOnce({ ...pending, status: 'settled', actual: '0' })
  get.mockResolvedValueOnce({ ...ledger, page: 2, total: 10 }).mockResolvedValueOnce(policy)
    .mockResolvedValueOnce({ ...entries, total: 10 })
  await page.get('section form').trigger('submit')
  await flushPromises()
  expect(post.mock.lastCall![0]).toBe('/api/quota/ledger/last/reconcile')
  expect(post.mock.lastCall![1]).toMatchObject({ actual: '0', currency: 'JPY' })
  expect(get.mock.lastCall![0]).toBe('/api/quota/ledger?status=pending&page=1&size=10')
  expect(page.text()).toContain('send/1')
  get.mockRejectedValueOnce(new Error('offline'))
  await page.get('section button').trigger('click')
  await flushPromises()
  expect(page.text()).toContain('offline')
  expect(page.text()).toContain('send/1')
  expect(button(page, '核实费用').attributes('disabled')).toBeDefined()
})
