import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NMessageProvider } from 'naive-ui'
import EmbeddedReviewDialog, { type EmbeddedRow } from '../src/components/EmbeddedReviewDialog.vue'
import MarkupIssuesDialog from '../src/components/MarkupIssuesDialog.vue'
import FailedBatchesDialog from '../src/components/FailedBatchesDialog.vue'
import UpdateReportDialog from '../src/components/UpdateReportDialog.vue'
import { useJobsStore, type JobView } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'

const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  del: vi.fn(),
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
      patch: apiMocks.patch,
      del: apiMocks.del,
    },
    toastError: apiMocks.toastError,
    toastOk: apiMocks.toastOk,
  }
})

class FakeEventSource extends EventTarget {
  close = vi.fn()
}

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

function makeJob(overrides: Partial<JobView> = {}): JobView {
  return {
    id: 'emb-job-1',
    kind: 'embedded.scan',
    label: '内嵌提取审查',
    status: 'waiting_input',
    progress: 0.7,
    stage: '等待人工确认',
    payload: null,
    question: { question_id: 'q1', type: 'embedded_review', payload: {} },
    result: null,
    error: null,
    logs: [],
    activity: null,
    dialogOpen: true,
    sseFailed: false,
    cancelling: false,
    ...overrides,
  }
}

function makeEmbeddedRow(overrides: Partial<EmbeddedRow> = {}): EmbeddedRow {
  return {
    id: 1,
    text: 'Start Game',
    kind: 'screen',
    hint: '按钮文本',
    file: 'game/screens.rpy',
    line: 42,
    confidence: 'high',
    raw: '"Start Game"',
    ai_keep: 1,
    ai_reason: '菜单可见按钮',
    ai_danger: 0,
    ai_evidence: 'screens.rpy:42',
    apply_path: 'table',
    source: 'ai',
    status: 'pending',
    ...overrides,
  }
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
  setActivePinia(createPinia())
  vi.stubGlobal('EventSource', FakeEventSource)
  apiMocks.get.mockReset()
  apiMocks.get.mockResolvedValue({ kind: 'texts.failed-retry.dialogue', label: '重试', status: 'running' })
  apiMocks.post.mockReset()
  apiMocks.patch.mockReset()
  apiMocks.del.mockReset()
  apiMocks.toastError.mockReset()
  apiMocks.toastOk.mockReset()
  document.body.innerHTML = ''
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('EmbeddedReviewDialog', () => {
  it('filters rows, toggles selection, views reason/snippet, refines concurrently and answers', async () => {
    const session = useSessionStore()
    session.hasTranslator = true
    const jobsStore = useJobsStore()
    const answerSpy = vi.spyOn(jobsStore, 'answer').mockResolvedValue(undefined)

    const rows = [
      makeEmbeddedRow({
        id: 1,
        text: 'A'.repeat(95),
        ai_keep: 1,
        apply_path: 'wrap',
        source: 'ai',
        ai_danger: 1,
        ai_evidence: 'screens.rpy:12',
      }),
      makeEmbeddedRow({
        id: 2,
        text: 'audio/bgm.ogg',
        kind: 'python',
        hint: '资源路径',
        file: 'game/script.rpy',
        line: 88,
        ai_keep: 0,
        apply_path: '',
        source: 'rule',
        ai_danger: 0,
        ai_reason: '路径不是显示文本',
      }),
      makeEmbeddedRow({
        id: 3,
        text: 'Score: [score]',
        kind: 'fstring',
        hint: '插值',
        file: 'game/hud.rpy',
        line: 10,
        ai_keep: -1,
        apply_path: 'fstring',
        source: 'pending',
        status: 'skipped',
        ai_reason: '',
      }),
      makeEmbeddedRow({
        id: 4,
        text: 'Continue',
        ai_keep: 1,
        apply_path: 'table',
        source: 'rule',
        ai_reason: '主菜单',
      }),
    ]

    apiMocks.get.mockResolvedValue({ lines: [{ no: 42, text: 'textbutton _("Start Game")', hit: true }] })

    const wrapper = mountInMessage(EmbeddedReviewDialog, {
      job: makeJob(),
      question: {
        question_id: 'q1',
        payload: { rows, ai_prescreen_run: false, overrides: { 2: true } },
      },
    })
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('界面文字复核，共 4 条候选')
    expect(text).toContain('本次未运行 AI 预筛')
    expect(text).toContain('仅选保留建议')
    expect(text).toContain('已选 3/4') // rows 1, 4 default checked + override 2
    expect(text).toContain('...') // truncated long text

    // Toggle reason panel
    clickButton('理由')
    await flushPromises()
    expect(document.body.textContent).toContain('静态分析发现该文本还用于比较')
    expect(document.body.textContent).toContain('证据：screens.rpy:12')
    clickButton('理由')

    // Toggle code snippet panel
    clickButton('源码')
    await flushPromises()
    clickButton('源码')

    // Select all / deselect all / AI suggestion
    clickButton('全不选')
    await flushPromises()
    expect(document.body.textContent).toContain('已选 0/4')
    clickButton('全选')
    await flushPromises()
    expect(document.body.textContent).toContain('已选 4/4')
    clickButton('仅选保留建议')
    await flushPromises()
    expect(document.body.textContent).toContain('已选 2/4')

    // Search filter
    const searchInput = wrapper.findComponent({ name: 'Input' })
    searchInput.vm.$emit('update:value', 'hud.rpy')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 1 条')
    searchInput.vm.$emit('update:value', '')
    await flushPromises()

    // Select filters (verdict, source, kind, danger)
    const selects = wrapper.findAllComponents({ name: 'Select' })
    selects[0].vm.$emit('update:value', 'drop')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 1 条')
    selects[0].vm.$emit('update:value', 'keep')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 2 条')
    selects[0].vm.$emit('update:value', 'undecided')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 1 条')
    selects[0].vm.$emit('update:value', 'all')

    selects[1].vm.$emit('update:value', 'rule')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 2 条')
    selects[1].vm.$emit('update:value', 'all')

    selects[2].vm.$emit('update:value', 'python')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 1 条')
    selects[2].vm.$emit('update:value', 'all')

    selects[3].vm.$emit('update:value', 'danger')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 1 条')
    selects[3].vm.$emit('update:value', 'safe')
    await flushPromises()
    expect(document.body.textContent).toContain('筛出 3 条')
    selects[3].vm.$emit('update:value', 'all')
    await flushPromises()

    // Test concurrency-limited refineOne (3 simultaneous clicks, max 2 concurrent)
    const resolvers: Array<(v: any) => void> = []
    apiMocks.post.mockImplementation(() => new Promise((res) => resolvers.push(res)))
    const refineBtns = Array.from(document.body.querySelectorAll('button'))
      .filter((b) => b.textContent?.trim() === '精判')
    refineBtns[0].click()
    refineBtns[1].click()
    refineBtns[2].click()
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledTimes(2)
    resolvers[0]({ ai_keep: 1, ai_reason: '确定显示', ai_danger: 0, ai_evidence: '', apply_path: 'table' })
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledTimes(3)
    resolvers[1]({ ai_keep: 0, ai_reason: '无需翻译', ai_danger: 0, ai_evidence: '', apply_path: '' })
    resolvers[2]({ ai_keep: 1, ai_reason: '需要翻译', ai_danger: 0, ai_evidence: '', apply_path: 'fstring' })
    await flushPromises()

    // Refine error path
    apiMocks.post.mockRejectedValueOnce(new Error('refine fail'))
    refineBtns[0].click()
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Checkbox toggle
    const checkboxes = wrapper.findAllComponents({ name: 'Checkbox' })
    checkboxes[0].vm.$emit('update:checked', false)
    checkboxes[2].vm.$emit('update:checked', true)
    await flushPromises()

    // Confirm action
    clickButton('标记并重新生成模板')
    await flushPromises()
    expect(answerSpy).toHaveBeenCalledWith(
      'emb-job-1',
      'q1',
      expect.objectContaining({
        action: 'confirm',
        refined_ids: expect.arrayContaining([1, 2, 3]),
      }),
    )

    // Cancel / recheck / refine_all
    clickButton('取消')
    await flushPromises()
    expect(answerSpy).toHaveBeenCalledWith('emb-job-1', 'q1', expect.objectContaining({ action: 'cancel' }))

    clickButton('重新判定 4 条')
    await flushPromises()
    expect(answerSpy).toHaveBeenCalledWith('emb-job-1', 'q1', expect.objectContaining({ action: 'recheck', row_ids: [1, 2, 3, 4] }))

    clickButton('对筛选出的 4 条执行精判')
    await flushPromises()
    expect(answerSpy).toHaveBeenCalledWith('emb-job-1', 'q1', expect.objectContaining({ action: 'refine_all', row_ids: [1, 2, 3, 4] }))

    // Answer failure toast
    answerSpy.mockRejectedValueOnce(new Error('submit fail'))
    clickButton('取消')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    wrapper.unmount()
  })

  it('paginates when candidate count exceeds 100', async () => {
    const rows = Array.from({ length: 105 }, (_, i) => makeEmbeddedRow({ id: i + 1, text: `Item ${i + 1}` }))
    const wrapper = mountInMessage(EmbeddedReviewDialog, {
      job: makeJob(),
      question: { question_id: 'q-page', payload: { rows, ai_prescreen_run: true } },
    })
    await flushPromises()
    expect(wrapper.findComponent({ name: 'Pagination' }).exists()).toBe(true)
    expect(document.body.textContent).toContain('仅选 AI 建议')
    wrapper.unmount()
  })
})

describe('MarkupIssuesDialog', () => {
  it('loads issues, handles empty/error, manual save (pass & fail), single AI retranslate and bulk stop', async () => {
    const changed = vi.fn()
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><MarkupIssuesDialog v-model:show="open" @changed="changed" /></NMessageProvider>`,
      methods: { changed },
      components: { NMessageProvider, MarkupIssuesDialog },
    })
    const wrapper = mount(Host, { attachTo: document.body })

    // Empty state
    apiMocks.get.mockResolvedValueOnce({ rows: [] })
    wrapper.vm.open = true
    await flushPromises()
    expect(document.body.textContent).toContain('没有违规条目，可以直接导出')

    // Error load
    wrapper.vm.open = false
    await flushPromises()
    apiMocks.get.mockRejectedValueOnce(new Error('load fail'))
    wrapper.vm.open = true
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Populate 2 issues
    wrapper.vm.open = false
    await flushPromises()
    apiMocks.get.mockResolvedValueOnce({
      rows: [
        {
          kind: 'dialogue',
          id: 10,
          file: 'game\\ep1\\script.rpy',
          line: 12,
          original: 'Hello [name]!',
          translation: '你好！',
          reasons: ['缺少插值 [name]'],
        },
        {
          kind: 'ui',
          id: 20,
          file: 'screens.rpy',
          line: 5,
          original: '{b}Save{/b}',
          translation: '保存',
          reasons: ['缺少标签 {b}'],
        },
      ],
    })
    wrapper.vm.open = true
    await flushPromises()
    expect(document.body.textContent).toContain('script.rpy:12')
    expect(document.body.textContent).toContain('screens.rpy:5')
    expect(document.body.textContent).toContain('全部 AI 重译（2）')

    // Manual edit -> still fails check
    const inputs = wrapper.findAllComponents({ name: 'Input' })
    inputs[0].vm.$emit('update:value', '你好 [bad]')
    await flushPromises()
    apiMocks.patch.mockResolvedValueOnce({})
    apiMocks.post.mockResolvedValueOnce({ problems: ['插值不匹配'], translated_text: '你好 [bad]' })
    clickButton('保存')
    await flushPromises()
    expect(document.body.textContent).toContain('插值不匹配')

    // Manual edit -> passes check, removed and emits changed
    inputs[0].vm.$emit('update:value', '你好 [name]！')
    await flushPromises()
    apiMocks.patch.mockResolvedValueOnce({})
    apiMocks.post.mockResolvedValueOnce({ problems: [], translated_text: '你好 [name]！' })
    clickButton('保存')
    await flushPromises()
    expect(changed).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).toContain('全部 AI 重译（1）')

    // Manual save error
    apiMocks.patch.mockRejectedValueOnce(new Error('save err'))
    clickButton('保存')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Single AI retranslate error
    apiMocks.post.mockRejectedValueOnce(new Error('ai err'))
    clickButton('AI 重译')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Bulk AI retranslate success
    apiMocks.post
      .mockResolvedValueOnce({})
      .mockResolvedValueOnce({ problems: [], translated_text: '{b}保存{/b}' })
    clickButton('全部 AI 重译', false)
    await flushPromises()
    expect(document.body.textContent).toContain('完成：修复 1/1 条')
    expect(changed).toHaveBeenCalledTimes(2)

    wrapper.unmount()
  })

  it('stops bulk retranslation when stop is clicked', async () => {
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><MarkupIssuesDialog v-model:show="open" /></NMessageProvider>`,
      components: { NMessageProvider, MarkupIssuesDialog },
    })
    const wrapper = mount(Host, { attachTo: document.body })
    apiMocks.get.mockResolvedValueOnce({
      rows: [
        { kind: 'dialogue', id: 1, file: 'a.rpy', line: 1, original: 'A', translation: 'a', reasons: ['err'] },
        { kind: 'dialogue', id: 2, file: 'b.rpy', line: 2, original: 'B', translation: 'b', reasons: ['err'] },
      ],
    })
    wrapper.vm.open = true
    await flushPromises()

    let resolveFirst!: (v: any) => void
    apiMocks.post
      .mockImplementationOnce(() => new Promise((r) => { resolveFirst = r }))
      .mockResolvedValueOnce({ problems: [], translated_text: 'A' })
    clickButton('全部 AI 重译', false)
    await flushPromises()
    try {
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(document.body.textContent).toContain('Retranslating with AI (1/2, fixed: 0)')
    } finally {
      await applyPreferences({ ui_locale: 'zh-Hans' })
      await flushPromises()
    }
    clickButton('停止')
    resolveFirst({})
    await flushPromises()
    expect(document.body.textContent).toContain('已停止（修复 1 条）')
    wrapper.unmount()
  })
})

describe('FailedBatchesDialog', () => {
  it('loads failed batches, handles single AI translate, commit edit, adopt all, retry all and clear', async () => {
    const changed = vi.fn()
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><FailedBatchesDialog v-model:show="open" content-type="dialogue" @changed="changed" /></NMessageProvider>`,
      methods: { changed },
      components: { NMessageProvider, FailedBatchesDialog },
    })
    const wrapper = mount(Host, { attachTo: document.body })

    apiMocks.get.mockResolvedValueOnce({
      count: 2,
      items: [
        { batch_id: 1, id: 101, character: 'Alice', original_text: 'Hi there', reason: '标记错误', rejected: '嗨', created_at: '' },
        { batch_id: 1, id: 102, character: '', original_text: 'Bye', reason: '缺失', rejected: '', created_at: '' },
      ],
    })
    wrapper.vm.open = true
    await flushPromises()
    expect(document.body.textContent).toContain('全部重试（2 条）')
    expect(document.body.textContent).toContain('采用本页（1 条）')

    // Single AI translate
    apiMocks.post.mockResolvedValueOnce({})
    clickButton('AI翻译')
    await flushPromises()
    expect(changed).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).toContain('全部重试（1 条）')

    // Fill second draft and adopt all
    const textarea = document.body.querySelector('textarea')!
    textarea.value = '再见'
    textarea.dispatchEvent(new Event('input'))
    await flushPromises()
    apiMocks.patch.mockResolvedValueOnce({})
    clickButton('采用本页', false)
    await flushPromises()
    expect(apiMocks.patch).toHaveBeenCalledWith('/api/current/texts/dialogue/102', { translated_text: '再见' })
    expect(document.body.textContent).toContain('没有翻译失败的条目')

    // Load again and test retryAll & error paths
    apiMocks.get.mockResolvedValueOnce({
      count: 1,
      items: [
        { batch_id: 2, id: 103, character: 'Bob', original_text: 'Run', reason: '超时', rejected: '跑', created_at: '' },
      ],
    })
    clickButton('刷新')
    await flushPromises()

    apiMocks.post.mockResolvedValueOnce({ job_id: 'retry-job-1' })
    clickButton('全部重试', false)
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/current/texts/dialogue/failed-batches/retry', { chunk_size: 10 })

    // Error on translateOne & commitEdit
    apiMocks.post.mockRejectedValueOnce(new Error('t err'))
    clickButton('AI翻译')
    await flushPromises()
    apiMocks.patch.mockRejectedValueOnce(new Error('p err'))
    clickButton('采用')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalledTimes(2)

    wrapper.unmount()
  })

  it('handles load failure and clearAll via persistent confirm', async () => {
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><FailedBatchesDialog v-model:show="open" content-type="ui" /></NMessageProvider>`,
      components: { NMessageProvider, FailedBatchesDialog },
    })
    const wrapper = mount(Host, { attachTo: document.body })
    apiMocks.get.mockRejectedValueOnce(new Error('load err'))
    wrapper.vm.open = true
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    apiMocks.get.mockResolvedValueOnce({
      count: 1,
      items: [{ batch_id: 1, id: 201, character: '', original_text: 'OK', reason: 'err', rejected: '', created_at: '' }],
    })
    clickButton('刷新')
    await flushPromises()

    // Open confirm popover & confirm clear
    clickButton('清空暂存')
    await flushPromises()
    apiMocks.del.mockResolvedValueOnce({})
    const confirmBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '确认')
    if (confirmBtn) {
      confirmBtn.click()
      await flushPromises()
      expect(apiMocks.del).toHaveBeenCalledWith('/api/current/texts/ui/failed-batches')
    }

    wrapper.unmount()
  })
})

describe('UpdateReportDialog', () => {
  it('displays empty state, load error, report stats, review actions and obsolete collapse', async () => {
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><UpdateReportDialog v-model:show="open" project-name="My Game" /></NMessageProvider>`,
      components: { NMessageProvider, UpdateReportDialog },
    })
    const wrapper = mount(Host, { attachTo: document.body })

    // Empty report
    apiMocks.get.mockResolvedValueOnce({ report: null, obsolete: [], review: [] })
    wrapper.vm.open = true
    await flushPromises()
    expect(document.body.textContent).toContain('该项目还没有执行过版本更新')

    // Load error
    wrapper.vm.open = false
    await flushPromises()
    apiMocks.get.mockRejectedValueOnce(new Error('report fail'))
    wrapper.vm.open = true
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Populated report
    wrapper.vm.open = false
    await flushPromises()
    apiMocks.get.mockResolvedValueOnce({
      report: {
        carried: 100,
        edited: 5,
        new: 12,
        still_untranslated: 3,
        obsolete: 1,
        review: 2,
        updated_at: '2026-12-22T08:00:00Z',
      },
      review: [
        { id: 1, target_kind: 'dialogue', target_id: 11, new_original: 'Hello!', old_original: 'Hello', old_translation: '你好', ratio: 0.92, status: 'pending' },
        { id: 2, target_kind: 'ui', target_id: 22, new_original: 'Play!', old_original: 'Play', old_translation: '开始', ratio: 0.88, status: 'pending' },
        { id: 3, target_kind: 'ui', target_id: 33, new_original: 'Exit!', old_original: 'Exit', old_translation: '退出', ratio: 0.9, status: 'applied' },
      ],
      obsolete: [
        { id: 9, kind: 'dialogue', character: 'Alice', original_text: 'Old line', translated_text: '旧台词' },
        { id: 10, kind: 'ui', character: '', original_text: 'Old UI', translated_text: '旧界面' },
      ],
    })
    wrapper.vm.open = true
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('微改复核（2 条待处理 / 共 3 条）')
    expect(text).toContain('92%')
    expect(text).toContain('已应用')
    expect(text).toContain('失效旧译文（2 条')

    // Apply first review row
    apiMocks.post.mockResolvedValueOnce({})
    clickButton('应用')
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith(
      '/api/projects/My%20Game/update-review/1',
      { action: 'apply' },
    )
    expect(apiMocks.toastOk).toHaveBeenCalledWith(expect.anything(), '已应用旧译文')

    // Dismiss second review row
    apiMocks.post.mockResolvedValueOnce({})
    clickButton('忽略')
    await flushPromises()
    expect(document.body.textContent).toContain('已忽略')

    // Close button
    clickButton('关闭')
    await flushPromises()
    expect(wrapper.vm.open).toBe(false)

    wrapper.unmount()
  })
})
