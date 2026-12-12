/**
 * keep-alive 页面的激活状态与停用回调。
 *
 * 外壳按「路径 + 当前项目 + 切换计数」缓存页面实例；keep-alive 只摘掉实例
 * 自己的 DOM，不停止它的监听——缓存实例上的 watch 照常触发、实例照常渲染，
 * 而弹窗渲染在 body 下，不随实例 DOM 一起被摘掉。所以：
 *   - 带副作用的监听（路由参数触发弹窗、任务终结刷新）必须只在实例激活时响应；
 *   - 停用时必须关掉已打开的弹窗，否则旧弹窗留在屏幕上，与新实例的叠在一起。
 */
import { onActivated, onDeactivated, ref } from 'vue'

export function usePageActivation(onDeactivate?: () => void) {
  const isActive = ref(true)
  onActivated(() => {
    isActive.value = true
  })
  onDeactivated(() => {
    isActive.value = false
    onDeactivate?.()
  })
  return { isActive }
}
