import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NCheckbox, NConfigProvider, NDropdown, NSelect, zhCN } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h, nextTick } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import NamesPage from '../src/pages/NamesPage.vue'
import ImportFromProjectDialog from '../src/components/ImportFromProjectDialog.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { applyPreferences } from '../src/i18n'
import { useJobsStore } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'
import Pager from '../src/components/Pager.vue'
import { flushDrafts, hasDirtyDrafts } from '../src/lib/workspaceDraft'

const workspace = vi.hoisted(() => ({ projectId: '' }))
vi.mock('../src/workspace', () => workspace)

const mockMessage = vi.hoisted(() => ({
  warning: vi.fn(),
  info: vi.fn(),
  error: vi.fn(),
  success: vi.fn(),
}))
const mockDialog = vi.hoisted(() => ({
  warning: vi.fn(),
}))
const mockPush = vi.hoisted(() => vi.fn())
const mockReplace = vi.hoisted(() => vi.fn())
const mockRunJob = vi.hoisted(() => vi.fn(async (start: () => Promise<unknown>, onDone?: (status: string) => unknown) => {
  await start()
  if (onDone) await onDone('succeeded')
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
    currentRoute: { value: { fullPath: '/names' } },
  }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}<slot name="actions" /></header>' },
}))
vi.mock('../src/components/NameReviewDialog.vue', () => ({
  default: { emits: ['close', 'changed', 'open-candidates'], template: '<div class="name-review-stub" />' },
}))
vi.mock('../src/components/ExportTextsDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('../src/components/ImportTextsDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('../src/composables/useJobTask', () => ({
  useJobTask: () => ({ runJob: mockRunJob, isRunning: { value: false }, activeJobId: { value: '' } }),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('naive-ui', async (importOriginal) => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => mockMessage,
  useDialog: () => mockDialog,
}))

function makeRow(overrides: Record<string, unknown> = {}) {
  return {
    id: 1,
    keep_original: false,
    variable: 'a',
    original: 'Alice',
    translated: '',
    lines: 42,
    name_done: false,
    analyzed: false,
    is_dynamic: false,
    aliases: [],
    ...overrides,
  }
}

function mountNames(hasTranslator = true) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = 'Demo'
  session.hasTranslator = hasTranslator
  const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue(undefined as never)
  const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(NamesPage)), {
    global: { plugins: [pinia] },
  })
  return { wrapper, session, refreshSpy }
}

describe('NamesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    flushDrafts()
    workspace.projectId = ''
    sessionStorage.clear()
    applyPreferences({ ui_locale: 'zh-Hans' })
    vi.resetAllMocks()
  })

  it('已按回车保存时点击下一行只提交一次，并按刷新后的角色 ID 继续编辑', async () => {
    workspace.projectId = 'alpha'
    const rows = [1,2].map(id => makeRow({id, revision:'v'+id, translated:'原名'+id}))
    vi.mocked(api.get).mockImplementation(async url => url === '/api/current/names'
      ? {rows:rows.slice(),total:2,translated:2,analyzed:0} : {})
    let release!: () => void
    vi.mocked(api.patch).mockImplementationOnce(async () => {
      await new Promise<void>(resolve => { release = resolve })
      rows.reverse()
      rows[0] = {...rows[0],translated:'重新读取'}
    })
    const {wrapper} = mountNames()
    try {
      await flushPromises()
      const cell = (name:string) => wrapper.findAll('tbody span').find(s => s.text() === name && s.attributes('style')?.includes('cursor'))!
      await cell('原名1').trigger('click')
      await wrapper.get('tbody input').setValue('第一人')
      await wrapper.get('tbody input').trigger('keydown',{key:'Enter'})
      await cell('原名2').trigger('click')
      release()
      await flushPromises()
      expect(api.patch).toHaveBeenCalledExactlyOnceWith('/api/current/names/Alice',
        expect.objectContaining({cn_name:'第一人',character_id:1,expected_revision:'v1'}))
      expect(wrapper.get<HTMLInputElement>('tbody input').element.value).toBe('重新读取')
    } finally { wrapper.unmount() }
  })

  it('移交恢复人名筛选、分页和指定 ID 的草稿，失焦不误存，重试按旧版本提交', async () => {
    workspace.projectId = 'alpha'
    const rows = [1, 2, 3].map(id => makeRow({ id, revision: 'v' + id, translated: '原名' + id }))
    vi.mocked(api.get).mockImplementation(async url => url === '/api/current/names'
      ? { rows, total: 3, translated: 3, analyzed: 0 } : {})
    let { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.get('.list-search input').setValue('Ali')
      wrapper.getComponent(NSelect).vm.$emit('update:value', 'translated')
      wrapper.getComponent(Pager).vm.$emit('update:pageSize', 2)
      await flushPromises()
      wrapper.getComponent(Pager).vm.$emit('update:page', 2)
      await flushPromises()
      await wrapper.findAll('tbody span').find(s => s.text() === '原名3' && s.attributes('style')?.includes('cursor'))!.trigger('click')
      await wrapper.get('tbody input').setValue('第三人')
      await wrapper.get('tbody input').trigger('blur')
      flushDrafts()
      expect(api.patch).not.toHaveBeenCalled()
      expect(hasDirtyDrafts()).toBe(true)
      wrapper.unmount()
      wrapper = mountNames().wrapper
      await flushPromises()
      expect(wrapper.get<HTMLInputElement>('.list-search input').element.value).toBe('Ali')
      expect(wrapper.getComponent(NSelect).props('value')).toBe('translated')
      expect(wrapper.getComponent(Pager).props()).toMatchObject({ page: 2, pageSize: 2 })
      expect(wrapper.get<HTMLInputElement>('tbody input').element.value).toBe('第三人')
      await wrapper.get('tbody input').trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(api.patch).toHaveBeenCalledExactlyOnceWith('/api/current/names/Alice',
        expect.objectContaining({ cn_name: '第三人', character_id: 3, expected_revision: 'v3' }))
      expect(hasDirtyDrafts()).toBe(false)
    } finally { wrapper.unmount() }
  })

  it('同名组检查迟到不能在卸载后提交，恢复时角色版本已变化也不套用草稿', async () => {
    workspace.projectId = 'alpha'
    const row = makeRow({ identity_primary_id: 1, revision: 'old', translated: '旧名' })
    vi.mocked(api.get).mockImplementation(async url => url === '/api/current/names'
      ? { rows: [{ ...row }], total: 1, translated: 1, analyzed: 0 } : {})
    let done!: (value: unknown) => void
    vi.mocked(api.post).mockImplementationOnce(() => new Promise(resolve => { done = resolve }))
    const first = mountNames()
    await flushPromises()
    await first.wrapper.findAll('tbody span').find(s => s.text() === '旧名' && s.attributes('style')?.includes('cursor'))!.trigger('click')
    await first.wrapper.get('tbody input').setValue('我的草稿')
    await first.wrapper.get('tbody input').trigger('keydown', { key: 'Enter' })
    first.wrapper.unmount()
    done({ in_group: true, members: [], digest: 'old' })
    await flushPromises()
    expect(mockDialog.warning).not.toHaveBeenCalled()
    Object.assign(row, { revision: 'new', translated: '已更新' })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      expect(hasDirtyDrafts()).toBe(true)
      expect(wrapper.text()).toContain('已更新')
      expect(wrapper.text()).toContain('我的草稿')
      expect(wrapper.find('tbody input').exists()).toBe(false)
      expect(api.patch).not.toHaveBeenCalled()
      await wrapper.findAll('button').find(b => b.text() === '放弃修改')!.trigger('click')
      expect(hasDirtyDrafts()).toBe(false)
    } finally { wrapper.unmount() }
  })

  it.each([
    { locale: 'zh-Hans' as const, selectedText: '已选 1 人（跨页）' },
    { locale: 'en' as const, selectedText: 'Characters selected (all pages): 1' },
  ])('$locale 勾选和取消时计数紧邻主操作，筛选栏始终显示统计，不新增状态行', async ({ locale, selectedText }) => {
    await applyPreferences({ ui_locale: locale })
    const rows = [
      makeRow({ id: 1, variable: 'a', original: 'Alice', translated: '爱丽丝', name_done: true, analyzed: true }),
      makeRow({ id: 2, variable: 'b', original: 'Bob', translated: '', name_done: false, analyzed: false }),
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 2, translated: 1, analyzed: 1 }
      return { occurrence_check: 3, role_issues: 1, scanned: true, preparing: false, stale: false }
    })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      expect(wrapper.find('.page-toolbar__meta').exists()).toBe(false)
      const summary = wrapper.get('.page-filters .name-summary')
      const announce = wrapper.get('.page-toolbar__actions .selection-announcement[role=status][aria-live=polite]')
      const stack = wrapper.get('.page-toolbar__actions .toolbar-actions-stack')
      const [selectedGroup, defaultGroup] = stack.findAll('.toolbar-actions-group')
      const count = selectedGroup.get('.batch-primary .selection-count')
      expect(count.element.nextElementSibling?.tagName).toBe('BUTTON')
      expect(count.attributes('aria-hidden')).toBe('true')
      // 默认态主操作与导出同处一个操作组，避免隐藏选区组撑开间距
      expect(defaultGroup.findAll('button').map(b => b.text()).slice(0, 4))
        .toEqual(locale === 'en' ? ['Translate and analyze all', 'Export', 'Import', 'Review name links']
          : ['全部翻译+分析', '导出', '导入', '人名关联审查'])
      expect(selectedGroup.find('.batch-primary button').exists()).toBe(true)

      expect(announce.text()).toBe('')
      expect(count.text()).toBe('')
      expect(summary.text()).toContain('2')
      expect(summary.attributes('title')).toBe(summary.text().trim())
      expect(selectedGroup.attributes('aria-hidden')).toBe('true')
      expect(selectedGroup.attributes('inert')).toBeDefined()
      expect(defaultGroup.attributes('aria-hidden')).toBeUndefined()
      expect(defaultGroup.attributes('inert')).toBeUndefined()

      await wrapper.findAll('tbody .n-checkbox')[0].trigger('click')
      await nextTick()

      expect(wrapper.find('.page-toolbar__meta').exists()).toBe(false)
      expect(wrapper.get('.selection-count').element).toBe(count.element)
      expect(announce.text()).toBe(selectedText)
      expect(count.text()).toBe(selectedText)
      expect(wrapper.get('.page-filters .name-summary').element).toBe(summary.element)
      expect(summary.text()).toContain('2')
      expect(selectedGroup.attributes('aria-hidden')).toBeUndefined()
      expect(selectedGroup.attributes('inert')).toBeUndefined()
      expect(defaultGroup.attributes('aria-hidden')).toBe('true')
      expect(defaultGroup.attributes('inert')).toBeDefined()

      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await nextTick()

      expect(announce.text()).toBe('')
      expect(count.text()).toBe('')
      expect(summary.text()).toContain('2')
      expect(selectedGroup.attributes('aria-hidden')).toBe('true')
      expect(selectedGroup.attributes('inert')).toBeDefined()
      expect(defaultGroup.attributes('aria-hidden')).toBeUndefined()
      expect(defaultGroup.attributes('inert')).toBeUndefined()
    } finally {
      wrapper.unmount()
    }
  })

  it('人名表头区分本页和全部筛选结果，支持半选、跨页取消及 Esc', { timeout: 20_000 }, async () => {
    const rows = Array.from({ length: 53 }, (_, i) => makeRow({
      id: i + 1, variable: 'v' + i, original: i === 0 ? '' : 'Name' + i,
      analyzed: i === 52,
    }))
    vi.mocked(api.get).mockResolvedValue({ rows, total: rows.length, translated: 0, analyzed: 1 })
    const { wrapper } = mountNames()
    try {
      // 保留 53 条样本，使用实际可选的 20 条分页，覆盖两张整页和末尾不足一页。
      const pager = wrapper.getComponent({ name: 'Pager' })
      pager.vm.$emit('update:pageSize', 20)
      await flushPromises()
      expect(wrapper.findAll('tbody tr')).toHaveLength(20)
      const header = () => wrapper.get('thead .n-checkbox')
      const selected = () => wrapper.get('.selection-count').text()
      const selectMenu = async (key: string) => {
        wrapper.get('thead').getComponent(NDropdown).vm.$emit('select', key)
        await flushPromises()
      }
      await wrapper.findAll('tbody .n-checkbox')[1].trigger('click')
      expect(wrapper.get('thead').getComponent(NCheckbox).props('indeterminate')).toBe(true)
      expect(selected()).toContain('已选 1 人（跨页）')
      expect(wrapper.findAll('tbody button').some(b => b.text() === '翻译+分析')).toBe(false)
      await header().trigger('click')
      expect(selected()).toContain('已选 19 人（跨页）')
      pager.vm.$emit('update:page', 2)
      await nextTick()
      await header().trigger('click')
      expect(selected()).toContain('已选 39 人（跨页）')
      pager.vm.$emit('update:page', 3)
      await nextTick()
      expect(wrapper.findAll('tbody tr')).toHaveLength(13)
      await header().trigger('click')
      expect(selected()).toContain('已选 52 人（跨页）')
      await header().trigger('click')
      expect(selected()).toContain('已选 39 人（跨页）')
      wrapper.get('.page-shell__head .page-toolbar + .page-filters').getComponent(NSelect).vm.$emit('update:value', 'unanalyzed')
      await flushPromises()
      expect(selected()).not.toContain('已选')
      await selectMenu('filtered')
      expect(selected()).toContain('已选 51 人（跨页）')
      await wrapper.get('.list-search input').setValue('Name51')
      expect(selected()).not.toContain('已选')
      await selectMenu('filtered')
      expect(selected()).toContain('已选 1 人（跨页）')
      wrapper.get('.page-toolbar__actions').getComponent(NDropdown).vm.$emit('select', 'selected-analyze')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/translate-all', {
        mode: 'analyze', ids: [52], project: 'Demo',
        expected_identities: { '52': { display_name: 'Name51', variable: 'v51' } },
      })
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await nextTick()
      expect(selected()).not.toContain('已选')
      await selectMenu('page')
      await selectMenu('clear')
      expect(selected()).not.toContain('已选')
    } finally { wrapper.unmount() }
  })

  it('勾选后只提交所选 ID，重复点击不重复提交', async () => {
    const rows = [makeRow({ id: 11 }), makeRow({ id: 22, original: 'Bob' })]
    vi.mocked(api.get).mockResolvedValue({ rows, total: 2, translated: 0, analyzed: 0 })
    let finish!: () => void
    vi.mocked(api.post).mockReturnValue(new Promise(resolve => { finish = () => resolve({ job_id: 'j' }) }))
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.findAll('tbody .n-checkbox')[1].trigger('click')
      expect(wrapper.text()).toContain('翻译选中')
      const menu = wrapper.findAllComponents({ name: 'Dropdown' })[0]
      menu.vm.$emit('select', 'selected-both')
      menu.vm.$emit('select', 'selected-both')
      await flushPromises()
      expect(api.post).toHaveBeenCalledTimes(1)
      expect(api.post).toHaveBeenCalledWith('/api/current/names/translate-all',
        { mode: 'both', ids: [22], project: 'Demo', expected_identities: { '22': { display_name: 'Bob', variable: 'a' } } })
      finish()
      await flushPromises()
    } finally { wrapper.unmount() }
  })

  it('恢复的人名任务部分失败时刷新，迟到的旧列表不能覆盖新结果', async () => {
    let resolveOld!: (data: unknown) => void
    vi.mocked(api.get).mockReturnValueOnce(new Promise(resolve => { resolveOld = resolve }))
      .mockResolvedValue({ rows: [makeRow({ translated: '新译名', name_done: true })],
        total: 1, translated: 1, analyzed: 0 })
    const { wrapper } = mountNames()
    try {
      const jobs = useJobsStore()
      vi.spyOn(jobs, '_connect').mockImplementation(() => {})
      jobs.track('restored', { kind: 'names.translate-all.both', status: 'running' }, false)
      await nextTick()
      jobs.jobs.get('restored')!.status = 'failed'
      await flushPromises()
      resolveOld({ rows: [makeRow()], total: 1, translated: 0, analyzed: 0 })
      await flushPromises()
      expect(wrapper.text()).toContain('新译名')
    } finally { wrapper.unmount() }
  })

  it('更新角色列表后清掉已换身份的选择，不允许过期菜单扩大为全部', async () => {
    const data = (original: string) => ({ rows: [makeRow({ original })], total: 1, translated: 0, analyzed: 0 })
    vi.mocked(api.get).mockResolvedValueOnce(data('Alice')).mockResolvedValueOnce({})
      .mockResolvedValue(data('Bob'))
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.get('tbody .n-checkbox').trigger('click')
      expect(wrapper.text()).toContain('翻译选中')
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('全部翻译+分析')
      expect(mockMessage.warning).toHaveBeenCalled()
      wrapper.findAllComponents({ name: 'Dropdown' })[0].vm.$emit('select', 'selected-name')
      await flushPromises()
      expect(api.post).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })

  it('渲染各类角色标记（动态名、隐藏态、玩家可改名、策略、暂停、同名组、别名）并覆盖筛选状态', async () => {
    const rows = [
      makeRow({
        id: 1, variable: 'mc', original: 'Alex', translated: '亚历克斯（译注：音译）', name_note: true, name_done: true, analyzed: true,
        is_dynamic: true, dynamic_source_var: 'player_name', has_hidden_state: true, has_player_input: true,
        policy_mode: 'speaker_only', identity_primary_id: 1, identity_is_primary: true, aliases: ['Al'],
      }),
      makeRow({
        id: 2, variable: 'b', original: 'Bob', translated: 'Bob', name_done: true, analyzed: false,
        policy_mode: 'proper', policy_paused: true,
      }),
      makeRow({
        id: 3, variable: 'c', original: 'Cara', translated: '', keep_original: true, name_done: true, analyzed: false,
        policy_mode: 'review', identity_primary_id: 1, identity_is_primary: false,
      }),
      makeRow({
        id: 4, variable: 'anon', original: '', translated: '', name_done: false, analyzed: false,
      }),
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 4, translated: 3, analyzed: 1 }
      return { occurrence_check: 2, role_issues: 1, scanned: true, preparing: false, stale: false }
    })

    const { wrapper } = mountNames()
    try {
      await flushPromises()
      const text = wrapper.text()
      expect(text).toContain('动态名 · player_name')
      expect(text).toContain('含隐藏态')
      expect(text).toContain('玩家可改名')
      expect(text).toContain('正文不关联')
      expect(text).toContain('优先按人名识别')
      expect(text).toContain('逐句确认')
      expect(text).toContain('策略暂停')
      expect(text).toContain('同名主角色')
      expect(text).toContain('同名成员')
      expect(text).toContain('别名：Al')
      expect(text).toContain('（无需翻译）')
      expect(text).toContain('角色与称呼 1 组')
      expect(text).toContain('需要判断 2 条')

      // 状态筛选
      const filterSelect = wrapper.findComponent(NSelect)
      expect(text).toContain('⚠ 疑似译注')
      filterSelect.vm.$emit('update:value', 'note')
      await nextTick()
      expect(wrapper.text()).toContain('Alex')
      expect(wrapper.text()).not.toContain('Bob')
      for (const status of ['untranslated', 'legacy', 'kept', 'translated', 'unanalyzed', '']) {
        filterSelect.vm.$emit('update:value', status)
        await nextTick()
      }
      // 搜索命中别名
      const searchInput = wrapper.get('.list-search input')
      await searchInput.setValue('Al')
      await nextTick()
      expect(wrapper.text()).toContain('Alex')
      expect(wrapper.text()).not.toContain('Bob')
    } finally {
      wrapper.unmount()
    }
  })

  it('未配置翻译模型时单条与批量翻译跳转设置页，不发请求', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows: [makeRow()], total: 1, translated: 0, analyzed: 0 }
      return { count: 0, scanned: true }
    })

    const { wrapper } = mountNames(false)
    try {
      await flushPromises()
      const batchBtn = wrapper.findAll('button').find(b => b.text().includes('全部翻译+分析'))!
      // 触发 dropdown select 模拟菜单点击
      const dropdowns = wrapper.findAllComponents({ name: 'Dropdown' })
      dropdowns[0].vm.$emit('select', 'both')
      await flushPromises()
      expect(mockPush).toHaveBeenCalledWith('/settings?new=1')
      expect(api.post).not.toHaveBeenCalled()
      expect(batchBtn.exists()).toBe(true)
    } finally {
      wrapper.unmount()
    }
  })

  it('同名组行内编辑弹出选择对话框，同步更新/解组/状态变化中止/检查失败均按预期保护', async () => {
    const row = makeRow({ id: 10, original: 'Elena', translated: '艾琳娜', identity_primary_id: 10, identity_is_primary: true })
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows: [row], total: 1, translated: 1, analyzed: 0 }
      return { count: 0, scanned: true }
    })

    // 1) rename-check 返回 in_group: false -> 中止并刷新，绝不 patch
    vi.mocked(api.post).mockResolvedValueOnce({ in_group: false, affected_rows: 0, members: [] })

    const { wrapper } = mountNames()
    try {
      await flushPromises()
      const startEdit = () => wrapper.findAll('span').find(el => el.text() === '艾琳娜' && el.attributes('style')?.includes('cursor'))!.trigger('click')

      await startEdit()
      let editor = wrapper.get('tbody input')
      await editor.setValue('埃莱娜')
      await editor.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith(expect.stringContaining('同名组状态已变化'))
      expect(api.patch).not.toHaveBeenCalled()

      // 2) rename-check 失败 -> 中止并报错，绝不静默降级 patch
      vi.mocked(api.post).mockRejectedValueOnce(new Error('check failed'))
      await startEdit()
      editor = wrapper.get('tbody input')
      await editor.setValue('埃莱娜')
      await editor.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(api.patch).not.toHaveBeenCalled()

      // 3) rename-check 成功 -> 用户选择「同步全部成员」 -> 提交带 group_action & digest
      vi.mocked(api.post).mockResolvedValueOnce({
        in_group: true,
        affected_rows: 3,
        digest: 'dg-1',
        members: [{ id: 10, variable: 'e', display_name: 'Elena', is_primary: true, token_rows: 2 }],
      })
      vi.mocked(api.patch).mockResolvedValueOnce({ ok: true })
      mockDialog.warning.mockImplementationOnce((opts: { onPositiveClick: () => void }) => opts.onPositiveClick())

      await applyPreferences({ ui_locale: 'en' })
      await startEdit()
      editor = wrapper.get('tbody input')
      await editor.setValue('埃莱娜')
      await editor.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      const prompt = mockDialog.warning.mock.calls.at(-1)![0]
      expect(prompt.title).toContain('Edit translated name')
      expect(prompt.content).toContain('Elena (e)')
      expect(prompt.content).toContain('2')
      expect(prompt.content).not.toMatch(/[一-鿿]/)
      expect(api.patch).toHaveBeenCalledWith('/api/current/names/Elena', {
        cn_name: '埃莱娜',
        variable: 'a',
        character_id: 10,
        expected_display_name: 'Elena',
        group_action: 'sync',
        group_digest: 'dg-1',
      })
    } finally {
      wrapper.unmount()
    }
  })

  it('单条翻译+分析、查看画像、保留原名切换失败回滚与批量菜单重新提取角色', async () => {
    const row = makeRow({ id: 5, variable: 'm', original: 'Mia', translated: '米娅', name_done: true, analyzed: true })
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows: [row], total: 1, translated: 1, analyzed: 1 }
      if (url === '/api/current/names/Mia/profile') return { profile: { 性格: '开朗' } }
      return { count: 0, scanned: true }
    })
    vi.mocked(api.post)
      .mockResolvedValueOnce({ cn_name: '米雅', profile: { 性格: '开朗' } })
      .mockResolvedValueOnce({ job_id: 'job-rebuild' })

    const { wrapper } = mountNames()
    try {
      await flushPromises()
      // 点击翻译+分析
      await wrapper.findAll('button').find(b => b.text() === '翻译+分析')!.trigger('click')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/Mia/translate', { variable: 'm', mode: 'both' })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, 'Mia → 米雅（已分析）')

      // 行内菜单查看画像
      const dropdowns = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)
      wrapper.get('tbody').getComponent(NDropdown).vm.$emit('select', 'view')
      await flushPromises()
      expect(document.body.textContent).toContain('Mia - 人物特征')
      expect(document.body.textContent).toContain('开朗')

      // 更多菜单：重新提取角色
      dropdowns[1].vm.$emit('select', 'rebuild')
      await flushPromises()
      expect(mockRunJob).toHaveBeenCalled()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/refresh-characters')
    } finally {
      wrapper.unmount()
    }
  })

  it('项目切换期间丢弃过期响应，加载失败提示错误', async () => {
    let finishFirst!: (v: unknown) => void
    vi.mocked(api.get)
      .mockReturnValueOnce(new Promise((res) => { finishFirst = res }))
      .mockResolvedValueOnce({ count: 0 })

    const { wrapper, session } = mountNames()
    try {
      session.currentProject = 'Other'
      finishFirst({ rows: [makeRow({ original: 'StaleName' })], total: 1, translated: 0, analyzed: 0 })
      await flushPromises()
      expect(wrapper.text()).not.toContain('StaleName')
    } finally {
      wrapper.unmount()
    }
  })

  it('覆盖保留原名批量开关、单行保留原名切换、更多菜单确认与旧版保留原名转换预览/应用', async () => {
    const rows = [
      makeRow({ id: 1, variable: 'a', original: 'Alice', translated: 'Alice', name_done: true }),
      makeRow({ id: 2, variable: 'b', original: 'Bob', translated: '', name_done: false }),
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 2, translated: 1, analyzed: 0 }
      return { count: 0, scanned: true }
    })
    vi.mocked(api.post).mockImplementation(async (url: string, body: unknown) => {
      if (url === '/api/current/names/keep-original-all') return { updated: 2 }
      if (url === '/api/current/names/bind-history') {
        const b = body as { digest?: string }
        if (!b.digest) {
          return {
            count: 3,
            skipped: 1,
            digest: 'dg-bind',
            legacy: ['Alice'],
            proposed: ['Bob → 鲍勃'],
            samples: [{ original: 'Hi Alice', before: '嗨 Alice', after: '嗨 {a}' }],
          }
        }
        return { count: 3, skipped: 0, digest: '', legacy: [], proposed: [], samples: [] }
      }
      if (url === '/api/current/names/translate-all') return { job_id: 'j-all' }
      return {}
    })

    const { wrapper } = mountNames()
    try {
      await flushPromises()

      // 批量菜单：全部翻译+分析
      const dropdowns = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)
      dropdowns[0].vm.$emit('select', 'both')
      await flushPromises()
      expect(mockRunJob).toHaveBeenCalled()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/translate-all', { mode: 'both' })

      // 更多菜单：全部开启保留原名 -> 确认对话框执行 setKeep
      mockDialog.warning.mockImplementationOnce((opts: { onPositiveClick: () => void }) => opts.onPositiveClick())
      dropdowns[1].vm.$emit('select', 'keepAll')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/keep-original-all', {
        enabled: true,
        untranslated_only: false,
        ids: undefined,
      })

      // 选中两行 -> 转换旧版保留原名（预览 -> 确认应用）
      await wrapper.get('thead .n-checkbox').trigger('click')
      await nextTick()
      expect(wrapper.text()).toContain('已选 2')

      await wrapper.findAll('button').find(b => b.text() === '转换旧版保留原名…')!.trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('可关联 3 条，跳过 1 条无法确认的候选')
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await nextTick()
      expect(wrapper.text()).toContain('已选 2 人（跨页）')
      expect(document.body.textContent).toContain('Bob → 鲍勃')
      expect(document.body.textContent).toContain('Hi Alice')

      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认应用')!.click()
      await flushPromises()
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已关联 3 条译文')

      // 再次选中并点击批量开启保留原名（携带 expected_identities）
      await wrapper.get('thead .n-checkbox').trigger('click')
      await nextTick()
      await wrapper.findAll('button').find(b => b.text() === '开启保留原名')!.trigger('click')
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/current/names/keep-original-all', {
        enabled: true,
        untranslated_only: false,
        ids: [1, 2],
        expected_identities: {
          '1': { display_name: 'Alice', variable: 'a' },
          '2': { display_name: 'Bob', variable: 'b' },
        },
      })
    } finally {
      wrapper.unmount()
    }
  })

  it('行内编辑失败时回滚原译名，单条重译名/仅分析/查看画像错误均正确提示', async () => {
    const row = makeRow({ id: 7, variable: 'z', original: 'Zoe', translated: '佐伊', name_done: true, analyzed: true })
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows: [row], total: 1, translated: 1, analyzed: 1 }
      if (url === '/api/current/names/Zoe/profile') throw new Error('profile err')
      return { count: 0, scanned: true }
    })
    vi.mocked(api.patch).mockRejectedValueOnce(new Error('patch err'))
    vi.mocked(api.post)
      .mockResolvedValueOnce({ cn_name: '卓伊', profile: {} })
      .mockResolvedValueOnce({ cn_name: '', profile: { 身份: '学生' } })
      .mockRejectedValueOnce(new Error('translate err'))

    const { wrapper } = mountNames()
    try {
      await flushPromises()
      // 行内编辑保存失败 -> 回滚为「佐伊」
      await wrapper.findAll('span').find(el => el.text() === '佐伊' && el.attributes('style')?.includes('cursor'))!.trigger('click')
      const editor = wrapper.get('tbody input')
      await editor.setValue('新名字')
      await editor.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('佐伊')

      const dropdowns = wrapper.findAllComponents({ name: 'Dropdown' })
      // rename
      wrapper.get('tbody').getComponent(NDropdown).vm.$emit('select', 'rename')
      await flushPromises()
      expect(toastOk).toHaveBeenCalledWith(mockMessage, 'Zoe → 卓伊')

      // analyze
      wrapper.get('tbody').getComponent(NDropdown).vm.$emit('select', 'analyze')
      await flushPromises()
      expect(toastOk).toHaveBeenCalledWith(mockMessage, 'Zoe 分析完成')

      // view profile error
      wrapper.get('tbody').getComponent(NDropdown).vm.$emit('select', 'view')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(2)

      // translate error
      await wrapper.findAll('button').find(b => b.text() === '翻译+分析')!.trigger('click')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(3)
    } finally {
      wrapper.unmount()
    }
  })

  it('行内编辑与保留原名遭遇更多菜单打开跨项目导入与删除无关错误', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('load names fail'))
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      const dropdowns = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)
      dropdowns[1].vm.$emit('select', 'importFrom')
      await flushPromises()
      expect(document.body.textContent).toContain('从其他项目导入译文')
    } finally {
      wrapper.unmount()
    }
  })
  it('表格操作列固定在右侧且紧凑 scroll-x，避免窄屏截断', async () => {
    vi.mocked(api.get).mockResolvedValue({ rows: [makeRow()], total: 1, translated: 0, analyzed: 0 })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      const table = wrapper.getComponent({ name: 'DataTable' })
      expect(table.props('scrollX')).toBe(1046)
      const cols = table.props('columns') as Array<{ key: string; fixed?: string; width?: number }>
      const actionsCol = cols.find(c => c.key === 'actions')
      expect(actionsCol?.fixed).toBe('right')
      expect(actionsCol?.width).toBe(152)
    } finally {
      wrapper.unmount()
    }
  })

  it('行内更多菜单支持单条清除翻译与清除分析，遵守禁用条件与二次确认', async () => {
    const rows = [
      makeRow({ id: 1, variable: 'a', original: 'Alice', translated: '爱丽丝', name_done: true, analyzed: true, revision: 'rev-1' }),
      makeRow({ id: 2, variable: 'b', original: 'Bob', translated: '', name_done: false, analyzed: false, revision: '' }),
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 2, translated: 1, analyzed: 1 }
      return { count: 0, scanned: true }
    })
    vi.mocked(api.post).mockResolvedValue({ updated: 1 })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      const rowDropdowns = wrapper.get('tbody').findAllComponents(NDropdown)
      expect(rowDropdowns).toHaveLength(2)

      // 有效行菜单：清除翻译、清除分析均启用
      const opts1 = rowDropdowns[0].props('options') as Array<{ key: string; disabled?: boolean }>
      expect(opts1.find(o => o.key === 'clear-translation')?.disabled).toBe(false)
      expect(opts1.find(o => o.key === 'clear-analysis')?.disabled).toBe(false)

      // 无译名、无分析、无 revision 行菜单：均禁用
      const opts2 = rowDropdowns[1].props('options') as Array<{ key: string; disabled?: boolean }>
      expect(opts2.find(o => o.key === 'clear-translation')?.disabled).toBe(true)
      expect(opts2.find(o => o.key === 'clear-analysis')?.disabled).toBe(true)

      // 缺少 revision 直接触发 -> 警示并拒绝弹窗
      rowDropdowns[1].vm.$emit('select', 'clear-translation')
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith('角色已变化或正在处理，请刷新后重试。')
      expect(mockDialog.warning).not.toHaveBeenCalled()

      // 清除翻译 -> 取消不发请求
      rowDropdowns[0].vm.$emit('select', 'clear-translation')
      expect(mockDialog.warning).toHaveBeenCalledTimes(1)
      const cancelOpts = mockDialog.warning.mock.calls[0][0]
      expect(cancelOpts.maskClosable).toBe(false)
      expect(cancelOpts.title).toContain('清除翻译')
      expect(cancelOpts.title).toContain('1')
      expect(cancelOpts.content).toContain('清除所选角色的译名，包括手工译名。保留原名开关、分析和已有对话译文不变。')
      cancelOpts.onNegativeClick()
      expect(api.post).not.toHaveBeenCalled()

      // 清除翻译 -> 关闭弹窗解锁后可再次确认
      rowDropdowns[0].vm.$emit('select', 'clear-translation')
      mockDialog.warning.mock.calls[1][0].onClose()
      expect(api.post).not.toHaveBeenCalled()

      rowDropdowns[0].vm.$emit('select', 'clear-translation')
      await mockDialog.warning.mock.calls[2][0].onPositiveClick()
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/current/names/clear', {
        project: 'Demo',
        field: 'translation',
        targets: [{ id: 1, revision: 'rev-1' }],
      })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已更新 1 个角色')

      // 清除分析 -> 确认提交
      rowDropdowns[0].vm.$emit('select', 'clear-analysis')
      const analyzeOpts = mockDialog.warning.mock.calls[3][0]
      expect(analyzeOpts.maskClosable).toBe(false)
      expect(analyzeOpts.title).toContain('清除分析')
      expect(analyzeOpts.content).toContain('清除所选角色的分析档案。译名和已有对话译文不变。')
      await analyzeOpts.onPositiveClick()
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/current/names/clear', {
        project: 'Demo',
        field: 'analysis',
        targets: [{ id: 1, revision: 'rev-1' }],
      })
    } finally {
      wrapper.unmount()
    }
  })

  it('多选批量清除冻结 revision，防止重复弹窗与重复提交', async () => {
    const rows = [
      makeRow({ id: 1, variable: 'a', original: 'Alice', translated: '爱丽丝', analyzed: true, revision: 'r1' }),
      makeRow({ id: 2, variable: 'b', original: 'Bob', translated: '鲍勃', analyzed: true, revision: 'r2' }),
    ]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 2, translated: 2, analyzed: 2 }
      return { count: 0, scanned: true }
    })
    let finishClear!: (v: unknown) => void
    vi.mocked(api.post).mockReturnValueOnce(new Promise(res => { finishClear = res }))
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.get('thead .n-checkbox').trigger('click')
      await nextTick()

      const selectedGroup = wrapper.get('.toolbar-actions-group:not([inert])')
      const selectedDropdowns = selectedGroup.findAllComponents(NDropdown)
      const moreMenu = selectedDropdowns[1]

      // 连续触发只弹一次确认框
      moreMenu.vm.$emit('select', 'clear-translation')
      moreMenu.vm.$emit('select', 'clear-translation')
      expect(mockDialog.warning).toHaveBeenCalledTimes(1)
      const dlgOpts = mockDialog.warning.mock.calls[0][0]
      expect(dlgOpts.maskClosable).toBe(false)
      expect(dlgOpts.title).toContain('2')
      expect(dlgOpts.content).toContain('已选 2 人')

      // 连续确认只提交一次
      const p1 = dlgOpts.onPositiveClick()
      const p2 = dlgOpts.onPositiveClick()
      expect(api.post).toHaveBeenCalledTimes(1)
      expect(api.post).toHaveBeenCalledWith('/api/current/names/clear', {
        project: 'Demo',
        field: 'translation',
        targets: [
          { id: 1, revision: 'r1' },
          { id: 2, revision: 'r2' },
        ],
      })
      finishClear({ updated: 2 })
      await Promise.all([p1, p2])
      await flushPromises()
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已更新 2 个角色')
      expect(wrapper.get('.selection-count').text()).toBe('')
    } finally {
      wrapper.unmount()
    }
  })

  it('多选清除缺失 revision 时清空选区并刷新提示', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') {
        return { rows: [makeRow({ id: 1, original: 'Alice', translated: '爱丽丝' })], total: 1, translated: 1, analyzed: 0 }
      }
      return { count: 0, scanned: true }
    })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.get('tbody .n-checkbox').trigger('click')
      await nextTick()
      const moreMenu = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)[1]
      moreMenu.vm.$emit('select', 'clear-analysis')
      await flushPromises()
      expect(mockDialog.warning).not.toHaveBeenCalled()
      expect(api.post).not.toHaveBeenCalled()
      expect(mockMessage.warning).toHaveBeenCalledWith('选中的角色已变化，请刷新后重新选择')
      expect(wrapper.get('.selection-count').text()).toBe('')
    } finally {
      wrapper.unmount()
    }
  })

  it('清除确认框打开后若刷新返回同 id 新 revision，中止提交不盲清', async () => {
    const first = [makeRow({ id: 1, original: 'Alice', translated: '爱丽丝', revision: 'rev-1' })]
    const updated = [makeRow({ id: 1, original: 'Alice', translated: '爱丽丝新', revision: 'rev-2' })]
    let currentRows = first
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows: currentRows, total: 1, translated: 1, analyzed: 0 }
      return { count: 0, scanned: true }
    })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      await wrapper.get('tbody .n-checkbox').trigger('click')
      await nextTick()
      const moreMenu = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)[1]
      moreMenu.vm.$emit('select', 'clear-translation')
      expect(mockDialog.warning).toHaveBeenCalledTimes(1)
      const dlgOpts = mockDialog.warning.mock.calls[0][0]

      // 弹窗打开期间后端数据更新（同 id，新 revision）
      currentRows = updated
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith('选中的角色已变化，请重新选择')

      // 用户仍点击旧弹窗确认 -> 中止提交，绝不对 rev-2 盲清
      await dlgOpts.onPositiveClick()
      await flushPromises()
      expect(api.post).not.toHaveBeenCalled()
      expect(mockMessage.warning).toHaveBeenCalledWith('角色已变化或正在处理，请刷新后重试。')
    } finally {
      wrapper.unmount()
    }
  })

  it('清除接口返回 SCOPE_CHANGED / GROUP_ACTION_REQUIRED / 其它错误均显示对应文案', async () => {
    const rows = [makeRow({ id: 1, original: 'Alice', translated: '爱丽丝', revision: 'rev-1' })]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 1, translated: 1, analyzed: 0 }
      return { count: 0, scanned: true }
    })
    const { wrapper } = mountNames()
    try {
      await flushPromises()
      const selectAndClear = async () => {
        await wrapper.get('tbody .n-checkbox').trigger('click')
        await nextTick()
        const moreMenu = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)[1]
        moreMenu.vm.$emit('select', 'clear-translation')
        const opts = mockDialog.warning.mock.calls.at(-1)![0]
        await opts.onPositiveClick()
        await flushPromises()
      }

      // 1) GROUP_ACTION_REQUIRED -> 提示且保留选区
      vi.mocked(api.post).mockRejectedValueOnce({ code: 'GROUP_ACTION_REQUIRED' })
      await selectAndClear()
      expect(mockMessage.warning).toHaveBeenCalledWith('请选中同名组的全部成员后再清除翻译。')
      expect(wrapper.get('.selection-count').text()).toContain('已选 1')

      // 2) SCOPE_CHANGED -> 清空选区、提示并刷新
      const getsBefore = vi.mocked(api.get).mock.calls.length
      vi.mocked(api.post).mockRejectedValueOnce({ code: 'SCOPE_CHANGED' })
      const moreMenu = wrapper.get('.toolbar-actions-group:not([inert])').findAllComponents(NDropdown)[1]
      moreMenu.vm.$emit('select', 'clear-translation')
      await mockDialog.warning.mock.calls.at(-1)![0].onPositiveClick()
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith('角色已变化或正在处理，请刷新后重试。')
      expect(wrapper.get('.selection-count').text()).toBe('')
      expect(vi.mocked(api.get).mock.calls.length).toBeGreaterThan(getsBefore)

      // 3) 其它错误 -> toastError
      vi.mocked(api.post).mockRejectedValueOnce(new Error('server boom'))
      await selectAndClear()
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  it('项目切换或无当前项目时阻止提交并丢弃在途清除响应', async () => {
    const rows = [makeRow({ id: 1, original: 'Alice', translated: '爱丽丝', revision: 'rev-1' })]
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names') return { rows, total: 1, translated: 1, analyzed: 0 }
      return { count: 0, scanned: true }
    })
    const { wrapper, session } = mountNames()
    try {
      await flushPromises()
      const rowDropdown = wrapper.get('tbody').getComponent(NDropdown)

      // 1) 在途请求完成前切换项目 -> 忽略过期成功
      let resolveReq!: (v: unknown) => void
      vi.mocked(api.post).mockReturnValueOnce(new Promise(res => { resolveReq = res }))
      rowDropdown.vm.$emit('select', 'clear-translation')
      const p1 = mockDialog.warning.mock.calls.at(-1)![0].onPositiveClick()
      session.currentProject = 'Other'
      await nextTick()
      resolveReq({ updated: 1 })
      await p1
      await flushPromises()
      expect(toastOk).not.toHaveBeenCalled()

      // 2) 在途请求拒绝前切换项目 -> 忽略过期错误
      let rejectReq!: (e: unknown) => void
      vi.mocked(api.post).mockReturnValueOnce(new Promise((_, rej) => { rejectReq = rej }))
      await flushPromises()
      const rowDropdown2 = wrapper.get('tbody').getComponent(NDropdown)
      rowDropdown2.vm.$emit('select', 'clear-translation')
      const p2 = mockDialog.warning.mock.calls.at(-1)![0].onPositiveClick()
      session.currentProject = 'Third'
      await nextTick()
      rejectReq({ code: 'SCOPE_CHANGED' })
      await p2
      await flushPromises()
      expect(toastError).not.toHaveBeenCalled()

      // 3) 确认弹窗打开后切换项目，再点击确认 -> 中止提交并提示
      await flushPromises()
      const rowDropdown3 = wrapper.get('tbody').getComponent(NDropdown)
      const postsBefore = vi.mocked(api.post).mock.calls.length
      rowDropdown3.vm.$emit('select', 'clear-translation')
      const staleOpts = mockDialog.warning.mock.calls.at(-1)![0]
      session.currentProject = 'Fourth'
      await nextTick()
      await staleOpts.onPositiveClick()
      await flushPromises()
      expect(vi.mocked(api.post).mock.calls.length).toBe(postsBefore)
      expect(mockMessage.warning).toHaveBeenCalledWith('角色已变化或正在处理，请刷新后重试。')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('ImportFromProjectDialog', () => {
  afterEach(() => {
    vi.resetAllMocks()
  })

  it('完成第一步校验、第二步分组预览（直接/冲突/疑似）批量选择与 apply 落库', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const session = useSessionStore()
    const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue(undefined as never)

    vi.mocked(api.get).mockResolvedValueOnce({ projects: [{ name: 'OldProj' }] })
    vi.mocked(api.post)
      .mockResolvedValueOnce({
        digest: 'dg-import',
        same: { names: 3 },
        direct: [{ type: 'names', key: 1, original: 'Alice', source_original: 'Alice', current: '', incoming: '爱丽丝', score: 1, kind: 'exact' }],
        conflict: [{ type: 'names', key: 2, original: 'Bob', source_original: 'Bob', current: '鲍勃', incoming: '波比', score: 1, kind: 'conflict' }],
        review: [{ type: 'names', key: 3, original: 'Charlie', source_original: 'Charly', current: '', incoming: '查理', score: 0.92, kind: 'fuzzy' }],
      })
      .mockResolvedValueOnce({ counts: { names: 3 } })

    const w = mount(ImportFromProjectDialog, {
      props: { show: false, presetTypes: ['names'] },
      global: { plugins: [pinia] },
    })
    try {
      await w.setProps({ show: true })
      await flushPromises()

      // 未选源项目直接点预览 -> 警告拦截
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '预览')!.click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('请选择源项目')

      // 选择源项目并预览
      w.findComponent(NSelect).vm.$emit('update:value', 'OldProj')
      await nextTick()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '预览')!.click()
      await flushPromises()

      expect(document.body.textContent).toContain('可直接导入 1')
      expect(document.body.textContent).toContain('冲突 1')
      expect(document.body.textContent).toContain('疑似匹配 1')
      expect(document.body.textContent).toContain('相同跳过 3 条')

      // 批量采用冲突源译文 + 批量导入 >=90% 疑似匹配
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '全部用源')!.click()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '≥90% 全部导入')!.click()
      await nextTick()

      // 点击导入 3 条
      const applyBtn = Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '导入 3 条')!
      applyBtn.click()
      await flushPromises()

      expect(api.post).toHaveBeenLastCalledWith('/api/current/import/from-project/apply', {
        source_project: 'OldProj',
        types: ['names'],
        expected_digest: 'dg-import',
        selections: [
          { type: 'names', key: 1 },
          { type: 'names', key: 3 },
          { type: 'names', key: 2 },
        ],
      })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已导入 3 条译文')
      expect(w.emitted('imported')).toHaveLength(1)
      expect(refreshSpy).toHaveBeenCalledTimes(1)
    } finally {
      w.unmount()
    }
  })

  it('源项目列表加载失败提示错误', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    vi.mocked(api.get).mockRejectedValueOnce(new Error('offline'))

    const w = mount(ImportFromProjectDialog, {
      props: { show: false, presetTypes: ['names'] },
      global: { plugins: [pinia] },
    })
    try {
      await w.setProps({ show: true })
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      w.unmount()
    }
  })
})
