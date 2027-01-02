import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { h, nextTick } from 'vue'
import { NConfigProvider, NInput, NModal, NSelect } from 'naive-ui'
import StoryGraphPage from '../src/pages/StoryGraphPage.vue'
import { api, toastError } from '../src/api/client'
import { useJobsStore } from '../src/stores/jobs'
import { useThemeStore } from '../src/theme/theme'

const messageMock = {
  success: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
}

vi.mock('naive-ui', async (importOriginal) => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => messageMock,
}))

vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn(),
}))

vi.mock('../src/composables/usePageScroll', () => ({
  usePageScroll: vi.fn(),
}))

vi.mock('../src/components/PageHelp.vue', () => ({
  default: { template: '<div class="page-help-stub" />' },
}))

let layoutShouldThrow = false
vi.mock('@antv/layout', () => ({
  DagreLayout: class {
    nodes: Array<{ id: string; x: number; y: number }> = []
    async execute(graph: { nodes: Array<{ id: string }> }) {
      if (layoutShouldThrow) throw new Error('dagre failed')
      this.nodes = graph.nodes.map((n, i) => ({
        id: n.id,
        x: i * 320,
        y: (i % 2) * 180,
      }))
    }
    forEachNode(cb: (n: { id: string; x: number; y: number }) => void) {
      for (const n of this.nodes) cb(n)
    }
    destroy() {}
  },
}))

interface FakeChart {
  el: HTMLElement
  option: any
  handlers: Record<string, Array<(p?: any) => void>>
  disposed: boolean
  zoomVal: number
  scaleFactor: number
  graphEls: Array<{ id: string; scaleX: number; scaleY: number; attr: ReturnType<typeof vi.fn> }>
  setOption: ReturnType<typeof vi.fn>
  getOption: ReturnType<typeof vi.fn>
  on: ReturnType<typeof vi.fn>
  convertToPixel: ReturnType<typeof vi.fn>
  convertFromPixel: ReturnType<typeof vi.fn>
  getModel: ReturnType<typeof vi.fn>
  getDom: ReturnType<typeof vi.fn>
  resize: ReturnType<typeof vi.fn>
  isDisposed: ReturnType<typeof vi.fn>
  dispose: ReturnType<typeof vi.fn>
  emit: (event: string, payload?: any) => void
}

const createdCharts: FakeChart[] = []
let lastMinimapPick: ((x: number, y: number) => void) | null = null
const minimapSpies = {
  setNodes: vi.fn(),
  setView: vi.fn(),
  dispose: vi.fn(),
}

vi.mock('../src/components/echarts-utils', () => ({
  makeChart: vi.fn((el: HTMLElement) => {
    const handlers: Record<string, Array<(p?: any) => void>> = {}
    const graphEls = [
      { id: 's1', scaleX: 1, scaleY: 1, attr: vi.fn(function (this: any, o: any) { Object.assign(this, o) }) },
      { id: '__frame_s1', scaleX: 1, scaleY: 1, attr: vi.fn(function (this: any, o: any) { Object.assign(this, o) }) },
      { id: 's2', scaleX: 1, scaleY: 1, attr: vi.fn(function (this: any, o: any) { Object.assign(this, o) }) },
    ]
    const chart: FakeChart = {
      el,
      option: {},
      handlers,
      disposed: false,
      zoomVal: 1,
      scaleFactor: 0.5,
      graphEls,
      setOption: vi.fn((opt: any) => {
        if (opt?.series?.[0]?.zoom !== undefined) {
          chart.zoomVal = opt.series[0].zoom
        }
        if (opt?.series?.[0]?.data) {
          chart.option = {
            ...chart.option,
            ...opt,
            series: [{ ...(chart.option.series?.[0] || {}), ...opt.series[0] }],
          }
        } else if (opt?.series?.[0]) {
          chart.option = {
            ...chart.option,
            ...opt,
            series: [{ ...(chart.option.series?.[0] || {}), ...opt.series[0] }],
          }
        } else {
          chart.option = { ...chart.option, ...opt }
        }
      }),
      getOption: vi.fn(() => {
        if (!chart.option.series) return undefined
        return {
          ...chart.option,
          series: [{ ...chart.option.series[0], zoom: chart.zoomVal }],
        }
      }),
      on: vi.fn((event: string, cb: (p?: any) => void) => {
        handlers[event] = handlers[event] || []
        handlers[event].push(cb)
      }),
      convertToPixel: vi.fn((_finder: any, pt: [number, number]) => [
        400 + pt[0] * chart.scaleFactor * chart.zoomVal,
        300 + pt[1] * chart.scaleFactor * chart.zoomVal,
      ]),
      convertFromPixel: vi.fn((_finder: any, pt: [number, number]) => [
        (pt[0] - 400) / (chart.scaleFactor * chart.zoomVal),
        (pt[1] - 300) / (chart.scaleFactor * chart.zoomVal),
      ]),
      getModel: vi.fn(() => ({
        getSeriesByIndex: () => ({
          getGraph: () => ({
            eachNode: (fn: (gn: any) => void) => {
              for (const item of chart.graphEls) {
                fn({
                  id: item.id,
                  getGraphicEl: () => item,
                })
              }
            },
          }),
        }),
      })),
      getDom: vi.fn(() => {
        el.getBoundingClientRect = () => ({
          width: 800, height: 600, top: 0, left: 0, right: 800, bottom: 600, x: 0, y: 0, toJSON: () => {},
        })
        Object.defineProperty(el, 'clientWidth', { value: 800, configurable: true })
        Object.defineProperty(el, 'clientHeight', { value: 600, configurable: true })
        return el
      }),
      resize: vi.fn(),
      isDisposed: vi.fn(() => chart.disposed),
      dispose: vi.fn(() => { chart.disposed = true }),
      emit(event: string, payload?: any) {
        for (const cb of handlers[event] || []) cb(payload)
      },
    }
    createdCharts.push(chart)
    return chart
  }),
  MiniMap: class {
    constructor(_el: HTMLElement, onPick: (x: number, y: number) => void) {
      lastMinimapPick = onPick
    }
    setNodes = minimapSpies.setNodes
    setView = minimapSpies.setView
    dispose = minimapSpies.dispose
  },
}))

function sampleStoryData(withEntry = true) {
  return {
    scenes: [
      {
        scene_id: 's1',
        title: '序章：晨光',
        summary: '主角醒来并遇到同学',
        labels_json: JSON.stringify(['start', 'intro']),
        speakers_json: JSON.stringify(['a', 'b']),
        first_text: 'Good morning',
        first_text_cn: '早上好',
        dialogue_count: 10,
        translated_count: 5,
        tl_total: 10,
        thumb_file: 't1.jpg',
        thumbs_json: JSON.stringify(Array.from({ length: 11 }, (_, i) => `t${i + 1}.jpg`)),
        is_entry: withEntry ? 1 : 0,
        is_ending: 0,
        is_return: 0,
        file_path: 'game/ch1.rpy',
        line_start: 1,
      },
      {
        scene_id: 's2',
        title: '分岔：图书馆',
        summary: '寻找旧日记',
        labels_json: JSON.stringify(['library']),
        speakers_json: JSON.stringify(['a']),
        first_text: 'Quiet here',
        first_text_cn: '',
        dialogue_count: 8,
        translated_count: 8,
        tl_total: 8,
        thumb_file: '',
        thumbs_json: 'not-valid-json',
        is_entry: 0,
        is_ending: 0,
        is_return: 1,
        file_path: 'game/ch1.rpy',
        line_start: 50,
      },
      {
        scene_id: 's3',
        title: '结局：真相',
        summary: '揭开秘密',
        labels_json: JSON.stringify(['ending_true']),
        speakers_json: JSON.stringify(['b']),
        first_text: 'The end',
        first_text_cn: '结束',
        dialogue_count: 20,
        translated_count: 0,
        tl_total: 0,
        thumb_file: '',
        thumbs_json: '[]',
        is_entry: 0,
        is_ending: 1,
        is_return: 0,
        file_path: 'game/ch2.rpy',
        line_start: 12,
      },
    ],
    edges: [
      {
        id: 1, source: 's1', target: 's2',
        texts_json: JSON.stringify(['[color=#fff]Go library{w}']),
        texts_cn_json: JSON.stringify(['[b]前往图书馆[/b]']),
        branch: 'menu', has_call: 0, unresolved: 0,
      },
      {
        id: 2, source: 's2', target: 's3',
        texts_json: JSON.stringify(['Flag set']),
        texts_cn_json: JSON.stringify(['']),
        branch: 'condition', has_call: 1, unresolved: 0,
      },
      {
        id: 3, source: 's1', target: 'missing_target',
        texts_json: JSON.stringify(['Dynamic jump']),
        texts_cn_json: JSON.stringify(['']),
        branch: 'jump', has_call: 0, unresolved: 1,
      },
    ],
    stats: { built_at: '2026-12-22 00:00' },
    characters: {
      a: { name: '爱丽丝', original: 'Alice', avatar: true },
      b: { name: '鲍勃', original: 'Bob', avatar: false },
    },
  }
}

async function mountPage() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(() => h(NConfigProvider, null, () => h(StoryGraphPage)), {
    global: { plugins: [pinia] },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, pinia }
}

describe('StoryGraphPage 剧情分支图', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    createdCharts.length = 0
    lastMinimapPick = null
    layoutShouldThrow = false
    localStorage.clear()
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      return 1
    })
    vi.stubGlobal('cancelAnimationFrame', vi.fn())
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('连续打开两个节点时，先前请求迟到不能串写详情', async () => {
    let done!: () => void
    vi.mocked(api.get).mockResolvedValueOnce(sampleStoryData())
      .mockReturnValueOnce(new Promise(resolve => { done = () => resolve({ lines: [{ original_text: '旧详情' }] }) }))
      .mockResolvedValueOnce({ lines: [{ original_text: '新详情' }] })
    const { wrapper } = await mountPage()
    await flushPromises()
    createdCharts[0].emit('click', { dataType: 'node', data: { nodeId: 's1' } })
    await flushPromises()
    for (const id of ['s1', 's2']) {
      createdCharts[0].emit('click', { dataType: 'node', data: { id } })
      await flushPromises()
    }
    expect(document.body.textContent).toContain('新详情')
    done()
    await flushPromises()
    expect(document.body.textContent).toContain('新详情')
    expect(document.body.textContent).not.toContain('旧详情')
    wrapper.unmount()
  })

  it('空态、加载异常、全量/增量构建及只读 localStorage 降级', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('boom'))
    const errMount = await mountPage()
    expect(toastError).toHaveBeenCalledTimes(1)
    expect(errMount.wrapper.get('[role="alert"]').text()).toBe('加载失败')
    expect(errMount.wrapper.text()).not.toContain('尚未构建剧情图')
    vi.mocked(api.get).mockResolvedValueOnce({ scenes: [], edges: [], stats: { built_at: '' }, characters: {} })
    await errMount.wrapper.get('button[aria-label="重试"]').trigger('click')
    await flushPromises()
    expect(errMount.wrapper.text()).toContain('尚未构建剧情图')
    expect(api.post).not.toHaveBeenCalled()
    errMount.wrapper.unmount()

    vi.mocked(api.get).mockResolvedValueOnce({
      scenes: [], edges: [], stats: { built_at: '' }, characters: {},
    })
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'story-job-1' })
    const { wrapper, pinia } = await mountPage()
    const jobsStore = useJobsStore(pinia)
    const trackSpy = vi.spyOn(jobsStore, 'track').mockImplementation(() => {})

    const buildBtn = wrapper.findAll('button').find((b) => b.text().includes('构建剧情图') && b.classes().some((c) => c.includes('primary')))
    await buildBtn!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/story/build', {
      incremental: false, engine_render: false,
    })
    expect(trackSpy).toHaveBeenCalledWith('story-job-1')

    // build 失败走 toastError
    vi.mocked(api.post).mockRejectedValueOnce(new Error('build fail'))
    await buildBtn!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    wrapper.unmount()

    // localStorage 异常不崩溃
    const getSpy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied') })
    const setSpy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('denied') })
    vi.mocked(api.get).mockResolvedValueOnce(sampleStoryData())
    const roMount = await mountPage()
    const engSwitch = roMount.wrapper.findAll('.n-switch')[1]
    await engSwitch.trigger('click')
    await nextTick()
    getSpy.mockRestore()
    setSpy.mockRestore()
    roMount.wrapper.unmount()
  })

  it('场景展开/收起、双击、未决跳转切换、搜索防抖、文件过滤与结局跳转', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/graph/scenes') return sampleStoryData(true)
      if (url.includes('/dialogue')) {
        return {
          lines: [
            {
              file_path: 'ch1.rpy', line_number: 1, character: 'a', character_cn: '爱丽丝',
              original_text: 'Hello', translated_text: '你好', is_translated: 1,
            },
            {
              file_path: 'ch1.rpy', line_number: 2, character: '', character_cn: '',
              original_text: 'Narrator line', translated_text: '', is_translated: 0,
            },
          ],
        }
      }
      return {}
    })
    const { wrapper, pinia } = await mountPage()
    await flushPromises()

    const chart = createdCharts[0]
    expect(chart).toBeTruthy()
    // 初始仅入口 s1 可见，且带 __frame_s1 与 __dot_s1
    const initIds = chart.option.series[0].data.map((n: any) => n.id)
    expect(initIds).toContain('s1')
    expect(initIds).toContain('__frame_s1')
    expect(initIds).toContain('__dot_s1')
    expect(initIds).not.toContain('s2')

    // 点击 __dot_s1 展开 s2 和未决跳转节点
    chart.emit('click', { dataType: 'node', data: { id: '__dot_s1', nodeId: 's1' } })
    await flushPromises()
    const expIds = chart.option.series[0].data.map((n: any) => n.id)
    expect(expIds).toContain('s2')
    expect(expIds).toContain('__unresolved__')

    // 点击未决节点忽略
    chart.emit('click', { dataType: 'node', data: { id: '__unresolved__' } })
    await flushPromises()
    expect(document.body.textContent).not.toContain('完整台词')

    // 关闭未决跳转开关
    const head = wrapper.get('.page-shell__head')
    expect(head.get('.page-toolbar__title h2').text()).toBe('剧情分支图')
    expect(head.get('.page-toolbar__meta').text()).toContain('构建于')
    const unresolvedSwitch = head.get('.page-toolbar + .page-filters .n-switch')
    await unresolvedSwitch.trigger('click')
    await flushPromises()
    expect(chart.option.series[0].data.map((n: any) => n.id)).not.toContain('__unresolved__')

    // 增量更新按钮触发 incremental: true
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'inc-job' })
    const incBtn = head.get('.page-toolbar__actions').findAll('button').find((b) => b.text().includes('增量更新'))
    await incBtn!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/story/build', {
      incremental: true, engine_render: false,
    })

    // 双击卡片收起/展开
    chart.emit('dblclick', { dataType: 'edge', data: { id: 'e1' } })
    chart.emit('dblclick', { dataType: 'node', data: { id: 's1' } })
    await flushPromises()
    expect(chart.option.series[0].data.map((n: any) => n.id)).not.toContain('s2')

    // 搜索防抖命中 s3 自动展开最短路径 s1 -> s2 -> s3
    const searchInput = wrapper.findComponent(NInput)
    searchInput.vm.$emit('update:value', '真相')
    await nextTick()
    vi.advanceTimersByTime(350)
    await flushPromises()
    const searchIds = chart.option.series[0].data.map((n: any) => n.id)
    expect(searchIds).toContain('s1')
    expect(searchIds).toContain('s2')
    expect(searchIds).toContain('s3')

    // 清空搜索，切换文件过滤
    searchInput.vm.$emit('update:value', '')
    await nextTick()
    vi.advanceTimersByTime(350)
    await flushPromises()
    const selects = wrapper.findAllComponents(NSelect)
    const fileSelect = selects.find((s) => s.props('placeholder') === '按文件过滤')!
    fileSelect.vm.$emit('update:value', 'game/ch1.rpy')
    await flushPromises()
    expect(chart.option.series[0].data.map((n: any) => n.id)).toContain('s1')
    fileSelect.vm.$emit('update:value', null)
    await flushPromises()

    // 结局跳转：展开 s1 -> s2 -> s3 并打开详情抽屉
    const endingSelect = selects.find((s) => s.props('placeholder') === '跳转到结局…')!
    endingSelect.vm.$emit('update:value', 's3')
    await flushPromises()
    expect(document.body.textContent).toContain('结局：真相')

    // 主题切换触发重建
    const theme = useThemeStore(pinia)
    const setBefore = chart.setOption.mock.calls.length
    theme.mode = 'light'
    await nextTick()
    await flushPromises()
    expect(chart.setOption.mock.calls.length).toBeGreaterThan(setBefore)

    // 关联任务变化触发重载
    const getBefore = vi.mocked(api.get).mock.calls.length
    const jobsStore = useJobsStore(pinia)
    jobsStore.jobs.set('story-job-9', {
      id: 'story-job-9', kind: 'graph.story-build', label: '剧情图',
      status: 'succeeded', progress: 1, stage: '', payload: null,
      question: null, result: null, error: null, logs: [], activity: null,
      dialogOpen: false, sseFailed: false, cancelling: false,
    })
    await flushPromises()
    expect(vi.mocked(api.get).mock.calls.length).toBeGreaterThan(getBefore)

    wrapper.unmount()
    expect(minimapSpies.dispose).toHaveBeenCalled()
    expect(chart.dispose).toHaveBeenCalled()
  })

  it('无入口场景全量显示、ECharts 悬浮放大/roam/resize/tooltip、布局异常与缩略图更换/恢复自动', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/graph/scenes') return sampleStoryData(false)
      if (url.includes('/s1/dialogue')) {
        return {
          lines: [
            {
              file_path: 'ch1.rpy', line_number: 1, character: 'a', character_cn: '爱丽丝',
              original_text: 'Good morning', translated_text: '早上好', is_translated: 1,
            },
            {
              file_path: 'ch1.rpy', line_number: 2, character: '', character_cn: '',
              original_text: 'Silence', translated_text: '', is_translated: 0,
            },
          ],
        }
      }
      if (url.includes('/s2/dialogue')) throw new Error('dlg fail')
      return { lines: [] }
    })
    vi.mocked(api.post).mockResolvedValue({ ok: true })

    const errSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
    const { wrapper } = await mountPage()
    await flushPromises()

    const chart = createdCharts[0]
    const allIds = chart.option.series[0].data.map((n: any) => n.id)
    expect(allIds).toContain('s1')
    expect(allIds).toContain('s2')
    expect(allIds).toContain('s3')

    // tooltipFormatter：节点/边/空
    const tooltipFmt = chart.option.tooltip.formatter
    expect(tooltipFmt({ dataType: 'node', data: { id: 's1' } })).toContain('序章：晨光')
    expect(tooltipFmt({ dataType: 'node', data: { id: 'missing' } })).toBe('')
    expect(tooltipFmt({ dataType: 'edge', dataIndex: 99 })).toBe('')

    // mouseover / mouseout / globalout 悬浮缩放
    chart.emit('mouseover', { dataType: 'node', data: { id: '__frame_s1' } })
    expect(chart.graphEls[0].attr).toHaveBeenCalledWith(expect.objectContaining({ scaleX: 1.15 }))
    chart.emit('mouseout', { dataType: 'node', data: { id: 's1' } })
    chart.emit('globalout')

    // graphroam / resize / 小地图点击
    chart.scaleFactor = 0.8
    chart.emit('resize')
    chart.emit('graphroam')
    expect(minimapSpies.setView).toHaveBeenCalled()
    lastMinimapPick?.(100, 200)

    // 点击 __frame_s1 打开 s1 抽屉（包含完整台词与缩略图）
    chart.emit('click', { dataType: 'node', data: { id: '__frame_s1' } })
    await flushPromises()
    expect(document.body.textContent).toContain('早上好')
    expect(document.body.textContent).toContain('旁白')

    // 打开缩略图选择器、翻页、选中并保存
    const changeThumbBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('更换缩略图'))
    changeThumbBtn!.click()
    await flushPromises()
    expect(document.body.querySelectorAll('.thumb-cand').length).toBe(9)
    const page2 = [...document.body.querySelectorAll('.n-pagination-item')].find((el) => el.textContent?.trim() === '2')
    page2?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await flushPromises()
    const page2Cands = document.body.querySelectorAll('.thumb-cand')
    expect(page2Cands.length).toBe(2)
    page2Cands[0].dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await flushPromises()
    const confirmBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '确定')
    confirmBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/story/thumb_pref', {
      scene_id: 's1', file: 't10.jpg',
    })

    // 恢复自动按钮
    const resetBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('恢复自动'))
    expect(resetBtn).toBeTruthy()
    resetBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/story/thumb_pref', {
      scene_id: 's1', file: '',
    })

    // setSceneThumb 失败走 toastError
    changeThumbBtn!.click()
    await flushPromises()
    vi.mocked(api.post).mockRejectedValueOnce(new Error('thumb fail'))
    const confirmBtn2 = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '确定')
    confirmBtn2!.click()
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 打开 s2 抽屉触发台词加载异常
    chart.emit('click', { dataType: 'node', data: { id: 's2' } })
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 布局异常被 renderGraph 捕获
    layoutShouldThrow = true
    const fileSelect = wrapper.findAllComponents(NSelect).find((s) => s.props('placeholder') === '按文件过滤')!
    fileSelect.vm.$emit('update:value', 'game/ch1.rpy')
    await flushPromises()
    expect(errSpy).toHaveBeenCalled()

    errSpy.mockRestore()
    wrapper.unmount()
  })

  it('覆盖 rAF 标签缩放补偿、视图平滑动画、空台词/无缩略图抽屉、取消弹窗与边缘分支', async () => {
    const rafQueue: FrameRequestCallback[] = []
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      rafQueue.push(cb)
      return rafQueue.length
    })
    let nowVal = 0
    const nowSpy = vi.spyOn(performance, 'now').mockImplementation(() => nowVal)

    const d = sampleStoryData(true)
    // s3 无标题、无说话人、无缩略图，测试 fallback 文案
    d.scenes[2].title = ''
    d.scenes[2].summary = ''
    d.scenes[2].speakers_json = '[]'
    // 增加未知角色说话人
    d.scenes[1].speakers_json = JSON.stringify(['unknown_sp'])

    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/graph/scenes') return d
      if (url.includes('/s3/dialogue')) return { lines: [] }
      return { lines: [] }
    })
    const { wrapper } = await mountPage()
    await flushPromises()
    const chart = createdCharts[0]

    // 连续触发 graphroam 覆盖 rAF 合并与 applyLabelZoom（delta >= 3% 与 < 3%）
    chart.emit('graphroam')
    chart.emit('graphroam')
    while (rafQueue.length) rafQueue.shift()!(nowVal)
    chart.scaleFactor = 1.2
    chart.emit('graphroam')
    while (rafQueue.length) rafQueue.shift()!(nowVal)

    // 展开 s1 触发 playViewAnim 并推进中间帧与结束帧
    chart.emit('click', { dataType: 'node', data: { id: '__dot_s1', nodeId: 's1' } })
    await flushPromises()
    nowVal = 120
    if (rafQueue.length) rafQueue.shift()!(120)
    nowVal = 500
    while (rafQueue.length) rafQueue.shift()!(500)

    // tooltipFormatter 覆盖带文案的边与无摘要/无进度/结局节点
    const tooltipFmt = chart.option.tooltip.formatter
    expect(tooltipFmt({ dataType: 'edge', dataIndex: 0 })).toContain('前往图书馆')
    expect(tooltipFmt({ dataType: 'node', data: { id: 's1' } })).toContain('入口')

    // mouseover 圆点节点忽略；mouseout 非当前热卡忽略
    chart.emit('mouseover', { dataType: 'node', data: { id: '__dot_s1', nodeId: 's1' } })
    chart.emit('mouseover', { dataType: 'node', data: { id: 's1' } })
    chart.emit('mouseout', { dataType: 'node', data: { id: 's2' } })
    chart.emit('click', { dataType: 'edge', dataIndex: 0 })

    // 展开 s2 并打开 s3（空台词 + 无可用画面文案）
    chart.emit('click', { dataType: 'node', data: { id: '__dot_s2', nodeId: 's2' } })
    await flushPromises()
    expect(tooltipFmt({ dataType: 'node', data: { id: 's3' } })).toContain('结局')
    chart.emit('click', { dataType: 'node', data: { id: 's3' } })
    await flushPromises()
    expect(document.body.textContent).toContain('该场景没有找到可用的画面语句')
    expect(document.body.textContent).toContain('该场景没有台词记录')

    // 打开 s1 并取消缩略图选择弹窗
    chart.emit('click', { dataType: 'node', data: { id: 's1' } })
    await flushPromises()
    const changeThumbBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('更换缩略图'))
    changeThumbBtn!.click()
    await flushPromises()
    const cancelBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '取消')
    cancelBtn!.click()
    await flushPromises()

    // syncMinimapView 返回 null 安全退出
    chart.convertFromPixel.mockReturnValueOnce(null)
    minimapSpies.setView.mockClear()
    chart.emit('graphroam')
    expect(minimapSpies.setView).not.toHaveBeenCalled()

    // 按文件过滤（在有入口且 s1/s2 已展开的语义下）
    const fileSelect = wrapper.findAllComponents(NSelect).find((s) => s.props('placeholder') === '按文件过滤')!
    fileSelect.vm.$emit('update:value', 'game/ch1.rpy')
    await flushPromises()
    const filteredIds = chart.option.series[0].data.map((n: any) => n.id)
    expect(filteredIds).toContain('s1')
    expect(filteredIds).toContain('s2')

    nowSpy.mockRestore()
    wrapper.unmount()
  })
})
