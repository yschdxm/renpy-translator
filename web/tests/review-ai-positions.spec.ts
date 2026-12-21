import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NMessageProvider } from 'naive-ui'
import { defineComponent, h } from 'vue'
import ReviewAI from '../src/components/ReviewAI.vue'

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  toastError: vi.fn(),
  message: {
    info: vi.fn(),
    warning: vi.fn(),
    success: vi.fn(),
    error: vi.fn(),
  },
}))

vi.mock('../src/api/client', () => ({
  api: { get: mocks.get, post: mocks.post },
  toastError: mocks.toastError,
  toastOk: vi.fn(),
}))

vi.mock('naive-ui', async (importOriginal) => {
  const actual = await importOriginal<typeof import('naive-ui')>()
  return { ...actual, useMessage: () => mocks.message }
})

interface TerminalResult {
  status: string
  result: Record<string, unknown>
}

const mounted: VueWrapper[] = []

afterEach(() => {
  for (const wrapper of mounted.splice(0)) wrapper.unmount()
  document.body.innerHTML = ''
})

beforeEach(() => {
  vi.clearAllMocks()
})

function preview(overrides: Record<string, unknown> = {}) {
  return {
    total: 5,
    count: 3,
    manual: 1,
    cached: 1,
    digest: 'preview-digest',
    ...overrides,
  }
}

function mountReviewAI(terminal?: TerminalResult, props: Record<string, unknown> = {}) {
  const finished = vi.fn()
  const runJob = vi.fn(async (
    request: () => Promise<unknown>,
    onTerminal?: (status: string, result: Record<string, unknown>) => void | Promise<void>,
  ) => {
    if (!terminal) return
    await request()
    await onTerminal?.(terminal.status, terminal.result)
  })
  const Wrapper = defineComponent({
    setup: () => () => h(NMessageProvider, null, {
      default: () => h(ReviewAI, {
        domain: 'names',
        filters: { tab: 'check' },
        selected: [],
        disabled: false,
        runJob,
        finished,
        ...props,
      }),
    }),
  })
  const wrapper = mount(Wrapper, { attachTo: document.body })
  mounted.push(wrapper)
  return { finished, runJob }
}

function button(label: string) {
  return Array.from(document.body.querySelectorAll<HTMLButtonElement>('button'))
    .find(item => item.textContent?.includes(label))
}

async function openSmartReview() {
  const trigger = button('AI 自动审查')
  expect(trigger).toBeTruthy()
  trigger!.click()
  await flushPromises()
}

describe('ReviewAI Token 预估与完成结果分类', () => {
  it('展示首轮 Token 预估，并在确认发送时携带预览 digest', async () => {
    mocks.post.mockImplementation(async (_url: string, body: Record<string, unknown>) => (
      body?.digest
        ? { job_id: 'job-token' }
        : preview({ token_estimate: { requests: 2, input: 12345, output: 6789 } })
    ))
    const { runJob, finished } = mountReviewAI({
      status: 'succeeded',
      result: { applied: 3, skipped_apply: 0, failed: 0, skipped_stale: 0, manual_needed: 0, advice_count: 1, keys: ['dialogue-1'] },
    })

    await openSmartReview()
    const text = document.body.textContent || ''
    expect(text).toContain('首轮预计 2 次请求')
    expect(text).toContain('输入约 12,345 Token')
    expect(text).toContain('输出约 6,789 Token')
    expect(text).toContain('精审、复核和重试会增加消耗。')
    expect(mocks.post).toHaveBeenCalledWith('/api/current/review/ai', expect.objectContaining({
      domain: 'names',
      mode: 'smart',
      scope: 'filtered',
    }))
    expect(mocks.post.mock.calls[0]![1]).not.toHaveProperty('digest')

    const start = button('开始审查')
    expect(start?.disabled).toBe(false)
    start!.click()
    await flushPromises()

    expect(runJob).toHaveBeenCalledOnce()
    expect(mocks.post).toHaveBeenLastCalledWith('/api/current/review/ai', expect.objectContaining({
      domain: 'names',
      mode: 'smart',
      scope: 'filtered',
      digest: 'preview-digest',
    }))
    expect(finished).toHaveBeenCalledWith(['dialogue-1'], false)
  })

  it('容量溢出时提示缩小范围并禁止开始审查', async () => {
    mocks.post.mockResolvedValue(preview({ count: 2, token_estimate_overflow: true }))
    const { runJob } = mountReviewAI()

    await openSmartReview()

    expect(document.body.textContent).toContain('部分文本超过当前模型的容量，请调整模型配置或缩小送审范围。')
    expect(document.body.textContent).not.toContain('首轮预计')
    const start = button('开始审查')
    expect(start?.disabled).toBe(true)
    start!.click()
    await flushPromises()
    expect(runJob).not.toHaveBeenCalled()
    expect(mocks.post).toHaveBeenCalledTimes(1)
  })

  it.each([
    {
      name: '全部为明确建议或待人工确认',
      counts: { applied: 4, skipped_apply: 0, failed: 0, skipped_stale: 0, manual_needed: 2, advice_count: 3 },
      expected: '已应用 4 条 · 跳过应用 0 条 · 无效或缺失结果 0 条 · 数据变化已跳过 0 条 · 待人工确认 2 条 · 审查建议 3 条',
      level: 'info' as const,
      duration: 7000,
    },
    {
      name: '存在无效或缺失结果',
      counts: { applied: 3, skipped_apply: 1, failed: 2, skipped_stale: 1, manual_needed: 1, advice_count: 2 },
      expected: '已应用 3 条 · 跳过应用 1 条 · 无效或缺失结果 2 条 · 数据变化已跳过 1 条 · 待人工确认 1 条 · 审查建议 2 条',
      level: 'warning' as const,
      duration: 9000,
    },
    {
      name: '存在数据变化而跳过的结果',
      counts: { applied: 2, skipped_apply: 0, failed: 0, skipped_stale: 3, manual_needed: 1, advice_count: 1 },
      expected: '已应用 2 条 · 跳过应用 0 条 · 无效或缺失结果 0 条 · 数据变化已跳过 3 条 · 待人工确认 1 条 · 审查建议 1 条',
      level: 'warning' as const,
      duration: 9000,
    },
  ])('成功完成后按六类展示结果：$name', async ({ counts, expected, level, duration }) => {
    mocks.post.mockImplementation(async (_url: string, body: Record<string, unknown>) => (
      body?.digest ? { job_id: 'job-review' } : preview()
    ))
    const { finished } = mountReviewAI({
      status: 'succeeded',
      result: { ...counts, keys: ['dialogue-1', 'dialogue-2'] },
    })

    await openSmartReview()
    button('开始审查')!.click()
    await flushPromises()

    const notify = level === 'warning' ? mocks.message.warning : mocks.message.info
    const other = level === 'warning' ? mocks.message.info : mocks.message.warning
    expect(notify).toHaveBeenCalledExactlyOnceWith(expected, { duration })
    expect(other).not.toHaveBeenCalled()
    expect(finished).toHaveBeenCalledWith(['dialogue-1', 'dialogue-2'], false)
  })

  it('任务未成功时不展示完成分类，且不向刷新回调传递结果 keys', async () => {
    mocks.post.mockImplementation(async (_url: string, body: Record<string, unknown>) => (
      body?.digest ? { job_id: 'job-review' } : preview()
    ))
    const { finished } = mountReviewAI({
      status: 'failed',
      result: { applied: 3, skipped_apply: 0, failed: 0, skipped_stale: 0, manual_needed: 0, advice_count: 1, keys: ['dialogue-1'] },
    })

    await openSmartReview()
    button('开始审查')!.click()
    await flushPromises()

    expect(mocks.message.info).not.toHaveBeenCalled()
    expect(mocks.message.warning).not.toHaveBeenCalled()
    expect(finished).toHaveBeenCalledWith(undefined, false)
  })
})
