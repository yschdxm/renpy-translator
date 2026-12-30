import { createApp, nextTick } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './styles/global.css'

import { flushDrafts, hasDirtyDrafts, prepareDrafts, persistDrafts } from './lib/workspaceDraft'
import { projectId } from './workspace'
import { recordActiveScrollPosition } from './composables/usePageScroll'
import { reportClientFault } from './lib/clientFault'

if (projectId && window.parent !== window) {
  const parent = window.parent
  window.rtWorkspace = {
    open: (name, path, expected) => parent.rtWorkspace!.open(name, path, expected),
    home: route => parent.rtWorkspace!.home(route),
    close: () => parent.rtWorkspace!.close(),
  }
  window.addEventListener('keydown', event => {
    if (!event.defaultPrevented) parent.rtWorkspace?.shortcut?.(event)
  })
  if (parent.pywebview) window.pywebview = parent.pywebview
}
import { beginNavigation, currentNavigation, followEntry } from './lib/workspaceNavigation'
import { useProjectsStore, type ProjectItem } from './stores/projects'
import { api } from './api/client'
if (!projectId) {
  // A choice made while layout restoration is still running supersedes the URL.
  const entryIntent = beginNavigation()
  window.addEventListener('rt:workspace-ready', () => {
    const projects = useProjectsStore()
    void followEntry(window.rtWorkspace!, async () => {
      const items = await api.get<ProjectItem[]>('/api/projects')
      if (entryIntent === currentNavigation()) projects.list = items
      return items
    }, undefined, entryIntent)
  }, {once:true})
}
const app = createApp(App)
app.config.errorHandler = (error, _instance, info) => {
  console.error(error)
  reportClientFault('vue', error, info)
}
window.addEventListener('error', event => reportClientFault('window', event.error))
window.addEventListener('unhandledrejection', event => reportClientFault('promise', event.reason))
app.use(createPinia())
app.use(router)
declare global {
  interface Window { rtPersist?: () => Promise<void> }
}
async function mountWorkspace() {
  // Do not transmit any private snapshot to a remote or shared service.
  const local = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)
  await prepareDrafts(local)
  window.rtFlush = () => {
    if (projectId) recordActiveScrollPosition(router.currentRoute.value.path)
    flushDrafts()
    return hasDirtyDrafts()
  }
  window.rtPersist = persistDrafts
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) void persistDrafts().catch(() => {})
  })
  const sessionRendered = projectId && new Promise<void>(resolve => {
    window.addEventListener('rt:session-rendered', () => resolve(), {once:true})
  })
  app.mount('#app')
  if (document.querySelector('#app > *')) document.getElementById('boot-status')?.remove()
  if (projectId && window.parent !== window) {
    await Promise.all([router.isReady(), sessionRendered])
    await nextTick()
    window.rtRoute = () => router.currentRoute.value.fullPath
    window.rtNavigate = path => { void router.push(path) }
    window.parent.dispatchEvent(new CustomEvent('rt:editor-ready', { detail: window.frameElement }))
  }
}
void mountWorkspace()
