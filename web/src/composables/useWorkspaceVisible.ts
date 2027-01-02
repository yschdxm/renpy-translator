import { onScopeDispose, ref } from 'vue'

declare global {
  interface Window {
    rtPageVisible?: boolean
    rtStreamOnline?: boolean
  }
}

/** v-show 不改变 iframe 的 document.hidden。壳层负责通知真实标签切换。 */
export function useWorkspaceVisible() {
  const visible = ref(window.rtPageVisible !== false && !document.hidden)
  function update() { visible.value = window.rtPageVisible !== false && !document.hidden }
  window.addEventListener('rt:visibility', update)
  document.addEventListener('visibilitychange', update)
  onScopeDispose(() => {
    window.removeEventListener('rt:visibility', update)
    document.removeEventListener('visibilitychange', update)
  })
  return visible
}
