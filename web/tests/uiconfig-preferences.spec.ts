import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { NButton, NCard, NInput, NInputNumber, NModal, NSelect, NSwitch } from 'naive-ui'
import PreferencesPage from '../src/pages/PreferencesPage.vue'
import PreferencesForm from '../src/components/PreferencesForm.vue'
import LogSettings from '../src/components/LogSettings.vue'
import { api, copyWithFeedback, toastError } from '../src/api/client'
import { isGui, nativeReady, openFolder, pickDirectory } from '../src/api/native'
import { useThemeStore } from '../src/theme/theme'
import { useSessionStore } from '../src/stores/session'
import type { Setup } from '../src/composables/preferences'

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
    document.body.innerHTML = ''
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
    expect(wrapper.text()).toContain('保存时需要迁移已有数据')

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
    await findButton(wrapper, '保存偏好')!.trigger('click')
    await flushPromises()
    // 由于 migrating=true，会先弹确认框
    const modal = wrapper.findComponent(NModal)
    expect(modal.props('show')).toBe(true)
    await modal.vm.$emit('positive-click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请填写数据目录和历史版本保留数量')
    expect(api.put).not.toHaveBeenCalled()

    // 填入新目录，确认迁移：偏好成功但迁移失败，仍 emit done 并提示未完成
    await homeInput.vm.$emit('update:value', 'D:\\migrated-home')
    await flushPromises()
    vi.mocked(api.put)
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error('目标盘只读'))
    await findButton(wrapper, '保存偏好')!.trigger('click')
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

    // 可重新进入向导并取消返回偏好设置
    await findButton(wrapper, '重新运行向导')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NCard).props('title')).toBe('初始设置 · 翻译偏好')
    await findButton(wrapper, '返回偏好设置')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NCard).props('title')).toBe('偏好设置')
    expect(wrapper.text()).toContain('新项目默认值')

    wrapper.unmount()
  })

  it('历史版本为空时阻断保存，偏好保存接口异常时提示错误', async () => {
    const setup = makeSetup()
    const wrapper = mount(PreferencesForm, {
      props: { setup },
      global: { plugins: [pinia] },
    })
    await wrapper.findComponent(NInputNumber).vm.$emit('update:value', null)
    await findButton(wrapper, '保存偏好')!.trigger('click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请填写数据目录和历史版本保留数量')
    expect(api.put).not.toHaveBeenCalled()

    await wrapper.findComponent(NInputNumber).vm.$emit('update:value', 5)
    vi.mocked(api.put).mockRejectedValueOnce(new Error('save failed'))
    await findButton(wrapper, '保存偏好')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.emitted('done')).toBeUndefined()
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

  it('激活时加载偏好，保存后派发 rt:preferences 事件并刷新', async () => {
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
      global: { plugins: [createPinia()] },
    })
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/preferences')
    expect(wrapper.findComponent(PreferencesForm).exists()).toBe(true)

    await findButton(wrapper, '保存偏好')!.trigger('click')
    await flushPromises()
    expect(eventSpy).toHaveBeenCalledTimes(1)
    expect((eventSpy.mock.calls[0][0] as CustomEvent<boolean>).detail).toBe(true)
    window.removeEventListener('rt:preferences', eventSpy)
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
