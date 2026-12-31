import { afterEach, beforeEach, expect, it, onTestFinished, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter, isNavigationFailure, NavigationFailureType } from 'vue-router'
import { NCheckbox, NInput, NModal, NSelect } from 'naive-ui'
import { applyPreferences } from '../src/i18n'
import QualityCheck from '../src/components/QualityCheck.vue'
import QualitySummary from '../src/components/QualitySummary.vue'
import { useSessionStore } from '../src/stores/session'
import { api, toastError } from '../src/api/client'

vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn() }, toastError: vi.fn(), toastOk: vi.fn(),
}))
vi.mock('naive-ui', async original => ({
  ...(await original<typeof import('naive-ui')>()),
  useMessage: () => ({ warning: vi.fn() }),
}))
const row = { id: 2, revision: 'test', translation: '原有译名', original: 'Hero', speaker: 'hero',
  ignored: false, issues: ['note'], reasons: [], error: false }
const data = { project: 'demo', model_revision: 'model-A', rows: [row] }
let cleanup: (() => void) | undefined

function open() {
  const wrapper = mount(QualityCheck, { props: { kind: 'name' }, attachTo: document.body })
  cleanup = () => wrapper.unmount()
  return wrapper
}
function button(label: string) {
  const el = [...document.querySelectorAll('button')].find(b => b.textContent?.trim() === label)
  expect(el, label).toBeTruthy()
  return el!
}
beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.currentProject = 'demo'
  session.hasTranslator = true
})
afterEach(() => { cleanup?.(); cleanup = undefined; document.body.innerHTML = '' })

function unloadBlocked() {
  return !window.dispatchEvent(new Event('beforeunload', { cancelable: true }))
}

it('protects drafts on route leave and window unload until explicitly discarded', async () => {
  if (!Element.prototype.scrollTo) {
    Element.prototype.scrollTo = vi.fn()
    onTestFinished(() => { Reflect.deleteProperty(Element.prototype, 'scrollTo') })
  }
  vi.mocked(api.get).mockResolvedValue(data)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/names', component: QualityCheck, props: { kind: 'name' } },
      { path: '/other', component: { template: '<p>Other</p>' } },
    ],
  })
  await router.push('/names')
  // 保留真实 Transition。额外的 transition-stub 会隔开焦点陷阱与弹窗根节点。
  const wrapper = mount({
    template: '<router-view v-slot="{ Component }"><keep-alive><component :is="Component" /></keep-alive></router-view>',
  }, { global: { plugins: [router], stubs: { transition: false } }, attachTo: document.body })
  cleanup = () => wrapper.unmount()
  button('译文检查').click()
  await flushPromises()
  expect(unloadBlocked()).toBe(false)
  const input = document.querySelector<HTMLTextAreaElement>('.quality-row textarea')!
  input.value = '离开前的草稿'
  input.dispatchEvent(new Event('input', { bubbles: true }))
  await flushPromises()
  expect(unloadBlocked()).toBe(true)
  const leaving = router.push('/other')
  await flushPromises()
  const action = (label: string) => Array.from(document.querySelectorAll<HTMLButtonElement>('.n-dialog button'))
    .find(b => b.textContent?.trim() === label)!
  expect(document.activeElement).toBe(action('继续编辑'))
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
  expect(isNavigationFailure(await leaving, NavigationFailureType.aborted)).toBe(true)
  expect(router.currentRoute.value.path).toBe('/names')
  expect(input.value).toBe('离开前的草稿')
  expect(unloadBlocked()).toBe(true)
  const retry = router.push('/other')
  await flushPromises()
  expect(action('放弃修改并继续').classList.contains('n-button--warning-type')).toBe(true)
  action('放弃修改并继续').click()
  await retry
  expect(router.currentRoute.value.path).toBe('/other')
  expect(unloadBlocked()).toBe(false)
  await vi.waitFor(() => expect(document.querySelector('.quality-modal')).toBeNull())
  await router.push('/names')
  await flushPromises()
  expect(wrapper.getComponent(NModal).props('show')).toBe(false)
  expect(api.post).not.toHaveBeenCalled()
})

it('names the actual editor and keeps hidden drafts while clearing cross-page choices on rule change', async () => {
  const rows = Array.from({ length: 14 }, (_, i) => ({ ...row, id: i + 1, revision: 'r' + i,
    issues: [i === 13 ? 'same' : 'note'] }))
  vi.mocked(api.get).mockResolvedValue({ ...data, rows })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  const editor = () => document.querySelector<HTMLTextAreaElement>('textarea[aria-label="修订译文 #1"]')
  expect(editor()).toBeTruthy()
  w.getComponent(NInput).vm.$emit('update:value', '跨页草稿')
  document.querySelectorAll<HTMLElement>('.n-pagination-item')[2].click()
  await flushPromises()
  expect(editor()).toBeNull()
  document.querySelector<HTMLElement>('.quality-row [role="checkbox"]')!.click()
  await flushPromises()
  expect(button('AI 重译 (1)')).toBeTruthy()
  w.getComponent(NSelect).vm.$emit('update:value', 'same')
  await flushPromises()
  expect(document.querySelectorAll('.quality-row')).toHaveLength(1)
  expect(document.body.textContent).not.toContain('AI 重译 (1)')
  expect(unloadBlocked()).toBe(true)
  w.getComponent(NSelect).vm.$emit('update:value', '')
  await flushPromises()
  expect(editor()?.value).toBe('跨页草稿')
  expect(api.post).not.toHaveBeenCalled()
  w.unmount()
  cleanup = undefined
  expect(unloadBlocked()).toBe(false)
})

it('localizes validation and revision errors and only locks a stale draft', async () => {
  vi.mocked(api.get).mockResolvedValue(data)
  vi.mocked(api.post).mockRejectedValueOnce({ status: 422, code: 'QUALITY_INVALID', message: '译文含有异常的人名标记' })
    .mockRejectedValueOnce({ status: 409, code: 'QUALITY_CONFLICT', message: '条目已变化，请刷新后重试' })
  await applyPreferences({ ui_locale: 'en' })
  try {
    const w = open()
    button('Translation check').click()
    await flushPromises()
    w.getComponent(NInput).vm.$emit('update:value', '@@RTN1@@')
    await flushPromises()
    button('Save').click()
    await flushPromises()
    expect(toastError).toHaveBeenLastCalledWith(expect.anything(), 'Validation failed')
    expect(w.getComponent(NInput).props('readonly')).toBeFalsy()
    expect(w.getComponent(NInput).props('value')).toBe('@@RTN1@@')
    w.getComponent(NInput).vm.$emit('update:value', 'Corrected')
    await flushPromises()
    button('Save').click()
    await flushPromises()
    expect(toastError).toHaveBeenLastCalledWith(expect.anything(), 'The selected entries have changed. Refresh and select again')
    expect(w.getComponent(NInput).props('readonly')).toBe(true)
    expect(w.getComponent(NInput).props('value')).toBe('Corrected')
    expect(w.emitted('changed')).toBeUndefined()
  } finally {
    await applyPreferences({ ui_locale: 'zh-Hans' })
  }
})

it('shows all counts and opens just the selected category', async () => {
  vi.mocked(api.get).mockResolvedValue(data)
  const w = mount(QualitySummary, { props: { summary: { total: 4, counts: { name: 1, ui: 2, dialogue: 1 } } } })
  cleanup = () => w.unmount()
  expect(w.text()).toContain('译文检查 · 4')
  await w.get('[data-quality="ui"]').trigger('click')
  await flushPromises()
  expect(api.get).toHaveBeenCalledWith('/api/current/quality/ui', expect.any(AbortSignal))
  expect(document.body.textContent).toContain('疑似译注')
  expect(api.post).not.toHaveBeenCalled()
})

it('filters, keeps failed edits, prevents duplicate writes and rechecks after saving', async () => {
  vi.mocked(api.get).mockResolvedValue({ ...data, rows: [row, { ...row, id: 3, original: 'Other',
    issues: ['markup'], reasons: ['缺少插值'], error: true }] })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  expect(document.body.textContent).toContain('缺少插值')
  w.getComponent(NSelect).vm.$emit('update:value', 'note')
  await flushPromises()
  expect(document.body.textContent).not.toContain('Other')
  w.getComponent(NInput).vm.$emit('update:value', ' 修订 ')
  await flushPromises()
  vi.mocked(api.post).mockRejectedValueOnce({ code: 'QUALITY_CONFLICT' }).mockResolvedValueOnce({ row: null })
  button('保存').click()
  await flushPromises()
  expect(toastError).toHaveBeenCalled()
  expect(w.getComponent(NInput).props('value')).toBe(' 修订 ')
  expect(button('保存').disabled).toBe(true)
  vi.mocked(api.get).mockResolvedValueOnce({ ...data, rows: [{ ...row, revision: 'fresh', translation: '他人保存' }] })
  button('刷新').click()
  await flushPromises()
  expect(document.body.textContent).toContain('他人保存')
  expect(w.getComponent(NInput).props('value')).toBe(' 修订 ')
  button('确认覆盖').click()
  button('确认覆盖').click()
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(2)
  expect(api.post).toHaveBeenLastCalledWith('/api/current/quality/name/2',
    { revision: 'fresh', project: 'demo', action: 'save', translation: ' 修订 ' })
  expect(w.emitted('changed')).toHaveLength(1)
  expect(document.body.textContent).not.toContain('Hero')
  expect(unloadBlocked()).toBe(false)
})

it('ignores and restores a warning without changing the translation', async () => {
  vi.mocked(api.get).mockResolvedValue(data)
  vi.mocked(api.post).mockResolvedValueOnce({ row: { ...row, ignored: true } }).mockResolvedValueOnce({ row })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  button('忽略').click()
  await flushPromises()
  w.getComponent(NCheckbox).vm.$emit('update:checked', true)
  await flushPromises()
  button('恢复').click()
  await flushPromises()
  expect(vi.mocked(api.post).mock.calls.map(call => call[1])).toEqual(['ignore', 'restore'].map(action =>
    ({ action, revision: 'test', project: 'demo', translation: '' })))
})

it('requires confirmation to request a draft, protects the draft on close', async () => {
  vi.mocked(api.get).mockResolvedValue(data)
  vi.mocked(api.post).mockResolvedValue({ draft: '新译名' })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar'))[1].vm.$emit('update:checked', true)
  await flushPromises()
  button('AI 重译 (1)').click()
  await flushPromises()
  expect(api.post).not.toHaveBeenCalled()
  expect(document.body.textContent).toContain('仅生成草稿')
  const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
  buttons[buttons.length - 1].click()
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(w.getComponent(NInput).props('value')).toBe('新译名')
  expect(w.emitted('changed')).toBeUndefined()
  w.getComponent(NModal).vm.$emit('update:show', false)
  await flushPromises()
  expect(document.body.textContent).toContain('放弃未保存')
})

it('distinguishes failure from empty results and discards late responses on project switch', async () => {
  let release!: (result: unknown) => void
  vi.mocked(api.get).mockRejectedValueOnce(new Error('offline'))
    .mockImplementationOnce(() => new Promise(r => { release = r }))
  const w = open()
  button('译文检查').click()
  await flushPromises()
  expect(document.body.textContent).toContain('检查失败')
  button('刷新').click()
  await flushPromises()
  useSessionStore().currentProject = 'another'
  release(data)
  await flushPromises()
  expect(w.getComponent(NModal).props('show')).toBe(false)
  expect(document.body.textContent).not.toContain('Hero')
})


it('invalidates confirmation after selection changes and deselects an uncertain request', async () => {
  vi.mocked(api.get).mockResolvedValue({ ...data, rows: [row, { ...row, id: 3, revision: 'next' }] })
  vi.mocked(api.post).mockRejectedValueOnce(new Error('network'))
  const w = open()
  button('译文检查').click()
  await flushPromises()
  const boxes = w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar'))
  boxes[1].vm.$emit('update:checked', true)
  await flushPromises()
  button('AI 重译 (1)').click()
  await flushPromises()
  expect(document.body.textContent).toContain('仅生成草稿')
  boxes[2].vm.$emit('update:checked', true)
  boxes[1].vm.$emit('update:checked', false)
  await flushPromises()
  expect(document.body.textContent).not.toContain('仅生成草稿')
  expect(api.post).not.toHaveBeenCalled()
  boxes[1].vm.$emit('update:checked', true)
  await flushPromises()
  button('AI 重译 (2)').click()
  await flushPromises()
  const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
  buttons[buttons.length - 1].click()
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(boxes[1].props('checked')).toBe(false)
  expect(boxes[2].props('checked')).toBe(true)
  expect(document.body.textContent).toContain('失败')
})

async function confirmDrafts(count: number) {
  button('AI 重译 (' + count + ')').click()
  await flushPromises()
  const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
  buttons[buttons.length - 1].click()
  await flushPromises()
}

it('pins the same model revision to both confirmed requests and never sends it on save', async () => {
  vi.mocked(api.get).mockResolvedValue({ ...data, rows: [row, { ...row, id: 3, revision: 'next' }] })
  vi.mocked(api.post).mockResolvedValueOnce({ draft: '第一稿' }).mockResolvedValueOnce({ draft: '第二稿' })
    .mockResolvedValueOnce({ row: null })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  for (const box of document.querySelectorAll<HTMLElement>('.quality-row [role="checkbox"]')) box.click()
  await flushPromises()
  await confirmDrafts(2)
  expect(vi.mocked(api.post).mock.calls).toEqual([['2', 'test'], ['3', 'next']].map(([id, revision]) =>
    ['/api/current/quality/name/' + id, { action: 'suggest', translation: '', project: 'demo', revision, model_revision: 'model-A' }]))
  expect(w.findAllComponents(NInput).map(i => i.props('value'))).toEqual(['第一稿', '第二稿'])
  button('保存').click()
  await flushPromises()
  expect(api.post).toHaveBeenLastCalledWith('/api/current/quality/name/2',
    { action: 'save', translation: '第一稿', project: 'demo', revision: 'test' })
})

it('stops on SCOPE_CHANGED, keeps completed drafts and requires a successful refresh and new confirmation', async () => {
  const rows = [row, { ...row, id: 3, revision: 'next' }, { ...row, id: 4, revision: 'last' }]
  vi.mocked(api.get).mockResolvedValueOnce({ ...data, rows }).mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce({ ...data, rows, model_revision: 'model-B' })
  vi.mocked(api.post).mockResolvedValueOnce({ draft: '已生成' })
    .mockRejectedValueOnce({ status: 409, code: 'SCOPE_CHANGED' }).mockResolvedValueOnce({ draft: '重新确认' })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  const boxes = () => Array.from(document.querySelectorAll<HTMLElement>('.quality-row [role="checkbox"]'))
  for (const box of boxes()) box.click()
  await flushPromises()
  await confirmDrafts(3)
  expect(api.get).toHaveBeenCalledTimes(1)
  expect(vi.mocked(api.post).mock.calls).toEqual([
    ['/api/current/quality/name/2', expect.objectContaining({ action: 'suggest', model_revision: 'model-A' })],
    ['/api/current/quality/name/3', expect.objectContaining({ action: 'suggest', model_revision: 'model-A' })],
  ])
  expect(document.body.textContent).toContain('审查范围或配置已变化，请重新预览')
  expect(document.body.textContent).not.toContain('AI 重译 (')
  expect(boxes().map(b => b.getAttribute('aria-checked'))).toEqual(['false', 'false', 'false'])
  expect(w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar')).slice(1).map(b => b.props('disabled'))).toEqual([true, true, true])
  button('刷新').click()
  await flushPromises()
  expect(document.body.textContent).toContain('刷新失败')
  expect(document.body.textContent).not.toContain('AI 重译 (')
  expect(w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar'))[3].props('disabled')).toBe(true)
  button('刷新').click()
  await flushPromises()
  expect(w.getComponent(NInput).props('value')).toBe('已生成')
  expect(boxes().every(b => b.getAttribute('aria-checked') === 'false')).toBe(true)
  boxes()[2].click()
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(2)
  await confirmDrafts(1)
  expect(api.post).toHaveBeenCalledTimes(3)
  expect(api.post).toHaveBeenLastCalledWith('/api/current/quality/name/4',
    { action: 'suggest', translation: '', project: 'demo', revision: 'last', model_revision: 'model-B' })
})

it('drops an open confirmation on refresh and blocks suggestions without a model revision', async () => {
  vi.mocked(api.get).mockResolvedValueOnce(data).mockResolvedValueOnce({ ...data, model_revision: '' })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  document.querySelector<HTMLElement>('.quality-row [role="checkbox"]')!.click()
  await flushPromises()
  button('AI 重译 (1)').click()
  await flushPromises()
  expect(document.body.textContent).toContain('仅生成草稿')
  button('刷新').click()
  await flushPromises()
  expect(document.body.textContent).not.toContain('仅生成草稿')
  expect(w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar'))[1].props('disabled')).toBe(true)
  expect(w.getComponent(NInput).props('readonly')).toBeFalsy()
  expect(api.post).not.toHaveBeenCalled()
})

it('stops before the next row and retains the draft already requested', async () => {
  let release!: (result: unknown) => void
  vi.mocked(api.get).mockResolvedValue({ ...data, rows: [row, { ...row, id: 3, revision: 'next' }] })
  vi.mocked(api.post).mockImplementationOnce(() => new Promise(r => { release = r }))
  const w = open()
  button('译文检查').click()
  await flushPromises()
  for (const box of w.findAllComponents(NCheckbox).filter(box => !box.element.closest('.selection-bar')).slice(1)) box.vm.$emit('update:checked', true)
  await flushPromises()
  button('AI 重译 (2)').click()
  await flushPromises()
  const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
  buttons[buttons.length - 1].click()
  await flushPromises()
  button('停止 1/2').click()
  await flushPromises()
  expect(document.body.textContent).toContain('正在等待当前批次')
  expect(unloadBlocked()).toBe(true)
  release({ draft: '草稿' })
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(w.getComponent(NInput).props('value')).toBe('草稿')
})


it('keeps an orphaned draft when a replacement row reuses its ID', async () => {
  vi.mocked(api.get).mockResolvedValueOnce(data).mockResolvedValueOnce({
    project: 'demo', rows: [{ ...row, original: 'Replacement', revision: 'new' }],
  })
  vi.mocked(api.post).mockResolvedValue({ row: null })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  w.getComponent(NInput).vm.$emit('update:value', '旧条目的草稿')
  await flushPromises()
  button('刷新').click()
  await flushPromises()
  const inputs = w.findAllComponents(NInput)
  expect(inputs).toHaveLength(2)
  inputs[1].vm.$emit('update:value', '新条目修订')
  await flushPromises()
  const save = [...document.querySelectorAll('button')].find(el => el.textContent?.trim() === '保存' && !el.disabled)
  save!.click()
  await flushPromises()
  expect(w.findAllComponents(NInput)).toHaveLength(1)
  expect(w.getComponent(NInput).props('value')).toBe('旧条目的草稿')
  expect(w.getComponent(NInput).props('readonly')).toBe(true)
})

it('keeps the page, rule, draft and visible rows while refreshing and on failure', async () => {
  const list = Array.from({ length: 14 }, (_, id) => ({ ...row, id, original: 'Item-' + id, revision: 'r' + id }))
  let reject!: (err: Error) => void
  vi.mocked(api.get).mockResolvedValueOnce({ ...data, rows: list })
    .mockImplementationOnce(() => new Promise((_, fail) => { reject = fail }))
    .mockResolvedValueOnce({ ...data, rows: list })
  const w = open()
  button('译文检查').click()
  await flushPromises()
  w.getComponent(NSelect).vm.$emit('update:value', 'note')
  await flushPromises()
  document.querySelectorAll<HTMLElement>('.n-pagination-item')[2].click()
  await flushPromises()
  expect(document.body.textContent).toContain('Item-13')
  w.getComponent(NInput).vm.$emit('update:value', '未保存')
  button('刷新').click()
  await flushPromises()
  expect(w.getComponent(NSelect).props('value')).toBe('note')
  expect(document.querySelector<HTMLElement>('.quality-list')!.style.display).not.toBe('none')
  expect(w.getComponent(NInput).props('disabled')).toBe(true)
  reject(new Error('offline'))
  await flushPromises()
  expect(document.body.textContent).toContain('刷新失败')
  button('刷新').click()
  await flushPromises()
  expect(w.getComponent(NInput).props('value')).toBe('未保存')
  expect(w.findAllComponents(NInput)).toHaveLength(2)
  expect(api.post).not.toHaveBeenCalled()
})

it('distinguishes untranslated, clean and filtered lists', async () => {
  vi.mocked(api.get).mockResolvedValueOnce({ ...data, checked: 0, rows: [] })
    .mockResolvedValueOnce({ ...data, checked: 2, rows: [] }).mockResolvedValueOnce(data)
  const w = open()
  button('译文检查').click()
  await flushPromises()
  expect(document.body.textContent).toContain('暂无已译条目')
  button('刷新').click()
  await flushPromises()
  expect(document.body.textContent).toContain('未发现异常')
  button('刷新').click()
  await flushPromises()
  w.getComponent(NCheckbox).vm.$emit('update:checked', true)
  await flushPromises()
  expect(document.body.textContent).toContain('当前筛选没有匹配的文本')
  button('清除筛选').click()
  await flushPromises()
  expect(document.body.textContent).toContain('Hero')
})

it('localizes syntax details, blocks unsafe ignores and isolates drafts by source scope', async () => {
  const bad = { ...row, issues: ['format'], reasons: ['格式占位符缺失'], markers: [['%d'], []], error: true }
  vi.mocked(api.get).mockResolvedValueOnce({ ...data, rows: [{ ...bad, origin: 'a' }] })
    .mockResolvedValueOnce({ ...data, rows: [{ ...bad, revision: 'new', origin: 'b' }] })
  await applyPreferences({ ui_locale: 'en' })
  try {
    const w = open()
    button('Translation check').click()
    await flushPromises()
    const details = document.querySelector('.quality-row')!.textContent
    expect(details).toContain('%d')
    expect(details).not.toContain('格式占位符缺失')
    expect(details).toContain('Error')
    expect(details).not.toContain('Ignore')
    w.getComponent(NInput).vm.$emit('update:value', 'other language')
    await flushPromises()
    button('Refresh').click()
    await flushPromises()
    const inputs = w.findAllComponents(NInput)
    expect(inputs[0].props('readonly')).toBe(true)
    expect(inputs[1].props('value')).toBe(row.translation)
  } finally {
    await applyPreferences({ ui_locale: 'zh-Hans' })
  }
})

it('表头只选本页，跨页全选跳过同名组和人工草稿，清除不丢编辑', async () => {
  const rows = Array.from({ length: 15 }, (_, id) => ({ ...row, id, revision: String(id), grouped: id === 0 }))
  vi.mocked(api.get).mockResolvedValue({ ...data, rows })
  open()
  document.querySelector<HTMLButtonElement>('[data-quality]')!.click()
  await flushPromises()
  document.querySelector<HTMLElement>('.selection-bar [role=checkbox]')!.click()
  await flushPromises()
  expect(button('AI 重译 (11)')).toBeTruthy()
  const input = document.querySelectorAll<HTMLTextAreaElement>('.quality-row textarea')[1]
  input.value = '手工'
  input.dispatchEvent(new Event('input'))
  await flushPromises()
  button('全选筛选结果').click()
  await flushPromises()
  expect(button('AI 重译 (13)')).toBeTruthy()
  button('清空选择').click()
  await flushPromises()
  expect(document.body.textContent).not.toContain('AI 重译 (')
  expect(input.value).toBe('手工')
  expect(api.post).not.toHaveBeenCalled()
})
