import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h, ref } from 'vue'
import { NAutoComplete, NButton, NCard, NInput, NInputNumber, NModal, NSelect, NSwitch } from 'naive-ui'
import PreferencesPage from '../src/pages/PreferencesPage.vue'
import PreferencesForm from '../src/components/PreferencesForm.vue'
import LogSettings from '../src/components/LogSettings.vue'
import LanSettings from '../src/components/LanSettings.vue'
import { api, copyWithFeedback, toastError } from '../src/api/client'
import { isGui, nativeReady, openFolder, pickDirectory } from '../src/api/native'
import { useThemeStore } from '../src/theme/theme'
import { useSessionStore } from '../src/stores/session'
import type { Setup } from '../src/composables/preferences'
import { usePreferenceAutosave } from '../src/composables/usePreferenceAutosave'

const messageSpy = {
  success: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
}

vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn((msg: { error: (s: string) => void }, e: unknown) => {
    msg?.error?.(e instanceof Error ? e.message : String(e))
  }),
  toastOk: vi.fn((msg: { success: (s: string) => void }, s: string) => {
    msg?.success?.(s)
  }),
  copyWithFeedback: vi.fn(),
}))

vi.mock('../src/api/native', () => ({
  isGui: vi.fn(() => false),
  nativeReady: vi.fn(async () => false),
  openFolder: vi.fn(async () => {}),
  pickDirectory: vi.fn(async () => null),
}))

vi.mock('naive-ui', async (importOriginal) => {
  const actual = await importOriginal<typeof import('naive-ui')>()
  return {
    ...actual,
    useMessage: () => messageSpy,
  }
})

vi.mock('../src/pages/SettingsPage.vue', () => {
  const stub = defineComponent({
    name: 'SettingsPageStub',
    emits: ['saved'],
    setup(_props, { expose, emit }) {
      const openCreate = vi.fn()
      expose({ openCreate })
      return () => h('div', { class: 'settings-page-stub' }, [
        h('button', {
          class: 'trigger-model-saved',
          onClick: () => emit('saved'),
        }, '触发已保存'),
      ])
    },
  })
  return {
    __esModule: true,
    __isTeleport: false,
    __isKeepAlive: false,
    name: 'SettingsPageStub',
    default: stub,
  }
})

vi.mock('../src/components/PageHeader.vue', () => ({
  default: defineComponent({
    name: 'PageHeaderStub',
    props: ['title'],
    setup(props) {
      return () => h('header', props.title)
    },
  }),
}))

function makeSetup(overrides: Partial<Setup> = {}): Setup {
  const deepFlags = {
    glossary: true,
    character_profile: 'full' as const,
    name_table: true,
    style_guide: true,
    context_window: true,
    scene_summary: true,
  }
  const bulkFlags = {
    glossary: false,
    character_profile: 'off' as const,
    name_table: false,
    style_guide: false,
    context_window: false,
    scene_summary: false,
  }
  return {
    existing: false,
    home: 'C:\\rt-test-home',
    default_dir: 'C:\\rt-test-home\\rt-originals',
    presets: {
      deep: deepFlags,
      light: { ...deepFlags, scene_summary: false, context_window: false },
      bulk: bulkFlags,
      custom: { ...deepFlags },
    },
    values: {
      preset: 'deep',
      flags: { ...deepFlags },
      keep_names: false,
      style: '自然流畅',
      backup: true,
      directory: '',
      history: 3,
      auto_check: true,
    },
    ...overrides,
  }
}

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

describe('LogSettings 应用错误日志设置', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('生产模式展示临时详细日志开关并可切换，诊断包链接指向脱敏接口', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      production: true,
      verbose: false,
      path: 'C:\\rt-test-home\\logs',
      warning: '',
    })
    vi.mocked(api.put).mockResolvedValueOnce({
      production: true,
      verbose: true,
      path: 'C:\\rt-test-home\\logs',
      warning: '',
    })
    const wrapper = mount(LogSettings)
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/logs/status')
    expect(wrapper.text()).toContain('C:\\rt-test-home\\logs')
    expect(wrapper.text()).toContain('临时详细日志')
    const link = wrapper.find('a[href="/api/logs/report"]')
    expect(link.exists()).toBe(true)
    expect(link.attributes('download')).toBe('diagnostics.zip')

    const sw = wrapper.findComponent(NSwitch)
    expect(sw.props('value')).toBe(false)
    await sw.vm.$emit('update:value', true)
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/logs/verbose?enabled=true')
    expect(wrapper.findComponent(NSwitch).props('value')).toBe(true)
  })

  it('开发环境且无目录异常时展示警告与无目录文案', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      production: false,
      verbose: true,
      path: '',
      warning: 'PermissionError',
    })
    const wrapper = mount(LogSettings)
    await flushPromises()
    expect(wrapper.text()).toContain('日志写入异常（PermissionError）')
    expect(wrapper.text()).toContain('当前没有可写目录')
    expect(wrapper.text()).toContain('开发环境已启用详细日志')
    expect(findButton(wrapper, '打开或复制目录')).toBeUndefined()
  })

  it('桌面端打开目录，浏览器端复制目录，失败时提示错误', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      production: false,
      verbose: true,
      path: 'C:\\logs',
      warning: '',
    })
    vi.mocked(nativeReady).mockResolvedValueOnce(true)
    const wrapper = mount(LogSettings)
    await flushPromises()
    await findButton(wrapper, '打开或复制目录')!.trigger('click')
    await flushPromises()
    expect(openFolder).toHaveBeenCalledWith('C:\\logs')

    vi.mocked(nativeReady).mockResolvedValueOnce(false)
    await findButton(wrapper, '打开或复制目录')!.trigger('click')
    await flushPromises()
    expect(copyWithFeedback).toHaveBeenCalledWith(messageSpy, 'C:\\logs')

    vi.mocked(nativeReady).mockResolvedValueOnce(true)
    vi.mocked(openFolder).mockRejectedValueOnce(new Error('无法打开'))
    await findButton(wrapper, '打开或复制目录')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('状态加载或切换失败时提示错误', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('网络错误'))
    mount(LogSettings)
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })
})

describe('PreferencesForm 偏好表单与向导', () => {
  let pinia: ReturnType<typeof createPinia>

  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockReset()
    vi.mocked(api.post).mockReset()
    vi.mocked(api.put).mockReset()
    vi.mocked(api.del).mockReset()
    pinia = createPinia()
    setActivePinia(pinia)
    vi.mocked(isGui).mockReturnValue(false)
    vi.mocked(pickDirectory).mockResolvedValue(null)
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('普通编辑防抖，外部主题与更新检查只同步，慢请求期间继续编辑只提交最后草稿', async () => {
    vi.useFakeTimers()
    let finish!: () => void
    vi.mocked(api.put).mockReturnValueOnce(new Promise<void>(resolve => { finish = resolve }))
      .mockResolvedValueOnce({})
    const wrapper = mount(PreferencesForm, { props: { setup: makeSetup() } })
    try {
      useThemeStore().setMode('dark')
      window.dispatchEvent(new CustomEvent('rt:auto-check', { detail: false }))
      await vi.advanceTimersByTimeAsync(1000)
      expect(api.put).not.toHaveBeenCalled()
      const style = wrapper.get('textarea')
      await style.setValue('一')
      await vi.advanceTimersByTimeAsync(200)
      await style.setValue('一稿')
      await vi.advanceTimersByTimeAsync(250)
      expect(api.put).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(500)
      expect(api.put).toHaveBeenCalledTimes(1)
      expect(api.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({ style: '一稿', auto_check: false }))
      await style.setValue('二稿')
      await style.setValue('终稿')
      await vi.advanceTimersByTimeAsync(800)
      expect(api.put).toHaveBeenCalledTimes(1)
      finish()
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(2)
      expect(api.put).toHaveBeenLastCalledWith('/api/preferences', expect.objectContaining({ style: '终稿' }))
      expect(findButton(wrapper, '保存偏好')).toBeUndefined()
      expect(wrapper.get('textarea').element.value).toBe('终稿')
    } finally { wrapper.unmount() }
  })

  it('普通表单卸载会提交最后编辑的偏好，但绝不自动迁移目录', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PreferencesForm, { props: { setup: makeSetup() } })
    await wrapper.get('textarea').setValue('离开前的修改')
    await wrapper.findAllComponents(NInput).find(i => i.props('value') === makeSetup().home)!.vm.$emit('update:value', 'D:/other')
    wrapper.unmount()
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({ style: '离开前的修改' }))
    await vi.advanceTimersByTimeAsync(1000)
    expect(api.put).toHaveBeenCalledTimes(1)
  })

  it('旧请求失败时继续提交已排队的新内容，不把后来的外部开关写回旧值', async () => {
    vi.useFakeTimers()
    let fail!: (error: Error) => void
    vi.mocked(api.put).mockReturnValueOnce(new Promise((_, reject) => { fail = reject }))
      .mockResolvedValueOnce({})
    const wrapper = mount(PreferencesForm, { props: { setup: makeSetup() } })
    try {
      const style = wrapper.get('textarea')
      await style.setValue('旧草稿')
      await vi.advanceTimersByTimeAsync(500)
      await style.setValue('最新修改')
      window.dispatchEvent(new CustomEvent('rt:auto-check', { detail: false }))
      await vi.advanceTimersByTimeAsync(500)
      fail(new Error('old request'))
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(2)
      expect(api.put).toHaveBeenLastCalledWith('/api/preferences', expect.objectContaining({
        style: '最新修改', auto_check: false,
      }))
      expect(wrapper.emitted('done')).toEqual([[false]])
      expect(wrapper.text()).not.toContain('重试保存')
    } finally { wrapper.unmount() }
  })

  it('完成向导等待旧请求后仍提交最新草稿，并发完成只提交同一份草稿一次', async () => {
    const wizard = ref(false)
    let prefs!: ReturnType<typeof usePreferenceAutosave>
    const wrapper = mount(defineComponent({
      setup() {
        prefs = usePreferenceAutosave(makeSetup(), wizard, vi.fn(), vi.fn())
        return () => null
      },
    }))
    let release!: () => void
    vi.mocked(api.put).mockReturnValueOnce(new Promise<void>(resolve => { release = resolve }))
      .mockResolvedValueOnce({})
    try {
      prefs.values.value.style = '旧偏好'
      const previous = prefs.flush()
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(1)
      wizard.value = true
      prefs.values.value.style = '向导最终设置'
      const first = prefs.flush(true)
      const second = prefs.flush(true)
      release()
      expect(await Promise.all([previous, first, second])).toEqual([true, true, true])
      expect(api.put).toHaveBeenCalledTimes(2)
      expect(api.put).toHaveBeenLastCalledWith('/api/preferences', expect.objectContaining({ style: '向导最终设置' }))
      expect(prefs.baseline.value.style).toBe('向导最终设置')
    } finally {
      release()
      wrapper.unmount()
    }
  })

  it('向导无修改时双击完成只写一次，失败不退出，重试成功只通知一次', async () => {
    let fail!: (error: Error) => void
    vi.mocked(api.put).mockReturnValueOnce(new Promise<void>((_, reject) => { fail = reject }))
      .mockResolvedValueOnce({})
    const wrapper = mount(PreferencesForm, { props: { setup: makeSetup(), initial: true } })
    try {
      for (let i = 0; i < 4; i++) await findButton(wrapper, '下一步')!.trigger('click')
      const finish = findButton(wrapper, '完成设置')!
      await Promise.all([finish.trigger('click'), finish.trigger('click')])
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(1)
      expect(wrapper.emitted('done')).toBeUndefined()
      fail(new Error('offline'))
      await flushPromises()
      expect(wrapper.emitted('done')).toBeUndefined()
      expect(api.put).toHaveBeenCalledTimes(1)
      await findButton(wrapper, '完成设置')!.trigger('click')
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(2)
      expect(wrapper.emitted('done')).toEqual([[true]])
    } finally { wrapper.unmount() }
  })

  it('已有数据初始欢迎页：保留原配置调 keep 并通知 done，或进入向导', async () => {
    const setup = makeSetup({ existing: true })
    vi.mocked(api.post).mockResolvedValueOnce({})
    const wrapper = mount(PreferencesForm, {
      props: { setup, initial: true },
      global: { plugins: [pinia] },
    })
    expect(wrapper.findComponent(NCard).props('title')).toBe('欢迎回来')
    expect(wrapper.text()).toContain('检测到已有数据')

    await findButton(wrapper, '保留原配置')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/preferences/keep')
    expect(wrapper.emitted('done')).toEqual([[true]])

    await findButton(wrapper, '进入设置向导')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NCard).props('title')).toBe('初始设置 · 翻译偏好')
  })

  it('保留原配置失败时提示错误且不触发 done', async () => {
    const setup = makeSetup({ existing: true })
    vi.mocked(api.post).mockRejectedValueOnce(new Error('keep failed'))
    const wrapper = mount(PreferencesForm, {
      props: { setup, initial: true },
      global: { plugins: [pinia] },
    })
    await findButton(wrapper, '保留原配置')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.emitted('done')).toBeUndefined()
  })

  it('完整向导五步：自定义模式、跳过重置、GUI 浏览目录、嵌入模型页、确认摘要并保存', async () => {
    vi.mocked(isGui).mockReturnValue(true)
    const setup = makeSetup({ existing: false })
    const session = useSessionStore()
    const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue()
    const theme = useThemeStore()
    theme.setMode('light')

    vi.mocked(api.put).mockResolvedValueOnce({})
    const wrapper = mount(PreferencesForm, {
      props: { setup, initial: true },
      global: { plugins: [pinia] },
    })

    // Step 0: 翻译偏好
    expect(wrapper.text()).toContain('1 / 5')
    expect(findButton(wrapper, '跳过，使用默认值')).toBeTruthy()
    const selects0 = wrapper.findAllComponents(NSelect)
    await selects0[0].vm.$emit('update:value', 'custom')
    await flushPromises()
    expect(wrapper.text()).toContain('人物特征')
    // 切换人名处理
    await wrapper.findAllComponents(NSelect)[2].vm.$emit('update:value', 1)
    await flushPromises()
    // 切到 bulk 后风格指南提示不注入
    await wrapper.findAllComponents(NSelect)[0].vm.$emit('update:value', 'bulk')
    await flushPromises()
    expect(wrapper.text()).toContain('当前模式不注入风格指南')

    // 跳过步骤 0 应还原 preset/keep_names/style
    await findButton(wrapper, '跳过此步')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('2 / 5')

    // Step 1: 存储与备份（GUI 浏览目录）
    vi.mocked(pickDirectory)
      .mockResolvedValueOnce('D:\\new-home')
      .mockResolvedValueOnce('D:\\new-backup')
    const browseBtns = wrapper.findAllComponents(NButton).filter(b => b.text() === '浏览')
    expect(browseBtns.length).toBe(2)
    await browseBtns[0].trigger('click')
    await browseBtns[1].trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('更改数据目录需确认迁移')

    // 跳过步骤 1 应还原目录和备份配置
    await findButton(wrapper, '跳过此步')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('3 / 5')

    // Step 2: 软件偏好 + 跳过还原主题与 auto_check
    await wrapper.findComponent(NSwitch).vm.$emit('update:value', false)
    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'dark')
    await flushPromises()
    await findButton(wrapper, '跳过此步')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('4 / 5')

    // Step 3: 模型配置（嵌入）
    await wrapper.find('.trigger-model-saved').trigger('click')
    await flushPromises()
    expect(refreshSpy).toHaveBeenCalled()
    await findButton(wrapper, '下一步')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('5 / 5')
    expect(wrapper.text()).toContain('深度')
    expect(wrapper.text()).toContain('翻译人名')

    // 完成设置
    await findButton(wrapper, '完成设置')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({
      preset: 'deep',
      keep_names: false,
      auto_check: true,
    }))
    expect(messageSpy.success).toHaveBeenCalledWith('已保存偏好')
    expect(wrapper.emitted('done')).toEqual([[true]])
  })

  it('非向导模式支持同步 rt:auto-check、校验空目录与迁移确认及迁移失败警告', async () => {
    const setup = makeSetup()
    const wrapper = mount(PreferencesForm, {
      props: { setup },
      global: { plugins: [pinia] },
    })

    // 外部事件同步 auto_check
    window.dispatchEvent(new CustomEvent('rt:auto-check', { detail: false }))
    await flushPromises()

    // 空数据目录校验阻止提交
    const inputs = wrapper.findAllComponents(NInput)
    const homeInput = inputs.find(i => i.props('value') === 'C:\\rt-test-home')!
    await homeInput.vm.$emit('update:value', '   ')
    await flushPromises()
    await findButton(wrapper, '迁移数据目录')!.trigger('click')
    expect(wrapper.findComponent(NModal).props('show')).toBe(false)
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请填写数据目录和历史版本保留数量')
    expect(api.put).not.toHaveBeenCalled()

    // 填入新目录，确认迁移：偏好成功但迁移失败，仍 emit done 并提示未完成
    await homeInput.vm.$emit('update:value', 'D:\\migrated-home')
    await flushPromises()
    vi.mocked(api.put)
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error('目标盘只读'))
    await wrapper.get('textarea').setValue('待提交的偏好')
    await findButton(wrapper, '迁移数据目录')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NModal).props('show')).toBe(true)
    await wrapper.findComponent(NModal).vm.$emit('positive-click')
    await flushPromises()
    await flushPromises()
    expect(api.put).toHaveBeenNthCalledWith(1, '/api/preferences', expect.objectContaining({
      auto_check: false,
    }))
    expect(api.put).toHaveBeenNthCalledWith(2, '/api/settings/data-dir', { path: 'D:\\migrated-home' })
    expect(messageSpy.warning).toHaveBeenCalledWith('偏好已保存，数据迁移未完成。请检查路径配置。')
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.emitted('done')).toEqual([[false]])

    // 失败后路径仍保留。重试只执行确认过的迁移，不重复提交普通偏好。
    expect(homeInput.props('value')).toBe('D:\\migrated-home')
    vi.mocked(api.put).mockResolvedValueOnce({ home: 'D:\\migrated-home' })
    await findButton(wrapper, '迁移数据目录')!.trigger('click')
    await wrapper.findComponent(NModal).vm.$emit('positive-click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledTimes(3)
    expect(findButton(wrapper, '迁移数据目录')).toBeUndefined()

    wrapper.unmount()
  })

  it('历史版本为空时阻断保存，偏好保存接口异常时提示错误', async () => {
    vi.useFakeTimers()
    const setup = makeSetup()
    const wrapper = mount(PreferencesForm, {
      props: { setup },
      global: { plugins: [pinia] },
    })
    await wrapper.findComponent(NInputNumber).vm.$emit('update:value', null)
    await vi.advanceTimersByTimeAsync(500)
    expect(wrapper.text()).toContain('请填写数据目录和历史版本保留数量')
    expect(api.put).not.toHaveBeenCalled()

    await wrapper.findComponent(NInputNumber).vm.$emit('update:value', 5)
    vi.mocked(api.put).mockRejectedValueOnce(new Error('save failed'))
    await vi.advanceTimersByTimeAsync(500)
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.emitted('done')).toBeUndefined()
    expect(wrapper.findComponent(NInputNumber).props('value')).toBe(5)
    await findButton(wrapper, '重试保存')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('done')).toEqual([[true]])
    wrapper.unmount()
  })
})

describe('PreferencesPage 偏好设置页', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockReset()
    vi.mocked(api.post).mockReset()
    vi.mocked(api.put).mockReset()
    vi.mocked(api.del).mockReset()
    setActivePinia(createPinia())
  })

  afterEach(() => { vi.useRealTimers() })

  it('关于展示版本和简介，手动更新交给主页，支持开发沿用工作区导航', async () => {
    vi.mocked(api.get).mockImplementation(async url => url === '/api/health' ? { version: '1.2.3' } : makeSetup())
    const check = vi.fn()
    const home = vi.fn()
    vi.stubGlobal('rtWorkspace', { home })
    window.addEventListener('rt:check-update', check)
    const wrapper = mount(PreferencesPage)
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('关于')
      expect(wrapper.text()).toContain("Ren'Py 翻译工具")
      expect(wrapper.text()).toContain('v1.2.3')
      expect(wrapper.text()).toContain('AI 翻译 + 手动校对')
      expect(wrapper.text().match(/启动时自动检查更新/g)).toHaveLength(1)
      expect(wrapper.text()).not.toContain('新手引导')
      expect(check).not.toHaveBeenCalled()
      await findButton(wrapper, '立即检查更新')!.trigger('click')
      expect(check).toHaveBeenCalledOnce()
      expect(api.get).not.toHaveBeenCalledWith('/api/updates/check')
      expect(api.put).not.toHaveBeenCalled()
      await findButton(wrapper, '支持开发')!.trigger('click')
      expect(home).toHaveBeenCalledWith('/sponsor')
      await findButton(wrapper, '重新运行向导')!.trigger('click')
      await flushPromises()
      expect(findButton(wrapper, '立即检查更新')).toBeUndefined()
      expect(wrapper.text()).toContain('初始设置')
    } finally {
      window.removeEventListener('rt:check-update', check)
      vi.unstubAllGlobals()
      wrapper.unmount()
    }
  })

  it('版本读取失败不阻塞偏好表单或手动更新', async () => {
    vi.mocked(api.get).mockImplementation(async url => {
      if (url === '/api/health') throw Error('offline')
      return makeSetup()
    })
    const wrapper = mount(PreferencesPage)
    try {
      await flushPromises()
      expect(wrapper.findComponent(PreferencesForm).exists()).toBe(true)
      expect(wrapper.text()).not.toMatch(/vundefined|voffline/)
      expect(findButton(wrapper, '立即检查更新')).toBeDefined()
      expect(toastError).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })

  it('离开缓存页立即提交，失败后重新进入可恢复并重试，关闭窗口前保护草稿', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockResolvedValue(makeSetup())
    vi.mocked(api.put).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({})
    const host = defineComponent({
      components: { PreferencesPage },
      data: () => ({ active: true }),
      template: '<button id="toggle" @click="active = !active">切页</button><keep-alive><PreferencesPage v-if="active" /></keep-alive>',
    })
    const wrapper = mount(host)
    const close = () => window.dispatchEvent(new Event('beforeunload', { cancelable: true }))
    try {
      await flushPromises()
      expect(close()).toBe(true)
      await wrapper.get('textarea').setValue('切页前的修改')
      expect(close()).toBe(false)
      await wrapper.get('#toggle').trigger('click')
      await flushPromises()
      expect(api.put).toHaveBeenCalledTimes(1)
      await wrapper.get('#toggle').trigger('click')
      await flushPromises()
      expect(wrapper.get('textarea').element.value).toBe('切页前的修改')
      expect(wrapper.get('[role="status"]').text()).toBe('偏好保存失败')
      await findButton(wrapper, '重试保存')!.trigger('click')
      await flushPromises()
      await vi.advanceTimersByTimeAsync(1000)
      expect(api.put).toHaveBeenCalledTimes(2)
      expect(close()).toBe(true)
    } finally { wrapper.unmount() }
  })

  it('激活时加载偏好，自动保存后派发 rt:preferences，保留表单和焦点，不加载日志', async () => {
    vi.useFakeTimers()
    const setup = makeSetup()
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/logs/status') {
        return { production: false, verbose: true, path: 'C:\\logs', warning: '' }
      }
      return setup
    })
    vi.mocked(api.put).mockResolvedValueOnce({})
    const eventSpy = vi.fn()
    window.addEventListener('rt:preferences', eventSpy)

    const Host = defineComponent({
      components: { PreferencesPage },
      template: '<keep-alive><PreferencesPage /></keep-alive>',
    })
    const wrapper = mount(Host, {
      global: { plugins: [createPinia()] }, attachTo: document.body,
    })
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/preferences')
    expect(wrapper.findComponent(PreferencesForm).exists()).toBe(true)

    expect(api.get).not.toHaveBeenCalledWith('/api/logs/status')
    expect(wrapper.findComponent(LogSettings).exists()).toBe(false)
    const style = wrapper.get('textarea')
    style.element.focus()
    await style.setValue('即时保存')
    await vi.advanceTimersByTimeAsync(500)
    await flushPromises()
    expect(eventSpy).toHaveBeenCalledTimes(1)
    expect((eventSpy.mock.calls[0][0] as CustomEvent<boolean>).detail).toBe(true)
    expect(wrapper.get('textarea').element).toBe(style.element)
    expect(document.activeElement).toBe(style.element)
    expect(vi.mocked(api.get).mock.calls.filter(([url]) => url === '/api/preferences')).toHaveLength(1)
    expect(wrapper.get('[role="status"]').text()).toBe('已保存偏好')
    window.removeEventListener('rt:preferences', eventSpy)
    wrapper.unmount()
  })

  it('从工具栏重跑向导以最近保存值为准，跳过或取消均不自动提交向导草稿', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockResolvedValue(makeSetup())
    const wrapper = mount(PreferencesPage)
    await flushPromises()
    await wrapper.get('textarea').setValue('已保存的风格')
    await findButton(wrapper, '重新运行向导')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NCard).props('title')).toBe('初始设置 · 翻译偏好')
    await wrapper.get('textarea').setValue('跳过此项')
    await findButton(wrapper, '跳过此步')!.trigger('click')
    await findButton(wrapper, '上一步')!.trigger('click')
    expect(wrapper.get('textarea').element.value).toBe('已保存的风格')
    await wrapper.get('textarea').setValue('向导草稿')
    await vi.advanceTimersByTimeAsync(500)
    await findButton(wrapper, '返回偏好设置')!.trigger('click')
    await vi.advanceTimersByTimeAsync(500)
    expect(wrapper.get('textarea').element.value).toBe('已保存的风格')
    expect(api.put).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('激活加载失败时提示错误且不渲染表单', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/logs/status') {
        return { production: false, verbose: true, path: '', warning: '' }
      }
      throw new Error('偏好加载失败')
    })
    const Host = defineComponent({
      components: { PreferencesPage },
      template: '<keep-alive><PreferencesPage /></keep-alive>',
    })
    const wrapper = mount(Host, {
      global: { plugins: [createPinia()] },
    })
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.findComponent(PreferencesForm).exists()).toBe(false)
  })
})


it('局域网端口冲突时显示和复制运行地址，重试仍提交首选端口，停止后清除旧地址', async () => {
  vi.clearAllMocks()
  const initial = { host: '192.168.1.2', hosts: ['192.168.1.2'], port: 7862, actual_port: 18002,
    running: true, enabled: true, has_password: true, managed: false, fingerprint: 'test' }
  vi.mocked(api.get).mockResolvedValueOnce(initial)
  vi.mocked(api.put).mockRejectedValueOnce(new Error('应用失败'))
    .mockResolvedValueOnce({ ...initial, port: 8010, actual_port: 18003 })
    .mockResolvedValueOnce({ ...initial, port: 8010, actual_port: null, running: false, enabled: false })
  const wrapper = mount(LanSettings, { global: { stubs: { teleport: true } } })
  const click = async (name: string) => {
    await findButton(wrapper, name)!.trigger('click')
    await flushPromises()
  }
  try {
    await click('局域网服务')
    expect(wrapper.text()).toContain('https://192.168.1.2:18002')
    expect(wrapper.text()).toContain('端口 7862 不可用，已自动改用 18002。')
    await click('复制')
    expect(copyWithFeedback).toHaveBeenCalledWith(messageSpy, 'https://192.168.1.2:18002')
    const input = wrapper.getComponent(NInputNumber).get('input')
    expect(input.element.value).toBe('7862')
    await input.setValue('8010')
    await input.trigger('blur')
    await click('应用设置')
    expect(messageSpy.error).toHaveBeenCalledWith('应用失败')
    expect(input.element.value).toBe('8010')
    expect(wrapper.text()).toContain('https://192.168.1.2:18002')
    await click('应用设置')
    expect(api.put).toHaveBeenLastCalledWith('/api/lan', expect.objectContaining({ port: 8010 }))
    expect(messageSpy.warning).toHaveBeenCalledWith(expect.stringContaining('端口 8010 不可用，已自动改用 18003。'))
    expect(wrapper.text()).toContain('端口 8010 不可用，已自动改用 18003。')
    expect(wrapper.text()).toContain('https://192.168.1.2:18003')
    expect(wrapper.text()).not.toContain(':18002')
    expect(input.element.value).toBe('8010')
    await click('复制')
    expect(copyWithFeedback).toHaveBeenLastCalledWith(messageSpy, 'https://192.168.1.2:18003')
    await wrapper.get('[data-test="lan-toggle"]').trigger('click')
    await click('应用设置')
    expect(api.put).toHaveBeenLastCalledWith('/api/lan', expect.objectContaining({ port: 8010, enabled: false }))
    expect(wrapper.text()).not.toContain('https://')
    expect(wrapper.text()).not.toContain('已自动改用')
    expect(findButton(wrapper, '复制')).toBeUndefined()
  } finally { wrapper.unmount() }
})

it('局域网停用时也提示旧 IP 失效，预填推荐地址，手动启用才提交并保留密码', async () => {
  vi.clearAllMocks()
  const initial = { host: '192.168.1.2', hosts: ['192.168.2.3'], port: 7862, actual_port: null,
    enabled: false, running: false, has_password: true, managed: false, host_unavailable: true }
  vi.mocked(api.get).mockReset().mockResolvedValueOnce(initial)
  vi.mocked(api.put).mockReset().mockResolvedValueOnce({ ...initial, host: initial.hosts[0], enabled: true, running: true,
    actual_port: 7862, host_unavailable: false })
  const wrapper = mount(LanSettings, { global: { stubs: { teleport: true } } })
  try {
    await findButton(wrapper, '局域网服务')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('已保存的局域网地址已失效')
    expect(wrapper.text()).toContain(initial.host)
    const input = wrapper.getComponent(NAutoComplete)
    expect(input.props('value')).toBe(initial.hosts[0])
    expect(input.props('options')).toEqual(initial.hosts)
    expect(findButton(wrapper, '应用设置')!.attributes('disabled')).toBeDefined()
    expect(findButton(wrapper, '复制')).toBeUndefined()
    expect(api.put).not.toHaveBeenCalled()
    await wrapper.get('[data-test="lan-toggle"]').trigger('click')
    expect(wrapper.get('input[type="password"]').attributes('placeholder')).toBe('留空保留原密码')
    expect(api.put).not.toHaveBeenCalled()
    await findButton(wrapper, '应用设置')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/lan',
      { host: initial.hosts[0], enabled: true, password: '', port: 7862 })
    expect(wrapper.text()).toContain('https://192.168.2.3:7862')
    expect(wrapper.text()).not.toContain('已保存的局域网地址已失效')
  } finally { wrapper.unmount() }
})

it('远端偏好页没有本机局域网管理入口', async () => {
  vi.clearAllMocks()
  setActivePinia(createPinia())
  useSessionStore().remote = true
  vi.mocked(api.get).mockReset().mockResolvedValue(makeSetup())
  const wrapper = mount(PreferencesPage, { global: { stubs: { teleport: true } } })
  try {
    await flushPromises()
    expect(wrapper.findComponent(PreferencesForm).exists()).toBe(true)
    expect(findButton(wrapper, '局域网服务')).toBeUndefined()
    expect(api.get).not.toHaveBeenCalledWith('/api/lan')
  } finally { wrapper.unmount() }
})

it('本机偏好页配置 HTTPS，提交后清空密码，环境变量接管时只读', async () => {
  vi.clearAllMocks()
  setActivePinia(createPinia())
  const initial = { host: '192.168.1.2', hosts: ['192.168.1.2'], port: 7862, actual_port: null, running: false,
    enabled: false, fingerprint: '', managed: false, has_password: false }
  let managed = false
  vi.mocked(api.get).mockReset().mockImplementation(async url =>
    url === '/api/lan' ? { ...initial, managed } : makeSetup())
  vi.mocked(api.put).mockReset().mockResolvedValue({ ...initial, enabled: true, running: true, actual_port: 7862, has_password: true })
  const wrapper = mount(PreferencesPage, { global: { stubs: { teleport: true } } })
  try {
    await flushPromises()
    await findButton(wrapper, '局域网服务')!.trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="lan-toggle"]').trigger('click')
    await wrapper.get('input[type="password"]').setValue('only-test-password')
    await findButton(wrapper, '应用设置')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/lan', { host: initial.host, port: 7862,
      enabled: true, password: 'only-test-password' })
    expect(wrapper.text()).toContain('https://192.168.1.2:7862')
    expect(messageSpy.warning).not.toHaveBeenCalled()
    expect(messageSpy.success).toHaveBeenCalledWith('配置已保存')
    expect((wrapper.get('input[type="password"]').element as HTMLInputElement).value).toBe('')
    managed = true
    await findButton(wrapper, '局域网服务')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('RT_LAN')
    expect(findButton(wrapper, '应用设置')!.attributes('disabled')).toBeDefined()
  } finally { wrapper.unmount() }
})
