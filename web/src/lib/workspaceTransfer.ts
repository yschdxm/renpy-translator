import { api } from '../api/client'
import { tr } from '../i18n'
import { projectRoutes } from '../workspace'

declare global {
  interface Window {
    /** Live requests in this document only. Committed jobs no longer block a move. */
    rtHasPendingWrites?: () => boolean
  }
}

export interface Session { sid: string; name: string; project_id: string; generation: number }
export interface Receipt { status: 'prepared' | 'claimed' | 'committed' | 'aborted'; owner_epoch: number }
export interface Ticket { token: string; transfer_id: string }
export interface Preview { project_id: string; generation: number; view: string }
export interface Pending {
  key: string; proof: string; path: string; project_id: string; generation: number
  previous: Record<string, string | null>
  staged?: Record<string,string>
}

export function nonce() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, '0')).join('')
}

export function projectPath(route: string) {
  const path = route?.split('?')[0]
  return projectRoutes.has(path) || path === '/prompts' || path === '/jobs' ? route : '/overview'
}

function belongs(key: string, tab: Pick<Session,'project_id'|'generation'>) {
  const base = 'rt.draft.' + tab.project_id + '.'
  if (!key.startsWith(base)) return false
  return tab.generation === 1 ? !/^v\d+\./.test(key.slice(base.length)) :
    key.startsWith(base + 'v' + tab.generation + '.')
}

export function capture(tab: Session) {
  return Object.fromEntries(Object.keys(sessionStorage)
    .filter(k => belongs(k, tab)).map(k => [k, sessionStorage.getItem(k)!]))
}

export function restorePrevious(pending: Pending) {
  for (const [key, value] of Object.entries(pending.previous)) {
    if (!belongs(key, pending)) continue
    if (pending.staged && sessionStorage.getItem(key) !== pending.staged[key]) continue
    if (value === null) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, value)
  }
}

/** Stage a single generation before committing ownership. Undo partial quota failures. */
export function stage(snapshot: Preview, key: string, proof: string): Pending {
  const view = JSON.parse(snapshot.view)
  const staged: Record<string,string> = {}
  const pending: Pending = {key, proof, path: projectPath(view.path), project_id: snapshot.project_id,
    generation: snapshot.generation, previous: {}, staged}
  try {
    for (const [k, value] of Object.entries(view.drafts || {})) {
      if (!belongs(k, snapshot) || typeof value !== 'string') continue
      const prior = sessionStorage.getItem(k)
      if (prior === value) continue
      if (prior && JSON.parse(prior).dirty) throw Error(tr('请先保存未提交的修改'))
      pending.previous[k] = prior
      staged[k] = value
      sessionStorage.setItem(k, value)
    }
    return pending
  } catch (error) {
    restorePrevious(pending)
    throw error
  }
}

export function receipt(key: string) {
  return api.get<Receipt>('/api/transfers/' + key, AbortSignal.timeout(6000))
}

/** POST may finish after a network timeout. Resolve via receipt, never repeat commit. */
export async function bounded<T>(promise: Promise<T>, ms = 10000): Promise<T> {
  let timer = 0
  try {
    return await Promise.race([promise, new Promise<never>((_, reject) => {
      timer = window.setTimeout(() => reject(Error(tr('请等待操作完成'))), ms)
    })])
  } finally { window.clearTimeout(timer) }
}
