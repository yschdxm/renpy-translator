/** 页面状态保留（keep-alive）配套：滚动位置保存/恢复 + 激活时后台刷新
 *
 * 滚动容器是每页 PageShell 的 body（由 PageShell 通过 SCROLL_EL_KEY 提供），
 * 按路由 path 分别记录；激活时先恢复位置，再按当前查询条件后台刷新，刷新后
 * 二次恢复防止表格重绘把位置顶走。状态保留≠数据陈旧：页码/筛选不动，数据更新。
 */
import { inject, nextTick, onActivated, onDeactivated, onMounted, onUnmounted } from 'vue'
import type { InjectionKey } from 'vue'
import { useRoute } from 'vue-router'

const positions = new Map<string, number>()

export const SCROLL_EL_KEY: InjectionKey<() => HTMLElement | null> =
  Symbol('rtScrollEl')

/** 当前活动页的滚动元素取法（usePageScroll 注册/注销）。
 *  路由离开前用它记录位置——此时旧页面还没失活，DOM 与 scrollTop 都还在。 */
let activeGetEl: (() => HTMLElement | null) | null = null

/** 路由离开前（DOM 未变）记录当前活动页的滚动位置 */
export function recordActiveScrollPosition(path: string) {
  const el = activeGetEl?.()
  if (el) positions.set(path, el.scrollTop)
}

/** 项目切换时调用：旧项目的滚动位置全部作废 */
export function clearPageScrollPositions() {
  positions.clear()
}

export function usePageScroll(refresh?: () => Promise<unknown> | void) {
  const route = useRoute()
  const getEl = inject(SCROLL_EL_KEY, () => null)
  let wasDeactivated = false

  function restore(saved: number | undefined) {
    const el = getEl()
    if (el && saved !== undefined) el.scrollTop = saved
  }

  function release() {
    if (activeGetEl === getEl) activeGetEl = null
  }

  onMounted(() => { activeGetEl = getEl })
  onUnmounted(release)
  onDeactivated(() => {
    wasDeactivated = true
    release()
  })
  onActivated(async () => {
    activeGetEl = getEl
    if (!wasDeactivated) return  // 首次挂载：onMounted 已加载数据
    wasDeactivated = false
    const saved = positions.get(route.path)
    await nextTick()
    restore(saved)
    if (refresh) {
      // 刷新失败保留缓存数据与页码（各页 load 自报错误），不重置页面
      await Promise.resolve(refresh()).catch(() => {})
      await nextTick()
      restore(saved)
    }
  })
}
