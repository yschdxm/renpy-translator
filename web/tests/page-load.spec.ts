import { effectScope } from 'vue'
import { expect, it, vi } from 'vitest'
import { usePageLoad } from '../src/composables/usePageLoad'

it('旧成功、旧失败与销毁后的响应都不修改最新数据或加载状态', async () => {
  const scope = effectScope()
  const apply = vi.fn()
  const report = vi.fn()
  const replies: { resolve: (value: number) => void; reject: (reason: Error) => void }[] = []
  const page = scope.run(() => usePageLoad(
    () => new Promise<number>((resolve, reject) => { replies.push({ resolve, reject }) }),
    apply, report,
  ))!
  const first = page.refresh()
  const second = page.refresh()
  const latest = page.refresh()
  replies[0].resolve(1)
  replies[1].reject(new Error('old'))
  await Promise.all([first, second])
  expect(page.loading.value).toBe(true)
  expect(apply).not.toHaveBeenCalled()
  expect(report).not.toHaveBeenCalled()
  replies[2].resolve(3)
  await latest
  expect(apply).toHaveBeenCalledWith(3)
  expect(page.loading.value).toBe(false)
  const last = page.refresh()
  scope.stop()
  replies[3].resolve(4)
  await last
  expect(apply).toHaveBeenCalledTimes(1)
})
