import { desktopDrafts, persistDrafts, readDraft, refreshLayoutRevision, writeDraft } from './workspaceDraft'

let refreshing: Promise<void> | undefined
let needsRevision = false
let queued: unknown[] | undefined

/** The former primary may have edited its layout since this window was created. */
export function promoteDesktopLayout(): Promise<void> {
  if (refreshing) return refreshing
  needsRevision = true
  refreshing = refreshLayoutRevision().then(() => {
    needsRevision = false
    if (queued && desktopDrafts.value) writeDraft('layout', queued, false)
    queued = undefined
  }).finally(() => { refreshing = undefined })
  return refreshing
}

export async function readDesktopLayout(): Promise<unknown[]> {
  if (window.pywebview && !desktopDrafts.value) throw Error('profile unavailable')
  const saved = desktopDrafts.value && readDraft('layout')
  if (desktopDrafts.value && saved != null && !Array.isArray(saved)) throw Error('invalid layout')
  return Array.isArray(saved) ? saved : []
}

export function saveDesktopLayout(layout: unknown[]) {
  if (needsRevision) { queued = layout; return }
  if (desktopDrafts.value) writeDraft('layout', layout, false)
}

export async function persistDesktopLayout() {
  // An empty promoted window cannot supersede an unreadable desktop layout.
  // The shell separately flushes edits and checks conflicts before closing.
  if (!desktopDrafts.value && !queued?.length) return
  if (needsRevision) await promoteDesktopLayout()
  if (desktopDrafts.value) await persistDrafts()
}
