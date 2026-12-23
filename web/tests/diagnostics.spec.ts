import { beforeEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'
import { NButton, NSelect, NSwitch } from 'naive-ui'
import DiagnosticsPage from '../src/pages/DiagnosticsPage.vue'
import { api } from '../src/api/client'

const route = reactive<{ query: Record<string, unknown> }>({ query: {} })
const routerPush = vi.fn()
const dialogWarning = vi.fn()

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ push: routerPush }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({ default: { template: '<header />' } }))
vi.mock('../src/api/client', () => ({ api: { get: vi.fn(), del: vi.fn() }, toastError: vi.fn() }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({}),
  useDialog: () => ({ warning: dialogWarning }),
}))

beforeEach(() => {
  route.query = {}
  routerPush.mockReset()
  dialogWarning.mockReset()
  vi.mocked(api.get).mockReset()
  vi.mocked(api.del).mockReset()
})

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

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

it('每日用量入口跳转 /usage 并携带当前任务筛选，不在诊断页请求用量接口', async () => {
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url.startsWith('/api/logs/api?')) return { entries: [] }
    return {}
  })
  const wrapper = mount(DiagnosticsPage)
  try {
    await flushPromises()
    await findButton(wrapper, '每日用量')!.trigger('click')
    expect(routerPush).toHaveBeenLastCalledWith({ path: '/usage' })
    expect(wrapper.find('.usage-history').exists()).toBe(false)
    expect(vi.mocked(api.get).mock.calls.some(([url]) => String(url).includes('/api/logs/usage'))).toBe(false)

    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'dialogue')
    await flushPromises()
    await findButton(wrapper, '每日用量')!.trigger('click')
    expect(routerPush).toHaveBeenLastCalledWith({ path: '/usage', query: { task: 'dialogue' } })
  } finally {
    wrapper.unmount()
  }
})

it('支持通过路由 query logId 打开指定详情（即使不在最新列表中）并暂停跟随', async () => {
  const entries = [1, 2].map(id => ({
    id, model: 'fixture-' + id, task_type: 'ui', ok: true, attempt: 1,
    ts: '2026-12-21 12:00:00', duration_ms: 90, usage: null, request: {}, response: {},
  }))
  const targetDetail = {
    id: 99, model: 'older-model', task_type: 'dialogue', ok: false, attempt: 2,
    ts: '2026-12-20 09:00:00', duration_ms: 150, error: '历史断流',
    usage: null, request: { model: 'older-model' }, response: {},
  }
  route.query = { logId: '99' }
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url.startsWith('/api/logs/api?')) return { entries }
    if (url === '/api/logs/api/99') return targetDetail
    return entries[0]
  })
  const wrapper = mount(DiagnosticsPage)
  try {
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/logs/api/99')
    expect(wrapper.findComponent(NSwitch).props('value')).toBe(false)
    expect(wrapper.get('.inspector').text()).toContain('#99')
    expect(wrapper.get('.inspector').text()).toContain('历史断流')

    // 刷新列表后仍保留路由指定的旧记录详情
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('.inspector').text()).toContain('#99')

    // 清理详情确认弹窗语义保留
    vi.mocked(api.del).mockResolvedValueOnce({})
    await findButton(wrapper, '清空详情')!.trigger('click')
    expect(dialogWarning).toHaveBeenCalledWith(expect.objectContaining({
      maskClosable: false,
      title: '清空本地 AI 调用详情？',
    }))
    await dialogWarning.mock.calls[0][0].onPositiveClick()
    await flushPromises()
    expect(api.del).toHaveBeenCalledWith('/api/logs/api')
  } finally {
    wrapper.unmount()
  }
})

it('路由 query logId 变化时切换详情，无效 logId 保持默认跟随最新', async () => {
  const entries = [1, 2].map(id => ({
    id, model: 'fixture-' + id, task_type: 'ui', ok: true, attempt: 1,
    ts: '2026-12-21 12:00:00', duration_ms: 90, usage: null, request: {}, response: {},
  }))
  route.query = { logId: 'invalid' }
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url.startsWith('/api/logs/api?')) return { entries }
    if (url === '/api/logs/api/2') return { ...entries[1], error: '最新记录' }
    if (url === '/api/logs/api/1') return { ...entries[0], ok: false, error: '切换记录' }
    return {}
  })
  const wrapper = mount(DiagnosticsPage)
  try {
    await flushPromises()
    expect(wrapper.findComponent(NSwitch).props('value')).toBe(true)
    expect(api.get).toHaveBeenCalledWith('/api/logs/api/2')

    route.query.logId = '1'
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/logs/api/1')
    expect(wrapper.findComponent(NSwitch).props('value')).toBe(false)
    expect(wrapper.get('.inspector').text()).toContain('切换记录')
  } finally {
    wrapper.unmount()
  }
})
