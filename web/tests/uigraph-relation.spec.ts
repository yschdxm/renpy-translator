import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { h, nextTick } from 'vue'
import { NConfigProvider, NDrawer, NInput, NModal, NPopconfirm, NSelect } from 'naive-ui'
import RelationGraphPage from '../src/pages/RelationGraphPage.vue'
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

interface FakeTspan {
  type: string
  style: { text: string; fontSize: number; opacity?: number }
  scaleX: number
  scaleY: number
  stateful: boolean
  ignore: boolean
  setStyle: (k: string, v: any) => void
  attr: (obj: Record<string, any>) => void
}

interface FakeChart {
  el: HTMLElement
  option: any
  handlers: Record<string, Array<(p?: any) => void>>
  disposed: boolean
  zoomVal: number
  scaleFactor: number
  labelModelOption: Record<string, any>
  ringEls: Array<{ id: string; silent: boolean }>
  displayList: FakeTspan[]
  setOption: ReturnType<typeof vi.fn>
  getOption: ReturnType<typeof vi.fn>
  on: ReturnType<typeof vi.fn>
  dispatchAction: ReturnType<typeof vi.fn>
  convertToPixel: ReturnType<typeof vi.fn>
  convertFromPixel: ReturnType<typeof vi.fn>
  getModel: ReturnType<typeof vi.fn>
  getZr: ReturnType<typeof vi.fn>
  getDom: ReturnType<typeof vi.fn>
  getWidth: ReturnType<typeof vi.fn>
  getHeight: ReturnType<typeof vi.fn>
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
    const labelModelOption: Record<string, any> = { fontSize: 11 }
    const ringEls = [
      { id: '__ring_alice', silent: false },
      { id: 'alice', silent: false },
    ]
    const makeTspan = (text: string, fontSize: number, opts?: Partial<FakeTspan>): FakeTspan => {
      const t: FakeTspan = {
        type: 'tspan',
        style: { text, fontSize, opacity: opts?.style?.opacity },
        scaleX: opts?.scaleX ?? 1,
        scaleY: opts?.scaleY ?? 1,
        stateful: opts?.stateful ?? true,
        ignore: false,
        setStyle(k: string, v: any) {
          ;(this.style as any)[k] = v
        },
        attr(obj: Record<string, any>) {
          Object.assign(this, obj)
        },
      }
      return t
    }
    const displayList: FakeTspan[] = [
      makeTspan('★ 爱丽丝', 4, { scaleX: 1.5, scaleY: 1.5, style: { text: '★ 爱丽丝', fontSize: 4, opacity: 0.4 } }),
      makeTspan('鲍勃', 100),
      makeTspan('未知标签', 12),
    ]
    const chart: FakeChart = {
      el,
      option: {},
      handlers,
      disposed: false,
      zoomVal: 1,
      scaleFactor: 0.5,
      labelModelOption,
      ringEls,
      displayList,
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
      dispatchAction: vi.fn(),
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
          getShallow: (k: string) => (k === 'zoom' ? chart.zoomVal : undefined),
          getModel: (k: string) => (k === 'label' ? { option: labelModelOption } : null),
          getGraph: () => ({
            eachNode: (fn: (gn: any) => void) => {
              for (const item of chart.ringEls) {
                const elObj = { silent: item.silent }
                fn({
                  id: item.id,
                  getGraphicEl: () => elObj,
                })
                item.silent = elObj.silent
              }
            },
          }),
        }),
      })),
      getZr: vi.fn(() => ({
        storage: {
          getDisplayList: () => chart.displayList,
        },
      })),
      getDom: vi.fn(() => {
        Object.defineProperty(el, 'clientWidth', { value: 800, configurable: true })
        Object.defineProperty(el, 'clientHeight', { value: 600, configurable: true })
        return el
      }),
      getWidth: vi.fn(() => 800),
      getHeight: vi.fn(() => 600),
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

function sampleData() {
  return {
    characters: [
      {
        key: 'alice',
        variable: 'a',
        display_name: 'Alice',
        cn_name: '爱丽丝',
        lines: 200,
        faction: '学院',
        has_avatar: true,
        avatar_path: '/img/a1.png',
        avatar_candidates: Array.from({ length: 14 }, (_, i) => `/img/a${i + 1}.png`),
      },
      {
        key: 'bob',
        variable: 'b',
        display_name: 'Bob',
        cn_name: '鲍勃',
        lines: 120,
        faction: '学院',
        has_avatar: false,
        avatar_path: '',
        avatar_candidates: [],
      },
      {
        key: 'cara',
        variable: 'c',
        display_name: 'Cara',
        cn_name: '卡拉',
        lines: 80,
        faction: '公会',
        has_avatar: true,
        avatar_path: '/img/c1.png',
        avatar_candidates: ['/img/c1.png', '/img/c2.png'],
      },
      {
        key: 'dave',
        variable: 'd',
        display_name: 'Dave',
        cn_name: '',
        lines: 40,
        faction: '',
        has_avatar: false,
        avatar_path: '',
        avatar_candidates: [],
      },
    ],
    relations: [
      {
        id: 1,
        source_var: 'alice',
        target_var: 'bob',
        relation: '同学',
        category: 'friendly',
        polarity: 'positive',
        description: '同班同学',
        cooccurrence: 5,
        source: 'ai',
      },
      {
        id: 2,
        source_var: 'alice',
        target_var: 'cara',
        relation: '',
        category: 'unknown_cat',
        polarity: 'negative',
        description: '立场对立',
        cooccurrence: 3,
        source: 'manual',
      },
      {
        id: 3,
        source_var: 'bob',
        target_var: 'dave',
        relation: '同行',
        category: 'cooccur',
        polarity: 'neutral',
        description: '同场出现',
        cooccurrence: 10,
        source: 'cooccur',
      },
      {
        id: 4,
        source_var: 'alice',
        target_var: 'missing_char',
        relation: '孤立边',
        category: 'other',
        polarity: '',
        description: '',
        cooccurrence: 1,
        source: 'ai',
      },
    ],
  }
}

async function mountPage() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(() => h(NConfigProvider, null, () => h(RelationGraphPage)), {
    global: { plugins: [pinia] },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, pinia }
}

describe('RelationGraphPage 人物关系图谱', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    createdCharts.length = 0
    lastMinimapPick = null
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
    vi.mocked(api.get).mockResolvedValueOnce(sampleData())
      .mockReturnValueOnce(new Promise(resolve => { done = () => resolve({ profile: { 性格: '旧详情' } }) }))
      .mockResolvedValueOnce({ profile: { 性格: '新详情' } })
    const { wrapper } = await mountPage()
    await flushPromises()
    for (const id of ['alice', 'bob']) {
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

  it('空数据展示空态，点击生成按钮发送请求并跟踪任务，加载异常提示错误', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('network fail'))
    const errMount = await mountPage()
    expect(toastError).toHaveBeenCalledTimes(1)
    expect(errMount.wrapper.get('[role="alert"]').text()).toBe('加载失败')
    expect(errMount.wrapper.text()).not.toContain('尚未生成人物关系图谱')
    vi.mocked(api.get).mockResolvedValueOnce({ characters: [], relations: [] })
    await errMount.wrapper.get('button[aria-label="重试"]').trigger('click')
    await flushPromises()
    expect(errMount.wrapper.text()).toContain('尚未生成人物关系图谱')
    expect(api.post).not.toHaveBeenCalled()
    errMount.wrapper.unmount()

    vi.mocked(api.get).mockResolvedValueOnce({ characters: [], relations: [] })
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'job-rel-1' })
    const { wrapper, pinia } = await mountPage()
    const jobsStore = useJobsStore(pinia)
    const trackSpy = vi.spyOn(jobsStore, 'track').mockImplementation(() => {})

    expect(wrapper.text()).toContain('AI 生成关系图谱')
    const emptyBtn = wrapper.findAll('button').find((b) => b.text().includes('AI 生成关系图谱') && b.classes().some((c) => c.includes('primary')))
    expect(emptyBtn).toBeTruthy()
    await emptyBtn!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/relations/build', { engine_render: false })
    expect(trackSpy).toHaveBeenCalledWith('job-rel-1')

    // build 异常走 toastError
    vi.mocked(api.post).mockRejectedValueOnce(new Error('build fail'))
    await emptyBtn!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    wrapper.unmount()
  })

  it('读取与持久化引擎渲染开关，并在只读 localStorage 下静默降级', async () => {
    localStorage.setItem('sg_engine_render', '1')
    vi.mocked(api.get).mockResolvedValue(sampleData())
    const { wrapper } = await mountPage()
    const switches = wrapper.findAll('.n-switch')
    expect(switches.length).toBeGreaterThanOrEqual(2)
    // 第二个 switch 为引擎渲染
    await switches[1].trigger('click')
    await nextTick()
    expect(localStorage.getItem('sg_engine_render')).toBe('0')
    wrapper.unmount()

    // 只读 localStorage 抛错也不崩溃
    const getSpy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied') })
    const setSpy = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('denied') })
    const roMount = await mountPage()
    expect(roMount.wrapper.text()).toContain('人物关系图谱')
    getSpy.mockRestore()
    setSpy.mockRestore()
    roMount.wrapper.unmount()
  })

  it('渲染关系图、色环、共现切换、阵营聚焦、主题切换与任务完成自动重载', async () => {
    vi.mocked(api.get).mockResolvedValue(sampleData())
    const { wrapper, pinia } = await mountPage()
    await flushPromises()

    const chart = createdCharts[0]
    expect(chart).toBeTruthy()
    const series = chart.option.series[0]
    // 默认不显示 cooccur：可见 3 / 4 条关系（id=4 缺角色在渲染图时过滤），涉及 alice/bob/cara
    const head = wrapper.get('.page-shell__head')
    expect(head.get('.page-toolbar__title h2').text()).toBe('人物关系图谱')
    expect(head.get('.page-toolbar__actions').text()).toContain('添加关系')
    expect(head.get('.page-toolbar__meta').text()).toContain('3 / 4 条关系')
    // alice 与 cara 有头像 -> 包含 __ring_alice / __ring_cara
    const nodeIds = series.data.map((n: any) => n.id)
    expect(nodeIds).toContain('__ring_alice')
    expect(nodeIds).toContain('__ring_cara')
    expect(nodeIds).toContain('alice')
    expect(nodeIds).toContain('bob')
    expect(nodeIds).not.toContain('dave')
    // 主角标签带星标
    const aliceNode = series.data.find((n: any) => n.id === 'alice')
    expect(aliceNode.name).toBe('★ 爱丽丝')

    // 阵营聚焦：点击学院 chip 高亮，再点一次取消
    const filters = head.get('.page-toolbar + .page-filters')
    const collegeTag = filters.findAll('.n-tag').find((t) => t.text().includes('学院（2）'))
    expect(collegeTag).toBeTruthy()
    await collegeTag!.trigger('click')
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'highlight', seriesIndex: 0 }))
    await collegeTag!.trigger('click')
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'downplay', seriesIndex: 0 }))

    // 开启共现边开关后显示 dave，并包含 cooccur 关系
    await collegeTag!.trigger('click') // 保持阵营聚焦，验证重渲染后恢复高亮
    const cooccurSwitch = filters.get('.n-switch')
    await cooccurSwitch.trigger('click')
    await flushPromises()
    expect(head.get('.page-toolbar__meta').text()).toContain('4 / 4 条关系')
    expect(chart.option.series[0].data.map((n: any) => n.id)).toContain('dave')

    // 主题切换触发重建
    const theme = useThemeStore(pinia)
    const setOptionBefore = chart.setOption.mock.calls.length
    theme.mode = 'light'
    await nextTick()
    await flushPromises()
    expect(chart.setOption.mock.calls.length).toBeGreaterThan(setOptionBefore)

    // 工具栏「AI 重新生成」通过 PersistentConfirm 确认后重新触发 build
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'rel-rebuild-1' })
    const jobsStoreForRebuild = useJobsStore(pinia)
    const rebuildTrackSpy = vi.spyOn(jobsStoreForRebuild, 'track').mockImplementation(() => {})
    const rebuildPop = wrapper.findAllComponents(NPopconfirm).find((p) => p.text().includes('AI 重新生成'))
    expect(rebuildPop).toBeTruthy()
    rebuildPop!.vm.$emit('positive-click', new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/relations/build', { engine_render: false })
    expect(rebuildTrackSpy).toHaveBeenCalledWith('rel-rebuild-1')

    // 关联任务状态变化触发重新加载
    const getBefore = vi.mocked(api.get).mock.calls.length
    const jobsStore = useJobsStore(pinia)
    jobsStore.jobs.set('rel-job-9', {
      id: 'rel-job-9', kind: 'graph.relations-build', label: '关系图',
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

  it('覆盖 ECharts 回调：labelLayout、tooltip、roam、rendered、resize、hover、__rgDump 与小地图定位', async () => {
    vi.useFakeTimers()
    vi.mocked(api.get).mockResolvedValue(sampleData())
    const logSpy = vi.spyOn(console, 'log').mockImplementation(() => {})
    const { wrapper } = await mountPage()
    await flushPromises()

    const chart = createdCharts[0]
    const series = chart.option.series[0]
    const labelLayout = series.labelLayout
    const tooltipFmt = chart.option.tooltip.formatter

    // nodeLabelLayout 分支
    expect(labelLayout({ dataType: 'edge', dataIndex: 0 })).toEqual({ hideOverlap: true })
    expect(labelLayout({ dataType: 'node', dataIndex: 999 })).toEqual({ hideOverlap: true })
    const aliceIdx = series.data.findIndex((n: any) => n.id === 'alice')
    const layoutRes = labelLayout({ dataType: 'node', dataIndex: aliceIdx })
    expect(layoutRes.fontSize).toBeGreaterThanOrEqual(7)
    expect(layoutRes.fontSize).toBeLessThanOrEqual(64)

    chart.convertToPixel.mockReturnValueOnce(null)
    expect(labelLayout({ dataType: 'node', dataIndex: aliceIdx })).toEqual({ hideOverlap: true })
    chart.convertToPixel.mockImplementationOnce(() => { throw new Error('no coord') })
    expect(labelLayout({ dataType: 'node', dataIndex: aliceIdx })).toEqual({ hideOverlap: true })

    // tooltipFormatter 分支
    expect(tooltipFmt({ dataType: 'edge', dataIndex: 0 })).toContain('爱丽丝 ↔ 鲍勃：同学')
    expect(tooltipFmt({ dataType: 'edge', dataIndex: 1 })).toContain('（未命名）')
    expect(tooltipFmt({ dataType: 'edge', dataIndex: 99 })).toBe('')
    expect(tooltipFmt({ dataType: 'node', data: { id: 'alice' } })).toContain('同学')
    expect(tooltipFmt({ dataType: 'node', data: { id: 'unknown_id' } })).toBe('unknown_id')

    // graphroam：pan (zoom == null) 强制重布局；带 zoom 不递归
    chart.dispatchAction.mockClear()
    chart.emit('graphroam', {})
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'graphRoam', zoom: 1 }))
    chart.dispatchAction.mockClear()
    chart.emit('graphroam', { zoom: 1.2 })
    expect(chart.dispatchAction).not.toHaveBeenCalled()

    // rendered：色环静默 + tspan 无状态 + 刷新字号/缩放/透明度 + 插桩日志
    chart.emit('rendered')
    expect(chart.ringEls[0].silent).toBe(true)
    expect(chart.displayList[0].stateful).toBe(false)
    expect(logSpy).toHaveBeenCalled()

    // __rgDump 返回状态快照
    const dump = (window as any).__rgDump()
    expect(dump.fonts.length).toBeGreaterThan(0)

    // resize 触发 fitScale 重校准
    chart.scaleFactor = 0.8
    chart.emit('resize')
    expect(chart.ringEls[0].silent).toBe(true)

    // mouseover / mouseout / globalout + 延迟刷新字号
    chart.emit('mouseover', { dataType: 'node', data: { id: 'alice' } })
    chart.emit('mouseout', { dataType: 'node', data: { id: 'alice' } })
    chart.emit('globalout')
    vi.advanceTimersByTime(100)
    expect(chart.displayList[0].style.opacity).toBe(1)

    // 小地图点击触发最近节点定位
    expect(lastMinimapPick).not.toBeNull()
    chart.dispatchAction.mockClear()
    lastMinimapPick!(0, -260)
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'graphRoam' }))

    logSpy.mockRestore()
    wrapper.unmount()
  })

  it('角色卡抽屉、立绘分页更换、定位跳转与关系编辑/删除/新增完整流程', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/current/graph/relations') return sampleData()
      if (url.includes('/names/Alice/profile')) return { profile: { 性格: '开朗', 身份: '学生' } }
      if (url.includes('/names/Bob/profile')) throw new Error('no profile')
      return {}
    })
    vi.mocked(api.post).mockResolvedValue({ ok: true })
    vi.mocked(api.del).mockResolvedValue({ ok: true })

    const { wrapper } = await mountPage()
    await flushPromises()
    const chart = createdCharts[0]

    // 1. 点击 alice 节点打开角色卡并加载档案
    chart.emit('click', { dataType: 'node', data: { id: 'alice' } })
    await flushPromises()
    expect(document.body.textContent).toContain('开朗')
    expect(document.body.textContent).toContain('主角')
    expect(document.body.textContent).toContain('关系（3）')

    // 2. 打开立绘选择器、翻页、选中并确认保存
    const changeAvatarBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('更换立绘'))
    expect(changeAvatarBtn).toBeTruthy()
    changeAvatarBtn!.click()
    await flushPromises()
    const candsPage1 = document.body.querySelectorAll('.avatar-cand')
    expect(candsPage1.length).toBe(12)
    // 切换第 2 页
    const page2 = [...document.body.querySelectorAll('.n-pagination-item')].find((el) => el.textContent?.trim() === '2')
    page2?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await flushPromises()
    const candsPage2 = document.body.querySelectorAll('.avatar-cand')
    expect(candsPage2.length).toBe(2)
    candsPage2[0].dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await flushPromises()
    const confirmAvatarBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '确定')
    confirmAvatarBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/relations/avatar_pref', {
      variable: 'a', path: '/img/a13.png',
    })

    // applyAvatarPref 失败分支
    changeAvatarBtn!.click()
    await flushPromises()
    vi.mocked(api.post).mockRejectedValueOnce(new Error('avatar fail'))
    const confirmAvatarBtn2 = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '确定')
    confirmAvatarBtn2!.click()
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    const cancelAvatarBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '取消')
    cancelAvatarBtn?.click()
    await flushPromises()

    // 2.5 详情抽屉打开期间 mouseout / globalout 应补回当前角色高亮
    chart.dispatchAction.mockClear()
    chart.emit('mouseout', { dataType: 'node', data: { id: 'alice' } })
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'highlight' }))
    chart.dispatchAction.mockClear()
    chart.emit('globalout')
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'highlight' }))

    // 3. 在角色卡点击「定位」跳转到 bob（无档案降级文案）
    const gotoBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('定位'))
    gotoBtn!.click()
    await flushPromises()
    expect(document.body.textContent).toContain('尚未生成 AI 档案')

    // 关闭角色卡清除高亮
    const drawers = wrapper.findAllComponents(NDrawer)
    drawers[0].vm.$emit('update:show', false)
    await nextTick()
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'downplay' }))

    // 4. 点击边打开编辑抽屉（覆盖未知分类回退为 other）并修改各表单字段
    chart.emit('click', { dataType: 'edge', dataIndex: 1 })
    await flushPromises()
    expect(document.body.textContent).toContain('爱丽丝 ↔ 卡拉')
    const editDrawer = wrapper.findAllComponents(NDrawer)[1]
    const editNInputs = editDrawer.findAllComponents(NInput)
    editNInputs[0]?.vm.$emit('update:value', '宿敌')
    const editSelects = editDrawer.findAllComponents(NSelect)
    editSelects[0]?.vm.$emit('update:value', 'hostile')
    editSelects[1]?.vm.$emit('update:value', 'mixed')
    editNInputs[1]?.vm.$emit('update:value', '复杂关系')
    await nextTick()
    const saveEdgeBtn = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('保存（改为手动添加）'))
    saveEdgeBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/relations/edge', expect.objectContaining({
      id: 2, source_var: 'alice', target_var: 'cara', relation: '宿敌', category: 'hostile', polarity: 'mixed', description: '复杂关系',
    }))
    expect(messageMock.success).toHaveBeenCalledWith('关系已保存')

    // 删除边（PersistentConfirm）
    chart.emit('click', { dataType: 'edge', dataIndex: 0 })
    await flushPromises()
    const delPop = wrapper.findAllComponents(NPopconfirm).find((p) => p.text().includes('删除'))
    expect(delPop).toBeTruthy()
    delPop!.vm.$emit('positive-click', new MouseEvent('click'))
    await flushPromises()
    expect(api.del).toHaveBeenCalledWith('/api/current/graph/relations/edge/1')
    expect(messageMock.success).toHaveBeenCalledWith('关系已删除')

    // 5. 编辑/删除失败走 toastError
    chart.emit('click', { dataType: 'edge', dataIndex: 0 })
    await flushPromises()
    vi.mocked(api.post).mockRejectedValueOnce(new Error('save fail'))
    const saveEdgeBtn2 = [...document.body.querySelectorAll('button')].find((b) => b.textContent?.includes('保存（改为手动添加）'))
    saveEdgeBtn2!.click()
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    vi.mocked(api.del).mockRejectedValueOnce(new Error('del fail'))
    const delPop2 = wrapper.findAllComponents(NPopconfirm).find((p) => p.text().includes('删除'))
    delPop2!.vm.$emit('positive-click', new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 6. 添加关系：校验缺角色 -> 同角色 -> 成功提交 -> 失败提示
    const addBtn = wrapper.findAll('button').find((b) => b.text().includes('添加关系'))
    await addBtn!.trigger('click')
    await flushPromises()
    const submitAddBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '添加')
    submitAddBtn!.click()
    await flushPromises()
    expect(messageMock.warning).toHaveBeenCalledWith('请选择两个角色')

    const addModal = wrapper.findAllComponents(NModal).find((m) => m.props('title') === '添加关系')!
    const selects = addModal.findAllComponents(NSelect)
    selects[0].vm.$emit('update:value', 'alice')
    selects[1].vm.$emit('update:value', 'alice')
    await nextTick()
    submitAddBtn!.click()
    await flushPromises()
    expect(messageMock.warning).toHaveBeenCalledWith('不能选择同一个角色')

    selects[1].vm.$emit('update:value', 'dave')
    const addNInputs = addModal.findAllComponents(NInput)
    addNInputs[0]?.vm.$emit('update:value', '搭档')
    selects[2]?.vm.$emit('update:value', 'work')
    addNInputs[1]?.vm.$emit('update:value', '同组合作')
    await nextTick()
    submitAddBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/graph/relations/edge', expect.objectContaining({
      source_var: 'alice', target_var: 'dave', relation: '搭档', category: 'work', description: '同组合作',
    }))
    expect(messageMock.success).toHaveBeenCalledWith('关系已添加')

    // 添加关系失败提示 + 取消关闭弹窗
    await addBtn!.trigger('click')
    await flushPromises()
    const addModal2 = wrapper.findAllComponents(NModal).find((m) => m.props('title') === '添加关系')!
    const selects2 = addModal2.findAllComponents(NSelect)
    selects2[0].vm.$emit('update:value', 'alice')
    selects2[1].vm.$emit('update:value', 'bob')
    await nextTick()
    vi.mocked(api.post).mockRejectedValueOnce(new Error('add fail'))
    const submitAddBtn2 = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '添加')
    submitAddBtn2!.click()
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    const cancelAddBtn = [...document.body.querySelectorAll('.n-modal button')].find((b) => b.textContent?.trim() === '取消')
    cancelAddBtn?.click()
    await flushPromises()

    // 点击不存在的节点/边不崩溃且不打开抽屉
    chart.emit('click', { dataType: 'node', data: { id: 'non_existent' } })
    chart.emit('click', { dataType: 'edge', dataIndex: 999 })
    await flushPromises()

    // 打开共现边编辑抽屉并核对来源标签
    const cooccurSwitch = wrapper.findAll('.n-switch')[0]
    await cooccurSwitch.trigger('click')
    await flushPromises()
    chart.emit('click', { dataType: 'edge', dataIndex: 2 })
    await flushPromises()
    expect(document.body.textContent).toContain('共同出场统计')

    wrapper.unmount()
  })

  it('覆盖空图 __rgDump、动画帧推进、convertFromPixel 异常与未知阵营/无关系角色边界', async () => {
    const rafQueue: FrameRequestCallback[] = []
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
      rafQueue.push(cb)
      return rafQueue.length
    })
    let nowVal = 0
    const nowSpy = vi.spyOn(performance, 'now').mockImplementation(() => nowVal)

    // 空图时 __rgDump 返回 'no chart'
    vi.mocked(api.get).mockResolvedValueOnce({ characters: [], relations: [] })
    const emptyMount = await mountPage()
    expect((window as any).__rgDump()).toBe('no chart')
    emptyMount.wrapper.unmount()

    const d = sampleData()
    // 增加一个没有关系的阵营角色，覆盖阵营聚焦无节点高亮分支
    d.characters.push({
      key: 'eve', variable: 'e', display_name: 'Eve', cn_name: '伊芙',
      lines: 10, faction: '孤立阵营', has_avatar: false, avatar_path: '', avatar_candidates: [],
    })
    vi.mocked(api.get).mockResolvedValue(d)
    const { wrapper } = await mountPage()
    await flushPromises()
    const chart = createdCharts[0]

    // 阵营 chip 对应的角色不在当前图中，不应发 highlight
    const isolatedTag = wrapper.findAll('.n-tag').find((t) => t.text().includes('孤立阵营（1）'))
    chart.dispatchAction.mockClear()
    await isolatedTag!.trigger('click')
    expect(chart.dispatchAction).not.toHaveBeenCalledWith(expect.objectContaining({ type: 'highlight' }))

    // 触发 animateCenterTo 并推进中间帧与结束帧
    lastMinimapPick?.(0, -260)
    expect(rafQueue.length).toBeGreaterThan(0)
    nowVal = 150
    rafQueue.shift()!(150)
    nowVal = 500
    rafQueue.shift()?.(500)
    expect(chart.dispatchAction).toHaveBeenCalledWith(expect.objectContaining({ type: 'graphRoam' }))

    // syncMinimapView 在 convertFromPixel 返回 null 时安全退出
    chart.convertFromPixel.mockReturnValueOnce(null)
    minimapSpies.setView.mockClear()
    chart.emit('graphroam', { zoom: 1.5 })
    expect(minimapSpies.setView).not.toHaveBeenCalled()

    // tooltipFormatter：节点无关系
    const tooltipFmt = chart.option.tooltip.formatter
    expect(tooltipFmt({ dataType: 'node', data: { id: 'eve' } })).toBe('伊芙')

    // mouseover 非 node/edge 不崩溃
    chart.emit('mouseover', { dataType: 'edge', dataIndex: 0 })
    chart.emit('mouseout', { dataType: 'canvas' })

    nowSpy.mockRestore()
    wrapper.unmount()
  })
})
