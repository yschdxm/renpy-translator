import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NMessageProvider } from 'naive-ui'
import NameAdvice from '../src/components/NameAdvice.vue'
import NameDecisionHistory from '../src/components/NameDecisionHistory.vue'

const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))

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
    toastOk: apiMocks.toastOk,
  }
})

function mountInMessage(comp: any, props: Record<string, any>) {
  const Host = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(comp, props),
      })
    },
  })
  return mount(Host, { attachTo: document.body })
}

function clickButton(label: string, exact = true) {
  const btn = Array.from(document.body.querySelectorAll('button')).find((b) => {
    const t = b.textContent?.trim() || ''
    return exact ? t === label : t.includes(label)
  })
  if (!btn) throw new Error(`Button not found: ${label}`)
  btn.click()
  return btn
}

beforeEach(() => {
  apiMocks.get.mockReset()
  apiMocks.post.mockReset()
  apiMocks.toastError.mockReset()
  apiMocks.toastOk.mockReset()
  document.body.innerHTML = ''
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('NameAdvice', () => {
  it('loads advice items & undo history, displays evidence highlights, applies, dismisses and undoes', async () => {
    const changed = vi.fn()
    const runJob = vi.fn(async (fn: any, cb?: any) => {
      const res = await fn()
      if (cb) cb('succeeded', { restored: 2, conflicts: 1 })
      return res
    })

    apiMocks.get.mockResolvedValueOnce({
      batches: [
        { batch_id: 'batch-12345678', created_at: '2026-12-22T01:00:00Z', status: 'applied', conflict_count: 1 },
      ],
      items: [
        {
          id: 'adv-1',
          stale: false,
          item: {
            kind: 'role',
            action: 'add_character',
            reason: '多次作为说话人出现',
            confidence: 'high',
            applicable: true,
            title: 'Alice',
            payload: { mode: 'proper' },
            evidence: {
              row_count: 3,
              impact: 12,
              rows: [
                {
                  key: 'dialogue-1',
                  original: 'Alice smiled.',
                  raw: '爱丽丝笑了。',
                  translation: '爱丽丝笑了。',
                  spans: [],
                  source_mentions: [],
                  target_mentions: [],
                },
              ],
            },
          },
        },
        {
          id: 'adv-2',
          stale: true,
          item: {
            kind: 'role',
            action: 'dismiss',
            reason: '已过期建议',
            confidence: 'low',
            applicable: false,
            word: 'Stone',
          },
        },
        {
          id: 'adv-3',
          stale: false,
          item: {
            kind: 'role',
            action: 'custom_act',
            reason: '需人工判断',
            confidence: 'low',
            applicable: false,
          },
        },
      ],
    })

    const w = mountInMessage(NameAdvice, { disabled: false, runJob, onChanged: changed })
    clickButton('待确认建议')
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('角色与新名建议')
    expect(text).toContain('Alice')
    expect(text).toContain('优先按人名识别')
    expect(text).toContain('全项目涉及 12 行')
    expect(text).toContain('已过期')
    expect(text).toContain('需人工判断')
    expect(text).toContain('最近可撤销批次（1）')

    // 全选包含可移除的过期建议，不允许整批应用。
    const all = document.querySelector<HTMLElement>('.selection-bar [role="checkbox"]')!
    all.click()
    await flushPromises()
    expect(document.querySelector<HTMLButtonElement>('.advice-actions .n-button--primary-type')!.disabled).toBe(true)
    clickButton('清空选择')
    await flushPromises()
    document.querySelector<HTMLElement>('article [role="checkbox"]')!.click()
    await flushPromises()
    apiMocks.post.mockResolvedValueOnce({ applied: 1, skipped: 0, batch_id: 'batch-new' })
    apiMocks.get.mockResolvedValueOnce({ batches: [], items: [] })
    clickButton('确认并应用到全项目（1）')
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/current/review/advice', { ids: ['adv-1'], dismiss: false })
    expect(changed).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).toContain('暂无待确认建议')

    // Undo last applied batch
    apiMocks.post.mockResolvedValueOnce({ job_id: 'undo-1' })
    apiMocks.get.mockResolvedValueOnce({ batches: [], items: [] })
    clickButton('撤销上次应用')
    await flushPromises()
    expect(runJob).toHaveBeenCalled()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/current/review/undo', { batch_id: 'batch-new' })
    expect(changed).toHaveBeenCalledTimes(2)

    w.unmount()
  })

  it('handles load failure, dismiss action and resolve error', async () => {
    const runJob = vi.fn()
    apiMocks.get.mockRejectedValueOnce(new Error('load err'))
    const w = mountInMessage(NameAdvice, { disabled: false, runJob })
    clickButton('待确认建议')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalledTimes(1)

    // Load one item and dismiss it (fails then succeeds)
    apiMocks.get.mockResolvedValueOnce({
      batches: [],
      items: [
        {
          id: 'adv-9',
          stale: false,
          item: { kind: 'term', action: 'to_glossary', reason: 'r', confidence: 'med', applicable: true, label: 'Guild' },
        },
      ],
    })
    clickButton('待确认建议')
    await flushPromises()
    const cb = w.findAllComponents({ name: 'Checkbox' }).at(-1)!
    cb.vm.$emit('update:checked', true)
    await flushPromises()

    apiMocks.post.mockRejectedValueOnce(new Error('dismiss fail'))
    clickButton('移除建议')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalledTimes(2)

    apiMocks.post.mockResolvedValueOnce({ applied: 0, skipped: 0, batch_id: '' })
    apiMocks.get.mockResolvedValueOnce({ batches: [], items: [] })
    clickButton('移除建议')
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/current/review/advice', { ids: ['adv-9'], dismiss: true })
    w.unmount()
  })
})

describe('NameDecisionHistory', () => {
  it('toggles history, handles legacy coverage warning, empty state, error, fingerprint reset and undo', async () => {
    const restored = vi.fn()
    const row = {
      key: 'dialogue-7',
      fingerprint: 'fp-1',
      status: 'confirmed',
      reason_codes: ['legacy_coverage'],
    }
    const w = mountInMessage(NameDecisionHistory, {
      row,
      pending: false,
      deep: true,
      disabled: false,
      onRestored: restored,
    })

    expect(document.body.textContent).toContain('旧关联未覆盖所有提及')

    // Load empty history
    apiMocks.get.mockResolvedValueOnce([])
    clickButton('查看位置历史')
    await flushPromises()
    expect(apiMocks.get).toHaveBeenCalledWith('/api/current/names/review/history/dialogue/7')
    expect(document.body.textContent).toContain('尚无位置记录')

    // Toggle closed
    clickButton('收起位置历史')
    await flushPromises()

    // Load events with before/after snapshot and undo
    apiMocks.get.mockResolvedValueOnce([
      {
        event_id: 42,
        created_at: '2026-12-22T02:00:00Z',
        action: 'apply',
        before: null,
        after: {
          positions: [
            { source: 'Alice', source_n: 1, decision: 'bind', id: 3, target: '爱丽丝' },
            { source: 'her', source_n: 1, decision: 'pronoun' },
          ],
        },
      },
    ])
    clickButton('查看位置历史')
    await flushPromises()
    expect(document.body.textContent).toContain('Alice（第1处）关联 → #3「爱丽丝」')
    expect(document.body.textContent).toContain('her（第1处）代词')

    // Open PersistentConfirm and click confirm
    clickButton('撤销上次决定')
    await flushPromises()
    expect(document.body.textContent).toContain('将恢复为 无位置决定')
    apiMocks.post.mockResolvedValueOnce({})
    const confirmBtn = Array.from(document.body.querySelectorAll('.n-popconfirm__action button'))
      .at(-1) as HTMLButtonElement
    confirmBtn.click()
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/current/names/review/apply', {
      pending: false,
      deep: true,
      changes: [{ key: 'dialogue-7', fingerprint: 'fp-1', restore_event: 42 }],
    })
    expect(restored).toHaveBeenCalledTimes(1)

    // Toggle closed, simulate load error
    clickButton('收起位置历史')
    await flushPromises()
    apiMocks.get.mockRejectedValueOnce(new Error('hist fail'))
    clickButton('查看位置历史')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    w.unmount()
  })
})
