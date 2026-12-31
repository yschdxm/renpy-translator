import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { KeepAlive, h, reactive } from 'vue'
import { NConfigProvider, NRadioGroup, zhCN } from 'naive-ui'
import { flushPromises, mount } from '@vue/test-utils'
import ProjectsPage from '../src/pages/ProjectsPage.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { nativeReady, pickDirectory } from '../src/api/native'
import { useSessionStore } from '../src/stores/session'
import { useJobsStore } from '../src/stores/jobs'
import { useUploadsStore } from '../src/stores/uploads'
import * as drafts from '../src/lib/workspaceDraft'
import { useProjectsStore, type ProjectItem } from '../src/stores/projects'

const warning = vi.fn()
const info = vi.fn()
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
  default: {
    name: 'UpdateReportDialog',
    props: ['show', 'projectName', 'projectId', 'generation'],
    emits: ['update:show'],
    template: '<div data-test="report-dialog" v-if="show">report:{{ projectName }}</div>',
  },
}))
vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    del: vi.fn(),
    postForm: vi.fn(),
    postFormProgress: vi.fn(),
    operation: vi.fn(), cancelOperation: vi.fn(), recentOperations: vi.fn(),
  },
  isUploadCancelled: vi.fn((e: unknown) => (e as { code?: string })?.code === 'UPLOAD_CANCELLED'),
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/api/native', () => ({
  nativeReady: vi.fn(async () => false),
  pickDirectory: vi.fn(async () => ''),
  pickZip: vi.fn(() => window.pywebview?.api.pick_zip()),
  pickGameFiles: vi.fn(() => window.pywebview?.api.pick_game_files?.()),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({ warning, info }),
}))

const projAlpha: ProjectItem = {
  name: 'alpha',
  game_dir: 'D:/games/alpha',
  total_dialogues: 20,
  translated_dialogues: 10,
  total_strings: 5,
  translated_strings: 5,
  updated_at: '2026-01-01',
  progress_percent: 60,
  progress_text: '15/25',
  is_current: false,
  sdk_version: '8.3.0',
  sdk_exact: false,
}

const setupPrefs = { values: { backup: true } }
const validBackup = {
  id: 'bk-1',
  name: 'Alpha',
  version: '1.0',
  size: 2048,
  created: '2026-01-01T00:00:00',
  folder: 'D:/bk',
  current: ['alpha'],
  history: [],
  missing: false,
  verified: true,
}

function defaultGet(projects: ProjectItem[] = [projAlpha], packages: Array<{ file: string; size: number; mtime: string }> = []) {
  return async (url: string) => {
    if (url === '/api/projects') return projects
    if (url.endsWith('/packages')) return packages
    if (url === '/api/preferences') return setupPrefs
    if (url === '/api/backups') return { folder: 'D:/bk', free: 999999, unreadable: [], items: [validBackup] }
    if (url.endsWith('/meta')) return { name: 'alpha' }
    return {}
  }
}

function mountPage() {
  return mount({
    setup() {
      return () => h(NConfigProvider, { locale: zhCN }, () => h(KeepAlive, null, () => h(ProjectsPage)))
    },
  }, { attachTo: document.body })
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

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((ok, fail) => { resolve = ok; reject = fail })
  return { promise, resolve, reject }
}

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
  vi.clearAllMocks()
  route.path = '/projects'
  route.query = {}
  vi.mocked(nativeReady).mockResolvedValue(false)
})

afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('ProjectsPage 项目库空态', () => {
  it('项目加载失败不能误报空列表，重试成功显示真实空状态', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('offline')).mockResolvedValue([])
    const wrapper = mountPage()
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('加载失败')
      expect(wrapper.text()).not.toContain('暂无项目')
      await wrapper.get('button[aria-label="重试"]').trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('暂无项目')
      expect(wrapper.text()).not.toContain('加载失败')
    } finally { wrapper.unmount() }
  })

  it('列表离开项目页后不再查询冲突，返回时核对最新列表', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    const wrapper = mountPage()
    try {
      await flushPromises()
      const calls = () => vi.mocked(api.get).mock.calls.filter(([url]) => url === '/api/projects/conflicts')
      expect(calls()).toHaveLength(1)
      route.path = '/settings'
      await flushPromises()
      useProjectsStore().list = [projAlpha]
      await flushPromises()
      expect(calls()).toHaveLength(1)
      route.path = '/projects'
      await flushPromises()
      expect(calls()).toHaveLength(2)
    } finally { wrapper.unmount() }
  })

  it('重复目录只显示隔离原因，移走副本后刷新可打开原项目', async () => {
    let duplicate = true
    vi.mocked(api.get).mockImplementation(async url => url === '/api/projects/conflicts'
      ? { duplicates: duplicate ? ['alpha', 'copy'] : [] }
      : defaultGet(duplicate ? [] : [projAlpha])(url))
    const wrapper = mountPage()
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('项目标识重复，请重新导入副本')
      expect(wrapper.text()).toContain('alpha')
      expect(wrapper.text()).toContain('copy')
      expect(wrapper.text()).not.toContain('暂无项目')
      expect(wrapper.findAll('button').some(b => b.text() === '打开')).toBe(false)
      duplicate = false
      await wrapper.get('button[aria-label="刷新"]').trigger('click')
      await flushPromises()
      expect(wrapper.text()).not.toContain('项目标识重复')
      expect(wrapper.findAll('button').some(b => b.text() === '打开')).toBe(true)
    } finally { wrapper.unmount() }
  })

  it('无论是否配置模型都不展示新手引导，保留新建和导入项目入口', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    const session = useSessionStore()
    session.hasTranslator = false
    const wrapper = mountPage()
    try {
      for (const configured of [false, true]) {
        session.hasTranslator = configured
        await flushPromises()
        expect(wrapper.text()).toContain('暂无项目')
        expect(wrapper.text()).not.toContain('新手引导')
        expect(wrapper.text()).not.toContain('不再显示')
        expect(wrapper.findAll('button').map(b => b.text())).toEqual(expect.arrayContaining(['新建项目', '导入项目']))
      }
      expect(localStorage.getItem('rt.onboarding.firstRun.dismissed')).toBeNull()
      await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
      await flushPromises()
      expect(document.body.querySelector('.n-modal')).toBeTruthy()
    } finally { wrapper.unmount() }
  })
})

describe('ProjectsPage 项目列表与基础操作', () => {
  it('打开已登记项目后不再扫描所有项目数据库', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, project_id: 'project-id', generation: 1 }]))
    const open = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('rtWorkspace', { open })
    const wrapper = mountPage()
    try {
      await flushPromises()
      vi.mocked(api.get).mockClear()
      await wrapper.findAll('button').find(b => b.text() === '打开')!.trigger('click')
      await flushPromises()
      expect(open).toHaveBeenCalledWith('alpha', undefined, 'project-id')
      expect(api.get).not.toHaveBeenCalledWith('/api/projects')
    } finally { wrapper.unmount(); vi.unstubAllGlobals() }
  })

  it('展示项目、SDK 不一致提示、导出包按钮，支持打开、重命名、导出、查看目录与打开报告', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha], [{ file: 'a.zip', size: 100, mtime: '2026-01-01' }]))
    vi.mocked(api.patch).mockResolvedValueOnce({})
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'exp-zip-1' }).mockResolvedValueOnce({})
    const session = useSessionStore()
    const openSpy = vi.spyOn(session, 'open').mockResolvedValue()
    const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue()
    const jobs = useJobsStore()
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.text()).toContain('SDK 8.3.0 · 与游戏引擎版本不一致')
    expect(wrapper.text()).toContain('打开导出目录（1 个包）')

    await wrapper.findAll('button').find(b => b.text() === '打开')!.trigger('click')
    await flushPromises()
    expect(openSpy).toHaveBeenCalledWith('alpha')
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '已打开项目: alpha')

    await wrapper.findAll('button').find(b => b.text() === '重命名')!.trigger('click')
    await flushPromises()
    setBodyInput('项目名称', 'alpha-2')
    clickBodyButton('保存')
    clickBodyButton('保存')
    await flushPromises()
    expect(api.patch).toHaveBeenCalledTimes(1)
    expect(api.patch).toHaveBeenCalledWith('/api/projects/alpha', { new_name: 'alpha-2' })
    expect(refreshSpy).toHaveBeenCalled()

    await wrapper.findAll('button').find(b => b.text() === '导出')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/alpha/export-zip')
    expect(trackSpy).toHaveBeenCalledWith('exp-zip-1')

    await wrapper.findAll('button').find(b => b.text().startsWith('打开导出目录'))!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/alpha/packages/reveal')

    await wrapper.findAll('button').find(b => b.text() === '更新报告')!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('report:alpha')
    wrapper.unmount()
  })

  it('删除项目经二次确认后调用 DELETE 并跟踪任务', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
    vi.mocked(api.del).mockResolvedValueOnce({ job_id: 'del-1' })
    const jobs = useJobsStore()
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '删除')!.trigger('click')
    await flushPromises()
    const confirmBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '确认')!
    confirmBtn.click()
    await flushPromises()
    expect(api.del).toHaveBeenCalledWith('/api/projects/alpha')
    expect(trackSpy).toHaveBeenCalledWith('del-1')
    wrapper.unmount()
  })
})

describe('ProjectsPage 新建项目弹窗', () => {
  it('覆盖空名/空目录校验、GUI 浏览、备份空间估算与路径建项', async () => {
    vi.useFakeTimers()
    vi.mocked(nativeReady).mockResolvedValue(true)
    vi.mocked(pickDirectory).mockResolvedValueOnce('D:/games/new')
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    vi.mocked(api.post)
      .mockResolvedValueOnce({ size: 2000, free: 1000 }) // estimate: 空间不足
      .mockResolvedValueOnce({ job_id: 'create-1' })
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()

    clickBodyButton('创建')
    expect(warning).toHaveBeenCalledWith('请填写项目名称')

    setBodyInput('项目名称', 'new-game')
    clickBodyButton('创建')
    expect(warning).toHaveBeenCalledWith('请填写游戏目录')

    clickBodyButton('浏览…')
    await flushPromises()
    expect(pickDirectory).toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(500)
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/backups/estimate', { game_dir: 'D:/games/new' })
    expect(document.body.textContent).toContain('空间不足')

    clickBodyButton('创建')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', {
      name: 'new-game',
      game_dir: 'D:/games/new',
      backup: true,
      version: '',
    })
    expect(trackSpy).toHaveBeenCalledWith('create-1')
    wrapper.unmount()
  })

  it('通过 ZIP 上传建项，支持取消上传不报错', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    let rejectUpload!: (e: unknown) => void
    const abort = vi.fn()
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort,
      promise: new Promise((_r, reject) => { rejectUpload = reject }),
    }))

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()

    setBodyInput('项目名称', 'zip-game')
    wrapper.findAllComponents(NRadioGroup)[0].vm.$emit('update:value', 'zip')
    await flushPromises()
    clickBodyButton('创建')
    expect(warning).toHaveBeenCalledWith('请先选择 zip 文件')

    wrapper.findComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['z'], 'g.zip'))
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(document.body.textContent).toContain('正在上传 zip')

    clickBodyButton('取消上传')
    expect(abort).toHaveBeenCalledTimes(1)
    rejectUpload({ code: 'UPLOAD_CANCELLED' })
    await flushPromises()
    expect(toastError).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('经 ?original=bk-1 自动选中原游戏备份建项；不可用备份给出警告', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'create-arch-1' })
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    route.query = { original: 'bk-1' }
    const wrapper = mountPage()
    await flushPromises()
    expect(replace).toHaveBeenCalledWith({ query: {} })
    expect(document.body.textContent).toContain('原游戏备份')

    setBodyInput('项目名称', 'arch-game')
    clickBodyButton('创建')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', {
      name: 'arch-game',
      backup_id: 'bk-1',
    })
    expect(trackSpy).toHaveBeenCalledWith('create-arch-1')
    wrapper.unmount()

    route.query = { original: 'missing-id' }
    const wrapper2 = mountPage()
    await flushPromises()
    expect(warning).toHaveBeenCalledWith('原游戏备份不可用，请重新选择游戏来源')
    wrapper2.unmount()
  })
})

describe('ProjectsPage 更新/修复与导入项目', () => {
  it.each(['来源切换','切换后切回','分包移除','版本修改','核销中修改'])('维护预检期间%s不会改用新表单提交', async change => {
    const check = deferred<boolean>()
    const claiming = deferred<boolean>()
    const prepareMaintenance = vi.fn().mockResolvedValueOnce(true).mockReturnValueOnce(check.promise)
      .mockResolvedValue(true)
    const ticket = 'b'.repeat(64)
    const paths = ['D:/main.apk','D:/part.rpa']
    const pick = vi.fn().mockResolvedValue({ticket, paths})
    const claim = vi.fn().mockImplementation(() => change === '核销中修改' ? claiming.promise : true)
    vi.stubGlobal('rtWorkspace', {prepareMaintenance})
    vi.stubGlobal('pywebview', {api:{pick_package:pick, claim_package:claim}})
    vi.mocked(api.get).mockImplementation(defaultGet([{...projAlpha,project_id:'guard',generation:7}]))
    vi.mocked(api.post).mockResolvedValue({job_id:'guarded-update'})
    const track = vi.spyOn(useJobsStore(),'track').mockImplementation(() => {})
    const wrapper = mountPage()
    try {
      await flushPromises()
      clickBodyButton('更新版本')
      await flushPromises()
      const method = async (value: string) => {
        wrapper.getComponent(NRadioGroup).vm.$emit('update:value', value)
        await flushPromises()
      }
      await method('zip')
      const area = wrapper.getComponent({name:'FileDropSelect'})
      await area.get('[data-test=package-picker]').trigger('click')
      await flushPromises()
      if (change === '来源切换') {
        await method('path')
        setBodyInput('新版本游戏目录','D:/first')
      }
      clickBodyButton('开始更新')
      await flushPromises()
      expect(prepareMaintenance).toHaveBeenCalledTimes(2)
      if (change === '来源切换') await method('zip')
      if (change === '切换后切回') {
        await method('path')
        await method('zip')
      }
      if (change === '分包移除') await area.findAll('.package-name button')[1].trigger('click')
      if (change === '版本修改') setBodyInput('备份版本说明','changed')
      check.resolve(true)
      await flushPromises()
      if (change === '核销中修改') {
        expect(claim).toHaveBeenCalledOnce()
        setBodyInput('备份版本说明','changed')
        claiming.resolve(true)
        await flushPromises()
      }
      const updates = () => vi.mocked(api.post).mock.calls.filter(([url]) => url.includes('/alpha/update'))
      expect(updates()).toEqual([])
      expect(api.postFormProgress).not.toHaveBeenCalled()
      expect(track).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('更新版本 — alpha')
      if (change === '核销中修改') {
        expect(document.body.textContent).not.toContain('main.apk')
        expect(warning).toHaveBeenCalledWith('文件选择已失效，请重新选择')
        return
      }
      expect(claim).not.toHaveBeenCalled()
      clickBodyButton('开始更新')
      await flushPromises()
      const files = change === '分包移除' ? paths.slice(0,1) : paths
      expect(claim).toHaveBeenCalledExactlyOnceWith(ticket,pick.mock.calls[0][0],files)
      expect(updates()).toEqual([['/api/projects/alpha/update?project_id=guard&generation=7',
        expect.objectContaining({game_files:files, version:change === '版本修改' ? 'changed' : ''}),pick.mock.calls[0][0]]])
      expect(track).toHaveBeenCalledWith('guarded-update')
    } finally { wrapper.unmount(); vi.unstubAllGlobals() }
  })

  it('维护表单打开和提交前分别检查项目，重新占用时不提交', async () => {
    const prepareMaintenance = vi.fn().mockResolvedValueOnce(true).mockResolvedValueOnce(false)
    vi.stubGlobal('rtWorkspace', {prepareMaintenance})
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, project_id:'guard', generation:7 }]))
    const wrapper = mountPage()
    try {
      await flushPromises()
      await wrapper.findAll('button').find(b => b.text() === '修复项目')!.trigger('click')
      await flushPromises()
      clickBodyButton('开始修复')
      await flushPromises()
      expect(prepareMaintenance.mock.calls).toEqual([['alpha','guard',7], ['alpha','guard',7]])
      expect(api.post).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('修复项目 — alpha')
    } finally { wrapper.unmount(); vi.unstubAllGlobals() }
  })

  it('修复项目自动关联备份并支持切换目录填入上次目录', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'rep-1' })
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '修复项目')!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('已找到关联备份，可直接修复')

    // 切到路径模式并填入上次目录
    wrapper.findAllComponents(NRadioGroup)[0].vm.$emit('update:value', 'path')
    await flushPromises()
    clickBodyButton('确认版本相同并填入')
    await flushPromises()
    clickBodyButton('开始修复')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/alpha/update', {
      game_dir: 'D:/games/alpha',
      backup: true,
      version: '',
    })
    expect(trackSpy).toHaveBeenCalledWith('rep-1')
    wrapper.unmount()
  })

  it('更新版本通过备份或 ZIP 上传，空目录/空 zip 给出校验提示', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, project_id: 'guard', generation: 7 }]))
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: Promise.resolve({ job_id: 'upd-zip-1' }),
    }))
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '更新版本')!.trigger('click')
    await flushPromises()
    clickBodyButton('开始更新')
    expect(warning).toHaveBeenCalledWith('请填写新版本游戏目录')

    wrapper.findAllComponents(NRadioGroup)[0].vm.$emit('update:value', 'zip')
    await flushPromises()
    clickBodyButton('开始更新')
    expect(warning).toHaveBeenCalledWith('请先选择 zip 文件')

    wrapper.findComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['u'], 'v2.zip'))
    await flushPromises()
    clickBodyButton('开始更新')
    await flushPromises()
    expect(trackSpy).toHaveBeenCalledWith('upd-zip-1')
    const [url, , , id] = vi.mocked(api.postFormProgress).mock.calls[0]
    expect(url).toBe('/api/projects/alpha/update-zip?project_id=guard&generation=7')
    expect(id).toMatch(/^[a-f0-9]{32}$/)
    wrapper.unmount()
  })

  it('导入项目校验空文件，上传成功后跟踪任务', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: Promise.resolve({ job_id: 'imp-1' }),
    }))
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '导入项目')!.trigger('click')
    await flushPromises()
    clickBodyButton('导入')
    expect(warning).toHaveBeenCalledWith('请先选择 zip 文件')

    setBodyInput('项目名称', 'imported')
    wrapper.findComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['p'], 'proj.zip'))
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
    expect(trackSpy).toHaveBeenCalledWith('imp-1')
    expect(useUploadsStore().tasks.size).toBe(0)
    wrapper.unmount()
  })

  it('建项自动打开发布的项目，更新报告使用发布后的代次', async () => {
    const target = { project_id: 'stable-alpha', generation: 6 }
    const open = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('rtWorkspace', { open })
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, ...target }]))
    vi.spyOn(useSessionStore(), 'refresh').mockResolvedValue()
    const jobs = useJobsStore()
    const wrapper = mountPage()
    try {
      await flushPromises()
      jobs.jobs.set('job-c1', {
        id: 'job-c1', kind: 'project.create', status: 'succeeded',
        payload: { name: 'alpha' }, result: target,
      } as never)
      await flushPromises()
      expect(open).toHaveBeenCalledExactlyOnceWith('alpha', '/overview', target.project_id)

      const published = { ...target, generation: 7 }
      vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, ...published }]))
      jobs.jobs.set('job-u1', {
        id: 'job-u1', kind: 'project.update', status: 'succeeded', ...target,
        payload: { name: 'alpha' }, result: published,
      } as never)
      await flushPromises()
      expect(document.body.textContent).toContain('report:alpha')
      expect(wrapper.getComponent({ name: 'UpdateReportDialog' }).props()).toMatchObject({
        projectName: 'alpha', projectId: target.project_id, generation: 7,
      })
      expect(open).toHaveBeenCalledOnce()
    } finally { wrapper.unmount(); vi.unstubAllGlobals() }
  })

  it.each([
    ['缺少发布回执', null],
    ['缺少项目身份', { generation: 6 }],
    ['缺少发布代次', { project_id: 'current' }],
    ['同名重建', { project_id: 'previous', generation: 6 }],
    ['代次已过期', { project_id: 'current', generation: 5 }],
  ] as const)('%s 时建项和更新终态均不自动选中同名项目', async (reason, result) => {
    const current = { project_id: 'current', generation: 6 }
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, ...current }]))
    const open = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('rtWorkspace', { open })
    vi.spyOn(useSessionStore(), 'refresh').mockResolvedValue()
    const wrapper = mountPage()
    try {
      await flushPromises()
      for (const kind of ['project.create', 'project.update']) {
        const id = reason + kind
        useJobsStore().jobs.set(id, {
          id, kind, status: 'succeeded', payload: { name: 'alpha' }, ...current, result,
        } as never)
        await flushPromises()
      }
      expect(open).not.toHaveBeenCalled()
      expect(push).not.toHaveBeenCalled()
      expect(document.body.textContent).not.toContain('report:alpha')
      expect(toastOk).toHaveBeenCalledTimes(2)
    } finally { wrapper.unmount(); vi.unstubAllGlobals() }
  })

  it.each([
    { repair: 'alpha' },
    { repair: 'alpha', project_id: 'old', generation: '4' },
    { repair: 'alpha', project_id: 'new', generation: '3' },
    { repair: 'alpha', project_id: 'new', generation: '4.0' },
  ])('项目名称复用、缺少身份或代次错误时拒绝修复链接 %o', async query => {
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, project_id: 'new', generation: 4 }]))
    useProjectsStore().list = [{ ...projAlpha, project_id: 'old', generation: 4 }]
    route.query = { ...query, keep: 'yes' }
    const wrapper = mountPage()
    try {
      await flushPromises()
      expect(document.body.textContent).not.toContain('修复项目 — alpha')
      expect(warning).toHaveBeenCalledWith('项目身份或版本已变化，请刷新项目列表')
      expect(replace).toHaveBeenCalledWith({ query: { keep: 'yes' } })
      expect(api.get).not.toHaveBeenCalledWith('/api/backups')
    } finally { wrapper.unmount() }
  })

  it('新修复链接到达后旧目录响应不得替换列表或打开同名项目', async () => {
    const previous = deferred<ProjectItem[]>()
    const current = { ...projAlpha, project_id: 'new', generation: 5 }
    vi.mocked(api.get).mockImplementationOnce(() => previous.promise)
      .mockImplementation(defaultGet([current]))
    route.query = { repair: 'alpha', project_id: 'old', generation: '4' }
    const wrapper = mountPage()
    try {
      await flushPromises()
      route.query = { repair: 'alpha', project_id: 'new', generation: '5' }
      await flushPromises()
      expect(document.body.textContent).toContain('修复项目 — alpha')
      previous.resolve([{ ...projAlpha, project_id: 'old', generation: 4 }])
      await flushPromises()
      expect(replace).toHaveBeenCalledTimes(1)
      expect(useProjectsStore().list).toEqual([current])
      expect(vi.mocked(api.get).mock.calls.filter(([url]) => url === '/api/backups')).toHaveLength(1)
    } finally { wrapper.unmount() }
  })

  it('响应新建、导入、带项目身份的修复路由并清理 query', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, project_id: 'id-alpha', generation: 4 }]))
    route.query = { dialog: 'create' }
    const w1 = mountPage()
    await flushPromises()
    expect(replace).toHaveBeenCalledWith({ query: {} })
    expect(document.body.textContent).toContain('新建项目')
    w1.unmount()

    route.query = { dialog: 'import' }
    const w2 = mountPage()
    await flushPromises()
    expect(document.body.textContent).toContain('导入项目')
    w2.unmount()

    route.query = { repair: 'alpha', project_id: 'id-alpha', generation: '4' }
    const w3 = mountPage()
    await flushPromises()
    expect(document.body.textContent).toContain('修复项目 — alpha')
    w3.unmount()
  })

  it('覆盖项目操作接口失败、备份预估失败、归档修复提交与 GUI 浏览更新目录', async () => {
    vi.useFakeTimers()
    vi.mocked(nativeReady).mockResolvedValue(true)
    vi.mocked(pickDirectory).mockResolvedValueOnce('D:/games/v2')
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha], [{ file: 'a.zip', size: 100, mtime: '2026-01-01' }]))
    vi.mocked(api.post)
      .mockRejectedValueOnce(new Error('export fail'))
      .mockRejectedValueOnce(new Error('reveal fail'))
      .mockResolvedValueOnce({ job_id: 'rep-arch-1' }) // archive repair
      .mockRejectedValueOnce(new Error('estimate fail')) // estimate error
      .mockRejectedValueOnce(new Error('update fail')) // update error
    vi.mocked(api.patch).mockRejectedValueOnce(new Error('rename fail'))
    vi.mocked(api.del).mockRejectedValueOnce(new Error('del fail'))
    vi.spyOn(useSessionStore(), 'open').mockRejectedValueOnce(new Error('open fail'))
    const trackSpy = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})

    const wrapper = mountPage()
    await flushPromises()

    await wrapper.findAll('button').find(b => b.text() === '打开')!.trigger('click')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '导出')!.trigger('click')
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text().startsWith('打开导出目录'))!.trigger('click')
    await flushPromises()

    // 删除失败
    await wrapper.findAll('button').find(b => b.text() === '删除')!.trigger('click')
    await flushPromises()
    const confirmBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '确认')!
    confirmBtn.click()
    await flushPromises()

    // 重命名失败
    await wrapper.findAll('button').find(b => b.text() === '重命名')!.trigger('click')
    await flushPromises()
    clickBodyButton('保存')
    await flushPromises()
    clickBodyButton('取消')
    await flushPromises()

    expect(toastError).toHaveBeenCalledTimes(5)

    // 修复项目：直接用关联备份提交
    await wrapper.findAll('button').find(b => b.text() === '修复项目')!.trigger('click')
    await flushPromises()
    clickBodyButton('开始修复')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/alpha/update', { backup_id: 'bk-1' })
    expect(trackSpy).toHaveBeenCalledWith('rep-arch-1')

    // 更新版本：GUI 选目录 + 预估失败 + 提交失败
    await wrapper.findAll('button').find(b => b.text() === '更新版本')!.trigger('click')
    await flushPromises()
    clickBodyButton('浏览…')
    await flushPromises()
    expect(pickDirectory).toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(500)
    await flushPromises()
    expect(document.body.textContent).toContain('无法预估，请检查游戏路径和备份目录')
    clickBodyButton('开始更新')
    await flushPromises()
    expect(toastError).toHaveBeenCalledTimes(6)
    wrapper.unmount()
  })

  it('导入项目取消上传不弹错误，创建项目接口失败弹错误', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    vi.mocked(api.post).mockRejectedValueOnce(new Error('create fail'))
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: Promise.reject({ code: 'UPLOAD_CANCELLED' }),
    }))

    const wrapper = mountPage()
    await flushPromises()

    // 导入取消
    await wrapper.findAll('button').find(b => b.text() === '导入项目')!.trigger('click')
    await flushPromises()
    wrapper.findComponent({ name: 'FileDropSelect' }).vm.$emit('update:modelValue', new File(['p'], 'p.zip'))
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
    expect(toastError).not.toHaveBeenCalled()
    clickBodyButton('取消')
    await flushPromises()

    // 路径建项失败
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    const nameInput = [...document.body.querySelectorAll('input')].find(i => i.placeholder === '项目名称') as HTMLInputElement
    nameInput.value = 'bad'
    nameInput.dispatchEvent(new Event('input'))
    setBodyInput('游戏目录', 'D:/bad')
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(toastError).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})

it('明确标记当前项目，匹配游戏版本的 SDK 不显示兼容性警告', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, is_current: true, sdk_exact: true }]))
  const wrapper = mountPage()
  try {
    await flushPromises()
    expect(wrapper.text()).toContain('当前项目')
    expect(wrapper.text()).toContain('SDK 8.3.0')
    expect(wrapper.text()).not.toContain('与游戏引擎版本不一致')
  } finally {
    wrapper.unmount()
  }
})

describe('ProjectsPage 修复来源与异步弹窗隔离', () => {
  it('上次建项成功不会关闭重新打开的弹窗，取消目录选择保留新草稿', async () => {
    const first = deferred<{ job_id: string }>()
    const get = defaultGet()
    vi.mocked(api.get).mockImplementation(async url => {
      if (url === '/api/preferences') return { values: { backup: false } }
      if (url === '/api/projects/translation-targets') return {
        targets: [{ locale: 'zh-Hans', name: '简体中文', native: '简体中文', layer: 'chinese' }],
      }
      return get(url)
    })
    vi.mocked(nativeReady).mockResolvedValue(true)
    vi.mocked(pickDirectory).mockResolvedValueOnce(null)
    vi.mocked(api.post).mockReturnValueOnce(first.promise).mockResolvedValueOnce({ job_id: 'new-create' })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const wrapper = mountPage()
    try {
      await flushPromises()
      clickBodyButton('新建项目')
      await flushPromises()
      setBodyInput('项目名称', 'first')
      setBodyInput('游戏目录', 'D:/first')
      clickBodyButton('创建')
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/projects/create', expect.objectContaining({ name: 'first' }))
      clickBodyButton('取消')
      await flushPromises()
      clickBodyButton('新建项目')
      await flushPromises()
      setBodyInput('项目名称', 'second')
      setBodyInput('游戏目录', 'D:/second')
      clickBodyButton('浏览…')
      await flushPromises()
      expect(pickDirectory).toHaveBeenCalledOnce()
      first.resolve({ job_id: 'old-create' })
      await flushPromises()
      expect(track).toHaveBeenCalledWith('old-create')
      clickBodyButton('创建')
      await flushPromises()
      expect(api.post).toHaveBeenCalledTimes(2)
      expect(api.post).toHaveBeenLastCalledWith('/api/projects/create', expect.objectContaining({
        name: 'second', game_dir: 'D:/second', backup: false, target_locale: 'zh-Hans',
      }))
      expect(track).toHaveBeenLastCalledWith('new-create')
    } finally { wrapper.unmount() }
  })

  it('从概览进入时等待项目列表，无关联备份时要求原始目录或 ZIP，取消上传不启动修复', async () => {
    const projects = deferred<ProjectItem[]>()
    const upload = deferred<{ job_id: string }>()
    const abort = vi.fn(() => upload.reject({ code: 'UPLOAD_CANCELLED' }))
    const get = defaultGet()
    vi.mocked(api.get).mockImplementation(async url => {
      if (url === '/api/projects') return projects.promise
      if (url === '/api/backups') return { items: [] }
      return get(url)
    })
    vi.mocked(api.postFormProgress).mockReturnValueOnce({ abort, promise: upload.promise })
    vi.mocked(nativeReady).mockResolvedValue(true)
    vi.mocked(pickDirectory).mockResolvedValueOnce(null)
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    route.query = { repair: 'alpha', project_id: 'id-alpha', generation: '4' }
    const wrapper = mountPage()
    try {
      await flushPromises()
      expect(replace).not.toHaveBeenCalled()
      expect(api.get).not.toHaveBeenCalledWith('/api/backups')
      projects.resolve([{ ...projAlpha, project_id: 'id-alpha', generation: 4 }])
      await flushPromises()
      expect(replace).toHaveBeenCalledWith({ query: {} })
      expect(document.body.textContent).toContain('请提供同版本原游戏目录或 ZIP')
      expect(warning).not.toHaveBeenCalled()
      clickBodyButton('浏览…')
      await flushPromises()
      expect(pickDirectory).toHaveBeenCalledOnce()
      clickBodyButton('开始修复')
      expect(warning).toHaveBeenCalledWith('请选择原始游戏目录')

      const zip = [...document.querySelectorAll('label')].find(el => el.textContent?.trim() === '选择文件')!
      zip.click()
      await flushPromises()
      expect(document.body.textContent).toContain('点击或拖拽选择原始游戏 zip')
      clickBodyButton('开始修复')
      expect(warning).toHaveBeenCalledWith('请先选择原始游戏 zip 文件')
      expect(api.postFormProgress).not.toHaveBeenCalled()
      const input = document.querySelector<HTMLInputElement>('input[type="file"]')!
      const file = new File(['original'], 'original.zip', { type: 'application/zip' })
      Object.defineProperty(input, 'files', { value: [file] })
      input.dispatchEvent(new Event('change', { bubbles: true }))
      await flushPromises()
      expect(document.body.textContent).toContain(file.name)
      clickBodyButton('开始修复')
      await flushPromises()
      const [url, form] = vi.mocked(api.postFormProgress).mock.calls[0]
      expect(url).toBe('/api/projects/alpha/update-zip?project_id=id-alpha&generation=4')
      expect(form.get('file')).toBe(file)
      expect(form.get('backup')).toBe('true')
      expect(useUploadsStore().active(vi.mocked(api.postFormProgress).mock.calls[0][3]!)?.label).toContain('修复项目')
      clickBodyButton('取消上传')
      await flushPromises()
      expect(abort).toHaveBeenCalledOnce()
      expect(track).not.toHaveBeenCalled()
      expect(toastError).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('修复项目 — alpha')
      expect(document.body.textContent).not.toContain('正在上传 zip')
    } finally { wrapper.unmount() }
  })

  it('取消修复后重开，旧偏好返回时不能解除加载锁或发起旧备份查询', async () => {
    const old = deferred<typeof setupPrefs>()
    const current = deferred<typeof setupPrefs>()
    const get = defaultGet()
    let reads = 0
    vi.mocked(api.get).mockImplementation(async url =>
      url === '/api/preferences' ? (++reads === 1 ? old : current).promise : get(url))
    const wrapper = mountPage()
    try {
      await flushPromises()
      clickBodyButton('修复项目')
      await flushPromises()
      clickBodyButton('取消')
      await flushPromises()
      clickBodyButton('修复项目')
      await flushPromises()
      expect(reads).toBe(2)
      old.resolve({ values: { backup: false } })
      await flushPromises()
      expect(api.get).not.toHaveBeenCalledWith('/api/backups')
      expect(document.body.textContent).toContain('正在读取备份设置')
      clickBodyButton('开始修复')
      expect(warning).not.toHaveBeenCalled()
      expect(api.post).not.toHaveBeenCalled()
      current.resolve(setupPrefs)
      await flushPromises()
      expect(document.body.textContent).toContain('Alpha · 1.0')
      expect(document.body.textContent).not.toContain('正在读取备份设置')
    } finally { wrapper.unmount() }
  })

  it('切换修复项目后旧备份清单晚到，仍只提交新项目的关联备份', async () => {
    const old = deferred<{ items: typeof validBackup[] }>()
    const beta = { ...projAlpha, name: 'beta', game_dir: 'D:/games/beta' }
    const newer = { ...validBackup, id: 'bk-2', name: 'Beta', current: ['beta'] }
    const get = defaultGet([projAlpha, beta])
    let reads = 0
    vi.mocked(api.get).mockImplementation(async url => {
      if (url === '/api/backups') return ++reads === 1 ? old.promise : { items: [newer] }
      return get(url)
    })
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'repair-beta' })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const wrapper = mountPage()
    try {
      await flushPromises()
      const repair = wrapper.findAll('button').filter(b => b.text() === '修复项目')
      await repair[0].trigger('click')
      await flushPromises()
      expect(reads).toBe(1)
      clickBodyButton('取消')
      await flushPromises()
      await repair[1].trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('Beta · 1.0')
      old.resolve({ items: [validBackup] })
      await flushPromises()
      expect(document.body.textContent).not.toContain('Alpha · 1.0')
      clickBodyButton('开始修复')
      await flushPromises()
      expect(api.post).toHaveBeenCalledTimes(1)
      expect(api.post).toHaveBeenCalledWith('/api/projects/beta/update', { backup_id: 'bk-2' })
      expect(track).toHaveBeenCalledWith('repair-beta')
    } finally { wrapper.unmount() }
  })

  it('修改目录只展示最后一次磁盘预估，过期的空间不足与失败响应均不回填', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockImplementation(defaultGet())
    const first = deferred<{ size: number; free: number }>()
    const second = deferred<{ size: number; free: number }>()
    vi.mocked(api.post).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
      .mockResolvedValueOnce({ size: 2048, free: 2048 })
    const wrapper = mountPage()
    try {
      await flushPromises()
      clickBodyButton('更新版本')
      await flushPromises()
      setBodyInput('新版本游戏目录', 'D:/typing')
      await flushPromises()
      await vi.advanceTimersByTimeAsync(300)
      expect(api.post).not.toHaveBeenCalled()
      for (const dir of ['D:/first', 'D:/second', 'D:/latest']) {
        setBodyInput('新版本游戏目录', dir)
        await flushPromises()
        await vi.advanceTimersByTimeAsync(450)
      }
      expect(api.post).toHaveBeenCalledTimes(3)
      expect(api.post).toHaveBeenLastCalledWith('/api/backups/estimate', { game_dir: 'D:/latest' })
      const estimate = '预计额外占用 2.0 KiB，磁盘可用 2.0 KiB'
      expect(document.body.textContent).toContain(estimate)
      expect(document.body.textContent).not.toContain('空间不足')
      first.resolve({ size: 4096, free: 0 })
      await flushPromises()
      expect(document.body.textContent).toContain(estimate)
      second.reject(new Error('old directory unavailable'))
      await flushPromises()
      expect(document.body.textContent).toContain(estimate)
      expect(document.body.textContent).not.toContain('无法预估')
      expect(toastError).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
})


it('缓存项目页重新激活时消费顶栏新建与导入命令，各打开一次', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
  const scrollTo = Element.prototype.scrollTo
  Element.prototype.scrollTo = vi.fn()
  const active = reactive({ projects: true })
  const alt = { render: () => h('div', 'other') }
  const wrapper = mount({
    setup: () => () => h(NConfigProvider, { locale: zhCN }, () =>
      h(KeepAlive, null, () => active.projects ? h(ProjectsPage) : h(alt))),
  }, { attachTo: document.body, global: { stubs: { transition: false } } })
  try {
    await flushPromises()
    for (const dialog of ['create', 'import', 'create']) {
      active.projects = false
      route.path = '/overview'
      route.query = {}
      await flushPromises()
      replace.mockClear()
      route.path = '/projects'
      route.query = { dialog }
      await flushPromises()
      expect(replace).not.toHaveBeenCalled()
      active.projects = true
      await flushPromises()
      expect(replace).toHaveBeenCalledTimes(1)
      await vi.waitFor(() => {
        const modals = document.body.querySelectorAll('.n-modal')
        expect(modals).toHaveLength(1)
        expect(modals[0].textContent).toContain(dialog === 'create' ? '新建项目' : '导入项目')
      })
    }
  } finally {
    wrapper.unmount()
    Element.prototype.scrollTo = scrollTo
  }
})


it('后台建项结束时，不抢走已打开的新建表单', async () => {
  const target = { project_id: 'active', generation: 1 }
  vi.mocked(api.get).mockImplementation(defaultGet([{ ...projAlpha, ...target }]))
  const open = vi.fn()
  vi.stubGlobal('rtWorkspace', { open })
  vi.spyOn(useSessionStore(), 'refresh').mockResolvedValue()
  const wrapper = mountPage()
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    useJobsStore().jobs.set('prior-create', {
      id: 'prior-create', kind: 'project.create', status: 'succeeded', payload: { name: 'alpha' },
      result: target,
    } as never)
    await flushPromises()
    expect(open).not.toHaveBeenCalled()
    expect(push).not.toHaveBeenCalledWith('/overview')
    expect(document.body.querySelector('.n-modal')?.textContent).toContain('新建项目')
  } finally { wrapper.unmount(); vi.unstubAllGlobals() }
})


it('桌面选择本地 APK 和分包只提交路径，不上传文件', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  vi.mocked(nativeReady).mockResolvedValue(true)
  vi.mocked(api.post).mockResolvedValue({ job_id: 'direct' })
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const paths = ['D:/发行包/main.apk', 'E:/data/images.rpa']
  const pick = vi.fn().mockResolvedValue({ paths, ticket: 'f'.repeat(64) })
  const claim = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
  vi.stubGlobal('pywebview', { api: { pick_package: pick, claim_package: claim } })
  const wrapper = mountPage()
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    setBodyInput('项目名称', 'local')
    wrapper.findAllComponents(NRadioGroup)[0].vm.$emit('update:value', 'zip')
    await flushPromises()
    expect(document.body.textContent).not.toContain('拖放上传')
    expect(document.body.textContent).not.toContain('本地游戏包')
    await wrapper.findComponent({ name: 'FileDropSelect' }).get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('images.rpa')
    clickBodyButton('创建')
    await flushPromises()
    expect(claim).toHaveBeenCalledWith('f'.repeat(64), pick.mock.calls[0][0], paths)
    expect(api.post).not.toHaveBeenCalled()
    expect(document.body.textContent).not.toContain('images.rpa')
    clickBodyButton('创建')
    await flushPromises()
    expect(claim).toHaveBeenCalledOnce()
    expect(api.post).not.toHaveBeenCalled()
    await wrapper.findComponent({ name: 'FileDropSelect' }).get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    clickBodyButton('创建')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', expect.objectContaining({
      name: 'local', game_files: paths,
    }), pick.mock.calls[1][0])
    expect(pick.mock.calls[1][0]).not.toBe(pick.mock.calls[0][0])
    expect(api.postFormProgress).not.toHaveBeenCalled()
  } finally {
    wrapper.unmount()
    vi.unstubAllGlobals()
  }
})


it('核销期间换选新包，旧回包不能提交旧路径或清空新选择', async () => {
  vi.mocked(nativeReady).mockResolvedValue(true)
  const pick = vi.fn().mockResolvedValueOnce({paths:['D:/old.zip'],ticket:'a'.repeat(64)})
    .mockResolvedValueOnce({paths:['D:/new.zip'],ticket:'b'.repeat(64)})
  let respond!: (valid:boolean) => void
  const claim = vi.fn().mockImplementationOnce(() => new Promise(resolve => { respond = resolve }))
    .mockResolvedValueOnce(true)
  vi.stubGlobal('pywebview', { api:{pick_package:pick, claim_package:claim} })
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  vi.mocked(api.postForm).mockResolvedValue({job_id:'new-import'})
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '导入项目')!.trigger('click')
    await flushPromises()
    const picker = wrapper.findComponent({name:'FileDropSelect'}).get('[data-test=package-picker]')
    await picker.trigger('click')
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
    await picker.trigger('click')
    await flushPromises()
    respond(true)
    await flushPromises()
    expect(api.postForm).not.toHaveBeenCalled()
    expect(document.body.textContent).toContain('new.zip')
    clickBodyButton('导入')
    await flushPromises()
    expect(vi.mocked(api.postForm).mock.calls[0][1].get('local_file')).toBe('D:/new.zip')
    expect(claim).toHaveBeenLastCalledWith('b'.repeat(64),pick.mock.calls[1][0],['D:/new.zip'])
  } finally {
    wrapper.unmount()
    vi.unstubAllGlobals()
  }
})

it('桌面导入项目包只提交本机选中的 ZIP 路径', async () => {
  vi.mocked(nativeReady).mockResolvedValue(true)
  const pick = vi.fn().mockResolvedValue({ paths: ['D:/demo-project.zip'], ticket: 'e'.repeat(64) })
  const claim = vi.fn().mockResolvedValue(true)
  vi.stubGlobal('pywebview', { api: { pick_package: pick, claim_package: claim } })
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  vi.mocked(api.postForm).mockRejectedValueOnce(new Error('duplicate')).mockResolvedValue({ job_id: 'local-import' })
  const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '导入项目')!.trigger('click')
    await flushPromises()
    clickBodyButton('导入')
    expect(warning).toHaveBeenCalledWith('请先选择 zip 文件')
    await wrapper.findComponent({ name: 'FileDropSelect' }).get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
    const [url, body] = vi.mocked(api.postForm).mock.calls[0]
    expect(url).toBe('/api/projects/import')
    expect(body.get('local_file')).toBe('D:/demo-project.zip')
    expect(claim).toHaveBeenCalledWith('e'.repeat(64), pick.mock.calls[0][0], ['D:/demo-project.zip'])
    expect(vi.mocked(api.postForm).mock.calls[0][2]).toBe(pick.mock.calls[0][0])
    expect(body.has('file')).toBe(false)
    expect(document.body.textContent).not.toContain('demo-project.zip')
    expect(warning).toHaveBeenCalledWith('文件选择已失效，请重新选择')
    clickBodyButton('导入')
    await flushPromises()
    expect(claim).toHaveBeenCalledOnce()
    expect(api.postForm).toHaveBeenCalledOnce()
    await wrapper.findComponent({ name: 'FileDropSelect' }).get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
    expect(pick.mock.calls[0][0]).not.toBe(pick.mock.calls[1][0])
    expect(track).toHaveBeenCalledWith('local-import')
  } finally {
    wrapper.unmount()
    vi.unstubAllGlobals()
  }
})


it('本机浏览器更新使用系统选框，取消保留选择，移除分包不会上传', async () => {
  useSessionStore().localPicker = true
  vi.mocked(api.get).mockImplementation(defaultGet())
  vi.mocked(api.post).mockResolvedValueOnce({ paths: ['C:/a.apk', 'C:/assets.rpa'] })
    .mockResolvedValueOnce({ paths: [] }).mockResolvedValueOnce({ job_id: 'update' })
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  try {
    await flushPromises()
    clickBodyButton('更新版本')
    await flushPromises()
    wrapper.getComponent(NRadioGroup).vm.$emit('update:value', 'zip')
    await flushPromises()
    const area = wrapper.getComponent({ name: 'FileDropSelect' })
    await area.get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/pick-files', { project: false })
    await area.get('[data-test=package-picker]').trigger('click')
    await flushPromises()
    expect(area.text()).toContain('assets.rpa')
    await area.findAll('.package-name button')[1].trigger('click')
    clickBodyButton('开始更新')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/alpha/update', expect.objectContaining({ game_files: ['C:/a.apk'] }))
    expect(api.postFormProgress).not.toHaveBeenCalled()
  } finally { wrapper.unmount() }
})

it('局域网即使存在桥接对象也只上传，不提供本机目录', async () => {
  const session = useSessionStore()
  session.remote = true
  session.localPicker = true
  const pick = vi.fn()
  vi.stubGlobal('pywebview', { api: { pick_package: pick, claim_package: vi.fn() } })
  vi.mocked(api.get).mockImplementation(defaultGet())
  vi.mocked(api.postFormProgress).mockReturnValueOnce({ abort: vi.fn(), promise: Promise.resolve({ job_id: 'upload' }) })
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  try {
    await flushPromises()
    clickBodyButton('更新版本')
    await flushPromises()
    expect(document.body.textContent).not.toContain('路径输入')
    const area = wrapper.getComponent({ name: 'FileDropSelect' })
    expect(area.find('[data-test=package-picker]').exists()).toBe(false)
    const input = area.get('input[type=file]')
    const file = new File(['z'], 'v2.zip')
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await flushPromises()
    clickBodyButton('开始更新')
    await flushPromises()
    expect(api.postFormProgress).toHaveBeenCalledOnce()
    const [url, body] = vi.mocked(api.postFormProgress).mock.calls[0]
    expect(url).toBe('/api/projects/alpha/update-zip')
    expect(body.get('file')).toBe(file)
    expect(pick).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()
  } finally { wrapper.unmount(); vi.unstubAllGlobals() }
})

it('上传记录按原操作编号查询、取消与打开已登记任务，不重传文件', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  const a = { operation_id: '1'.repeat(32), status: 'receiving', kind: 'update', cancellable: true, expires_at: 1 }
  const b = { ...a, operation_id: '2'.repeat(32) }
  vi.mocked(api.recentOperations).mockResolvedValue({ operations: [a, b] })
  vi.mocked(api.cancelOperation).mockResolvedValue({ ...b, status: 'cancelled', cancellable: false })
  vi.mocked(api.operation).mockResolvedValue({ ...a, status: 'succeeded', job_id: 'old-job', cancellable: false })
  const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  try {
    await flushPromises()
    clickBodyButton('上传记录')
    await flushPromises()
    expect(api.recentOperations).toHaveBeenCalledWith(true)
    const row = (id: string) => document.querySelector<HTMLElement>(`[data-operation="${id}"]`)!
    row(b.operation_id).querySelector<HTMLButtonElement>('[data-test=cancel-operation]')!.click()
    await flushPromises()
    expect(api.cancelOperation).toHaveBeenCalledExactlyOnceWith(b.operation_id)
    expect(row(b.operation_id).textContent).toContain('已取消')
    row(a.operation_id).querySelector<HTMLButtonElement>('[data-test=query-operation]')!.click()
    await flushPromises()
    expect(api.operation).toHaveBeenCalledExactlyOnceWith(a.operation_id)
    clickBodyButton('查看任务')
    expect(track).toHaveBeenCalledWith('old-job')
    expect(api.postFormProgress).not.toHaveBeenCalled()
  } finally { wrapper.unmount() }
})

it('第二次导入独立显示进度，旧回包不关闭新弹窗，取消只命中新操作', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  const first = deferred<{ job_id: string }>()
  const second = deferred<{ job_id: string }>()
  const abort1 = vi.fn()
  const abort2 = vi.fn(() => second.reject({ code: 'UPLOAD_CANCELLED' }))
  vi.mocked(api.postFormProgress)
    .mockReturnValueOnce({ abort: abort1, promise: first.promise })
    .mockReturnValueOnce({ abort: abort2, promise: second.promise })
  const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const wrapper = mountPage()
  async function submit(filename: string) {
    clickBodyButton('导入项目')
    await flushPromises()
    const input = document.querySelector<HTMLInputElement>('input[type=file]')!
    Object.defineProperty(input, 'files', { value: [new File(['z'], filename)], configurable: true })
    input.dispatchEvent(new Event('change', { bubbles: true }))
    await flushPromises()
    clickBodyButton('导入')
    await flushPromises()
  }
  try {
    await flushPromises()
    await submit('left.zip')
    clickBodyButton('关闭（后台继续）')
    await flushPromises()
    await submit('right.zip')
    const [left, right] = vi.mocked(api.postFormProgress).mock.calls.map(call => call[3]!)
    expect(right).toMatch(/^[a-f0-9]{32}$/)
    expect(right).not.toBe(left)
    expect(document.body.textContent).toContain(right)
    expect(useUploadsStore().backgroundTasks.map(row => row.id)).toEqual([left])
    first.resolve({ job_id: 'left' })
    await flushPromises()
    expect(track).toHaveBeenCalledWith('left')
    expect(document.body.textContent).toContain('right.zip')
    clickBodyButton('取消上传')
    await flushPromises()
    expect(abort2).toHaveBeenCalledOnce()
    expect(abort1).not.toHaveBeenCalled()
  } finally { wrapper.unmount() }
})

describe('项目卡片的身份和草稿保护', () => {
  const project = { ...projAlpha, project_id: 'a'.repeat(32), generation: 12 }
  const guard = '?project_id=' + project.project_id + '&generation=12'
  const changed = { status: 409, code: 'SCOPE_CHANGED', message: '项目身份或版本已变化，请刷新项目列表' }
  const stamp = 'f'.repeat(64)
  const dirty = { status: 409, code: 'DRAFTS_PRESENT', detail: stamp }

  beforeEach(() => {
    vi.mocked(api.get).mockImplementation(defaultGet([project]))
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('项目页停用时收到了成功通知，重新激活时用最新目录核对发布代次', async () => {
    const active = reactive({ projects: true })
    const other = { render: () => h('div', 'other') }
    const open = vi.fn()
    vi.stubGlobal('rtWorkspace', { open })
    const page = mount({
      setup: () => () => h(NConfigProvider, { locale: zhCN }, () =>
        h(KeepAlive, null, () => active.projects ? h(ProjectsPage) : h(other))),
    }, { attachTo: document.body })
    try {
      await flushPromises()
      active.projects = false
      route.path = '/usage'
      await flushPromises()
      const jobs = useJobsStore()
      for (const kind of ['export.game', 'project.update', 'project.create']) {
        const id = 'away-' + kind
        jobs.jobs.set(id, {
          id, kind, status: 'succeeded', payload: { name: 'alpha' },
          result: { project_id: project.project_id, generation: project.generation },
        } as never)
      }
      await flushPromises()
      expect(toastOk).not.toHaveBeenCalled()
      expect(open).not.toHaveBeenCalled()
      vi.mocked(api.get).mockImplementation(defaultGet([{ ...project, generation: 13 }]))
      route.path = '/projects'
      active.projects = true
      await flushPromises()
      expect(toastOk).toHaveBeenCalledTimes(2)
      expect(open).not.toHaveBeenCalled()
      expect(document.body.textContent).not.toContain('report:alpha')
      active.projects = false
      await flushPromises()
      active.projects = true
      await flushPromises()
      expect(toastOk).toHaveBeenCalledTimes(2)
    } finally { page.unmount() }
  })

  it('核对列表后建项会话返回 409，仅提示一次，不退回按名称打开', async () => {
    const open = vi.fn().mockRejectedValue(changed)
    vi.stubGlobal('rtWorkspace', { open })
    const legacy = vi.spyOn(useSessionStore(), 'open')
    vi.spyOn(useSessionStore(), 'refresh').mockResolvedValue()
    const page = mountPage()
    try {
      await flushPromises()
      useJobsStore().jobs.set('stale-open', {
        id: 'stale-open', kind: 'project.create', status: 'succeeded', payload: { name: 'alpha' },
        result: { project_id: project.project_id, generation: project.generation },
      } as never)
      await flushPromises()
      expect(open).toHaveBeenCalledExactlyOnceWith('alpha', '/overview', project.project_id)
      expect(toastError).toHaveBeenCalledExactlyOnceWith(expect.anything(), changed)
      expect(legacy).not.toHaveBeenCalled()
      expect(push).not.toHaveBeenCalled()
    } finally { page.unmount() }
  })

  it('打开、导出和报告使用卡片身份，导出被拒绝后不按名称重试', async () => {
    const open = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('rtWorkspace', { open })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    vi.mocked(api.post).mockRejectedValueOnce(changed).mockResolvedValueOnce({ job_id: 'guarded-export' })
    const page = mountPage()
    try {
      await flushPromises()
      clickBodyButton('打开')
      await flushPromises()
      expect(open).toHaveBeenCalledExactlyOnceWith('alpha', undefined, project.project_id)
      clickBodyButton('导出')
      await flushPromises()
      expect(api.post).toHaveBeenCalledExactlyOnceWith('/api/projects/alpha/export-zip' + guard)
      expect(toastError).toHaveBeenCalledWith(expect.anything(), changed)
      expect(track).not.toHaveBeenCalled()
      clickBodyButton('导出')
      await flushPromises()
      expect(api.post).toHaveBeenCalledTimes(2)
      expect(api.post).toHaveBeenLastCalledWith('/api/projects/alpha/export-zip' + guard)
      expect(track).toHaveBeenCalledExactlyOnceWith('guarded-export')
      clickBodyButton('更新报告')
      await flushPromises()
      expect(page.getComponent({ name: 'UpdateReportDialog' }).props()).toMatchObject({
        show: true, projectName: 'alpha', projectId: project.project_id, generation: 12,
      })
    } finally { page.unmount() }
  })

  it.each([
    { project_id: 'b'.repeat(32) },
    { generation: 13 },
  ])('重命名前读取到其他身份或代次 %o 时不接管该项目', async mismatch => {
    const get = defaultGet([project])
    vi.mocked(api.get).mockImplementation(async url => url.endsWith('/meta') ? { ...project, ...mismatch } : get(url))
    const page = mountPage()
    try {
      await flushPromises()
      clickBodyButton('重命名')
      await flushPromises()
      expect(warning).toHaveBeenCalledWith('项目已变化，请打开原项目并核对范围')
      expect(document.body.textContent).not.toContain('重命名项目')
      expect(api.patch).not.toHaveBeenCalled()
    } finally { page.unmount() }
  })

  it('重命名提交时遇到 409 保留输入，禁止自动更新代次重试', async () => {
    const get = defaultGet([project])
    vi.mocked(api.get).mockImplementation(async url => url.endsWith('/meta') ? project : get(url))
    vi.mocked(api.patch).mockRejectedValueOnce(changed)
    const page = mountPage()
    try {
      await flushPromises()
      clickBodyButton('重命名')
      await flushPromises()
      setBodyInput('项目名称', 'manual-name')
      clickBodyButton('保存')
      await flushPromises()
      expect(api.patch).toHaveBeenCalledExactlyOnceWith('/api/projects/alpha' + guard, { new_name: 'manual-name' })
      expect(toastError).toHaveBeenCalledWith(expect.anything(), changed)
      expect(document.querySelector<HTMLInputElement>('.n-modal input')?.value).toBe('manual-name')
      expect(toastOk).not.toHaveBeenCalled()
    } finally { page.unmount() }
  })

  async function confirmDelete() {
    clickBodyButton('删除')
    await flushPromises()
    clickBodyButton('确认')
    await flushPromises()
  }

  it('旧列表无身份参数时保留草稿确认使用独立查询参数', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.mocked(api.del).mockRejectedValueOnce(dirty).mockResolvedValueOnce({ job_id: 'legacy-retain' })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const page = mountPage()
    try {
      await flushPromises()
      await confirmDelete()
      expect(vi.mocked(api.del).mock.calls).toEqual([
        ['/api/projects/alpha'], ['/api/projects/alpha?retain_drafts=' + stamp],
      ])
      expect(track).toHaveBeenCalledExactlyOnceWith('legacy-retain')
    } finally { page.unmount() }
  })

  it.each(['取消', '保留', '修订再变化'] as const)('有未提交草稿时删除项目，选择%s', async choice => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(choice !== '取消')
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const newer = { ...dirty, detail: 'd'.repeat(64) }
    vi.mocked(api.del).mockRejectedValueOnce(dirty)
    if (choice === '保留') vi.mocked(api.del).mockResolvedValueOnce({ job_id: 'retained-delete' })
    if (choice === '修订再变化') vi.mocked(api.del).mockRejectedValueOnce(newer)
    const page = mountPage()
    try {
      await flushPromises()
      await confirmDelete()
      expect(confirm).toHaveBeenCalledExactlyOnceWith('项目有未提交的草稿。删除项目并保留草稿？')
      const target = '/api/projects/alpha' + guard
      expect(api.del).toHaveBeenNthCalledWith(1, target)
      expect(api.del).toHaveBeenCalledTimes(choice === '取消' ? 1 : 2)
      if (choice !== '取消') expect(api.del).toHaveBeenNthCalledWith(2, target + '&retain_drafts=' + stamp)
      if (choice === '保留') expect(track).toHaveBeenCalledExactlyOnceWith('retained-delete')
      else expect(track).not.toHaveBeenCalled()
      if (choice === '修订再变化') expect(toastError).toHaveBeenCalledWith(expect.anything(), newer)
      else expect(toastError).not.toHaveBeenCalled()
    } finally { page.unmount() }
  })

  it('草稿确认缺少修订凭据时拒绝删除，不弹出无效的保留确认', async () => {
    const confirm = vi.spyOn(window, 'confirm')
    const rejected = { ...dirty, detail: '' }
    vi.mocked(api.del).mockRejectedValueOnce(rejected)
    const page = mountPage()
    try {
      await flushPromises()
      await confirmDelete()
      expect(api.del).toHaveBeenCalledExactlyOnceWith('/api/projects/alpha' + guard)
      expect(confirm).not.toHaveBeenCalled()
      expect(toastError).toHaveBeenCalledWith(expect.anything(), rejected)
    } finally { page.unmount() }
  })

  it('仅按私有档案导出草稿，空记录及失败不下载，成功下载后释放链接', async () => {
    const profile = 'e'.repeat(64)
    vi.spyOn(drafts, 'draftProfile').mockReturnValue(profile)
    const archive = { records: [{ project_id: project.project_id, generation: 12, language: 'zh-Hans',
      resource: 'texts', revision: 3, value: { text: 'fixture' } }] }
    vi.mocked(api.post).mockResolvedValueOnce({ records: [] }).mockRejectedValueOnce(changed).mockResolvedValueOnce(archive)
    const create = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:fixture')
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const download = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const page = mountPage()
    try {
      await flushPromises()
      clickBodyButton('草稿 · 导出')
      await flushPromises()
      expect(info).toHaveBeenCalledWith('当前草稿为空')
      clickBodyButton('草稿 · 导出')
      await flushPromises()
      expect(toastError).toHaveBeenCalledWith(expect.anything(), changed)
      expect(create).not.toHaveBeenCalled()
      expect(download).not.toHaveBeenCalled()
      vi.useFakeTimers()
      clickBodyButton('草稿 · 导出')
      await flushPromises()
      expect(api.post).toHaveBeenCalledTimes(3)
      for (const call of vi.mocked(api.post).mock.calls)
        expect(call).toEqual(['/api/home/drafts/archive', { profile }])
      expect(download).toHaveBeenCalledOnce()
      const link = download.mock.contexts[0] as HTMLAnchorElement
      expect(link.download).toBe('drafts.json')
      expect(link.href).toBe('blob:fixture')
      const blob = create.mock.calls[0][0] as Blob
      expect(blob.type).toBe('application/json')
      expect(revoke).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(60000)
      expect(revoke).toHaveBeenCalledExactlyOnceWith('blob:fixture')
      vi.useRealTimers()
      const serialized = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result))
        reader.onerror = () => reject(reader.error)
        reader.readAsText(blob)
      })
      expect(JSON.parse(serialized)).toEqual(archive)
    } finally { page.unmount() }
  })
})
