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
