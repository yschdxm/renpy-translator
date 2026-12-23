import { afterEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { api } from '../src/api/client'
import RequestInspector from '../src/components/RequestInspector.vue'

const get = vi.spyOn(api, 'get')
const entry = {
  id: 1, duration_ms: 450, attempt: 2, ts: '2026-12-19T04:00:01', task_type: 'dialogue',
  ok: true, request: { model: 'mock-a', messages: [
    { role: 'user', content: '内容' }, { role: 'system', content: ['示例'] },
  ], tools: [{ name: 'test' }] },
  response: { choices: [{ message: { tool_calls: [{ name: 'submit' }] } }] },
  meta: { batch_id: 'batch1', request_id: 'req1', job_id: 'job1', batch_size: 2, ttfb_ms: 1200,
    tool_rounds: 1, retry_reason: 'timeout', stage: 'retry' },
  usage: { prompt_tokens: 100, completion_tokens: 20, prompt_tokens_details: { cached_tokens: 50 } },
}
enableAutoUnmount(afterEach)
afterEach(() => { vi.unstubAllGlobals(); vi.resetAllMocks() })

it('展示请求、响应、用量、工具调用和链路，支持换行、查看原始 JSON 与复制', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined)
  vi.stubGlobal('navigator', { clipboard: { writeText } })
  get.mockResolvedValue(entry)
  const page = mount(RequestInspector, { props: { id: 1 } })
  await flushPromises()
  const buttons = (label: string) => page.findAll('button').filter(b => b.text() === label)
  for (const part of ['450ms', '1.2s', '↑100 ↓20 缓存50', '内容','示例','tool_call','submit','job1',
    'batch1','req1','timeout','工具轮','对话翻译','tools:']) expect(page.text()).toContain(part)
  await buttons('不换行')[0].trigger('click')
  expect(page.find('.json.wrap').exists()).toBe(false)
  for (const button of buttons('原始 JSON')) await button.trigger('click')
  expect(page.text()).toContain('"model": "mock-a"')
  expect(page.find('.msg').exists()).toBe(false)
  await buttons('复制')[0].trigger('click')
  expect(JSON.parse(writeText.mock.calls[0][0])).toEqual(entry.request)
  writeText.mockRejectedValueOnce(new Error('denied'))
  await buttons('复制')[1].trigger('click')
  expect(JSON.parse(writeText.mock.calls[1][0])).toEqual(entry.response)
  await page.get('.request-detail').trigger('keydown.esc')
  expect(page.emitted('close')).toHaveLength(1)
})

it('详情失效允许重试，错误详情、未知用量、零命中和分钟精度分别显示', async () => {
  get.mockRejectedValueOnce(new Error('missing'))
  const page = mount(RequestInspector, { props: { id: 2 } })
  await flushPromises()
  expect(page.get('[role=alert]').text()).toContain('请求详情不可用')
  get.mockResolvedValueOnce({ ...entry, duration_ms: null, usage: {}, ok: false, error: 'timeout-2' })
  await page.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(page.get('.inspector').text()).toContain('timeout-2')
  expect(page.text()).toContain('—')
  get.mockResolvedValueOnce({ ...entry, duration_ms: 126000,
    tokens: { input: 80, output: null, hit: 0, reasoning: 0, write: null } })
  await page.setProps({ id: 3 })
  await flushPromises()
  expect(page.text()).toContain('2.1min')
  expect(page.text()).toContain('↑80 ↓— 缓存0')
  expect(page.text()).toContain('缓存写入 未知')
  get.mockResolvedValueOnce({ ...entry, duration_ms: 720000, usage: { cache_read_input_tokens: 8 } })
  await page.setProps({ id: 4 })
  await flushPromises()
  expect(page.text()).toContain('12min')
  expect(page.text()).toContain('缓存8')
})

it('嵌入弹窗模式隐藏重复头部，保留加载错误重试与 Esc 关闭', async () => {
  get.mockRejectedValueOnce(new Error('missing'))
  const page = mount(RequestInspector, { props: { id: 5, embedded: true } })
  await flushPromises()
  expect(page.find('.detail-head').exists()).toBe(false)
  expect(page.get('[role=alert]').text()).toContain('请求详情不可用')
  get.mockResolvedValueOnce({ ...entry, id: 5 })
  await page.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(page.get('.inspector').text()).toContain('#5')
  await page.get('.request-detail').trigger('keydown.esc')
  expect(page.emitted('close')).toHaveLength(1)
})
