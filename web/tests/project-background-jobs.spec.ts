import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia } from 'pinia'
import { h } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { NDialogProvider, NMessageProvider } from 'naive-ui'
import AppInner from '../src/AppInner.vue'
import OverviewPage from '../src/pages/OverviewPage.vue'
import { api } from '../src/api/client'
import { useJobsStore, type JobRecord } from '../src/stores/jobs'

const frame = vi.hoisted(() => ({ project: '' }))
vi.mock('../src/workspace', async original => ({
  ...await original<typeof import('../src/workspace')>(),
  get projectId() { return frame.project },
}))

class Stream extends EventTarget {
  static all: Stream[] = []
  constructor(public url: string) { super(); Stream.all.push(this) }
  close() {}
  send(kind: string, data: object) {
    this.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }))
  }
}

enableAutoUnmount(afterEach)
beforeEach(() => {
  vi.useFakeTimers()
  frame.project = ''
  Stream.all = []
  vi.stubGlobal('EventSource', Stream)
  vi.stubGlobal('rtWorkspace', { home: vi.fn(), open: vi.fn() })
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ version: 'test' }))))
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
  document.body.replaceChildren()
  localStorage.clear()
})

function record(id: string, kind = 'project.create'): JobRecord {
  return { id, kind, label: '任务 ' + id, status: 'running', last_seq: 1, progress: .2, stage: '',
    question: null, payload: { name: 'demo' }, result: null, error: null,
    project_id: kind === 'project.create' ? '' : 'target', generation: 1 }
}
function ask(job: JobRecord, id: string) {
  job.status = 'waiting_input'
  job.last_seq!++
  job.question = { question_id: id, type: 'confirm', payload: { title: '问题 ' + id, body: '请核对' } }
  return job
}
function finish(job: JobRecord, status = 'failed') {
  job.status = status
  job.last_seq!++
  job.question = null
  if (status === 'failed') job.error = '失败原因 ' + job.id
}
function summary(job: JobRecord) {
  const detail = { job_id: job.id, kind: job.kind, project_id: job.project_id, generation: 1,
    event: job.question ? 'question' : 'status', status: job.status, seq: job.last_seq }
  if (frame.project) window.dispatchEvent(new CustomEvent('rt:job-summary', { detail }))
  else Stream.all.find(s => s.url === '/api/events?workspace=true')!.send('job', detail)
}
const modal = () => document.querySelector<HTMLElement>('.n-modal .job-dialog__body')
async function background(next = false) {
  document.querySelector<HTMLElement>('.n-modal .n-base-close')!.click()
  await flushPromises()
  if (!next) expect(modal()).toBeNull()
}
async function cycle(ms = 400) {
  await vi.advanceTimersByTimeAsync(ms)
  await flushPromises()
}

async function start(records: JobRecord[] = [], recent?: Promise<JobRecord[]>) {
  const pinia = createPinia()
  const path = frame.project ? '/overview' : '/projects'
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path, component: recent ? OverviewPage : { template: '<main>正在编辑</main>' } },
  ] })
  await router.push(path)
  const scoped = () => records.filter(r => !frame.project || r.project_id === frame.project)
  const active = () => scoped().filter(r => ['running', 'waiting_input'].includes(r.status))
  const history = vi.fn(() => structuredClone(scoped()))
  vi.spyOn(api, 'get').mockImplementation(async url => {
    if (url === '/api/session') return { current_project: frame.project, stats: {}, active_jobs: active() }
    if (url === '/api/preferences') return { completed: true, values: { auto_check: false } }
    if (url === '/api/updates/changelog-shown') return { version: 'test' }
    if (url === '/api/jobs?active=1') return structuredClone(active())
    if (url === '/api/jobs?limit=5') return recent ?? []
    if (url === '/api/current/embedded/review/count') return { counts: {}, scanning: false }
    if (url === '/api/current/names/review/count') return { occurrence_check: 0, conflict: 0 }
    if (url === '/api/jobs?limit=50') return history()
    if (url.startsWith('/api/jobs/events/replay?cursor=')) {
      return url.split('=')[1].split(',').flatMap(pair => {
        const job = scoped().find(r => r.id === pair.split(':')[0])
        return job ? [{ id: job.id, snapshot: structuredClone(job), logs: [],
          next_seq: job.last_seq, more: false, gap: false, activity: null }] : []
      })
    }
    return []
  })
  const post = vi.spyOn(api, 'post').mockResolvedValue({})
  // 模拟用户已打开另一个项目，主页仍挂载但隐藏。真实 NModal 必须能在顶层处理。
  const host = document.createElement('div')
  host.hidden = !frame.project
  document.body.append(host)
  mount({ render: () => h(NMessageProvider, null, {
    default: () => h(NDialogProvider, null, { default: () => h(AppInner) }),
  }) }, { attachTo: host, global: { plugins: [pinia, router] } })
  await flushPromises()
  await cycle(2)
  return { store: useJobsStore(pinia), records, post, history, host }
}

it.each(['project.create', 'project.update'])('%s 收起后每个新问题只在顶层弹一次，失败关闭后保留历史', async kind => {
  const { records, store, post, host, history } = await start()
  const job = record('a', kind)
  records.push(job)
  store.track(job.id)
  await cycle(2)
  await background()
  ask(job, 'one')
  summary(job)
  await cycle()
  expect(modal()?.textContent).toContain('问题 one')
  expect(host.contains(modal())).toBe(false)
  await background()
  summary(job)
  await cycle()
  expect(modal()).toBeNull()
  ask(job, 'two')
  await cycle()
  expect(modal()?.textContent).toContain('问题 two')
  const confirm = Array.from(modal()!.querySelectorAll('button')).find(b => b.textContent?.trim() === '确认')!
  confirm.click()
  confirm.click()
  await flushPromises()
  confirm.click() // 已成功提交，服务端 answered 事件尚未抵达。
  expect(post).toHaveBeenCalledExactlyOnceWith('/api/jobs/a/answer', { question_id: 'two', answer: { ok: true } })
  job.status = 'running'
  job.question = null
  job.last_seq!++
  await cycle()
  await background()
  finish(job)
  summary(job)
  await cycle()
  expect(modal()?.textContent).toContain('失败原因 a')
  await background()
  summary(job)
  await cycle()
  expect(modal()).toBeNull()
  expect(history).toHaveBeenCalledTimes(1)
  expect(store.history[0]).toMatchObject({ id: 'a', status: 'failed', error: job.error })
  expect(window.rtWorkspace?.open).not.toHaveBeenCalled()
  expect(window.rtWorkspace?.home).not.toHaveBeenCalled()
})

it('恢复时依次弹出建项和更新问题，普通任务保持后台，已收起的问题不再弹出', async () => {
  const a = ask(record('a'), 'first')
  const b = ask(record('b', 'project.update'), 'second')
  const c = ask(record('c', 'embedded.scan'), 'other')
  const { store } = await start([a, b, c])
  expect(modal()?.textContent).toContain('问题 first')
  await background(true)
  expect(modal()?.textContent).toContain('问题 second')
  await background()
  await store.restore()
  await cycle()
  expect(modal()).toBeNull()
  expect(store.waitingJobs).toHaveLength(3)
})

it('快速失败早于活跃列表恢复，按摘要补取持久终态，历史查看不重复提醒', async () => {
  const { records, store, post } = await start()
  const job = record('quick', 'project.update')
  finish(job)
  records.push(job)
  summary(job)
  await cycle()
  expect(modal()?.textContent).toContain('失败原因 quick')
  await background()
  store.track(job.id, job)
  await cycle()
  await background()
  await cycle()
  expect(modal()).toBeNull()
  expect(post).not.toHaveBeenCalled()
})

it.each(['', 'target'])('主页和项目各自刷新终态历史，重复摘要不重复请求 [%s]', async project => {
  frame.project = project
  const { records, store, history } = await start()
  const job = record('translate', 'texts.translate-all.ui')
  records.push(job)
  finish(job, 'succeeded')
  summary(job)
  summary(job)
  await cycle()
  expect(history).toHaveBeenCalledTimes(1)
  expect(store.history[0]).toMatchObject({ id: 'translate', status: 'succeeded' })
  if (project) {
    const other = record('foreign', 'project.update')
    other.project_id = 'elsewhere'
    finish(other)
    summary(other)
    await cycle()
    expect(history).toHaveBeenCalledTimes(1)
  }
  expect(modal()).toBeNull()
})

it('单窗口 SSE 在进度框收起后收到问题和失败，无需应用摘要也能提示', async () => {
  vi.stubGlobal('rtWorkspace', undefined)
  const job = record('sse')
  const { store, history } = await start([job])
  const stream = Stream.all.find(s => s.url.includes('/jobs/sse/events'))!
  ask(job, 'sse-question')
  stream.send('question', { ...job.question, seq: job.last_seq })
  await flushPromises()
  expect(modal()?.textContent).toContain('问题 sse-question')
  await background()
  finish(job)
  stream.send('status', { status: job.status, error: job.error, seq: job.last_seq })
  await flushPromises()
  expect(modal()?.textContent).toContain('失败原因 sse')
  expect(history).toHaveBeenCalledTimes(1)
  expect(store.history[0].status).toBe('failed')
})

it('项目概览直接使用终态历史，较早的最近任务响应不能把已失败的任务改回运行中', async () => {
  frame.project = 'target'
  let resolve!: (rows: JobRecord[]) => void
  const recent = new Promise<JobRecord[]>(done => { resolve = done })
  const job = record('current', 'project.update')
  const stale = structuredClone(job)
  const { host, history } = await start([job], recent)
  finish(job)
  summary(job)
  await cycle()
  const row = () => host.querySelector('.job-row')?.textContent
  expect(row()).toContain('任务 current')
  expect(row()).toContain('失败')
  resolve([stale])
  await flushPromises()
  expect(row()).toContain('失败')
  expect(modal()).toBeNull()
  expect(history).toHaveBeenCalledTimes(1)
  expect(vi.mocked(api.get).mock.calls.filter(([url]) => url === '/api/jobs?limit=5')).toHaveLength(1)
})

it('任务摘要漏发时依靠回放终态刷新，旧摘要或非建项失败不会弹窗或重复拉取', async () => {
  const job = record('local', 'texts.translate-all.ui')
  const { store, history } = await start([job])
  finish(job)
  await cycle()
  expect(store.history[0].error).toBe(job.error)
  summary(job)
  await cycle()
  expect(modal()).toBeNull()
  expect(history).toHaveBeenCalledTimes(1)
})

it('同一批回放的多个终态合并刷新，弹窗不复活已回答的排队问题', async () => {
  const a = ask(record('a'), 'first')
  const b = ask(record('b', 'project.update'), 'second')
  const { store, history } = await start([a, b])
  finish(a, 'cancelled')
  finish(b, 'succeeded')
  await cycle()
  expect(history).toHaveBeenCalledTimes(1)
  expect(store.history.map(r => r.status)).toEqual(['cancelled', 'succeeded'])
  await background()
  expect(modal()).toBeNull()
})

it('确认请求失败允许手工再答，不对后续问题复用上次提交状态', async () => {
  const job = ask(record('retry'), 'first')
  const { post } = await start([job])
  post.mockRejectedValueOnce(new Error('offline'))
  const confirm = () => Array.from(modal()!.querySelectorAll('button')).find(b => b.textContent?.trim() === '确认')!.click()
  confirm()
  await flushPromises()
  confirm()
  await flushPromises()
  ask(job, 'second')
  await cycle()
  confirm()
  await flushPromises()
  expect(post.mock.calls.map(([, data]) => (data as { question_id: string }).question_id))
    .toEqual(['first', 'first', 'second'])
})

it('窗口流握手、按需订阅、断线期间任务和恢复后的终态重新对齐', async () => {
  const put = vi.spyOn(api,'put').mockResolvedValue({})
  const a = record('stream-a','custom')
  const {store, records} = await start([a])
  const es = Stream.all[0]
  es.send('stream',{stream:'first'})
  await cycle()
  expect(put).toHaveBeenCalledWith('/api/events/subscriptions',
    expect.objectContaining({stream:'first',ids:['stream-a']}))
  es.send('activity',{job_id:a.id,kind:'thinking',version:4,text:'piece'})
  expect(store.jobs.get(a.id)?.activity?.text).toBe('piece')
  const queries = vi.mocked(api.get).mock.calls.length
  await cycle(5000)
  expect(vi.mocked(api.get).mock.calls.length).toBe(queries)
  es.dispatchEvent(new Event('error'))
  finish(a,'succeeded')
  const b = record('stream-b','custom')
  records.unshift(b)
  es.send('stream',{stream:'second'})
  await cycle()
  expect(store.activeJobs.map(j=>j.id)).toEqual([b.id])
  expect(store.jobs.get(a.id)?.activity).toBeNull()
  window.rtPageVisible = false
  window.dispatchEvent(new Event('rt:visibility'))
  await cycle()
  expect(put).toHaveBeenLastCalledWith('/api/events/subscriptions', expect.objectContaining({ids:[]}))
  window.rtPageVisible = true
  window.dispatchEvent(new Event('rt:visibility'))
  await cycle()
  expect(put).toHaveBeenLastCalledWith('/api/events/subscriptions', expect.objectContaining({ids:[b.id]}))
  es.send('gap',{})
  await cycle()
  expect(store.activeJobs).toHaveLength(1)
  delete window.rtStreamOnline
  delete window.rtPageVisible
})

it('首次握手补齐初始查询后启动的外部任务', async () => {
  const {store, records} = await start()
  records.push(record('between','custom'))
  vi.spyOn(api,'put').mockResolvedValue({})
  Stream.all[0].send('stream',{stream:'initial'})
  await cycle()
  expect(store.activeJobs.map(j=>j.id)).toEqual(['between'])
  delete window.rtStreamOnline
})

it('在窗口离线期间打开的项目能够接管外部任务', async () => {
  frame.project = 'target'
  vi.stubGlobal('rtStreamOnline',false)
  const {store, records} = await start()
  records.push(record('later','custom'))
  await cycle(2600)
  expect(store.activeJobs.map(j=>j.id)).toEqual(['later'])
})

it('同源推送连接占满时给普通请求留出通道，额度释放后恢复窗口流', async () => {
  let available = false
  const locks = vi.fn((_key:string, _options:unknown, f:(lock:object|null) => unknown) =>
    Promise.resolve(f(available ? {} : null)))
  const old = Object.getOwnPropertyDescriptor(navigator, 'locks')
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:locks}})
  try {
    const { store, records } = await start()
    expect(Stream.all).toHaveLength(0)
    expect(locks).toHaveBeenCalledTimes(4)
    records.push(record('remote','custom'))
    await cycle(2600)
    expect(store.activeJobs[0]?.id).toBe('remote')
    available = true
    await cycle(2500)
    expect(Stream.all).toHaveLength(1)
    vi.spyOn(api,'put').mockResolvedValue({})
    Stream.all[0].send('stream',{stream:'renew'})
    await cycle()
    expect(window.rtStreamOnline).toBe(true)
  } finally {
    if (old) Object.defineProperty(navigator,'locks',old)
    else Reflect.deleteProperty(navigator,'locks')
    delete window.rtStreamOnline
  }
})
