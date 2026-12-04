/** 页面状态保留（keep-alive）配套：滚动位置保存/恢复 + 激活时后台刷新
 *
 * 滚动容器是每页 PageShell 的 body（`.page-shell__body`）。keep-alive 失活页的
 * DOM 已被摘出文档，所以文档里同一时刻只有活动页的 body——按选择器取即可，
 * 不需要页面自己注入（页面组件是 PageShell 的父级，inject 拿不到子级的 provide）。
 * 按路由 path 分别记录；激活时先恢复位置，再按当前查询条件后台刷新，刷新后
 * 二次恢复防止表格重绘把位置顶走。状态保留≠数据陈旧：页码/筛选不动，数据更新。
 */
import { nextTick, onActivated, onDeactivated } from 'vue'
import { useRoute } from 'vue-router'

const positions = new Map<string, number>()

/** 当前活动页的滚动容器（没有 PageShell 的页面返回 null） */
export function activeScrollEl(): HTMLElement | null {
  return document.querySelector('.page-shell__body')
}

/** 路由离开前（DOM 未变）记录当前活动页的滚动位置 */
export function recordActiveScrollPosition(path: string) {
  const el = activeScrollEl()
  if (el) positions.set(path, el.scrollTop)
}

/** 项目切换时调用：旧项目的滚动位置全部作废 */
export function clearPageScrollPositions() {
  positions.clear()
}

export function usePageScroll(refresh?: () => Promise<unknown> | void) {
  const route = useRoute()
  let wasDeactivated = false

  function restore(saved: number | undefined) {
    const el = activeScrollEl()
    if (el && saved !== undefined) el.scrollTop = saved
  }

  onDeactivated(() => {
    wasDeactivated = true
  })
  onActivated(async () => {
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
