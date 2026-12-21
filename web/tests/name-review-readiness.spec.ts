import { describe, expect, it, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { NDialogProvider, NMessageProvider } from 'naive-ui'
import { defineComponent, h } from 'vue'

const { mockGet, mockPost } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
}))

vi.mock('../src/api/client', () => ({
  api: {
    get: mockGet,
    post: mockPost,
    patch: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))

import NameReviewDialog from '../src/components/NameReviewDialog.vue'

import { useSessionStore } from '../src/stores/session'

function mountDialog(props: Record<string, unknown> = {}) {
  const Wrapper = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(NDialogProvider, null, {
          default: () => h(NameReviewDialog, {
            characters: [
              { id: 1, original: 'Jack', variable: 'jk', translated: '杰克', keep_original: false },
              { id: 2, original: 'Erik', variable: 'er', translated: '埃里克', keep_original: false },
            ],
            ...props,
          }),
        }),
      })
    },
  })
  return mount(Wrapper, { attachTo: document.body })
}

describe('U01 人名审查对话框分流、重新扫描与准备态展示', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const session = useSessionStore()
    session.currentProject = 'demo'
    session.hasTranslator = true
    mockGet.mockReset()
    mockPost.mockReset()
  })

  it('按分类显示行、组和词条，不展示内部升级信息，按需加载报告和重新扫描', async () => {
    mockPost.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/review/page') {
        return {
          chosen: [],
          rows: [
            {
              key: 'dialogue-1', fingerprint: 'fp1', kind: 'dialogue', file: 'script.rpy', line: 10,
              original: 'Hombre, pero si es Jack.', raw: '', before: '', after: '', speaker: 'jk',
              status: 'uncertain', confidence: 'rule', reason: '共用动态名待确认',
              candidates: [1], links: [], context: [], hits: ['Jack'], linked: false,
              reason_codes: ['ambiguous_word'], action_scope: 'occurrence', source_lang: 'es',
            },
          ],
          total: 12,
          page: 1,
          tab: 'check',
          counts: { ready: 5, check: 12, conflict: 0, ignore: 0, more: 20, done: 1 },
          occurrence_check: 4,
          role_check: 8,
          role_issues: 2,
          discovery_words: 6,
          buckets: { manual: 1, conflict: 0, occurrence: 4, role_only: 8, discovery_only: 0, rule_done: 5, no_hit: 20 },
          proposed: {},
          digest: '',
          ai_count: 4,
          smart_count: 4,
          preparing: false,
          stale: false,
          generation: 2,
          readiness: {
            status: 'ready', preparing: false, stale: false, generation: 2,
            ruleset: 'v3', ruleset_origin: 'default',
            latest_revertible_ruleset_event: {
              id: 1, before_ruleset: 'v2', after_ruleset: 'v3',
              before_origin: 'default', after_origin: 'default',
              ruleset_revision: 2, trigger: 'auto_upgrade',
              summary: '自动升级', reverted_event_id: null, created_at: '2026-12-18T00:00:00Z',
            },
          },
        }
      }
      if (url === '/api/current/names/rescan') {
        return { job_id: null, project_id: 'demo', generation: 2, reused: false, state: 'ready' }
      }
      return {}
    })

    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/policy/report') {
        return {
          revision: 1, ruleset: 'v3', ruleset_origin: 'default', ruleset_revision: 2,
          project_language: 'es', role_issues_count: 2,
          speaker_suggestions: [], duplicate_groups: [], shared_dynamic_groups: [],
          paused_alerts: [], roles: [], history: [],
        }
      }
      if (url === '/api/current/names/language') {
        return {
          mode: 'auto', project_language: 'es', tl_target_language: 'chinese',
          detected: { summary: '正文主要为西班牙语', project: { language: 'es', confidence: 'high' } },
          supported_languages: [{ code: 'es', name_zh: '西班牙语', support_tier: 'full' }],
        }
      }
      if (url === '/api/current/names/layers') {
        return { db_summary: { target_language: 'chinese', has_multiple_layers: false, layers: [] }, disk_audit: null }
      }
      return {}
    })

    const wrapper = mountDialog({ initialCheck: true })
    await flushPromises()

    const bodyText = document.body.textContent || ''
    expect(mockGet).not.toHaveBeenCalled()
    expect(mockPost).toHaveBeenCalledTimes(1)
    const nav = document.body.querySelector('nav[aria-label="人名审查分类"]')!
    const category = (label: string) => Array.from(nav.querySelectorAll('button')).find(
      btn => btn.textContent?.includes(label),
    )!
    expect(category('需要判断').querySelector('span')?.textContent).toBe('4')
    expect(category('角色与称呼').textContent).toContain('2 组')
    expect(category('疑似新名').textContent).toContain('6 词')
    expect(bodyText).not.toMatch(/恢复并锁定|已自动将默认规则|数据版本|8角色/)
    category('角色与称呼').click()
    await flushPromises()
    expect(mockGet).toHaveBeenCalledWith('/api/current/names/policy/report')
    expect(document.body.textContent).not.toMatch(/规则：多语言|回退规则到/)
    expect(category('角色与称呼').getAttribute('aria-pressed')).toBe('true')

    expect(document.body.textContent).not.toContain('重新识别语言')
    expect(mockGet).not.toHaveBeenCalledWith('/api/current/names/layers')
    expect(mockGet).not.toHaveBeenCalledWith('/api/current/names/language')

    // 点击「重新扫描」走 POST /api/current/names/rescan，绝不触发任何 AI 请求
    const rescanBtn = Array.from(document.body.querySelectorAll('button')).find(
      b => (b.textContent || '').includes('重新扫描'),
    )
    expect(rescanBtn).toBeTruthy()
    rescanBtn!.click()
    await flushPromises()

    expect(mockPost).toHaveBeenCalledWith('/api/current/names/rescan')
    expect(mockPost.mock.calls.some(([u]) => String(u).includes('/review/ai') || String(u).includes('/review/start'))).toBe(false)

    wrapper.unmount()
  })

  it('疑似新名独立查看完整例句，三个操作均不重新加载审查页或发现列表', async () => {
    const words = ['Erica', 'Beryl', 'Solaris', 'Wendy']
    const sentences = Object.fromEntries(words.flatMap(word => [1, 2, 3, 4].map(i => [
      word + i, { original: word + ' sentence ' + i, kind: 'dialogue', hits: { [word.toLowerCase()]: 1 } },
    ])))
    const records: any[] = []
    mockPost.mockImplementation(async (url: string, body: any) => {
      if (url.endsWith('/page') && body.tab === 'done') return {
        chosen: [], rows: records.map(discovery => ({ discovery, key: discovery.word })), tab: 'done',
        total: records.length, page: 1, selectable_total: 0, counts: { done: records.length },
      }
      if (url.endsWith('/page')) return {
        chosen: [], rows: [], tab: 'ready', total: 0, counts: {}, discovery_words: words.length,
      }
      if (url.endsWith('/discovery')) return {
        sentences, dismissed: [], items: words.map(word => ({
          norm: word.toLowerCase(), word, variants: [word], row_count: 4, count: 4,
          row_keys: [1, 2, 3, 4].map(i => word + i),
          samples: [{ original: word, file: 'secret.rpy', line: 553 }],
        })),
      }
      if (url.endsWith('/undo')) { records.shift(); return { ok: true } }
      const word = body.name || body.word
      records.unshift({ id: words.indexOf(word) + 1, word, kind: url.split('/').pop(), created: true })
      return { ok: true, candidate: true, action: { id: words.indexOf(word) + 1, word,
        kind: url.split('/').pop(), norm_word: word?.toLowerCase(), created: true } }
    })
    const wrapper = mountDialog({ initialView: 'discovery' })
    await flushPromises()
    const button = (label: string) => Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === label)!
    expect(document.body.textContent).not.toContain('secret.rpy')
    button('转术语候选').click()
    await flushPromises()
    expect(document.body.textContent).not.toContain('Erica sentence')
    button('标为非人名').click()
    await flushPromises()
    expect(document.body.textContent).not.toContain('Beryl sentence')
    button('加入角色').click()
    await flushPromises()
    button('添加').click()
    await flushPromises()
    expect(document.body.textContent).not.toContain('Solaris sentence')
    expect(document.body.textContent).not.toContain('查看全部例句')
    expect(document.querySelector('main .discovery-sentence .marked')?.textContent).toBe('Wendy')
    expect(document.body.textContent).toContain('Wendy sentence 4')
    expect(document.querySelector('nav button[aria-pressed="true"]')?.textContent).toContain('疑似新名')
    expect(mockPost.mock.calls.map(([url]) => url.split('/').pop())).toEqual([
      'page', 'discovery', 'to-glossary', 'dismiss', 'add',
    ])
    const done = () => Array.from(document.querySelectorAll<HTMLButtonElement>('nav button')).find(b => b.textContent?.includes('已处理'))!
    expect(done().textContent).toContain('3')
    done().click()
    await flushPromises()
    expect(document.body.textContent).toContain('已加入角色')
    expect(document.body.textContent).toContain('已标为非人名')
    expect(document.body.textContent).toContain('已转为术语候选')
    button('撤销处理').click()
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/review/discovery/undo', { action_id: 3 })
    expect(done().textContent).toContain('2')
    expect(document.body.textContent).not.toContain('已加入角色')
    wrapper.unmount()
  })

  it('首次准备中只请求页面，展示省略号并禁用分类切换', async () => {
    let pageCalls = 0
    mockPost.mockImplementation((url: string) => {
      if (url === '/api/current/names/review/page') {
        pageCalls += 1
        if (pageCalls === 1) {
          return Promise.resolve({
            chosen: [],
            rows: [],
            total: 0,
            page: 1,
            tab: 'check',
            counts: { ready: 0, check: 0, conflict: 0, ignore: 0, more: 0, done: 0 },
            occurrence_check: 0,
            role_check: 0,
            proposed: {},
            digest: '',
            ai_count: 0,
            smart_count: 0,
            preparing: true,
            stale: true,
            generation: 0,
            readiness: {
              status: 'preparing',
              preparing: true,
              stale: true,
              generation: 0,
              job_id: null,
            },
          })
        }
        throw new Error('扫描期间不应重复加载页面')
      }
      return Promise.resolve({})
    })
    mockGet.mockResolvedValue({
      revision: 1, ruleset: 'v3', ruleset_origin: 'default', ruleset_revision: 1,
      project_language: 'und', role_issues_count: 0,
      speaker_suggestions: [], duplicate_groups: [], shared_dynamic_groups: [],
      paused_alerts: [], roles: [], history: [],
    })

    const wrapper = mountDialog({ initialCheck: true })
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('正在扫描人名关联…')
    expect(document.body.querySelectorAll('.scan-progress')).toHaveLength(1)
    expect(document.body.querySelector('.scan-progress [role=progressbar]')?.getAttribute('aria-valuenow')).toBe('0')
    expect(document.body.querySelector('progress')).toBeNull()
    expect(mockPost.mock.calls[0]?.[1]).toMatchObject({ background_refresh: true })
    expect(text).not.toContain('这里没有待处理的文本')
    expect(text).toContain('…')

    expect(mockGet).not.toHaveBeenCalled()
    expect(mockPost).toHaveBeenCalledTimes(1)
    expect(Array.from(document.body.querySelectorAll('nav button')).every(btn => btn.hasAttribute('disabled'))).toBe(true)
    wrapper.unmount()
  })

  it('切换项目后丢弃挂起的分类请求', async () => {
    let resolvePage!: (val: unknown) => void
    mockPost.mockResolvedValueOnce({
      chosen: [], rows: [], total: 0, page: 1, tab: 'check',
      counts: { ready: 8, check: 0, conflict: 0, ignore: 0, more: 0, done: 0 },
      proposed: {}, digest: '', ai_count: 0, smart_count: 0,
    }).mockImplementationOnce(() => new Promise(res => { resolvePage = res }))
    const wrapper = mountDialog()
    await flushPromises()
    const session = useSessionStore()
    const tabBtn = Array.from(document.body.querySelectorAll<HTMLButtonElement>('nav button')).find(btn => btn.textContent?.includes('8'))!
    tabBtn.click()
    session.currentProject = 'other-project'
    resolvePage({
      chosen: [], rows: [], total: 5, page: 1, tab: 'ready',
      counts: { ready: 5, check: 0, conflict: 0, ignore: 0, more: 0, done: 0 },
      proposed: {}, digest: '', ai_count: 0, smart_count: 0,
      preparing: false, stale: false, generation: 1,
      readiness: { status: 'ready', preparing: false, stale: false, generation: 1 },
    })
    await flushPromises()
    expect(tabBtn.textContent).toContain('8')

    wrapper.unmount()
  })

  it('保留旧记录时显示未核验原因和重试入口', async () => {
    mockGet.mockResolvedValue(null)
    mockPost.mockResolvedValue({
      rows: [], chosen: [], total: 0, page: 1, tab: 'check', counts: {}, proposed: {},
      readiness: {
        status: 'partial', preparing: false, generation: 2,
        issues: [{ code: 'source_files_missing', message: '未找到项目游戏源码' }],
      },
    })
    const wrapper = mountDialog()
    await flushPromises()
    expect(document.body.textContent).toContain('未找到项目游戏源码')
    expect(document.body.textContent).toContain('重新核验')
    wrapper.unmount()
  })

  it('ReviewAI 在 readiness_preparing=true 时禁用开始发送按钮', async () => {
    const { default: ReviewAI } = await import('../src/components/ReviewAI.vue')
    mockPost.mockResolvedValue({
      count: 3,
      batches: 1,
      tokens: 500,
      digest: 'abc',
      generation: 1,
      readiness_preparing: true,
      readiness_job_id: 'job-prep-1',
    })

    const Wrapper = defineComponent({
      setup() {
        return () => h(NMessageProvider, null, {
          default: () => h(NDialogProvider, null, {
            default: () => h(ReviewAI, {
              domain: 'names',
              filters: { pending: true, deep: true },
              selected: [],
              disabled: false,
              runJob: vi.fn(),
              finished: vi.fn(),
            }),
          }),
        })
      },
    })
    const wrapper = mount(Wrapper, { attachTo: document.body })
    await flushPromises()

    const triggerBtn = Array.from(document.body.querySelectorAll('button')).find(
      b => (b.textContent || '').includes('AI 自动审查'),
    )
    expect(triggerBtn).toBeTruthy()
    triggerBtn!.click()
    await flushPromises()

    expect(document.body.textContent || '').toContain('人名数据正在后台准备或重新扫描')
    const startBtn = Array.from(document.body.querySelectorAll('button')).find(
      b => (b.textContent || '').includes('开始审查'),
    ) as HTMLButtonElement | undefined
    expect(startBtn).toBeTruthy()
    expect(startBtn!.disabled).toBe(true)

    wrapper.unmount()
  })
})
