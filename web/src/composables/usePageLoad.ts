import { onScopeDispose, ref } from 'vue'

/** 仅用于只读快照。新请求或页面销毁后，旧响应、异常和 finally 均不再影响当前页。 */
export function usePageLoad<T>(
  read: () => Promise<T>,
  apply: (value: T) => void,
  report: (error: unknown) => void,
) {
  const loading = ref(false)
  const failed = ref(false)
  let version = 0
  onScopeDispose(() => { version++ })
  async function refresh() {
    const ticket = ++version
    loading.value = true
    try {
      const value = await read()
      if (ticket !== version) return
      apply(value)
      failed.value = false
    } catch (error) {
      if (ticket !== version) return
      failed.value = true
      report(error)
    } finally {
      if (ticket === version) loading.value = false
    }
  }
  return { loading, failed, refresh }
}
