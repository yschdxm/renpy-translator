import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider, NDataTable, zhCN } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h, nextTick, reactive } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import GlossaryPage from '../src/pages/GlossaryPage.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'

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
    vi.resetAllMocks()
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
      expect(text).toContain('UI')
      expect(text).toContain('游戏')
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

      pager.vm.$emit('update:page-size', 100)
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

  it('新增术语校验必填项、处理提交成功与失败', async () => {
    vi.mocked(api.get).mockResolvedValue({ total: 0, rows: [] })
    vi.mocked(api.post)
      .mockRejectedValueOnce(new Error('duplicate'))
      .mockResolvedValueOnce({ ok: true })

    const wrapper = mountGlossary()
    try {
      await flushPromises()
      await wrapper.findAll('button').find(b => b.text().includes('新增术语'))!.trigger('click')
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

      // 首次失败保留弹窗
      saveBtn().click()
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(document.body.textContent).toContain('新增术语')

      // 重试成功关闭弹窗并刷新
      saveBtn().click()
      await flushPromises()
      expect(api.post).toHaveBeenLastCalledWith('/api/current/glossary', {
        en_term: 'Tavern',
        cn_term: '酒馆',
        term_type: 'other',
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
})
