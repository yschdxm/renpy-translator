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
const env = vi.hoisted(() => ({projectId:''}))
vi.mock('../src/workspace', async original => ({
  ...await original<typeof import('../src/workspace')>(), get projectId(){ return env.projectId },
}))

it.each([true,false])('明确点击下一行才提交，成功后才进入下一行，保存成功 %s', async success => {
  env.projectId = 'glossary-project'
  const first = {...result('A').rows[0],id:'a'}
  const second = {...result('B').rows[0],id:'b',cn_term:'下一条'}
  vi.mocked(api.get).mockResolvedValueOnce({total:2,rows:[first,second]})
    .mockResolvedValueOnce({total:2,rows:[{...first,cn_term:'新译名'},{...second,cn_term:'刷新后'}]})
  let finish!: () => void
  vi.mocked(api.patch).mockImplementationOnce(() => new Promise((resolve,reject) => {
    finish = () => success ? resolve({}) : reject(Error('conflict'))
  }))
  const wrapper = mount(() => h(NConfigProvider, null, () => h(GlossaryPage)))
  try {
    await flushPromises()
    const cell = (value:string) => wrapper.findAll('span').find(el => el.text() === value && el.attributes('style')?.includes('cursor'))!
    await cell('港口').trigger('click')
    const input = wrapper.get('tbody input')
    await input.setValue('新译名')
    await input.trigger('blur')
    expect(api.patch).not.toHaveBeenCalled()
    await cell('下一条').trigger('click')
    await cell('下一条').trigger('click')
    expect(api.patch).toHaveBeenCalledExactlyOnceWith('/api/current/glossary/A', {cn_term:'新译名',term_type:'ui',expected_id:'a'})
    finish()
    await flushPromises()
    expect((wrapper.get('tbody input').element as HTMLInputElement).value).toBe(success ? '刷新后' : '新译名')
    if (!success) expect(toastError).toHaveBeenCalledOnce()
  } finally {
    wrapper.unmount()
    const {writeDraft} = await import('../src/lib/workspaceDraft')
    writeDraft('glossary.edit',null,false)
    env.projectId = ''
  }
})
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
    expect(wrapper.text()).toContain('暂无数据')
  } finally {
    wrapper.unmount()
  }
})
