import { mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import EventTimeline from '../src/components/EventTimeline.vue'

const events = [
  { id: 0, ts: '23:59:59', label: 'start' },
  { id: 'p', ts: '00:00:00,000', label: 'pivot' },
  { id: 2, ts: '00:00:03', label: 'end', ok: false },
]

it('完整时间戳跨午夜时标出日期，毫秒刻度不会被折叠', () => {
  const w = mount(EventTimeline, { props: { events: [
    { id: 'before', ts: '2026-12-21T23:59:59.800', label: 'before' },
    { id: 'after', ts: '2026-12-22T00:00:00.200', label: 'after' },
  ] } })
  const labels = w.findAll('.ticks span').map(node => node.text())
  expect(labels).toEqual(['12-21 23:59:59.800', '12-22 00:00:00.000', '12-22 00:00:00.200'])
  w.unmount()
})

it('用量时间戳是开始时间，耗时向右延伸并兼容时区偏移', () => {
  const w = mount(EventTimeline, { props: { events: [
    { id: 1, ts: '2026-12-21T10:00:00.000+08:00', duration_ms: 1000, label: 'request' },
    { id: 2, ts: '2026-12-21T02:00:00.500Z', label: 'marker' },
  ] } })
  const marker = w.get('button[title*="marker"]').element as HTMLElement
  expect(marker.style.left).toBe('50%')
  expect(marker.style.top).toBe('20px')
  w.unmount()
})

it('跨午夜，滚轮缩放保持指针下的事件，平移、定位和重置均可操作', async () => {
  const w = mount(EventTimeline, { props: { events, selected: 0 } })
  const track = w.get('.timeline-track')
  Object.defineProperty(track.element, 'getBoundingClientRect', {
    value: () => ({ left: 100, width: 800 }),
  })
  const left = () => parseFloat((w.get('button[title*="pivot"]').element as HTMLElement).style.left)
  expect(left()).toBeCloseTo(25)
  await track.trigger('wheel', { clientX: 300, deltaY: -240 })
  expect(left()).toBeCloseTo(25)
  expect(w.find('button[title*="end"]').exists()).toBe(false)
  await track.trigger('wheel', { deltaX: 100, deltaY: 0 })
  expect(left()).toBeLessThan(25)
  const panned = left()
  await w.setProps({ events: [...events, { id: 3, ts: '00:00:04', label: 'new' }] })
  expect(left()).toBeCloseTo(panned)
  expect(w.find('button[title*="start"]').exists()).toBe(false)
  await w.setProps({ events })
  await w.get('[aria-label="定位选中事件"]').trigger('click')
  expect(w.find('button[title*="start"]').exists()).toBe(true)
  await w.setProps({ selected: 2 })
  await w.get('button[title*="end"]').trigger('click')
  expect(w.emitted('select')).toEqual([[2]])
  await track.trigger('keydown', { key: 'Home' })
  expect(left()).toBeCloseTo(25)
  await w.get('[aria-label="放大"]').trigger('click')
  await track.trigger('keydown', { key: 'ArrowRight' })
  expect(w.find('button[title*="start"]').exists()).toBe(false)
  await w.get('[aria-label="重置"]').trigger('click')
  expect(w.findAll('.timeline-event')).toHaveLength(3)
  w.unmount()
})

it('兼容日期、同秒重叠、未知耗时与无效时间，保留字符串 ID', async () => {
  const w = mount(EventTimeline, { props: { events: [
    { ts: '2026-12-21 10:00:00', id: 'a', label: 'one', duration_ms: 250 },
    { ts: '2026-12-21T10:00:00', id: 'b', label: 'two', duration_ms: null },
    { ts: 'bad', id: 'c', label: 'bad' },
  ] } })
  const bars = w.findAll('.timeline-event')
  expect(bars).toHaveLength(2)
  expect(bars[0].attributes('style')).not.toEqual(bars[1].attributes('style'))
  await bars[1].trigger('click')
  expect(w.emitted('select')).toEqual([['b']])
  await w.setProps({ events: [] })
  expect(w.find('.timeline-track').exists()).toBe(false)
  w.unmount()
})

it('按键逐条选择，拖动和平移按钮改变视窗，指针抬起后停止拖动', async () => {
  const w = mount(EventTimeline, { props: { events, selected: 'p' } })
  const track = w.get('.timeline-track')
  Object.defineProperty(track.element, 'getBoundingClientRect', {
    value: () => ({ left: 0, width: 800 }),
  })
  const pointer = async (type: string, x: number) => {
    track.element.dispatchEvent(new MouseEvent(type, { clientX: x, bubbles: true }))
    await w.vm.$nextTick()
  }
  await track.trigger('keydown', { key: 'ArrowDown' })
  await track.trigger('keydown', { key: 'ArrowUp' })
  expect(w.emitted('select')).toEqual([[2], [0]])
  await track.trigger('keydown', { key: '+' })
  const ticks = () => w.get('.ticks').text()
  const middle = ticks()
  await pointer('pointerdown', 400)
  await pointer('pointermove', 600)
  await pointer('pointerup', 600)
  expect(ticks()).not.toBe(middle)
  const moved = ticks()
  await pointer('pointermove', 800)
  expect(ticks()).toBe(moved)
  await w.get('[aria-label="向右平移"]').trigger('click')
  expect(ticks()).toBe(middle)
  await w.get('[aria-label="向左平移"]').trigger('click')
  expect(ticks()).toBe(moved)
  await track.trigger('wheel', { shiftKey: true, deltaY: 200 })
  expect(ticks()).toBe(middle)
  await w.get('[aria-label="缩小"]').trigger('click')
  expect(w.findAll('.timeline-event')).toHaveLength(3)
  w.unmount()
})


it('密集日志延后重排，避免在 ResizeObserver 回调内改变轨道高度', async () => {
  let resize!: (entries: unknown[]) => void
  const frames = new Map<number, FrameRequestCallback>()
  let id = 0
  vi.stubGlobal('ResizeObserver', class {
    constructor(cb: typeof resize) { resize = cb }
    observe() {}
    disconnect() {}
  })
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { frames.set(++id, cb); return id })
  vi.stubGlobal('cancelAnimationFrame', (key: number) => frames.delete(key))
  const w = mount(EventTimeline, { props: { events } })
  try {
    await nextTick() // 等待初始轨道挂载与观察器绑定
    const bar = w.get('.timeline-event').element as HTMLElement
    const before = bar.style.width
    for (const width of [700, 1000]) resize([{ contentRect: { width } }])
    await nextTick()
    expect(bar.style.width).toBe(before)
    expect(frames.size).toBe(1)
    frames.forEach(cb => cb(10))
    frames.clear()
    await nextTick()
    expect(bar.style.width).toBe('1%')
    resize([{ contentRect: { width: 2000 } }])
  } finally {
    w.unmount()
    vi.unstubAllGlobals()
  }
  expect(frames.size).toBe(0)
})

it('密集应用日志只渲染可视行，滚动和定位能到达全部记录', async () => {
  const many = Array.from({ length: 2100 }, (_, id) => ({ id, ts: '10:00:00', label: 'entry-' + id }))
  many.push({ id: 2100, ts: '11:00:00', label: 'late' })
  const w = mount(EventTimeline, { props: { events: many } })
  expect((w.get('button[title$="late"]').element as HTMLElement).style.top).toBe('0px')
  expect(w.findAll('.timeline-event').length).toBeLessThan(30)
  const track = w.get('.timeline-track')
  track.element.scrollTop = 30000
  await track.trigger('scroll')
  await w.get('button[title$="entry-1500"]').trigger('click')
  expect(w.emitted('select')).toEqual([[1500]])
  await w.setProps({ selected: 2099 })
  await nextTick()
  await nextTick()
  expect(w.get('button[title$="entry-2099"]').attributes('aria-pressed')).toBe('true')
  await w.get('button[aria-label="重置"]').trigger('click')
  expect(w.find('button[title$="entry-0"]').exists()).toBe(true)
  w.unmount()
})
