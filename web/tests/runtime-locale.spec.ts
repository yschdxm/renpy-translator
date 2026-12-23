import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { NButton, NSelect } from 'naive-ui'
import { api, toastError } from '../src/api/client'
import { nativeReady } from '../src/api/native'
import PreferencesForm from '../src/components/PreferencesForm.vue'
import type { Setup } from '../src/composables/preferences'
import { applyPreferences, defaultTarget, uiLocale } from '../src/i18n'
import { loadPreferences, watchRuntimeLocale } from '../src/i18n/sync'

vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn() }, toastError: vi.fn(),
}))
vi.mock('../src/api/native', () => ({ nativeReady: vi.fn(), isGui: () => false }))
vi.mock('../src/i18n', async original => ({
  ...(await original<typeof import('../src/i18n')>()), applyPreferences: vi.fn(),
}))
vi.mock('naive-ui', async original => ({
  ...(await original<typeof import('naive-ui')>()),
  useMessage: () => ({ success: vi.fn(), warning: vi.fn() }),
}))

const flags = {
  term_extract: true, glossary: true, names: true, style_guide: true, context: true, character_profile: 'full',
}
const setup: Setup = {
  home: 'demo', existing: false, completed: false, default_dir: 'backup',
  system_locale: 'de', resolved_locale: 'de',
  presets: { deep: flags, light: flags, bulk: flags },
  values: {
    ui_locale: 'system', default_target: 'ui', flags, preset: 'deep', keep_names: false,
    backup: false, directory: '', history: 2, auto_check: false, style: '',
  },
}
const endpoint = '/api/preferences/runtime-locale'
const onError = vi.fn()
beforeEach(() => {
  vi.resetAllMocks()
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['xx', 'zh-CN'])
  vi.mocked(nativeReady).mockResolvedValue(false)
  vi.mocked(api.get).mockResolvedValue({ ...setup, runtime_locale: 'de' })
  vi.mocked(api.put).mockResolvedValue({ ok: true, runtime_locale: 'de' })
})
afterEach(() => { vi.restoreAllMocks() })

it('真实语言包加载后，界面、默认建项目标与同步请求使用同一代码', async () => {
  const actual = await vi.importActual<typeof import('../src/i18n')>('../src/i18n')
  vi.mocked(applyPreferences).mockImplementation(actual.applyPreferences)
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['xx', 'pt-BR'])
  try {
    await loadPreferences(onError)
    expect(onError).not.toHaveBeenCalled()
    expect(api.post).toHaveBeenCalledWith(endpoint, { locale: 'pt' })
    expect(document.documentElement.lang).toBe('pt')
    expect(uiLocale.value).toBe('pt')
    expect(defaultTarget.value).toBe('pt')
  } finally {
    await actual.applyPreferences({ ui_locale: 'zh-Hans' })
  }
})

it('浏览器按语言顺序协商，仅改变后端运行时，重新聚焦时恢复桌面语言', async () => {
  const stop = watchRuntimeLocale(onError)
  try {
    await loadPreferences(onError)
    expect(api.post).toHaveBeenCalledWith(endpoint, { locale: 'zh-Hans' })
    expect(applyPreferences).toHaveBeenCalledWith(setup.values, 'zh-Hans')
    vi.mocked(api.get).mockResolvedValue({ ...setup, runtime_locale: 'zh-Hans' })
    vi.mocked(nativeReady).mockResolvedValue(true)
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(api.post).toHaveBeenLastCalledWith(endpoint, { locale: 'de' })
    expect(applyPreferences).toHaveBeenLastCalledWith(setup.values, 'de')
    expect(api.put).not.toHaveBeenCalled()
  } finally { stop() }
  window.dispatchEvent(new Event('focus'))
  await flushPromises()
  expect(api.get).toHaveBeenCalledTimes(2)
})

it('等待原生桥接，超时后晚注入仍能恢复桌面；固定语言跳过探测', async () => {
  const stop = watchRuntimeLocale(onError)
  try {
    let ready!: (value: boolean) => void
    vi.mocked(nativeReady).mockReturnValueOnce(new Promise(resolve => { ready = resolve }))
    const pending = loadPreferences(onError)
    await flushPromises()
    expect(api.post).not.toHaveBeenCalled()
    ready(false)
    await pending
    vi.mocked(nativeReady).mockResolvedValue(true)
    vi.mocked(api.get).mockResolvedValue({ ...setup, runtime_locale: 'zh-Hans' })
    window.dispatchEvent(new Event('pywebviewready'))
    await flushPromises()
    expect(api.post).toHaveBeenLastCalledWith(endpoint, { locale: 'de' })
    vi.mocked(api.get).mockResolvedValue({ ...setup, values: { ...setup.values, ui_locale: 'ja' } })
    window.dispatchEvent(new Event('languagechange'))
    await flushPromises()
    expect(nativeReady).toHaveBeenCalledTimes(2)
    expect(api.post).toHaveBeenCalledTimes(2)
    expect(applyPreferences).toHaveBeenLastCalledWith(expect.objectContaining({ ui_locale: 'ja' }), 'de')
  } finally { stop() }
})

it('已一致时不重复提交，启动同步失败仍可显示向导', async () => {
  vi.mocked(nativeReady).mockResolvedValueOnce(true)
  await loadPreferences(onError)
  expect(api.post).not.toHaveBeenCalled()
  vi.mocked(api.post).mockRejectedValueOnce(new Error('fixed'))
  expect((await loadPreferences(onError)).completed).toBe(false)
  expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: 'fixed' }))
  expect(applyPreferences).toHaveBeenCalledTimes(1)
})

it('保存等待运行时同步和语言包，加载失败保留草稿，重试完成才通知外层', async () => {
  vi.mocked(api.get).mockResolvedValue({ targets: [{ locale: 'ja', name: '日语', native: '日本語' }] })
  const wrapper = mount(PreferencesForm, { props: { setup }, global: { plugins: [createPinia()] } })
  await flushPromises()
  const target = wrapper.findAll('label').find(l => l.text().startsWith('默认翻译目标'))!.getComponent(NSelect)
  target.vm.$emit('update:value', 'ja')
  const save = wrapper.findAllComponents(NButton).find(b => b.text() === '保存偏好')!
  let fail!: (error: Error) => void
  vi.mocked(applyPreferences).mockReturnValueOnce(new Promise<void>((_, reject) => { fail = reject }))
  await save.trigger('click')
  await flushPromises()
  expect(api.post).toHaveBeenCalledWith(endpoint, { locale: 'zh-Hans' })
  expect(api.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({ ui_locale: 'system' }))
  expect(wrapper.emitted('done')).toBeUndefined()
  expect(save.props('loading')).toBe(true)
  fail(new Error('pack unavailable'))
  await flushPromises()
  expect(toastError).toHaveBeenCalled()
  expect(target.props('value')).toBe('ja')
  expect(wrapper.emitted('done')).toBeUndefined()
  await save.trigger('click')
  await flushPromises()
  expect(wrapper.emitted('done')).toEqual([[false]])
  wrapper.unmount()
})
