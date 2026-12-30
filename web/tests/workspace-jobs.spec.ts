import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { api } from '../src/api/client'
import { TASKS_SEEN_KEY, useJobsStore } from '../src/stores/jobs'

const scope = vi.hoisted(() => ({ id: 'a' }))
vi.mock('../src/workspace', () => ({
  get projectId() { return scope.id },
  scopedUrl: (url: string) => url,
}))
vi.mock('../src/api/client', () => ({ api: { get: vi.fn(), post: vi.fn() } }))

class Events extends EventTarget {
  close() {}
  send(kind: string, data: object) {
    this.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }))
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.useFakeTimers()
  vi.stubGlobal('EventSource', Events)
  vi.stubGlobal('rtWorkspace', {})
  scope.id = 'a'
})
afterEach(() => {
  localStorage.clear()
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

function page(id: string, status = 'succeeded', seq = 3) {
  return { id, snapshot: { id, kind: 'test', label: id, status, stage: '', progress: .4,
    project_id: 'a', generation: 1, last_seq: seq, question: null, activity_version: 4,
    stage_id: 'verify', stage_revision: 2, unit: 'files', completed: 2, total: 5, overall: .4 },
    logs: [{ seq: 2, text: '完成' }], next_seq: seq, gap: false, more: false, activity: null }
}

it('历史翻页遇到新插入的记录按 ID 去重，过期错误不覆盖新结果，详情保留只读身份', async () => {
  const store = useJobsStore()
  const get = vi.mocked(api.get)
  const initial = Array.from({ length: 50 }, (_, i) => page('j' + i).snapshot)
  const old = { ...page('old', 'failed').snapshot, history_only: true }
  get.mockResolvedValueOnce(initial).mockResolvedValueOnce([initial[49], old])
  await store.loadHistory()
  expect(store.historyMore).toBe(true)
  await store.loadHistory(true)
  expect(get).toHaveBeenLastCalledWith('/api/jobs?limit=50&offset=50')
  expect(store.history).toHaveLength(51)
  expect(store.historyMore).toBe(false)
  store.track('old', store.history.at(-1))
  expect(store.jobs.get('old')?.history_only).toBe(true)
  let fail!: () => void
  get.mockImplementationOnce(() => new Promise((_, reject) => { fail = () => reject(new Error()) }))
    .mockResolvedValueOnce([old])
  const stale = store.loadHistory()
  await store.loadHistory()
  fail()
  await stale
  expect(store.historyFailed).toBe(false)
  expect(store.historyLoading).toBe(false)
  expect(store.history).toEqual([old])
})

it('工作区慢批不阻塞第 17 个任务，完成后停止补查', async () => {
  const store = useJobsStore()
  const get = vi.mocked(api.get)
  let resolve!: (v: unknown) => void
  get.mockImplementationOnce(() => new Promise(r => { resolve = r }))
    .mockResolvedValueOnce([page('j16')])
  for (let i = 0; i < 17; ++i) store.track('j' + i, undefined, false)
  await vi.advanceTimersByTimeAsync(1500)
  expect(store.channels.size).toBe(0)
  expect(get).toHaveBeenCalledTimes(2)
  expect(store.jobs.get('j16')?.status).toBe('succeeded')
  expect(get.mock.calls[0][0]).toContain('/api/jobs/events/replay?cursor=j0:0,j1:0')
  resolve(Array.from({ length: 16 }, (_, i) => page('j' + i)))
  await vi.advanceTimersByTimeAsync(3000)
  expect(get).toHaveBeenCalledTimes(2)
  expect(store.activeJobs).toHaveLength(0)
  expect(store.jobs.get('j16')).toMatchObject({ progress: 1, logsComplete: true })
})

it('窗口在线时仅按通知补查，瞬时快照不触发请求，旧版本和终态后活动无效', async () => {
  const store = useJobsStore()
  const get = vi.mocked(api.get).mockResolvedValueOnce([page('j', 'running')])
  store.streamState(true)
  store.track('j', { kind:'test' })
  await vi.advanceTimersByTimeAsync(5000)
  expect(get).toHaveBeenCalledTimes(1)
  const activity = { job_id:'j', request_id:'r', attempt:1, seq:1, kind:'thinking' as const,
    label:'思考', text:'new', started_at:0, version:7 }
  store.activity(activity)
  store.activity({...activity, version:6, text:'old'})
  expect(store.jobs.get('j')?.activity?.text).toBe('new')
  store.activity({...activity, version:8, kind:'clear'})
  expect(store.jobs.get('j')?.activity).toBeNull()
  get.mockResolvedValueOnce([page('j','succeeded',8)])
  store.invalidate('j')
  store.invalidate('j')
  await vi.advanceTimersByTimeAsync(100)
  store.activity({...activity, version:9})
  expect(store.activeJobs).toHaveLength(0)
  expect(store.jobs.get('j')?.activity).toBeNull()
  expect(get).toHaveBeenCalledTimes(2)
})

it('自动刷新合并新任务而保留已展开的历史', async () => {
  const store = useJobsStore()
  const get = vi.mocked(api.get)
  const list = Array.from({length:56}, (_,i) => page('old'+i).snapshot)
  get.mockResolvedValueOnce(list.slice(0,50)).mockResolvedValueOnce(list.slice(50))
     .mockResolvedValueOnce([page('new').snapshot, ...list.slice(0,49)])
  await store.loadHistory()
  await store.loadHistory(true)
  await store.refreshHistory()
  expect(store.history.map(r => r.id)).toEqual(['new', ...list.map(r => r.id)])
  expect(store.historyOffset).toBe(57)
})

it('历史刷新跨过整页新任务仍衔接原来展开的记录', async () => {
  const store = useJobsStore()
  const old = Array.from({length:56}, (_,i) => page('old'+i).snapshot)
  const fresh = Array.from({length:63}, (_,i) => page('new'+i).snapshot)
  vi.mocked(api.get).mockResolvedValueOnce(old.slice(0,50)).mockResolvedValueOnce(old.slice(50))
    .mockResolvedValueOnce(fresh.slice(0,50)).mockResolvedValueOnce([...fresh.slice(50),...old.slice(0,37)])
  await store.loadHistory()
  await store.loadHistory(true)
  await store.refreshHistory()
  expect(store.history.map(r=>r.id)).toEqual([...fresh,...old].map(r=>r.id))
  expect(store.historyOffset).toBe(119)
})

it('恢复取全活跃分页并以服务端快照为准清除断线期间已结束的任务进度', async () => {
  const store = useJobsStore()
  store.track('expired',undefined,false)
  const live = Array.from({length:51}, (_,i) => page('job'+i,'running').snapshot)
  vi.mocked(api.get).mockResolvedValueOnce(live.slice(0,50)).mockResolvedValueOnce(live.slice(50))
  const progress = vi.fn()
  window.addEventListener('rt:job-counts', progress, {once:true})
  await store.restore()
  expect(store.jobs.has('job50')).toBe(true)
  expect(progress.mock.calls[0][0].detail.records.map((r:{id:string})=>r.id)).toEqual(live.map(r=>r.id))
})

it('分页日志与快照水位分离，缺口后不恢复旧问题或旧活动', async () => {
  const store = useJobsStore()
  const get = vi.mocked(api.get)
  get.mockResolvedValueOnce([{ ...page('j', 'running', 70), gap: true, more: true, next_seq: 65,
    activity: { kind: 'waiting', version: 4, request_id: 'r', seq: 90 } }])
  let finish!: (v: unknown) => void
  get.mockImplementationOnce(() => new Promise(r => { finish = r }))
  store.track('j', { status: 'waiting_input', question: { question_id: 'old', type: 'q', payload: {} } })
  await vi.advanceTimersByTimeAsync(500)
  const view = store.jobs.get('j')!
  expect(view).toMatchObject({ question: null, status: 'running', lastSeq: 65, last_seq: 70,
    stage_id: 'verify', total: 5, completed: 2, activity: { version: 4 } })
  expect(view.logs[0]).toContain('清理')
  expect(get.mock.calls[1][0]).toContain('cursor=j:65')
  finish([{ ...page('j', 'failed', 71), logs: [{ seq: 65, text: '旧' }, { seq: 66, text: '新' }] }])
  await vi.advanceTimersByTimeAsync(500)
  expect(view).toMatchObject({ status: 'failed', logsComplete: true, activity: null, lastSeq: 71 })
  expect(view.logs.slice(1)).toEqual(['完成', '新'])
  expect(store.failedInView.map(v => v.id)).toEqual(['j'])
})

it('切换任务实例后忽略迟到的分页响应，失败可手动重连', async () => {
  const store = useJobsStore()
  let resolve!: (v: unknown) => void
  vi.mocked(api.get).mockImplementationOnce(() => new Promise(r => { resolve = r }))
    .mockRejectedValue(new Error('offline'))
  store.track('j', { kind: 'test' })
  await vi.advanceTimersByTimeAsync(10)
  store.dismiss('j')
  store.track('j', { kind: 'test' })
  resolve([page('j')])
  await vi.advanceTimersByTimeAsync(30000)
  expect(store.jobs.get('j')).toMatchObject({ sseFailed: true, status: 'running', logs: [] })
  vi.mocked(api.get).mockResolvedValueOnce([page('j')])
  store.retry('j')
  await vi.advanceTimersByTimeAsync(100)
  expect(store.jobs.get('j')).toMatchObject({ status: 'succeeded', sseFailed: false })
})

it('项目和主页的已读时间互不覆盖', async () => {
  const store = useJobsStore()
  vi.mocked(api.get).mockResolvedValue([{ status: 'failed', created_at: '2020-01-01' }])
  await store.loadHistory()
  store.markTasksSeen()
  expect(store.unreadFailedCount()).toBe(0)
  scope.id = 'b'
  expect(store.unreadFailedCount()).toBe(1)
  store.markTasksSeen()
  expect(localStorage.getItem(TASKS_SEEN_KEY)).toBeNull()
  scope.id = ''
  expect(store.unreadFailedCount()).toBe(1)
})

it('旧 SSE 的 gap 补查快照，合并后续日志并拒绝乱序进度和活动', async () => {
  vi.stubGlobal('rtWorkspace', undefined)
  scope.id = ''
  const store = useJobsStore()
  vi.mocked(api.get).mockResolvedValueOnce(page('j', 'running', 9).snapshot)
  store.track('j', { kind: 'test' })
  const stream = store.channels.get('j') as unknown as Events
  stream.send('gap', { seq: 3, text: '清理', last_seq: 9 })
  stream.send('log', { seq: 4, text: '旧记录' })
  stream.send('question', { seq: 5, question_id: 'old' })
  expect(store.waitingJobs).toHaveLength(0)
  await vi.advanceTimersByTimeAsync(1)
  stream.send('progress', { seq: 10, value: .9, stage_revision: 1 })
  stream.send('activity', { version: 3, kind: 'waiting' })
  expect(store.jobs.get('j')).toMatchObject({ status: 'running', progress: .4, question: null,
    stage_revision: 2, activity: null, logs: ['清理', '旧记录'] })
  stream.send('status', { seq: 11, status: 'succeeded' })
  expect(store.channels.size).toBe(0)
})

it('没有变化的轮询保留审查问题，销毁时停止定时器', async () => {
  const store = useJobsStore()
  const question = { question_id: 'q', type: 'confirm', payload: { count: 2 } }
  store.track('j', { status: 'waiting_input', question, last_seq: 9 })
  const get = vi.mocked(api.get).mockResolvedValue([{ id: 'j', snapshot: {
    id: 'j', status: 'waiting_input', last_seq: 9,
  }, logs: [], next_seq: 9 }])
  await vi.advanceTimersByTimeAsync(20)
  expect(store.waitingJobs[0].question).toEqual(question)
  store.$dispose()
  await vi.advanceTimersByTimeAsync(3000)
  expect(get).toHaveBeenCalledTimes(1)
})
