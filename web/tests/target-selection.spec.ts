import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { KeepAlive, h, nextTick, reactive } from 'vue'
import { NConfigProvider, NMessageProvider, NRadioGroup, NSelect, zhCN } from 'naive-ui'
import { flushPromises, mount } from '@vue/test-utils'
import ProjectsPage from '../src/pages/ProjectsPage.vue'
import ProjectLanguagePanel from '../src/components/ProjectLanguagePanel.vue'
import ExportPage from '../src/pages/ExportPage.vue'
import { api } from '../src/api/client'
import { useJobsStore } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'
import type { ProjectItem } from '../src/stores/projects'
import {
  defaultModeLabel,
  disabledReasons,
  isZhHansTarget,
  modeHint,
  type LanguageSwitchInfo,
  type TranslationTarget,
} from '../src/lib/languageSwitch'

const warning = vi.fn()
const push = vi.fn()
const replace = vi.fn()
const route = reactive<{ path: string; query: Record<string, string> }>({ path: '/projects', query: {} })

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ push, replace }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}</header>' },
}))
vi.mock('../src/components/UpdateReportDialog.vue', () => ({
  default: { props: ['show', 'projectName'], template: '<div v-if="show" />' },
}))
vi.mock('../src/components/MarkupIssuesDialog.vue', () => ({
  default: { props: ['show'], template: '<div v-if="show" />' },
}))
vi.mock('../src/components/OverrideConflictsDialog.vue', () => ({
  default: { props: ['show'], template: '<div v-if="show" />' },
}))
vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    del: vi.fn(),
    postFormProgress: vi.fn(),
  },
  isUploadCancelled: vi.fn((e: unknown) => (e as { code?: string })?.code === 'UPLOAD_CANCELLED'),
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/api/native', () => ({
  nativeReady: vi.fn(async () => false),
  pickDirectory: vi.fn(async () => ''),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('../src/composables/pageActivation', async () => {
  const { ref } = await import('vue')
  return { usePageActivation: () => ({ isActive: ref(true) }) }
})
vi.mock('naive-ui', async importOriginal => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => ({ warning }),
}))

const TARGETS: TranslationTarget[] = [
  { locale: 'zh-Hans', name: '简体中文', native: '简体中文', layer: 'chinese', directory: 'chinese', rtl: false },
  { locale: 'zh-Hant', name: '繁体中文', native: '繁體中文', layer: 'tchinese', directory: 'tchinese', rtl: false },
  { locale: 'ja', name: '日语', native: '日本語', layer: 'japanese', directory: 'japanese', rtl: false },
  { locale: 'ar', name: '阿拉伯语', native: 'العربية', layer: 'arabic', directory: 'arabic', rtl: true },
]

const validBackup = {
  id: 'bk-ja',
  name: 'Demo',
  version: '1.0',
  size: 1024,
  created: '2026-01-01T00:00:00',
  folder: 'D:/bk',
  current: [],
  history: [],
  missing: false,
  verified: true,
}

type ProjectWithTarget = ProjectItem & { target?: TranslationTarget }

const projJa: ProjectWithTarget = {
  name: 'ja-game',
  game_dir: 'D:/games/ja',
  total_dialogues: 10,
  translated_dialogues: 5,
  total_strings: 2,
  translated_strings: 1,
  updated_at: '2026-01-01',
  progress_percent: 50,
  progress_text: '6/12',
  is_current: false,
  sdk_version: '8.3.0',
  sdk_exact: true,
  target: TARGETS[2],
}

function clickBodyButton(label: string) {
  const btn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === label)
  if (!btn) throw new Error(`Button not found: ${label}`)
  btn.click()
}

function setBodyInput(placeholderSub: string, value: string) {
  const input = [...document.body.querySelectorAll('input')].find(i => i.placeholder.includes(placeholderSub)) as HTMLInputElement
  if (!input) throw new Error(`Input not found: ${placeholderSub}`)
  input.value = value
  input.dispatchEvent(new Event('input'))
}

function mountProjects() {
  return mount({
    setup() {
      return () => h(NConfigProvider, { locale: zhCN }, () => h(KeepAlive, null, () => h(ProjectsPage)))
    },
  }, { attachTo: document.body })
}

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
  vi.clearAllMocks()
  route.path = '/projects'
  route.query = {}
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('新建项目目标语言选择与项目列表展示', () => {
  it('加载目标语言列表、默认 zh-Hans，并展示项目列表行的 target 标签', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/projects') return [projJa]
      if (url.endsWith('/packages')) return []
      if (url === '/api/preferences') return { values: { backup: false } }
      if (url === '/api/projects/translation-targets') return { targets: TARGETS }
      return {}
    })

    const wrapper = mountProjects()
    await flushPromises()
    expect(wrapper.get('[data-testid="project-target-tag"]').text()).toContain('日语')

    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/projects/translation-targets')
    expect(document.body.textContent).toContain('译成')
    const select = wrapper.findComponent(NSelect)
    expect(select.props('filterable')).toBe(true)
    expect(select.props('value')).toBe('zh-Hans')
    wrapper.unmount()
  })

  it('目录、备份与 ZIP 建项均携带 target_locale，且上传期间禁用目标选择防重复提交', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/projects') return []
      if (url === '/api/preferences') return { values: { backup: false } }
      if (url === '/api/backups') return { folder: 'D:/bk', free: 999999, unreadable: [], items: [validBackup] }
      if (url === '/api/projects/translation-targets') return { targets: TARGETS }
      return {}
    })
    vi.mocked(api.post).mockResolvedValue({ job_id: 'job-t1' })
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    // 1. 目录建项
    const wrapper = mountProjects()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    setBodyInput('项目名称', 'dir-ja')
    setBodyInput('游戏目录', 'D:/games/dir')
    wrapper.findComponent(NSelect).vm.$emit('update:value', 'ja')
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', {
      name: 'dir-ja',
      game_dir: 'D:/games/dir',
      backup: false,
      version: '',
      target_locale: 'ja',
    })
    expect(trackSpy).toHaveBeenCalledWith('job-t1')
    wrapper.unmount()

    // 2. 备份建项
    route.query = { original: 'bk-ja' }
    const wrapper2 = mountProjects()
    await flushPromises()
    setBodyInput('项目名称', 'bk-ar')
    wrapper2.findComponent(NSelect).vm.$emit('update:value', 'ar')
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', {
      name: 'bk-ar',
      backup_id: 'bk-ja',
      target_locale: 'ar',
    })
    wrapper2.unmount()

    // 3. ZIP 建项 + 上传中禁用
    let rejectUpload!: (e: unknown) => void
    let capturedForm: FormData | undefined
    vi.mocked(api.postFormProgress).mockImplementationOnce((_url, form) => {
      capturedForm = form
      return {
        abort: vi.fn(),
        promise: new Promise((_r, reject) => { rejectUpload = reject }),
      }
    })
    const wrapper3 = mountProjects()
    await flushPromises()
    await wrapper3.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    setBodyInput('项目名称', 'zip-hant')
    wrapper3.findComponent(NSelect).vm.$emit('update:value', 'zh-Hant')
    wrapper3.findAllComponents(NRadioGroup)[0].vm.$emit('update:value', 'zip')
    await flushPromises()
    wrapper3.findComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['z'], 'g.zip'))
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(capturedForm?.get('target_locale')).toBe('zh-Hant')
    expect(wrapper3.findComponent(NSelect).props('disabled')).toBe(true)
    rejectUpload({ code: 'UPLOAD_CANCELLED' })
    await flushPromises()
    wrapper3.unmount()
  })

  it('目录请求失败时展示默认语言提示，不发送建项请求', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/projects') return []
      if (url === '/api/preferences') return { values: { backup: false } }
      if (url === '/api/projects/translation-targets') throw new Error('offline')
      return {}
    })
    const wrapper = mountProjects()
    await flushPromises()
    clickBodyButton('新建项目')
    await flushPromises()
    expect(document.body.textContent).toContain('无法加载目标语言列表')
    expect(api.post).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('忽略过期的目标语言列表响应', async () => {
    let resolveFirst!: (v: unknown) => void
    let resolveSecond!: (v: unknown) => void
    let callCount = 0
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/projects') return []
      if (url === '/api/preferences') return { values: { backup: false } }
      if (url === '/api/projects/translation-targets') {
        callCount += 1
        if (callCount === 1) return new Promise(r => { resolveFirst = r })
        return new Promise(r => { resolveSecond = r })
      }
      return {}
    })

    const wrapper = mountProjects()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    clickBodyButton('取消')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()

    resolveSecond({ targets: [TARGETS[2]] })
    await flushPromises()
    resolveFirst({ targets: [TARGETS[3]] })
    await flushPromises()

    const options = wrapper.findComponent(NSelect).props('options') as Array<{ value: string }>
    expect(options.map(o => o.value)).toEqual(['ja'])
    wrapper.unmount()
  })
})

describe('ProjectLanguagePanel 只读目标语言展示', () => {
  it('核对旧层后锁定目标，重复点击只提交一次', async () => {
    useSessionStore().currentProject = 'old'
    let confirmed = false
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/projects/translation-targets') return { targets: TARGETS }
      if (url === '/api/current/names/language') return {
        tl_target_language: 'fan',
        target: confirmed ? TARGETS[2] : { name: '待核对', needs_review: true, can_confirm: true },
      }
      return {}
    })
    vi.mocked(api.post).mockImplementationOnce(async () => {
      confirmed = true
      return TARGETS[2]
    })
    const wrapper = mount(() => h(NMessageProvider, null, {
      default: () => h(ProjectLanguagePanel),
    }), { attachTo: document.body })
    await flushPromises()
    clickBodyButton('核对旧译本')
    await flushPromises()
    const select = wrapper.get('[data-testid="language-target"]').getComponent(NSelect)
    select.vm.$emit('update:value', 'ja')
    await nextTick()
    clickBodyButton('确认并固定')
    clickBodyButton('确认并固定')
    await flushPromises()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/api/current/names/language/confirm-target', {
      project: 'old', layer: 'fan', locale: 'ja',
    })
    const panel = wrapper.get('[data-testid="language-target"]')
    expect(panel.text()).toContain('日语')
    expect(panel.text()).not.toContain('确认并固定')
    wrapper.unmount()
  })

  it('非简中目标与原文、写入层分开展示且不显示默认中文', async () => {
    useSessionStore().currentProject = 'ar-demo'
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') {
        return {
          mode: 'auto',
          project_language: 'en',
          tl_target_language: 'arabic',
          target: TARGETS[3],
          detected: { summary: '英语原文', project: { language: 'en', confidence: 'high' } },
          supported_languages: [{ code: 'en', name_zh: '英语' }],
        }
      }
      if (url === '/api/current/names/layers') {
        return {
          db_summary: {
            target_language: 'arabic',
            has_multiple_layers: false,
            layers: [{ tl_language: 'arabic', is_active_layer: true, total: 5, translated: 2, dialogue_count: 4, ui_count: 1 }],
          },
          archive_batches: [],
        }
      }
      return {}
    })

    const wrapper = mount(() => h(NMessageProvider, null, {
      default: () => h(ProjectLanguagePanel),
    }), { attachTo: document.body })
    await flushPromises()
    await nextTick()
    await flushPromises()

    const targetText = document.body.querySelector('[data-testid="language-target"]')?.textContent || ''
    const layerText = document.body.querySelector('[data-testid="language-write-layer"]')?.textContent || ''
    expect(targetText).toContain('阿拉伯语')
    expect(targetText).toContain('ar')
    expect(targetText).toContain('RTL')
    expect(targetText).toContain('只读')
    expect(targetText).not.toContain('简体中文')
    expect(targetText).not.toContain('默认中文')
    expect(targetText).not.toContain('arabic')
    expect(layerText).toContain('arabic')
    expect(layerText).toContain('目录 arabic')
    wrapper.unmount()
  })
})

describe('ExportPage 与 languageSwitch 非简中文案', () => {
  it('非简中目标使用对应语言名，不显示默认中文', async () => {
    const jaInfo: LanguageSwitchInfo = {
      language_inline_available: false,
      language_native_switch: true,
      target: TARGETS[2],
    }
    expect(isZhHansTarget(jaInfo)).toBe(false)
    expect(defaultModeLabel(jaInfo)).toBe('默认日语')
    expect(modeHint('default', jaInfo)).toContain('启动即日语')
    expect(modeHint('default', jaInfo)).not.toContain('中文')
    expect(disabledReasons(jaInfo)[0]).toContain('默认日语不可用')

    useSessionStore().currentProject = 'ja-demo'
    vi.mocked(api.get).mockResolvedValueOnce({
      dialogue: { total: 4, translated: 4 },
      ui: { total: 2, translated: 2 },
      names: { total: 1, translated: 1 },
      total: 7,
      translated: 7,
      percent: 100,
      markup_issues: { count: 1, samples: [{ kind: 'dialogue', original: 'Hi [p]', translation: 'こんにちは', reason: 'missing' }] },
      override_conflicts: { count: 0, samples: [] },
      exports_dir: 'D:/exports',
      has_shell: false,
      legacy_no_backup: false,
      language_inline_available: true,
      language_native_switch: false,
      target: TARGETS[2],
    })

    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    expect(wrapper.text()).toContain('默认日语')
    expect(wrapper.text()).not.toContain('默认中文')
    expect(wrapper.text()).toContain('保留原文')
    expect(wrapper.text()).not.toContain('保留英文原文')
    wrapper.unmount()
  })
})
