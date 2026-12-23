import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import GlossaryPage from '../src/pages/GlossaryPage.vue'
import { api, toastError } from '../src/api/client'

vi.mock('vue-router', () => ({ useRoute: () => ({ query: {}, fullPath: '/glossary' }) }))
vi.mock('../src/components/PageHeader.vue', () => ({ default: { template: '<header />' } }))
vi.mock('../src/components/ExportTextsDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('../src/components/ImportTextsDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), patch: vi.fn() }, toastError: vi.fn(), toastOk: vi.fn(),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(), useMessage: () => ({}),
}))

function result(en_term: string) {
  return { total: 1, rows: [{ en_term, cn_term: '港口', source: 'manual', term_type: 'ui', created_at: '' }] }
}
beforeEach(() => { setActivePinia(createPinia()) })
afterEach(() => vi.resetAllMocks())

it.each(['成功', '失败'])('搜索后忽略首屏迟到的%s响应', async mode => {
  let finish!: () => void
  const first = new Promise((resolve, reject) => {
    finish = () => mode === '成功' ? resolve(result('Older')) : reject(new Error('late'))
  })
  vi.mocked(api.get).mockReturnValueOnce(first).mockResolvedValueOnce(result('Harbor'))
  const wrapper = mount(() => h(NConfigProvider, null, () => h(GlossaryPage)))
  try {
    const input = wrapper.get('.page-shell__head .page-toolbar + .page-filters .list-search input')
    await input.setValue('Harbor')
    await input.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(vi.mocked(api.get).mock.calls[1][0]).toContain('search=Harbor')
    expect(wrapper.text()).toContain('Harbor')
    finish()
    await flushPromises()
    expect(wrapper.text()).toContain('Harbor')
    expect(wrapper.text()).not.toContain('Older')
    expect(toastError).not.toHaveBeenCalled()
  } finally {
    wrapper.unmount()
  }
})

it('术语编辑保留类型，中文输入法确认不提前提交', async () => {
  vi.mocked(api.get).mockResolvedValueOnce(result('Port #1')).mockResolvedValueOnce({ total: 1, rows: [{ ...result('Port #1').rows[0], cn_term: '码头' }] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(GlossaryPage)))
  try {
    await flushPromises()
    await wrapper.findAll('span').find(el => el.text() === '港口' && el.attributes('style')?.includes('cursor'))!.trigger('click')
    const editor = wrapper.get('tbody input')
    await editor.setValue('码头')
    await editor.trigger('keydown', { key: 'Enter', isComposing: true })
    expect(api.patch).not.toHaveBeenCalled()
    await editor.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(api.patch).toHaveBeenCalledOnce()
    expect(api.patch).toHaveBeenCalledWith('/api/current/glossary/Port%20%231', { cn_term: '码头', term_type: 'ui' })
    expect(wrapper.text()).toContain('码头')
  } finally {
    wrapper.unmount()
  }
})

it('空表展示具体的术语提示', async () => {
  vi.mocked(api.get).mockResolvedValueOnce({ total: 0, rows: [] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(GlossaryPage)))
  try {
    await flushPromises()
    expect(wrapper.text()).toContain('暂无术语')
  } finally {
    wrapper.unmount()
  }
})
