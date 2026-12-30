import { projectRoutes, type WorkspaceHost } from '../workspace'
import type { ProjectItem } from '../stores/projects'

/** Only navigation state may cross the address bar. Never forward a session,
 * operation token, an automatic action or an arbitrary return URL. */
export function entryFor(url: URL) {
  const match = url.pathname.match(/^\/p\/([\w-]{1,128})(\/[^/]*)?$/)
  const project = match?.[1] || ''
  const route = match?.[2] || (project ? '/overview' : url.pathname)
  if (!projectRoutes.has(route) && !(project && ['/jobs', '/prompts'].includes(route))) return
  const query = new URLSearchParams()
  for (const key of ['page','id','row','search','q','filter','file','node','speaker','status']) {
    const value = url.searchParams.get(key)
    if (value && value.length <= 256) query.set(key,value)
  }
  return { project, path: route + (query.size ? '?' + query : '') }
}

const initial = window.parent === window ? entryFor(new URL(location.href)) : undefined
let legacy = initial && !initial.project ? initial : undefined
export function legacyDestination() { return legacy?.path }
export function handledLegacyDestination() { legacy = undefined }
const explicitHome = location.pathname !== '/' && !location.hash.startsWith('#transfer=')
  && (performance.getEntriesByType?.('navigation')[0] as PerformanceNavigationTiming)?.type === 'navigate'
// Resolve the root before Vue Router starts. Preserve the native popup's
// one-time fragment, but strip all parameters of an external project link.
if (window.parent === window && (location.pathname === '/' || initial)) {
  history.replaceState(history.state, '', '/home/projects' + (initial ? '' : location.search + location.hash))
}

// Each top-level document owns its navigation order. Never send these numbers to peers.
let intent = 0
export function beginNavigation() { return ++intent }
export function currentNavigation() { return intent }

interface EntryHost extends WorkspaceHost {
  open(name: string, path?: string, expected?: string, entryIntent?: number): Promise<void>
}

export async function followEntry(host: EntryHost, list: () => Promise<ProjectItem[]>, entry = initial,
                                  ticket = beginNavigation()) {
  if (ticket !== intent) return
  if (!entry?.project) {
    if (explicitHome || entry) host.home('')
    return
  }
  try {
    const items = await list()
    if (ticket !== intent) return
    const item = items.find(item => item.project_id === entry.project)
    if (item) {
      await host.open(item.name, entry.path, entry.project, ticket)
      return ticket === intent ? true : undefined
    }
  } catch {
    // A failed lookup or lease can only redirect its own navigation.
  }
  if (ticket !== intent) return
  host.home('/projects')
  window.dispatchEvent(new Event('rt:project-not-found'))
  return false
}
