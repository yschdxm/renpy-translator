<script setup lang="ts">
import { tabPreview } from './lib/tabPreview'
import { computed, h, nextTick, onMounted, onUnmounted, ref, shallowRef, watch, type CSSProperties } from 'vue'
import { useRouter } from 'vue-router'
import { NIcon, NPopover, NInput, NDropdown, useMessage } from 'naive-ui'
import { HomeOutline, AddOutline, DesktopOutline, MoonOutline, SunnyOutline, CloseOutline, RemoveOutline,
  SquareOutline, CopyOutline, FolderOutline, ExpandOutline, ContractOutline } from '@vicons/ionicons5'
import { tr } from './i18n'
import { renderIcon } from './components/icons'
import { useThemeStore, type ThemeMode } from './theme/theme'
import { api, toastError } from './api/client'
import { nativeReady, type WindowInfo } from './api/native'
import { draftProfile, draftTransferReady } from './lib/workspaceDraft'
import { beginNavigation, currentNavigation } from './lib/workspaceNavigation'
import { readDesktopLayout, saveDesktopLayout, persistDesktopLayout, promoteDesktopLayout } from './lib/workspaceLayout'
import { bounded, capture, nonce, projectPath, receipt, restorePrevious, stage,
  type Session, type Pending, type Ticket, type Preview } from './lib/workspaceTransfer'
import { useProjectsStore } from './stores/projects'
import { useUploadsStore } from './stores/uploads'

interface Tab extends Session { ready?: boolean; path: string; busy?: boolean; progress?: string; dirty?: boolean; outgoing?: string }
interface Outgoing {
  tab: Tab; expected?: string; target?: string; ticket?: Ticket; timer: number; checking?: boolean; warned?:boolean
  path: string; drafts: Record<string,string>; popup?: Window | null
  restoreFocus?: number; reveal?: () => void
}
const leaving = ref(new Set<string>())
// Each rollback switch affects only new views. Existing handoffs still reconcile.
const singleTab = import.meta.env.VITE_RT_SINGLE_TAB === '1'
const allowDetach = import.meta.env.VITE_RT_DISABLE_DETACH !== '1'
const tabs = ref<Tab[]>([])
// Reordering an iframe in the DOM reloads its document and loses live edits.
const editors = computed(() => [...tabs.value].sort((a,b) => a.sid.localeCompare(b.sid)))
const selected = ref('')
const preview = shallowRef<{name:string; request:OpenRequest}>()
const router = useRouter()
const message = useMessage()
const theme = useThemeStore()
const themes = computed(() => [
  { key:'system', label:tr('跟随系统'), glyph:DesktopOutline },
  { key:'light', label:tr('浅色'), glyph:SunnyOutline },
  { key:'dark', label:tr('深色'), glyph:MoonOutline },
])
const themeOptions = computed(() => themes.value.map(({key,label,glyph}) => ({key,label,icon:renderIcon(glyph)})))
const currentTheme = computed(() => themes.value.find(opt => opt.key === theme.mode)!)
function switchTheme(key:ThemeMode) { theme.setMode(key) }
const projects = useProjectsStore()
const uploads = useUploadsStore()
const choosing = ref(false)
const filter = ref('')
const matches = computed(() => [...new Set([...tabs.value.map(t => t.name),
  ...projects.list.map(p => p.name)])].filter(name => name.toLocaleLowerCase()
    .includes(filter.value.trim().toLocaleLowerCase())))
function choose(show: boolean) {
  choosing.value = show
  if (!show) return
  filter.value = ''
  void projects.refresh().catch(e => toastError(message, e))
}
function chooseName(name?: string) {
  if (!name) return
  choose(false)
  void open(name).catch(e => toastError(message, e))
}
const frames = new Map<string, HTMLIFrameElement>()
interface OpenRequest {
  expected: string; generation?: number; path?: string; intent: number
  source: 'entry' | 'user' | 'restore'; activate: boolean; cancelled?:boolean
}
const opening = new Map<string, { request:OpenRequest; task:Promise<void> }>()
const restoreIntent = currentNavigation()
let destination: { sid:string; path:string; intent:number } | undefined
const windowInfo = ref<WindowInfo>()
const fullscreenLabel = computed(() => windowInfo.value?.fullscreen ? tr('退出全屏') : tr('进入全屏'))
const mac = computed(() => windowInfo.value?.platform === 'darwin')
let stateRevision = 0
const active = computed(() => tabs.value.find(t => t.sid === selected.value))
const received = location.hash.match(/^#transfer=([\w-]+)$/)?.[1]
const layoutKey = 'rt.workspace.layout'
const dragId = ref('')
let heartbeat = 0
let closing = false
const channel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('rt.workspace') : null
let id = nonce()
let group = id
let restored = false
let layoutReadable = true
let quitting = false
let focused = Date.now()
const activity = new Map<string,number>()
const peers = new Map<string, Array<Pick<Session,'name'|'project_id'|'generation'>>>()
interface DropPoint { screenX:number; screenY:number }
interface DropStrip { left:number; top:number; width:number; height:number; nativeId?:string }
const strips = new Map<string,DropStrip>()
const bar = ref<HTMLElement>()
// Browser chrome can have an asymmetric title bar or side panel. Use actual
// client coordinates when available and keep the inset when the window moves.
let inset: {x:number; y:number} | undefined
function measureInset(e:PointerEvent) {
  if (e.isTrusted && !pointer) inset = {x:e.screenX-e.clientX-window.screenX, y:e.screenY-e.clientY-window.screenY}
}
function dropStrip(): DropStrip {
  const edge = Math.max(0, (window.outerWidth - window.innerWidth) / 2)
  return { left:window.screenX + (inset?.x ?? edge),
    top:window.screenY + (inset?.y ?? Math.max(0,window.outerHeight - window.innerHeight - edge)),
    width:window.innerWidth, height:bar.value?.offsetHeight || 38 }
}
function browserTarget(point: DropPoint) {
  return [...strips].filter(([,r]) => point.screenX >= r.left && point.screenX < r.left + r.width &&
    point.screenY >= r.top && point.screenY < r.top + r.height)
    .sort(([a],[b]) => (activity.get(b) || 0) - (activity.get(a) || 0))[0]?.[0]
}
function announce(join = false) {
  channel?.postMessage({kind:'tabs', from:id, group, join, focused, slot:windowInfo.value?.slot,
    nativeId:windowInfo.value?.id, strip:dropStrip(),
    tabs:tabs.value.map(({name, project_id, generation}) => ({name,project_id,generation}))})
}
watch(() => tabs.value.map(t => t.sid), () => announce())
const destinations = new Map<string, Outgoing>()
const detached = ref(!!received)
const loading = computed(() => !!preview.value || (active.value ? !active.value.ready : detached.value))
const loadingName = computed(() => preview.value?.name || active.value?.name)
const primary = ref('')
const incoming = new Map<string, Pending>()
const pendingKey = 'rt.workspace.incoming'
const groupKey = 'rt.workspace.group'
const receiving = new Set<string>()
const slots = new Map<number,string>()
const composing = new WeakSet<Document>()
function beginHomeComposition() { composing.add(document) }
function endHomeComposition() { composing.delete(document) }
const retry = new Map<string, number>()
let disposed = false

function deliverPath(frame?: HTMLIFrameElement) {
  if (!destination || !frame || disposed) return
  const {sid, path, intent} = destination
  if (intent !== currentNavigation() || selected.value !== sid || frames.get(sid) !== frame) return
  const editor = frame.contentWindow
  if (!editor?.rtNavigate) return
  destination = undefined
  editor.rtNavigate(path)
}
function editorReady(event: Event) {
  const frame = (event as CustomEvent<HTMLIFrameElement>).detail
  const tab = tabs.value.find(t => frames.get(t.sid) === frame)
  if (!tab) return
  tab.ready = true
  syncVisibility()
  deliverPath(frame)
}
function frameLoaded(event: Event) {
  const frame = event.target as HTMLIFrameElement
  syncVisibility()
  deliverPath(frame)
  const doc = frame.contentDocument
  if (!doc) return
  doc.addEventListener('compositionstart', () => composing.add(doc), true)
  doc.addEventListener('compositionend', () => composing.delete(doc), true)
}

async function persist(t: Tab) {
  const frame = frames.get(t.sid)
  if (frame?.contentDocument && composing.has(frame.contentDocument)) throw Error(tr('请等待操作完成'))
  await frame?.contentWindow?.rtPersist?.()
}

function pathFor(tab: Tab) {
  if (destination?.sid === tab.sid && destination.intent === currentNavigation())
    return projectPath(destination.path)
  const route = frames.get(tab.sid)?.contentWindow?.rtRoute?.() || tab.path
  return projectPath(route)
}
function saveLayout(required = false) {
  if (closing || !restored) return
  if (!layoutReadable && !tabs.value.length) return
  const layout: Saved[] = tabs.value.map(t => ({ name: t.name, project_id: t.project_id, generation: t.generation,
    path: pathFor(t), selected: t.sid === selected.value, outgoing: t.outgoing }))
  layout.push(...unresolved.values())
  layout.push(...unavailable.values())
  try {
    sessionStorage.setItem(layoutKey, JSON.stringify(layout))
    sessionStorage.setItem(groupKey, JSON.stringify({ group, primary: primary.value, id }))
    if (!detached.value && layoutReadable) saveDesktopLayout(layout)
  } catch (error) { if (required) throw error }
}
function focus(sid: string, intent = beginNavigation(), path?: string) {
  if (disposed || intent !== currentNavigation()) return
  preview.value = undefined
  if (selected.value !== sid && active.value && !active.value.busy) {
    void persist(active.value).catch(e => toastError(message, e))
  }
  selected.value = sid
  destination = path ? {sid, path, intent} : undefined
  requestAnimationFrame(() => {
    if (disposed || selected.value !== sid || intent !== currentNavigation()) return
    const target = frames.get(sid)
    if (!target) return
    target.contentWindow?.dispatchEvent(new Event('resize'))
    document.querySelector('.bar .slot.current')?.scrollIntoView({block:'nearest',inline:'nearest'})
  })
  saveLayout()
  deliverPath(frames.get(sid))
  if (!sid && !detached.value) void projects.refresh().catch(e => toastError(message, e))
}
async function create(name: string, request: OpenRequest) {
  const session = await api.post<Session>('/api/sessions',
    { name, project_id: request.expected, generation: request.generation })
  if (disposed || request.cancelled || (request.source === 'entry' && request.intent !== currentNavigation())) {
    // A fresh open must not join a lease whose DELETE is already in flight.
    if (opening.get(name)?.request === request) opening.delete(name)
    await api.del('/api/sessions/' + session.sid)
    return
  }
  unavailable.delete(session.project_id)
  tabs.value.push({ ...session, path:request.path || '/overview' })
  if (request.activate && request.intent === currentNavigation()) focus(session.sid, request.intent)
  else saveLayout()
}
function cancelPreview() {
  if (!preview.value) return
  const {name, request} = preview.value
  request.cancelled = true
  opening.delete(name)
  focus(selected.value)
}
function acquire(name: string, request: OpenRequest) {
  const pending = opening.get(name)
  if (pending) {
    if (pending.request.expected !== request.expected || pending.request.generation !== request.generation)
      return Promise.reject(Error(tr('项目已变化，请打开原项目并核对范围')))
    // A later explicit choice adopts the lease, never the earlier URL's destination.
    if (request.source !== 'restore') {
      Object.assign(pending.request,request)
      preview.value = {name, request:pending.request}
    }
    return pending.task
  }
  if (singleTab && (tabs.value.length || opening.size || incoming.size))
    return Promise.reject(Error(tr('项目仍在使用，请先关闭对应标签')))
  if (request.activate && request.intent === currentNavigation()) preview.value = {name, request}
  const task = create(name, request).finally(() => {
    if (preview.value?.request === request) preview.value = undefined
    if (opening.get(name)?.request === request) opening.delete(name)
    closeIfEmpty()
  })
  opening.set(name, {request,task})
  return task
}
function open(name: string, path?: string, expected = '', entryIntent?: number): Promise<void> {
  if (singleTab && opening.size && !opening.has(name))
    return Promise.reject(Error(tr('项目仍在使用，请先关闭对应标签')))
  const intent = entryIntent ?? beginNavigation()
  if (disposed || intent !== currentNavigation()) return Promise.resolve()
  const catalog = projects.list.find(p => p.name === name)
  const retryTab = [...unavailable.values()].find(t => t.name === name)
  expected ||= catalog?.project_id || retryTab?.project_id || ''
  const generation = expected && catalog?.project_id === expected ? catalog.generation :
    retryTab?.project_id === expected ? retryTab.generation : undefined
  if (expected && retryTab?.project_id === expected) path ??= retryTab.path
  const changed = () => Promise.reject(Error(tr('项目已变化，请打开原项目并核对范围')))
  if (quitting || receiving.size || incoming.size ||
      [...unresolved.values()].some(t => t.name === name || t.project_id === expected))
    return Promise.reject(Error(tr('请等待操作完成')))
  const existing = tabs.value.find(t => t.name === name)
  if (existing) {
    if ((expected && existing.project_id !== expected) ||
        (generation !== undefined && existing.generation !== generation)) return changed()
    if (existing.busy) return Promise.reject(Error(tr('请等待操作完成')))
    focus(existing.sid, intent, path)
    return Promise.resolve()
  }
  for (const [peer, list] of peers) {
    const other = list.find(t => t.name === name && (!expected || t.project_id === expected))
    if (other) {
      if (generation !== undefined && other.generation !== generation) return changed()
      channel?.postMessage({kind:'focus', from:id, to:peer, name, path, group,
        project_id:other.project_id, generation:other.generation})
      return Promise.resolve()
    }
  }
  return acquire(name, {expected, generation, path, intent, activate:true,
    source:entryIntent === undefined ? 'user' : 'entry'})
}
function goHome(path?: string) {
  choosing.value = false
  if (detached.value) {
    beginNavigation()
    if (window.pywebview && (!path || !primary.value)) { nativeAction('focus_home'); return }
    channel?.postMessage({kind:'home', to:primary.value, from:id, group, path})
    return
  }
  focus('')
  if (path) void router.push(path)
}
function flush(t: Tab) {
  try { return frames.get(t.sid)?.contentWindow?.rtFlush?.() ?? false }
  catch { throw new Error(tr('请先保存未提交的修改')) }
}
function editorWriting(tab: Tab) {
  try { return !!frames.get(tab.sid)?.contentWindow?.rtHasPendingWrites?.() }
  catch { return true }
}
function windowWriting() {
  return window.rtHasPendingWrites?.() || tabs.value.some(editorWriting)
    || [...uploads.tasks.values()].some(task => task.status === 'uploading')
}
function remove(t: Tab) {
  const index = tabs.value.findIndex(other => other.sid === t.sid)
  if (index < 0) return
  if (pointer?.sid === t.sid) cancelDrag()
  tabs.value.splice(index, 1)
  progress.delete(t.project_id)
  if (selected.value === t.sid) focus(tabs.value[Math.min(index, tabs.value.length - 1)]?.sid || '')
  saveLayout()
}
async function close(t = active.value) {
  if (!t || t.busy || quitting) return
  try {
    if (editorWriting(t)) { message.warning(tr('请等待操作完成')); return }
    if (flush(t) && !window.confirm(tr('请先保存未提交的修改') + ' · ' + tr('关闭标签') + '？')) return
    if (selected.value === t.sid) beginNavigation()
    t.busy = true
    await persist(t)
    if (editorWriting(t)) { message.warning(tr('请等待操作完成')); return }
    await api.del('/api/sessions/' + t.sid)
    remove(t)
    closeIfEmpty()
  } catch (e) { toastError(message, e) }
  finally { t.busy = false }
}
async function prepareMaintenance(name: string, project?: string, generation?: number) {
  const tab = tabs.value.find(t => t.name === name || (!!project && t.project_id === project))
  if ([...peers.values()].some(list => list.some(t => t.name === name || (!!project && t.project_id === project)))) {
    message.warning(name + ' · ' + tr('项目仍在使用，请先关闭对应标签'))
    await open(name, undefined, project)
    return false
  }
  if (tab && ((project && project !== tab.project_id) || (generation && generation !== tab.generation))) {
    message.warning(tr('项目已变化，请打开原项目并核对范围'))
    return false
  }
  if (tab) {
    if (!window.confirm(tr('项目仍在使用，请先关闭对应标签') + '\n' + tr('关闭标签') + ' “' + tab.name + '”？')) return false
    await close(tab)
    if (tabs.value.some(t => t.project_id === tab.project_id)) return false
  }
  if (!project || !generation) return true
  const state = await api.get<{available:boolean; reason?:string}>(
    '/api/projects/' + encodeURIComponent(project) + '/maintenance?generation=' + generation)
  if (state.available) return true
  message.warning(name + ' · ' + (state.reason === 'open' ? tr('项目仍在使用，请先关闭对应标签')
    : tr('项目正在使用，请等待操作完成后重试')))
  return false
}
window.rtWorkspace = { open, home: goHome, close, shortcut: keys, prepareMaintenance }

function syncVisibility() {
  const show = (target: Window, visible: boolean) => {
    target.rtPageVisible = visible
    target.rtStreamOnline = window.rtStreamOnline
    target.dispatchEvent(new Event('rt:visibility'))
  }
  show(window, !detached.value && !selected.value)
  for (const [sid,frame] of frames) {
    if (frame.contentWindow) show(frame.contentWindow, sid === selected.value)
  }
}
watch([selected, detached], syncVisibility, { immediate:true, flush:'post' })
function streamState(event: Event) {
  for (const frame of frames.values()) {
    if (frame.contentWindow) {
      frame.contentWindow.rtStreamOnline = window.rtStreamOnline
      frame.contentWindow.dispatchEvent(new CustomEvent('rt:stream-state', {detail:(event as CustomEvent).detail}))
    }
  }
}
function relayActivity(event: Event) {
  const data = (event as CustomEvent).detail
  const t = active.value
  if (t && t.project_id === data.project_id && t.generation === data.generation) {
    frames.get(t.sid)?.contentWindow?.dispatchEvent(new CustomEvent('rt:activity', { detail:data }))
  }
}
function syncProgress(event: Event) {
  const { records, frame, changed } = (event as CustomEvent).detail as {
    records: { project_id?:string; generation?:number; id:string; progress:number; overall?:number }[]
    frame: HTMLIFrameElement | null
    changed: Set<string>
  }
  for (const t of tabs.value) {
    if (frame && frames.get(t.sid) !== frame) continue
    const values = new Map(records.filter(r => r.project_id === t.project_id && r.generation === t.generation)
      .map(r => [r.id, r.overall ?? r.progress]))
    // 摘要可能先于较早发出的快照抵达，保留期间的启动、进度和终态。
    for (const id of changed) {
      const newer = progress.get(t.project_id)?.get(id)
      if (newer === undefined) values.delete(id)
      else values.set(id, newer)
    }
    progress.set(t.project_id,values)
    t.progress = values.size ? Math.floor(100 * Math.max(...values.values())) + '%' : ''
  }
}

const progress = new Map<string, Map<string, number>>()
function jobSummary(event: Event) {
  const detail = (event as CustomEvent).detail
  const t = tabs.value.find(x => x.project_id === detail.project_id && x.generation === detail.generation)
  if (!t) return
  const values = progress.get(t.project_id) ?? new Map<string, number>()
  progress.set(t.project_id, values)
  if (detail.status && !['running','waiting_input'].includes(detail.status)) values.delete(detail.job_id)
  else values.set(detail.job_id, detail.overall ?? values.get(detail.job_id) ?? 0)
  t.progress = values.size ? Math.floor(100 * Math.max(...values.values())) + '%' : ''
  frames.get(t.sid)?.contentWindow?.dispatchEvent(new CustomEvent('rt:job-summary', { detail }))
}
function refreshModels() {
  for (const frame of frames.values()) frame.contentWindow?.dispatchEvent(new Event('rt:model-changed'))
}
function broadcastModels() {
  refreshModels()
  channel?.postMessage({ kind: 'models' })
}
function onDraft(event: StorageEvent) {
  if (!event.key?.startsWith('rt.draft.')) return
  for (const t of tabs.value) {
    if (event.key.startsWith('rt.draft.' + t.project_id + '.')) {
      try { t.dirty = flush(t) } catch { t.dirty = true }
    }
  }
}

let pointer: {
  id:number; x:number; y:number; sid:string
  button:HTMLElement; slot:HTMLElement; rect:DOMRect; stopPreview?: () => void
  follow?: (e:PointerEvent) => void
} | undefined

// 桥接调用可能慢于指针采样。只保留最新位置，避免松手后还在回放旧位置。
function followPoint(send:(x:number,y:number)=>Promise<unknown>) {
  let latest: [number,number] | undefined
  let pending: Promise<void> | undefined
  async function pump() {
    while (latest) {
      const point = latest
      latest = undefined
      try { await send(...point) } catch { /* 预览失败不影响交接 */ }
    }
    pending = undefined
  }
  return (x:number,y:number) => {
    latest = [x,y]
    return pending ??= pump()
  }
}
function directPointer(event:PointerEvent | DragEvent) {
  return 'pointerType' in event && (event.pointerType === 'touch' || event.pointerType === 'pen')
}
function screenPoint(event:PointerEvent | DragEvent) {
  // WebView2 的真实触摸事件可能把客户区坐标原样写进 screenX/Y。
  const relative = directPointer(event) && windowInfo.value?.platform === 'win32' && windowInfo.value.frameless &&
    event.screenX === event.clientX && event.screenY === event.clientY
  return relative
    ? {screenX:window.screenX + event.clientX, screenY:window.screenY + event.clientY}
    : {screenX:event.screenX, screenY:event.screenY}
}
const lifted = shallowRef<{
  sid:string; size:CSSProperties; style:CSSProperties; captured:boolean
}>()
let suppressClick = ''
function clickTab(event: MouseEvent, sid: string) {
  // Pointer capture can deliver a click to the source even after dropping elsewhere.
  const ignore = event.detail > 0 && suppressClick === sid
  suppressClick = ''
  if (!ignore) focus(sid)
}
function beginDrag(event: PointerEvent, tab: Tab) {
  if (pointer || tab.busy || !event.isPrimary || event.button !== 0) return
  suppressClick = ''
  const button = event.currentTarget as HTMLElement
  const slot = button.closest<HTMLElement>('.slot')!
  pointer = {id:event.pointerId, x:event.clientX, y:event.clientY, sid:tab.sid,
    button, slot, rect:slot.getBoundingClientRect()}
  try { button.setPointerCapture(event.pointerId) }
  catch { /* Window listeners still track in-document drops in older WebViews. */ }
  window.addEventListener('pointermove', trackDrag, true)
  window.addEventListener('pointerup', endDrag, true)
  window.addEventListener('pointercancel', cancelPointer, true)
}
function startDrag(sid:string) {
  dragId.value = sid
  // Refresh positions after a window has been moved to a different monitor.
  channel?.postMessage({kind:'locate',group,from:id})
}
function trackDrag(event: PointerEvent) {
  if (!pointer || pointer.id !== event.pointerId) return
  const {x,y,slot,button,rect,sid} = pointer
  const dx = event.clientX - x, dy = event.clientY - y
  if (!lifted.value) {
    if (Math.hypot(dx,dy) <= 6) return
    startDrag(sid)
    suppressClick = sid
    const native = window.pywebview?.api
    const info = windowInfo.value
    const size = {width:rect.width+'px',height:rect.height+'px'}
    lifted.value = {sid, size, style:{...size, position:'fixed', pointerEvents:'none'},
      captured:!!button.hasPointerCapture?.(event.pointerId)}
    const direct = directPointer(event)
    if (native?.tab_preview && info?.platform === 'win32' && (event.pointerType === 'mouse' || direct)) {
      const token = crypto.randomUUID()
      const grab = [x - rect.left, y - rect.top, rect.width, rect.height].map(v => Math.round(v * devicePixelRatio))
      const drag = pointer
      let contact = [0,0]
      let update: ReturnType<typeof followPoint> | undefined
      if (direct) drag.follow = e => {
        const dx = Math.round(e.clientX * devicePixelRatio), dy = Math.round(e.clientY * devicePixelRatio)
        contact = [dx,dy]
        void update?.(dx,dy)
      }
      // 等待 Vue 应用拖动态样式。若松手比位图生成快，禁止事后显示预览。
      void nextTick().then(async () => {
        if (pointer !== drag) return
        const png = await tabPreview(slot, grab[2]!, grab[3]!)
        if (pointer !== drag) return
        const initial = contact
        const started = (direct ? native.tab_preview!(token,png,grab,initial)
          : native.tab_preview!(token,png,grab)).catch(() => {})
        drag.stopPreview = () => { void started.then(() => native.tab_preview?.(token, '', [])).catch(() => {}) }
        await started
        if (pointer === drag && direct && native.tab_preview_move) {
          update = followPoint((x,y) => native.tab_preview_move!(token,x,y))
          if (contact !== initial) void update(contact[0]!,contact[1]!)
        }
      }).catch(() => { /* 图片解码失败不影响鼠标捕获、排序或移交 */ })
    }
  }
  pointer.follow?.(event)
  // Move only the compositor layer. Keep the editor tree out of pointer updates.
  slot.style.transform = `translate3d(${rect.left + dx}px, ${rect.top + dy}px, 0)`
}
function cancelPointer(event: PointerEvent) {
  if (pointer && pointer.id === event.pointerId) cancelDrag()
}
function cancelDrag() {
  const drag = pointer
  pointer = undefined
  dragId.value = ''
  lifted.value = undefined
  if (!drag) return
  drag.stopPreview?.()
  window.removeEventListener('pointermove', trackDrag, true)
  window.removeEventListener('pointerup', endDrag, true)
  window.removeEventListener('pointercancel', cancelPointer, true)
  drag.slot.style.removeProperty('transform')
  if (drag.button.hasPointerCapture?.(drag.id)) drag.button.releasePointerCapture(drag.id)
}
function endDrag(event: PointerEvent) {
  if (!pointer || pointer.id !== event.pointerId) return
  const {x:grabX,y:grabY} = pointer
  const tab = tabs.value.find(t => t.sid === lifted.value?.sid)
  cancelDrag()
  if (!tab) return
  const {clientX:x,clientY:y} = event
  const over = document.elementFromPoint(x,y)?.closest<HTMLElement>('.slot')
  if (over?.dataset.tab) reorder(over.dataset.tab, tab.sid)
  else if (x < 0 || y < 0 || x >= window.innerWidth || y >= window.innerHeight || y > 72) void dropTab(tab, event, [grabX,grabY])
}
function reorder(target: string, sid = dragId.value) {
  const source = tabs.value.findIndex(t => t.sid === sid)
  const dest = tabs.value.findIndex(t => t.sid === target)
  if (source >= 0 && dest >= 0 && source !== dest) {
    const [item] = tabs.value.splice(source, 1)
    tabs.value.splice(dest, 0, item)
    saveLayout()
  }
  dragId.value = ''
}
function dragStart(event: DragEvent, tab: Tab) {
  if (pointer || tab.busy) { event.preventDefault(); return }
  startDrag(tab.sid)
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('application/x-rt-tab', 'tab')
  }
}
function dragEnd(event: DragEvent) {
  if (pointer) return
  const tab = tabs.value.find(t => t.sid === dragId.value)
  dragId.value = ''
  if (!tab || event.dataTransfer?.dropEffect === 'move') return
  const { clientX: x, clientY: y } = event
  // Ignore Escape / cancelled drags reported as (0,0) and drops inside the tab strip.
  if (x < 0 || y < 0 || x >= window.innerWidth || y >= window.innerHeight || y > 72) void dropTab(tab, event)
}
function activateWindow() {
  if (window.pywebview) nativeAction('focus')
  else window.focus()
}
function finish(key: string, committed: boolean) {
  const item = destinations.get(key)
  if (!item) return
  const receiver = item.target || waiting.get(key) || item.expected
  destinations.delete(key)
  waiting.delete(key)
  window.clearTimeout(item.timer)
  leaving.value.delete(item.tab.sid)
  if (committed) {
    remove(item.tab)
    // Never remove a draft written after the confirmed snapshot.
    for (const [k, value] of Object.entries(item.drafts)) {
      if (sessionStorage.getItem(k) === value) sessionStorage.removeItem(k)
    }
    closeIfEmpty(item.reveal)
  } else {
    item.tab.busy = false
    delete item.tab.outgoing
    item.reveal?.()
    if (item.restoreFocus === currentNavigation()) focus(item.tab.sid)
    saveLayout()
    message.warning(tr('新窗口打开失败，原标签已保留'))
    if (item.popup && item.popup !== window) item.popup.close()
    if (receiver) channel?.postMessage({kind:'cancel', key, to:receiver})
  }
}
async function settle(key: string, cancel = false) {
  const item = destinations.get(key)
  if (!item || item.checking || disposed) return
  if (!item.ticket) { if (cancel) finish(key, false); return }
  const transfer_id = item.ticket.transfer_id
  item.checking = true
  window.clearTimeout(item.timer)
  try {
    const result = await receipt(transfer_id)
    if (result.status === 'committed' || result.status === 'aborted') {
      finish(key, result.status === 'committed')
      return
    }
    if (cancel) {
      await bounded(api.post('/api/sessions/' + item.tab.sid + '/abort', { transfer_id }))
      finish(key, false)
      return
    }
  } catch (e) {
    // A missing session or network failure cannot decide ownership. Keep the editor inert.
    if (!item.warned) toastError(message, e)
    item.warned = true
  } finally {
    item.checking = false
    if (!disposed && destinations.has(key)) {
      item.timer = window.setTimeout(() => settle(key, cancel), 2000)
    }
  }
}

async function prepare(key: string, target: string) {
  const item = destinations.get(key)
  if (!item || item.target || !/^[a-f0-9]{32}$/.test(target)) return
  item.target = target
  const tab = item.tab
  try {
    if (editorWriting(tab)) throw Error(tr('请等待操作完成'))
    const view = JSON.stringify({path:item.path, drafts:item.drafts})
    const ticket = await bounded(api.post<Ticket>('/api/sessions/' + tab.sid + '/transfer', {target, view}))
    if (!destinations.has(key) || disposed) {
      await api.post('/api/sessions/' + tab.sid + '/abort', {transfer_id:ticket.transfer_id})
      return
    }
    item.ticket = ticket
    tab.outgoing = ticket.transfer_id
    saveLayout(true)
    if (!detached.value) await persistDesktopLayout()
    if (!destinations.has(key) || disposed || item.checking) return
    channel?.postMessage({kind:'offer', key, ...ticket, from:id, to:target, group, primary:primary.value || id})
  } catch (e) { toastError(message, e); await settle(key, true) }
}

const waiting = new Map<string, string>()
const resolvingDrops = new Set<string>()
async function dropTab(tab: Tab, event: PointerEvent | DragEvent, grab?:[number,number]) {
  const {sid} = tab
  if (!allowDetach || !channel || !restored || quitting || tab.busy || resolvingDrops.has(sid)) return
  const direct = directPointer(event)
  const point = screenPoint(event)
  resolvingDrops.add(sid)
  try {
    const native = window.pywebview?.api
    let hit: string | null = null
    if (native?.workspace_drop_target) {
      const coords: [number, number] | [] = direct ? [point.screenX, point.screenY] : []
      hit = await native.workspace_drop_target(...coords)
      if (disposed || tab.sid !== sid || !tabs.value.includes(tab)) return
    }
    const peer = hit ? [...strips].find(([,strip]) => strip.nativeId === hit)?.[0]
      : hit == null ? browserTarget(point) : undefined
    if (hit && !peer) return
    // 先判定合并。独立窗口仅剩一个标签时，拖空只在松手后移动一次原窗。
    if (!peer && detached.value && tabs.value.length === 1) {
      if (grab && !tab.busy && !quitting)
        await native?.move_tab_window?.(point.screenX,point.screenY,...grab)
      return
    }
    await move(tab, false, point, peer)
  } catch (e) { toastError(message, e) }
  finally { resolvingDrops.delete(sid) }
}

async function move(tab: Tab, back = false, point?:DropPoint, peer?:string) {
  const frame = frames.get(tab.sid)
  if (!channel || tab.busy || !restored || quitting || !frame?.contentWindow?.rtFlush) return
  if (back ? !primary.value : !allowDetach) return
  if (editorWriting(tab) || (frame.contentDocument && composing.has(frame.contentDocument))) {
    message.warning(tr('请等待操作完成'))
    return
  }
  // Freeze the destination before another focus change or a late router handshake.
  const path = pathFor(tab)
  const pending = destination?.sid === tab.sid && destination.intent === currentNavigation() ? destination : null
  const intent = beginNavigation()
  if (pending) pending.intent = intent
  const key = nonce()
  tab.busy = true
  const item: Outgoing = {tab, path, drafts:{}, timer:window.setTimeout(() => settle(key, true), 25000)}
  destinations.set(key, item)
  try {
    const native = window.pywebview?.api
    const target = back ? primary.value : peer
    item.expected = target
    flush(tab)
    window.rtFlush?.()
    // 松手就切走来源视图；编辑器仍挂载，只有确认提交才销毁。
    if (target && detached.value && tabs.value.length === 1 && native?.window_action) {
      const hidden = native.window_action('hide_for_transfer').catch(() => false)
      item.reveal = () => { void hidden.then(() => native.window_action?.('restore_transfer')).catch(() => {}) }
    } else if (native && (!detached.value || tabs.value.length > 1)) {
      const remaining = tabs.value.filter(t => t !== tab && !t.busy)
      if (remaining.length || !detached.value) {
        leaving.value.add(tab.sid)
        if (selected.value === tab.sid) {
          item.restoreFocus = intent
          focus(remaining[Math.min(tabs.value.indexOf(tab),remaining.length-1)]?.sid || '', intent)
        }
      }
    }
    // The popup must open during the user gesture. Do not issue an offer until both
    // documents have durably saved their edits, even when ready arrives early.
    if (!target && !native?.open_workspace) {
      const position = point ? ',left=' + Math.round(point.screenX) + ',top=' + Math.round(point.screenY) : ''
      item.popup = window.open('/#transfer=' + key, '_blank', 'popup,width=1180,height=820' + position)
      if (!item.popup) { finish(key, false); return }
    }
    // 和草稿保存并行等待目标窗口就绪，保存成功后才能发送移交票据。
    if (target) channel.postMessage({kind:back ? 'return' : 'merge', key, to:target, from:id, group})
    await Promise.all([persist(tab), window.rtPersist?.()])
    if (editorWriting(tab)) throw Error(tr('请等待操作完成'))
    if (!draftTransferReady()) throw Error(tr('请先保存未提交的修改'))
    if (!destinations.has(key)) return
    item.drafts = capture(tab)
    if (!target && native?.open_workspace) {
      const coords: [number, number] | [] = point ? [point.screenX, point.screenY] : []
      const opened = await native.open_workspace(key, ...coords)
      if (!opened) { finish(key, false); return }
    }
    if (!destinations.has(key)) return
    const early = waiting.get(key)
    waiting.set(key, '')
    if (early) await prepare(key, early)
  } catch (e) { toastError(message, e); await settle(key, true) }
}

const accepting = new Map<string, string>()
let offerTimer = 0
function closeIfEmpty(reveal?: () => void) {
  if (!detached.value || disposed || !restored || closing || quitting || tabs.value.length ||
      opening.size || incoming.size || receiving.size || accepting.size || unresolved.size || unavailable.size) {
    reveal?.()
    return
  }
  if (window.pywebview) void quit().finally(() => { if (!closing) reveal?.() })
  else window.close()
}
function stopAccepting(key:string) {
  accepting.delete(key)
  if (key === received) window.clearTimeout(offerTimer)
}
function saveIncoming() {
  if (incoming.size) sessionStorage.setItem(pendingKey, JSON.stringify([...incoming.values()]))
  else sessionStorage.removeItem(pendingKey)
}
function accepted(pending: Pending, session: Session) {
  if (pending.project_id !== session.project_id || pending.generation !== session.generation)
    throw Error(tr('项目已变化，请打开原项目并核对范围'))
  const existing = tabs.value.find(t => t.project_id === session.project_id)
  if (existing && existing.sid !== session.sid) throw Error(tr('项目仍在使用，请先关闭对应标签'))
  if (!existing) tabs.value.push({...session, path:pending.path})
  focus(session.sid)
  // Keep the recovery proof until the replacement layout is recorded. Cleanup
  // can fail after commit and must be safe to retry with the same session.
  saveLayout(true)
  incoming.delete(pending.key)
  try { saveIncoming() }
  catch (error) { incoming.set(pending.key,pending); throw error }
  announce(true)
  activateWindow()
}
async function recover(pending: Pending) {
  if (disposed) return
  try {
    const result = await receipt(pending.key)
    if (result.status === 'committed') {
      const session = await bounded(api.post<Session>('/api/transfers/' + pending.key + '/recover',
        {proof:pending.proof}))
      accepted(pending, session)
      return
    }
    if (result.status === 'aborted') {
      restorePrevious(pending)
      incoming.delete(pending.key)
      saveIncoming()
      closeIfEmpty()
      return
    }
  } catch (e) {
    if (!retry.has(pending.key)) toastError(message, e)
  }
  if (!disposed && incoming.has(pending.key))
    retry.set(pending.key, window.setTimeout(() => recover(pending), 2000))
}

async function accept(data: MessageEvent['data']) {
  const {key, token, from, transfer_id} = data
  const base = '/api/transfers/' + transfer_id
  const proof = nonce() + nonce()
  receiving.add(key)
  let pending: Pending | undefined
  try {
    if (singleTab && (tabs.value.length || opening.size || incoming.size || receiving.size > 1))
      throw Error(tr('项目仍在使用，请先关闭对应标签'))
    window.rtFlush?.()
    await window.rtPersist?.()
    if (!draftTransferReady()) throw Error(tr('请先保存未提交的修改'))
    const snapshot = await bounded(api.post<Preview>(base + '/claim', {token, target:id, proof}))
    if (tabs.value.some(t => t.project_id === snapshot.project_id) || opening.size ||
        [...incoming.values()].some(p => p.project_id === snapshot.project_id))
      throw Error(tr('项目仍在使用，请先关闭对应标签'))
    pending = stage(snapshot, transfer_id, proof)
    incoming.set(transfer_id, pending)
    saveIncoming()
    if (received === key) {
      primary.value = data.primary || from
      group = data.group || from
      saveLayout(true)
    }
    const session = await bounded(api.post<Session>(base + '/commit', {proof}))
    accepted(pending, session)
    channel?.postMessage({kind:'done', key, from:id, to:from, group})
  } catch (e) {
    channel?.postMessage({kind:'failed', key, from:id, to:from, group:data.group})
    if (pending) await recover(pending)
    else toastError(message, e)
  } finally { receiving.delete(key); closeIfEmpty() }
}

function receive(event: MessageEvent) {
  const {kind, key, from, to} = event.data ?? {}
  if (kind === 'models') { refreshModels(); return }
  if (kind === 'cancel' && to === id && accepting.has(key)) {
    stopAccepting(key)
    closeIfEmpty()
    return
  }
  if (kind === 'ready') {
    const item = destinations.get(key)
    if (!item || (to && to !== id) || (item.expected && item.expected !== from)) return
    if (waiting.get(key) === '') void prepare(key, from)
    else waiting.set(key, from)
    return
  }
  if (kind === 'offer' && to === id && accepting.has(key) &&
      (!accepting.get(key) || accepting.get(key) === from)) {
    stopAccepting(key)
    void accept(event.data)
    return
  }
  if (event.data?.group !== group || from === id) return
  if (kind === 'locate') { announce(); return }
  if (kind === 'tabs') {
    strips.set(from,{...event.data.strip,nativeId:event.data.nativeId})
    peers.set(from, event.data.tabs)
    activity.set(from, event.data.focused || 0)
    if (typeof event.data.slot === 'number') {
      slots.set(event.data.slot, from)
      if (windowInfo.value?.primary === false && event.data.slot === windowInfo.value.homeSlot)
        setPrimary(from)
    } else if (!window.pywebview && from === group) setPrimary(from)
    if (event.data.join) announce()
  } else if (kind === 'focus' && to === id) {
    const tab = tabs.value.find(t => t.name === event.data.name)
    if (!tab || tab.busy || tab.project_id !== event.data.project_id ||
        (event.data.generation !== undefined && tab.generation !== event.data.generation)) return
    focus(tab.sid, beginNavigation(), event.data.path)
    activateWindow()
  } else if (kind === 'home' && to === id && !detached.value) {
    goHome(event.data.path)
    activateWindow()
  } else if (to === id && !quitting && !closing && ((kind === 'return' && !detached.value) ||
             (kind === 'merge' && peers.has(from)))) {
    accepting.set(key, from)
    channel?.postMessage({kind:'ready', key, from:id, to:from})
  } else if ((kind === 'done' || kind === 'failed') && to === id &&
             destinations.get(key)?.target === from) {
    void settle(key, kind === 'failed')
  } else if (kind === 'gone') {
    strips.delete(from)
    peers.delete(from)
    activity.delete(from)
    if (primary.value === from && windowInfo.value?.primary === undefined) {
      const next = event.data.next || successor()
      setPrimary(next)
      announce(true)
    }
  }
}
function setPrimary(next: string) {
  const other = next === id ? '' : next
  if (primary.value === other && detached.value === !!other) return
  if (!other && detached.value && restored && window.pywebview) {
    void promoteDesktopLayout().catch(e => toastError(message,e))
  }
  primary.value = other
  detached.value = !!other
  saveLayout()
}
function applyWindowInfo(info?: WindowInfo) {
  if (!info || disposed) return
  stateRevision++
  windowInfo.value = info
  if (info.primary) setPrimary(id)
  else if (info.primary === false && info.homeSlot != null) {
    detached.value = true
    primary.value = slots.get(info.homeSlot) || primary.value
  }
}
function windowChanged(e: Event) {
  applyWindowInfo((e as CustomEvent<WindowInfo>).detail)
  announce()
}
function homeRequested() {
  setPrimary(id)
  focus('')
}
function successor() {
  return [...activity, [id,focused] as const].sort(([a,x],[b,y]) => y-x || a.localeCompare(b))[0][0]
}
function onFocus() {
  focused = Date.now()
  announce()
  renew()
}
// When focus stays in the outer tab bar, send project shortcuts to its editor.
// The hidden home page must not respond to the same key.
function projectShortcut(e:KeyboardEvent) {
  if (!selected.value || preview.value || e.defaultPrevented || e.isComposing ||
      !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'j') return
  e.preventDefault()
  e.stopImmediatePropagation()
  if (!e.repeat) frames.get(selected.value)?.contentWindow?.dispatchEvent(new Event('rt:toggle-jobs'))
}
function keys(e: KeyboardEvent) {
  if (e.key === 'Escape') cancelDrag()
  if (e.isComposing || e.defaultPrevented || e.repeat) return
  if (typeof windowInfo.value?.fullscreen === 'boolean' &&
      (mac.value ? e.ctrlKey && e.metaKey && e.key.toLowerCase() === 'f' :
        e.key === 'F11' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey)) {
    e.preventDefault()
    nativeAction('toggle_fullscreen')
    return
  }
  if (!(e.ctrlKey || e.metaKey)) return
  if (preview.value && e.key.toLowerCase() === 'w') {
    e.preventDefault()
    cancelPreview()
    return
  }
  if (e.shiftKey && active.value && ['PageUp','PageDown'].includes(e.key)) {
    e.preventDefault()
    const dest = tabs.value[tabs.value.indexOf(active.value) + (e.key === 'PageUp' ? -1 : 1)]
    if (dest) { cancelDrag(); reorder(dest.sid, active.value.sid) }
    return
  }
  if (e.shiftKey && e.key.toLowerCase() === 'm' && active.value && !preview.value) {
    e.preventDefault()
    void move(active.value, e.altKey)
    return
  }
  if (e.key.toLowerCase() === 'k') {
    e.preventDefault()
    choose(true)
  } else if (e.key === 'Tab') {
    e.preventDefault()
    const list = [...(primary.value ? [] : ['']), ...tabs.value.map(t => t.sid)]
    if (!list.length) { goHome(); return }
    focus(list[(list.indexOf(selected.value) + (e.shiftKey ? -1 : 1) + list.length) % list.length])
  } else if (e.key === 'w' && active.value) {
    e.preventDefault()
    void close()
  }
}
async function refreshWindow() {
  const revision = stateRevision
  try {
    const info = await window.pywebview?.api.window_info?.()
    if (revision === stateRevision) { applyWindowInfo(info); if (restored) announce() }
  } catch (e) { toastError(message, e) }
}
function nativeAction(action: 'focus' | 'focus_home' | 'close' | 'minimize' | 'toggle_maximize' | 'toggle_fullscreen') {
  const bridge = window.pywebview?.api
  const revision = stateRevision
  void bridge?.window_action?.(action).then(() => {
    if (revision === stateRevision && (action === 'toggle_maximize' || action === 'toggle_fullscreen'))
      return refreshWindow()
  }).catch(e => toastError(message,e))
}
function dirtyWindow() {
  const home = window.rtFlush?.()
  return tabs.value.map(flush).some(Boolean) || home
}
function oldServiceUnavailable(error: unknown) {
  // iframe 的异常属于独立 realm。只接受 fetch 明确断网或旧实例的会话已消失。
  const e = error as {name?:string; message?:string; code?:string; status?:number} | null
  return (e?.name === 'TypeError' && ['Failed to fetch','NetworkError when attempting to fetch resource.',
    'Load failed'].includes(e.message || '')) || (e?.code === 'NETWORK' && e.status === 0) ||
    (e?.code === 'STALE_SESSION' && e.status === 409)
}
async function persistWindow(nativeMigration = false) {
  // 一个文档先断线不能掩盖其他文档稍后报告的冲突或存储错误。
  const results = await Promise.allSettled([window.rtPersist?.(), ...tabs.value.map(persist)])
  const failures = results.filter(r => r.status === 'rejected')
  for (const failure of failures) {
    if (!nativeMigration || !oldServiceUnavailable(failure.reason)) throw failure.reason
  }
  if (!detached.value && !failures.length) {
    try { await persistDesktopLayout() }
    catch (error) { if (!nativeMigration || !oldServiceUnavailable(error)) throw error }
  }
}
async function quit(event?: Event) {
  const detail = (event as CustomEvent | undefined)?.detail
  const browser = detail?.reason === 'browser-restart'
  const reconnect = browser || detail?.reason === 'reconnect'
  const native = window.pywebview?.api
  if (browser && native) return
  const reply = !browser && reconnect && detail.token && native?.reconnect_reply
    ? (status: 'busy' | 'cancel' | 'retry' | 'confirm') => native.reconnect_reply!(detail.token, status)
    : undefined
  function cleanUninitializedWindow() {
    // pending 期间原生桥不会发放草稿身份。只容许没有任何未核验输入的空窗恢复。
    if (!reply || draftProfile() || tabs.value.length || unavailable.size) return false
    try {
      if (window.rtFlush?.() !== false) return false
      return Object.keys(sessionStorage).every(key => {
        if (!key.startsWith('rt.draft.')) return true
        const item = JSON.parse(sessionStorage.getItem(key) || 'null')
        return item?.dirty === false && !item.pending
      })
    } catch { return false }
  }
  const blocked = () => disposed || !restored || opening.size || windowWriting() || composing.has(document) ||
    destinations.size || receiving.size || incoming.size ||
    (reconnect && (accepting.size || unresolved.size || !window.rtFlush || !window.rtPersist ||
      (!draftTransferReady() && !cleanUninitializedWindow()))) ||
    tabs.value.some(t => {
      const frame = frames.get(t.sid)
      return t.busy || (frame?.contentDocument && composing.has(frame.contentDocument)) ||
        (reconnect && (!frame?.contentWindow?.rtFlush || !frame.contentWindow.rtPersist))
    })
  function offerRetry() {
    const prompt = message.warning(() => h('button', { type:'button', onClick: async () => {
      try {
        if (browser) detail.retry?.()
        else await reply?.('retry')
        prompt.destroy()
      } catch (e) { toastError(message, e) }
    } }, tr('重新连接')), { duration:0 })
  }
  async function busy() {
    if (reply) await reply('busy').catch(e => toastError(message,e))
    else if (browser) offerRetry()
    else message.warning(tr('请等待操作完成'))
  }
  if (closing || quitting || blocked()) return busy()
  quitting = true
  const docs = [document, ...tabs.value.map(t => frames.get(t.sid)?.contentDocument)]
  let changed = false
  const input = () => { changed = true }
  for (const doc of docs) doc?.addEventListener('input',input,true)
  try {
    const action = reconnect ? tr('重新连接') : tr('关闭窗口')
    if (dirtyWindow() && !window.confirm(tr('请先保存未提交的修改') + ' · ' + action + '？')) {
      if (browser || (reply && await reply('cancel'))) offerRetry()
      return
    }
    saveLayout(true)
    await bounded(persistWindow(!!reply), reconnect ? 3000 : 10000)
    if (browser && !(await detail.verify?.())) return busy()
    if (changed || blocked() || (browser && window.pywebview)) return busy()
    // 原生只会复制已同步写入的 sessionStorage。最后一次完整刷新失败也必须留在当前页。
    if (reconnect) dirtyWindow()
    closing = true
    if (browser) location.reload()
    else if (reply) closing = await reply('confirm')
    else if (reconnect) await native?.close_window?.()
    else await native?.close_window?.('close')
  } catch (e) {
    closing = false
    toastError(message, e)
    if (reconnect) await busy()
  }
  finally {
    for (const doc of docs) doc?.removeEventListener('input',input,true)
    quitting = false
  }
}
function beforeLeave(event: BeforeUnloadEvent) {
  if (closing) return
  let dirty = true
  try {
    dirty = !!dirtyWindow() || windowWriting() || destinations.size > 0 || receiving.size > 0 || incoming.size > 0
    saveLayout()
    void persistWindow().catch(e => toastError(message, e))
  } catch { /* preserve unsaved input */ }
  if (dirty) {
    event.preventDefault()
    event.returnValue = true
  }
}
function leave(e: PageTransitionEvent) {
  cancelDrag()
  if (e.persisted) return
  for (const t of tabs.value) {
    try { flush(t) } catch { continue }
    if (!t.busy) void fetch('/api/sessions/' + t.sid, { method: 'DELETE', keepalive: true }).catch(() => {})
  }
  saveLayout()
  channel?.postMessage({kind:'gone', from:id, group,
    next: !primary.value && activity.size ? [...activity].sort((a,b) => b[1]-a[1])[0][0] : undefined})
}

type Saved = Pick<Tab, 'name'|'project_id'|'generation'|'path'|'outgoing'> & {selected:boolean}
const unresolved = new Map<string,Saved>()
const unavailable = new Map<string,Saved>()
async function restoreTab(t: Saved) {
  if (!t?.name || !t.project_id || tabs.value.some(x => x.project_id === t.project_id)) return
  if (t.outgoing) {
    let status
    try { status = (await receipt(t.outgoing)).status }
    catch (error) { if (!unresolved.has(t.outgoing)) toastError(message,error) }
    if (status !== 'committed' && status !== 'aborted') {
      unresolved.set(t.outgoing, t)
      if (!disposed) retry.set(t.outgoing, window.setTimeout(() => restoreTab(t), 2000))
      return
    }
    unresolved.delete(t.outgoing)
    if (status === 'committed') { saveLayout(); closeIfEmpty(); return }
  }
  if (singleTab && (tabs.value.length || incoming.size || opening.size)) {
    unavailable.set(t.project_id, {...t, outgoing:undefined})
    saveLayout()
    return
  }
  try {
    await acquire(t.name, {expected:t.project_id, path:projectPath(t.path), generation:t.generation,
      activate:t.selected, intent:restoreIntent, source:'restore'})
  }
  catch (e) {
    unavailable.set(t.project_id, {name:t.name, project_id:t.project_id, generation:t.generation,
      path:projectPath(t.path), selected:t.selected})
    toastError(message, e)
  }
  saveLayout()
}
async function restore() {
  try {
    if (received) {
      // Popups inherit a copy of sessionStorage. Never restore the opener's work.
      for (const key of Object.keys(sessionStorage)) {
        if ([layoutKey,pendingKey,groupKey].includes(key) ||
            (key.startsWith('rt.draft.') && !key.startsWith('rt.draft.@home.'))) sessionStorage.removeItem(key)
      }
      history.replaceState(history.state, '', location.pathname)
      accepting.set(received, '')
      offerTimer = window.setTimeout(() => {
        stopAccepting(received)
        closeIfEmpty()
      }, 30000)
      channel?.postMessage({ kind:'ready', key:received, from:id })
      return
    }
    const identity = JSON.parse(sessionStorage.getItem(groupKey) || 'null')
    if (identity?.group) {
      if (/^[a-f0-9]{32}$/.test(identity.id)) id = identity.id
      group = identity.group
      primary.value = windowInfo.value?.primary ? '' : identity.primary || ''
      detached.value = windowInfo.value?.primary === false || !!primary.value
      announce(true)
    }
    const saved = sessionStorage.getItem(layoutKey)
    const layout = saved !== null ? JSON.parse(saved) : !detached.value ? await readDesktopLayout() : []
    if (!Array.isArray(layout)) throw Error(tr('请先保存未提交的修改'))
    const pending = JSON.parse(sessionStorage.getItem(pendingKey) || '[]')
    if (Array.isArray(pending)) for (const p of pending) incoming.set(p.key,p)
    if (singleTab) layout.sort((a,b) => Number(!!b?.selected) - Number(!!a?.selected))
    for (const t of layout) {
      if (![...incoming.values()].some(p => p.project_id === t?.project_id)) await restoreTab(t)
    }
    for (const p of incoming.values()) void recover(p)
  } catch (e) {
    layoutReadable = false
    toastError(message,e)
  }
  finally {
    restored = true
    if (!received) {
      saveLayout()
      if (layoutReadable && detached.value) {
        if (!selected.value && tabs.value.length && !preview.value) focus(tabs.value[0].sid)
        closeIfEmpty()
      }
    }
    window.dispatchEvent(new Event('rt:workspace-ready'))
  }
}
const renewing = new Set<string>()
async function renewTab(t: Tab) {
  if (t.busy || renewing.has(t.sid)) return
  const sid = t.sid
  renewing.add(sid)
  try {
    await api.post('/api/sessions/' + sid + '/renew')
  } catch (error) {
    if (t.busy || !tabs.value.includes(t) || (error as {code?:string}).code !== 'STALE_SESSION') return
    const frame = frames.get(sid)
    if (editorWriting(t) || (frame?.contentDocument && composing.has(frame.contentDocument))) return
    // Suspended browser windows can outlive a lease. Never replay the failed request.
    t.busy = true
    try {
      flush(t)
      const path = pathFor(t)
      const session = await api.post<Session>('/api/sessions',
        { name:t.name, project_id:t.project_id, generation:t.generation })
      if (editorWriting(t) || (frame?.contentDocument && composing.has(frame.contentDocument)) ||
          !tabs.value.includes(t) || disposed) {
        await api.del('/api/sessions/' + session.sid)
        return
      }
      // A last input can still arrive while opening the replacement lease.
      try { flush(t) }
      catch (e) {
        await api.del('/api/sessions/' + session.sid)
        throw e
      }
      if (pointer?.sid === sid) cancelDrag()
      Object.assign(t,session,{path,ready:false})
      if (selected.value === sid) focus(t.sid, currentNavigation())
      saveLayout()
    } catch (e) { toastError(message, e) }
    finally { t.busy = false }
  } finally { renewing.delete(sid) }
}
function renew() {
  for (const t of tabs.value) void renewTab(t)
}
// If the editor fails to boot, reveal its own localized recovery screen.
watch(() => active.value?.ready ? undefined : active.value?.sid, (sid, _, cleanup) => {
  if (!sid) return
  const timer = window.setTimeout(() => {
    if (active.value?.sid === sid) active.value.ready = true
  }, 16000)
  cleanup(() => window.clearTimeout(timer))
})
watch(loadingName, title => {
  document.title = [title, tr("Ren'Py 翻译工具")].filter(Boolean).join(' · ')
})
onMounted(() => {
  document.addEventListener('compositionstart', beginHomeComposition, true)
  document.addEventListener('compositionend', endHomeComposition, true)
  window.addEventListener('rt:editor-ready', editorReady)
  window.addEventListener('beforeunload', beforeLeave)
  window.addEventListener('pagehide', leave)
  window.addEventListener('focus', onFocus)
  window.addEventListener('blur', cancelDrag)
  window.addEventListener('rt:job-summary', jobSummary)
  window.addEventListener('rt:stream-state', streamState)
  window.addEventListener('rt:activity', relayActivity)
  window.addEventListener('rt:job-counts', syncProgress)
  window.addEventListener('storage', onDraft)
  window.addEventListener('rt:model-changed', broadcastModels)
  window.addEventListener('keydown', projectShortcut, true)
  window.addEventListener('keydown', keys)
  window.addEventListener('rt-window-closing', quit)
  window.addEventListener('rt-window-state', windowChanged)
  window.addEventListener('rt-home-requested', homeRequested)
  channel?.addEventListener('message', receive)
  heartbeat = window.setInterval(renew, 45000)
  if (window.pywebview?.api.window_info) {
    void refreshWindow().finally(restore)
  } else {
    void restore()
    void nativeReady().then(async ready => {
      if (ready) await refreshWindow()
    })
  }
})
onUnmounted(() => {
  document.removeEventListener('compositionstart', beginHomeComposition, true)
  document.removeEventListener('compositionend', endHomeComposition, true)
  disposed = true
  cancelDrag()
  beginNavigation()
  window.removeEventListener('rt:editor-ready', editorReady)
  retry.forEach(timer => window.clearTimeout(timer))
  window.clearInterval(heartbeat)
  window.clearTimeout(offerTimer)
  window.removeEventListener('beforeunload', beforeLeave)
  window.removeEventListener('pagehide', leave)
  window.removeEventListener('focus', onFocus)
  window.removeEventListener('blur', cancelDrag)
  window.removeEventListener('rt:job-summary', jobSummary)
  window.removeEventListener('rt:stream-state', streamState)
  window.removeEventListener('rt:activity', relayActivity)
  window.removeEventListener('rt:job-counts', syncProgress)
  window.removeEventListener('storage', onDraft)
  window.removeEventListener('rt:model-changed', broadcastModels)
  window.removeEventListener('keydown', projectShortcut, true)
  window.removeEventListener('keydown', keys)
  window.removeEventListener('rt-window-closing', quit)
  window.removeEventListener('rt-window-state', windowChanged)
  window.removeEventListener('rt-home-requested', homeRequested)
  for (const { timer } of destinations.values()) window.clearTimeout(timer)
  channel?.close()
  delete window.rtWorkspace
})
</script>

<template>
  <div class="workspace" :class="{'uncaptured-drag':lifted && !lifted.captured}" @pointerdown.capture="measureInset">
    <header ref="bar" class="bar">
      <div class="tabs" role="tablist" :aria-label="tr('切换项目')">
        <button class="home" role="tab" :aria-selected="!selected && !detached && !preview" @click="goHome()">
          <n-icon><home-outline /></n-icon>{{ detached ? tr('回到主页') : tr('主页') }}
        </button>
        <template v-for="t in tabs" :key="t.sid">
          <div v-if="lifted?.sid===t.sid" class="tab-placeholder" aria-hidden="true" :style="lifted.size"></div>
          <div v-show="!leaving.has(t.sid)" class="slot" :data-tab="t.sid"
               :class="{current:!preview && selected === t.sid, dragging:dragId===t.sid, lifted:lifted?.sid===t.sid}"
               :style="lifted?.sid===t.sid ? lifted.style : undefined"
               @dragstart="dragStart($event,t)" @dragend="dragEnd"
               @dragover.prevent @drop.prevent="reorder(t.sid)">
            <button role="tab" :title="t.name"
                    :aria-keyshortcuts="allowDetach && channel ? (detached && primary ?
                      'Control+Shift+M Meta+Shift+M Control+Shift+Alt+M Meta+Shift+Alt+M' : 'Control+Shift+M Meta+Shift+M') : undefined"
                    :aria-selected="!preview && selected===t.sid" @click="clickTab($event,t.sid)"
                    @pointerdown="beginDrag($event,t)" @lostpointercapture="cancelPointer">
              <n-icon><folder-outline /></n-icon><span>{{ t.name }}</span>
              <small v-if="t.progress">{{ t.progress }}</small>
              <small v-if="t.dirty" :title="tr('未保存')">●</small>
            </button>
            <button :aria-label="tr('关闭标签')" :title="tr('关闭标签')" :disabled="t.busy"
                    @click="close(t)"><n-icon><close-outline /></n-icon></button>
          </div>
        </template>
        <div v-if="preview" class="slot current">
          <button role="tab" aria-selected="true" aria-busy="true" :title="preview.name">
            <n-icon><folder-outline /></n-icon><span>{{ preview.name }}</span>
          </button>
          <button :aria-label="tr('关闭标签')" :title="tr('关闭标签')" @click="cancelPreview">
            <n-icon><close-outline /></n-icon>
          </button>
        </div>
      </div>
      <n-popover trigger="click" :show="choosing" placement="bottom-start" @update:show="choose">
        <template #trigger>
          <button :title="tr('切换项目') + ' (Ctrl+K)'" :aria-label="tr('切换项目')"><n-icon><add-outline /></n-icon></button>
        </template>
        <div class="picker">
          <n-input autofocus clearable v-model:value="filter" size="small" :placeholder="tr('搜索')"
                   :aria-label="tr('切换项目')" @keydown.enter="chooseName(matches[0])" />
          <div class="options">
            <button v-for="name in matches" :key="name" @click="chooseName(name)">
              <n-icon><folder-outline /></n-icon><span>{{ name }}</span>
            </button>
          </div>
          <button @click="goHome('/projects?dialog=create')"><n-icon><add-outline /></n-icon>{{ tr('新建项目') }}</button>
          <button @click="goHome('/projects')"><n-icon><home-outline /></n-icon>{{ tr('前往项目库') }}</button>
        </div>
      </n-popover>
      <div class="pywebview-drag-region" @dblclick="nativeAction('toggle_maximize')"></div>
      <n-dropdown trigger="click" placement="bottom-end" :options="themeOptions" :value="theme.mode" @select="switchTheme">
        <button class="theme-switch" :title="tr('主题：') + currentTheme.label" :aria-label="tr('主题：') + currentTheme.label">
          <n-icon><component :is="currentTheme.glyph" /></n-icon>
        </button>
      </n-dropdown>
      <button v-if="typeof windowInfo?.fullscreen === 'boolean'" :aria-label="fullscreenLabel"
              :title="fullscreenLabel + (mac ? ' (⌃⌘F)' : ' (F11)')" :aria-keyshortcuts="mac ? 'Control+Meta+F' : 'F11'"
              @click="nativeAction('toggle_fullscreen')">
        <n-icon><contract-outline v-if="windowInfo.fullscreen" /><expand-outline v-else /></n-icon>
      </button>
      <template v-if="windowInfo?.frameless">
        <button :aria-label="tr('最小化')" @click="nativeAction('minimize')"><n-icon><remove-outline /></n-icon></button>
        <button v-if="!windowInfo.fullscreen" :aria-label="tr(windowInfo.maximized?'还原窗口':'最大化')"
                @click="nativeAction('toggle_maximize')">
          <n-icon><copy-outline v-if="windowInfo.maximized"/><square-outline v-else/></n-icon>
        </button>
        <button class="quit" :aria-label="tr('关闭窗口')" @click="nativeAction('close')"><n-icon><close-outline /></n-icon></button>
      </template>
    </header>
    <div v-show="!selected && !detached" :inert="!!preview" class="home-page"><slot /></div>
    <div v-if="loading" class="project-loading" role="status" aria-live="polite">
      <span class="spinner" aria-hidden="true"></span>
      <strong v-if="loadingName">{{ loadingName }}</strong>
      {{ tr('加载中…') }}
    </div>
    <iframe v-for="t of editors" v-show="t.sid===selected" :key="t.sid" :title="t.name"
            :ref="el => { if (el) frames.set(t.sid, el as HTMLIFrameElement); else frames.delete(t.sid) }"
            :data-sid="t.sid" :data-project="t.project_id" :data-generation="t.generation" :inert="t.busy || !!preview || undefined"
            @load="frameLoaded" :src="'/p/'+encodeURIComponent(t.project_id)+t.path" />
  </div>
</template>

<style scoped>
.workspace { --workspace-bar: var(--rt-tabbar-h); height: 100vh; display: grid; grid-template-rows: var(--workspace-bar) minmax(0,1fr); }
.home-page, iframe { grid-area: 2/1; min-width: 0; min-height: 0; width: 100%; height: 100%; border: 0; }
.bar, .tabs, .slot, button { display: flex; align-items: center; }
.bar { min-width: 0; background: var(--rt-surface1); border-bottom: 1px solid var(--rt-border); padding-inline-start: 6px; }
.tabs { min-width: 0; gap: 5px; height: 100%; overflow-x: auto; scrollbar-width: thin; }
.slot,.home { height: 30px; border-radius: var(--rt-radius-sm); flex-shrink: 0; }
.slot {
  background: var(--rt-surface3); border: 1px solid var(--rt-borderStrong);
  padding-inline-end: 3px; color: var(--rt-text2);
}
.slot:not(.current):hover { background: var(--rt-surfaceActive); color: var(--rt-text1); }
.slot.current { border-color: var(--rt-primary); }
.slot [role=tab]:hover { background: transparent; }
.slot [role=tab] { touch-action: none; user-select: none; }
.slot.dragging [role=tab] { cursor: grabbing; background: var(--rt-surface2); }
.tab-placeholder {
  flex: none; border-radius: var(--rt-radius-sm); border: 1px dashed var(--rt-borderStrong);
  background: var(--rt-surface2); pointer-events: none;
}
.slot.lifted {
  left: 0; top: 0; z-index: 10000; box-shadow: var(--rt-shadowMd);
  background: var(--rt-surface2); will-change: transform;
}
.uncaptured-drag > iframe { pointer-events: none; }
.current,.home[aria-selected=true] { background: var(--rt-primaryBg); color: var(--rt-primary); }
button { border: none; background: transparent; color: inherit; font: inherit; cursor: pointer; gap: 7px; height: 100%; padding-inline: 10px; white-space: nowrap; }
button:hover { background: var(--rt-hover, var(--rt-surface2)); border-radius: var(--rt-radius-sm); }
button:focus-visible { outline: 2px solid var(--rt-primary); outline-offset: -2px; }
button span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 175px; }
.slot button:not([role]) { padding: 5px; }
.picker { width: min(280px, 80vw); }
.project-loading {
  grid-area: 2/1; z-index: 1; min-width: 0; background: var(--rt-surface0);
  display: grid; justify-items: center; align-content: center; gap: 12px;
}
.project-loading strong { max-width: 80%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.spinner {
  width: 28px; height: 28px; border-radius: 50%; border: 3px solid var(--rt-border);
  border-top-color: var(--rt-primary); animation: spin .8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .spinner { animation: none; } }
.picker button { width: 100%; height: 32px; }
.picker button span { max-width: 220px; }
.options { max-height: 42vh; overflow: auto; padding-block: 4px; border-bottom: 1px solid var(--rt-border); }
.bar > button { flex-shrink: 0; padding-inline: 14px; }
.pywebview-drag-region { flex: 1; min-width: 40px; height: 100%; }
.quit:hover { background: var(--rt-error); color: var(--rt-primaryFg); }
</style>
