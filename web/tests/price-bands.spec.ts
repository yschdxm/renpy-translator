import { afterEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { NSwitch } from 'naive-ui'
import UsagePrices from '../src/components/UsagePrices.vue'
import { api, ApiError } from '../src/api/client'
import type { Price, PricePeriod } from '../src/lib/usage'

const get = vi.spyOn(api, 'get')
const put = vi.spyOn(api, 'put')
enableAutoUnmount(afterEach)
afterEach(() => vi.resetAllMocks())

const basePrice: Price = {
  config: '甲',
  model: 'mock',
  version: 1,
  currency: 'CNY',
  input: '1',
  output: '2',
  cache_read: null,
  cache_write: null,
}

const samplePeriod: PricePeriod = {
  start: '08:00',
  end: '20:00',
  input: '2.5',
  output: '5',
  cache_read: null,
  cache_write: null,
}

async function mountPrices(items: Price[] = [basePrice]) {
  get.mockResolvedValueOnce({ items })
  const wrapper = mount(UsagePrices, { attachTo: document.body })
  await flushPromises()
  return wrapper
}

function toggleSwitch(wrapper: ReturnType<typeof mount>) {
  const sw = wrapper.findComponent(NSwitch)
  sw.vm.$emit('update:value', !sw.props('value'))
}

function btn(wrapper: ReturnType<typeof mount>, label: string) {
  return wrapper.findAll('button').find(b => b.text().trim() === label)!
}

it('固定单价默认关闭分时开关，历史复选框保持首位，保存省略 periods 和 utc_offset', async () => {
  const page = await mountPrices()
  expect(page.findComponent(NSwitch).props('value')).toBe(false)
  expect(page.find('.price-periods').exists()).toBe(false)
  const checkbox = page.get<HTMLInputElement>('input[type="checkbox"]')
  expect(checkbox.element.parentElement?.textContent).toContain('覆盖历史费用')
  expect(page.get<HTMLSelectElement>('select').element.value).toBe('CNY')

  // 开启后再关闭，无改动时应回到干净状态
  toggleSwitch(page)
  await flushPromises()
  expect(page.find('.price-periods').exists()).toBe(true)
  expect(btn(page, '保存价格').attributes('disabled')).toBeDefined()
  toggleSwitch(page)
  await flushPromises()
  expect(page.find('.price-periods').exists()).toBe(false)
  expect((page.vm as { dirty: boolean }).dirty).toBe(false)

  // 修改默认单价保存时，不传 periods / utc_offset
  put.mockResolvedValueOnce({ ...basePrice, input: '3', version: 2 })
  await page.get('input[aria-label="普通输入"]').setValue('3')
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledTimes(1)
  const payload = put.mock.calls[0][1] as Record<string, unknown>
  expect('periods' in payload).toBe(false)
  expect('utc_offset' in payload).toBe(false)
  expect(payload.input).toBe('3')
})

it('开启分时计价添加时段并保存，默认本地时间 utc_offset 为 null，留空单价为 null', async () => {
  const page = await mountPrices()
  toggleSwitch(page)
  await flushPromises()

  const offsetSelect = page.get<HTMLSelectElement>('select[aria-label="时间基准"]')
  expect(offsetSelect.element.value).toBe('')
  await page.get('input[aria-label="时段 1 开始"]').setValue('08:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('20:00')
  await page.get('input[aria-label="时段 1 普通输入"]').setValue('2.5')
  await page.get('input[aria-label="时段 1 输出"]').setValue('0')

  put.mockResolvedValueOnce({
    ...basePrice,
    version: 2,
    utc_offset: null,
    periods: [{ start: '08:00', end: '20:00', input: '2.5', output: '0', cache_read: null, cache_write: null }],
  })
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledWith('/api/usage/prices', {
    ...basePrice,
    utc_offset: null,
    periods: [{ start: '08:00', end: '20:00', input: '2.5', output: '0', cache_read: null, cache_write: null }],
  })
})

it('支持跨午夜与首尾相接区间，禁止重叠、起止相同和非法 HH:MM', async () => {
  const page = await mountPrices()
  toggleSwitch(page)
  await flushPromises()

  // 非法格式
  await page.get('input[aria-label="时段 1 开始"]').setValue('24:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('08:00')
  expect(page.text()).toContain('时间格式须为 HH:MM')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()

  // 起止相同
  await page.get('input[aria-label="时段 1 开始"]').setValue('09:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('09:00')
  expect(page.text()).toContain('起止时间不能相同')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()

  // 跨午夜重叠：22:00-08:00 与 07:59-09:00
  await page.get('input[aria-label="时段 1 开始"]').setValue('22:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('08:00')
  await btn(page, '添加时段').trigger('click')
  await page.get('input[aria-label="时段 2 开始"]').setValue('07:59')
  await page.get('input[aria-label="时段 2 结束"]').setValue('09:00')
  expect(page.text()).toContain('时段区间重叠')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()

  // 双跨午夜重叠：22:00-08:00 与 23:00-02:00
  await page.get('input[aria-label="时段 2 开始"]').setValue('23:00')
  await page.get('input[aria-label="时段 2 结束"]').setValue('02:00')
  expect(page.text()).toContain('时段区间重叠')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()

  // 合法相邻：22:00-08:00 与 08:00-22:00
  await page.get('input[aria-label="时段 2 开始"]').setValue('08:00')
  await page.get('input[aria-label="时段 2 结束"]').setValue('22:00')
  expect(page.text()).not.toContain('时段区间重叠')

  put.mockResolvedValueOnce({
    ...basePrice,
    version: 2,
    utc_offset: null,
    periods: [
      { start: '22:00', end: '08:00', input: null, output: null, cache_read: null, cache_write: null },
      { start: '08:00', end: '22:00', input: null, output: null, cache_read: null, cache_write: null },
    ],
  })
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledTimes(1)
})

it('时段单价校验与默认一致，最多 24 个时段，删空时段阻止保存', async () => {
  const page = await mountPrices()
  toggleSwitch(page)
  await flushPromises()

  await page.get('input[aria-label="时段 1 开始"]').setValue('00:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('01:00')
  await page.get('input[aria-label="时段 1 普通输入"]').setValue('0.0000000000001')
  expect(page.text()).toContain('最多 12 位')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  await page.get('input[aria-label="时段 1 普通输入"]').setValue('0')

  for (let i = 1; i < 24; i++) {
    await btn(page, '添加时段').trigger('click')
  }
  expect(page.findAll('.period-card')).toHaveLength(24)
  expect(btn(page, '添加时段').attributes('disabled')).toBeDefined()

  // 删空所有时段
  for (let i = 0; i < 24; i++) {
    await page.get('.period-card button').trigger('click')
  }
  expect(page.findAll('.period-card')).toHaveLength(0)
  expect(page.text()).toContain('请至少添加一个时段')
  await page.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
})

it('时间基准下拉框包含本地时间与 UTC-12:00 到 UTC+14:00 每 15 分钟选项', async () => {
  const page = await mountPrices([{ ...basePrice, periods: [samplePeriod], utc_offset: 540 }])
  const offsetSelect = page.get<HTMLSelectElement>('select[aria-label="时间基准"]')
  const opts = offsetSelect.findAll('option')
  expect(opts).toHaveLength(106)
  expect(opts[0].attributes('value')).toBe('')
  expect(opts[1].attributes('value')).toBe('-720')
  expect(opts[1].text()).toBe('UTC-12:00')
  expect(opts[105].attributes('value')).toBe('840')
  expect(opts[105].text()).toBe('UTC+14:00')
  expect(offsetSelect.element.value).toBe('540')

  await offsetSelect.setValue('-330')
  put.mockResolvedValueOnce({ ...basePrice, version: 2, periods: [samplePeriod], utc_offset: -330 })
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledWith('/api/usage/prices', {
    ...basePrice,
    periods: [samplePeriod],
    utc_offset: -330,
  })
})

it('取消分时开关保存时省略 periods 和 utc_offset 以恢复固定单价', async () => {
  const page = await mountPrices([{ ...basePrice, periods: [samplePeriod], utc_offset: 480 }])
  expect(page.findComponent(NSwitch).props('value')).toBe(true)
  toggleSwitch(page)
  await flushPromises()
  expect((page.vm as { dirty: boolean }).dirty).toBe(true)

  put.mockResolvedValueOnce({ ...basePrice, version: 2 })
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenCalledTimes(1)
  const payload = put.mock.calls[0][1] as Record<string, unknown>
  expect('periods' in payload).toBe(false)
  expect('utc_offset' in payload).toBe(false)
})

it('保留放弃修改、409 冲突草稿隔离、防重复提交与历史覆盖确认', async () => {
  const initial: Price = { ...basePrice, periods: [samplePeriod], utc_offset: 480 }
  const page = await mountPrices([initial])
  await page.get('input[aria-label="时段 1 普通输入"]').setValue('9.9')
  await page.get('select[aria-label="时间基准"]').setValue('0')
  await btn(page, '放弃修改').trigger('click')
  await flushPromises()
  expect(page.get<HTMLInputElement>('input[aria-label="时段 1 普通输入"]').element.value).toBe('2.5')
  expect(page.get<HTMLSelectElement>('select[aria-label="时间基准"]').element.value).toBe('480')

  // 409 冲突保留时段草稿
  await page.get('input[aria-label="时段 1 普通输入"]').setValue('8.8')
  put.mockRejectedValueOnce(new ApiError(409, 'USAGE_PRICE_CONFLICT', '价格已变更', ''))
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(page.text()).toContain('价格版本已变化')
  expect(page.get<HTMLInputElement>('input[aria-label="时段 1 普通输入"]').element.value).toBe('8.8')
  get.mockResolvedValueOnce({ items: [{ ...basePrice, version: 3 }] })
  await btn(page, '放弃草稿并重新加载').trigger('click')
  await flushPromises()
  expect(page.findComponent(NSwitch).props('value')).toBe(false)

  // 历史覆盖确认 + 防重复提交
  toggleSwitch(page)
  await flushPromises()
  await page.get('input[aria-label="时段 1 开始"]').setValue('10:00')
  await page.get('input[aria-label="时段 1 结束"]').setValue('18:00')
  await page.get('input[type="checkbox"]').setValue(true)
  await page.get('form').trigger('submit')
  expect(page.get('[role="alert"]').text()).toContain('确认用以上单价和币种覆盖历史费用')
  let finish!: (value: unknown) => void
  put.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
  await btn(page, '确认覆盖').trigger('click')
  await btn(page, '确认覆盖').trigger('click')
  expect(put).toHaveBeenCalledTimes(2)
  finish({ ...basePrice, version: 4, history_updated: 2, history_skipped: 0 })
  await flushPromises()
  expect(put.mock.calls[1][1]).toMatchObject({
    overwrite_history: true,
    utc_offset: null,
    periods: [{ start: '10:00', end: '18:00', input: null, output: null, cache_read: null, cache_write: null }],
  })
})
