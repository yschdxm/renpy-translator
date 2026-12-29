import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import {
  NButton, NConfigProvider, NDialogProvider, NDropdown, NMenu, NMessageProvider, NModal, NSwitch,
} from 'naive-ui'
import AppInner from '../src/AppInner.vue'
import { useSessionStore } from '../src/stores/session'
import { useProjectsStore } from '../src/stores/projects'
import { useJobsStore } from '../src/stores/jobs'
import { useUploadsStore } from '../src/stores/uploads'
import { useThemeStore } from '../src/theme/theme'
import { api } from '../src/api/client'
import * as nativeApi from '../src/api/native'
import * as pageScroll from '../src/composables/usePageScroll'

class FakeEventSource extends EventTarget {
  static instances: FakeEventSource[] = []
  url: string
  closed = false

  constructor(url: string) {
    super()
    this.url = url
    FakeEventSource.instances.push(this)
  }

  close() {
    this.closed = true
  }

  emit(kind: string, data: unknown) {
    this.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }))
  }
}

const PageStub = defineComponent({
  name: 'PageStub',
  props: { label: { type: String, default: 'page' } },
  setup(props) {
    return () => h('div', { class: 'page-stub' }, props.label)
  },
})

function makeRouter(initialPath = '/overview') {
  const routes = [
    { path: '/', redirect: '/overview' },
    { path: '/overview', component: PageStub, props: { label: 'overview' } },
    { path: '/project-language', component: PageStub, props: { label: 'project-language' } },
    { path: '/projects', component: PageStub, props: { label: 'projects' } },
    { path: '/names', component: PageStub, props: { label: 'names' } },
    { path: '/strings', component: PageStub, props: { label: 'strings' } },
    { path: '/dialogue', component: PageStub, props: { label: 'dialogue' } },
    { path: '/glossary', component: PageStub, props: { label: 'glossary' } },
    { path: '/font-config', component: PageStub, props: { label: 'font-config' } },
    { path: '/export', component: PageStub, props: { label: 'export' } },
    { path: '/schedule', component: PageStub, props: { label: 'schedule' } },
    { path: '/story-graph', component: PageStub, props: { label: 'story-graph' } },
    { path: '/relations', component: PageStub, props: { label: 'relations' } },
    { path: '/preferences', component: PageStub, props: { label: 'preferences' } },
    { path: '/backups', component: PageStub, props: { label: 'backups' } },
    { path: '/settings', component: PageStub, props: { label: 'settings' } },
    { path: '/paths', component: PageStub, props: { label: 'paths' } },
    { path: '/fonts', component: PageStub, props: { label: 'fonts' } },
    { path: '/mcp-access', component: PageStub, props: { label: 'mcp-access' } },
    { path: '/prompts', component: PageStub, props: { label: 'prompts' } },
    { path: '/diagnostics', component: PageStub, props: { label: 'diagnostics' } },
    { path: '/sponsor', component: PageStub, props: { label: 'sponsor' } },
  ]
  const router = createRouter({ history: createMemoryHistory(), routes })
  void router.push(initialPath)
  return router
}

const JobsDrawerStub = defineComponent({
  name: 'JobsDrawer',
  props: { show: { type: Boolean, default: false } },
  emits: ['update:show'],
  setup(props) {
    return () => props.show ? h('div', { class: 'jobs-drawer-stub' }, 'drawer-open') : null
  },
})

const JobProgressDialogStub = defineComponent({
  name: 'JobProgressDialog',
  props: { job: { type: Object, required: true } },
  setup(props, { slots }) {
    return () => h('div', { class: 'job-dialog-stub', 'data-job': props.job.id }, [
      slots.question?.({ question: props.job.question }),
    ])
  },
})

const PreferencesFormStub = defineComponent({
  name: 'PreferencesForm',
  props: { setup: Object, initial: Boolean },
  emits: ['done'],
  setup(_props, { emit }) {
    return () => h('div', { class: 'prefs-form-stub' }, [
      h('button', { class: 'finish-setup-on', onClick: () => emit('done', true) }, '完成并开启检查'),
      h('button', { class: 'finish-setup-off', onClick: () => emit('done', false) }, '完成不检查'),
    ])
  },
})

const SetupChecklistStub = defineComponent({
  name: 'SetupChecklist',
  props: { items: Array, currentKey: String, browse: Boolean, currentCta: String, dismissLabel: String },
  emits: ['action', 'dismiss'],
  setup(_props, { emit }) {
    return () => h('div', { class: 'guide-stub' }, [
      h('button', { class: 'guide-go-names', onClick: () => emit('action', 'names') }, '去人名'),
      h('button', { class: 'guide-dismiss', onClick: () => emit('dismiss') }, '关闭引导'),
    ])
  },
})

interface MountOpts {
  path?: string
  sessionData?: Record<string, unknown>
  projectsData?: unknown[]
  jobsData?: unknown[]
  prefsData?: Record<string, unknown> | Error
  healthData?: Record<string, unknown>
  changelogShown?: string
  updateInfo?: Record<string, unknown>
}

function defaultFetchMock(opts: MountOpts) {
  return vi.fn(async (url: string) => {
    if (url === '/api/health') {
      return new Response(JSON.stringify(opts.healthData ?? { version: '0.5.16' }), { status: 200 })
    }
    return new Response(JSON.stringify({}), { status: 200 })
  })
}

function mockApiRoutes(opts: MountOpts) {
  const getSpy = vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/api/session') {
      return opts.sessionData ?? {
        current_project: '',
        has_translator: false,
        stats: {},
        interrupted_jobs: 0,
        project_version: '',
        project_update_needed: false,
      }
    }
    if (url === '/api/projects') {
      return opts.projectsData ?? []
    }
    if (url === '/api/jobs?active=1') {
      return opts.jobsData ?? []
    }
    if (url === '/api/preferences') {
      if (opts.prefsData instanceof Error) throw opts.prefsData
      return opts.prefsData ?? { completed: true, existing: true, values: { auto_check: false } }
    }
    if (url === '/api/updates/changelog-shown') {
      return { version: opts.changelogShown ?? '0.5.16' }
    }
    if (url === '/api/updates/check') {
      return opts.updateInfo ?? { current: '0.5.16', latest: '0.5.16', has_update: false, url: '', notes: '' }
    }
    if (url.endsWith('/packages')) return [{ id: 'pkg-1' }]
    return {}
  })
  const putSpy = vi.spyOn(api, 'put').mockResolvedValue({})
  const postSpy = vi.spyOn(api, 'post').mockResolvedValue({})
  return { getSpy, putSpy, postSpy }
}

async function mountApp(opts: MountOpts = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = makeRouter(opts.path ?? '/overview')
  const fetchMock = defaultFetchMock(opts)
  vi.stubGlobal('fetch', fetchMock)
  const spies = mockApiRoutes(opts)

  const Host = defineComponent({
    name: 'TestHost',
    setup() {
      return () => h(NConfigProvider, null, {
        default: () => h(NMessageProvider, null, {
          default: () => h(NDialogProvider, null, {
            default: () => h(AppInner),
          }),
        }),
      })
    },
  })

  const wrapper = mount(Host, {
    attachTo: document.body,
    global: {
      plugins: [pinia, router],
      stubs: {
        JobsDrawer: JobsDrawerStub,
        JobProgressDialog: JobProgressDialogStub,
        UploadProgressDialog: true,
        EmbeddedReviewDialog: true,
        PreferencesForm: PreferencesFormStub,
        SetupChecklist: SetupChecklistStub,
      },
    },
  })

  await flushPromises()
  return { wrapper, router, pinia, fetchMock, ...spies }
}

beforeEach(() => {
  FakeEventSource.instances = []
  vi.stubGlobal('EventSource', FakeEventSource)
  localStorage.clear()
  document.body.innerHTML = ''
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('AppInner 启动、导航与菜单', () => {
  it('无项目时从 /overview 分流至 /projects，折叠侧栏并持久化至 localStorage', async () => {
    const { wrapper, router } = await mountApp({
      path: '/overview',
      healthData: { version: '0.5.16' },
      changelogShown: '',
    })

    expect(router.currentRoute.value.path).toBe('/projects')
    const menu = wrapper.getComponent(NMenu)
    const optionKeys = (menu.props('options') as { key: string; children?: { key: string }[] }[])
      .flatMap((g) => (g.children ?? []).map((c) => c.key))
    expect(optionKeys).toContain('/projects')
    expect(optionKeys).not.toContain('/overview')
    expect(optionKeys).not.toContain('/project-language')
    expect(optionKeys).not.toContain('/story-graph')
    expect(wrapper.text()).toContain('就绪')

    // 折叠与展开侧栏
    await wrapper.get('.sider-toggle').trigger('click')
    await flushPromises()
    expect(wrapper.get('.app-shell').classes()).toContain('app-shell--collapsed')
    expect(localStorage.getItem('rt.sider.collapsed')).toBe('1')
    expect(wrapper.get('.sider-toggle').attributes('title')).toBe('展开侧栏')

    await wrapper.get('.sider-toggle').trigger('click')
    await flushPromises()
    expect(wrapper.get('.app-shell').classes()).not.toContain('app-shell--collapsed')
    expect(localStorage.getItem('rt.sider.collapsed')).toBe('0')

    wrapper.unmount()
  })

  it('有项目时展示完整菜单、进度筹码、未配置提示和中断任务计数，支持路由滚动记录', async () => {
    const scrollSpy = vi.spyOn(pageScroll, 'recordActiveScrollPosition')
    const { wrapper, router } = await mountApp({
      path: '/overview',
      sessionData: {
        current_project: 'alpha',
        has_translator: false,
        stats: {
          dialogue: { total: 100, translated: 25, untranslated: 75 },
          ui: { total: 20, translated: 10, untranslated: 10 },
          names: { total: 8, translated: 4, untranslated: 4 },
        },
        interrupted_jobs: 2,
        project_version: 'v1',
        project_update_needed: false,
      },
      projectsData: [
        { name: 'alpha', game_dir: 'D:/a', total_dialogues: 100, translated_dialogues: 25 },
        { name: 'beta', game_dir: 'D:/b', total_dialogues: 50, translated_dialogues: 0 },
      ],
    })

    expect(wrapper.text()).toContain('alpha')
    expect(wrapper.text()).toContain('对话')
    expect(wrapper.text()).toContain('25/100')
    expect(wrapper.text()).toContain('字符串')
    expect(wrapper.text()).toContain('10/20')
    expect(wrapper.text()).toContain('人物')
    expect(wrapper.text()).toContain('4/8')
    expect(wrapper.text()).toContain('未配置模型 · 去配置')
    expect(wrapper.text()).toContain('2 个任务被中断')

    // 点击进度筹码跳转 /dialogue 并触发离开前滚动位置记录
    await wrapper.findAll('.progress-chip')[0].trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/dialogue')
    expect(scrollSpy).toHaveBeenCalledWith('/overview')

    // 点击未配置警告标签跳转 /settings?new=1
    await wrapper.get('.header-warn').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/settings?new=1')

    // 流程组中 /project-language 紧跟在 /overview 后
    const flowGroup = (wrapper.getComponent(NMenu).props('options') as { key: string; children?: { key: string }[] }[])
      .find((g) => g.key === 'g-flow')
    const flowKeys = (flowGroup?.children ?? []).map((c) => c.key)
    expect(flowKeys.indexOf('/project-language')).toBe(flowKeys.indexOf('/overview') + 1)

    expect(flowGroup?.children).toEqual(expect.arrayContaining([
      expect.objectContaining({ key: '/strings', label: 'UI 字符串' }),
      expect.objectContaining({ key: '/glossary', label: '术语表' }),
    ]))

    // 通过左侧菜单跳转 /glossary
    wrapper.getComponent(NMenu).vm.$emit('update:value', '/glossary')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/glossary')

    wrapper.unmount()
  })

  it('首次设置向导阻断自动更新检查；完成且开启时立即检查更新', async () => {
    const { wrapper, getSpy, putSpy } = await mountApp({
      path: '/projects',
      prefsData: { completed: false, existing: false, values: { auto_check: false } },
      healthData: { version: '0.5.16' },
      updateInfo: {
        current: '0.5.16',
        latest: 'v0.6.0',
        has_update: true,
        url: 'https://example.com/release',
        notes: '新功能列表',
      },
    })

    expect(wrapper.findComponent(PreferencesFormStub).exists()).toBe(true)
    expect(getSpy).not.toHaveBeenCalledWith('/api/updates/check')
    expect(putSpy).toHaveBeenCalledWith('/api/updates/changelog-shown', { version: '0.5.16' })

    const openUrlSpy = vi.spyOn(nativeApi, 'openUrl').mockResolvedValue(undefined)
    await wrapper.getComponent(PreferencesFormStub).get('.finish-setup-on').trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(PreferencesFormStub).exists()).toBe(false)
    expect(getSpy).toHaveBeenCalledWith('/api/updates/check')
    expect(document.body.textContent).toContain('发现新版本')
    expect(document.body.textContent).toContain('新功能列表')

    // 点击「前往下载」调用 openUrl 并关闭弹窗
    const downloadBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('前往下载'))
    downloadBtn?.click()
    await flushPromises()
    expect(openUrlSpy).toHaveBeenCalledWith('https://example.com/release')

    wrapper.unmount()
  })

  it('升级后首次启动弹出当前版本更新日志，点击知道了写回版本', async () => {
    const { wrapper, putSpy } = await mountApp({
      path: '/projects',
      projectsData: [{ name: 'alpha' }],
      sessionData: {
        current_project: 'alpha',
        has_translator: true,
        stats: {},
        interrupted_jobs: 0,
        project_version: 'v1',
        project_update_needed: false,
      },
      healthData: { version: '0.5.16' },
      changelogShown: '0.5.15',
    })

    expect(document.body.textContent).toContain('更新日志 v0.5.16')
    expect(document.body.textContent).toContain('首次设置向导')

    const okBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '知道了')
    okBtn?.click()
    await flushPromises()
    expect(putSpy).toHaveBeenCalledWith('/api/updates/changelog-shown', { version: '0.5.16' })

    wrapper.unmount()
  })
})

describe('AppInner 项目切换、主题、帮助与关于弹窗', () => {
  it('项目下拉支持切换、失败回滚、新建/导入弹窗跳转、管理与关闭项目', async () => {
    const clearScroll = vi.spyOn(pageScroll, 'clearPageScrollPositions')
    const { wrapper, router, postSpy, getSpy } = await mountApp({
      path: '/overview',
      sessionData: {
        current_project: 'alpha',
        has_translator: true,
        stats: {},
        interrupted_jobs: 0,
        project_version: 'v1',
        project_update_needed: false,
      },
      projectsData: [{ name: 'alpha' }, { name: 'beta' }],
    })

    const jobsStore = useJobsStore()
    jobsStore.track('j1', { kind: 'translate', label: 't' }, false)
    jobsStore.jobs.get('j1')!.activity = {
      request_id: 'r1', attempt: 1, seq: 1, version: 1, kind: 'waiting', label: 'w', text: 'w', started_at: 1,
    }

    const projectDropdown = wrapper.findAllComponents(NDropdown)[0]

    // 切换项目成功
    postSpy.mockResolvedValueOnce({
      current_project: 'beta',
      has_translator: true,
      stats: {},
      project_version: 'v2',
      project_update_needed: false,
    })
    projectDropdown.vm.$emit('select', 'open:beta')
    await flushPromises()
    expect(useSessionStore().currentProject).toBe('beta')
    expect(clearScroll).toHaveBeenCalled()
    expect(jobsStore.jobs.get('j1')?.activity).toBeNull()

    // 切换项目失败 -> 回滚刷新 session & projects
    postSpy.mockRejectedValueOnce(new Error('数据库损坏'))
    const refreshCallsBefore = getSpy.mock.calls.filter(([u]) => u === '/api/session').length
    projectDropdown.vm.$emit('select', 'open:alpha')
    await flushPromises()
    expect(getSpy.mock.calls.filter(([u]) => u === '/api/session').length).toBe(refreshCallsBefore + 1)
    expect(document.body.textContent).toContain('数据库损坏')

    // 新建/导入/管理
    projectDropdown.vm.$emit('select', 'create')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/projects?dialog=create')

    projectDropdown.vm.$emit('select', 'import')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/projects?dialog=import')

    projectDropdown.vm.$emit('select', 'manage')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/projects')

    // 关闭项目
    postSpy.mockResolvedValueOnce({})
    projectDropdown.vm.$emit('select', 'close')
    await flushPromises()
    expect(useSessionStore().currentProject).toBe('')
    expect(useProjectsStore().list).toBeDefined()

    wrapper.unmount()
  })

  it('主题切换、新手引导、关于自动检查开关与手动检查更新', async () => {
    const { wrapper, router, putSpy, getSpy } = await mountApp({
      path: '/overview',
      sessionData: {
        current_project: 'alpha',
        has_translator: true,
        stats: {},
        interrupted_jobs: 0,
        project_version: 'v1',
        project_update_needed: false,
      },
      healthData: { version: '0.5.16' },
      updateInfo: { current: '0.5.16', latest: '0.5.16', has_update: false, url: '', notes: '' },
    })

    const dropdowns = wrapper.findAllComponents(NDropdown)
    const themeDropdown = dropdowns[1]
    const helpDropdown = dropdowns[2]

    // 主题切换
    themeDropdown.vm.$emit('select', 'dark')
    await flushPromises()
    expect(useThemeStore().mode).toBe('dark')
    themeDropdown.vm.$emit('select', 'light')
    await flushPromises()
    expect(useThemeStore().mode).toBe('light')

    // 新手引导：打开、跳转、关闭
    helpDropdown.vm.$emit('select', 'guide')
    await flushPromises()
    expect(getSpy).toHaveBeenCalledWith('/api/projects/alpha/packages')
    expect(document.body.querySelector('.guide-stub')).not.toBeNull()
    ;(document.body.querySelector('.guide-go-names') as HTMLButtonElement).click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/names')

    // 手动检查更新（已是最新）
    helpDropdown.vm.$emit('select', 'check-update')
    await flushPromises()
    expect(document.body.textContent).toContain('已是最新版本（v0.5.16）')

    // 关于弹窗 -> 切换自动检查（成功 + 失败保持原值） + 偏好事件同步
    helpDropdown.vm.$emit('select', 'about')
    await flushPromises()
    const autoSwitch = wrapper.getComponent(NSwitch)
    autoSwitch.vm.$emit('update:value', true)
    await flushPromises()
    expect(putSpy).toHaveBeenCalledWith('/api/updates/auto-check', { enabled: true })

    putSpy.mockRejectedValueOnce(new Error('save failed'))
    autoSwitch.vm.$emit('update:value', false)
    await flushPromises()
    expect(autoSwitch.props('value')).toBe(true)

    window.dispatchEvent(new CustomEvent('rt:preferences', { detail: false }))
    await flushPromises()
    expect(autoSwitch.props('value')).toBe(false)

    // 点击「支持开发」跳 /sponsor
    const sponsorBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('支持开发'))
    sponsorBtn?.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/sponsor')

    wrapper.unmount()
  })
})

describe('AppInner 任务中心、问答确认、心跳与服务状态遮罩', () => {
  it('准备窗口收起后可从状态栏恢复，重叠的创建请求全部返回后才就绪', async () => {
    const { wrapper } = await mountApp()
    const store = useJobsStore()
    const start = () => {
      let finish!: () => void
      const pending = store.prepare(() => new Promise<void>(resolve => { finish = resolve }))
      return async () => { finish(); await pending; await flushPromises() }
    }
    const button = (name: string) => Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === name)!
    const visible = () => wrapper.findAllComponents(NModal)
      .some(dialog => dialog.props('title') === '正在准备任务' && dialog.props('show'))
    const first = start()
    await flushPromises()
    expect(visible()).toBe(true)
    button('收起进度').click()
    await flushPromises()
    expect(visible()).toBe(false)
    button('任务准备中').click()
    await flushPromises()
    expect(visible()).toBe(true)
    button('收起进度').click()
    await flushPromises()
    expect(visible()).toBe(false)
    const second = start()
    await flushPromises()
    await first()
    expect(visible()).toBe(true)
    await second()
    expect(visible()).toBe(false)
    expect(wrapper.get('.app-statusbar').text()).toContain('就绪')
    wrapper.unmount()
  })

  it('状态栏按等待>运行>就绪展示，Ctrl+J 与 rt:open-jobs 控制抽屉，支持三动作和二动作确认', async () => {
    const { wrapper, postSpy } = await mountApp({ path: '/overview' })
    const jobsStore = useJobsStore()
    const uploadsStore = useUploadsStore()

    // 后台上传也计入进行中数量
    uploadsStore.tasks.set('u1', {
      id: 'u1', kind: 'create', label: '上传', pct: 0.4, status: 'uploading', error: '', dialogOpen: false,
    })
    await flushPromises()
    expect(wrapper.text()).toContain('1 进行中')

    // 运行中任务展示进度线与摘要
    jobsStore.track('run1', { kind: 'translate', label: '翻译对话', status: 'running', progress: 0.5, stage: '批次 1/2' }, false)
    await flushPromises()
    expect(wrapper.find('.app-progress').exists()).toBe(true)
    expect(wrapper.text()).toContain('翻译对话')

    // 等待确认优先级高于运行中
    jobsStore.track('wait1', {
      kind: 'project.create',
      label: '建项',
      status: 'waiting_input',
      question: {
        question_id: 'q1',
        type: 'confirm',
        payload: { title: '发现官中', body: '请选择处理方式', keep_label: '保留官中' },
      },
    }, true)
    await flushPromises()
    expect(wrapper.text()).toContain('1 个任务等待确认')

    // 三动作确认回答
    const keepBtn = wrapper.findAllComponents(NButton).find((b) => b.text().trim() === '保留官中')
    expect(keepBtn).toBeTruthy()
    await keepBtn!.trigger('click')
    await flushPromises()
    expect(postSpy).toHaveBeenCalledWith('/api/jobs/wait1/answer', {
      question_id: 'q1',
      answer: { action: 'keep' },
    })

    // 二动作确认回答
    jobsStore.track('wait2', {
      kind: 'project.delete',
      label: '删除',
      status: 'waiting_input',
      question: {
        question_id: 'q2',
        type: 'confirm',
        payload: { title: '确认删除', body: '不可撤销' },
      },
    }, true)
    await flushPromises()
    const confirmBtn = wrapper.findAllComponents(NButton).find((b) => b.text().trim() === '确认')
    await confirmBtn!.trigger('click')
    await flushPromises()
    expect(postSpy).toHaveBeenCalledWith('/api/jobs/wait2/answer', {
      question_id: 'q2',
      answer: { ok: true },
    })

    // Ctrl+J 切换抽屉；rt:open-jobs 打开抽屉
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'j', ctrlKey: true }))
    await flushPromises()
    expect(wrapper.find('.jobs-drawer-stub').exists()).toBe(true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'j', ctrlKey: true }))
    await flushPromises()
    expect(wrapper.find('.jobs-drawer-stub').exists()).toBe(false)
    window.dispatchEvent(new Event('rt:open-jobs'))
    await flushPromises()
    expect(wrapper.find('.jobs-drawer-stub').exists()).toBe(true)

    wrapper.unmount()
  })

  const local = { port: 7861, actual_port: 18001 }
  const lan = { host: '192.168.1.2', port: 7862, actual_port: 18002 }
  it.each([{ local }, { lan }, { local, lan }])('启动时合并提示改用的端口，关闭后心跳不重弹 %j', async (changes) => {
    vi.useFakeTimers()
    const writeText = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    const { wrapper, fetchMock } = await mountApp({
      healthData: { version: '0.5.16', port_changes: changes },
    })
    try {
      const text = document.body.textContent!
      expect(text).toContain('端口已更换')
      const addresses = []
      if ('local' in changes) addresses.push('http://127.0.0.1:18001')
      if ('lan' in changes) addresses.push('https://192.168.1.2:18002')
      expect(text.includes('端口 7861 不可用，已自动改用 18001。')).toBe('local' in changes)
      expect(text.includes('端口 7862 不可用，已自动改用 18002。')).toBe('lan' in changes)
      const buttons = [...document.querySelectorAll('button')]
      for (const address of addresses) expect(text).toContain(address)
      for (const copy of buttons.filter(b => b.textContent?.trim() === '复制')) copy.click()
      expect(writeText.mock.calls.map(([address]) => address)).toEqual(addresses)
      const dismiss = buttons.filter(b => b.textContent?.trim() === '知道了')
      expect(dismiss).toHaveLength(1)
      dismiss[0]!.click()
      await flushPromises()
      await vi.advanceTimersByTimeAsync(10000)
      await flushPromises()
      expect(fetchMock.mock.calls.filter(([url]) => url === '/api/health')).toHaveLength(3)
      expect(wrapper.findAllComponents(NModal)
        .some(m => m.props('title') === '端口已更换' && m.props('show'))).toBe(false)
    } finally { wrapper.unmount() }
  })

  it('远程会话不显示本机端口提示', async () => {
    const { wrapper } = await mountApp({
      sessionData: { remote: true, stats: {}, current_project: '' },
      healthData: { version: '0.5.16', port_changes: { local, lan } },
    })
    try {
      expect(document.body.textContent).not.toContain('端口已更换')
      expect(document.body.textContent).not.toContain(lan.host)
    } finally { wrapper.unmount() }
  })

  it('启动时无冲突，之后应用局域网设置引起的换端口不再触发启动提示', async () => {
    vi.useFakeTimers()
    const { wrapper, fetchMock } = await mountApp()
    try {
      expect(document.body.textContent).not.toContain('端口已更换')
      fetchMock.mockResolvedValueOnce(Response.json({ port_changes: { lan } }))
      await vi.advanceTimersByTimeAsync(5000)
      await flushPromises()
      expect(document.body.textContent).not.toContain('端口已更换')
    } finally { wrapper.unmount() }
  })

  it('数据目录警告只弹一次；心跳连续失败显示服务已停止；shutdown/restarting 事件处理', async () => {
    vi.useFakeTimers()
    const { wrapper, fetchMock } = await mountApp({
      path: '/projects',
      healthData: { version: '0.5.16', home_broken: 'D:/old-home', home: 'D:/fallback-home' },
    })

    expect(document.body.textContent).toContain('数据目录不可用')
    expect(document.body.textContent).toContain('D:/old-home')

    // 心跳连续失败 2 次 -> 显示服务已停止
    fetchMock.mockRejectedValue(new Error('network down'))
    vi.advanceTimersByTime(5000)
    await flushPromises()
    vi.advanceTimersByTime(5000)
    await flushPromises()
    expect(document.body.textContent).toContain('服务已停止')

    // 重新连接恢复
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ version: '0.5.16' }), { status: 200 }))
    const retryBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('重新连接'))
    retryBtn?.click()
    await flushPromises()
    const modals = wrapper.findAllComponents(NModal)
    expect(modals.find((m) => m.props('title') === '服务已停止')?.props('show')).toBe(false)

    // app SSE shutdown 在 GUI 模式调用 close_window，在浏览器模式显示遮罩
    const es = FakeEventSource.instances[0]
    const closeWindow = vi.fn()
    window.pywebview = { api: { close_window: closeWindow } as unknown as NonNullable<typeof window.pywebview>['api'] }
    es.emit('app', { type: 'shutdown' })
    await flushPromises()
    expect(closeWindow).toHaveBeenCalledTimes(1)

    delete window.pywebview
    es.emit('app', { type: 'shutdown' })
    await flushPromises()
    expect(modals.find((m) => m.props('title') === '服务已停止')?.props('show')).toBe(true)

    // app SSE restarting -> 轮询恢复后 reload
    const reload = vi.fn()
    const origLocation = window.location
    Object.defineProperty(window, 'location', { value: { ...origLocation, reload }, configurable: true })
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ version: '0.5.16' }), { status: 200 }))
    es.emit('app', { type: 'restarting' })
    await flushPromises()
    expect(modals.find((m) => m.props('title') === '正在重启服务')?.props('show')).toBe(true)
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(reload).toHaveBeenCalledTimes(1)

    Object.defineProperty(window, 'location', { value: origLocation, configurable: true })
    wrapper.unmount()
    expect(es.closed).toBe(true)
  })
})
