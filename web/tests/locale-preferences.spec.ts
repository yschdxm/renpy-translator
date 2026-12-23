import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { NButton, NRadioGroup, NSelect } from 'naive-ui'
import { api, toastError } from '../src/api/client'
import { applyPreferences, defaultTarget, tr, uiLocale } from '../src/i18n'
import PreferencesForm from '../src/components/PreferencesForm.vue'
import type { Setup } from '../src/composables/preferences'
import ProjectsPage from '../src/pages/ProjectsPage.vue'
import { useJobsStore } from '../src/stores/jobs'
import { useUploadsStore } from '../src/stores/uploads'

const route = { path: '/projects', query: {} as Record<string, string> }
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace: vi.fn() }) }))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn() }, toastError: vi.fn(), isUploadCancelled: vi.fn(),
}))
vi.mock('../src/api/native', () => ({ isGui: () => false, nativeReady: async () => false }))
vi.mock('../src/pages/SettingsPage.vue', () => ({
  __esModule: true, __isTeleport: false, __isKeepAlive: false, name: 'SettingsPage',
  default: { template: '<div />' },
}))
vi.mock('../src/components/PageHeader.vue', () => ({ default: { template: '<header />' } }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async original => ({
  ...(await original<typeof import('naive-ui')>()),
  useMessage: () => ({ success: vi.fn(), warning: vi.fn() }),
}))

const flags = {
  term_extract: true, glossary: true, names: true, style_guide: true, context: true, character_profile: 'full',
}
const setup: Setup = {
  home: 'demo', existing: false, completed: false, default_dir: 'backup',
  system_locale: 'ja', resolved_locale: 'ja',
  presets: { deep: flags, light: flags, bulk: flags },
  values: {
    ui_locale: 'system', default_target: 'ui', flags, preset: 'deep', keep_names: false,
    backup: false, directory: '', history: 2, auto_check: false, style: '',
  },
}
const targets = [
  { locale: 'de', name: '德语', native: 'Deutsch', layer: 'german' },
  { locale: 'ja', name: '日语', native: '日本語', layer: 'japanese' },
  { locale: 'zh-Hans', name: '简体中文', native: '简体中文', layer: 'chinese' },
]

beforeEach(async () => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  await applyPreferences({ ui_locale: 'ja', default_target: 'ui' }, 'ja')
  route.query = {}
  vi.mocked(api.get).mockImplementation(async url => {
    if (url === '/api/projects/translation-targets') return { targets }
    if (url === '/api/preferences') return setup
    if (url === '/api/backups') return { items: [{ id: 'bk', name: 'Example' }] }
    if (url === '/api/projects') return [{ name: 'old', target: targets[2], progress_percent: 0 }]
    return []
  })
})
afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

function form(initial = false) {
  const wrapper = mount(PreferencesForm, { props: { setup, initial } })
  const click = async (label: string) => {
    const action = wrapper.findAllComponents(NButton).find(b =>
      b.text() === tr(label) && (label !== '下一步' || b.props('type') === 'primary'))
    await action!.trigger('click')
    await flushPromises()
  }
  const select = (label: string) =>
    wrapper.findAll('label').find(l => l.text().startsWith(tr(label)))!.getComponent(NSelect)
  return { wrapper, click, select }
}

it('语言目录加载失败可重试，保存失败保留两项草稿，重试后才通知外层', async () => {
  vi.mocked(api.get).mockRejectedValueOnce(new Error('offline'))
  const { wrapper, click, select } = form()
  await flushPromises()
  expect(wrapper.text()).toContain(tr('无法加载语言列表，已保留原设置。'))
  await click('重试')
  const ui = select('软件语言')
  const target = select('默认翻译目标')
  expect(ui.props('options')!.map(o => o.value)).toEqual(['system', 'de', 'ja', 'zh-Hans'])
  expect(target.props('options')!.map(o => o.value)).toEqual(['ui', 'de', 'ja', 'zh-Hans'])
  ui.vm.$emit('update:value', 'de')
  target.vm.$emit('update:value', 'ja')
  vi.mocked(api.put).mockRejectedValueOnce(new Error('save failed')).mockResolvedValueOnce({})
  await vi.waitFor(() => expect(toastError).toHaveBeenCalled())
  expect(wrapper.emitted('done')).toBeUndefined()
  expect(uiLocale.value).toBe('ja')
  expect(ui.props('value')).toBe('de')
  expect(target.props('value')).toBe('ja')
  expect(setup.values.ui_locale).toBe('system')
  await click('重试保存')
  expect(api.put).toHaveBeenLastCalledWith('/api/preferences', {
    ...setup.values, ui_locale: 'de', default_target: 'ja',
  })
  await vi.waitFor(() => expect(wrapper.emitted('done')).toEqual([[false]]))
  expect(uiLocale.value).toBe('de')
  expect(defaultTarget.value).toBe('ja')
  wrapper.unmount()
})

it('语言切换返回期间编辑风格，切换后保留输入并按新语言保存最后草稿', async () => {
  let finish!: () => void
  vi.mocked(api.put).mockReturnValueOnce(new Promise<void>(resolve => { finish = resolve }))
    .mockResolvedValueOnce({})
  const { wrapper, select } = form()
  try {
    await flushPromises()
    const style = wrapper.get('textarea')
    select('软件语言').vm.$emit('update:value', 'de')
    await vi.waitFor(() => expect(api.put).toHaveBeenCalledTimes(1))
    await style.setValue('切换时继续输入')
    expect(uiLocale.value).toBe('ja')
    finish()
    await vi.waitFor(() => expect(uiLocale.value).toBe('de'))
    expect(wrapper.get('textarea').element).toBe(style.element)
    expect(style.element.value).toBe('切换时继续输入')
    await vi.waitFor(() => expect(api.put).toHaveBeenCalledTimes(2))
    expect(api.put).toHaveBeenLastCalledWith('/api/preferences', expect.objectContaining({
      ui_locale: 'de', style: '切换时继续输入',
    }))
  } finally { wrapper.unmount() }
})

function button(text: string) {
  return [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === tr(text))!
}

function fill(placeholder: string, value: string) {
  const input = [...document.body.querySelectorAll('input')].find(i => i.placeholder === tr(placeholder))!
  input.value = value
  input.dispatchEvent(new Event('input'))
}

it('直接进入建项弹窗后收到启动偏好，只更新尚未手选的目标', async () => {
  route.query = { dialog: 'create' }
  const wrapper = mount(ProjectsPage, { attachTo: document.body })
  await flushPromises()
  const select = wrapper.getComponent(NSelect)
  await applyPreferences({ ui_locale: 'ja', default_target: 'de' })
  await flushPromises()
  expect(select.props('value')).toBe('de')
  select.vm.$emit('update:value', 'zh-Hans')
  await applyPreferences({ ui_locale: 'ja', default_target: 'ui' })
  await flushPromises()
  expect(select.props('value')).toBe('zh-Hans')
  wrapper.unmount()
})

it.each(['path', 'zip', 'archive'])('%s 建项读取生效的默认值，手选只影响本次请求', async method => {
  if (method === 'archive') route.query = { original: 'bk' }
  else route.query = { dialog: 'create' }
  const upload = vi.spyOn(useUploadsStore(), 'upload').mockResolvedValue({ job_id: 'zip' })
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  vi.mocked(api.post).mockResolvedValue({ job_id: 'create' })
  const wrapper = mount(ProjectsPage, { attachTo: document.body })
  await flushPromises()
  const select = wrapper.getComponent(NSelect)
  expect(select.props('value')).toBe('ja')
  fill('项目名称', 'sample')
  select.vm.$emit('update:value', 'de')
  if (method === 'path') fill('游戏目录（含 game/ 的上一级或游戏根目录）', 'D:/sample')
  if (method === 'zip') {
    wrapper.getComponent(NRadioGroup).vm.$emit('update:value', 'zip')
    await flushPromises()
    wrapper.getComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['z'], 'sample.zip'))
  }
  await flushPromises()
  button('创建').click()
  button('创建').click()
  await flushPromises()
  if (method === 'zip') {
    expect(upload).toHaveBeenCalledTimes(1)
    expect(upload.mock.calls[0][3].get('target_locale')).toBe('de')
  } else {
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', expect.objectContaining({
      target_locale: 'de', ...(method === 'path' ? { game_dir: 'D:/sample' } : { backup_id: 'bk' }),
    }))
  }
  expect(defaultTarget.value).toBe('ja')
  await applyPreferences({ ui_locale: 'zh-Hans', default_target: 'de' })
  await flushPromises()
  button('新建项目').click()
  await flushPromises()
  expect(wrapper.getComponent(NSelect).props('value')).toBe('de')
  expect(wrapper.get('[data-testid="project-target-tag"]').text()).toContain('简体中文')
  expect(api.put).not.toHaveBeenCalled()
  wrapper.unmount()
})

it('目录为空时可重试，恢复后直接提交默认目标', async () => {
  route.query = { dialog: 'create' }
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  vi.mocked(api.post).mockResolvedValue({ job_id: 'create' })
  const get = vi.mocked(api.get).getMockImplementation()!
  let unavailable = true
  vi.mocked(api.get).mockImplementation(async url => {
    if (url.endsWith('/translation-targets') && unavailable) return { targets: [] }
    return get(url)
  })
  const wrapper = mount(ProjectsPage, { attachTo: document.body })
  await flushPromises()
  expect(document.body.textContent).toContain(tr('无法加载目标语言列表，本次将使用'))
  unavailable = false
  button('重试').click()
  await flushPromises()
  expect(document.body.textContent).toContain('日本語')
  fill('项目名称', 'sample')
  fill('游戏目录（含 game/ 的上一级或游戏根目录）', 'D:/sample')
  button('创建').click()
  await flushPromises()
  expect(api.post).toHaveBeenCalledWith('/api/projects/create', expect.objectContaining({ target_locale: 'ja' }))
  wrapper.unmount()
})

it('向导跳过软件偏好恢复跟随模式，返回修改后摘要与保存值一致', async () => {
  const { wrapper, click, select } = form(true)
  await click('下一步')
  await click('下一步')
  select('软件语言').vm.$emit('update:value', 'de')
  select('默认翻译目标').vm.$emit('update:value', 'ja')
  await click('跳过此步')
  await click('上一步')
  expect(select('软件语言').props('value')).toBe('system')
  expect(select('默认翻译目标').props('value')).toBe('ui')
  select('软件语言').vm.$emit('update:value', 'de')
  select('默认翻译目标').vm.$emit('update:value', 'ja')
  await click('下一步')
  await click('下一步')
  expect(wrapper.text()).toContain('Deutsch')
  expect(wrapper.text()).toContain('日本語')
  await click('完成设置')
  await vi.waitFor(() => expect(wrapper.emitted('done')).toEqual([[false]]))
  expect(api.put).toHaveBeenCalledWith('/api/preferences', {
    ...setup.values, ui_locale: 'de', default_target: 'ja',
  })
  wrapper.unmount()
})
