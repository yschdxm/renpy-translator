import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NCheckbox, NInputNumber, NMessageProvider } from 'naive-ui'
import { h, reactive } from 'vue'
import ReviewAI from '../src/components/ReviewAI.vue'

const mocks = vi.hoisted(() => ({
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
  api: { get: vi.fn(), post: mocks.post },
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
    advice_count: 2,
    manual: 1,
    cached: 1,
    digest: 'preview-digest',
    ...overrides,
  }
}

function mountReviewAI(options: {
  domain?: 'names' | 'embedded'
  props?: Record<string, unknown>
  terminal?: TerminalResult
  undoTerminal?: TerminalResult
} = {}) {
  const terminals: TerminalResult[] = []
  if (options.terminal) terminals.push(options.terminal)
  if (options.undoTerminal) terminals.push(options.undoTerminal)
  const initialProps = options.props ?? {}
  const state = reactive({
    domain: (options.domain ?? 'names') as 'names' | 'embedded',
    workspace: (initialProps.workspace ?? 'occurrence') as 'occurrence' | 'role' | 'discovery' | 'project',
    selected: [...((initialProps.selected as string[] | undefined) ?? [])],
    one: initialProps.one as string | undefined,
    filters: { tab: 'check' },
  })
  const finished = vi.fn()
  const runJob = vi.fn(async (
    request: () => Promise<unknown>,
    onTerminal?: (status: string, result: Record<string, unknown>) => void | Promise<void>,
  ) => {
    await request()
    const terminal = terminals.shift()
    if (!terminal) return
    await onTerminal?.(terminal.status, terminal.result)
  })
  const Wrapper = h(NMessageProvider, null, {
    default: () => h(ReviewAI, {
      domain: state.domain,
      workspace: state.workspace,
      filters: state.filters,
      selected: state.selected,
      one: state.one,
      disabled: false,
      runJob,
      finished,
    }),
  })
  const wrapper = mount({ render: () => Wrapper }, { attachTo: document.body })
  mounted.push(wrapper)
  return { wrapper, state, finished, runJob }
}

function mockReviewApi() {
  mocks.post.mockImplementation(async (url: string, body: Record<string, unknown>) => {
    if (url === '/api/current/review/undo') return { job_id: 'job-undo' }
    if (body?.digest) return { job_id: 'job-review' }
    return preview()
  })
}

function button(label: string) {
  return Array.from(document.body.querySelectorAll<HTMLButtonElement>('button'))
    .find(item => item.textContent?.includes(label))
}

function radio(value: string) {
  return Array.from(document.body.querySelectorAll<HTMLInputElement>('input[type="radio"]'))
    .find(item => item.value === value)
}

function lastBody() {
  return mocks.post.mock.calls.at(-1)![1] as Record<string, unknown>
}

async function openAutoReview() {
  const trigger = button('AI 自动审查')
  expect(trigger).toBeTruthy()
  trigger!.click()
  await flushPromises()
}

async function clickButton(label: string) {
  const target = button(label)
  expect(target).toBeTruthy()
  target!.click()
  await flushPromises()
}

async function openAdvanced(wrapper: ReturnType<typeof mountReviewAI>['wrapper']) {
  await clickButton('高级选项')
  expect(wrapper.findComponent(NCheckbox).exists()).toBe(true)
  expect(wrapper.findComponent(NInputNumber).exists()).toBe(true)
}

describe('ReviewAI names 自动审查交互与请求约定', () => {
  it('合并入口，预览建议数并计入实际送审，高级可深度复查和设置预算', async () => {
    mockReviewApi()
    const { wrapper } = mountReviewAI()

    expect(button('AI 自动审查')).toBeTruthy()
    expect(button('AI 智能审查')).toBeUndefined()
    expect(button('AI 深度审查')).toBeUndefined()

    await openAutoReview()
    expect(lastBody()).toMatchObject({
      domain: 'names',
      mode: 'smart',
      scope: 'filtered',
      permission: 'balanced',
      token_budget: 0,
      workspace: 'occurrence',
      keys: [],
    })
    expect(lastBody()).not.toHaveProperty('digest')

    const rendered = document.body.textContent || ''
    expect(rendered).toContain('实际送审 3 条')
    expect(rendered).toContain('其中审查建议 2 条，已计入实际送审数量')
    expect(rendered).toContain('高置信结果自动应用，其余保留为建议或待人工确认。')
    expect(rendered).not.toContain('深度复查（')

    await openAdvanced(wrapper)
    const advancedText = document.body.textContent || ''
    expect(advancedText).toContain('深度复查（逐条深入核对指定范围，包括规则已判定的内容）')
    expect(advancedText).toContain('请求前按估算值检查')
    expect(advancedText).toContain('在途请求')
    expect(advancedText).toContain('超过预算')

    wrapper.findComponent(NCheckbox).vm.$emit('update:checked', true)
    await flushPromises()
    expect(lastBody()).toMatchObject({ mode: 'deep', permission: 'balanced', token_budget: 0 })
    expect(lastBody()).not.toHaveProperty('digest')
    expect(document.body.textContent).toContain('逐条深入核对指定范围，包括规则已判定的内容。')

    wrapper.findComponent(NInputNumber).vm.$emit('update:value', 2500)
    await flushPromises()
    expect(lastBody()).toMatchObject({ mode: 'deep', token_budget: 2500 })

    wrapper.findComponent(NInputNumber).vm.$emit('update:value', null)
    await flushPromises()
    expect(lastBody().token_budget).toBe(0)

    wrapper.findComponent(NInputNumber).vm.$emit('update:value', -50)
    await flushPromises()
    expect(lastBody().token_budget).toBe(0)

    const previewCalls = mocks.post.mock.calls.filter(([, body]) => !(body as Record<string, unknown>)?.digest)
    expect(previewCalls.length).toBeGreaterThanOrEqual(5)
  })

  it('三档应用权限默认 balanced，切换后重新预览且不启动任务', async () => {
    mockReviewApi()
    const { runJob } = mountReviewAI()
    await openAutoReview()

    expect(lastBody().permission).toBe('balanced')
    expect(document.body.textContent).toContain('仅生成建议')
    expect(document.body.textContent).toContain('平衡（推荐）')
    expect(document.body.textContent).toContain('自动应用')

    const beforeSuggest = mocks.post.mock.calls.length
    radio('suggest')!.click()
    await flushPromises()
    expect(lastBody().permission).toBe('suggest')
    expect(lastBody()).not.toHaveProperty('digest')
    expect(mocks.post.mock.calls.length).toBe(beforeSuggest + 1)
    expect(document.body.textContent).toContain('只生成审查建议，由你确认后再应用。')

    radio('auto')!.click()
    await flushPromises()
    expect(lastBody().permission).toBe('auto')
    expect(lastBody()).not.toHaveProperty('digest')
    expect(document.body.textContent).toContain('在安全约束内尽量自动应用，仍保留可撤销批次。')
    expect(runJob).not.toHaveBeenCalled()
  })

  it.each([
    { name: 'occurrence 无勾选默认 filtered', workspace: 'occurrence', selected: [], expected: 'filtered', restricted: false },
    { name: 'occurrence 有勾选默认 selected', workspace: 'occurrence', selected: ['a', 'b'], expected: 'selected', restricted: false },
    { name: 'project 无勾选默认 all', workspace: 'project', selected: [], expected: 'all', restricted: false },
    { name: 'project 有勾选仍优先 selected', workspace: 'project', selected: ['a'], expected: 'selected', restricted: false },
    { name: 'role 有勾选也只允许 filtered', workspace: 'role', selected: ['a'], expected: 'filtered', restricted: true },
    { name: 'discovery 有勾选也只允许 filtered', workspace: 'discovery', selected: ['a'], expected: 'filtered', restricted: true },
  ])('工作区范围：$name', async ({ workspace, selected, expected, restricted }) => {
    mockReviewApi()
    mountReviewAI({ props: { workspace, selected } })
    await openAutoReview()

    expect(lastBody()).toMatchObject({ scope: expected, workspace, keys: selected })
    expect(radio('filtered')!.disabled).toBe(false)
    expect(radio('all')!.disabled).toBe(restricted)
    expect(radio('selected')!.disabled).toBe(restricted || !selected.length)
    if (restricted) {
      expect(document.body.textContent).toContain('只按页面筛选范围审查')
      expect(radio('selected')!.checked).toBe(false)
      expect(radio('all')!.checked).toBe(false)
      expect(radio('filtered')!.checked).toBe(true)
    }
  })
})

describe('ReviewAI 范围失效、embedded 兼容与预算结果', () => {
  it.each([
    { name: '全部撤销勾选', remaining: [] },
    { name: '改变已勾选集合', remaining: ['a'] },
  ])('$name 时关闭预览且不自动扩大范围', async ({ remaining }) => {
    mockReviewApi()
    const { state } = mountReviewAI({ props: { selected: ['a', 'b'] } })
    await openAutoReview()
    expect(lastBody()).toMatchObject({ scope: 'selected', keys: ['a', 'b'] })
    expect(document.body.querySelector('.estimate')).toBeTruthy()
    expect(mocks.post).toHaveBeenCalledTimes(1)

    state.selected = remaining
    await flushPromises()
    await flushPromises()

    expect(mocks.post).toHaveBeenCalledTimes(1)
    expect(document.body.querySelector('.estimate')).toBeFalsy()
    expect(document.body.textContent).not.toContain('实际送审 3 条')
  })

  it('单条核对仅允许 selected，目标失效时关闭预览且不回退到其他范围', async () => {
    mockReviewApi()
    const { state } = mountReviewAI({ props: { one: 'row-1' } })
    expect(button('AI 核对本条')).toBeTruthy()
    expect(button('AI 自动审查')).toBeUndefined()

    await clickButton('AI 核对本条')
    expect(lastBody()).toMatchObject({
      mode: 'one',
      scope: 'selected',
      keys: ['row-1'],
      permission: 'balanced',
      token_budget: 0,
      workspace: 'occurrence',
    })
    expect(document.body.querySelector('.estimate')).toBeTruthy()
    expect(mocks.post).toHaveBeenCalledTimes(1)

    state.one = undefined
    await flushPromises()
    await flushPromises()

    expect(mocks.post).toHaveBeenCalledTimes(1)
    expect(lastBody().scope).toBe('selected')
    expect(lastBody().keys).toEqual(['row-1'])
    expect(document.body.querySelector('.estimate')).toBeFalsy()
  })

  it('切换 workspace 时关闭预览，不沿用旧工作区的范围或自动重发', async () => {
    mockReviewApi()
    const { state } = mountReviewAI({ props: { workspace: 'occurrence', selected: ['a'] } })
    await openAutoReview()
    expect(lastBody()).toMatchObject({ workspace: 'occurrence', scope: 'selected' })
    expect(mocks.post).toHaveBeenCalledTimes(1)

    state.workspace = 'project'
    await flushPromises()
    await flushPromises()

    expect(mocks.post).toHaveBeenCalledTimes(1)
    expect(document.body.querySelector('.estimate')).toBeFalsy()
  })

  it('embedded 保留专用入口和请求字段，勾选后默认只审查选区', async () => {
    mockReviewApi()
    mountReviewAI({ domain: 'embedded', props: { selected: ['1', '2'] } })

    expect(button('AI 智能审查')).toBeTruthy()
    expect(button('AI 深度审查')).toBeTruthy()
    expect(button('AI 自动审查')).toBeUndefined()

    await clickButton('AI 智能审查')
    expect(lastBody()).toMatchObject({ domain: 'embedded', mode: 'smart', scope: 'selected', keys: ['1', '2'] })
    expect(lastBody()).not.toHaveProperty('permission')
    expect(lastBody()).not.toHaveProperty('token_budget')
    expect(lastBody()).not.toHaveProperty('workspace')
    expect(document.body.textContent).not.toContain('其中审查建议')
    expect(document.body.textContent).not.toContain('自动应用权限')
    expect(button('高级选项')).toBeUndefined()
    expect(radio('all')!.disabled).toBe(false)
    expect(radio('selected')!.disabled).toBe(false)

    radio('all')!.click()
    await flushPromises()
    expect(lastBody()).toMatchObject({ domain: 'embedded', scope: 'all' })

    await clickButton('取消')
    await clickButton('AI 深度审查')
    expect(lastBody()).toMatchObject({ domain: 'embedded', mode: 'deep', scope: 'selected' })
  })

  it('展示预算耗尽、Token 实际用量与估算检查说明，并发出 warning', async () => {
    mockReviewApi()
    const { finished } = mountReviewAI({
      terminal: {
        status: 'succeeded',
        result: {
          applied: 2,
          skipped_apply: 1,
          failed: 0,
          skipped_stale: 0,
          manual_needed: 1,
          advice_count: 3,
          budget_reached: true,
          tokens_used: 12345,
          batch_id: 77,
          keys: ['a'],
        },
      },
    })
    await openAutoReview()
    await clickButton('开始审查')

    const summary = '已应用 2 条 · 跳过应用 1 条 · 无效或缺失结果 0 条 · 数据变化已跳过 0 条 · 待人工确认 1 条 · 审查建议 3 条 · 预算已耗尽（已使用 12,345 Token）'
    expect(mocks.message.warning).toHaveBeenCalledExactlyOnceWith(summary, { duration: 9000 })
    expect(mocks.message.info).not.toHaveBeenCalled()
    expect(finished).toHaveBeenCalledWith(['a'], false)

    const expected: Record<string, string> = {
      applied: '2 条',
      skipped_apply: '1 条',
      failed: '0 条',
      skipped_stale: '0 条',
      manual_needed: '1 条',
      advice_count: '3 条',
    }
    for (const [key, value] of Object.entries(expected)) {
      expect(document.body.querySelector('[data-stat="' + key + '"]')?.textContent).toContain(value)
    }
    const budget = document.body.querySelector<HTMLElement>('.budget-result')
    expect(budget).toBeTruthy()
    expect(budget?.dataset.budgetReached).toBe('true')
    expect(budget?.dataset.tokensUsed).toBe('12345')
    expect(budget?.textContent).toContain('12,345')
    expect(budget?.textContent).toContain('预算已耗尽')
    expect(budget?.textContent).toContain('请求前')
    expect(budget?.textContent).toContain('在途请求')
    expect(budget?.textContent).toContain('超过预算')
  })

  it('预算未耗尽时展示 tokens_used 与正常状态', async () => {
    mockReviewApi()
    const { finished } = mountReviewAI({
      terminal: {
        status: 'succeeded',
        result: {
          applied: 3,
          skipped_apply: 0,
          failed: 0,
          skipped_stale: 0,
          manual_needed: 0,
          advice_count: 1,
          budget_reached: false,
          tokens_used: 500,
          keys: ['a'],
        },
      },
    })
    await openAutoReview()
    await clickButton('开始审查')

    expect(mocks.message.info).toHaveBeenCalledExactlyOnceWith(
      '已应用 3 条 · 跳过应用 0 条 · 无效或缺失结果 0 条 · 数据变化已跳过 0 条 · 待人工确认 0 条 · 审查建议 1 条 · 已使用 500 Token',
      { duration: 7000 },
    )
    expect(mocks.message.warning).not.toHaveBeenCalled()
    const budget = document.body.querySelector<HTMLElement>('.budget-result')
    expect(budget?.dataset.budgetReached).toBe('false')
    expect(budget?.textContent).toContain('500')
    expect(budget?.textContent).toContain('预算未耗尽')
    expect(button('撤销')).toBeUndefined()
    expect(finished).toHaveBeenCalledWith(['a'], false)
  })
})

describe('ReviewAI 批次撤销', () => {
  it('按成功结果的 batch_id 精确 POST 撤销，成功后禁用并通知父页面刷新', async () => {
    mockReviewApi()
    const { finished, runJob } = mountReviewAI({
      terminal: {
        status: 'succeeded',
        result: {
          applied: 2,
          skipped_apply: 0,
          failed: 0,
          skipped_stale: 0,
          manual_needed: 0,
          advice_count: 1,
          budget_reached: false,
          tokens_used: 800,
          batch_id: 42,
          keys: ['a'],
        },
      },
      undoTerminal: { status: 'succeeded', result: { keys: ['undo-row'] } },
    })
    await openAutoReview()
    await clickButton('开始审查')
    expect(runJob).toHaveBeenCalledTimes(1)

    await clickButton('撤销自动应用')
    expect(runJob).toHaveBeenCalledTimes(2)
    expect(mocks.post).toHaveBeenCalledWith('/api/current/review/undo', { batch_id: 42 })
    expect(finished).toHaveBeenNthCalledWith(1, ['a'], false)
    expect(finished).toHaveBeenNthCalledWith(2, ['undo-row'], false)
    expect(mocks.message.success).toHaveBeenCalledWith('已撤销本次 AI 自动应用', { duration: 5000 })

    const undoButton = button('已撤销')
    expect(undoButton?.disabled).toBe(true)
    const undoPosts = mocks.post.mock.calls.filter(([url]) => url === '/api/current/review/undo')
    expect(undoPosts).toHaveLength(1)
  })

  it('撤销任务失败时不误报成功，也不额外刷新为已撤销', async () => {
    mockReviewApi()
    const { finished, runJob } = mountReviewAI({
      terminal: {
        status: 'succeeded',
        result: {
          applied: 1,
          skipped_apply: 0,
          failed: 0,
          skipped_stale: 0,
          manual_needed: 0,
          advice_count: 0,
          budget_reached: false,
          tokens_used: 200,
          batch_id: 99,
          keys: ['a'],
        },
      },
      undoTerminal: { status: 'failed', result: {} },
    })
    await openAutoReview()
    await clickButton('开始审查')
    await clickButton('撤销自动应用')

    expect(runJob).toHaveBeenCalledTimes(2)
    expect(mocks.post).toHaveBeenCalledWith('/api/current/review/undo', { batch_id: 99 })
    expect(mocks.message.success).not.toHaveBeenCalled()
    expect(finished).toHaveBeenCalledTimes(1)
    expect(finished).toHaveBeenCalledWith(['a'], false)
    const undoButton = button('撤销自动应用')
    expect(undoButton).toBeTruthy()
    expect(undoButton?.disabled).toBe(false)
  })

  it('撤销接口同步返回结果时直接标记已撤销并刷新', async () => {
    mocks.post.mockImplementation(async (url: string, body: Record<string, unknown>) => {
      if (url === '/api/current/review/undo') return { undone: 1, keys: ['sync-row'] }
      if (body?.digest) return { job_id: 'job-review' }
      return preview()
    })
    const { finished, runJob } = mountReviewAI({
      terminal: {
        status: 'succeeded',
        result: {
          applied: 1,
          skipped_apply: 0,
          failed: 0,
          skipped_stale: 0,
          manual_needed: 0,
          advice_count: 0,
          budget_reached: false,
          tokens_used: 100,
          batch_id: 7,
          keys: ['a'],
        },
      },
    })
    await openAutoReview()
    await clickButton('开始审查')
    await clickButton('撤销自动应用')

    expect(runJob).toHaveBeenCalledTimes(1)
    expect(mocks.post).toHaveBeenCalledWith('/api/current/review/undo', { batch_id: 7 })
    expect(mocks.message.success).toHaveBeenCalledWith('已撤销本次 AI 自动应用', { duration: 5000 })
    expect(finished).toHaveBeenNthCalledWith(1, ['a'], false)
    expect(finished).toHaveBeenNthCalledWith(2, ['sync-row'], false)
    expect(button('已撤销')?.disabled).toBe(true)
  })
})

it.each(['names', 'embedded'] as const)('%s 预览后修改筛选或清空勾选时禁止沿用旧摘要', async domain => {
  mockReviewApi()
  const { state } = mountReviewAI({ domain, props: { selected: ['1'] } })
  const trigger = domain === 'names' ? 'AI 自动审查' : 'AI 智能审查'
  await clickButton(trigger)
  expect(lastBody().scope).toBe('selected')
  state.selected = []
  await flushPromises()
  await vi.waitFor(() => expect(button('开始审查')).toBeUndefined())
  await clickButton(trigger)
  expect(lastBody().scope).toBe('filtered')
  state.filters.tab = 'risk'
  await flushPromises()
  await vi.waitFor(() => expect(button('开始审查')).toBeUndefined())
  expect(mocks.post).toHaveBeenCalledTimes(2)
})

it.each([{ stale: true }, { digest: '' }])('预览不可用时提示重新预览并禁止创建任务 %j', async stale => {
  mocks.post.mockResolvedValueOnce(preview(stale))
  const { runJob } = mountReviewAI({ props: { selected: ['row-1'] } })
  await openAutoReview()
  expect(document.body.textContent).toContain('审查范围或配置已变化，请重新预览')
  expect(button('开始审查')!.disabled).toBe(true)
  await clickButton('开始审查')
  expect(runJob).not.toHaveBeenCalled()
  expect(mocks.post).toHaveBeenCalledTimes(1)
})
