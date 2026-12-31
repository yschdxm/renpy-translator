import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, h } from 'vue'
import { NMessageProvider } from 'naive-ui'
import JobsDrawer from '../src/components/JobsDrawer.vue'
import JobProgressDialog from '../src/components/JobProgressDialog.vue'
import ErrorCard from '../src/components/ErrorCard.vue'
import UploadProgressDialog from '../src/components/UploadProgressDialog.vue'
import LiveActivityLine from '../src/components/LiveActivityLine.vue'
import { useJobsStore, type JobView } from '../src/stores/jobs'
import { useUploadsStore } from '../src/stores/uploads'

const apiMocks = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  copyWithFeedback: vi.fn(),
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))

vi.mock('../src/api/client', async () => {
  const actual = await vi.importActual<typeof import('../src/api/client')>('../src/api/client')
  return {
    ...actual,
    api: {
      ...actual.api,
      get: apiMocks.get,
      post: apiMocks.post,
    },
    copyWithFeedback: apiMocks.copyWithFeedback,
    toastError: apiMocks.toastError,
    toastOk: apiMocks.toastOk,
  }
})

class FakeEventSource extends EventTarget {
  close = vi.fn()
  send(kind: string, data: object) {
    this.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }))
  }
}

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div>home</div>' } },
      { path: '/dialogue', component: { template: '<div>dialogue</div>' } },
      { path: '/strings', component: { template: '<div>strings</div>' } },
      { path: '/names', component: { template: '<div>names</div>' } },
      { path: '/projects', component: { template: '<div>projects</div>' } },
      { path: '/export', component: { template: '<div>export</div>' } },
    ],
  })
}

function mountInProviders(comp: any, props: Record<string, any>, router = makeRouter(), slots?: any) {
  const Host = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(comp, props, slots),
      })
    },
  })
  return mount(Host, {
    attachTo: document.body,
    global: { plugins: [router] },
  })
}

function makeJob(overrides: Partial<JobView> = {}): JobView {
  return {
    id: 'job-1',
    kind: 'texts.translate-all.dialogue',
    label: '对话翻译任务',
    status: 'running',
    progress: 0.35,
    stage: '正在翻译第 1 批',
    logs: [],
    error: null,
    result: null,
    question: null,
    payload: null,
    dialogOpen: true,
    sseFailed: false,
    cancelling: false,
    activity: null,
    ...overrides,
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.stubGlobal('EventSource', FakeEventSource)
  apiMocks.get.mockReset()
  apiMocks.get.mockResolvedValue([])
  apiMocks.post.mockReset()
  apiMocks.copyWithFeedback.mockReset()
  apiMocks.toastError.mockReset()
  apiMocks.toastOk.mockReset()
  document.body.innerHTML = ''
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('JobsDrawer', () => {
  function cachedCenter() {
    return mount(defineComponent({
      data: () => ({ active: true }),
      components: { NMessageProvider, JobsDrawer },
      template: '<NMessageProvider><KeepAlive><JobsDrawer v-if="active" embedded show /></KeepAlive></NMessageProvider>',
    }), { global: { plugins: [makeRouter()] } })
  }

  it('刚结束的任务保留服务端时间，优先出现在今天，历史快照和实时事件只占一行', async () => {
    const store = useJobsStore()
    const now = new Date().toISOString()
    const first = makeJob({ id: 'first', label: '刚刚完成', status: 'succeeded', created_at: now })
    const second = makeJob({ id: 'second', label: '刚刚失败', status: 'failed', created_at: now })
    store.track(first.id, first, false)
    store.track(second.id, { ...second, created_at: undefined }, false)
    apiMocks.get.mockResolvedValue([second, first, makeJob({
      id: 'previous', label: '老任务', status: 'succeeded', created_at: '2020-02-03T00:00:00',
    })])
    const wrapper = cachedCenter()
    try {
      await flushPromises()
      expect(store.jobs.get(first.id)?.created_at).toBe(now)
      expect(wrapper.findAll('.section-title').map(s => s.text())).toEqual(['今天', '更早'])
      const rows = wrapper.findAll('.task-row')
      expect(rows).toHaveLength(3)
      expect(rows[0]!.text()).toContain('刚刚失败')
      expect(rows[1]!.text()).toContain('刚刚完成')
      expect(rows[2]!.text()).toContain('老任务')
      expect(rows[0]!.get('.task-label__meta').text()).toMatch(/\d+:\d+/)
    } finally { wrapper.unmount() }
  })

  it('缓存任务中心返回时刷新一次，失败保留列表，首次失败不显示空历史', async () => {
    apiMocks.get.mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce([makeJob({ id: 'old', status: 'failed', label: '旧任务',
        history_only: true, owner_kind: 'unknown', payload: { resume_version: 1 } })])
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce([])
    const wrapper = cachedCenter()
    try {
      await flushPromises()
      expect(apiMocks.get).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('加载失败')
      expect(wrapper.text()).not.toContain('还没有任务记录')
      const retry = () => wrapper.findAll('button').find(b => b.text() === '重试')!.trigger('click')
      await retry()
      await flushPromises()
      expect(wrapper.text()).toContain('旧任务')
      expect(wrapper.text()).toContain('只读')
      expect(wrapper.text()).toContain('未归属')
      expect(wrapper.text()).not.toContain('重试未完成条目')
      await wrapper.setData({ active: false })
      await wrapper.setData({ active: true })
      await flushPromises()
      expect(apiMocks.get).toHaveBeenCalledTimes(3)
      expect(wrapper.text()).toContain('加载失败')
      expect(wrapper.text()).toContain('旧任务')
      await retry()
      await flushPromises()
      expect(wrapper.text()).toContain('还没有任务记录')
      expect(wrapper.text()).not.toContain('加载失败')
    } finally { wrapper.unmount() }
  })

  it('返回缓存的任务中心会加载离开期间新增的记录', async () => {
    const wrapper = cachedCenter()
    try {
      await flushPromises()
      await wrapper.setData({ active: false })
      apiMocks.get.mockResolvedValue([makeJob({ id: 'new', status: 'succeeded', label: '后台任务',
        owner_kind: 'unknown', history_only: true, history_project: '原项目' })])
      await wrapper.setData({ active: true })
      await flushPromises()
      expect(apiMocks.get).toHaveBeenCalledTimes(2)
      expect(wrapper.text()).toContain('原项目 · 后台任务')
      expect(wrapper.text()).not.toContain('未归属')
    } finally { wrapper.unmount() }
  })

  it('updates saved and running job titles when the UI language changes', async () => {
    const jobsStore = useJobsStore()
    apiMocks.get.mockResolvedValue([
      makeJob({ id: 'saved', kind: 'texts.translate-all.ui', label: '全部翻译（字符串，921 条）', status: 'succeeded' }),
      makeJob({ id: 'names', kind: 'names.translate-all.both', label: '全部翻译+分析（人名）', status: 'succeeded' }),
      makeJob({ id: 'custom', label: '取消', status: 'succeeded' }),
    ])
    jobsStore.track('running', makeJob({ id: 'running', label: '全部翻译（对话，117455 条）' }), false)
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: '<NMessageProvider><JobsDrawer :show="open" /></NMessageProvider>',
      components: { NMessageProvider, JobsDrawer },
    })
    const wrapper = mount(Host, { attachTo: document.body, global: { plugins: [makeRouter()] } })
    try {
      wrapper.vm.open = true
      await flushPromises()
      const titles = () => Array.from(document.querySelectorAll('.task-label__name'), node => node.textContent)
      expect(titles()).toEqual([
        '全部翻译（对话，117455 条）', '全部翻译（字符串，921 条）', '全部翻译+分析（人名）', '取消',
      ])
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(titles()).toEqual([
        'Translate all (Dialogue, 117,455 entries)', 'Translate all (Strings, 921 entries)',
        'Translate and analyze all (Names)', '取消',
      ])
      expect(document.body.textContent).toContain('In progress (1)')
      expect(document.body.textContent).toContain('Done')
      expect(jobsStore.history[0].label).toBe('全部翻译（字符串，921 条）')
      expect(apiMocks.get).toHaveBeenCalledExactlyOnceWith('/api/jobs?limit=50')
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('opens empty, fetches history and marks failed tasks seen', async () => {
    apiMocks.get.mockResolvedValue([])
    const jobsStore = useJobsStore()
    jobsStore.track('f1', { kind: 'names.review', status: 'running' }, false)
    ;(jobsStore.channels.get('f1') as unknown as FakeEventSource).send('status', { status: 'failed', error: 'boom' })
    expect(jobsStore.failedInView).toHaveLength(1)

    const router = makeRouter()
    const updates: boolean[] = []
    const wrapper = mountInProviders(JobsDrawer, {
      show: false,
      'onUpdate:show': (v: boolean) => updates.push(v),
    }, router)

    await wrapper.setProps({})
    const drawerHost = wrapper.findComponent(JobsDrawer)
    // Open via parent prop update
    wrapper.unmount()

    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><JobsDrawer v-model:show="open" /></NMessageProvider>`,
      components: { NMessageProvider, JobsDrawer },
    })
    const w = mount(Host, { attachTo: document.body, global: { plugins: [router] } })
    apiMocks.get.mockResolvedValue([])
    w.vm.open = true
    await flushPromises()
    expect(apiMocks.get).toHaveBeenCalledWith('/api/jobs?limit=50')
    expect(jobsStore.failedInView).toHaveLength(0)

    // New failure while drawer is open is also marked seen
    jobsStore.track('f2', { kind: 'names.review', status: 'running' }, false)
    const stream = jobsStore.channels.get('f2') as unknown as FakeEventSource
    stream.send('status', { status: 'failed', error: 'late fail' })
    await flushPromises()
    expect(jobsStore.failedInView).toHaveLength(0)

    // Remove jobs so empty state would show
    jobsStore.dismiss('f1')
    jobsStore.dismiss('f2')
    await flushPromises()
    expect(document.body.textContent).toContain('还没有任务记录')
    w.unmount()
  })

  it('merges waiting, running, upload and grouped history rows with real actions', async () => {
    const now = new Date()
    const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
    const todayIso = new Date(startToday + 60_000).toISOString()
    const yesterdayIso = new Date(startToday - 3600_000).toISOString()
    const earlierIso = new Date(startToday - 5 * 86400_000).toISOString()

    apiMocks.get.mockResolvedValue([
      {
        id: 'live-dup',
        kind: 'texts.translate-all.dialogue',
        label: '历史旧版本',
        status: 'failed',
        created_at: todayIso,
      },
      {
        id: 'hist-ok',
        kind: 'texts.translate-all.ui',
        label: 'UI 翻译',
        status: 'succeeded',
        created_at: todayIso,
        result: { translated: 10, total: 10 },
      },
      {
        id: 'hist-fail-reissue',
        kind: 'texts.translate-all.dialogue',
        label: '失败可重发',
        status: 'failed',
        error: '429 rate limit',
        payload: { resume_version: 1 },
        created_at: yesterdayIso,
      },
      {
        id: 'hist-fail-noreissue',
        kind: 'texts.translate-page.dialogue',
        label: '失败不可重发',
        status: 'interrupted',
        created_at: earlierIso,
      },
      {
        id: 'hist-unknown',
        kind: 'custom.unknown',
        label: '',
        status: 'cancelled',
        created_at: 'not-a-date',
      },
      {
        id: 'hist-no-date',
        kind: 'export.game',
        label: '导出',
        status: 'custom_status',
      },
    ])

    const jobsStore = useJobsStore()
    const uploadsStore = useUploadsStore()
    uploadsStore.tasks.set('u1', {
      id: 'u1',
      kind: 'create',
      label: 'demo.zip',
      pct: 0.4,
      status: 'uploading',
      error: '',
      dialogOpen: false,
    })
    jobsStore.track('wait-1', {
      kind: 'names.review',
      label: '审查',
      status: 'waiting_input',
      created_at: todayIso,
    } as any, false)
    jobsStore.track('live-dup', {
      kind: 'texts.translate-all.dialogue',
      label: '实时对话翻译',
      status: 'running',
      progress: 0.55,
      stage: '批次 2/4',
    }, false)
    const stream = jobsStore.channels.get('live-dup') as unknown as FakeEventSource
    stream.send('activity', { kind: 'content', label: '生成中', text: '首段译文', request_id: 'a', seq: 1, version: 1 })
    stream.send('stopping', { immediate: false })

    const router = makeRouter()
    const onShow = vi.fn()
    const Host = defineComponent({
      data: () => ({ open: false }),
      template: `<NMessageProvider><JobsDrawer v-model:show="open" @update:show="onShow" /></NMessageProvider>`,
      methods: { onShow },
      components: { NMessageProvider, JobsDrawer },
    })
    const wrapper = mount(Host, { attachTo: document.body, global: { plugins: [router] } })
    wrapper.vm.open = true
    await flushPromises()

    const text = document.body.textContent || ''
    expect(text).toContain('等待你确认（1）')
    expect(text).toContain('进行中（2）')
    expect(text).toContain('demo.zip（上传中）')
    expect(text).toContain('批次 2/4')
    expect(text).toContain('首段译文')
    stream.send('activity', { kind: 'content', label: '生成中', text: '后续译文', request_id: 'a', seq: 2, version: 2 })
    await flushPromises()
    expect(document.body.textContent).toContain('后续译文')
    expect(text).toContain('今天')
    expect(text).toContain('昨天')
    expect(text).toContain('更早')
    expect(text).toContain('成功 10/10')
    expect(text).toContain('请在原页面重新选择范围')
    expect(text).toContain('已取消')
    expect(text).toContain('custom_status')

    // Click copy error
    const buttons = Array.from(document.body.querySelectorAll('button'))
    const copyBtn = buttons.find((b) => b.textContent?.trim() === '复制')!
    copyBtn.click()
    expect(apiMocks.copyWithFeedback).toHaveBeenCalledWith(expect.anything(), '429 rate limit')

    // Click reissue -> returns job_id: null
    apiMocks.post.mockResolvedValueOnce({ job_id: null, message: '已全部完成' })
    const reissueBtn = buttons.find((b) => b.textContent?.trim() === '重试未完成条目')!
    reissueBtn.click()
    reissueBtn.click()
    await flushPromises()
    expect(apiMocks.post.mock.calls.filter(([url]) => url === '/api/jobs/hist-fail-reissue/resume')).toHaveLength(1)
    expect(apiMocks.post).toHaveBeenCalledWith('/api/jobs/hist-fail-reissue/resume')

    // Click reissue -> returns new job_id
    apiMocks.post.mockResolvedValueOnce({ job_id: 'resumed-1' })
    reissueBtn.click()
    await flushPromises()
    expect(jobsStore.jobs.get('resumed-1')?.dialogOpen).toBe(true)
    expect(apiMocks.toastOk).toHaveBeenCalledWith(expect.anything(), '已重新发起任务')

    // Reopen drawer and test reissue error
    wrapper.vm.open = true
    await flushPromises()
    apiMocks.post.mockRejectedValueOnce(new Error('network fail'))
    const reissueBtn2 = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '重试未完成条目')!
    reissueBtn2.click()
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Click open detail on waiting task
    const openConfirm = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('打开确认'))!
    openConfirm.click()
    expect(jobsStore.jobs.get('wait-1')?.dialogOpen).toBe(true)

    // Click open detail on upload row closes drawer and opens upload dialog
    const detailBtns = Array.from(document.body.querySelectorAll('button'))
      .filter((b) => b.textContent?.trim() === '详情')
    detailBtns[0].click()
    await flushPromises()
    expect(uploadsStore.dialogId).toBe('u1')

    // Reopen drawer and click page navigation
    wrapper.vm.open = true
    await flushPromises()
    const pageBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '页面')!
    pageBtn.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/strings')

    wrapper.unmount()
  })
})

describe('JobProgressDialog', () => {
  it('Android 导出只用总进度条，下载量显示在上方状态行且不附百分比', async () => {
    const store = useJobsStore()
    store.track('apk', { kind: 'export.game', label: '导出游戏' })
    const stream = store.channels.get('apk') as unknown as FakeEventSource
    const wrapper = mountInProviders(JobProgressDialog, { job: store.jobs.get('apk') })
    try {
      const bars = () => [...document.querySelectorAll('[role="progressbar"]')].map(el => el.getAttribute('aria-valuenow'))
      stream.send('progress', { value: .55, text: '正在下载 JDK... (1/4 MiB)' })
      await flushPromises()
      expect(bars()).toEqual(['55'])
      const status = () => document.querySelector('.job-dialog__body > :first-child')!.textContent
      expect(status()).toContain('正在下载 JDK... (1/4 MiB)')
      expect(status()).not.toContain('%')
      await applyPreferences({ ui_locale: 'en' })
      stream.send('progress', { value: .98, text: '正在下载 Gradle Maven... (512 KiB)' })
      await flushPromises()
      expect(bars()).toEqual(['98'])
      expect(status()).toContain('Download Gradle Maven... (512 KiB)')
      expect(status()).not.toContain('%')
      stream.send('progress', { value: .98, text: '正在运行 RAPT 和 Gradle...' })
      await flushPromises()
      expect(bars()).toEqual(['98'])
      stream.send('status', { status: 'succeeded' })
      await flushPromises()
      expect(bars()).toEqual(['100'])
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  const scrollTo = vi.fn()
  beforeEach(() => {
    scrollTo.mockClear()
    Object.defineProperty(HTMLElement.prototype, 'scrollTo', { configurable: true, value: scrollTo })
  })
  afterEach(() => { Reflect.deleteProperty(HTMLElement.prototype, 'scrollTo') })

  it('重新打开已有日志时定位到末行，翻看历史时暂停跟随，回到底部后继续', async () => {
    const store = useJobsStore()
    store.track('scroll', { kind: 'embedded.scan' }, false)
    const stream = store.channels.get('scroll') as unknown as FakeEventSource
    const append = (seq: number) => stream.send('log', { seq, time: '12:00:01', category: 'stage', text: '扫描 ' + seq })
    append(1)
    store.openDialog('scroll')
    const wrapper = mountInProviders(JobProgressDialog, { job: store.jobs.get('scroll') })
    try {
      await flushPromises()
      expect(scrollTo).toHaveBeenCalled()
      const log = document.querySelector<HTMLElement>('[role="log"]')!
      Object.defineProperties(log, { scrollHeight: { value: 600 }, clientHeight: { value: 200 } })
      log.scrollTop = 160
      log.dispatchEvent(new Event('scroll'))
      scrollTo.mockClear()
      append(2)
      await flushPromises()
      expect(log.textContent).toContain('扫描 2')
      expect(scrollTo).not.toHaveBeenCalled()
      log.scrollTop = 399.5
      log.dispatchEvent(new Event('scroll'))
      append(3)
      await flushPromises()
      expect(scrollTo).toHaveBeenCalledWith({ top: 600 })
    } finally {
      wrapper.unmount()
    }
  })

  it('导出部分成功时分开展示已保存的文件和失败平台，查看不发起重试', async () => {
    const job = makeJob({
      kind: 'export.game', status: 'failed', dialogOpen: true,
      result: { packages: { pc: 'sample-translated-b1-pc.zip' }, platform_errors: { android: 'SDK unavailable' } },
    })
    const w = mountInProviders(JobProgressDialog, { job })
    await flushPromises()
    expect(document.body.textContent).toContain('sample-translated-b1-pc.zip')
    expect(document.body.textContent).toContain('SDK unavailable')
    expect(document.body.textContent).toContain('重试原任务')
    expect(apiMocks.post).not.toHaveBeenCalled()
    w.unmount()
  })

  it('relocalizes titles, progress from SSE and activity labels while preserving game text', async () => {
    const jobsStore = useJobsStore()
    jobsStore.track('localized', makeJob({
      id: 'localized', label: '全部翻译（对话，117455 条）',
    }), true)
    const job = jobsStore.jobs.get('localized')!
    const wrapper = mountInProviders(JobProgressDialog, { job })
    try {
      const stream = jobsStore.channels.get(job.id) as unknown as FakeEventSource
      stream.send('log', { seq: 1, time: '13:05:10', category: 'start', text: job.label })
      stream.send('log', { seq: 2, time: '13:05:11', category: 'batch', text: '已处理 4/10，成功 3，待重试 1（第 2 批 · 4 条）' })
      stream.send('progress', { value: 0.4, text: '已处理 4/10，成功 3，待重试 1（第 2 批 · 4 条）' })
      stream.send('activity', { kind: 'content', label: '生成中', text: '取消', request_id: 'activity', seq: 1, version: 1 })
      await flushPromises()
      expect(document.body.textContent).toContain('全部翻译（对话，117455 条）')
      expect(document.body.textContent).toContain('已处理 4/10，成功 3，待重试 1')
      const log = document.querySelector('[role="log"]')!
      expect(log.textContent).toContain('13:05:10')
      expect(log.textContent).toContain('开始')
      expect(scrollTo).toHaveBeenCalled()

      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(document.body.textContent).toContain('Translate all (Dialogue, 117,455 entries)')
      expect(document.body.textContent).toContain('Processed 4/10')
      expect(document.body.textContent).toContain('Batch 2')
      expect(log.textContent).toContain('Start')
      expect(log.textContent).toContain('Processed 4/10')
      expect(document.querySelector('.live-activity__label')?.textContent).not.toBe('生成中')
      expect(document.querySelector('.live-activity__tail-inner')?.textContent).toBe('取消')
      expect(job.stage).toBe('已处理 4/10，成功 3，待重试 1（第 2 批 · 4 条）')
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('导出任务只提供普通取消，等待接口返回期间防止重复提交', async () => {
    const store = useJobsStore()
    store.track('export', { kind: 'export.game', label: '导出游戏' })
    const wrapper = mountInProviders(JobProgressDialog, { job: store.jobs.get('export') })
    await flushPromises()
    expect(document.body.textContent).not.toContain('立即中止')
    const cancel = Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === '取消任务')!
    let resolve!: () => void
    apiMocks.post.mockReturnValueOnce(new Promise<void>(done => { resolve = done }))
    cancel.click()
    cancel.click()
    await flushPromises()
    expect(cancel.disabled).toBe(true)
    expect(apiMocks.post).toHaveBeenCalledExactlyOnceWith('/api/jobs/export/cancel')
    resolve()
    await flushPromises()
    expect(cancel.textContent).toContain('取消中…')
    wrapper.unmount()
  })

  it('renders running translation job, activity, sseFailed retry, cancelling and cancel action', async () => {
    const jobsStore = useJobsStore()
    jobsStore.track('t1', makeJob({
      id: 't1',
      kind: 'texts.translate-all.dialogue',
      status: 'running',
      progress: 0.4,
      stage: '正在翻译',
      logs: ['line 1', 'line 2'],
      sseFailed: true,
      activity: { kind: 'streaming', label: 'AI 响应', text: '译文片段' },
    }), true)
    const job = jobsStore.jobs.get('t1')!
    job.sseFailed = true
    job.logs.push('line 1', 'line 2')
    job.activity = { kind: 'streaming', label: 'AI 响应', text: '译文片段', request_id: 'r1', attempt: 1, seq: 1, started_at: Date.now() / 1000, version: 1 }
    const retrySpy = vi.spyOn(jobsStore, 'retry').mockImplementation(() => {})
    const cancelSpy = vi.spyOn(jobsStore, 'cancel').mockRejectedValueOnce(new Error('cancel err'))

    const wrapper = mountInProviders(JobProgressDialog, { job })
    await flushPromises()
    const text = document.body.textContent || ''
    expect(text).toContain('运行中')
    expect(text).toContain('停止与重试')
    expect(text).toContain('进度推送连接中断')
    expect(text).toContain('line 2')

    const retryBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '重连')!
    retryBtn.click()
    expect(retrySpy).toHaveBeenCalledWith('t1')

    const cancelBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '本批完成后停止')!
    cancelBtn.click()
    await flushPromises()
    expect(cancelSpy).toHaveBeenCalledWith('t1')
    expect(apiMocks.toastError).toHaveBeenCalled()

    cancelBtn.click()
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/jobs/t1/cancel')
    expect(document.body.textContent).toContain('等待本批完成…')
    expect(document.body.textContent).toContain('译文片段')
    const stream = jobsStore.channels.get('t1') as unknown as FakeEventSource
    stream.send('stopping', { immediate: false })
    const next = { ...job.activity, kind: 'content', text: '本批仍在生成', seq: 2, version: 2 }
    stream.send('activity', next)
    await flushPromises()
    expect(document.body.textContent).toContain('本批仍在生成')
    const abort = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '立即中止')!
    apiMocks.post.mockRejectedValueOnce(new Error('abort err'))
    abort.click()
    await flushPromises()
    expect(job.cancelling).toBe(true)
    expect(abort.disabled).toBe(false)
    expect(document.body.textContent).toContain('本批仍在生成')
    abort.click()
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/jobs/t1/cancel?immediate=true')
    expect(abort.disabled).toBe(true)
    stream.send('activity', { ...next, seq: 3, version: 3 })
    await flushPromises()
    expect(job.activity).toBeNull()
    expect(document.body.textContent).not.toContain('本批仍在生成')
    expect(document.body.textContent).toContain('正在取消')

    wrapper.unmount()
  })

  it('handles embedded_review slot, terminal states, finished event and close/dismiss', async () => {
    const jobsStore = useJobsStore()
    jobsStore.track('rev-1', makeJob({
      id: 'rev-1',
      kind: 'embedded.scan',
      status: 'waiting_input',
      question: { type: 'embedded_review' },
      progress: 0.8,
      stage: '等待人工确认',
    }), true)
    const job = jobsStore.jobs.get('rev-1')!
    const finished = vi.fn()
    const wrapper = mountInProviders(
      JobProgressDialog,
      { job, onFinished: finished },
      makeRouter(),
      { question: () => h('div', { class: 'slot-q' }, 'REVIEW_SLOT') },
    )
    await flushPromises()
    expect(document.body.textContent).toContain('REVIEW_SLOT')
    expect(document.body.textContent).toContain('等待确认')

    // Transition to interrupted
    job.status = 'interrupted'
    job.error = 'server restarted'
    await flushPromises()
    expect(finished).toHaveBeenCalledWith(job)
    expect(document.body.textContent).toContain('被中断（服务重启）')
    expect(document.body.textContent).toContain('服务重启导致任务中断')

    // Close button dismisses terminal job
    const closeBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '关闭')!
    closeBtn.click()
    await flushPromises()
    expect(jobsStore.jobs.has('rev-1')).toBe(false)

    wrapper.unmount()
  })

  it('shows succeeded summary and hides stale 正在 stage', async () => {
    const jobsStore = useJobsStore()
    jobsStore.track('ok-1', makeJob({
      id: 'ok-1',
      status: 'succeeded',
      progress: 1,
      stage: '正在保存',
      result: { sent: 5, decided: 4, manual_needed: 1, manual_skipped: 2, cache_reused: 1, failed: 0 },
    }), true)
    const wrapper = mountInProviders(JobProgressDialog, { job: jobsStore.jobs.get('ok-1')! })
    await flushPromises()
    const text = document.body.textContent || ''
    expect(text).toContain('已完成')
    expect(text).toContain('送审 5')
    expect(text).not.toContain('正在保存')
    wrapper.unmount()
  })
})

describe('ErrorCard', () => {
  it('splits traceback detail, copies message/detail, opens route and handles reissue outcomes', async () => {
    const router = makeRouter()
    const handled = vi.fn()
    const jobsStore = useJobsStore()
    const job = makeJob({
      id: 'err-1',
      kind: 'texts.translate-all.dialogue',
      status: 'interrupted',
      error: '模型超时\nTraceback (most recent call last):\n  File "a.py", line 1',
      payload: { resume_version: 1 },
    })
    jobsStore.track('err-1', job, true)

    const wrapper = mountInProviders(ErrorCard, { job, onHandled: handled }, router)
    await flushPromises()
    expect(document.body.textContent).toContain('任务失败（服务重启中断）')
    try {
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(document.body.textContent).toContain('Task interrupted by a service restart')
      expect(document.body.textContent).not.toContain('服务重启中断')
    } finally {
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
    expect(document.body.textContent).toContain('模型超时')
    expect(document.body.textContent).not.toContain('File "a.py"')

    // Toggle technical detail
    const detailBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '技术详情')!
    detailBtn.click()
    await flushPromises()
    expect(document.body.textContent).toContain('File "a.py"')

    // Copy message & copy detail
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '复制错误信息')!.click()
    expect(apiMocks.copyWithFeedback).toHaveBeenCalledWith(expect.anything(), '模型超时')
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '复制技术详情')!.click()
    expect(apiMocks.copyWithFeedback).toHaveBeenCalledWith(
      expect.anything(),
      expect.stringContaining('Traceback (most recent call last):'),
    )

    // Reissue success
    apiMocks.post.mockResolvedValueOnce({ job_id: 'err-2' })
    const reissueBtn = Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '重试未完成条目')!
    reissueBtn.click()
    await flushPromises()
    expect(apiMocks.post).toHaveBeenCalledWith('/api/jobs/err-1/resume')
    expect(apiMocks.toastError.mock.calls).toEqual([])
    expect(jobsStore.jobs.has('err-2')).toBe(true)
    expect(handled).toHaveBeenCalledTimes(1)

    // Reissue returns null
    apiMocks.post.mockResolvedValueOnce({ job_id: null, message: '无可重试' })
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '重试未完成条目')!.click()
    await flushPromises()

    // Reissue fails
    apiMocks.post.mockRejectedValueOnce(new Error('500'))
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '重试未完成条目')!.click()
    await flushPromises()
    expect(apiMocks.toastError).toHaveBeenCalled()

    // Open page
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '打开页面')!.click()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/dialogue')
    expect(handled).toHaveBeenCalledTimes(2)

    wrapper.unmount()
  })

  it('本地化收尾失败前缀，保留原始错误和技术详情', async () => {
    await applyPreferences({ ui_locale: 'en' })
    const job = makeJob({ status: 'failed', error: '任务收尾失败: 取消\nTraceback (most recent call last):\n  error' })
    const wrapper = mountInProviders(ErrorCard, { job })
    try {
      await flushPromises()
      expect(document.body.textContent).toContain('Failed to finalize the task: 取消')
      expect(document.body.textContent).not.toContain('Traceback')
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('shows fallback message when traceback has no header text and needsNewSelection applies', async () => {
    const job = makeJob({
      id: 'err-fb',
      kind: 'names.translate-all.both',
      status: 'failed',
      error: 'Traceback (most recent call last):\n  RuntimeError: bad',
      payload: null,
    })
    const wrapper = mountInProviders(ErrorCard, { job })
    await flushPromises()
    expect(document.body.textContent).toContain('任务失败')
    expect(document.body.textContent).toContain('无法核实原范围，请打开页面重新选择。')
    wrapper.unmount()
  })
})

describe('UploadProgressDialog', () => {
  it('displays uploading, cancelled and failed states and handles cancel/close', async () => {
    const store = useUploadsStore()
    const wrapper = mountInProviders(UploadProgressDialog, {})
    expect(document.body.textContent).not.toContain('上传任务')

    store.tasks.set('up-1', {
      id: 'up-1',
      kind: 'create',
      label: 'game.zip',
      pct: 0.5,
        transfer: '(1/2 MiB)',
      status: 'uploading',
      error: '',
      dialogOpen: true,
    })
    store.openDialog('up-1')
    await flushPromises()
    expect(document.body.textContent).toContain('game.zip')
    expect(document.body.textContent).toContain('上传中')
      expect(document.body.textContent).toContain('(1/2 MiB)')
    expect(document.body.textContent).toContain('关闭（后台继续）')

    const cancelSpy = vi.spyOn(store, 'cancel')
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '取消上传')!.click()
    expect(cancelSpy).toHaveBeenCalledWith('up-1')

    // Close while uploading keeps it in background
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.includes('关闭'))!.click()
    await flushPromises()
    expect(store.backgroundTasks).toHaveLength(1)

    // Cancelled state
    store.tasks.get('up-1')!.status = 'cancelled'
    store.tasks.get('up-1')!.error = '已取消上传'
    store.openDialog('up-1')
    await flushPromises()
    expect(document.body.textContent).toContain('已取消')
    expect(document.body.textContent).toContain('上传未完成')

    // Failed state
    store.tasks.get('up-1')!.status = 'failed'
    store.tasks.get('up-1')!.error = '网络中断'
    await flushPromises()
    expect(document.body.textContent).toContain('失败')
    expect(document.body.textContent).toContain('网络中断')

    // Close terminal task removes it
    Array.from(document.body.querySelectorAll('button'))
      .find((b) => b.textContent?.trim() === '关闭')!.click()
    await flushPromises()
    expect(store.tasks.size).toBe(0)

    wrapper.unmount()
  })
})

describe('LiveActivityLine', () => {
  it('ticks waiting/thinking_state durations and renders streaming tail when active', async () => {
    vi.useFakeTimers()
    const baseSec = Date.now() / 1000
    const wrapper = mount(LiveActivityLine, {
      props: { activity: null, active: true },
    })
    expect(wrapper.find('.live-activity').exists()).toBe(false)

    await wrapper.setProps({
      activity: { kind: 'waiting', started_at: baseSec - 5 },
      active: true,
    })
    expect(wrapper.text()).toContain('等待模型响应 · 已等待 00:05')

    vi.advanceTimersByTime(3000)
    await flushPromises()
    expect(wrapper.text()).toContain('等待模型响应 · 已等待 00:08')

    await wrapper.setProps({
      activity: { kind: 'thinking_state', label: '深度推理', started_at: baseSec - 61 },
      active: true,
    })
    expect(wrapper.text()).toContain('深度推理 · 已等待 01:')

    await wrapper.setProps({
      activity: { kind: 'streaming', label: '接收译文', text: '最后的句子' },
      active: true,
    })
    expect(wrapper.text()).toContain('接收译文')
    expect(wrapper.text()).toContain('最后的句子')

    await wrapper.setProps({ active: false })
    expect(wrapper.find('.live-activity').exists()).toBe(false)
    wrapper.unmount()
  })
})
