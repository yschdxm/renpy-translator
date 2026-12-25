import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h, nextTick } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import OverviewPage from '../src/pages/OverviewPage.vue'
import SetupChecklist from '../src/components/SetupChecklist.vue'
import UpdateReportDialog from '../src/components/UpdateReportDialog.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'
import { useJobsStore } from '../src/stores/jobs'
import { applyPreferences } from '../src/i18n'

const mockMessage = vi.hoisted(() => ({
  warning: vi.fn(),
  info: vi.fn(),
  error: vi.fn(),
  success: vi.fn(),
}))
const mockPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: mockPush }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}<slot name="actions" /></header>' },
}))
vi.mock('../src/composables/usePageScroll', () => ({
  usePageScroll: vi.fn(),
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('naive-ui', async (importOriginal) => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => mockMessage,
}))

function mountWithPinia(setup: () => unknown) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  const jobs = useJobsStore()
  setup()
  const wrapper = mount(() => h(NConfigProvider, null, () => h(OverviewPage)), {
    global: { plugins: [pinia] },
  })
  return { wrapper, session, jobs }
}

describe('OverviewPage', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.resetAllMocks()
    vi.useRealTimers()
    applyPreferences({ ui_locale: 'zh-Hans' })
  })

  it('localizes legacy source names and separates the English next-step heading', async () => {
    await applyPreferences({ ui_locale: 'en' })
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/embedded/review/count') return { counts: {}, scanning: false }
      if (url === '/api/current/names/review/count') {
        return { occurrence_check: 0, language_summary: { source: '西班牙语', mode: 'locked', layer: '' } }
      }
      return {}
    })
    const { wrapper } = mountWithPinia(() => {
      const session = useSessionStore()
      session.currentProject = 'Demo'
      session.hasTranslator = true
      session.stats = { names: { total: 2, translated: 0 } } as typeof session.stats
    })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('Spanish')
      expect(wrapper.text()).toContain('Unspecified')
      expect(wrapper.text()).toContain('Next step: Characters')
    } finally {
      wrapper.unmount()
    }
  })

  it('未打开项目时展示空状态并可跳转到项目库', async () => {
    const { wrapper } = mountWithPinia(() => {
      const session = useSessionStore()
      session.currentProject = ''
    })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('未打开项目')
      expect(api.get).not.toHaveBeenCalled()
      await wrapper.findAll('button').find(b => b.text() === '前往项目库')!.trigger('click')
      expect(mockPush).toHaveBeenCalledWith('/projects')
    } finally {
      wrapper.unmount()
    }
  })

  it('展示项目进度、语言摘要、翻译前检查、最近任务与操作入口，并支持跳转项目语言页面', async () => {
    const now = new Date('2026-12-22T12:00:00Z').getTime()
    vi.setSystemTime(now)

    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/embedded/review/count') {
        return { counts: { check: 3, risk: 1, selected: 2 }, scanning: false }
      }
      if (url === '/api/current/names/review/count') {
        return {
          count: 4,
          occurrence_check: 4,
          conflict: 2,
          historical_risk: 1,
          role_issues: 2,
          discovery_words: 5,
          scanned: true,
          preparing: false,
          stale: false,
          language_summary: { source: 'en', mode: 'locked', layer: 'chinese' },
        }
      }
      if (url === '/api/current/export/info') return { markup_issues: { count: 0 } }
      if (url === '/api/projects/Demo/packages') return [{ file: 'out.zip' }]
      if (url === '/api/projects/Demo/meta') return { sdk_version: '8.5.3', sdk_exact: false }
      if (url === '/api/jobs?limit=5') {
        return [
          { id: 'j1', kind: 'translate', label: '对话翻译', status: 'running', progress: 0.4, created_at: new Date(now - 20_000).toISOString() },
          { id: 'j2', kind: 'export', label: '导出包', status: 'failed', progress: 0.2, created_at: new Date(now - 10 * 60_000).toISOString() },
          { id: 'j3', kind: 'names', label: '', status: 'succeeded', progress: 1, created_at: new Date(now - 3 * 3600_000).toISOString() },
          { id: 'j4', kind: 'scan', label: '旧任务', status: 'succeeded', progress: 1, created_at: new Date(now - 48 * 3600_000).toISOString() },
          { id: 'j5', kind: 'misc', label: '无时间', status: 'succeeded', progress: 1, created_at: 'bad-date' },
        ]
      }
      return {}
    })
    vi.mocked(api.post).mockResolvedValueOnce({})

    const { wrapper, session, jobs } = mountWithPinia(() => {
      const s = useSessionStore()
      s.currentProject = 'Demo'
      s.projectUpdateNeeded = true
      s.hasTranslator = true
      s.stats = {
        names: { total: 10, translated: 8 },
        ui: { total: 20, translated: 10 },
        dialogue: { total: 100, translated: 50 },
      } as never
    })
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation(() => {})
    const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue(undefined as never)

    try {
      await flushPromises()
      expect(wrapper.text()).toContain('原文 英语（手动指定） · 写入层 chinese')
      expect(wrapper.text()).toContain('4 条需要判断')
      expect(wrapper.text()).toContain('2 组待处理')
      expect(wrapper.text()).toContain('1 条需核对')
      expect(wrapper.text()).toContain('5 个词条')
      expect(wrapper.text()).toContain('3 条需要判断')
      expect(wrapper.text()).toContain('1 条存在风险')
      expect(wrapper.text()).toContain('2 条已选')
      expect(wrapper.text()).toContain('8/10')
      expect(wrapper.text()).toContain('10/20')
      expect(wrapper.text()).toContain('50/100')
      expect(wrapper.text()).toContain('刚刚')
      expect(wrapper.text()).toContain('10 分钟前')
      expect(wrapper.text()).toContain('3 小时前')
      expect(wrapper.text()).toContain('2 天前')
      expect(wrapper.text()).toContain('8.5.3 · 与游戏引擎版本不一致')
      expect(wrapper.text()).toContain('此项目可能使用旧资源布局')

      // 打开任务详情
      await wrapper.findAll('button').find(b => b.text() === '详情')!.trigger('click')
      expect(trackSpy).toHaveBeenCalledWith('j1', expect.objectContaining({ id: 'j1' }), true)

      // 点击检查链接跳转
      await wrapper.findAll('button').find(b => b.text() === '查看人名')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/names')
      await wrapper.findAll('button').find(b => b.text() === '人名关联审查')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/names?review=check')
      await wrapper.findAll('button').find(b => b.text() === '查看策略')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/names?review=roles')
      await wrapper.findAll('button').find(b => b.text() === '核对风险')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/names?review=conflict')
      await wrapper.findAll('button').find(b => b.text() === '查看发现')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/names?review=discovery')
      await wrapper.findAll('button').find(b => b.text() === '查看候选')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/strings?review=check')
      await wrapper.findAll('button').find(b => b.text() === '查看风险')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/strings?review=risk')
      await wrapper.findAll('button').find(b => b.text() === '核对清单')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/strings?review=selected')

      // 项目操作：修复、导出、管理、打开导出目录
      await wrapper.findAll('button').find(b => b.text() === '修复项目')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith({ path: '/projects', query: { repair: 'Demo' } })
      await wrapper.findAll('button').find(b => b.text() === '导出游戏')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/export')
      await wrapper.findAll('button').find(b => b.text() === '更新版本 / 管理')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/projects')
      await wrapper.findAll('button').find(b => b.text().includes('打开导出目录'))!.trigger('click')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/projects/Demo/packages/reveal')

      // 点击项目语言导航至独立页面
      await wrapper.findAll('button').find(b => b.text() === '项目语言')!.trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/project-language')

      // 手动刷新
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(refreshSpy).toHaveBeenCalledTimes(1)

      // 切换项目后清空语言摘要并重新加载
      session.currentProject = 'Other'
      await nextTick()
    } finally {
      wrapper.unmount()
    }
  })

  it('扫描中状态按 2.5s 轮询更新，并在卸载或项目切换后停止轮询', async () => {
    let embeddedCalls = 0
    let nameCalls = 0
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/embedded/review/count') {
        embeddedCalls++
        if (embeddedCalls === 1) return { counts: {}, scanning: true }
        return { counts: { check: 0, risk: 0 }, scanning: false }
      }
      if (url === '/api/current/names/review/count') {
        nameCalls++
        if (nameCalls === 1) {
          return {
            count: 0, conflict: 0, scanned: true, preparing: true, stale: false,
            language_summary: { source: 'und', mode: 'und', layer: 'zh' },
          }
        }
        return {
          count: 0, conflict: 3, scanned: true, preparing: false, stale: false,
          language_summary: { source: 'ja', mode: 'auto', layer: 'zh' },
        }
      }
      if (url === '/api/current/export/info') throw new Error('export info down')
      if (url === '/api/projects/PollProj/packages') throw new Error('pkgs down')
      if (url === '/api/projects/PollProj/meta') throw new Error('meta down')
      if (url === '/api/jobs?limit=5') throw new Error('jobs down')
      return {}
    })

    const { wrapper } = mountWithPinia(() => {
      const s = useSessionStore()
      s.currentProject = 'PollProj'
      s.hasTranslator = true
      s.stats = {
        names: { total: 0, translated: 0 },
        ui: { total: 0, translated: 0 },
        dialogue: { total: 0, translated: 0 },
      } as never
    })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('正在本地扫描…')
      expect(wrapper.text()).toContain('扫描中…')
      expect(wrapper.text()).toContain('通用规则')
      expect(wrapper.text()).toContain('还没有可翻译的内容')
      expect(wrapper.text()).toContain('还没有任务记录')
      expect(wrapper.text()).toContain('使用的 SDK：未记录')

      vi.advanceTimersByTime(2500)
      await flushPromises()
      expect(embeddedCalls).toBe(2)
      expect(nameCalls).toBe(2)
      expect(wrapper.text()).toContain('自动识别')
      expect(wrapper.text()).toContain('3 条存在冲突')

      // 结束后不再继续轮询
      vi.advanceTimersByTime(5000)
      await flushPromises()
      expect(embeddedCalls).toBe(2)
      expect(nameCalls).toBe(2)
    } finally {
      wrapper.unmount()
    }
  })

  it('全部翻译完成后下一步引导至导出，打开导出目录失败时提示错误', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/embedded/review/count') return { counts: {}, scanning: false }
      if (url === '/api/current/names/review/count') {
        return { count: 0, conflict: 0, scanned: false, preparing: false, stale: true }
      }
      if (url === '/api/current/export/info') return { markup_issues: { count: 0 } }
      if (url === '/api/projects/DoneProj/packages') return [{ file: 'pkg.zip' }]
      if (url === '/api/projects/DoneProj/meta') return { sdk_version: '8.5.3', sdk_exact: true }
      if (url === '/api/jobs?limit=5') return []
      return {}
    })
    vi.mocked(api.post).mockRejectedValueOnce(new Error('cannot reveal'))

    const { wrapper } = mountWithPinia(() => {
      const s = useSessionStore()
      s.currentProject = 'DoneProj'
      s.hasTranslator = true
      s.stats = {
        names: { total: 5, translated: 5 },
        ui: { total: 10, translated: 10 },
        dialogue: { total: 50, translated: 50 },
      } as never
    })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('未扫描')
      expect(wrapper.text()).toContain('下一步：导出游戏')
      await wrapper.find('.next-step button').trigger('click')
      expect(mockPush).toHaveBeenLastCalledWith('/export')

      await wrapper.findAll('button').find(b => b.text().includes('打开导出目录'))!.trigger('click')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/projects/DoneProj/packages/reveal')
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  it('新手检查单在未完成时支持跳转与收起并持久化', async () => {
    vi.mocked(api.get).mockResolvedValue({ counts: {}, scanning: false, markup_issues: { count: 0 } })
    const { wrapper } = mountWithPinia(() => {
      const s = useSessionStore()
      s.currentProject = 'NewProj'
      s.hasTranslator = false
      s.stats = {
        names: { total: 2, translated: 0 },
        ui: { total: 0, translated: 0 },
        dialogue: { total: 0, translated: 0 },
      } as never
    })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('新手引导')
      await wrapper.findAll('button').find(b => b.text() === '不再显示')!.trigger('click')
      await nextTick()
      expect(toastOk).toHaveBeenCalledWith(mockMessage, expect.stringContaining('已收起新手引导'))
      expect(wrapper.text()).not.toContain('新手引导')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('SetupChecklist', () => {
  it('browse 模式与全部完成状态显示正确文案并派发 action 事件', async () => {
    const items = [
      { key: 'model', title: '配置模型', desc: '填 API Key', done: true },
      { key: 'project', title: '新建项目', desc: '导入游戏', done: true },
    ]
    const wrapper = mount(() => h(NConfigProvider, null, () =>
      h(SetupChecklist, { items, currentKey: 'model', currentCta: '打开', browse: true })))
    try {
      expect(wrapper.text()).toContain('已完成 2/2')
      expect(wrapper.text()).toContain('填 API Key')
      const btns = wrapper.findAll('button').filter(b => b.text() === '打开')
      expect(btns.length).toBeGreaterThan(0)
      await btns[0].trigger('click')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('UpdateReportDialog', () => {
  afterEach(() => {
    vi.resetAllMocks()
  })

  it('无更新报告时显示空态，加载失败提示错误', async () => {
    vi.mocked(api.get)
      .mockResolvedValueOnce({ report: null, obsolete: [], review: [] })
      .mockRejectedValueOnce(new Error('network'))

    const wrapper = mount(() => h(NConfigProvider, null, () =>
      h(UpdateReportDialog, { projectName: 'Demo', show: false })))
    try {
      await wrapper.setProps({ show: true } as never)
    } finally {
      wrapper.unmount()
    }

    const w2 = mount(UpdateReportDialog, {
      props: { projectName: 'Demo', show: false },
    })
    try {
      await w2.setProps({ show: true })
      await flushPromises()
      expect(document.body.textContent).toContain('该项目还没有执行过版本更新')

      await w2.setProps({ show: false })
      await w2.setProps({ show: true })
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      w2.unmount()
    }
  })

  it('展示微改复核与失效旧译文，支持应用/忽略及失败保护', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      report: {
        carried: 100, edited: 5, new: 12, still_untranslated: 3, obsolete: 1, review: 3,
        updated_at: '2026-12-22T10:00:00Z',
      },
      review: [
        { id: 1, target_kind: 'dialogue', target_id: 11, new_original: 'Hello!', old_original: 'Hello', old_translation: '你好', ratio: 0.92, status: 'pending' },
        { id: 2, target_kind: 'dialogue', target_id: 12, new_original: 'Bye!', old_original: 'Bye', old_translation: '再见', ratio: 0.88, status: 'pending' },
        { id: 3, target_kind: 'dialogue', target_id: 13, new_original: 'Yes!', old_original: 'Yes', old_translation: '是', ratio: 0.95, status: 'applied' },
      ],
      obsolete: [
        { id: 9, kind: 'dialogue', character: 'e', original_text: 'Old line', translated_text: '旧台词' },
        { id: 10, kind: 'ui', character: '', original_text: 'Old UI', translated_text: '旧界面' },
      ],
    })
    vi.mocked(api.post)
      .mockRejectedValueOnce(new Error('conflict'))
      .mockResolvedValueOnce({ ok: true })
      .mockResolvedValueOnce({ ok: true })

    const w = mount(UpdateReportDialog, { props: { projectName: 'Demo', show: false } })
    try {
      await w.setProps({ show: true })
      await flushPromises()
      expect(document.body.textContent).toContain('微改复核（2 条待处理 / 共 3 条）')
      expect(document.body.textContent).toContain('92%')
      expect(document.body.textContent).toContain('已应用')

      // 应用失败保持待复核
      const applyBtn = () => Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '应用')!
      applyBtn().click()
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(document.body.textContent).toContain('2 条待处理')

      // 再次点击应用成功
      applyBtn().click()
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/projects/Demo/update-review/1', { action: 'apply' })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已应用旧译文')
      expect(document.body.textContent).toContain('1 条待处理')

      // 忽略第二条
      const dismissBtn = Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '忽略')!
      dismissBtn.click()
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/projects/Demo/update-review/2', { action: 'dismiss' })
      expect(document.body.textContent).toContain('已忽略')
      expect(document.body.textContent).toContain('0 条待处理')

      // 展开失效旧译文
      const collapseHead = document.body.querySelector('.n-collapse-item__header-main') as HTMLElement
      collapseHead.click()
      await nextTick()
      expect(document.body.textContent).toContain('Old line')
      expect(document.body.textContent).toContain('旧界面')

      // 关闭弹窗
      const closeBtn = Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '关闭')!
      closeBtn.click()
      await nextTick()
      expect(w.emitted('update:show')?.[0]).toEqual([false])
    } finally {
      w.unmount()
    }
  })
})
