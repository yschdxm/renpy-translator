import { ref } from 'vue'
import { projectId, sessionId } from '../workspace'
import { api } from '../api/client'
import { nativeReady } from '../api/native'

// A document owns one scope. Never read the outer window's currently selected tab.
const generation = (window.frameElement as HTMLIFrameElement | null)?.dataset.generation
const base = () => 'rt.draft.' + (projectId || '@home') + '.' +
  (generation && generation !== '1' ? 'v' + generation + '.' : '')
const prefix = () => base() + (language ? encodeURIComponent(language) + '.' : '')
interface Content { dirty: boolean; value: unknown }
interface Snapshot extends Content { revision?: number; pending?: boolean; sent?: Content }
interface Remote { language: string; records: Record<string, Snapshot> }
const pending = new Map<string, Snapshot>()
const migrating = new Map<string, string>()
const unsent = new Map<string, Snapshot>()
const versions = new Map<string, number>()
const conflicts = new Map<string, unknown>()
// A language-less legacy editor and a newer scoped editor can both have pending
// input. Keep both until the user explicitly chooses which copy to discard.
const conflictKeys = new Map<string, string>()
let loading: Promise<void> | undefined
let timer: number | undefined
let enabled = false
let initialized = false
let profile = ''
let language = ''
export function draftProfile() { return profile }
export function draftTransferReady() { return !enabled || (!!profile && !conflicts.size) }
let delivery: Promise<void> | undefined
export const draftStatus = ref<'idle' | 'pending' | 'saved' | 'failed' | 'conflict'>('idle')
export const conflictCopy = ref('')
export const conflictResource = ref('')
export const desktopDrafts = ref(false)
const endpoint = () => sessionId ? '/api/sessions/' + sessionId + '/drafts/' : '/api/home/drafts/'

function snapshot(key: string): Snapshot | undefined {
  if (pending.has(key)) return pending.get(key)
  const raw = sessionStorage.getItem(key)
  if (!raw) return
  const saved = JSON.parse(raw)
  if (typeof saved?.dirty === 'boolean') return saved
}

function browserProfile() {
  const key = 'rt.private.profile'
  const existing = localStorage.getItem(key)
  if (existing && /^[0-9a-f]{64}$/.test(existing)) return existing
  const generated = Array.from(crypto.getRandomValues(new Uint8Array(32)),
    byte => byte.toString(16).padStart(2, '0')).join('')
  localStorage.setItem(key, generated)
  return generated
}

function showConflict() {
  const resource = conflicts.keys().next().value || ''
  conflictResource.value = resource
  conflictCopy.value = resource ? JSON.stringify(conflicts.get(resource) ?? null, null, 2) : ''
  if (resource) draftStatus.value = 'conflict'
}

function conflict(resource: string, other: unknown) {
  conflicts.set(resource, other)
  showConflict()
}

function payload(resource: string, item: Content) {
  return {dirty:item.dirty, value:item.dirty || resource === 'layout' ? item.value : null}
}

// SQLite stores sorted JSON. Property order is not an edit, array order is.
function canonical(value: unknown) {
  return JSON.stringify(value, (_, object) => object && typeof object === 'object' && !Array.isArray(object)
    ? Object.fromEntries(Object.keys(object).sort().map(k => [k, object[k]])) : object)
}

function matches(resource: string, record: Snapshot | undefined, item: Content) {
  return !!record && canonical(payload(resource, record)) === canonical(payload(resource, item))
}

const legacyResources = ['texts.ui','texts.dialogue','texts.ui.selection','texts.dialogue.selection',
  'glossary.create','glossary.edit','names.edit','prompts','style-guide','names.list','glossary.list',
  'scroll','font-config','export']

// Selection tokens can be reconstructed. Never queue them with human input or
// leave an older selection behind if the replacement cannot fit.
const selections = ['texts.ui.selection','texts.dialogue.selection']
function quotaExceeded(error: unknown) {
  return error instanceof DOMException && error.name === 'QuotaExceededError'
}

function finishMigration(key: string) {
  const old = migrating.get(key)
  if (old) {
    sessionStorage.removeItem(old)
    migrating.delete(key)
  }
}

function cacheSnapshot(key: string, data: Snapshot) {
  const json = JSON.stringify(data)
  try { sessionStorage.setItem(key, json) }
  catch (error) {
    if (!quotaExceeded(error)) throw error
    for (const resource of selections) sessionStorage.removeItem(prefix() + resource)
    sessionStorage.setItem(key, json)
  }
  pending.delete(key)
  finishMigration(key)
}

// Recover in memory even when the session cache is full. A window handoff still
// has to flush every pending snapshot before it can safely take a copy.
function restoreSnapshot(key: string, data: Snapshot) {
  pending.set(key, data)
  try { cacheSnapshot(key, data) }
  catch (error) { if (!quotaExceeded(error)) throw error }
}

function cacheSelection(key: string, value: unknown) {
  sessionStorage.removeItem(key)
  // A token occupies 64 hex characters plus its numeric ID and JSON framing.
  if (value && typeof value === 'object' && Object.keys(value).length > 4096) return
  try { sessionStorage.setItem(key, JSON.stringify({dirty:false, value})) }
  catch (error) {
    if (!quotaExceeded(error)) throw error
  }
}

function migrateLegacy() {
  if (!projectId || !language) return
  // Match complete old keys, never scan other project generations or languages.
  for (const resource of legacyResources) {
    const old = base() + resource
    const key = prefix() + resource
    const stored = snapshot(old)
    if (!stored) continue
    const value = stored.value as {edit?:{row?:{tl_language?:string}}; tl_language?:string} | null
    const layer = value?.edit?.row?.tl_language || value?.tl_language
    if (layer && layer !== language) continue
    const scoped = snapshot(key)
    if (scoped) {
      if (!stored.dirty && !stored.pending) continue
      if (canonical(stored) !== canonical(scoped)) {
        conflictKeys.set(resource, old)
        conflict(resource, scoped.value)
        continue
      }
    }
    if (!stored.dirty && selections.includes(resource)) {
      cacheSelection(key, stored.value)
      sessionStorage.removeItem(old)
      continue
    }
    // Write the replacement first. Storage failure must leave the only copy intact.
    migrating.set(key, old)
    pending.delete(old)
    restoreSnapshot(key, stored)
  }
}

function reconcile(resource: string, record: Snapshot | undefined) {
  const key = prefix() + resource
  const stored = snapshot(key)
  const revision = record?.revision ?? 0
  versions.set(resource, revision)
  if (conflictKeys.has(resource)) return
  if (stored?.pending || (stored?.dirty && stored.revision === undefined)) {
    const expected = stored.revision ?? 0
    if (matches(resource, record, stored)) {
      restoreSnapshot(key, {dirty:stored.dirty, value:stored.value, revision})
    } else if (expected === revision ||
        (expected + 1 === revision && stored.sent && matches(resource, record, stored.sent))) {
      // A later keystroke survived a reload while the previous save was in flight.
      const local = {dirty:stored.dirty, value:stored.value, revision, pending:true}
      unsent.set(resource, local)
      restoreSnapshot(key, local)
    } else conflict(resource, record?.value)
  } else if (stored?.dirty && (!record || revision < (stored.revision ?? 0) ||
             (revision === stored.revision && !matches(resource, record, stored)))) {
    conflict(resource, record?.value)
  } else if (record && (record.dirty || resource === 'layout')) {
    restoreSnapshot(key, record)
  } else if (stored?.dirty) {
    pending.delete(key)
    finishMigration(key)
    sessionStorage.removeItem(key)
  }
}

async function load() {
  const host = window.parent
  if (host === window && !window.pywebview) await nativeReady()
  const native = await host.pywebview?.api.draft_profile?.()
  if (host.pywebview && (!native || !/^[0-9a-f]{64}$/.test(native))) throw Error('profile unavailable')
  const identity = native || browserProfile()
  const data = await api.post<Remote>(endpoint() + 'read', {profile:identity})
  if (typeof data?.language !== 'string' || (!!projectId !== !!data.language) || !data.records)
    throw Error('draft scope unavailable')
  // A retry may overlap new input. Flush it under the original keys first.
  try { flushDrafts() }
  catch (error) { if (!quotaExceeded(error)) throw error }
  language = data.language
  migrateLegacy()
  const start = prefix()
  const keys = new Set(Object.keys(data.records))
  for (const k of [...Object.keys(sessionStorage), ...pending.keys()]) {
    if (k.startsWith(start)) keys.add(k.slice(start.length))
  }
  unsent.clear()
  for (const resource of keys) reconcile(resource, data.records[resource])
  profile = identity
  desktopDrafts.value = !!native
}

async function ensureProfile() {
  if (profile) return
  loading ??= load().finally(() => { loading = undefined })
  await loading
}

/** Load before mounting editors. LAN users have no shared server identity. */
export async function prepareDrafts(local: boolean) {
  initialized = true
  if (!local) return
  enabled = true
  try {
    // A browser popup inherits sessionStorage before the shell can clear it.
    // Never replay the opener's pending home edits in this new document.
    if (!projectId && /^#transfer=[\w-]+$/.test(location.hash)) {
      for (const k of Object.keys(sessionStorage)) if (k.startsWith('rt.draft.')) sessionStorage.removeItem(k)
    }
    await ensureProfile()
    if (conflicts.size) return
    if (unsent.size || pending.size) await persistDrafts()
    else draftStatus.value = hasDirtyDrafts() ? 'saved' : 'idle'
  } catch {
    if (!conflicts.size) draftStatus.value = 'failed'
  }
}

/** Only the newly promoted host may adopt the former primary's layout revision. */
export async function refreshLayoutRevision() {
  if (projectId || !enabled || !window.pywebview) return
  await ensureProfile()
  if (!desktopDrafts.value || conflicts.has('layout') || unsent.has('layout')) throw Error('draft pending')
  const current = await api.post<Remote>(endpoint() + 'read', {profile})
  if (current.language !== '' || !current.records) throw Error('draft scope unavailable')
  versions.set('layout', current.records.layout?.revision ?? 0)
}

export function readDraft<T>(resource: string): T | undefined {
  if (!projectId && !initialized) return
  try { return snapshot(conflictKeys.get(resource) || prefix() + resource)?.value as T | undefined }
  catch { return undefined }
}

/** Capture input immediately and coalesce keystrokes, including composition events. */
export function writeDraft(resource: string, value: unknown, dirty: boolean): void {
  if (!projectId && !initialized) return
  if (!dirty && (conflicts.has(resource) || (enabled && !profile))) return
  const key = conflictKeys.get(resource) || prefix() + resource
  if (!dirty && selections.includes(resource)) {
    cacheSelection(key, value)
    return
  }
  const durable = enabled && (dirty || resource === 'layout' || unsent.has(resource)
    || (versions.get(resource) ?? 0) > 0 && snapshotDirty(key))
  const item: Snapshot = { value, dirty }
  if (durable) {
    item.revision = conflicts.has(resource) ? (snapshot(key)?.revision ?? 0) : versions.get(resource) ?? 0
    item.sent = unsent.get(resource)?.sent
    item.pending = true
    unsent.set(resource, item)
    if (!conflicts.size) draftStatus.value = 'pending'
  }
  pending.set(key, item)
  if (timer === undefined) {
    timer = window.setTimeout(() => {
      void persistDrafts().catch(() => { /* status and the original input remain visible */ })
    }, 150)
  }
}

function snapshotDirty(key: string) {
  try { return !!snapshot(key)?.dirty } catch { return true }
}

export function flushDrafts(): void {
  // The shell also calls this to inspect dirty state. It must not cancel a
  // queued private-store write, even when caching the snapshot fails.
  if (!unsent.size) {
    window.clearTimeout(timer)
    timer = undefined
  }
  let quotaError: unknown
  for (const [key, data] of pending) {
    if (!key.startsWith(base())) continue
    try { cacheSnapshot(key, data) }
    catch (error) {
      if (!quotaExceeded(error)) throw error
      quotaError = error
    }
  }
  if (quotaError) throw quotaError
}

// A full session cache must still fail a handoff, but should not prevent any
// pending private-store writes. The final flush reports a persistent failure.
function flushBeforeDelivery() {
  window.clearTimeout(timer)
  timer = undefined
  try { flushDrafts() }
  catch (error) {
    if (!enabled || !unsent.size || !quotaExceeded(error))
      throw error
  }
}

async function save(resource: string, item: Snapshot): Promise<number> {
  const revision = item.revision ?? 0
  const sent = JSON.parse(JSON.stringify(payload(resource, item))) as Content
  item.sent = sent
  try {
    const result = await api.post<{revision:number}>(endpoint() + 'save',
      {profile, resource, language, revision, ...sent})
    if (result.revision !== revision + 1) throw Error('invalid draft revision')
    return result.revision
  } catch (error) {
    // A disconnected POST can already have committed. Never advance a newer
    // keystroke past an unrelated revision or a language change.
    const data = await api.post<Remote>(endpoint() + 'read', {profile})
    if (data.language !== language) throw error
    const current = data.records[resource]
    if (current?.revision === revision + 1 && matches(resource,current,sent)) return current.revision
    if ((current?.revision ?? 0) !== revision || (error as {code?:string}).code === 'DRAFT_CONFLICT')
      conflict(resource, current?.value)
    throw error
  }
}

async function drain() {
  while (unsent.size) {
    const [resource, item] = unsent.entries().next().value!
    if (conflicts.has(resource)) throw Error('draft pending')
    const revision = await save(resource,item)
    versions.set(resource, revision)
    const latest = unsent.get(resource)!
    latest.revision = revision
    delete latest.sent
    if (latest === item) {
      unsent.delete(resource)
      latest.pending = false
    }
    pending.set(prefix() + resource, latest)
    flushBeforeDelivery()
  }
}

/** Explicit flush barrier used by native close, window handoff and deactivation. */
export async function persistDrafts(): Promise<void> {
  try {
    flushBeforeDelivery()
    if (!enabled) return
    if (!profile) {
      try { await ensureProfile() }
      catch (error) {
        draftStatus.value = 'failed'
        // Never trap a clean window when the native identity is temporarily unavailable.
        if (!unsent.size && !hasDirtyDrafts() && !conflicts.size) return
        throw error
      }
    }
    if (conflicts.size) throw Error('draft pending')
    while (unsent.size || delivery) {
      delivery ??= drain().finally(() => { delivery = undefined })
      await delivery
    }
    if (pending.size) flushDrafts()
    draftStatus.value = hasDirtyDrafts() ? 'saved' : 'idle'
  } catch (e) {
    if (!conflicts.size) draftStatus.value = 'failed'
    throw e
  }
}

export function discardConflict() {
  const resource = conflictResource.value
  if (!resource) return
  const key = conflictKeys.get(resource) || prefix() + resource
  finishMigration(key)
  sessionStorage.removeItem(key)
  unsent.delete(resource)
  pending.delete(key)
  conflictKeys.delete(resource)
  conflicts.delete(resource)
  showConflict()
  if (!conflicts.size) draftStatus.value = unsent.size ? 'pending' : hasDirtyDrafts() ? 'saved' : 'idle'
}

export function hasDirtyDrafts(): boolean {
  if (!projectId && !initialized) return false
  try {
    for (const key of new Set([...pending.keys(), ...Object.keys(sessionStorage)])) {
      if (!key.startsWith(prefix())) continue
      if (projectId && (!generation || generation === '1') && /^v\d+\./.test(key.slice(base().length))) continue
      const item = snapshot(key)
      if (item?.dirty || (enabled && !profile && item?.pending)) return true
    }
    return conflicts.size > 0
  } catch { return true }
}
