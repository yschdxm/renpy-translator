/** 页面状态保留（keep-alive）配套：滚动位置保存/恢复 + 激活时后台刷新
 *
 * 滚动容器是每页 PageShell 的 body（`.page-shell__body`）。keep-alive 失活页的
 * DOM 已被摘出文档，所以文档里同一时刻只有活动页的 body——按选择器取即可，
 * 不需要页面自己注入（页面组件是 PageShell 的父级，inject 拿不到子级的 provide）。
 * 按路由 path 分别记录；激活时先恢复位置，再按当前查询条件后台刷新，刷新后
 * 二次恢复防止表格重绘把位置顶走。状态保留≠数据陈旧：页码/筛选不动，数据更新。
 */
import { nextTick, onActivated, onBeforeUnmount, onDeactivated } from 'vue'
import { useRoute } from 'vue-router'
import { readDraft, writeDraft } from '../lib/workspaceDraft'
import { projectId } from '../workspace'

const positions = new Map<string, number>()
const restoring = new WeakMap<HTMLElement, { path: string; top: number }>()

/** 当前活动页的滚动容器（没有 PageShell 的页面返回 null） */
export function activeScrollEl(): HTMLElement | null {
  return document.querySelector('.page-shell__body')
}

/** 路由离开或直接移交窗口前，记录当前活动页的滚动位置。 */
export function recordActiveScrollPosition(path: string) {
  const el = activeScrollEl()
  if (!el || positions.get(path) === el.scrollTop) return
  // 列表还未撑开时，浏览器截断的位置不能覆盖移交得到的目标位置。
  const waiting = restoring.get(el)
  if (waiting?.path === path && waiting.top === el.scrollTop) return
  positions.set(path, el.scrollTop)
  if (projectId) writeDraft('scroll', Object.fromEntries(positions), false)
}

/** 项目切换时调用：旧项目的滚动位置全部作废 */
export function clearPageScrollPositions() {
  positions.clear()
}

export function usePageScroll(refresh?: () => Promise<unknown> | void) {
  const route = useRoute()
  if (projectId && !positions.size) {
    for (const [path, top] of Object.entries(readDraft<Record<string, number>>('scroll') ?? {}))
      positions.set(path, top)
  }
  let wasDeactivated = false

  let activation = 0
  let stopWaiting: (() => void) | undefined
  function leave() {
    activation++
    stopWaiting?.()
    wasDeactivated = true
  }
  onDeactivated(leave)
  onBeforeUnmount(leave)
  onActivated(async () => {
    const first = !wasDeactivated
    wasDeactivated = false
    const token = ++activation
    const path = route.path
    const saved = positions.get(path)
    if (first && (!projectId || !saved)) return
    await nextTick()
    if (token !== activation || route.path !== path) return
    const el = activeScrollEl()
    const current = () => token === activation && route.path === path &&
      positions.get(path) === saved && el === activeScrollEl()
    if (el && saved !== undefined) el.scrollTop = saved
    if (first && el && saved && el.scrollTop < saved) {
      // 首次加载由页面自己的 onMounted 发起。只在高度被截断时等待表格渲染，
      // 不重复请求，也不将迟到的滚动写到另一页或覆盖用户的新位置。
      const waiting = { path, top: el.scrollTop }
      restoring.set(el, waiting)
      const observer = new MutationObserver(() => {
        if (!current() || el.scrollTop !== waiting.top) return stop()
        el.scrollTop = saved
        waiting.top = el.scrollTop
        if (waiting.top >= saved) stop()
      })
      const stop = () => {
        restoring.delete(el)
        observer.disconnect()
        el.removeEventListener('wheel', stop)
        el.removeEventListener('pointerdown', stop)
        window.clearTimeout(timer)
        stopWaiting = undefined
      }
      const timer = window.setTimeout(stop, 30000)
      stopWaiting = stop
      el.addEventListener('wheel', stop, {passive:true})
      el.addEventListener('pointerdown', stop)
      observer.observe(el, {childList:true, subtree:true})
    }
    if (!first && refresh) {
      // 刷新失败保留缓存数据与页码（各页 load 自报错误），不重置页面
      await Promise.resolve(refresh()).catch(() => {})
      await nextTick()
      if (el && saved !== undefined && current()) el.scrollTop = saved
    }
  })
}
