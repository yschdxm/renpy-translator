import { onMounted, onUnmounted, watch } from 'vue'
import { api } from '../api/client'
import { projectId } from '../workspace'
import { useJobsStore } from '../stores/jobs'
import { useWorkspaceVisible } from './useWorkspaceVisible'

/** The shell owns the connection. Only the foreground document requests previews.
 * Summary, replay and activity have separate cursors and never start a task. */
export function useJobStream(onApp: (event: MessageEvent) => void) {
  const jobs = useJobsStore()
  const visible = useWorkspaceVisible()
  let source: EventSource | undefined
  let stream = ''
  let revision = 0
  let retry = 0
  let stale = false
  let subscribed = ''
  let fallback = 0
  let connecting = 0
  let unlock: (() => void) | undefined
  let closed = false
  const interests = new Map<Window, string[]>()

  function change(online: boolean, force = false) {
    window.rtStreamOnline = online
    window.dispatchEvent(new CustomEvent('rt:stream-state', {detail:force}))
  }
  function subscribe() {
    if (!stream) return
    for (const owner of interests.keys()) if (owner.closed) interests.delete(owner)
    const ids = [...new Set([...interests.values()].flat())].slice(0,500)
    const current = JSON.stringify(ids)
    if (current === subscribed) return
    subscribed = current
    const token = ++revision
    void api.put('/api/events/subscriptions', { stream, revision:token, ids }).then(() => {
      if (!closed && stream && token === revision && !window.rtStreamOnline) change(true)
    }).catch(() => {
      if (closed || !stream || token !== revision) return
      subscribed = ''
      change(false)
      window.clearTimeout(retry)
      retry = window.setTimeout(subscribe, 1500)
    })
  }
  function selection(event: Event) {
    const { owner, ids } = (event as CustomEvent).detail
    if (ids.length) interests.set(owner, ids)
    else interests.delete(owner)
    queueMicrotask(subscribe)
  }
  function request(ids: string[]) {
    if (!window.rtWorkspace) return
    window.parent.dispatchEvent(new CustomEvent('rt:interest', { detail:{ owner:window, ids } }))
  }
  const release = () => request([])
  const wanted = () => visible.value ? jobs.activeJobs.map(j => j.id) : []
  watch(wanted, request)
  function receive(event: Event) {
    if (visible.value) jobs.activity((event as CustomEvent).detail)
  }

  function reconcile(event?: Event) {
    if ((event as CustomEvent | undefined)?.detail) stale = true
    jobs.streamState(!!window.rtStreamOnline)
    window.clearTimeout(fallback)
    if (!window.rtStreamOnline) {
      stale = true
      fallback = window.setTimeout(discover, 2500)
      return
    }
    if (!stale) return
    stale = false
    void jobs.restore().then(() => jobs.refreshHistory()).catch(() => {
      stale = true
      if (!closed) recovery = window.setTimeout(reconcile, 2000)
    })
  }
  async function discover() {
    if (closed || window.rtStreamOnline) return
    try { await jobs.restore() } catch { /* next attempt or stream reconnection */ }
    if (!closed && !window.rtStreamOnline) fallback = window.setTimeout(discover, 5000)
  }
  let recovery = 0
  function sync() {
    window.clearTimeout(recovery)
    stale = true
    change(true, true)
  }

  // Leave space for controls, uploads and recovery on the shared HTTP/1 origin.
  // Web Locks are released automatically even if a detached window crashes.
  function acquireStream(slot = 0) {
    if (closed) return
    if (!navigator.locks) { connect(); return }
    if (slot === 4) {
      if (window.rtStreamOnline !== false) change(false)
      connecting = window.setTimeout(() => acquireStream(), 5000)
      return
    }
    void navigator.locks.request('rt.events.' + slot, { ifAvailable:true }, lock => {
      if (closed) return
      if (!lock) { acquireStream(slot + 1); return }
      connect()
      return new Promise<void>(resolve => { unlock = resolve })
    }).catch(() => { if (!closed && !source) connect() })
  }
  function connect() {
    source = new EventSource('/api/events?workspace=true')
    source.addEventListener('app', onApp)
    source.addEventListener('stream', event => {
      if (closed) return
      stream = JSON.parse(event.data).stream
      subscribed = ''
      // 初始查询可能早于握手返回，期间开始或结束的任务同样需要补齐。
      sync()
      subscribe()
    })
    source.addEventListener('gap', sync)
    source.addEventListener('error', () => {
      if (closed) return
      stream = ''
      revision++
      change(false)
      if (source?.readyState === 2) {
        window.clearTimeout(connecting)
        connecting = window.setTimeout(connect, 5000)
      }
    })
    source.addEventListener('job', event => {
      window.dispatchEvent(new CustomEvent('rt:job-summary', {detail:JSON.parse(event.data)}))
    })
    source.addEventListener('activity', event => {
      window.dispatchEvent(new CustomEvent('rt:activity', {detail:JSON.parse(event.data)}))
    })
  }

  watch(visible, shown => {
    if (shown && window.rtWorkspace) {
      for (const job of jobs.activeJobs) jobs.invalidate(job.id)
    } else if (!shown) jobs.clearActivities()
  })
  onMounted(() => {
    window.addEventListener('rt:stream-state', reconcile)
    window.addEventListener('rt:activity', receive)
    window.addEventListener('pagehide', release)
    if (!projectId) {
      window.addEventListener('rt:interest', selection)
      acquireStream()
    } else if (window.parent.rtStreamOnline !== undefined) {
      window.rtStreamOnline = window.parent.rtStreamOnline
      reconcile()
    }
    request(wanted())
  })
  onUnmounted(() => {
    closed = true
    release()
    window.removeEventListener('rt:interest', selection)
    window.removeEventListener('rt:activity', receive)
    window.removeEventListener('rt:stream-state', reconcile)
    window.removeEventListener('pagehide', release)
    window.clearTimeout(retry)
    window.clearTimeout(recovery)
    window.clearTimeout(fallback)
    window.clearTimeout(connecting)
    source?.close()
    unlock?.()
    stream = ''
  })
}
