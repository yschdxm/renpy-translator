import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useSessionStore } from '../src/stores/session'
import { useProjectsStore } from '../src/stores/projects'
import { useUploadsStore } from '../src/stores/uploads'
import { TASKS_SEEN_KEY, useJobsStore } from '../src/stores/jobs'
import { ApiError, api } from '../src/api/client'

class FakeEventSource extends EventTarget {
  static instances: FakeEventSource[] = []
  url: string
  closed = false
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null

  constructor(url: string) {
    super()
    this.url = url
    FakeEventSource.instances.push(this)
  }

  close() {
    this.closed = true
  }

  emitOpen() {
    this.onopen?.()
  }

  emitError() {
    this.onerror?.()
  }

  emitEvent(kind: string, payload: unknown) {
    this.dispatchEvent(new MessageEvent(kind, {
      data: typeof payload === 'string' ? payload : JSON.stringify(payload),
    }))
  }
}

beforeEach(() => {
  setActivePinia(createPinia())
  FakeEventSource.instances = []
  vi.stubGlobal('EventSource', FakeEventSource)
  localStorage.clear()
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('stores/session', () => {
  it('无项目时读全局模型配置，打开后按实际翻译器判断', async () => {
    const state = useSessionStore()
    const data = { current_project: '', has_translator: false, model_configured: true, remote: true, stats: {} }
    vi.spyOn(api, 'get').mockResolvedValueOnce(data)
      .mockResolvedValueOnce({ ...data, current_project: 'sample' }).mockResolvedValueOnce(data)
    await state.refresh()
    expect(state.hasTranslator).toBe(true)
    expect(state.remote).toBe(true)
    const other = useSessionStore(createPinia())
    await other.refresh()
    expect(other.hasTranslator).toBe(false)
    expect(other.currentProject).toBe('sample')
    expect(state.currentProject).toBe('')
    await state.refresh()
    expect(state.hasTranslator).toBe(true)
  })

  it('progressText 按有内容的类别拼接并跳过零总量', () => {
    const store = useSessionStore()
    expect(store.progressText).toBe('')

    store.stats = { dialogue: { total: 10, translated: 4, untranslated: 6 } }
    expect(store.progressText).toBe('对话 4/10')

    store.stats = {
      dialogue: { total: 0, translated: 0, untranslated: 0 },
      ui: { total: 20, translated: 5, untranslated: 15 },
      names: { total: 3, translated: 3, untranslated: 0 },
    }
    expect(store.progressText).toBe('字符串 5/20 · 人物 3/3')

    store.stats = {
      dialogue: { total: 10, translated: 2, untranslated: 8 },
      ui: { total: 5, translated: 1, untranslated: 4 },
      names: { total: 2, translated: 2, untranslated: 0 },
    }
    expect(store.progressText).toBe('对话 2/10 · 字符串 1/5 · 人物 2/2')
  })

  it('refresh 更新当前文档，打开和关闭其他项目只通知工作区，未绑定时拒绝写入', async () => {
    const getSpy = vi.spyOn(api, 'get').mockResolvedValueOnce({
      current_project: 'demo',
      has_translator: true,
      stats: { dialogue: { total: 5, translated: 1, untranslated: 4 } },
      project_version: 'v1',
      project_update_needed: true,
    })
    const postSpy = vi.spyOn(api, 'post')
    const host = { open: vi.fn(), close: vi.fn(), home: vi.fn() }
    vi.stubGlobal('rtWorkspace', host)
    const store = useSessionStore()
    await store.refresh()
    expect(getSpy).toHaveBeenCalledWith('/api/session')
    expect(store).toMatchObject({
      currentProject: 'demo',
      hasTranslator: true,
      interruptedJobs: 0,
      projectVersion: 'v1',
      projectUpdateNeeded: true,
      loaded: true,
    })

    await store.open('beta')
    expect(host.open).toHaveBeenCalledWith('beta')
    await store.close()
    expect(host.close).toHaveBeenCalledOnce()
    expect(postSpy).not.toHaveBeenCalled()
    expect(store.currentProject).toBe('demo')
    expect(store.stats.dialogue?.translated).toBe(1)
    vi.unstubAllGlobals()
    await expect(store.open('beta')).rejects.toThrow()
    await expect(store.close()).rejects.toThrow()
  })
})

describe('stores/projects', () => {
  it('列表迟到不能把同名重建项目替换为旧身份', async () => {
    let finish!: () => void
    vi.spyOn(api, 'get')
      .mockReturnValueOnce(new Promise(resolve => {
        finish = () => resolve([{ name: 'same', project_id: 'old', generation: 1 }])
      }))
      .mockResolvedValueOnce([{ name: 'same', project_id: 'new', generation: 2 }])
    const store = useProjectsStore()
    const older = store.refresh()
    await store.refresh()
    finish()
    await older
    expect(store.list[0]).toMatchObject({ project_id: 'new', generation: 2 })
  })

  it('refresh 拉取项目列表并透传网络错误', async () => {
    const rows = [{ name: 'p1', game_dir: 'D:/g1', total_dialogues: 10, translated_dialogues: 2 }]
    vi.spyOn(api, 'get')
      .mockResolvedValueOnce(rows)
      .mockRejectedValueOnce(new Error('offline'))

    const store = useProjectsStore()
    await store.refresh()
    expect(store.list).toEqual(rows)
    await expect(store.refresh()).rejects.toThrow('offline')
    expect(store.list).toEqual(rows)
  })
})

describe('stores/uploads', () => {
  it('上传成功更新进度并自动退场，按操作编号只返回进行中任务', async () => {
    let resolveUpload!: (val: { job_id: string }) => void
    let reportProgress!: (pct: number, loaded?: number, total?: number) => void
    vi.spyOn(api, 'postFormProgress').mockImplementation((_url, _form, onProgress) => {
      reportProgress = onProgress
      return {
        promise: new Promise((resolve) => { resolveUpload = resolve }),
        abort: vi.fn(),
      }
    })

    const store = useUploadsStore()
    const promise = store.upload<{ job_id: string }>('create', '上传 game.zip', '/api/projects', new FormData(), 'a'.repeat(32))
    const active = store.active('a'.repeat(32))
    expect(active).toMatchObject({ kind: 'create', pct: 0, status: 'uploading', dialogOpen: true })
    expect(store.active('c'.repeat(32))).toBeNull()

    reportProgress(0, 512)
    expect(store.active('a'.repeat(32))?.transfer).toBe('(512 B)')
    reportProgress(0.65, 6656, 10240)
    expect(store.active('a'.repeat(32))?.transfer).toBe('(6.5/10 KiB)')
    expect(store.active('a'.repeat(32))?.pct).toBe(0.65)

    // 关闭表单对话框 -> 转入后台任务列表
    store.setDialogOpen('a'.repeat(32), false)
    expect(store.backgroundTasks).toHaveLength(1)
    store.openDialog(active!.id)
    expect(store.dialogTask?.id).toBe(active!.id)
    expect(store.backgroundTasks).toHaveLength(0)

    resolveUpload({ job_id: 'j1' })
    await expect(promise).resolves.toEqual({ job_id: 'j1' })
    expect(store.tasks.size).toBe(0)
  })

  it('上传失败在对话框打开时留场 8 秒后清理，关闭对话框时立即清理', async () => {
    vi.useFakeTimers()
    let reject1!: (e: unknown) => void
    let reject2!: (e: unknown) => void
    vi.spyOn(api, 'postFormProgress')
      .mockImplementationOnce(() => ({
        promise: new Promise((_res, rej) => { reject1 = rej }),
        abort: vi.fn(),
      }))
      .mockImplementationOnce(() => ({
        promise: new Promise((_res, rej) => { reject2 = rej }),
        abort: vi.fn(),
      }))

    const store = useUploadsStore()
    const p1 = store.upload('import', '导入 pkg.zip', '/api/import', new FormData(), 'c'.repeat(32))
    const t1 = store.active('c'.repeat(32))!
    reject1(new Error('磁盘已满'))
    await expect(p1).rejects.toThrow('磁盘已满')
    expect(store.tasks.get(t1.id)).toMatchObject({ status: 'failed', error: '磁盘已满' })
    expect(store.active('c'.repeat(32))).toBeNull()

    vi.advanceTimersByTime(8000)
    expect(store.tasks.has(t1.id)).toBe(false)

    // 对话框已关闭时失败 -> 立即清除
    const p2 = store.upload('update', '更新 v2.zip', '/api/update', new FormData(), 'b'.repeat(32))
    store.setDialogOpen('b'.repeat(32), false)
    reject2('非 Error 失败')
    await expect(p2).rejects.toBe('非 Error 失败')
    expect(store.tasks.size).toBe(0)
  })

  it('用户取消上传标记为 cancelled，关闭终态对话框即清除，不存在的 id 安全忽略', async () => {
    let rejectUpload!: (e: unknown) => void
    const abort = vi.fn(() => {
      rejectUpload(new ApiError(0, 'UPLOAD_CANCELLED', '上传已取消', ''))
    })
    vi.spyOn(api, 'postFormProgress').mockImplementationOnce(() => ({
      promise: new Promise((_res, rej) => { rejectUpload = rej }),
      abort,
    }))

    const store = useUploadsStore()
    const promise = store.upload('create', '上传 a.zip', '/api/projects', new FormData(), 'a'.repeat(32))
    const task = store.active('a'.repeat(32))!
    store.openDialog(task.id)
    store.cancel(task.id)
    expect(abort).toHaveBeenCalledTimes(1)
    await expect(promise).rejects.toMatchObject({ code: 'UPLOAD_CANCELLED' })
    expect(store.tasks.get(task.id)).toMatchObject({ status: 'cancelled', error: '已取消上传' })

    store.closeDialog()
    expect(store.tasks.has(task.id)).toBe(false)

    // 对不存在的 id 关闭/取消不抛错
    store.closeDialog()
    store.cancel('missing')
    store.setDialogOpen('c'.repeat(32), true)
    store.openDialog('missing')
  })

  it('进行中的全局上传对话框关闭后转入后台列表；8 秒定时器不误删新任务', async () => {
    vi.useFakeTimers()
    let resolveUpload!: (val: unknown) => void
    let rejectFailed!: (e: unknown) => void
    vi.spyOn(api, 'postFormProgress')
      .mockImplementationOnce(() => ({
        promise: new Promise((res) => { resolveUpload = res }),
        abort: vi.fn(),
      }))
      .mockImplementationOnce(() => ({
        promise: new Promise((_res, rej) => { rejectFailed = rej }),
        abort: vi.fn(),
      }))

    const store = useUploadsStore()
    const pActive = store.upload('create', '上传 big.zip', '/api/projects', new FormData(), 'a'.repeat(32))
    const active = store.active('a'.repeat(32))!
    store.openDialog(active.id)
    expect(store.dialogTask?.id).toBe(active.id)
    store.closeDialog()
    expect(store.tasks.has(active.id)).toBe(true)
    expect(store.backgroundTasks.map((t) => t.id)).toEqual([active.id])
    resolveUpload({ ok: true })
    await expect(pActive).resolves.toEqual({ ok: true })

    // 失败后手动通过全局对话框关闭再触发 8s 定时器，应保持无异常
    const pFail = store.upload('import', '导入 bad.zip', '/api/import', new FormData(), 'c'.repeat(32))
    const failTask = store.active('c'.repeat(32))!
    rejectFailed(new Error('bad zip'))
    await expect(pFail).rejects.toThrow('bad zip')
    store.openDialog(failTask.id)
    store.closeDialog()
    expect(store.tasks.has(failTask.id)).toBe(false)
    vi.advanceTimersByTime(8000)
    expect(store.tasks.size).toBe(0)
  })
})

describe('stores/jobs extended lifecycle and SSE', () => {
  it('loadHistory 保留旧列表、unreadFailedCount 统计未读失败中断并容忍 localStorage 异常', async () => {
    const tOld = '2026-01-01T00:00:00.000Z'
    const tNew = '2026-01-02T00:00:00.000Z'
    const rows = [
      { id: 'h1', kind: 'translate', label: 'A', status: 'failed', progress: 0.2, stage: '', payload: null, question: null, result: null, error: 'e', created_at: tOld },
      { id: 'h2', kind: 'translate', label: 'B', status: 'interrupted', progress: 0.5, stage: '', payload: null, question: null, result: null, error: null, created_at: tNew },
      { id: 'h3', kind: 'translate', label: 'C', status: 'succeeded', progress: 1, stage: '', payload: null, question: null, result: null, error: null, created_at: tNew },
    ]
    vi.spyOn(api, 'get')
      .mockResolvedValueOnce(rows)
      .mockRejectedValueOnce(new Error('boom'))

    const store = useJobsStore()
    await store.loadHistory()
    expect(store.history).toHaveLength(3)
    await store.loadHistory()
    expect(store.history).toHaveLength(3)

    localStorage.setItem(TASKS_SEEN_KEY, String(Date.parse('2026-01-01T12:00:00.000Z')))
    expect(store.unreadFailedCount()).toBe(1)

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    expect(store.unreadFailedCount()).toBe(2)

    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota') })
    expect(() => store.markTasksSeen()).not.toThrow()
  })

  it('restore 仅接管 running 与 waiting_input，仅对 sdk-download 自动弹窗', async () => {
    vi.spyOn(api, 'get').mockResolvedValueOnce([
      { id: 'r1', kind: 'translate', label: '翻译', status: 'running', progress: 0.3, stage: '进行中', payload: null, question: null, result: null, error: null },
      { id: 'r2', kind: 'settings.sdk-download', label: '下载 SDK', status: 'waiting_input', progress: 0.1, stage: '', payload: null, question: null, result: null, error: null },
      { id: 'r3', kind: 'translate', label: '已中断', status: 'interrupted', progress: 0.4, stage: '', payload: null, question: null, result: null, error: null },
    ])

    const store = useJobsStore()
    await store.restore()
    expect([...store.jobs.keys()]).toEqual(['r1', 'r2'])
    expect(store.jobs.get('r1')?.dialogOpen).toBe(false)
    expect(store.jobs.get('r2')?.dialogOpen).toBe(true)
    expect(store.waitingJobs.map((j) => j.id)).toEqual(['r2'])
  })

  it('track 无 initial 时异步补全元信息，失败时静默保留事件流', async () => {
    vi.spyOn(api, 'get')
      .mockResolvedValueOnce({ kind: 'glossary.extract', label: '提取术语', payload: { lang: 'zh' } })
      .mockRejectedValueOnce(new Error('not found'))

    const store = useJobsStore()
    store.track('meta-ok', undefined, false)
    store.track('meta-err', undefined, false)
    await vi.waitFor(() => {
      expect(store.jobs.get('meta-ok')?.kind).toBe('glossary.extract')
    })
    expect(store.jobs.get('meta-ok')).toMatchObject({ label: '提取术语', payload: { lang: 'zh' } })
    expect(store.channels.has('meta-err')).toBe(true)
  })

  it('SSE 事件处理：activity 版本/seq 排序、clear、日志裁剪、问答、错误详情与取消回滚', async () => {
    const postSpy = vi.spyOn(api, 'post')
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error('cancel failed'))
    const store = useJobsStore()
    store.track('j1', { kind: 'translate', label: '翻译' }, true)
    const view = store.jobs.get('j1')!
    const es = FakeEventSource.instances[0]

    // 畸形 JSON 忽略
    es.emitEvent('log', '{not-json')
    expect(view.logs).toEqual([])

    // activity 排序与去重
    es.emitEvent('activity', { request_id: 'req1', attempt: 1, seq: 2, version: 5, kind: 'thinking', label: '思考', text: 'a', started_at: 1 })
    expect(view.activity?.text).toBe('a')
    // 过期 version 被忽略
    es.emitEvent('activity', { request_id: 'req2', attempt: 1, seq: 1, version: 4, kind: 'content', label: '输出', text: 'old-v', started_at: 2 })
    expect(view.activity?.text).toBe('a')
    // 同请求低 attempt 被忽略
    es.emitEvent('activity', { request_id: 'req1', attempt: 0, seq: 9, version: 5, kind: 'content', label: '输出', text: 'old-a', started_at: 2 })
    expect(view.activity?.text).toBe('a')
    // 同请求同 attempt 低/等 seq 被忽略
    es.emitEvent('activity', { request_id: 'req1', attempt: 1, seq: 2, version: 5, kind: 'content', label: '输出', text: 'dup-s', started_at: 2 })
    expect(view.activity?.text).toBe('a')
    // 更高 seq 更新
    es.emitEvent('activity', { request_id: 'req1', attempt: 1, seq: 3, version: 5, kind: 'content', label: '输出', text: 'new-s', started_at: 2 })
    expect(view.activity?.text).toBe('new-s')
    // 旧 version clear 不清除
    es.emitEvent('activity', { request_id: 'req1', attempt: 1, seq: 4, version: 4, kind: 'clear', label: '', text: '', started_at: 2 })
    expect(view.activity?.text).toBe('new-s')
    // 同/高 version clear 清除
    es.emitEvent('activity', { request_id: 'req1', attempt: 1, seq: 4, version: 5, kind: 'clear', label: '', text: '', started_at: 2 })
    expect(view.activity).toBeNull()

    // stage / progress 不回退 / log 超 2000 裁剪
    es.emitEvent('stage', { seq: 1, stage: '阶段一' })
    expect(view.stage).toBe('阶段一')
    es.emitEvent('progress', { seq: 2, value: 0.6, text: '批次 6/10' })
    es.emitEvent('progress', { seq: 3, value: 0.4, text: '回退' })
    expect(view.progress).toBe(0.6)
    expect(view.stage).toBe('批次 6/10')

    for (let i = 0; i < 2005; i++) {
      es.emitEvent('log', { seq: 10 + i, text: `line-${i}` })
    }
    expect(view.logs.length).toBeLessThanOrEqual(2000)
    expect(view.logs[view.logs.length - 1]).toBe('line-2004')

    // question / answered
    es.emitEvent('question', { seq: 3000, question_id: 'q1', type: 'confirm', payload: { title: '确认' } })
    expect(view.status).toBe('waiting_input')
    expect(view.question?.question_id).toBe('q1')
    await store.answer('j1', 'q1', { ok: true })
    expect(postSpy).toHaveBeenNthCalledWith(1, '/api/jobs/j1/answer', { question_id: 'q1', answer: { ok: true } })
    es.emitEvent('answered', { seq: 3001 })
    expect(view.status).toBe('running')
    expect(view.question).toBeNull()

    // clearActivities
    es.emitEvent('activity', { request_id: 'req3', attempt: 1, seq: 1, version: 6, kind: 'waiting', label: '等待', text: 'w', started_at: 3 })
    store.clearActivities()
    expect(view.activity).toBeNull()

    // cancel 失败时恢复 cancelling=false
    es.emitEvent('activity', { request_id: 'req4', attempt: 1, seq: 1, version: 7, kind: 'waiting', label: '等待', text: 'w', started_at: 4 })
    await expect(store.cancel('j1')).rejects.toThrow('cancel failed')
    expect(view.cancelling).toBe(false)

    // 终态 failed 拼接 detail
    es.emitEvent('status', { seq: 3002, status: 'failed', error: '模型报错', detail: 'HTTP 500', result: { done: 3 } })
    expect(view.error).toBe('模型报错\nHTTP 500')
    expect(view.result).toEqual({ done: 3 })
    expect(es.closed).toBe(true)
    expect(store.channels.has('j1')).toBe(false)
  })

  it('SSE 断流退避重连，onopen 重置计数，连续 5 次失败标记 sseFailed，retry 重新从 0 回放', () => {
    vi.useFakeTimers()
    const store = useJobsStore()
    store.track('net', { kind: 'translate' }, false)
    const view = store.jobs.get('net')!

    let es = FakeEventSource.instances[0]
    es.emitEvent('log', { seq: 1, text: 'hello' })
    es.emitError()
    vi.advanceTimersByTime(500)
    expect(FakeEventSource.instances).toHaveLength(2)
    es = FakeEventSource.instances[1]
    expect(es.url).toContain('after_seq=1')

    // onopen 重置计数
    es.emitOpen()
    for (let i = 0; i < 4; i++) {
      const cur = FakeEventSource.instances[FakeEventSource.instances.length - 1]
      cur.emitError()
      vi.advanceTimersByTime(500 * 2 ** i)
    }
    expect(view.sseFailed).toBe(false)
    FakeEventSource.instances[FakeEventSource.instances.length - 1].emitError()
    expect(view.sseFailed).toBe(true)

    // 手动 retry 清空日志并从 after_seq=0 重连
    store.retry('net')
    expect(view.sseFailed).toBe(false)
    expect(view.logs).toEqual([])
    expect(FakeEventSource.instances[FakeEventSource.instances.length - 1].url).toContain('after_seq=0')

    // retry 不存在的 id 不报错
    store.retry('not-exist')

    // 被替换的旧 EventSource 的事件/错误不会污染当前任务状态
    const oldEs = FakeEventSource.instances[FakeEventSource.instances.length - 1]
    store.retry('net')
    oldEs.emitEvent('log', { seq: 99, text: 'stale-log' })
    oldEs.emitError()
    expect(view.logs).toEqual([])
    expect(view.sseFailed).toBe(false)

    // dismiss 活跃任务会关闭 SSE 并清除记录
    const activeEs = FakeEventSource.instances[FakeEventSource.instances.length - 1]
    store.dismiss('net')
    expect(activeEs.closed).toBe(true)
    expect(store.jobs.has('net')).toBe(false)
  })

  it('取消进行中任务会清空实时活动并拦截后续 activity；已完成任务保留非"正在"阶段', async () => {
    vi.spyOn(api, 'post').mockResolvedValue({})
    const store = useJobsStore()
    store.track('c1', { kind: 'translate', label: '翻译' }, false)
    const view = store.jobs.get('c1')!
    const es = FakeEventSource.instances[0]

    es.emitEvent('activity', { request_id: 'r1', attempt: 1, seq: 1, version: 1, kind: 'clear', label: '', text: '', started_at: 1 })
    expect(view.activity).toBeNull()

    es.emitEvent('progress', { seq: 1, value: 0.2 })
    es.emitEvent('stage', { seq: 2, stage: '已准备 20 条' })
    await store.cancel('c1')
    expect(view.cancelling).toBe(true)
    es.emitEvent('activity', { request_id: 'r2', attempt: 1, seq: 1, version: 2, kind: 'thinking', label: '思考', text: 'late', started_at: 2 })
    expect(view.activity).toBeNull()

    // 取消不存在的任务同样透传调用，不抛本地异常
    await store.cancel('no-such-job')

    // 再次 track 已存在任务并补充部分 initial，不应覆盖未传入字段
    store.track('c1', { label: '更新标签' }, false)
    expect(view.kind).toBe('translate')
    expect(view.label).toBe('更新标签')

    // succeeded 且 stage 不以 "正在" 开头 -> 保留阶段文本（track 会重连新的 EventSource）
    const latestEs = FakeEventSource.instances[FakeEventSource.instances.length - 1]
    latestEs.emitEvent('status', { seq: 3, status: 'succeeded', stage: '共完成 20 条' })
    expect(view.progress).toBe(1)
    expect(view.stage).toBe('共完成 20 条')

    // 已终态再次 track 不会新建 SSE
    const countBefore = FakeEventSource.instances.length
    store.track('c1', { status: 'succeeded', stage: '正在收尾' }, false)
    expect(FakeEventSource.instances.length).toBe(countBefore)
    expect(view.stage).toBe('')

    // closeDialog 对不存在 id 安全忽略
    store.closeDialog('missing')
  })
})


it('两个同类上传只按操作编号查找、关闭和取消', async () => {
  const a = 'a'.repeat(32)
  const b = 'b'.repeat(32)
  const stops = new Map<string, () => void>()
  vi.spyOn(api, 'postFormProgress').mockImplementation((_url, _form, _progress, id) => {
    const abort = vi.fn()
    stops.set(id!, abort)
    return { operationId: id!, abort, promise: new Promise(() => {}) }
  })
  const store = useUploadsStore()
  void store.upload('update', 'left', '/api/projects/left/update-zip', new FormData(), a)
  void store.upload('update', 'right', '/api/projects/right/update-zip', new FormData(), b)
  expect([...store.tasks.keys()]).toEqual([a, b])
  store.setDialogOpen(b, false)
  expect(store.backgroundTasks.map(t => t.id)).toEqual([b])
  store.cancel(b)
  expect(stops.get(b)).toHaveBeenCalledOnce()
  expect(stops.get(a)).not.toHaveBeenCalled()
  expect(store.active(a)?.label).toBe('left')
})
