import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { useThemeStore } from '../src/theme/theme'

interface FakeChart {
  el: HTMLElement
  option: any
  handlers: Record<string, Array<(p?: any) => void>>
  disposed: boolean
  resize: ReturnType<typeof vi.fn>
  setOption: ReturnType<typeof vi.fn>
  on: ReturnType<typeof vi.fn>
  isDisposed: ReturnType<typeof vi.fn>
  dispose: ReturnType<typeof vi.fn>
  getDom: ReturnType<typeof vi.fn>
  convertFromPixel: ReturnType<typeof vi.fn>
  convertToPixel: ReturnType<typeof vi.fn>
  emit: (event: string, payload?: any) => void
}

const charts: FakeChart[] = []
let lastObserver: { callback: ResizeObserverCallback; disconnect: ReturnType<typeof vi.fn>; observe: ReturnType<typeof vi.fn> } | null = null

vi.mock('echarts', () => ({
  init: vi.fn((el: HTMLElement) => {
    const handlers: Record<string, Array<(p?: any) => void>> = {}
    const c: FakeChart = {
      el,
      option: {},
      handlers,
      disposed: false,
      resize: vi.fn(),
      setOption: vi.fn((opt: any) => {
        c.option = { ...c.option, ...opt }
      }),
      on: vi.fn((event: string, cb: (p?: any) => void) => {
        handlers[event] = handlers[event] || []
        handlers[event].push(cb)
      }),
      isDisposed: vi.fn(() => c.disposed),
      dispose: vi.fn(() => { c.disposed = true }),
      getDom: vi.fn(() => el),
      convertFromPixel: vi.fn((_finder: any, pt: [number, number]) => [pt[0] * 2, pt[1] * 2]),
      convertToPixel: vi.fn((_finder: any, pt: [number, number]) => [pt[0] * 0.5, pt[1] * 0.5]),
      emit(event: string, payload?: any) {
        for (const cb of handlers[event] || []) cb(payload)
      },
    }
    charts.push(c)
    return c
  }),
}))

class FakeResizeObserver {
  callback: ResizeObserverCallback
  observe = vi.fn()
  unobserve = vi.fn()
  disconnect = vi.fn()
  constructor(cb: ResizeObserverCallback) {
    this.callback = cb
    lastObserver = this
  }
}

describe('graph-theme 与 echarts-utils', () => {
  beforeEach(() => {
    charts.length = 0
    lastObserver = null
    vi.stubGlobal('ResizeObserver', FakeResizeObserver)
    localStorage.clear()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.resetModules()
  })

  it('graph-theme 在 Pinia 存在时随深浅主题响应式更新色板与图例', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const { GT, CATEGORY_META, FACTION_PALETTE } = await import('../src/components/graph-theme')

    const theme = useThemeStore()
    theme.mode = 'dark'
    await nextTick()
    const darkBg = GT.bg
    const darkFamily = CATEGORY_META.family.color
    const darkFaction0 = FACTION_PALETTE[0]
    expect(CATEGORY_META.family.label).toBe('亲属')
    expect(CATEGORY_META.cooccur.label).toBe('共同出场')

    theme.mode = 'light'
    await nextTick()
    expect(GT.bg).not.toBe(darkBg)
    expect(CATEGORY_META.family.color).toBe('#e0563c')
    expect(CATEGORY_META.family.color).not.toBe(darkFamily)
    expect(FACTION_PALETTE[0]).toBe('#2b7fd4')
    expect(FACTION_PALETTE[0]).not.toBe(darkFaction0)
  })

  it('graph-theme 在无 Pinia 环境保持暗色默认值', async () => {
    setActivePinia(undefined as any)
    const { GT, CATEGORY_META, FACTION_PALETTE } = await import('../src/components/graph-theme')
    expect(GT.bg).toBeTruthy()
    expect(CATEGORY_META.family.color).toBe('#f17c67')
    expect(FACTION_PALETTE[0]).toBe('#70c0e8')
  })

  it('makeChart 监听容器尺寸变化并在 dispose 后断开观察器', async () => {
    const { makeChart } = await import('../src/components/echarts-utils')
    const el = document.createElement('div')
    const chart = makeChart(el) as unknown as FakeChart
    expect(lastObserver).not.toBeNull()
    expect(lastObserver!.observe).toHaveBeenCalledWith(el)

    lastObserver!.callback([], lastObserver as any)
    expect(chart.resize).toHaveBeenCalledTimes(1)

    chart.dispose()
    expect(lastObserver!.disconnect).toHaveBeenCalledTimes(1)
    expect(chart.isDisposed()).toBe(true)

    lastObserver!.callback([], lastObserver as any)
    expect(chart.resize).toHaveBeenCalledTimes(1)
  })

  it('MiniMap 支持节点渲染、视口框同步、点击定位与销毁保护', async () => {
    const { MiniMap } = await import('../src/components/echarts-utils')
    const el = document.createElement('div')
    el.getBoundingClientRect = () => ({
      width: 200, height: 100, top: 0, left: 0, right: 200, bottom: 100, x: 0, y: 0, toJSON: () => {},
    })
    const onPick = vi.fn()
    const mm = new MiniMap(el, onPick)
    const chart = charts[charts.length - 1]

    // 空节点不触发 setOption
    mm.setNodes([])
    expect(chart.setOption).not.toHaveBeenCalled()

    // 正常节点 + 跨度小于 100 的最小跨度补齐 + 12% 边距
    mm.setNodes([
      { x: 10, y: 20, color: '#f00', r: 5 },
      { x: 30, y: 40, color: '#0f0', r: 6 },
    ])
    expect(chart.setOption).toHaveBeenCalledTimes(1)
    const opt = chart.option
    expect(opt.xAxis.min).toBeLessThan(10)
    expect(opt.xAxis.max).toBeGreaterThan(30)
    expect(opt.yAxis.inverse).toBe(true)
    expect(opt.series[0].data).toHaveLength(2)

    // 点击无 event 对象时忽略
    chart.emit('click', {})
    expect(onPick).not.toHaveBeenCalled()

    // convertFromPixel 返回 null 时忽略
    chart.convertFromPixel.mockReturnValueOnce(null)
    chart.emit('click', { event: { offsetX: 12, offsetY: 34 } })
    expect(onPick).not.toHaveBeenCalled()

    // 正常点击回传数据坐标
    chart.emit('click', { event: { offsetX: 12, offsetY: 34 } })
    expect(onPick).toHaveBeenCalledWith(24, 68)

    // 视口框同步：正常 + convertToPixel 返回空 + 最小宽高 clamp 为 4
    mm.setView(20, 22, 10, 12)
    expect(chart.option.graphic[0].shape.width).toBe(4)
    expect(chart.option.graphic[0].shape.height).toBe(4)
    mm.setView(0, 100, 0, 80)
    expect(chart.option.graphic[0].shape.width).toBe(50)
    expect(chart.option.graphic[0].shape.height).toBe(40)

    chart.convertToPixel.mockReturnValueOnce(null)
    const callsBefore = chart.setOption.mock.calls.length
    mm.setView(0, 10, 0, 10)
    expect(chart.setOption.mock.calls.length).toBe(callsBefore)

    // dispose 后 setNodes / setView 均被保护
    mm.dispose()
    const callsAfterDispose = chart.setOption.mock.calls.length
    mm.setNodes([{ x: 0, y: 0, color: '#fff', r: 4 }])
    mm.setView(0, 10, 0, 10)
    expect(chart.setOption.mock.calls.length).toBe(callsAfterDispose)
  })
})
