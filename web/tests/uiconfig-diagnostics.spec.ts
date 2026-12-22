import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NButton, NSelect, NSwitch } from 'naive-ui'
import DiagnosticsPage from '../src/pages/DiagnosticsPage.vue'
import { api, toastError } from '../src/api/client'

const messageSpy = {
  success: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
}

const dialogWarningSpy = vi.fn()

vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn(),
}))

vi.mock('../src/composables/usePageScroll', () => ({
  usePageScroll: vi.fn(),
}))

vi.mock('../src/components/PageHeader.vue', () => ({
  default: defineComponent({
    name: 'PageHeaderStub',
    props: ['title'],
    setup(props) {
      return () => h('header', props.title)
    },
  }),
}))

vi.mock('naive-ui', async (importOriginal) => {
  const actual = await importOriginal<typeof import('naive-ui')>()
  return {
    ...actual,
    useMessage: () => messageSpy,
    useDialog: () => ({ warning: dialogWarningSpy }),
  }
})

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

const sampleEntries = [
  {
    id: 1,
    ts: '2026-12-21 12:00:00',
    duration_ms: 450,
    ok: true,
    attempt: 1,
    error: '',
    task_type: 'dialogue',
    model: 'mock-a',
    usage: { prompt_tokens: 100, completion_tokens: 20, cache_read_input_tokens: 50 },
    request: {
      model: 'mock-a',
      messages: [
        { role: 'system', content: '你是翻译助手' },
        { role: 'user', content: [{ type: 'text', text: 'hello' }] },
      ],
      tools: [{ name: 'lookup' }],
    },
    response: {
      choices: [{
        message: {
          content: '你好',
          tool_calls: [{ id: 'tc-1', function: { name: 'lookup' } }],
        },
      }],
    },
    meta: {
      request_id: 'req-1',
      job_id: 'job-1',
      batch_id: 'batch-1',
      stage: 'translate',
      batch_size: 10,
      ttfb_ms: 1200,
      tool_rounds: 1,
      retry_reason: 'none',
    },
  },
  {
    id: 2,
    ts: '2026-12-21 12:02:00',
    duration_ms: 125_000,
    ok: false,
    attempt: 2,
    error: '上游超时',
    task_type: 'unknown_task',
    model: 'mock-b',
    usage: { prompt_tokens: 80, completion_tokens: 0, prompt_tokens_details: { cached_tokens: 10 } },
    request: { messages: [] },
    response: {},
  },
  {
    id: 3,
    ts: '2026-12-21 12:15:00',
    duration_ms: 720_000,
    ok: true,
    attempt: 1,
    error: '',
    task_type: 'ui',
    model: 'mock-c',
    usage: null,
    request: {},
    response: {},
  },
]

describe('DiagnosticsPage 诊断页扩展覆盖', () => {
  const writeText = vi.fn(async () => {})

  beforeEach(() => {
    vi.clearAllMocks()
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('无记录时显示空态且清空详情禁用，存在保存警告时显示错误提示', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ entries: [], warning: '磁盘只读' })
    const wrapper = mount(DiagnosticsPage)
    await flushPromises()
    expect(wrapper.text()).toContain('调用记录保存失败 · 磁盘只读')
    expect(wrapper.text()).toContain('暂无调用记录')
    expect(findButton(wrapper, '清空详情')!.props('disabled')).toBe(true)
  })

  it('展示时长单位(ms/s/min)、用量摘要、工具调用、meta 字段、原始 JSON 与换行切换、复制', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/api?')) return { entries: sampleEntries }
      if (url === '/api/logs/api/3') return sampleEntries[2]
      if (url === '/api/logs/api/2') return sampleEntries[1]
      if (url === '/api/logs/api/1') return sampleEntries[0]
      return {}
    })
    const wrapper = mount(DiagnosticsPage)
    await flushPromises()

    // 列表倒序，#3 在最上
    expect(wrapper.text()).toContain('450ms')
    expect(wrapper.text()).toContain('2.1min')
    expect(wrapper.text()).toContain('12min')
    expect(wrapper.text()).toContain('↑100 ↓20 缓存50')
    expect(wrapper.text()).toContain('↑80 ↓0 缓存10')

    // 点击第一条（id=1）检查 inspector 全部字段
    await wrapper.findAll('.ledger .row').find(r => r.text().includes('mock-a'))!.trigger('click')
    await flushPromises()
    const inspector = wrapper.get('.inspector')
    expect(inspector.text()).toContain('任务 job-1')
    expect(inspector.text()).toContain('批次 batch-1')
    expect(inspector.text()).toContain('请求 req-1')
    expect(inspector.text()).toContain('阶段 translate')
    expect(inspector.text()).toContain('批量 10')
    expect(inspector.text()).toContain('首包 1.2s')
    expect(inspector.text()).toContain('工具轮 1')
    expect(inspector.text()).toContain('重试：none')
    expect(inspector.text()).toContain('tool_call')
    expect(inspector.text()).toContain('tools:')
    // 跟随最新开关因手动点击应被关闭
    expect(wrapper.findComponent(NSwitch).props('value')).toBe(false)

    // 切换换行 / 不换行
    await findButton(wrapper, '不换行')!.trigger('click')
    expect(findButton(wrapper, '换行')).toBeTruthy()

    // 切换请求与响应原始 JSON
    const rawBtns = wrapper.findAllComponents(NButton).filter(b => b.text().trim() === '原始 JSON')
    await rawBtns[0].trigger('click')
    await rawBtns[1].trigger('click')
    await flushPromises()
    expect(inspector.text()).toContain('"model": "mock-a"')

    // 复制请求与响应（含剪贴板失败静默）
    const copyBtns = wrapper.findAllComponents(NButton).filter(b => b.text().trim() === '复制')
    await copyBtns[0].trigger('click')
    expect(writeText).toHaveBeenCalled()
    writeText.mockRejectedValueOnce(new Error('denied'))
    await copyBtns[1].trigger('click')
    await flushPromises()
  })

  it('每日用量展开区分已知与未知缓存命中，筛选触发重载，清空详情弹出确认并执行删除', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/usage')) {
        return [
          {
            day: '2026-12-21', provider: 'deepseek', model: 'm1', task_type: 'dialogue',
            calls: 5, known: 4, input: 1000, output: 200,
            cached: 250, measured: 500, failed: 1, cache_known: 4,
            input_total: 1000, output_total: 200, cached_total: 250, uncached_total: 210,
            written_total: 40, reasoning_total: 33, measurable_ratio: 0.8,
          },
          {
            day: '2026-12-20', provider: 'custom', model: 'm2', task_type: 'ui',
            calls: 2, known: 0, input: 0, output: 0,
            cached: 0, measured: 0, failed: 0, cache_known: 0,
          },
        ]
      }
      if (url.startsWith('/api/logs/api?')) return { entries: [sampleEntries[0]] }
      return sampleEntries[0]
    })
    vi.mocked(api.del).mockResolvedValueOnce({})

    const wrapper = mount(DiagnosticsPage)
    await flushPromises()

    await findButton(wrapper, '每日用量')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('缓存命中 50.0%（上报 4/5）')
    expect(wrapper.text()).toContain('缓存写入 40')
    expect(wrapper.text()).toContain('输出中思考 33')
    expect(wrapper.text()).toContain('可计量请求 80.0%')
    expect(wrapper.text()).toContain('已知输入 未知 / 输出 未知')
    expect(wrapper.text()).toContain('缓存命中 未知（上报 0/2）')

    // 切换任务类型筛选
    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'dialogue')
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith(
      expect.stringContaining('task_type=dialogue'),
      expect.anything(),
    )

    // 清空详情弹窗：取消保护 + 确认删除
    await findButton(wrapper, '清空详情')!.trigger('click')
    expect(dialogWarningSpy).toHaveBeenCalledWith(expect.objectContaining({
      maskClosable: false,
      title: '清空本地 AI 调用详情？',
    }))
    const onPositive = dialogWarningSpy.mock.calls[0][0].onPositiveClick
    await onPositive()
    await flushPromises()
    expect(api.del).toHaveBeenCalledWith('/api/logs/api')
  })

  it('keep-alive 激活时启动定时增量轮询，停用时清理定时器，请求失败提示错误', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/api?after_id=1')) {
        return { entries: [sampleEntries[1]] }
      }
      if (url.startsWith('/api/logs/api?')) {
        return { entries: [sampleEntries[0]] }
      }
      if (url === '/api/logs/api/1') return sampleEntries[0]
      if (url === '/api/logs/api/2') return sampleEntries[1]
      throw new Error('detail fail')
    })

    const Host = defineComponent({
      components: { DiagnosticsPage },
      props: { show: { type: Boolean, default: true } },
      template: '<keep-alive><DiagnosticsPage v-if="show" /></keep-alive>',
    })
    const wrapper = mount(Host)
    await flushPromises()
    expect(wrapper.text()).toContain('mock-a')

    // 推进 2500ms 触发增量轮询
    await vi.advanceTimersByTimeAsync(2500)
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith(
      expect.stringContaining('after_id=1'),
      expect.anything(),
    )

    // 停用后不再轮询
    const callsBefore = vi.mocked(api.get).mock.calls.length
    await wrapper.setProps({ show: false })
    await flushPromises()
    await vi.advanceTimersByTimeAsync(5000)
    expect(vi.mocked(api.get).mock.calls.length).toBe(callsBefore)

    // 刷新失败提示错误
    vi.mocked(api.get).mockRejectedValueOnce(new Error('list fail'))
    await wrapper.setProps({ show: true })
    await flushPromises()
    await vi.advanceTimersByTimeAsync(2500)
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    wrapper.unmount()
  })

  it('覆盖空用量/失败详情、duration 为 null、时间条点击、刷新后选中项消失及清空/用量接口异常', async () => {
    const edgeEntries = [
      {
        id: 10,
        ts: '2026-12-21 13:00:00',
        duration_ms: null,
        ok: false,
        attempt: 1,
        error: '',
        task_type: 'ui',
        model: '',
        usage: {},
        request: { model: 'fallback-model' },
        response: {},
      },
      {
        id: 11,
        ts: '2026-12-21 13:01:00',
        duration_ms: 800,
        ok: false,
        attempt: 2,
        error: '连接重置',
        task_type: 'name',
        model: 'edge-model',
        usage: { prompt_tokens: 10 },
        request: {},
        response: {},
      },
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/usage')) return []
      if (url.startsWith('/api/logs/api?')) return { entries: edgeEntries }
      if (url === '/api/logs/api/10') return edgeEntries[0]
      if (url === '/api/logs/api/11') return edgeEntries[1]
      throw new Error('detail err')
    })

    const wrapper = mount(DiagnosticsPage)
    await flushPromises()
    expect(wrapper.text()).toContain('—')

    // 点击概览时间条切换选中到 id=10
    const bars = wrapper.findAll('.overview .bar')
    expect(bars.length).toBe(2)
    await bars[0].trigger('click')
    await flushPromises()
    expect(wrapper.get('.inspector').text()).toContain('fallback-model')

    // 展开每日用量空态 -> 再验证用量接口异常
    await findButton(wrapper, '每日用量')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('暂无统计')

    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/usage')) throw new Error('usage err')
      if (url.startsWith('/api/logs/api?')) return { entries: [edgeEntries[1]] }
      return edgeEntries[1]
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    // 之前选中的 id=10 不在新列表里，inspector 应清空
    expect(wrapper.find('.inspector').exists()).toBe(false)
    expect(toastError).toHaveBeenCalled()

    // 清空详情失败提示错误
    vi.mocked(api.del).mockRejectedValueOnce(new Error('clear fail'))
    await findButton(wrapper, '清空详情')!.trigger('click')
    const lastCall = dialogWarningSpy.mock.calls.at(-1)![0]
    await lastCall.onPositiveClick()
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('详情请求失败且未过期时提示错误', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url.startsWith('/api/logs/api?')) return { entries: [sampleEntries[0]] }
      throw new Error('detail fetch error')
    })
    mount(DiagnosticsPage)
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })
})
