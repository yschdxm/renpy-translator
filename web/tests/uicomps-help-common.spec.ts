import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NMessageProvider } from 'naive-ui'
import { pageHelp } from '../src/helpContent'
import PageHelp from '../src/components/PageHelp.vue'
import PageHeader from '../src/components/PageHeader.vue'
import CodeSnippet from '../src/components/CodeSnippet.vue'
import ContextHint from '../src/components/ContextHint.vue'
import BackupChoice from '../src/components/BackupChoice.vue'
import FileDropSelect from '../src/components/FileDropSelect.vue'
import LogSettings from '../src/components/LogSettings.vue'
import PreferencesForm from '../src/components/PreferencesForm.vue'
import type { Setup } from '../src/composables/preferences'

const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  put: vi.fn(),
  copyWithFeedback: vi.fn(),
  toastError: vi.fn(),
}))

const nativeMocks = vi.hoisted(() => ({
  nativeReady: vi.fn(),
  openFolder: vi.fn(),
  isGui: vi.fn(),
  pickDirectory: vi.fn(),
}))

vi.mock('../src/helpContent', () => ({
  pageHelp: vi.fn((num: string) => {
    if (num === '1') return { title: '1. 快速开始', html: '<p>打开项目后点击 <strong>开始翻译</strong></p>' }
    if (num === '2') return { title: '2. 导出说明', html: '<p>导出前先运行标记检查。</p>' }
    return null
  }),
}))

vi.mock('../src/api/client', async () => {
  const actual = await vi.importActual<typeof import('../src/api/client')>('../src/api/client')
  return {
    ...actual,
    api: {
      ...actual.api,
      get: apiMocks.get,
      post: apiMocks.post,
      put: apiMocks.put,
    },
    copyWithFeedback: apiMocks.copyWithFeedback,
    toastError: apiMocks.toastError,
  }
})

vi.mock('../src/api/native', () => ({
  nativeReady: nativeMocks.nativeReady,
  openFolder: nativeMocks.openFolder,
  isGui: nativeMocks.isGui,
  pickDirectory: nativeMocks.pickDirectory,
}))

vi.mock('../src/pages/SettingsPage.vue', () => {
  const comp = defineComponent({
    name: 'SettingsPage',
    emits: ['saved'],
    setup(_, { expose, emit }) {
      const openCreate = vi.fn(() => emit('saved'))
      expose({ openCreate })
      return () => h('div', { class: 'mock-settings-page' }, 'MOCK_MODEL_SETTINGS')
    },
  })
  return {
    __esModule: true,
    __isTeleport: false,
    __isKeepAlive: false,
    __isSuspense: false,
    name: 'SettingsPage',
    default: comp,
  }
})

function mountInMessage(comp: any, props: Record<string, any>) {
  const Host = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(comp, props),
      })
    },
  })
  return mount(Host, { attachTo: document.body })
}

function clickButton(label: string, exact = true) {
  const btn = Array.from(document.body.querySelectorAll('button')).find((b) => {
    const t = b.textContent?.trim() || ''
    return exact ? t === label : t.includes(label)
  })
  if (!btn) throw new Error(`Button not found: ${label}`)
  btn.click()
  return btn
}

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
  apiMocks.get.mockReset()
  apiMocks.post.mockReset()
  apiMocks.put.mockReset()
  apiMocks.copyWithFeedback.mockReset()
  apiMocks.toastError.mockReset()
  nativeMocks.nativeReady.mockReset()
  nativeMocks.openFolder.mockReset()
  nativeMocks.isGui.mockReset()
  nativeMocks.pickDirectory.mockReset()
  nativeMocks.isGui.mockReturnValue(false)
  document.body.innerHTML = ''
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('PageHelp', () => {
  it('retries a failed manual load and ignores a late response for the previous page', async () => {
    let resolveOld!: (value: { title: string; html: string }) => void
    vi.mocked(pageHelp)
      .mockReturnValueOnce(new Promise(resolve => { resolveOld = resolve }))
      .mockRejectedValueOnce(new Error('offline'))
    const w = mount(PageHelp, { props: { section: '1' }, attachTo: document.body })
    try {
      await w.get('button').trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('加载中…')
      await w.setProps({ section: '2' })
      await flushPromises()
      clickButton('重试')
      await flushPromises()
      expect(document.body.textContent).toContain('导出前先运行标记检查。')
      resolveOld({ title: '旧页', html: '<p>旧内容</p>' })
      await flushPromises()
      expect(document.body.textContent).not.toContain('旧内容')
      expect(document.body.textContent).toContain('2. 导出说明')
    } finally {
      w.unmount()
    }
  })

  it('renders multiple manual sections and falls back when section is missing', async () => {
    const w = mount(PageHelp, { props: { section: '1,2' }, attachTo: document.body })
    w.find('button').trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('1. 快速开始')
    expect(document.body.textContent).toContain('2. 导出说明')
    w.unmount()

    document.body.innerHTML = ''
    const wMissing = mount(PageHelp, { props: { section: '99999' }, attachTo: document.body })
    wMissing.find('button').trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('暂无本页说明')
    wMissing.unmount()
  })
})

describe('PageHeader', () => {
  it('renders title, subtitle, optional PageHelp and actions slot', () => {
    const w = mount(PageHeader, {
      props: { title: '对话翻译', subtitle: '项目 A', helpSection: '1' },
      slots: { actions: '<button class="act-btn">导出</button>' },
    })
    expect(w.text()).toContain('对话翻译')
    expect(w.text()).toContain('项目 A')
    expect(w.find('.act-btn').exists()).toBe(true)
    expect(w.findComponent(PageHelp).exists()).toBe(true)
    w.unmount()

    const wSimple = mount(PageHeader, { props: { title: '简洁标题' } })
    expect(wSimple.find('.page-header__subtitle').exists()).toBe(false)
    expect(wSimple.findComponent(PageHelp).exists()).toBe(false)
    wSimple.unmount()
  })
})

describe('CodeSnippet', () => {
  it('loads snippet lines with target highlight and renders error on failure', async () => {
    apiMocks.get.mockResolvedValueOnce({
      lines: [
        { no: 9, text: 'label start:', is_target: false },
        { no: 10, text: 'text "Hello"', is_target: true },
      ],
    })
    const w = mount(CodeSnippet, {
      props: { file: 'game/script.rpy', line: 10, literal: '"Hello"' },
    })
    await flushPromises()
    expect(w.find('.code-snippet__line--target').exists()).toBe(true)
    expect(w.text()).toContain('10')
    expect(w.html()).toContain('code-snippet__mark')
    w.unmount()

    apiMocks.get.mockRejectedValueOnce(new Error('文件不存在'))
    const wErr = mount(CodeSnippet, {
      props: { file: 'missing.rpy', line: 1, literal: '' },
    })
    await flushPromises()
    expect(wErr.find('.rt-error').text()).toContain('文件不存在')
    wErr.unmount()
  })
})

describe('ContextHint', () => {
  it('shows hint until dismissed and remembers dismissal in localStorage', async () => {
    const key = 'rt.hint.test'
    const w1 = mount(ContextHint, { props: { text: '先配置模型', storageKey: key } })
    expect(w1.text()).toContain('先配置模型')
    w1.find('button').trigger('click')
    await flushPromises()
    expect(localStorage.getItem(key)).toBe('1')
    expect(w1.text()).not.toContain('先配置模型')
    w1.unmount()

    const w2 = mount(ContextHint, { props: { text: '先配置模型', storageKey: key } })
    expect(w2.text()).not.toContain('先配置模型')
    w2.unmount()
  })
})

describe('BackupChoice', () => {
  it('handles loading, existing original, backup disabled, zip estimate and fallback estimate', async () => {
    const wLoad = mount(BackupChoice, {
      props: { loading: true, estimate: '', backup: true, version: '' },
    })
    expect(wLoad.text()).toContain('正在读取备份设置')
    wLoad.unmount()

    const wOrig = mount(BackupChoice, {
      props: {
        loading: false,
        estimate: '',
        original: { name: 'game.zip', version: 'v1.0', size: 2048 } as any,
        backup: true,
        version: '',
      },
    })
    expect(wOrig.text()).toContain('game.zip')
    expect(wOrig.text()).toContain('v1.0')
    wOrig.unmount()

    const wNoBackup = mount(BackupChoice, {
      props: { loading: false, estimate: '约 10MB', backup: false, version: '' },
    })
    expect(wNoBackup.text()).toContain('请自行保留原游戏')
    wNoBackup.unmount()

    const fakeZip = new File(['abc'], 'demo.zip', { type: 'application/zip' })
    const wZip = mount(BackupChoice, {
      props: { loading: false, estimate: '', zip: fakeZip, backup: true, version: 'v2' },
    })
    expect(wZip.text()).toContain('ZIP 大小')
    wZip.unmount()

    const wEst = mount(BackupChoice, {
      props: { loading: false, estimate: '约 50MB', backup: true, version: '' },
    })
    expect(wEst.text()).toContain('约 50MB')
    wEst.unmount()
  })
})

describe('FileDropSelect', () => {
  it('displays placeholder or selected file name and emits update:modelValue', async () => {
    const updates: Array<File | null> = []
    const w = mount(FileDropSelect, {
      props: {
        modelValue: null,
        placeholder: '拖入 ZIP 文件',
        'onUpdate:modelValue': (f: File | null) => updates.push(f),
      },
    })
    expect(w.text()).toContain('拖入 ZIP 文件')

    const file = new File(['zip'], 'pack.zip')
    const upload = w.findComponent({ name: 'Upload' })
    upload.vm.$emit('change', { fileList: [{ file }] })
    expect(updates[0]).toBe(file)
    upload.vm.$emit('change', { fileList: [] })
    expect(updates[1]).toBeNull()

    await w.setProps({ modelValue: file })
    expect(w.text()).toContain('pack.zip')
    w.unmount()
  })
})

describe('LogSettings', () => {
  it('loads status, toggles verbose in production, reveals folder natively or copies path', async () => {
    apiMocks.get.mockResolvedValueOnce({
      production: true,
      verbose: false,
      path: 'C:\\logs',
      warning: 'disk full',
    })
    nativeMocks.nativeReady.mockResolvedValueOnce(true)
    nativeMocks.openFolder.mockResolvedValueOnce(undefined)

    const w = mountInMessage(LogSettings, {})
    await flushPromises()
    expect(w.text()).toContain('日志写入异常（disk full）')
    expect(w.text()).toContain('C:\\logs')
    expect(w.text()).toContain('临时详细日志')

    // Native open folder
    clickButton('打开或复制目录')
    await flushPromises()
    expect(nativeMocks.openFolder).toHaveBeenCalledWith('C:\\logs')

    // Browser copy fallback
    nativeMocks.nativeReady.mockResolvedValueOnce(false)
    clickButton('打开或复制目录')
    await flushPromises()
    expect(apiMocks.copyWithFeedback).toHaveBeenCalledWith(expect.anything(), 'C:\\logs')

    // Toggle verbose switch
    apiMocks.put.mockResolvedValueOnce({
      production: true,
      verbose: true,
      path: 'C:\\logs',
      warning: '',
    })
    const sw = w.findComponent({ name: 'Switch' })
    sw.vm.$emit('update:value', true)
    await flushPromises()
    expect(apiMocks.put).toHaveBeenCalledWith('/api/logs/verbose?enabled=true')

    // Error on reveal
    nativeMocks.nativeReady.mockRejectedValueOnce(new Error('native err'))
    clickButton('打开或复制目录')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()
    w.unmount()
  })

  it('shows dev mode message when not production', async () => {
    apiMocks.get.mockResolvedValueOnce({
      production: false,
      verbose: true,
      path: '',
      warning: '',
    })
    const w = mountInMessage(LogSettings, {})
    await flushPromises()
    expect(w.text()).toContain('开发环境已启用详细日志')
    expect(w.text()).toContain('当前没有可写目录')
    w.unmount()
  })
})

describe('PreferencesForm', () => {
  function makeSetup(overrides: Partial<Setup> = {}): Setup {
    return {
      existing: false,
      home: 'C:\\data',
      default_dir: 'C:\\data\\backups',
      presets: {
        deep: { style_guide: true },
        light: { style_guide: true },
        bulk: { style_guide: false },
      } as any,
      values: {
        preset: 'light',
        flags: {
          glossary: true,
          names: true,
          context: true,
          style_guide: true,
          character_profile: 'full',
        },
        keep_names: false,
        style: '',
        backup: true,
        directory: '',
        history: 3,
        auto_check: true,
      } as any,
      ...overrides,
    }
  }

  it('runs welcome -> wizard steps -> skip -> save and keep existing', async () => {
    const done = vi.fn()
    const w = mountInMessage(PreferencesForm, {
      setup: makeSetup({ existing: true }),
      initial: true,
      onDone: done,
    })
    await flushPromises()
    expect(document.body.textContent).toContain('欢迎回来')

    // Keep existing fails then succeeds
    apiMocks.post.mockRejectedValueOnce(new Error('keep err'))
    clickButton('保留原配置')
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    apiMocks.post.mockResolvedValueOnce({})
    clickButton('保留原配置')
    await flushPromises()
    expect(done).toHaveBeenCalledWith(true)

    // Enter wizard
    clickButton('进入设置向导')
    await flushPromises()
    expect(document.body.textContent).toContain('初始设置 · 翻译偏好')

    // Step 0 -> skip -> Step 1
    clickButton('跳过此步')
    await flushPromises()
    expect(document.body.textContent).toContain('初始设置 · 存储与备份')

    // Step 1 -> skip -> Step 2
    clickButton('跳过此步')
    await flushPromises()
    expect(document.body.textContent).toContain('初始设置 · 软件偏好')

    // External auto-check event updates value
    window.dispatchEvent(new CustomEvent('rt:auto-check', { detail: false }))
    await flushPromises()

    // Step 2 -> skip -> Step 3 (model settings)
    clickButton('跳过此步')
    await flushPromises()
    expect(document.body.textContent).toContain('MOCK_MODEL_SETTINGS')

    // Step 3 -> next -> Step 4 (summary)
    clickButton('下一步')
    await flushPromises()
    expect(document.body.textContent).toContain('初始设置 · 确认设置')
    expect(document.body.textContent).toContain('完成设置')

    // Go back one step
    clickButton('上一步')
    await flushPromises()
    expect(document.body.textContent).toContain('初始设置 · 模型配置')
    clickButton('下一步')
    await flushPromises()

    // Save preferences
    apiMocks.put.mockResolvedValueOnce({})
    clickButton('完成设置')
    await flushPromises()
    expect(apiMocks.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({ preset: 'light' }))
    expect(done).toHaveBeenCalledTimes(2)
    w.unmount()
  })

  it('supports custom preset, GUI directory browse, migration confirm modal and migration error', async () => {
    nativeMocks.isGui.mockReturnValue(true)
    nativeMocks.pickDirectory
      .mockResolvedValueOnce('D:\\new-data')
      .mockResolvedValueOnce('E:\\backups')
    const done = vi.fn()
    const w = mountInMessage(PreferencesForm, {
      setup: makeSetup({ existing: false }),
      initial: false,
      onDone: done,
    })
    await flushPromises()
    expect(document.body.textContent).toContain('新项目默认值')

    // Switch preset to custom
    const mode = w.findAll('label').find(l => l.text().startsWith('翻译模式'))!
    mode.getComponent({ name: 'Select' }).vm.$emit('update:value', 'custom')
    await flushPromises()
    expect(w.text()).toContain('人物特征')

    // Browse data directory & backup directory
    const browseBtns = Array.from(w.element.querySelectorAll('button'))
      .filter((b) => b.textContent?.trim() === '浏览')
    browseBtns[0].click()
    await flushPromises()
    browseBtns[1].click()
    await flushPromises()
    expect(w.text()).toContain('更改数据目录需确认迁移')

    // Only explicit migration opens the confirmation dialog.
    clickButton('迁移数据目录')
    await flushPromises()
    expect(document.body.textContent).toContain('迁移数据目录？')

    // Confirm migration, simulate data-dir API failure
    apiMocks.put
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error('move failed'))
    clickButton('保存并迁移')
    await flushPromises()
    expect(apiMocks.put).toHaveBeenCalledWith('/api/settings/data-dir', { path: 'D:\\new-data' })
    expect(apiMocks.toastError).toHaveBeenCalled()
    expect(done).toHaveBeenCalled()

    expect(apiMocks.put).toHaveBeenCalledWith('/api/preferences', expect.objectContaining({
      preset: 'custom', directory: 'E:\\backups',
    }))
    expect(w.text()).toContain('迁移数据目录')

    w.unmount()
  })
})
