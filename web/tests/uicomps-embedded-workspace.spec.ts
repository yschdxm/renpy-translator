import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NDialogProvider, NMessageProvider } from 'naive-ui'
import EmbeddedWorkspace from '../src/components/EmbeddedWorkspace.vue'
import { useSessionStore } from '../src/stores/session'

const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  toastError: vi.fn(),
}))

const runJobMock = vi.hoisted(() => vi.fn())
const isRunningRef = vi.hoisted(() => ({ value: false }))

vi.mock('../src/api/client', async () => {
  const actual = await vi.importActual<typeof import('../src/api/client')>('../src/api/client')
  return {
    ...actual,
    api: {
      ...actual.api,
      get: apiMocks.get,
      post: apiMocks.post,
    },
    toastError: apiMocks.toastError,
  }
})

vi.mock('../src/composables/useJobTask', async () => {
  const { ref } = await import('vue')
  const running = ref(false)
  return {
    useJobTask: () => ({
      runJob: async (fn: any, cb?: any, opts?: any) => {
        runJobMock(fn, cb, opts)
        const res = await fn()
        if (cb) await cb('succeeded', res)
        return res
      },
      isRunning: running,
      activeJob: ref(null),
      showProgress: vi.fn(),
    }),
  }
})

vi.mock('../src/components/CodeSnippet.vue', () => ({
  default: defineComponent({
    name: 'CodeSnippet',
    props: ['file', 'line', 'literal'],
    template: '<div class="mock-snippet">{{ file }}:{{ line }}</div>',
  }),
}))

vi.mock('../src/components/ReviewAI.vue', () => ({
  default: defineComponent({
    name: 'ReviewAI',
    props: ['domain', 'filters', 'selected', 'one', 'disabled', 'runJob', 'finished'],
    template: '<button class="mock-review-ai" @click="finished && finished()">AI_REVIEW</button>',
  }),
}))

function mountWorkspace(props: Record<string, any> = {}) {
  const Host = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(NDialogProvider, null, {
          default: () => h(EmbeddedWorkspace, props),
        }),
      })
    },
  })
  return mount(Host, { attachTo: document.body })
}

function makePage(overrides: Record<string, any> = {}) {
  return {
    chosen: ['1', '2'],
    tab: 'keep',
    page: 1,
    selected: 2,
    risk: 1,
    counts: { keep: 2, check: 1, risk: 1, drop: 1, selected: 2, done: 2 },
    rows: [
      {
        id: 1,
        file: 'screens.rpy',
        line: 10,
        text: 'Start',
        raw: '"Start"',
        hint: 'button',
        kind: 'screen',
        status: 'pending',
        ai_danger: 0,
        ai_keep: 1,
        ai_reason: '规则: 按钮文字',
        ai_evidence: 'screens.rpy:10',
        apply_path: 'table',
      },
      {
        id: 2,
        file: 'script.rpy',
        line: 25,
        text: 'Hello [p]',
        raw: '"Hello [p]"',
        hint: 'template',
        kind: 'fstring',
        status: 'pending',
        ai_danger: 1,
        ai_keep: 0,
        ai_reason: '',
        ai_evidence: '',
        apply_path: 'wrap',
      },
    ],
    ...overrides,
  }
}

function clickNavTab(label: string) {
  const btn = Array.from(document.body.querySelectorAll('nav button')).find((b) =>
    (b.textContent || '').includes(label)) as HTMLButtonElement | undefined
  if (!btn) throw new Error(`Nav tab not found: ${label}`)
  btn.click()
  return btn
}

function clickButton(label: string, exact = true) {
  const btns = Array.from(document.body.querySelectorAll('button')).filter((b) => {
    const t = b.textContent?.trim() || ''
    return exact ? t === label : t.includes(label)
  })
  const btn = btns[btns.length - 1]
  if (!btn) throw new Error(`Button not found: ${label}`)
  btn.click()
  return btn
}

beforeEach(() => {
  setActivePinia(createPinia())
  apiMocks.get.mockReset()
  apiMocks.post.mockReset()
  apiMocks.toastError.mockReset()
  runJobMock.mockReset()
  isRunningRef.value = false
  document.body.innerHTML = ''
})

afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('EmbeddedWorkspace', () => {
  it('loads initial tab, displays verdicts/methods, switches rows and handles actions & confirmations', async () => {
    const session = useSessionStore()
    session.hasTranslator = true
    const changed = vi.fn()
    const close = vi.fn()

    apiMocks.get.mockResolvedValue({ scanning: false })
    apiMocks.post.mockImplementation(async (url: string, body: any) => {
      if (url === '/api/current/embedded/review/page') {
        if (body.tab === 'done') {
          return makePage({
            tab: 'done',
            rows: [
              { id: 10, file: 'a.rpy', line: 1, text: 'Marked', raw: '"Marked"', hint: '', kind: 'screen', status: 'marked', ai_danger: 0, ai_keep: 1, ai_reason: '', ai_evidence: '', apply_path: 'table' },
              { id: 11, file: 'b.rpy', line: 2, text: 'Skipped', raw: '"Skipped"', hint: '', kind: 'screen', status: 'skipped', ai_danger: 0, ai_keep: 0, ai_reason: '', ai_evidence: '', apply_path: 'table' },
            ],
          })
        }
        if (body.tab === 'selected') {
          return makePage({
            tab: 'selected',
            rows: [
              { id: 20, file: 'c.rpy', line: 3, text: 'Selected item', raw: '"S"', hint: '', kind: 'fstring', status: 'selected', ai_danger: 0, ai_keep: -1, ai_reason: '', ai_evidence: '', apply_path: '' },
            ],
          })
        }
        if (body.tab === 'risk') {
          return makePage({
            tab: 'risk',
            rows: [
              { id: 30, file: 'r.rpy', line: 4, text: 'Risky', raw: '"R"', hint: '', kind: 'python', status: 'pending', ai_danger: 1, ai_keep: 0, ai_reason: '键名', ai_evidence: 'r.rpy:4', apply_path: 'table' },
            ],
          })
        }
        if (body.tab === 'drop') {
          return makePage({
            tab: 'drop',
            rows: [
              { id: 40, file: 'd.rpy', line: 5, text: 'DropMe', raw: '"D"', hint: '', kind: 'python', status: 'pending', ai_danger: 1, ai_keep: 0, ai_reason: 'AI skip', ai_evidence: '', apply_path: 'table' },
            ],
          })
        }
        return makePage({ tab: body.tab || 'keep' })
      }
      return { job_id: 'job-act-1' }
    })

    const w = mountWorkspace({ initialTab: 'keep', onChanged: changed, onClose: close })
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('内嵌文本审查')
    expect(text).toContain('规则 · 建议提取')
    expect(text).toContain('翻译表匹配')
    expect(text).toContain('判定依据 · screens.rpy:10')

    // Click second row in queue (danger + wrap + no reason)
    const queueBtns = Array.from(document.body.querySelectorAll('.queue button')) as HTMLButtonElement[]
    queueBtns[1].click()
    await flushPromises()
    expect(document.body.textContent).toContain('源码翻译标记')
    expect(document.body.textContent).toContain('规则无法确定该文本是否会显示给玩家')

    // Select single danger row opens warning confirm dialog
    clickButton('加入待应用')
    await flushPromises()
    expect(document.body.textContent).toContain('加入待应用 · 1 条')
    clickButton('确认')
    await flushPromises()

    // Direct single skip on row 1 (non-danger)
    queueBtns[0].click()
    await flushPromises()
    clickButton('跳过')
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith(
      '/api/current/embedded/review/action',
      expect.objectContaining({ action: 'skip', ids: [1] }),
    )

    // Bulk select all in keep tab (checkbox select-all)
    const checkboxes = w.findAllComponents({ name: 'Checkbox' })
    checkboxes[0].vm.$emit('update:checked', true)
    await flushPromises()
    expect(document.body.textContent).toContain('已选 2')
    clickButton('加入待应用 2')
    await flushPromises()
    expect(document.body.textContent).toContain('加入待应用 · 2 条')
    clickButton('确认')
    await flushPromises()

    // Switch to done tab & test undo/reset
    clickNavTab('已处理')
    await flushPromises()
    expect(document.body.textContent).toContain('人工 · 已提取')
    expect(document.body.textContent).toContain('撤销提取')
    clickButton('撤销提取')
    await flushPromises()
    clickButton('确认')
    await flushPromises()
    expect(changed).toHaveBeenCalled()

    // Switch to second row in done (skipped -> 撤销跳过)
    const doneBtns = Array.from(document.body.querySelectorAll('.queue button')) as HTMLButtonElement[]
    doneBtns[1].click()
    await flushPromises()
    expect(document.body.textContent).toContain('人工 · 已跳过')
    clickButton('撤销跳过')
    await flushPromises()

    // Switch to selected tab (fstring method, 未判定 verdict, 移出待应用)
    clickNavTab('待应用')
    await flushPromises()
    expect(document.body.textContent).toContain('动态文本模板')
    expect(document.body.textContent).toContain('未判定')
    clickButton('移出待应用')
    await flushPromises()

    // Switch to risk tab & check risk warning text
    clickNavTab('存在风险')
    await flushPromises()
    expect(document.body.textContent).toContain('存在风险 · 同一文本可能参与条件判断')

    // Switch to drop tab & check 非显示用途 label + bulk skip
    clickNavTab('建议跳过')
    await flushPromises()
    expect(document.body.textContent).toContain('非显示用途')
    clickButton('全部跳过', false)
    await flushPromises()
    clickButton('确认')
    await flushPromises()

    // Apply all selected
    clickButton('应用提取', false)
    await flushPromises()
    clickButton('确认')
    await flushPromises()

    // Re-scan directly
    clickButton('重新扫描')
    await flushPromises()

    // Trigger ReviewAI finished callback
    const aiBtn = document.body.querySelector('.mock-review-ai') as HTMLButtonElement
    aiBtn?.click()
    await flushPromises()

    // Clear selection button
    const rowCb = w.findAllComponents({ name: 'Checkbox' })[1]
    rowCb.vm.$emit('update:checked', true)
    await flushPromises()
    clickButton('清空选择')
    await flushPromises()

    w.unmount()
  })

  it('handles empty scan state, error state, debounced search and scan polling', async () => {
    vi.useFakeTimers()
    apiMocks.get
      .mockResolvedValueOnce({ scanning: true })
      .mockResolvedValueOnce({ scanning: false })
    apiMocks.post
      .mockResolvedValueOnce(makePage({ rows: [], counts: {}, selected: 0 }))
      .mockResolvedValueOnce(makePage({ rows: [], counts: { keep: 1 }, selected: 0 }))

    const w = mountWorkspace()
    await flushPromises()
    expect(document.body.textContent).toContain('正在本地扫描')
    expect(document.body.textContent).toContain('扫描游戏源码')

    // Advance scan poll timer -> finishes scanning and reloads
    await vi.advanceTimersByTimeAsync(2600)
    await flushPromises()
    expect(document.body.textContent).not.toContain('正在本地扫描')

    // Debounced search -> empty filtered -> clear filter button
    apiMocks.post.mockResolvedValueOnce(makePage({ rows: [], counts: { keep: 0 }, selected: 1 }))
    const input = w.findComponent({ name: 'Input' })
    input.vm.$emit('update:value', 'no-match')
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(document.body.textContent).toContain('当前筛选没有匹配的文本')
    apiMocks.post.mockResolvedValueOnce(makePage({ rows: [], counts: { keep: 0 }, selected: 1 }))
    clickButton('清除筛选')
    await vi.advanceTimersByTimeAsync(250)
    await flushPromises()
    expect(document.body.textContent).toContain('查看待应用 1 条')

    // Error state on load
    apiMocks.post.mockRejectedValueOnce(new Error('load err'))
    clickButton('刷新')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()
    expect(document.body.textContent).toContain('读取失败，请刷新重试。')

    w.unmount()
  })
})
