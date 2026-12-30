import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider, NDataTable, NDropdown, NModal, NSelect, zhCN } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h, nextTick, reactive } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import GlossaryPage from '../src/pages/GlossaryPage.vue'
import { api, toastError, toastOk } from '../src/api/client'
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
const mockRoute = reactive<{ path: string; fullPath: string; query: Record<string, string> }>({
  path: '/glossary',
  fullPath: '/glossary',
  query: {},
})

vi.mock('vue-router', () => ({
  useRoute: () => mockRoute,
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}<slot name="actions" /></header>' },
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), del: vi.fn(), postForm: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('naive-ui', async (importOriginal) => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => mockMessage,
}))

function mountGlossary() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = 'Demo'
  return mount(() => h(NConfigProvider, { locale: zhCN }, () => h(GlossaryPage)), {
    global: { plugins: [pinia] },
  })
}

describe('GlossaryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockRoute.path = '/glossary'
    mockRoute.fullPath = '/glossary'
    mockRoute.query = {}
  })

  afterEach(() => {
    flushDrafts()
    workspace.projectId = ''
    sessionStorage.clear()
    vi.resetAllMocks()
  })

  it('移交保留术语行内输入、未提交搜索、已应用筛选、排序和页码，保存失败可重试', async () => {
    workspace.projectId = 'alpha'
    const row = { id: 'term-v1', en_term: 'port', cn_term: '港口', source: 'ai', term_type: 'ui' }
    vi.mocked(api.get).mockResolvedValue({ project: 'Demo', rows: [row], total: 240 })
    let wrapper = mountGlossary()
    try {
      await flushPromises()
      wrapper.getComponent(NSelect).vm.$emit('update:value', 'ai')
      await wrapper.get('.list-search input').setValue('port')
      await wrapper.get('.list-search input').trigger('keydown', { key: 'Enter' })
      wrapper.getComponent(NDataTable).vm.$emit('update:sorter', { columnKey: 'cn_term', order: 'descend' })
      wrapper.getComponent(Pager).vm.$emit('update:pageSize', 100)
      wrapper.getComponent(Pager).vm.$emit('update:page', 2)
      await flushPromises()
      await wrapper.get('.list-search input').setValue('new search')
      await wrapper.findAll('tbody span').find(s => s.text() === '港口' && s.attributes('style')?.includes('cursor'))!.trigger('click')
      await wrapper.get('tbody input').setValue('码头')
      flushDrafts()
      expect(hasDirtyDrafts()).toBe(true)
      wrapper.unmount()
      wrapper = mountGlossary()
      await flushPromises()
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('page=1&size=100&search=port&source=ai&sort_by=cn_term&sort_order=desc')
      expect(wrapper.get<HTMLInputElement>('.list-search input').element.value).toBe('new search')
      expect(wrapper.get<HTMLInputElement>('tbody input').element.value).toBe('码头')
      expect(api.patch).not.toHaveBeenCalled()
      vi.mocked(api.patch).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({})
      await wrapper.get('tbody input').trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(wrapper.get<HTMLInputElement>('tbody input').element.value).toBe('码头')
      await wrapper.get('tbody input').trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(api.patch).toHaveBeenLastCalledWith('/api/current/glossary/port',
        { cn_term: '码头', term_type: 'ui', expected_id: 'term-v1' })
      expect(hasDirtyDrafts()).toBe(false)
    } finally { wrapper.unmount() }
  })

  it('新增术语弹窗在移交后恢复，取消明确清除，不提交到其他项目', async () => {
    workspace.projectId = 'alpha'
    vi.mocked(api.get).mockResolvedValue({ rows: [], total: 0 })
    let wrapper = mountGlossary()
    try {
      await flushPromises()
      await wrapper.findAll('button').find(b => b.text() === '添加')!.trigger('click')
      await flushPromises()
      const input = document.querySelector<HTMLInputElement>('.n-modal input')!
      input.value = 'Apple'
      input.dispatchEvent(new Event('input', { bubbles: true }))
      flushDrafts()
      wrapper.unmount()
      workspace.projectId = 'beta'
      wrapper = mountGlossary()
      await flushPromises()
      expect(hasDirtyDrafts()).toBe(false)
      expect(document.querySelector('.n-modal')).toBeNull()
      wrapper.unmount()
      workspace.projectId = 'alpha'
      wrapper = mountGlossary()
      await flushPromises()
      expect(document.querySelector<HTMLInputElement>('.n-modal input')?.value).toBe('Apple')
      expect(hasDirtyDrafts()).toBe(true)
      Array.from(document.querySelectorAll<HTMLButtonElement>('.n-modal button')).find(b => b.textContent?.trim() === '取消')!.click()
      await flushPromises()
      expect(hasDirtyDrafts()).toBe(false)
      expect(api.post).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })

  it('覆盖分页、每页条数、服务端排序、来源筛选标签与候选模式路由联动', async () => {
    const rows = [
      { en_term: 'Guild', cn_term: '公会', source: 'ai', term_type: 'other', created_at: '2026-12-22T08:30:00Z' },
      { en_term: 'Harbor', cn_term: '', source: 'discovery', term_type: 'ui', created_at: '' },
      { en_term: 'Inn', cn_term: '旅馆', source: 'discovery', term_type: 'other', created_at: '' },
      { en_term: 'Key', cn_term: '钥匙', source: 'custom', term_type: 'other', created_at: '' },
    ]
    vi.mocked(api.get).mockResolvedValue({ total: 120, rows })

    const wrapper = mountGlossary()
    try {
      await flushPromises()
      const text = wrapper.text()
      expect(text).toContain('AI')
      expect(text).toContain('术语候选')
      expect(text).toContain('人名审查')
      expect(text).toContain('custom')
      expect(wrapper.get('header').text()).toContain('术语表')
      expect(wrapper.get('header').text()).not.toContain('UI 字符串')
      const headers = wrapper.findAll('thead th').map(cell => cell.text())
      expect(headers).toEqual(expect.arrayContaining(['提取来源', '录入方式']))
      expect(headers).not.toContain('类型')
      const body = wrapper.findAll('tbody tr').map(row => row.text())
      expect(body[0]).toContain('对话')
      expect(body[1]).toContain('UI 字符串')
      expect(body[2]).toContain('未指定')
      expect(text).not.toContain('UI 字符串参考')
      expect(text).toContain('2026-12-22 08:30')

      // 服务端排序：desc -> clear -> asc
      const table = wrapper.findComponent(NDataTable)
      table.vm.$emit('update:sorter', { columnKey: 'cn_term', order: 'descend' })
      await flushPromises()
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('sort_by=cn_term')
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('sort_order=desc')

      table.vm.$emit('update:sorter', null)
      await flushPromises()
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('sort_by=en_term')
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('sort_order=asc')

      // 切换分页与每页条数
      const pager = wrapper.findComponent({ name: 'Pager' })
      pager.vm.$emit('update:page', 2)
      await flushPromises()
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('page=1')

      pager.vm.$emit('update:pageSize', 100)
      await flushPromises()
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('size=100')
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('page=0')

      // 路由进入候选模式
      mockRoute.query = { source: 'candidate' }
      mockRoute.fullPath = '/glossary?source=candidate'
      await flushPromises()
      expect(wrapper.text()).toContain('这里列出从“疑似新名”转入')
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('source=candidate')
    } finally {
      wrapper.unmount()
    }
  })

  it('添加校验必填项、处理提交成功与失败', async () => {
    vi.mocked(api.get).mockResolvedValue({ total: 0, rows: [] })
    vi.mocked(api.post)
      .mockRejectedValueOnce(new Error('duplicate'))
      .mockResolvedValueOnce({ ok: true })

    const wrapper = mountGlossary()
    try {
      await flushPromises()
      await wrapper.findAll('button').find(b => b.text().includes('添加'))!.trigger('click')
      await nextTick()

      const saveBtn = () => Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '保存')!

      saveBtn().click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('请填写原文')
      expect(api.post).not.toHaveBeenCalled()

      const origInput = document.body.querySelector('input[placeholder*="原文（必填）"]') as HTMLInputElement
      origInput.value = ' Tavern '
      origInput.dispatchEvent(new Event('input'))
      const cnInput = document.body.querySelector('input[placeholder="译文"]') as HTMLInputElement
      cnInput.value = ' 酒馆 '
      cnInput.dispatchEvent(new Event('input'))
      await nextTick()

      const type = wrapper.findAllComponents(NSelect).find(s =>
        s.props('options')?.some(option => option.value === 'ui'))!
      expect(document.body.textContent).toContain('提取来源')
      expect(type.props('options')).toEqual(expect.arrayContaining([
        { label: 'UI 字符串', value: 'ui' }, { label: '对话', value: 'dialogue' },
        { label: '未指定', value: 'other' },
      ]))
      type.vm.$emit('update:value', 'ui')
      await nextTick()

      // 首次失败保留弹窗
      saveBtn().click()
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(document.body.textContent).toContain('添加')

      // 重试成功关闭弹窗并刷新
      saveBtn().click()
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/current/glossary', {
        en_term: 'Tavern',
        cn_term: '酒馆',
        term_type: 'ui',
      })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已添加术语「Tavern」')
    } finally {
      wrapper.unmount()
    }
  })

  it('删除非首页最后一条后自动回退一页，候选行内编辑保存后重新加载', async () => {
    mockRoute.query = { source: 'candidate' }
    mockRoute.fullPath = '/glossary?source=candidate'
    const row = { en_term: 'Aegis', cn_term: '', source: 'discovery', term_type: 'other', created_at: '' }
    vi.mocked(api.get)
      .mockResolvedValueOnce({ total: 51, rows: [row] })
      .mockResolvedValueOnce({ total: 51, rows: [row] })
      .mockResolvedValueOnce({ total: 50, rows: [row] })
      .mockResolvedValueOnce({ total: 49, rows: [] })
    vi.mocked(api.patch).mockResolvedValueOnce({ ok: true })
    vi.mocked(api.del).mockResolvedValueOnce({ ok: true })

    const wrapper = mountGlossary()
    try {
      await flushPromises()
      // 翻到第 2 页
      wrapper.findComponent({ name: 'Pager' }).vm.$emit('update:page', 2)
      await flushPromises()

      // 候选模式行内编辑补译文 -> patch + 页码回退 + 重查
      await wrapper.findAll('span').find(el => el.attributes('style')?.includes('cursor'))!.trigger('click')
      await nextTick()
      const editor = wrapper.get('tbody input')
      await editor.setValue('神盾')
      await editor.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(api.patch).toHaveBeenCalledWith('/api/current/glossary/Aegis', { cn_term: '神盾', term_type: 'other' })
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('page=0')

      // 删除术语
      await wrapper.findAll('button').find(b => b.text() === '删除')!.trigger('click')
      await flushPromises()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认')!.click()
      await flushPromises()
      expect(api.del).toHaveBeenCalledWith('/api/current/glossary/Aegis')
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已删除术语「Aegis」')
    } finally {
      wrapper.unmount()
    }
  })

  it('行内编辑失败提示错误', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      total: 1,
      rows: [{ en_term: 'Rune', cn_term: '符文', source: 'manual', term_type: 'other', created_at: '' }],
    })
    vi.mocked(api.patch).mockRejectedValueOnce(new Error('save err'))

    const wrapper = mountGlossary()
    try {
      await flushPromises()
      await wrapper.findAll('span').find(el => el.text() === '符文' && el.attributes('style')?.includes('cursor'))!.trigger('click')
      const editor = wrapper.get('tbody input')
      await editor.setValue('神纹')
      await editor.trigger('blur')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  const term = (id: string) => ({ id, en_term: id, cn_term: '译文', term_type: 'ui', source: 'manual', created_at: '' })
  const page = (...ids: string[]) => ({ rows: ids.map(term), project: 'Demo', total: 51 })
  it.each(['clear', 'delete'])('%s 限定跨页选区，确认前可取消，防重发，末页删除后回退', async action => {
    vi.mocked(api.get).mockResolvedValueOnce(page('A', 'B')).mockResolvedValueOnce(page('C'))
      .mockResolvedValueOnce({ rows: [], total: 49 }).mockResolvedValueOnce({ rows: [term('B')], total: 49 })
    let finish!: () => void
    vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { finish = () => resolve({ affected: 2 }) }))
    const w = mountGlossary()
    try {
      await flushPromises()
      const label = action === 'clear' ? '清空所选译文' : '删除所选条目'
      const open = () => w.findAll('.page-toolbar button').find(b => b.text() === label)!.trigger('click')
      await w.get('tbody .n-checkbox').trigger('click')
      w.getComponent({ name: 'Pager' }).vm.$emit('update:page', 2)
      await flushPromises()
      await w.get('thead .n-checkbox').trigger('click')
      expect(w.get('.selection-count').text()).toContain('已选 2 条（跨页）')
      expect(w.text()).not.toContain('翻译选中')
      await open()
      const modal = () => w.findAllComponents(NModal).find(m => m.props('preset') === 'dialog')!
      expect(modal().props('maskClosable')).toBe(false)
      expect(document.body.textContent).toContain(action === 'clear' ? '保留原文、提取来源和录入方式' : '永久删除所选条目')
      modal().vm.$emit('update:show', false)
      await nextTick()
      expect(api.post).not.toHaveBeenCalled()
      await open()
      modal().vm.$emit('positive-click')
      modal().vm.$emit('positive-click')
      expect(api.post).toHaveBeenCalledTimes(1)
      expect(api.post).toHaveBeenCalledWith('/api/current/glossary/batch', { project: 'Demo', action, ids: ['A', 'C'] })
      finish()
      await flushPromises()
      expect(w.get('.selection-count').text()).toBe('')
      expect(vi.mocked(api.get).mock.calls.at(-1)?.[0]).toContain('page=0')
      expect(w.get('tbody').text()).toContain('B')
    } finally { w.unmount() }
  })

  it('筛选全选复用已提交的搜索，手选和换项目阻止过期响应，失效选区拒绝重试', async () => {
    vi.mocked(api.get).mockResolvedValue(page('A', 'B'))
    const w = mountGlossary()
    try {
      await flushPromises()
      const search = w.get('.list-search input')
      await search.setValue('A/B')
      await search.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      w.get('.page-filters').getComponent(NSelect).vm.$emit('update:value', 'manual')
      await flushPromises()
      const all = () => w.get('thead').getComponent(NDropdown).vm.$emit('select', 'filtered')
      let finish!: () => void
      vi.mocked(api.get).mockReturnValueOnce(new Promise(resolve => { finish = () => resolve({ project: 'Demo', ids: ['B'] }) }))
      all()
      expect(api.get).toHaveBeenLastCalledWith('/api/current/glossary/selection?search=A%2FB&source=manual')
      await w.get('tbody .n-checkbox').trigger('click')
      finish()
      await flushPromises()
      expect(w.get('tbody .n-checkbox').classes()).toContain('n-checkbox--checked')
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await nextTick()
      expect(w.get('.selection-count').text()).toBe('')
      vi.mocked(api.get).mockResolvedValueOnce({ project: 'Demo', ids: ['A', 'B', 'C'] })
      all()
      await flushPromises()
      expect(w.get('.selection-count').text()).toContain('已选 3 条')
      vi.mocked(api.post).mockRejectedValueOnce({ code: 'SCOPE_CHANGED' })
      await w.findAll('button').find(b => b.text() === '删除所选条目')!.trigger('click')
      w.findAllComponents(NModal).find(m => m.props('preset') === 'dialog')!.vm.$emit('positive-click')
      await flushPromises()
      expect(w.get('.selection-count').text()).toBe('')
      expect(mockMessage.error).toHaveBeenCalledWith('选中条目已变化，请刷新后重新选择')
      await w.get('tbody .n-checkbox').trigger('click')
      useSessionStore().currentProject = 'Other'
      await flushPromises()
      expect(w.get('.selection-count').text()).toBe('')
      expect(w.find('tbody .n-checkbox').exists()).toBe(false)
    } finally { w.unmount() }
  })

  it('切换项目后旧写入和旧加载不能锁住新项目或改变新选区', async () => {
    let finish!: () => void
    vi.mocked(api.get).mockResolvedValueOnce(page('A'))
      .mockResolvedValueOnce({ ...page('B'), project: 'New' })
    vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { finish = () => resolve({ affected: 1 }) }))
    const w = mountGlossary()
    try {
      await flushPromises()
      await w.get('tbody .n-checkbox').trigger('click')
      await w.findAll('button').find(b => b.text() === '清空所选译文')!.trigger('click')
      w.findAllComponents(NModal).find(m => m.props('preset') === 'dialog')!.vm.$emit('positive-click')
      useSessionStore().currentProject = 'New'
      await flushPromises()
      await w.get('tbody .n-checkbox').trigger('click')
      expect(w.get('.selection-count').text()).toContain('已选 1 条')
      finish()
      await flushPromises()
      expect(w.get('.selection-count').text()).toContain('已选 1 条')
      expect(toastOk).not.toHaveBeenCalled()
      let resolve!: (v: unknown) => void
      vi.mocked(api.get).mockReturnValueOnce(new Promise(r => { resolve = r }))
      w.getComponent({ name: 'Pager' }).vm.$emit('update:page', 2)
      await nextTick()
      useSessionStore().currentProject = ''
      resolve({ ...page('C'), project: 'New' })
      await flushPromises()
      expect(w.getComponent(NDataTable).props('loading')).toBe(false)
      expect(w.find('tbody .n-checkbox').exists()).toBe(false)
    } finally { w.unmount() }
  })
})
