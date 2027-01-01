import { afterEach, beforeEach, expect, it, onTestFinished, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { nextTick } from 'vue'
import { api } from '../src/api/client'
import { useThemeStore } from '../src/theme/theme'
import WorkspaceShell from '../src/WorkspaceShell.vue'
import * as draftState from '../src/lib/workspaceDraft'
import { scopedUrl } from '../src/workspace'
import { beginNavigation, followEntry } from '../src/lib/workspaceNavigation'
import type { ProjectItem } from '../src/stores/projects'
import { useProjectsStore } from '../src/stores/projects'
import { useUploadsStore } from '../src/stores/uploads'
import { readDesktopLayout, saveDesktopLayout, persistDesktopLayout, promoteDesktopLayout } from '../src/lib/workspaceLayout'

vi.mock('../src/lib/workspaceLayout', () => ({
  readDesktopLayout: vi.fn(async () => []), saveDesktopLayout: vi.fn(), persistDesktopLayout: vi.fn(),
  promoteDesktopLayout: vi.fn(async () => {}),
}))

const { push, warning, toast } = vi.hoisted(() => ({ push:vi.fn(), warning:vi.fn(), toast:vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('naive-ui', () => ({ useMessage: () => ({ warning }), NIcon: { template:'<i/>' },
  darkTheme:{},lightTheme:{},
  NDropdown:{template:'<div><slot/><button v-for="opt in options" :key="opt.key" @click="$emit(\'select\',opt.key)">{{opt.label}}</button></div>', props:['options'],emits:['select']},
  NPopover:{template:'<div><slot name="trigger"/><slot v-if="show"/></div>',props:['show']},
  NInput:{template:'<input/>'} }))
vi.mock('../src/api/native', () => ({ nativeReady: async () => true }))
vi.mock('../src/api/client', () => ({ api:{get:vi.fn(), post:vi.fn(), del:vi.fn()}, toastError:toast }))

class Channel extends EventTarget {
  postMessage = vi.fn()
  close = vi.fn()
  constructor() { super(); channel = this }
  send(data: object) { this.dispatchEvent(new MessageEvent('message',{data})) }
}
let channel: Channel
const session = (name: string) => ({name, sid:name+'-tab', project_id:name+'-id', generation:1})
const shell = () => mount(WorkspaceShell, { attachTo:document.body, global:{plugins:[createPinia()]} })
enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.spyOn(window, 'close').mockImplementation(() => {})
  vi.spyOn(window, 'focus').mockImplementation(() => {})
  vi.stubGlobal('BroadcastChannel', Channel)
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { cb(0); return 0 })
  if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = vi.fn()
  vi.mocked(api.get).mockResolvedValue([])
  vi.mocked(api.post).mockImplementation(async (url, body) => {
    if (url.endsWith('/transfer')) return {token:'ticket', transfer_id:'tx'}
    if (url === '/api/sessions') return session((body as {name:string}).name)
    return {}
  })
})
afterEach(() => {
  delete window.rtFlush
  delete window.rtPersist
  delete window.rtHasPendingWrites
  vi.useRealTimers()
  delete window.pywebview
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
  sessionStorage.clear()
  history.replaceState(null,'','/')
})
it('keeps only close actions on tabs and switches theme from the shared bar', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  await nextTick()
  expect(page.findAll('.slot')).toHaveLength(2)
  for (const tab of page.findAll('.slot')) {
    expect(tab.findAll('button:not([role=tab])').map(button => button.attributes('title'))).toEqual(['关闭标签'])
  }
  for (const [mode,label] of [['dark','深色'], ['light','浅色'], ['system','跟随系统']]) {
    await page.findAll('.bar button').find(b => b.text() === label)!.trigger('click')
    expect(useThemeStore().mode).toBe(mode)
    expect(page.get('.bar .theme-switch').attributes('aria-label')).toContain(label)
  }
})

it('deduplicates concurrent opens, changes focus without deleting a session and orders the layout', async () => {
  const page = shell()
  const host = window.rtWorkspace!
  expect(scopedUrl('/api/session')).toBe('/api/bootstrap')
  expect(scopedUrl('/api/projects/a')).toBe('/api/projects/a')
  expect(scopedUrl('/api/prompts/a')).toBe('/api/prompts/a')
  await Promise.all([host.open('a'),host.open('a')])
  await host.open('b')
  await host.open('a')
  await nextTick()
  expect(api.post).toHaveBeenCalledTimes(2)
  expect(page.findAll('iframe').map(f => f.attributes('data-sid'))).toEqual(['a-tab','b-tab'])
  const slots = page.findAll('.slot')
  await slots[0].trigger('dragstart')
  await slots[1].trigger('drop')
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)[0].name).toBe('b')
  await page.get('.home').trigger('click')
  expect(api.del).not.toHaveBeenCalled()
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',ctrlKey:true}))
  await nextTick()
  expect(page.get('.current').text()).toContain('b')
  window.dispatchEvent(new CustomEvent('rt:job-summary',{detail:{job_id:'j',project_id:'a-id',generation:1,overall:.4}}))
  await nextTick()
  expect(page.get('[title=a][role=tab]').text()).toContain('40%')
  expect(page.get('.current').text()).not.toContain('40%')
  await page.get('.current [title="关闭标签"]').trigger('click')
  await flushPromises()
  expect(api.del).toHaveBeenCalledWith('/api/sessions/b-tab')
  expect(page.findAll('iframe')).toHaveLength(1)
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true}))
  await nextTick()
  await page.get('.options button').trigger('click')
  expect(page.get('.current').text()).toContain('a')
  host.home('/usage')
  expect(push).toHaveBeenCalledWith('/usage')
})
it('keeps a dirty tab if the popup is blocked or if the user cancels closing', async () => {
  const page = shell()
  const host = window.rtWorkspace!
  await host.open('a')
  await nextTick()
  const target = page.get('iframe').element as HTMLIFrameElement
  target.contentWindow!.rtFlush = () => true
  vi.spyOn(window,'open').mockReturnValue(null)
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(warning).toHaveBeenCalledOnce()
  window.pywebview = {api:{open_workspace:vi.fn().mockResolvedValue(false)}} as any
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  expect(page.get('iframe').element).toBe(target)
  expect(page.get('.current [title="关闭标签"]').attributes('disabled')).toBeUndefined()
  vi.spyOn(window,'confirm').mockReturnValue(false)
  await host.close()
  expect(api.del).not.toHaveBeenCalled()
  const leave = new Event('beforeunload', { cancelable:true })
  window.dispatchEvent(leave)
  expect(leave.defaultPrevented).toBe(true)
  expect(page.get('iframe').element).toBe(target)
})
it('restores only the requested project and waits for the destination to acknowledge the handoff', async () => {
  sessionStorage.setItem('rt.workspace.layout',JSON.stringify([{...session('a'),path:'/strings',selected:true}]))
  sessionStorage.setItem('rt.draft.a-id.texts','one')
  sessionStorage.setItem('rt.draft.b-id.texts','two')
  const page = shell()
  await flushPromises()
  const frame = page.get('iframe').element as HTMLIFrameElement
  expect(frame.src).toMatch(/a-id\/strings$/)
  await window.rtWorkspace!.open('a','/strings?page=4','a-id')
  frame.contentWindow!.rtFlush = () => false
  const open = vi.spyOn(window,'open').mockReturnValue(window)
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  const key = String(open.mock.calls[0][0]).split('=')[1]
  const from = 'a'.repeat(32)
  channel.send({kind:'ready',key,from})
  await flushPromises()
  const body = vi.mocked(api.post).mock.calls.at(-1)![1] as {view:string}
  expect(JSON.parse(body.view).path).toBe('/strings?page=4')
  expect(JSON.parse(body.view).drafts).toEqual({'rt.draft.a-id.texts':'one'})
  expect(channel.postMessage).toHaveBeenCalledWith(expect.objectContaining({kind:'offer',token:'ticket'}))
  const offer = channel.postMessage.mock.calls.find(([v]) => v.kind === 'offer')![0]
  const done = {kind:'done',key,from,to:offer.from,group:offer.group}
  vi.mocked(api.get).mockResolvedValueOnce({status:'claimed'})
  channel.send(done)
  await flushPromises()
  expect(page.find('iframe').exists()).toBe(true)
  vi.mocked(api.get).mockResolvedValueOnce({status:'committed'})
  channel.send(done)
  await flushPromises()
  expect(api.get).toHaveBeenCalledWith('/api/transfers/tx',expect.anything())
  expect(page.find('iframe').exists()).toBe(false)
  expect(sessionStorage.getItem('rt.draft.b-id.texts')).toBe('two')
  expect(sessionStorage.getItem('rt.draft.a-id.texts')).toBeNull()
})

it('previews a transfer once, restores only the correct project and locates tabs in its sibling', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const view = JSON.stringify({path:'/dialogue',drafts:{'rt.draft.a-id.one':'a','rt.draft.b-id.two':'b'}})
  vi.mocked(api.post).mockResolvedValueOnce({view,project_id:'a-id',generation:1}).mockResolvedValueOnce(session('a'))
  sessionStorage.setItem('rt.workspace.layout','copied from opener')
  const page = shell()
  expect(location.hash).toBe('')
  const to = channel.postMessage.mock.calls[0][0].from
  expect(channel.postMessage).toHaveBeenCalledWith({kind:'ready',key:'receive',from:to})
  const claim = { kind:'offer', key:'receive', token:'private', from:'main', group:'test', to, transfer_id:'tx' }
  channel.send(claim)
  channel.send(claim)
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(2)
  const {proof} = vi.mocked(api.post).mock.calls[0][1] as {proof:string}
  expect(api.post).toHaveBeenNthCalledWith(1,'/api/transfers/tx/claim',{token:'private',target:to,proof})
  expect(api.post).toHaveBeenNthCalledWith(2,'/api/transfers/tx/commit',{proof})
  expect(sessionStorage.getItem('rt.draft.a-id.one')).toBe('a')
  expect(sessionStorage.getItem('rt.draft.b-id.two')).toBeNull()
  expect(page.get('iframe').attributes('src')).toBe('/p/a-id/dialogue')
  expect(page.get('.current [role=tab]').attributes('aria-keyshortcuts')).toContain('Control+Shift+Alt+M')
  expect(page.find('[title="移回主窗口"]').exists()).toBe(false)
  channel.send({kind:'tabs',from:'main',group:'test',tabs:[session('b')]})
  await window.rtWorkspace!.open('b','/overview','b-id')
  expect(channel.postMessage).toHaveBeenCalledWith(expect.objectContaining({kind:'focus',name:'b',to:'main'}))
  await page.get('.home').trigger('click')
  expect(channel.postMessage).toHaveBeenCalledWith(expect.objectContaining({kind:'home',to:'main'}))
  channel.send({kind:'gone',from:'main',group:'test'})
  await nextTick()
  expect(page.get('.current [role=tab]').attributes('aria-keyshortcuts')).not.toContain('Control+Shift+Alt+M')
  await window.rtWorkspace!.open('b')
  expect(page.findAll('iframe')).toHaveLength(2)
})

it('reopens an expired lease for the original generation without repeating a write', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const old = page.get('iframe').element as HTMLIFrameElement
  const flush = vi.fn(() => true)
  old.contentWindow!.rtFlush = flush
  old.contentWindow!.rtRoute = () => '/strings?search=held'
  vi.mocked(api.post).mockRejectedValueOnce({code:'STALE_SESSION'})
    .mockResolvedValueOnce({...session('a'),sid:'replacement'})
  window.dispatchEvent(new Event('focus'))
  await flushPromises()
  expect(flush).toHaveBeenCalledTimes(2)
  expect(api.post).toHaveBeenLastCalledWith('/api/sessions',{name:'a',project_id:'a-id',generation:1})
  expect(page.get('iframe').attributes('data-sid')).toBe('replacement')
  expect(page.get('iframe').attributes('src')).toContain('strings?search=held')
  expect(api.post).toHaveBeenCalledTimes(3)
})

function requestRestart(token = 'restart') {
  window.dispatchEvent(new CustomEvent('rt-window-closing',{detail:{reason:'reconnect',token}}))
}

it('reconnects a clean empty window without a profile but blocks unverified drafts', async () => {
  vi.spyOn(draftState,'draftTransferReady').mockReturnValue(false)
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply,draft_profile:async () => null}} as any
  let dirty = true
  window.rtFlush = () => dirty
  window.rtPersist = vi.fn().mockResolvedValue(undefined)
  shell()
  await flushPromises()
  requestRestart('dirty')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('dirty','busy')
  dirty = false
  sessionStorage.setItem('rt.draft.project.en.texts.ui',JSON.stringify({pending:true,dirty:false}))
  requestRestart('pending')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('pending','busy')
  sessionStorage.removeItem('rt.draft.project.en.texts.ui')
  requestRestart('clean')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('clean','confirm')
  expect(window.rtPersist).toHaveBeenCalledOnce()
})

it('failed native authorization reopens the editor guard for new input', async () => {
  const reply = vi.fn().mockResolvedValueOnce(false).mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply}} as any
  let dirty = false
  window.rtFlush = () => dirty
  window.rtPersist = vi.fn().mockResolvedValue(undefined)
  shell()
  await flushPromises()
  requestRestart('old')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('old','confirm')
  dirty = true
  vi.spyOn(window,'confirm').mockReturnValue(false)
  requestRestart('fresh')
  await flushPromises()
  expect(window.confirm).toHaveBeenCalledOnce()
  expect(reply).toHaveBeenLastCalledWith('fresh','cancel')
})

it('defers reconnect during IME input and while a tab transfer awaits receipt', async () => {
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply,open_workspace:vi.fn().mockResolvedValue(true)}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await flushPromises()
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = window.rtFlush = () => false
  frame.contentWindow!.rtPersist = window.rtPersist = vi.fn().mockResolvedValue(undefined)
  frame.dispatchEvent(new Event('load'))
  for (const doc of [frame.contentDocument!, document]) {
    doc.dispatchEvent(new CompositionEvent('compositionstart'))
    requestRestart('ime')
    await flushPromises()
    expect(reply).toHaveBeenLastCalledWith('ime','busy')
    doc.dispatchEvent(new CompositionEvent('compositionend'))
  }
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  expect(window.pywebview?.api.open_workspace).toHaveBeenCalledOnce()
  requestRestart('moving')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('moving','busy')
  expect(reply).not.toHaveBeenCalledWith(expect.anything(),'confirm')
})

it.each([
  [Error('draft pending'),'busy'],
  [new DOMException('full','QuotaExceededError'),'busy'],
  [TypeError('unrelated'),'busy'],
  [TypeError('Failed to fetch'),'confirm'],
] as const)('only accepts a complete offline snapshot on reconnect for %s',async (error,status) => {
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await flushPromises()
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  window.rtFlush = editor.rtFlush = vi.fn(() => false)
  window.rtPersist = vi.fn().mockResolvedValue(undefined)
  editor.rtPersist = vi.fn().mockRejectedValue(error)
  requestRestart()
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('restart',status)
  if (status === 'confirm') expect(window.rtFlush.mock.calls.length).toBeGreaterThanOrEqual(4)
})

it('an offline home cannot hide a conflicting editor or incomplete local snapshot', async () => {
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await flushPromises()
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  window.rtFlush = editor.rtFlush = () => false
  window.rtPersist = vi.fn().mockRejectedValue(TypeError('Failed to fetch'))
  editor.rtPersist = async () => { await Promise.resolve(); throw Error('draft pending') }
  requestRestart('mixed')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('mixed','busy')
  editor.rtPersist = async () => {}
  delete editor.rtFlush
  requestRestart('missing')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('missing','busy')
})

it('blocks reconnect until receipt recovery completes even after the claim promise settles', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply}} as any
  window.rtFlush = () => false
  window.rtPersist = vi.fn().mockResolvedValue(undefined)
  let finish!: (preview: unknown) => void
  vi.mocked(api.post).mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    .mockRejectedValueOnce(Error('lost receipt'))
  vi.mocked(api.get).mockResolvedValue({status:'claimed'})
  shell()
  await flushPromises()
  const to = channel.postMessage.mock.calls.find(([v]) => v.kind === 'ready')![0].from
  channel.send({kind:'offer',key:'receive',token:'private',from:'main',group:'test',to,transfer_id:'tx'})
  await flushPromises()
  requestRestart('receiving')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('receiving','busy')
  finish({view:'{}',project_id:'a-id',generation:1})
  await flushPromises()
  expect(sessionStorage.getItem('rt.workspace.incoming')).toContain('tx')
  requestRestart('pending')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('pending','busy')
})

it('rechecks input and the full local snapshot immediately before native migration', async () => {
  const reply = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{reconnect_reply:reply}} as any
  window.rtFlush = vi.fn().mockReturnValueOnce(false).mockImplementationOnce(() => {
    throw new DOMException('full', 'QuotaExceededError')
  }).mockReturnValue(false)
  window.rtPersist = vi.fn().mockRejectedValueOnce(TypeError('Failed to fetch')).mockImplementationOnce(async () => {
    document.dispatchEvent(new Event('input'))
  })
  shell()
  await flushPromises()
  requestRestart('quota')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('quota','busy')
  requestRestart('input')
  await flushPromises()
  expect(reply).toHaveBeenLastCalledWith('input','busy')
})

it('browser restart must cross the same draft barrier without native fallback', async () => {
  const reload = vi.fn()
  vi.stubGlobal('location',{...location,reload})
  window.rtFlush = () => false
  window.rtPersist = vi.fn().mockRejectedValueOnce(TypeError('Failed to fetch')).mockResolvedValue(undefined)
  shell()
  await flushPromises()
  const verify = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
  const restart = () => window.dispatchEvent(new CustomEvent('rt-window-closing',{detail:{reason:'browser-restart',verify}}))
  restart()
  await flushPromises()
  expect(reload).not.toHaveBeenCalled()
  expect(verify).not.toHaveBeenCalled()
  restart()
  await flushPromises()
  expect(reload).not.toHaveBeenCalled()
  expect(verify).toHaveBeenCalledOnce()
  restart()
  await flushPromises()
  expect(reload).toHaveBeenCalledOnce()
})

it('acknowledges busy reconnect, cancellation and explicit retry separately from closing', async () => {
  const reply = vi.fn().mockResolvedValue(true)
  const close = vi.fn()
  window.pywebview = {api:{reconnect_reply:reply,close_window:close}} as any
  const page = shell()
  const reconnect = (token:string) => window.dispatchEvent(new CustomEvent('rt-window-closing',
    {detail:{reason:'reconnect',token}}))
  await window.rtWorkspace!.open('a')
  await flushPromises()
  const frame = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  frame.rtFlush = () => true
  window.rtFlush = () => false
  frame.rtPersist = window.rtPersist = async () => {}
  frame.rtHasPendingWrites = () => true
  reconnect('writing')
  await flushPromises()
  expect(reply).toHaveBeenCalledWith('writing','busy')
  frame.rtHasPendingWrites = () => false
  const dismiss = vi.fn()
  warning.mockReturnValueOnce({destroy:dismiss})
  vi.spyOn(window,'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
  reconnect('one')
  await flushPromises()
  expect(reply).toHaveBeenCalledWith('one','cancel')
  expect(close).not.toHaveBeenCalled()
  const retry = warning.mock.calls.at(-1)![0]()
  expect(retry.children).toBe('重新连接')
  await retry.props.onClick()
  expect(reply).toHaveBeenCalledWith('one','retry')
  expect(dismiss).toHaveBeenCalledOnce()
  reconnect('two')
  reconnect('three')
  await flushPromises()
  expect(reply).toHaveBeenCalledWith('three','busy')
  expect(reply).toHaveBeenCalledWith('two','confirm')
  expect(close).not.toHaveBeenCalled()
})

it('flushes every editor before confirming native close and honours cancellation', async () => {
  const close = vi.fn()
  const action = vi.fn().mockResolvedValue(undefined)
  const info = vi.fn().mockResolvedValue({id:'n',frameless:true,maximized:false})
  window.pywebview = {api:{ window_info:info, window_action:action, close_window:close }} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  await flushPromises()
  await page.get('[aria-label="最大化"]').trigger('click')
  expect(action).toHaveBeenCalledWith('toggle_maximize')
  const flushes = page.findAll('iframe').map((f,i) => {
    const flush = vi.fn(() => i === 0)
    const frame = f.element as HTMLIFrameElement
    frame.contentWindow!.rtFlush = flush
    return flush
  })
  vi.spyOn(window,'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
  window.dispatchEvent(new Event('rt-window-closing'))
  expect(close).not.toHaveBeenCalled()
  expect(flushes.map(fn => fn.mock.calls.length)).toEqual([1,1])
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).toHaveBeenCalledOnce()
  expect(close).toHaveBeenCalledWith('close')
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)).toHaveLength(2)
})

it('stops before issuing a ticket when the editor cannot persist', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = () => true
  const persist = vi.fn().mockRejectedValue(new Error('full'))
  Object.assign(frame.contentWindow!, {rtPersist: persist})
  vi.spyOn(window,'open').mockReturnValue(window)
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  expect(persist).toHaveBeenCalledOnce()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(page.get('iframe').attributes('inert')).not.toBe('true')
})

it('supports keyboard detaching and keeps the source on an unconfirmed message', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = () => false
  const popup = vi.spyOn(window,'open').mockReturnValue(window)
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'M',ctrlKey:true,shiftKey:true}))
  await flushPromises()
  expect(popup).toHaveBeenCalledOnce()
  const key = String(popup.mock.calls[0][0]).split('=')[1]
  channel.send({kind:'done',key})
  await flushPromises()
  expect(page.get('iframe').element).toBe(frame)
})

it('resolves a lost commit response without resending the commit or opening a second session', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const page = shell()
  const to = channel.postMessage.mock.calls[0][0].from
  const view = JSON.stringify({path:'/strings',drafts:{'rt.draft.a-id.texts':'saved'}})
  vi.mocked(api.post).mockResolvedValueOnce({view,project_id:'a-id',generation:1})
    .mockRejectedValueOnce(Error('lost')).mockResolvedValueOnce(session('a'))
  vi.mocked(api.get).mockResolvedValueOnce({status:'committed',owner_epoch:2})
  channel.send({kind:'offer',key:'receive',from:'main',to,transfer_id:'tx',token:'private',group:'team'})
  await flushPromises()
  expect(vi.mocked(api.post).mock.calls.map(args => args[0])).toEqual([
    '/api/transfers/tx/claim','/api/transfers/tx/commit','/api/transfers/tx/recover'])
  expect(vi.mocked(api.post).mock.calls[1][1]).toEqual(vi.mocked(api.post).mock.calls[2][1])
  expect(page.get('iframe').attributes('data-sid')).toBe('a-tab')
  expect(sessionStorage.getItem('rt.workspace.incoming')).toBeNull()
  expect(saveDesktopLayout).not.toHaveBeenCalled()
  expect(JSON.stringify(channel.postMessage.mock.calls)).not.toContain('saved')
})

it('rolls back the staged view when ownership stays with the source', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const page = shell()
  const to = channel.postMessage.mock.calls[0][0].from
  const key = 'rt.draft.a-id.v2.texts'
  const view = JSON.stringify({path:'/strings',drafts:{[key]:'new','rt.draft.a-id.texts':'old generation'}})
  sessionStorage.setItem(key, JSON.stringify({dirty:false}))
  vi.mocked(api.post).mockResolvedValueOnce({view,project_id:'a-id',generation:2})
    .mockRejectedValueOnce(Error('expired'))
  vi.mocked(api.get).mockResolvedValueOnce({status:'aborted'})
  channel.send({kind:'offer',key:'receive',from:'main',to,transfer_id:'tx',token:'private',group:'team'})
  await flushPromises()
  expect(page.find('iframe').exists()).toBe(false)
  expect(sessionStorage.getItem(key)).toBe(JSON.stringify({dirty:false}))
  expect(sessionStorage.getItem('rt.draft.a-id.texts')).toBeNull()
  expect(sessionStorage.getItem('rt.workspace.incoming')).toBeNull()
})

it('recovers from a lost window acknowledgement by querying the durable receipt', async () => {
  vi.useFakeTimers()
  const page = shell()
  await window.rtWorkspace!.open('a')
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = () => false
  const popup = vi.spyOn(window,'open').mockReturnValue(window)
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  const key = String(popup.mock.calls[0][0]).split('=')[1]
  channel.send({kind:'ready',key,from:'a'.repeat(32)})
  await vi.advanceTimersByTimeAsync(1)
  expect(page.get('.current [title="关闭标签"]').attributes('disabled')).toBeDefined()
  vi.mocked(api.get).mockRejectedValueOnce(Error('offline')).mockResolvedValueOnce({status:'committed'})
  await vi.advanceTimersByTimeAsync(25000)
  expect(page.get('iframe').element).toBe(frame)
  expect(page.get('.current [title="关闭标签"]').attributes('disabled')).toBeDefined()
  await vi.advanceTimersByTimeAsync(2000)
  expect(page.find('iframe').exists()).toBe(false)
  expect(api.post).toHaveBeenCalledTimes(2)
})

it('does not revive an outgoing editor on reload and defers layout saves until restore completes', async () => {
  vi.mocked(readDesktopLayout).mockResolvedValueOnce([
    {...session('a'),path:'/strings',outgoing:'tx'}, {...session('b'),path:'/overview',selected:true},
  ])
  vi.mocked(api.get).mockResolvedValueOnce({status:'committed'})
  const page = shell()
  expect(saveDesktopLayout).not.toHaveBeenCalled()
  await flushPromises()
  expect(page.findAll('iframe')).toHaveLength(1)
  expect(page.get('iframe').attributes('data-sid')).toBe('b-tab')
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(saveDesktopLayout).toHaveBeenCalledExactlyOnceWith([expect.objectContaining({name:'b'})])
})

const deepLink = {project:'a-id',path:'/strings?page=3'}
const catalog = [session('a')] as unknown as ProjectItem[]
function deferred<T>() {
  let resolve!: (value:T) => void
  let reject!: (reason:Error) => void
  const promise = new Promise<T>((yes,no) => { resolve = yes; reject = no })
  return {promise, resolve, reject}
}

it.each(['success','missing','offline'])('ignores a stale deep-link list on %s after the user opened B', async outcome => {
  const page = shell()
  await flushPromises()
  const host = window.rtWorkspace!
  const list = deferred<ProjectItem[]>()
  const pending = followEntry(host,() => list.promise,deepLink)
  await host.open('b')
  if (outcome === 'offline') list.reject(Error('offline'))
  else list.resolve(outcome === 'missing' ? [] : catalog)
  await expect(pending).resolves.toBeUndefined()
  await flushPromises()
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(push).not.toHaveBeenCalled()
  expect(page.get('.current').text()).toContain('b')
})

it.each([true,false])('ignores stale session completion (success %s) and releases an unused lease',async success => {
  const page = shell()
  await flushPromises()
  const host = window.rtWorkspace!
  const response = deferred<ReturnType<typeof session>>()
  vi.mocked(api.post).mockReturnValueOnce(response.promise)
  const pending = followEntry(host,async () => catalog,deepLink)
  await flushPromises()
  expect(api.post).toHaveBeenCalledOnce()
  await host.open('b')
  if (success) response.resolve(session('a'))
  else response.reject(Error('offline'))
  await expect(pending).resolves.toBeUndefined()
  await flushPromises()
  expect(push).not.toHaveBeenCalled()
  expect(page.get('.current').text()).toContain('b')
  expect(page.findAll('iframe')).toHaveLength(1)
  if (success) expect(api.del).toHaveBeenCalledWith('/api/sessions/a-tab')
  else expect(api.del).not.toHaveBeenCalled()
})

it('never adopts a stale session that is already being released',async () => {
  const page = shell()
  const host = window.rtWorkspace!
  const response = deferred<ReturnType<typeof session>>()
  const release = deferred<void>()
  vi.mocked(api.post).mockReturnValueOnce(response.promise)
  vi.mocked(api.del).mockReturnValueOnce(release.promise)
  const pending = followEntry(host,async () => catalog,deepLink)
  await flushPromises()
  host.home('/projects')
  response.resolve({...session('a'),sid:'expired'})
  await flushPromises()
  expect(api.del).toHaveBeenCalledWith('/api/sessions/expired')
  const manual = host.open('a','/dialogue','a-id')
  release.resolve()
  await Promise.all([manual,pending])
  await nextTick()
  expect(page.get('iframe').attributes('data-sid')).toBe('a-tab')
  expect(page.get('iframe').attributes('src')).toContain('/dialogue')
})

it('restores tabs without overruling a choice made before the startup URL is processed',async () => {
  const intent = beginNavigation()
  sessionStorage.setItem('rt.workspace.layout',JSON.stringify([{...session('a'),path:'/strings',selected:true}]))
  const response = deferred<ReturnType<typeof session>>()
  vi.mocked(api.post).mockReturnValueOnce(response.promise)
  const list = vi.fn(async () => catalog)
  window.addEventListener('rt:workspace-ready',() => {
    void followEntry(window.rtWorkspace!,list,deepLink,intent)
  }, {once:true})
  const page = shell()
  await window.rtWorkspace!.open('b')
  response.resolve(session('a'))
  await flushPromises()
  expect(page.findAll('iframe')).toHaveLength(2)
  expect(page.get('.current').text()).toContain('b')
  expect(list).not.toHaveBeenCalled()
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!).filter((t:any) => t.selected))
    .toMatchObject([{project_id:'b-id'}])
})

it('reuses the pending lease for a newer explicit request to the same project',async () => {
  const page = shell()
  const host = window.rtWorkspace!
  const response = deferred<ReturnType<typeof session>>()
  vi.mocked(api.post).mockReturnValueOnce(response.promise)
  const pending = followEntry(host,async () => catalog,deepLink)
  await flushPromises()
  const manual = host.open('a','/dialogue?page=2','a-id')
  response.resolve(session('a'))
  await Promise.all([pending,manual])
  await nextTick()
  expect(api.del).not.toHaveBeenCalled()
  expect(api.post).toHaveBeenCalledOnce()
  expect(page.get('iframe').attributes('src')).toContain('/p/a-id/dialogue?page=2')
})

it('delivers only the latest path to the right editor once its router is ready', async () => {
  const page = shell()
  const host = window.rtWorkspace!
  await host.open('a')
  await host.open('b')
  const [a,b] = page.findAll('iframe').map(f => f.element as HTMLIFrameElement)
  await followEntry(host,async () => catalog,deepLink)
  await host.open('a','/dialogue?page=2')
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)[0].path).toBe('/dialogue?page=2')
  const navigate = vi.fn()
  a.contentWindow!.rtNavigate = navigate
  const ready = (frame:HTMLIFrameElement) => window.dispatchEvent(new CustomEvent('rt:editor-ready',{detail:frame}))
  ready(b)
  expect(navigate).not.toHaveBeenCalled()
  ready(a)
  ready(a)
  expect(navigate).toHaveBeenCalledExactlyOnceWith('/dialogue?page=2')
  expect(a.getAttribute('src')).toContain('/overview')
  delete a.contentWindow!.rtNavigate
  await followEntry(host,async () => catalog,deepLink)
  await page.get('.home').trigger('click')
  a.contentWindow!.rtNavigate = navigate
  ready(a)
  expect(navigate).toHaveBeenCalledOnce()
  expect(page.find('.current').exists()).toBe(false)
})

it.each(['reload','navigate'])('handles %s at the normalized home URL after workspace restoration', async type => {
  history.replaceState(null, '', '/home/projects')
  vi.stubGlobal('performance', {now: performance.now.bind(performance),
    getEntriesByType: (name:string) => name === 'navigation' ? [{type}] : []})
  vi.resetModules()
  const {followEntry} = await import('../src/lib/workspaceNavigation')
  sessionStorage.setItem('rt.workspace.layout', JSON.stringify([
    {...session('a'), path:'/overview',selected:false},
    {...session('b'), path:'/strings?page=3',selected:true},
  ]))
  const ready = vi.fn(() => followEntry(window.rtWorkspace!, async () => []))
  window.addEventListener('rt:workspace-ready',ready,{once:true})
  const page = shell()
  await flushPromises()
  expect(ready).toHaveBeenCalledOnce()
  expect(page.findAll('iframe')).toHaveLength(2)
  expect(page.get('[data-sid="b-tab"]').attributes('src')).toContain('/p/b-id/strings?page=3')
  expect(page.find('.current').exists()).toBe(type === 'reload')
  if (type === 'reload') expect(page.get('.current').text()).toContain('b')
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)[1].selected).toBe(type === 'reload')
})

it('does not block a project move on home uploads but protects the window until they finish', async () => {
  const close = vi.fn()
  const open = vi.fn().mockResolvedValue(false)
  window.pywebview = {api:{open_workspace:open, close_window:close}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await flushPromises()
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = () => false
  const uploads = useUploadsStore()
  uploads.tasks.set('one', {id:'one',kind:'import',label:'home',pct:0,status:'uploading',error:'',dialogOpen:true})
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  await flushPromises()
  expect(open).toHaveBeenCalledOnce()
  for (const dialogOpen of [true,false]) {
    uploads.setDialogOpen('one',dialogOpen)
    const leave = new Event('beforeunload',{cancelable:true})
    window.dispatchEvent(leave)
    expect(leave.defaultPrevented).toBe(true)
    window.dispatchEvent(new Event('rt-window-closing'))
    await flushPromises()
    expect(close).not.toHaveBeenCalled()
  }
  uploads.tasks.get('one')!.status = 'cancelled'
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).toHaveBeenCalledOnce()
})

it('only guards the moving editor but checks every document when closing the window', async () => {
  const close = vi.fn()
  const open = vi.fn().mockResolvedValue(false)
  window.pywebview = {api:{open_workspace:open, close_window:close}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  await flushPromises()
  const [a,b] = page.findAll('iframe').map(f => (f.element as HTMLIFrameElement).contentWindow!)
  a.rtFlush = b.rtFlush = () => false
  window.rtHasPendingWrites = a.rtHasPendingWrites = () => true
  const detach = () => window.dispatchEvent(new KeyboardEvent('keydown',{key:'M',ctrlKey:true,shiftKey:true}))
  detach()
  await flushPromises()
  expect(open).toHaveBeenCalledOnce()
  b.rtHasPendingWrites = () => true
  detach()
  await flushPromises()
  await window.rtWorkspace!.close()
  expect(open).toHaveBeenCalledOnce()
  expect(api.del).not.toHaveBeenCalled()
  b.rtHasPendingWrites = window.rtHasPendingWrites = () => false
  const leave = new Event('beforeunload',{cancelable:true})
  window.dispatchEvent(leave)
  expect(leave.defaultPrevented).toBe(true)
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).not.toHaveBeenCalled()
  a.rtHasPendingWrites = () => false
  window.rtPersist = async () => { window.rtHasPendingWrites = () => true }
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).not.toHaveBeenCalled()
  delete window.rtPersist
  window.rtHasPendingWrites = () => false
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).toHaveBeenCalledOnce()
})

it('protects global edits and awaits every persistence barrier on native quit', async () => {
  const close = vi.fn()
  window.pywebview = {api:{close_window:close}} as any
  window.rtFlush = vi.fn(() => true)
  window.rtPersist = vi.fn().mockRejectedValueOnce(Error('offline')).mockResolvedValue(undefined)
  const page = shell()
  await window.rtWorkspace!.open('a')
  const frame = page.get('iframe').element as HTMLIFrameElement
  frame.contentWindow!.rtFlush = () => false
  frame.contentWindow!.rtPersist = vi.fn().mockResolvedValue(undefined)
  vi.spyOn(window,'confirm').mockReturnValue(true)
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(window.confirm).toHaveBeenCalledOnce()
  expect(close).not.toHaveBeenCalled()
  window.dispatchEvent(new Event('rt-window-closing'))
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(frame.contentWindow!.rtPersist).toHaveBeenCalledTimes(2)
  expect(persistDesktopLayout).toHaveBeenCalledOnce()
  expect(close).toHaveBeenCalledOnce()
})

function point(target: EventTarget, type: string, x: number, y: number, id = 4, pointerType = 'mouse') {
  const event = new MouseEvent(type, { bubbles:true, cancelable:true, clientX:x, clientY:y,
    screenX:x-1500, screenY:y+80, button:0, buttons:type==='pointerup' ? 0 : 1 })
  Object.assign(event, {pointerId:id, isPrimary:true, pointerType})
  target.dispatchEvent(event)
  return nextTick()
}

async function pointerTabs(capturable = true, pointerType = 'mouse') {
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  const source = page.get('[data-tab="a-tab"]')
  const button = source.get('[role=tab]').element as HTMLElement
  const target = page.get('[data-tab="b-tab"] [role=tab]').element
  const frame = page.get('iframe[data-sid="b-tab"]').element as HTMLIFrameElement
  const editor = (page.get('iframe[data-sid="a-tab"]').element as HTMLIFrameElement).contentWindow!
  editor.rtFlush = () => false
  const capture = vi.fn(() => { if (!capturable) throw new DOMException('Capture unavailable') })
  const release = vi.fn()
  Object.assign(button, {setPointerCapture:capture, releasePointerCapture:release, hasPointerCapture:() => capturable})
  vi.spyOn(source.element,'getBoundingClientRect').mockReturnValue(new DOMRect(80,4,126,30))
  const hit = vi.fn().mockReturnValue(frame)
  if (document.elementFromPoint) vi.spyOn(document,'elementFromPoint').mockImplementation(hit)
  else {
    Object.defineProperty(document,'elementFromPoint',{configurable:true,value:hit})
    onTestFinished(() => { Reflect.deleteProperty(document,'elementFromPoint') })
  }
  await point(button,'pointerdown',113,16,4,pointerType)
  return {page, source, button, target, frame, editor, hit, capture, release}
}

it('pointer drag follows the grab point above the editor with a stable placeholder and reorders on release', async () => {
  const {page, button, target, frame, editor, hit, capture, release} = await pointerTabs()
  expect(capture).toHaveBeenCalledWith(4)
  await point(button,'pointermove',119,16)
  expect(page.find('.tab-placeholder').exists()).toBe(false)
  await point(button,'pointermove',150,20)
  const floating = page.get<HTMLElement>('.slot.dragging')
  expect(floating.element.style.transform).toBe('translate3d(117px, 8px, 0)')
  expect(floating.element.style.pointerEvents).toBe('none')
  expect(floating.element.style.position).toBe('fixed')
  expect(floating.text()).toContain('a')
  const placeholder = page.get<HTMLElement>('.tab-placeholder')
  expect(placeholder.element.style.width).toBe('126px')
  expect(placeholder.element.style.height).toBe('30px')
  expect(placeholder.attributes('aria-hidden')).toBe('true')
  expect(page.findAll('[role=tab]')).toHaveLength(3)
  await point(frame,'pointermove',344,240)
  expect(floating.element.style.transform).toBe('translate3d(311px, 228px, 0)')
  await point(window,'pointermove',-25,175)
  expect(floating.element.style.transform).toBe('translate3d(-58px, 163px, 0)')
  hit.mockReturnValue(target)
  await point(button,'pointerup',230,21)
  expect(hit).toHaveBeenCalledWith(230,21)
  expect(release).toHaveBeenCalledWith(4)
  expect(page.find('.tab-placeholder,.dragging').exists()).toBe(false)
  expect(floating.element.style.transform).toBe('')
  expect(page.findAll('.slot').map(s=>s.attributes('data-tab'))).toEqual(['b-tab','a-tab'])
  expect((page.get('iframe[data-sid="a-tab"]').element as HTMLIFrameElement).contentWindow).toBe(editor)
  await page.get('[title=a]').trigger('click',{detail:1})
  expect(page.get('.current').text()).toContain('b')
  await point(button,'pointerdown',233,16)
  await point(button,'pointerup',234,17)
  await page.get('[title=a]').trigger('click',{detail:1})
  expect(page.get('.current').text()).toContain('a')
})

it('pointer drag falls back to window tracking when capture is unavailable', async () => {
  const {page,button,release} = await pointerTabs(false)
  const popup = vi.spyOn(window,'open').mockReturnValue(null)
  await point(window,'pointermove',240,110)
  expect(page.get('.workspace').classes()).toContain('uncaptured-drag')
  expect(page.get<HTMLElement>('.slot.lifted').element.style.transform).toBe('translate3d(207px, 98px, 0)')
  await point(window,'pointerup',240,110,9)
  expect(popup).not.toHaveBeenCalled()
  await point(window,'pointerup',240,110)
  await point(button,'pointermove',55,16)
  expect(popup).toHaveBeenCalledWith(expect.any(String),'_blank',expect.stringContaining('left=-1260,top=190'))
  expect(release).not.toHaveBeenCalled()
  expect(page.find('.tab-placeholder,.dragging,.uncaptured-drag').exists()).toBe(false)
})

it.each(['Escape','blur','pointercancel','lostpointercapture','pagehide','unmount'])('pointer drag cleans up on %s without handing off', async reason => {
  const {page, button, source, release} = await pointerTabs()
  const popup = vi.spyOn(window,'open').mockReturnValue(null)
  await point(button,'pointermove',200,130)
  await point(button,'pointercancel',200,130,7)
  expect(page.find('.tab-placeholder').exists()).toBe(true)
  if (reason === 'unmount') page.unmount()
  else if (reason === 'Escape') window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))
  else if (reason === 'blur') window.dispatchEvent(new Event('blur'))
  else if (reason === 'pagehide') window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}))
  else await point(button,reason,200,130)
  await point(window,'pointerup',200,130)
  expect(document.querySelector('.tab-placeholder,.slot.dragging')).toBeNull()
  expect((source.element as HTMLElement).style.transform).toBe('')
  expect(release).toHaveBeenCalledWith(4)
  expect(popup).not.toHaveBeenCalled()
  if (reason !== 'unmount') {
    await page.get('[title=a]').trigger('click',{detail:1})
    expect(page.get('.current').text()).toContain('b')
    await page.get('[title=a]').trigger('click',{detail:0})
    expect(page.get('.current').text()).toContain('a')
  }
})

function mockDecode() {
  const decode = vi.fn<() => Promise<void>>()
  const original = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'decode')
  Object.defineProperty(HTMLImageElement.prototype, 'decode', {configurable:true, value:decode})
  onTestFinished(() => {
    if (original) Object.defineProperty(HTMLImageElement.prototype, 'decode', original)
    else Reflect.deleteProperty(HTMLImageElement.prototype, 'decode')
  })
  return decode
}

it('Windows preview uses the physical grab offset and stops on cancel, including a delayed bridge', async () => {
  const info = vi.fn().mockResolvedValue({id:'n',frameless:true,maximized:false,platform:'win32'})
  let resolve!: () => void
  const preview = vi.fn().mockReturnValueOnce(new Promise<void>(done => { resolve = done }))
  window.pywebview = {api:{window_info:info,tab_preview:preview}} as any
  const {button, page} = await pointerTabs()
  const decode = mockDecode().mockResolvedValue(undefined)
  const drawImage = vi.fn()
  const ctx = {drawImage}
  vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue(ctx as unknown as CanvasRenderingContext2D)
  const png = 'data:image/png;base64,YXNk'
  vi.spyOn(HTMLCanvasElement.prototype,'toDataURL').mockReturnValue(png)
  await flushPromises()
  await point(button,'pointermove',160,80)
  await flushPromises()
  expect(decode).toHaveBeenCalledOnce()
  expect(drawImage).toHaveBeenCalledWith(expect.any(Image),0,0,126,30)
  const markup = decodeURIComponent(drawImage.mock.calls[0]![0].src.split(',')[1])
  expect(markup).toContain('foreignObject')
  expect(markup).toContain('关闭标签')
  expect(markup).not.toContain('iframe')
  const token = preview.mock.calls[0]![0]
  expect(preview).toHaveBeenCalledWith(token, png, [33,12,126,30])
  await point(button,'pointercancel',160,80)
  resolve()
  await flushPromises()
  expect(preview).toHaveBeenLastCalledWith(token,'',[])
  expect(page.find('.tab-placeholder').exists()).toBe(false)
})

it.each(['touch','pen'])('%s 在窗口外持续更新原生标签预览，取消后销毁', async type => {
  const tab_preview = vi.fn(async (..._args:unknown[]) => {})
  const tab_preview_move = vi.fn(async () => {})
  window.pywebview = {api:{tab_preview,tab_preview_move}} as any
  const {button} = await pointerTabs(true,type)
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{platform:'win32',frameless:true}}))
  mockDecode().mockResolvedValue(undefined)
  vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue({drawImage:vi.fn()} as any)
  vi.spyOn(HTMLCanvasElement.prototype,'toDataURL').mockReturnValue('png')
  await point(button,'pointermove',-100,80,4,type)
  await flushPromises()
  expect(tab_preview).toHaveBeenCalledWith(expect.any(String),'png',[33,12,126,30],[-100,80])
  const token = tab_preview.mock.calls[0]![0]
  await point(button,'pointermove',-130,-80,4,type)
  await flushPromises()
  expect(tab_preview_move).toHaveBeenCalledWith(token,-130,-80)
  await point(button,'pointercancel',-130,-80,4,type)
  await flushPromises()
  expect(tab_preview).toHaveBeenLastCalledWith(token,'',[])
})

it('does not create a late preview when image decoding outlives a drag', async () => {
  const info = vi.fn().mockResolvedValue({id:'n',frameless:true,maximized:false,platform:'win32'})
  const preview = vi.fn()
  window.pywebview = {api:{window_info:info,tab_preview:preview}} as any
  const {button} = await pointerTabs()
  let resume!: () => void
  mockDecode().mockImplementation(() => new Promise<void>(done => { resume = done }))
  vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue({drawImage:vi.fn()} as unknown as CanvasRenderingContext2D)
  vi.spyOn(HTMLCanvasElement.prototype,'toDataURL').mockReturnValue('data:image/png;base64,YXNk')
  await point(button,'pointermove',160,80)
  await flushPromises()
  await point(button,'pointercancel',160,80)
  resume()
  await flushPromises()
  expect(preview).not.toHaveBeenCalled()
})

it.each([[-110,55],[240,-160]])('detaches an inactive tab beyond the viewport at %i,%i and waits for the new editor', async (x,y) => {
  const open_workspace = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{open_workspace,workspace_drop_target:vi.fn().mockResolvedValue('')}} as any
  const {page,button,editor} = await pointerTabs()
  await point(button,'pointermove',x,y)
  await point(button,'pointerup',x,y)
  await flushPromises()
  const key = open_workspace.mock.calls[0]![0]
  expect(open_workspace).toHaveBeenCalledExactlyOnceWith(key,x-1500,y+80)
  expect(page.find('.tab-placeholder').exists()).toBe(false)
  expect(page.get('.current').attributes('data-tab')).toBe('b-tab')
  const peer = 'a'.repeat(32)
  channel.send({kind:'ready',from:peer,key})
  await flushPromises()
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'offer',key,to:peer})
  expect((page.get('iframe[data-sid="a-tab"]').element as HTMLIFrameElement).contentWindow === editor).toBe(true)
})

it('WebView2 触摸把视口坐标当作屏幕坐标时，按源窗口偏移合并，保存前不移交', async () => {
  vi.stubGlobal('screenX',490)
  vi.stubGlobal('screenY',230)
  vi.stubGlobal('devicePixelRatio',2)
  const open_workspace = vi.fn().mockResolvedValue(false)
  const workspace_drop_target = vi.fn(async (x:number,y:number) =>
    x === 375 && y === 22.5 ? 'main' : '')
  window.pywebview = {api:{open_workspace,workspace_drop_target}} as any
  const {button,editor} = await pointerTabs(true,'touch')
  const {from,group} = channel.postMessage.mock.calls.at(-1)![0]
  const peer = 'f'.repeat(32)
  channel.send({kind:'tabs',from:peer,group,nativeId:'main',tabs:[]})
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{platform:'win32',frameless:true}}))
  let resume!: () => void
  editor.rtPersist = () => new Promise<void>(ok => { resume = ok })
  // 实机抓取，源窗口左上角 (980,460)，手指松开于物理桌面 (750,45)。
  for (const type of ['pointermove','pointerup']) {
    const e = new MouseEvent(type,{bubbles:true})
    for (const key of ['screen','client']) {
      Object.defineProperty(e,key+'X',{value:-115})
      Object.defineProperty(e,key+'Y',{value:-207.5})
    }
    Object.assign(e,{pointerId:4,pointerType:'touch'})
    button.dispatchEvent(e)
  }
  await flushPromises()
  expect(workspace_drop_target).toHaveBeenCalledWith(375,22.5)
  const request = channel.postMessage.mock.calls.at(-1)![0]
  expect(request).toMatchObject({kind:'merge',from,to:peer})
  channel.send({kind:'ready',key:request.key,from:peer,to:from})
  expect(vi.mocked(api.post).mock.calls.some(([url])=>url.endsWith('/transfer'))).toBe(false)
  resume()
  await flushPromises()
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'offer',to:peer})
  expect(open_workspace).not.toHaveBeenCalled()
})

it.each(['mouse','touch'])('独立窗口仅剩一个项目时 %s 拖空不会重建窗口或刷新编辑器',async pointerType => {
  const open_workspace = vi.fn().mockResolvedValue(true)
  const move_tab_window = vi.fn().mockResolvedValue(true)
  const workspace_drop_target = vi.fn().mockResolvedValue('')
  window.pywebview = {api:{open_workspace,move_tab_window,workspace_drop_target}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{platform:'win32',frameless:true,primary:false,slot:1,homeSlot:0}}))
  const frame = page.get('iframe').element as HTMLIFrameElement
  const doc = frame.contentDocument
  const flush = frame.contentWindow!.rtFlush = vi.fn(() => false)
  const button = page.get('.slot [role=tab]').element
  Object.defineProperty(document,'elementFromPoint',{configurable:true,value:()=>null})
  onTestFinished(() => { Reflect.deleteProperty(document,'elementFromPoint') })
  await point(button,'pointerdown',130,16,4,pointerType)
  await point(button,'pointermove',320,220,4,pointerType)
  await flushPromises()
  expect(move_tab_window).not.toHaveBeenCalled()
  expect(page.find('.tab-placeholder').exists()).toBe(true)
  expect(page.get('.dragging').text()).toContain('a')
  await point(button,'pointerup',330,240,4,pointerType)
  await flushPromises()
  expect(workspace_drop_target).toHaveBeenCalledOnce()
  expect(move_tab_window).toHaveBeenCalledExactlyOnceWith(-1170,320,130,16)
  expect(open_workspace).not.toHaveBeenCalled()
  expect(flush).not.toHaveBeenCalled()
  expect((page.get('iframe').element as HTMLIFrameElement).contentDocument).toBe(doc)
  expect(frame.inert).not.toBe(true)
  await point(button,'pointerdown',130,16,4,pointerType)
  await point(button,'pointermove',400,210,4,pointerType)
  await point(button,'pointercancel',400,210,4,pointerType)
  expect(move_tab_window).toHaveBeenCalledOnce()
  expect(workspace_drop_target).toHaveBeenCalledOnce()
})

it('拆窗不等新窗口加载就显示相邻标签，开窗失败恢复同一个编辑器',async () => {
  let rejectOpen!: () => void
  const open_workspace = vi.fn(() => new Promise<boolean>(done => { rejectOpen = () => done(false) }))
  window.pywebview = {api:{open_workspace}} as any
  const {page,button,frame} = await pointerTabs()
  await point(button,'pointercancel',130,20)
  const doc = frame.contentDocument
  frame.contentWindow!.rtFlush = () => false
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'M',ctrlKey:true,shiftKey:true}))
  await flushPromises()
  expect(open_workspace).toHaveBeenCalledOnce()
  expect(page.get('.current').attributes('data-tab')).toBe('a-tab')
  expect(page.get('[data-tab="b-tab"]').isVisible()).toBe(false)
  expect(frame.style.display).toBe('none')
  rejectOpen()
  await flushPromises()
  expect(page.get('.current').attributes('data-tab')).toBe('b-tab')
  expect(page.get('[data-tab="b-tab"]').isVisible()).toBe(true)
  expect(frame.contentDocument).toBe(doc)
  expect(frame.inert).not.toBe(true)
})

it('合并唯一标签时立即隐藏来源窗口，保存失败恢复原编辑器', async () => {
  const window_action = vi.fn().mockResolvedValue(true)
  const close_window = vi.fn()
  window.pywebview = {api:{window_action,close_window,workspace_drop_target:vi.fn().mockResolvedValue('main')}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  const {group} = channel.postMessage.mock.calls.at(-1)![0]
  channel.send({kind:'tabs',from:'f'.repeat(32),group,nativeId:'main',tabs:[]})
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{primary:false,slot:1,homeSlot:0}}))
  const frame = page.get('iframe').element as HTMLIFrameElement
  const editor = frame.contentWindow!
  editor.rtFlush = () => false
  let fail!: () => void
  editor.rtPersist = () => new Promise((_,reject) => { fail = () => reject(Error('offline')) })
  const source = page.get('.slot')
  await source.trigger('dragstart')
  await source.trigger('dragend',{clientY:220})
  await flushPromises()
  expect(window_action).toHaveBeenCalledWith('hide_for_transfer')
  expect(close_window).not.toHaveBeenCalled()
  fail()
  await flushPromises()
  expect(window_action).toHaveBeenCalledWith('restore_transfer')
  expect(frame.contentWindow).toBe(editor)
  expect(frame.inert).not.toBe(true)
  expect(close_window).not.toHaveBeenCalled()
})

it.each(['touch','pen'])('%s 以抬起位置合并到另一窗口，落在标签栏外仍能拆窗', async pointerType => {
  const open_workspace = vi.fn().mockResolvedValue(false)
  const workspace_drop_target = vi.fn(async (x?:number, y?:number) =>
    x === -1220 && y === 200 ? 'sibling' : '')
  window.pywebview = {api:{open_workspace,workspace_drop_target}} as any
  const {button} = await pointerTabs(true, pointerType)
  const {from,group} = channel.postMessage.mock.calls.at(-1)![0]
  const peer = 'f'.repeat(32)
  channel.send({kind:'tabs',from:peer,group,nativeId:'sibling',tabs:[]})
  await point(button,'pointermove',280,120,4,pointerType)
  await point(button,'pointerup',280,200,4,pointerType)
  await flushPromises()
  expect(open_workspace).toHaveBeenCalledWith(expect.any(String),-1220,280)
  await point(button,'pointerdown',113,16,4,pointerType)
  await point(button,'pointermove',280,200,4,pointerType)
  await point(button,'pointerup',280,120,4,pointerType)
  await flushPromises()
  expect(workspace_drop_target).toHaveBeenLastCalledWith(-1220,200)
  expect(open_workspace).toHaveBeenCalledOnce()
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'merge',from,to:peer,group})
})

it('pointer drag keeps native release coordinates and sibling hit testing independent of the visual offset', async () => {
  const open_workspace = vi.fn().mockResolvedValue(false)
  const workspace_drop_target = vi.fn().mockResolvedValueOnce('').mockResolvedValue('sibling')
  window.pywebview = {api:{open_workspace,workspace_drop_target}} as any
  const {page,button,frame} = await pointerTabs()
  const {from,group} = channel.postMessage.mock.calls.at(-1)![0]
  const peer = 'f'.repeat(32)
  channel.send({kind:'tabs',from:peer,group,nativeId:'sibling',tabs:[]})
  for (const x of [280, 380]) {
    if (x === 380) await point(button,'pointerdown',113,16)
    await point(button,'pointermove',x,120)
    await point(frame,'pointerup',x,120)
    expect(page.find('.tab-placeholder,.dragging').exists()).toBe(false)
    await flushPromises()
  }
  expect(workspace_drop_target).toHaveBeenCalledTimes(2)
  expect(workspace_drop_target.mock.calls).toEqual([[],[]])
  expect(open_workspace).toHaveBeenCalledOnce()
  expect(open_workspace).toHaveBeenCalledWith(expect.any(String),-1220,200)
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'merge',from,to:peer,group})
})

it('protects composition, cancels a drag with Escape and reorders from the keyboard', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  const frame = page.findAll('iframe')[1].element as HTMLIFrameElement
  const popup = vi.spyOn(window,'open').mockReturnValue(null)
  frame.contentWindow!.rtFlush = () => false
  frame.dispatchEvent(new Event('load'))
  frame.contentDocument!.dispatchEvent(new CompositionEvent('compositionstart'))
  await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  expect(popup).not.toHaveBeenCalled()
  frame.contentDocument!.dispatchEvent(new CompositionEvent('compositionend'))
  await page.get('.current').trigger('dragstart')
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}))
  await page.get('.current').trigger('dragend',{clientY:150})
  expect(popup).not.toHaveBeenCalled()
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'PageUp',ctrlKey:true,shiftKey:true}))
  await nextTick()
  expect(page.findAll('.slot')[0].text()).toContain('b')
})

it('uses the native home assignment after the primary window leaves', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const action = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{window_action:action}} as any
  const page = shell()
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{primary:false,slot:1,homeSlot:0}}))
  await page.get('.home').trigger('click')
  expect(action).toHaveBeenCalledWith('focus_home')
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{primary:true,slot:1,homeSlot:1}}))
  await nextTick()
  expect(promoteDesktopLayout).toHaveBeenCalledOnce()
  expect(page.get('.home').attributes('aria-selected')).toBe('true')
  expect(saveDesktopLayout).toHaveBeenCalled()
})

it('reflects native fullscreen changes without letting a late action overwrite them', async () => {
  const initial = {id:'host', slot:0, homeSlot:0, primary:true, platform:'win32',
    fullscreen:false, maximized:false, frameless:true}
  let resolve!: (value: typeof initial) => void
  const info = vi.fn().mockResolvedValueOnce(initial)
    .mockImplementationOnce(() => new Promise<typeof initial>(done => { resolve = done }))
  const action = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{window_action:action, window_info:info}} as any
  const page = shell()
  await flushPromises()
  await page.get('[aria-label="进入全屏"]').trigger('click')
  expect(action).toHaveBeenCalledWith('toggle_fullscreen')
  await flushPromises()
  window.dispatchEvent(new CustomEvent('rt-window-state',{detail:{...initial,fullscreen:true}}))
  resolve(initial)
  await flushPromises()
  expect(page.find('[aria-label="退出全屏"]').exists()).toBe(true)
  expect(page.find('[aria-label="最大化"]').exists()).toBe(false)
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'F11'}))
  expect(action).toHaveBeenCalledTimes(2)
  await window.rtWorkspace!.open('a')
  window.dispatchEvent(new Event('rt-home-requested'))
  await nextTick()
  expect(page.get('.home').attributes('aria-selected')).toBe('true')
})

it('uses the macOS fullscreen shortcut and keeps a secondary window out of the desktop layout', async () => {
  const details = {id:'other',slot:2,homeSlot:1,primary:false,platform:'darwin',
    fullscreen:false,maximized:false,frameless:false}
  const action = vi.fn().mockResolvedValue(true)
  window.pywebview = {api:{window_action:action, window_info:vi.fn().mockResolvedValue(details)}} as any
  const page = shell()
  await flushPromises()
  expect(readDesktopLayout).not.toHaveBeenCalled()
  expect(saveDesktopLayout).not.toHaveBeenCalled()
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'f',ctrlKey:true,metaKey:true}))
  expect(action).toHaveBeenCalledWith('toggle_fullscreen')
  expect(page.get('.home').text()).toContain('回到主页')
})

it('pins opens to the catalog identity, including concurrent opens and already active names', async () => {
  const page = shell()
  const host = window.rtWorkspace!
  const store = useProjectsStore()
  store.list = [{name:'a',project_id:'a-id',generation:1}] as typeof store.list
  const task = host.open('a')
  store.list = [{name:'a',project_id:'recreated',generation:1}] as typeof store.list
  await expect(host.open('a')).rejects.toThrow()
  await task
  expect(api.post).toHaveBeenCalledWith('/api/sessions',{name:'a',project_id:'a-id',generation:1})
  await expect(host.open('a')).rejects.toThrow()
  await host.open('a',undefined,'a-id')
  expect(page.findAll('iframe')).toHaveLength(1)
  expect(api.post).toHaveBeenCalledTimes(1)
})

it('does not route a delayed sibling focus request to a replacement project', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  await window.rtWorkspace!.open('b')
  await nextTick()
  const {from:to,group} = channel.postMessage.mock.calls.find(([v]) => v.kind === 'tabs')![0]
  channel.send({kind:'focus',to,group,name:'a',project_id:'retired',from:'main'})
  await nextTick()
  expect(page.get('.current').text()).toContain('b')
  channel.send({kind:'focus',to,group,name:'a',project_id:'a-id',from:'main'})
  await nextTick()
  expect(page.get('.current').text()).toContain('a')
})

it('does not save an empty layout over unreadable saved data on startup or close',async () => {
  const close = vi.fn()
  window.pywebview = {api:{close_window:close}} as any
  vi.mocked(readDesktopLayout).mockRejectedValueOnce(Error('unavailable'))
  shell()
  await flushPromises()
  expect(saveDesktopLayout).not.toHaveBeenCalled()
  window.dispatchEvent(new Event('rt-window-closing'))
  await flushPromises()
  expect(close).toHaveBeenCalledOnce()
  expect(saveDesktopLayout).not.toHaveBeenCalled()
  expect(sessionStorage.getItem('rt.workspace.layout')).toBeNull()
})

it('keeps a transiently unavailable project in the saved layout instead of deleting its only restore entry',async () => {
  const saved = {name:'a',project_id:'a-id',generation:1,path:'/strings',selected:true}
  sessionStorage.setItem('rt.workspace.layout',JSON.stringify([saved]))
  vi.mocked(api.post).mockRejectedValueOnce(Error('offline'))
  shell()
  await flushPromises()
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)).toEqual([saved])
  await window.rtWorkspace!.open('a')
  expect(api.post).toHaveBeenLastCalledWith('/api/sessions',{name:'a', project_id:'a-id', generation:1})
  expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!)).toHaveLength(1)
})

it('does not roll back new input written after an unconfirmed staged transfer', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const page = shell()
  const to = channel.postMessage.mock.calls[0][0].from
  const key = 'rt.draft.a-id.en.texts.ui'
  const value = JSON.stringify({dirty:true,value:'draft'})
  let reject!: (e:Error) => void
  vi.mocked(api.post).mockResolvedValueOnce({view:JSON.stringify({drafts:{[key]:value}}),project_id:'a-id',generation:1})
    .mockImplementationOnce(() => new Promise((_,fail) => {reject = fail}))
  vi.mocked(api.get).mockResolvedValueOnce({status:'aborted'})
  channel.send({kind:'offer',key:'receive',from:'main',to,transfer_id:'tx',token:'private',group:'team'})
  await flushPromises()
  expect(sessionStorage.getItem(key)).toBe(value)
  sessionStorage.setItem(key,'newer')
  reject(Error('aborted'))
  await flushPromises()
  expect(page.find('iframe').exists()).toBe(false)
  expect(sessionStorage.getItem(key)).toBe('newer')
})

it('does not duplicate a committed editor if receipt cleanup fails',async () => {
  history.replaceState(null,'','/#transfer=receive')
  const page = shell()
  const to = channel.postMessage.mock.calls[0][0].from
  const remove = Storage.prototype.removeItem
  let failed = false
  vi.spyOn(Storage.prototype,'removeItem').mockImplementation(function(this:Storage,key:string) {
    if (!failed && key === 'rt.workspace.incoming') {failed = true; throw Error('storage busy')}
    remove.call(this,key)
  })
  vi.mocked(api.post).mockResolvedValueOnce({view:'{}',project_id:'a-id',generation:1})
    .mockResolvedValueOnce(session('a')).mockResolvedValueOnce(session('a'))
  vi.mocked(api.get).mockResolvedValueOnce({status:'committed'})
  channel.send({kind:'offer',key:'receive',from:'main',to,transfer_id:'tx',token:'private',group:'team'})
  await flushPromises()
  expect(failed).toBe(true)
  expect(page.findAll('iframe')).toHaveLength(1)
  expect(sessionStorage.getItem('rt.workspace.incoming')).toBeNull()
})

it('keeps the active editor and preserves deferred tabs during single-tab rollback', async () => {
  vi.stubEnv('VITE_RT_SINGLE_TAB','1')
  try {
    const layout = ['a','b'].map(name => ({...session(name),path:'/names',selected:name==='b'}))
    sessionStorage.setItem('rt.workspace.layout', JSON.stringify(layout))
    const page = shell()
    await flushPromises()
    expect(page.findAll('iframe').map(f => f.attributes('data-sid'))).toEqual(['b-tab'])
    expect(JSON.parse(sessionStorage.getItem('rt.workspace.layout')!).map((x:ProjectItem)=>x.name)).toEqual(['b','a'])
    const host = window.rtWorkspace!
    await expect(host.open('a')).rejects.toThrow('关闭')
    expect(api.del).not.toHaveBeenCalled()
    await host.close()
    const first = host.open('a')
    await expect(host.open('c')).rejects.toThrow('关闭')
    await first
    expect(page.findAll('iframe').map(f => f.attributes('data-sid'))).toEqual(['a-tab'])
    expect(page.get('.current [role=tab]').attributes('aria-keyshortcuts')).toContain('Control+Shift+M')
  } finally { vi.unstubAllEnvs() }
})

it('disables new popups without blocking multiple project tabs', async () => {
  vi.stubEnv('VITE_RT_DISABLE_DETACH','1')
  try {
    const popup = vi.spyOn(window,'open').mockReturnValue(null)
    const page = shell()
    const host = window.rtWorkspace!
    await host.open('a')
    await host.open('b')
    await flushPromises()
    expect(page.findAll('iframe')).toHaveLength(2)
    expect(page.find('[title="移到新窗口"]').exists()).toBe(false)
    window.dispatchEvent(new KeyboardEvent('keydown',{key:'m',ctrlKey:true,shiftKey:true}))
    await flushPromises()
    expect(popup).not.toHaveBeenCalled()
    expect(api.post).toHaveBeenCalledTimes(2)
  } finally { vi.unstubAllEnvs() }
})

it.each(['pending','late','storage'])('does not replace a live editor on lease expiry during %s',async mode => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const frame = page.get('iframe').element as HTMLIFrameElement
  const editor = frame.contentWindow!
  let writing = mode === 'pending'
  editor.rtHasPendingWrites = () => writing
  const flush = vi.fn(() => false)
  editor.rtFlush = flush
  vi.mocked(api.post).mockRejectedValueOnce({code:'STALE_SESSION'})
  if (!writing) vi.mocked(api.post).mockImplementationOnce(async () => {
    if (mode === 'storage') flush.mockImplementation(() => { throw Error('disk full') })
    else writing = true
    return {...session('a'),sid:'new-lease'}
  })
  window.dispatchEvent(new Event('focus'))
  await flushPromises()
  expect(page.get('iframe').element).toBe(frame)
  expect(frame.dataset.sid).toBe('a-tab')
  if (mode === 'pending') {
    expect(api.del).not.toHaveBeenCalled()
    expect(flush).not.toHaveBeenCalled()
  } else expect(api.del).toHaveBeenCalledWith('/api/sessions/new-lease')
})

it('paints a project tab before the lease resolves and covers the frame until its own editor is ready', async () => {
  const page = shell()
  let done!: (x: unknown) => void
  vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { done = resolve }))
  const pending = window.rtWorkspace!.open('slow')
  await nextTick()
  expect(page.get('.slot.current').text()).toContain('slow')
  expect(page.get('.project-loading').text()).toContain('slow')
  expect(page.find('iframe').exists()).toBe(false)
  done(session('slow'))
  await pending
  await nextTick()
  const frame = page.get('iframe').element
  window.dispatchEvent(new CustomEvent('rt:editor-ready',{detail:document.createElement('iframe')}))
  await nextTick()
  expect(page.get('.project-loading').text()).toContain('slow')
  window.dispatchEvent(new CustomEvent('rt:editor-ready',{detail:frame}))
  await nextTick()
  expect(page.find('.project-loading').exists()).toBe(false)
  const home = page.get('.home-page').element
  await page.get('.home').trigger('click')
  vi.mocked(api.post).mockRejectedValueOnce(Error('unavailable'))
  await expect(window.rtWorkspace!.open('fail')).rejects.toThrow('unavailable')
  expect(page.find('.project-loading').exists()).toBe(false)
  expect(page.get('.home-page').element).toBe(home)
})

it('directs Ctrl+J from the tab strip to the selected editor and leaves the home shortcut alone', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const toggle = vi.fn()
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  editor.addEventListener('rt:toggle-jobs', toggle)
  await page.get('.current [role=tab]').trigger('keydown',{key:'j',ctrlKey:true})
  expect(toggle).toHaveBeenCalledOnce()
  await page.get('.home').trigger('click')
  await page.get('.home').trigger('keydown',{key:'j',ctrlKey:true})
  expect(toggle).toHaveBeenCalledOnce()
})

it('dismisses pending opens on navigation and never steals focus when a slow response arrives', async () => {
  const page = shell()
  let done!: (x: unknown) => void
  vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { done = resolve }))
  const pending = window.rtWorkspace!.open('slow')
  await nextTick()
  expect(page.get('.slot.current').text()).toContain('slow')
  await page.get('.home').trigger('click')
  expect(page.find('.project-loading').exists()).toBe(false)
  done(session('slow'))
  await pending
  expect(page.get('.home').attributes('aria-selected')).toBe('true')
  expect(page.get('iframe').isVisible()).toBe(false)
})

it('sends release coordinates to the native bridge and routes a drop on a sibling to that peer only', async () => {
  const open_workspace = vi.fn().mockResolvedValue(false)
  const workspace_drop_target = vi.fn().mockResolvedValueOnce('').mockResolvedValue('other')
  window.pywebview = {api:{open_workspace,workspace_drop_target}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  editor.rtFlush = () => false
  const {from,group} = channel.postMessage.mock.calls.at(-1)![0]
  const peer = 'e'.repeat(32)
  channel.send({kind:'tabs',from:peer,group,nativeId:'other',tabs:[]})
  const drag = async () => {
    await page.get('.current').trigger('dragstart')
    await page.get('.current').trigger('dragend',{clientY:120,screenX:-1220,screenY:0})
    await flushPromises()
  }
  await drag()
  expect(open_workspace).toHaveBeenCalledWith(expect.any(String),-1220,0)
  await drag()
  expect(open_workspace).toHaveBeenCalledTimes(1)
  const request = channel.postMessage.mock.calls.at(-1)![0]
  expect(request).toMatchObject({kind:'merge',from,to:peer,group})
  channel.send({kind:'ready',from:'d'.repeat(32),key:request.key,to:from})
  expect(vi.mocked(api.post).mock.calls.some(([url])=>url.endsWith('/transfer'))).toBe(false)
  channel.send({kind:'ready',from:peer,key:request.key,to:from})
  await flushPromises()
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'offer',to:peer})
  vi.mocked(api.get).mockResolvedValueOnce({status:'committed'})
  channel.send({kind:'done',from:peer,to:from,key:request.key,group})
  await flushPromises()
  expect(page.find('iframe').exists()).toBe(false)
  expect(window.close).not.toHaveBeenCalled()
})

it('accepts a merge into a secondary window and auto closes only after its final tab closes', async () => {
  const id = 'a'.repeat(32), from = 'b'.repeat(32)
  sessionStorage.setItem('rt.workspace.group',JSON.stringify({id,group:'team',primary:from}))
  sessionStorage.setItem('rt.workspace.layout',JSON.stringify([{...session('a'),path:'/overview',selected:true}]))
  const page = shell()
  await flushPromises()
  channel.send({kind:'merge',key:'test',from,to:id,group:'other'})
  expect(channel.postMessage.mock.calls.at(-1)![0].kind).not.toBe('ready')
  channel.send({kind:'tabs',from,group:'team',tabs:[session('b')]})
  channel.send({kind:'merge',key:'test',from,to:id,group:'team'})
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'ready',to:from})
  vi.mocked(api.post).mockResolvedValueOnce({view:JSON.stringify({path:'/strings',drafts:{}}),
    project_id:'b-id',generation:1}).mockResolvedValueOnce(session('b'))
  channel.send({kind:'offer',key:'test',from,to:id,group:'team',token:'private',transfer_id:'tx'})
  await flushPromises()
  expect(page.findAll('iframe')).toHaveLength(2)
  await window.rtWorkspace!.close()
  expect(window.close).not.toHaveBeenCalled()
  await window.rtWorkspace!.close()
  expect(window.close).toHaveBeenCalledOnce()
})

it('shows loading during popup negotiation and closes a cancelled empty popup', async () => {
  history.replaceState(null,'','/#transfer=receive')
  const page = shell()
  expect(page.find('.project-loading').exists()).toBe(true)
  const to = channel.postMessage.mock.calls[0][0].from
  channel.send({kind:'cancel',to,key:'receive'})
  await flushPromises()
  expect(window.close).toHaveBeenCalledOnce()
})

it('cancels the loading tab with Ctrl+W without closing the previous editor',async () => {
  const page = shell()
  await window.rtWorkspace!.open('previous')
  const editor = page.get('iframe').element
  let done!: (x:unknown) => void
  vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { done = resolve }))
  const pending = window.rtWorkspace!.open('slow')
  await nextTick()
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'w',ctrlKey:true}))
  await nextTick()
  expect(page.get('.current').text()).toContain('previous')
  expect(api.del).not.toHaveBeenCalled()
  done(session('slow'))
  await pending
  expect(api.del).toHaveBeenCalledWith('/api/sessions/slow-tab')
  expect(page.get('iframe').element).toBe(editor)
})

it('restores a secondary window with no saved selection to its first editor',async () => {
  sessionStorage.setItem('rt.workspace.group',JSON.stringify({group:'team',primary:'host'}))
  sessionStorage.setItem('rt.workspace.layout',JSON.stringify([{...session('a'),path:'/overview',selected:false}]))
  const page = shell()
  await flushPromises()
  expect(page.get('.current').text()).toContain('a')
  expect(window.close).not.toHaveBeenCalled()
})

it('recovers from a missing editor ready event by exposing the embedded retry screen',async () => {
  vi.useFakeTimers()
  const page = shell()
  await window.rtWorkspace!.open('a')
  await nextTick()
  expect(page.find('.project-loading').exists()).toBe(true)
  await vi.advanceTimersByTimeAsync(16001)
  expect(page.find('.project-loading').exists()).toBe(false)
  expect(page.get('iframe').isVisible()).toBe(true)
})

it('uses a signed browser popup position, then merges over a refreshed peer strip', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  editor.rtFlush = () => false
  const popup = vi.spyOn(window,'open').mockReturnValue(null)
  const {from,group} = channel.postMessage.mock.calls.at(-1)![0]
  const peer = 'e'.repeat(32)
  await page.get('.current').trigger('dragstart')
  await page.get('.current').trigger('dragend',{clientY:130,screenX:-100,screenY:200})
  expect(popup).toHaveBeenCalledWith(expect.any(String),'_blank',expect.stringContaining('left=-100,top=200'))
  await page.get('.current').trigger('dragstart')
  channel.send({kind:'tabs',from:peer,group,tabs:[],strip:{left:-200,top:190,width:900,height:38}})
  await page.get('.current').trigger('dragend',{clientY:130,screenX:-100,screenY:200})
  await flushPromises()
  expect(popup).toHaveBeenCalledOnce()
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'merge',from,to:peer})
})

it.each([false,true])('persists before native creation and handles early ready, dragged=%s',async dragged => {
  const peer = 'c'.repeat(32)
  let resolve!: () => void
  window.rtPersist = vi.fn(() => new Promise<void>(done => { resolve = done }))
  const open_workspace = vi.fn(async (key:string) => {
    channel.send({kind:'ready',from:peer,key})
    return true
  })
  window.pywebview = {api:{open_workspace}} as any
  const page = shell()
  await window.rtWorkspace!.open('a')
  const editor = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  editor.rtFlush = () => false
  if (dragged) {
    await page.get('.current').trigger('dragstart')
    await page.get('.current').trigger('dragend',{clientY:110,screenX:220,screenY:-330})
  } else await page.get('.current [role=tab]').trigger('keydown',{key:'m',ctrlKey:true,shiftKey:true})
  expect(open_workspace).not.toHaveBeenCalled()
  resolve()
  await flushPromises()
  const [key] = open_workspace.mock.calls[0]
  expect(open_workspace).toHaveBeenCalledWith(key,...(dragged ? [220,-330] : []))
  expect(channel.postMessage.mock.calls.at(-1)![0]).toMatchObject({kind:'offer',key,to:peer})
  expect((page.get('iframe').element as HTMLIFrameElement).contentWindow === editor).toBe(true)
})

it('维护只关闭经确认的目标项目，并保护草稿和其他标签', async () => {
  const page = shell()
  const host = window.rtWorkspace!
  await host.open('a')
  await host.open('b')
  await nextTick()
  const [a, b] = page.findAll('iframe').map(el => (el.element as HTMLIFrameElement).contentWindow!)
  const save = vi.fn().mockResolvedValue(undefined)
  a.rtPersist = save
  a.rtFlush = () => true
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  expect(await host.prepareMaintenance!('c')).toBe(true)
  vi.mocked(api.get).mockResolvedValueOnce({available:false,reason:'open'})
    .mockResolvedValueOnce({available:false,reason:'busy'}).mockResolvedValueOnce({available:true})
  expect(await host.prepareMaintenance!('c','c-id',3)).toBe(false)
  expect(api.get).toHaveBeenLastCalledWith('/api/projects/c-id/maintenance?generation=3')
  expect(await host.prepareMaintenance!('c','c-id',3)).toBe(false)
  expect(await host.prepareMaintenance!('a','a-id',2)).toBe(false)
  expect(await host.prepareMaintenance!('a','a-id',1)).toBe(false)
  expect(api.del).not.toHaveBeenCalled()
  confirm.mockReturnValue(true)
  expect(await host.prepareMaintenance!('a','a-id',1)).toBe(true)
  expect(save).toHaveBeenCalled()
  expect(api.del).toHaveBeenCalledWith('/api/sessions/a-tab')
  expect(page.findAll('iframe')).toHaveLength(1)
  expect(b.rtPageVisible).toBe(true)
  await page.get('.home').trigger('click')
  expect(b.rtPageVisible).toBe(false)
})

it('只向当前项目和正确代次转发活动，重连重算进度与清理过期角标', async () => {
  const page = shell()
  await window.rtWorkspace!.open('a')
  await nextTick()
  const frame = (page.get('iframe').element as HTMLIFrameElement).contentWindow!
  const spy = vi.fn()
  frame.addEventListener('rt:activity', spy)
  const deliver = (generation:number) => window.dispatchEvent(new CustomEvent('rt:activity',
    {detail:{project_id:'a-id',generation}}))
  deliver(2)
  deliver(1)
  expect(spy).toHaveBeenCalledOnce()
  window.rtStreamOnline = true
  window.dispatchEvent(new Event('rt:stream-state'))
  expect(frame.rtStreamOnline).toBe(true)
  delete window.rtStreamOnline
  window.dispatchEvent(new CustomEvent('rt:job-counts',{detail:{changed:new Set(),records:[{id:'one',project_id:'a-id',generation:1,progress:.8}]}}))
  await nextTick()
  expect(page.get('.slot').text()).toContain('80%')
  window.dispatchEvent(new CustomEvent('rt:job-counts',{detail:{changed:new Set(),records:[]}}))
  await nextTick()
  expect(page.get('.slot').text()).not.toContain('%')
})
