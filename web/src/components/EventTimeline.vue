<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { NButton } from 'naive-ui'
import { tr } from '../i18n'

type Id = string | number
interface TimelineEvent { id: Id; ts: string; duration_ms?: number | null; ok?: boolean; label: string }
const props = defineProps<{ events: TimelineEvent[]; selected?: Id | null }>()
const emit = defineEmits<{ select: [id: Id] }>()
const track = ref<HTMLElement>()
const width = ref(600)
let observer: ResizeObserver | undefined
let frame: number | undefined
function disconnect() {
  observer?.disconnect()
  if (frame !== undefined) cancelAnimationFrame(frame)
  frame = undefined
}
onMounted(() => {
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(([entry]) => {
      // 宽度决定事件分行，分行又会改变高度。下一帧再布局，避免触发观察器循环。
      if (frame !== undefined) cancelAnimationFrame(frame)
      const next = entry.contentRect.width
      frame = next && next !== width.value ? requestAnimationFrame(() => {
        width.value = next
        frame = undefined
      }) : undefined
    })
    if (track.value) observer.observe(track.value)
  }
})
watch(track, el => {
  disconnect()
  if (el) observer?.observe(el)
})
onUnmounted(disconnect)

// 新日志与用量使用完整时间戳。旧日志只有时分秒，按返回顺序推断跨午夜。
const items = computed(() => {
  let day = 0
  let last = 0
  return props.events.flatMap(event => {
    const stamp = event.ts.trim().replace(',', '.')
    let start: number
    const clockOnly = /^\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(stamp)
    if (clockOnly) {
      const time = Date.parse('1970-01-01T' + stamp + 'Z')
      if (!Number.isFinite(time)) return []
      if (last - time > 43200000) day += 86400000
      last = time
      start = day + time
    } else start = Date.parse(stamp.replace(' ', 'T'))
    if (!Number.isFinite(start)) return []
    const duration = event.duration_ms ?? 0
    const end = start + (Number.isFinite(duration) ? Math.max(0, duration) : 0)
    return [{ ...event, start, end, clockOnly }]
  }).sort((a, b) => a.start - b.start)
})
const bounds = computed(() => {
  const start = items.value[0]?.start ?? 0
  const end = items.value.reduce((max, item) => Math.max(max, item.end), start + 1)
  return { start, span: end - start }
})
const view = ref<{ start: number; span: number } | null>(null)
const range = computed(() => view.value ?? bounds.value)
const current = computed(() => items.value.find(item => item.id === props.selected))
const scale = computed(() => bounds.value.span / range.value.span)
const clamp = (x: number, min: number, max: number) => Math.min(max, Math.max(min, x))

const scrollY = ref(0)
function reset() {
  scrollY.value = 0
  view.value = null
  if (track.value) track.value.scrollTop = 0
}
function move(start: number, span = range.value.span) {
  const full = bounds.value
  if (span >= full.span) return reset()
  view.value = { start: clamp(start, full.start, full.start + full.span - span), span }
}
function zoom(factor: number, anchor = 0.5) {
  const { start, span } = range.value
  const next = clamp(span / factor, 1, bounds.value.span)
  move(start + (span - next) * anchor, next)
}
function pan(fraction: number) {
  move(range.value.start + fraction * range.value.span)
}
function wheel(e: WheelEvent) {
  const rect = track.value!.getBoundingClientRect()
  if (!rect.width) return
  const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? rect.width : 1
  if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) {
    pan((e.deltaX || e.deltaY) * unit / rect.width)
  } else {
    zoom(Math.pow(2, clamp(-e.deltaY * unit / 240, -4, 4)), clamp((e.clientX - rect.left) / rect.width, 0, 1))
  }
}

let drag: { id: number; x: number; start: number; width: number } | undefined
let moved = false
function pointerDown(e: PointerEvent) {
  moved = false
  if (e.button !== 0 || !view.value) return
  const el = track.value!
  const target = e.target as HTMLElement
  target.setPointerCapture?.(e.pointerId)
  drag = { id: e.pointerId, x: e.clientX, start: range.value.start, width: el.getBoundingClientRect().width }
}
function pointerMove(e: PointerEvent) {
  if (!drag || e.pointerId !== drag.id || !drag.width) return
  const dx = e.clientX - drag.x
  if (!moved && Math.abs(dx) < 3) return
  moved = true
  move(drag.start - dx * range.value.span / drag.width)
}
function stopDrag() {
  drag = undefined
}
function choose(e: MouseEvent, id: Id) {
  if (!e.detail || !moved) emit('select', id)
}

// 给重叠条目分行，极密集的同秒日志仍各自可选。
const bars = computed(() => {
  const { start, span } = range.value
  const lanes: number[] = []
  // 应用日志均为等宽时间点，按结束位置排队，避免同秒大量事件反复从第一行扫描。
  const points = items.value.every(item => item.end === item.start)
  const order: number[] = []
  let head = 0
  const min = Math.min(100, 1000 / width.value)
  return items.value.flatMap(item => {
    if (item.end < start || item.start > start + span) return []
    const left = clamp(100 * (item.start - start) / span, 0, 100 - min)
    const size = Math.max(min, Math.min(100, 100 * (item.end - start) / span) - left)
    if (points && order.length && lanes[order[order.length - 1]] <= left) {
      // 一个密集区已完全结束，后续稀疏点从顶行重新排布。
      lanes.length = order.length = head = 0
    }
    const free = points
      ? head < order.length && lanes[order[head]] <= left ? order[head++] : -1
      : lanes.findIndex(right => right <= left)
    const row = free < 0 ? lanes.length : free
    if (points) order.push(row)
    lanes[row] = left + size + 200 / width.value
    return [{ ...item, left, size, row }]
  })
})
const height = computed(() => bars.value.reduce((h, bar) => Math.max(h, (bar.row + 1) * 20), 40))
// 轨道最多展示 5 行，长历史只挂载附近的按钮，完整数据仍用于缩放、定位和键盘导航。
const visibleBars = computed(() => {
  if (bars.value.length <= 1000) return bars.value
  const top = Math.floor(clamp(scrollY.value, 0, height.value - 40) / 20)
  return bars.value.filter(bar => bar.row >= top - 5 && bar.row < top + 10)
})
const tabStop = computed(() => bars.value.find(bar => bar.id === props.selected)?.id ?? bars.value[0]?.id)
function locate(force = true) {
  const event = current.value
  if (!event) return
  const { start, span } = range.value
  if (force || event.end < start || event.start > start + span) {
    move((event.start + event.end - span) / 2)
  }
  void nextTick(() => {
    const el = track.value
    const bar = bars.value.find(b => b.id === props.selected)
    if (!el || !bar) return
    const y = bar.row * 20
    if (y < el.scrollTop || y + 20 > el.scrollTop + el.clientHeight) el.scrollTop = y
    scrollY.value = el.scrollTop
  })
}
watch(bounds, () => {
  if (view.value) move(view.value.start)
})
watch(() => current.value?.id, () => locate(false), { immediate: true })

function keydown(e: KeyboardEvent) {
  if (e.ctrlKey || e.altKey || e.metaKey) return
  switch (e.key) {
    case '+': case '=': zoom(2); break
    case '-': zoom(0.5); break
    case 'ArrowLeft': pan(-0.25); break
    case 'ArrowRight': pan(0.25); break
    case 'Home': reset(); break
    case 'End': locate(); break
    case 'ArrowDown': case 'ArrowUp': {
      track.value?.focus({ preventScroll: true })
      const index = items.value.findIndex(item => item.id === props.selected)
      const next = clamp(index + (e.key === 'ArrowDown' ? 1 : -1), 0, items.value.length - 1)
      emit('select', items.value[next].id)
      break
    }
    default: return
  }
  e.preventDefault()
}
const ticks = computed(() => {
  const { start, span } = range.value
  const clockOnly = items.value[0]?.clockOnly
  const showDate = !clockOnly && new Date(start).toDateString() !== new Date(start + span).toDateString()
  return [0, 0.5, 1].map(part => {
    const d = new Date(Math.round(start + part * span))
    if (clockOnly) return d.toISOString().slice(11, span < 10000 ? 23 : 19)
    const pad = (n: number) => String(n).padStart(2, '0')
    const date = showDate ? pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' : ''
    const ms = span < 10000 ? '.' + String(d.getMilliseconds()).padStart(3, '0') : ''
    return date + [d.getHours(), d.getMinutes(), d.getSeconds()].map(pad).join(':') + ms
  })
})
</script>

<template>
  <section v-if="items.length" class="event-timeline" :aria-label="tr('时间线')">
    <div class="timeline-tools">
      <strong>{{ tr('时间线') }}</strong>
      <span class="rt-t3 rt-fs12">{{ tr('滚轮缩放，拖动或按住 Shift 滚动平移') }}</span>
      <div class="controls" dir="ltr">
        <n-button size="tiny" :aria-label="tr('向左平移')" :disabled="!view" @click="pan(-0.25)">←</n-button>
        <n-button size="tiny" :aria-label="tr('缩小')" :disabled="!view" @click="zoom(0.5)">−</n-button>
        <span class="rt-fs12">{{ Number(scale.toFixed(1)) }}×</span>
        <n-button size="tiny" :aria-label="tr('放大')" :disabled="range.span <= 1" @click="zoom(2)">+</n-button>
        <n-button size="tiny" :aria-label="tr('向右平移')" :disabled="!view" @click="pan(0.25)">→</n-button>
        <n-button size="tiny" :aria-label="tr('定位选中事件')" :disabled="!current" @click="locate()">{{ tr('定位') }}</n-button>
        <n-button size="tiny" :aria-label="tr('重置')" @click="reset">{{ tr('重置') }}</n-button>
      </div>
    </div>
    <div class="ticks rt-mono rt-fs12 rt-t3" dir="ltr">
      <span v-for="(tick, i) in ticks" :key="i">{{ tick }}</span>
    </div>
    <div ref="track" class="timeline-track" tabindex="0" dir="ltr" role="group" :aria-label="tr('时间线')"
         aria-keyshortcuts="ArrowLeft ArrowRight ArrowUp ArrowDown Home End + -"
         @scroll="scrollY = track?.scrollTop ?? 0" @keydown="keydown" @wheel.prevent="wheel" @pointerdown="pointerDown" @pointermove="pointerMove"
         @pointerup="stopDrag" @pointercancel="stopDrag" @lostpointercapture="stopDrag">
      <div class="lanes" :style="{ height: height + 'px' }">
        <button v-for="bar in visibleBars" :key="bar.id" type="button" class="timeline-event"
                :tabindex="tabStop === bar.id ? 0 : -1"
                :class="{ failed: bar.ok === false }" :aria-pressed="bar.id === selected"
                :title="bar.ts + ' · ' + bar.label + (bar.duration_ms == null ? '' : ' · ' + bar.duration_ms + ' ms')"
                :style="{ left: bar.left + '%', width: bar.size + '%', top: bar.row * 20 + 'px' }"
                @click="choose($event, bar.id)" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.event-timeline { padding: var(--rt-space-3); border: 1px solid var(--rt-border); border-radius: var(--rt-radius-md); }
.timeline-tools, .controls, .ticks { display: flex; align-items: center; flex-wrap: wrap; gap: var(--rt-space-2); }
.controls { margin-inline-start: auto; font-variant-numeric: tabular-nums; }
.ticks { margin-block: var(--rt-space-2) var(--rt-space-1); justify-content: space-between; }
.timeline-track {
  overflow: hidden auto; max-height: 100px; touch-action: pan-y; cursor: grab;
  background: repeating-linear-gradient(to right, var(--rt-border) 0 1px, transparent 1px 10%) var(--rt-surface1);
}
.timeline-track:active { cursor: grabbing; }
.lanes { position: relative; }
.timeline-event {
  position: absolute; height: 14px; margin-top: 3px; padding: 0; cursor: pointer;
  border: 0; border-radius: var(--rt-radius-sm); background: var(--rt-info);
}
.timeline-event.failed { background: var(--rt-error); border-inline-start: 3px solid var(--rt-text1); }
.timeline-event:hover, .timeline-event[aria-pressed="true"] { box-shadow: inset 0 0 0 2px var(--rt-text1); }
.timeline-event:focus-visible { outline: 2px solid var(--rt-focus); }
</style>
