import { expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DiagnosticsPage from '../src/pages/DiagnosticsPage.vue'
import { api } from '../src/api/client'

vi.mock('../src/components/PageHeader.vue', () => ({ default: { template: '<header />' } }))
vi.mock('../src/api/client', () => ({ api: { get: vi.fn() }, toastError: vi.fn() }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({}), useDialog: () => ({}),
}))

it('诊断页只取选中详情，迟到的响应不能盖掉手动选择，零命中与未知分开显示', async () => {
  const entries = [1, 2].map(id => ({
    id, model: 'fixture-' + id, task_type: 'ui', ok: id === 2, attempt: 1,
    ts: '2026-12-21 12:00:00', duration_ms: 90,
    usage: { prompt_tokens: 12, completion_tokens: 3, prompt_cache_hit_tokens: id === 2 ? 0 : undefined },
  }))
  let finish!: (value: unknown) => void
  const pending = new Promise(resolve => { finish = resolve })
  vi.mocked(api.get).mockResolvedValueOnce({ entries })
    .mockReturnValueOnce(pending)
    .mockResolvedValueOnce({ ...entries[0], error: '模拟断流',
      tokens: { input: 120, hit: 35, write: 80, uncached: 5, output: 11, reasoning: 0 } })
  const wrapper = mount(DiagnosticsPage)
  try {
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(2)
    expect(api.get).toHaveBeenLastCalledWith('/api/logs/api/2')
    expect(wrapper.text()).toContain('缓存0')
    expect(wrapper.text()).toContain('缓存—')
    await wrapper.findAll('.ledger .row').find(item => item.text().includes('fixture-1'))!.trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenLastCalledWith('/api/logs/api/1')
    expect(wrapper.get('.inspector').text()).toContain('模拟断流')
    expect(wrapper.get('.inspector').text()).toContain('↑120 ↓11 缓存35')
    expect(wrapper.get('.inspector').text()).toContain('缓存写入 80')
    expect(wrapper.get('.inspector').text()).toContain('输出中思考 0')
    finish(entries[1])
    await flushPromises()
    expect(wrapper.get('.inspector').text()).toContain('模拟断流')
  } finally {
    wrapper.unmount()
  }
})
