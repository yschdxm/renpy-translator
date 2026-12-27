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
import type { ProjectItem } from '../src/stores/projects'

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
  default: {
    props: ['show', 'projectName'],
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
  useMessage: () => ({ warning }),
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

describe('ProjectsPage 首启空态引导', () => {
  it('未配置模型时引导配置模型；已配置模型时引导新建项目，可收起', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([]))
    const session = useSessionStore()
    session.hasTranslator = false
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.text()).toContain('新手引导')
    await wrapper.findAll('button').find(b => b.text() === '配置模型')!.trigger('click')
    expect(push).toHaveBeenCalledWith('/settings?new=1')

    session.hasTranslator = true
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '不再显示')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('暂无项目')
    expect(localStorage.getItem('rt.onboarding.firstRun.dismissed')).toBe('1')
    wrapper.unmount()
  })
})

describe('ProjectsPage 项目列表与基础操作', () => {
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
    await flushPromises()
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
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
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

  it('监听项目建项与更新任务终态：建项自动打开并跳转概览，更新弹出报告', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
    const session = useSessionStore()
    const openSpy = vi.spyOn(session, 'open').mockResolvedValue()
    vi.spyOn(session, 'refresh').mockResolvedValue()
    const jobs = useJobsStore()

    const wrapper = mountPage()
    await flushPromises()

    jobs.jobs.set('job-c1', {
      id: 'job-c1', kind: 'project.create', status: 'succeeded',
      progress: 1, message: '', error: '', traceback: '', payload: { name: 'alpha' },
      result: null, created_at: '', updated_at: '',
    } as never)
    await flushPromises()
    expect(openSpy).toHaveBeenCalledWith('alpha')
    expect(push).toHaveBeenCalledWith('/overview')

    jobs.jobs.set('job-u1', {
      id: 'job-u1', kind: 'project.update', status: 'succeeded',
      progress: 1, message: '', error: '', traceback: '', payload: { name: 'alpha' },
      result: null, created_at: '', updated_at: '',
    } as never)
    await flushPromises()
    expect(document.body.textContent).toContain('report:alpha')
    wrapper.unmount()
  })

  it('响应 ?dialog=create、?dialog=import、?repair=alpha 路由触发并清理 query', async () => {
    vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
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

    route.query = { repair: 'alpha' }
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
    route.query = { repair: 'alpha' }
    const wrapper = mountPage()
    try {
      await flushPromises()
      expect(replace).not.toHaveBeenCalled()
      expect(api.get).not.toHaveBeenCalledWith('/api/backups')
      projects.resolve([projAlpha])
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
      expect(url).toBe('/api/projects/alpha/update-zip')
      expect(form.get('file')).toBe(file)
      expect(form.get('backup')).toBe('true')
      expect(useUploadsStore().ofKind('update')?.label).toContain('修复项目')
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
  vi.mocked(api.get).mockImplementation(defaultGet([projAlpha]))
  const session = useSessionStore()
  const open = vi.spyOn(session, 'open').mockResolvedValue()
  vi.spyOn(session, 'refresh').mockResolvedValue()
  const wrapper = mountPage()
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '新建项目')!.trigger('click')
    await flushPromises()
    useJobsStore().jobs.set('prior-create', {
      id: 'prior-create', kind: 'project.create', status: 'succeeded', payload: { name: 'alpha' },
    } as never)
    await flushPromises()
    expect(open).not.toHaveBeenCalled()
    expect(push).not.toHaveBeenCalledWith('/overview')
    expect(document.body.querySelector('.n-modal')?.textContent).toContain('新建项目')
  } finally { wrapper.unmount() }
})


it('桌面选择本地 APK 和分包只提交路径，不上传文件', async () => {
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  vi.mocked(nativeReady).mockResolvedValue(true)
  vi.mocked(api.post).mockResolvedValue({ job_id: 'direct' })
  vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
  const pick = vi.fn().mockResolvedValue(['D:/发行包/main.apk', 'E:/data/images.rpa'])
  vi.stubGlobal('pywebview', { api: { pick_game_files: pick } })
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
    expect(api.post).toHaveBeenCalledWith('/api/projects/create', expect.objectContaining({
      name: 'local', game_files: ['D:/发行包/main.apk', 'E:/data/images.rpa'],
    }))
    expect(api.postFormProgress).not.toHaveBeenCalled()
  } finally {
    wrapper.unmount()
    vi.unstubAllGlobals()
  }
})


it('桌面导入项目包只提交本机选中的 ZIP 路径', async () => {
  vi.mocked(nativeReady).mockResolvedValue(true)
  vi.stubGlobal('pywebview', { api: { pick_zip: vi.fn(async () => 'D:/demo-project.zip') } })
  vi.mocked(api.get).mockImplementation(defaultGet([]))
  vi.mocked(api.postForm).mockResolvedValue({ job_id: 'local-import' })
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
    expect(body.has('file')).toBe(false)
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
  vi.stubGlobal('pywebview', { api: { pick_game_files: pick } })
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
