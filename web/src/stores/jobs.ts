/** 任务 store：工作区接收窗口 SSE，按序号批量补查。独立页面沿用单任务 SSE。 */
import { defineStore } from 'pinia'
import { markRaw, onScopeDispose } from 'vue'
import { api } from '../api/client'
import { projectId, scopedUrl } from '../workspace'
import { fraction } from '../lib/progress'

export interface JobLog {
  time: string
  category: string
  text: string
  seq?: number
}

export interface JobActivity {
  job_id?: string
  request_id: string
  attempt: number
  seq: number
  kind: 'waiting' | 'heartbeat' | 'thinking' | 'thinking_summary' | 'thinking_state' | 'content' | 'tool' | 'retry' | 'stage' | 'clear'
  label: string
  text: string
  started_at: number
  version: number
}

interface JobSnapshot {
  created_at?: string
  updated_at?: string
  history_only?: boolean
  history_project?: string
  project?: string
  project_id?: string
  generation?: number | null
  owner_kind?: string
  /** 最新快照水位，区别于已消费的日志游标 lastSeq。 */
  last_seq?: number
  activity_version?: number
  cancellable?: boolean
  stage_id?: string
  stage_revision?: number
  unit?: string
  completed?: number | null
  total?: number | null
  overall?: number
}

export interface JobView extends JobSnapshot {
  id: string
  kind: string
  label: string
  status: string
  progress: number
  stage: string
  payload: Record<string, unknown> | null
  question: { question_id: string; type: string; payload: Record<string, unknown> } | null
  result: Record<string, unknown> | null
  error: string | null
  logs: (string | JobLog)[]
  lastSeq?: number
  logsComplete?: boolean
  /** 内存临时态实时 AI 活动（不入库、不回放，终态/立即中止/切项目时清空） */
  activity: JobActivity | null
  /** 前端本地状态 */
  dialogOpen: boolean
  sseFailed: boolean
  /** 已请求停止。aborting 区分主动断开与等待当前请求，stopPending 仅表示接口提交中。 */
  cancelling: boolean
  aborting?: boolean
  stopPending?: boolean
}

export function canDrainJob(kind: string) {
  return ['texts.translate-', 'texts.failed-retry.', 'names.translate-all.']
    .some(prefix => kind.startsWith(prefix))
}

// HTTP 确认和 SSE 回放到达顺序不固定，普通停止不能覆盖强停。
function markStopping(view: JobView, immediate: boolean) {
  view.cancelling = true
  view.aborting = !!view.aborting || immediate
  if (view.aborting) view.activity = null
}

export interface JobRecord extends JobSnapshot {
  id: string
  kind: string
  label: string
  status: string
  progress: number
  stage: string
  payload: Record<string, unknown> | null
  question: JobView['question']
  result: JobView['result']
  error: string | null
  cancelling?: boolean
  aborting?: boolean
}

const TERMINAL = ['succeeded', 'failed', 'cancelled', 'interrupted']

/** 任务终态列表（页面 watch 刷新用） */
export const JOB_TERMINAL_STATUS = TERMINAL

/** 任务中心未读时间戳（localStorage 键） */
export const TASKS_SEEN_KEY = 'rt.tasks.lastSeenJobAt'
const seenKey = () => projectId ? `${TASKS_SEEN_KEY}.${projectId}` : TASKS_SEEN_KEY

interface ReplayPage {
  id: string
  snapshot: Partial<JobRecord> & { id: string; status: string }
  logs: JobLog[]
  next_seq: number
  more: boolean
  gap: boolean
  activity: JobActivity | null
}

function appendLog(view: JobView, data: Partial<JobLog>) {
  if (typeof data.text !== 'string') return
  view.logs.push(typeof data.time === 'string' && typeof data.category === 'string'
    ? { time: data.time, category: data.category, text: data.text, seq: data.seq }
    : data.text)
  if (view.logs.length > 2000) view.logs.splice(0, 500)
}

function updateStage(view: JobView, data: JobSnapshot) {
  if ((data.stage_revision ?? Infinity) < (view.stage_revision ?? 0)) return false
  for (const key of ['stage_id', 'stage_revision', 'unit', 'completed', 'total', 'overall'] as const) {
    if (data[key] !== undefined) Object.assign(view, { [key]: data[key] })
  }
  return true
}

function applySnapshot(view: JobView, row: Partial<JobRecord>) {
  if (row.id && row.id !== view.id) return
  if (TERMINAL.includes(view.status) && row.status !== view.status) return
  if (row.last_seq != null && row.last_seq < Math.max(view.lastSeq ?? 0, view.last_seq ?? 0)) return
  if (updateStage(view, row)) {
    view.progress = Math.max(view.progress, fraction(row.overall ?? row.progress ?? 0))
    view.stage = row.stage ?? view.stage
  }
  for (const key of ['kind', 'label', 'status', 'created_at', 'updated_at', 'project', 'project_id', 'generation', 'owner_kind', 'history_only',
    'history_project', 'payload', 'question', 'result', 'error', 'last_seq', 'cancellable'] as const) {
    if (row[key] !== undefined) Object.assign(view, { [key]: row[key] })
  }
  if (row.activity_version != null) {
    view.activity_version = Math.max(view.activity_version ?? 0, row.activity_version)
  }
  if (row.cancelling) markStopping(view, !!row.aborting)
  if (view.status !== 'running') view.activity = null
  if (TERMINAL.includes(view.status)) {
    view.question = null
    if (view.status === 'succeeded') view.progress = 1
    if (view.status !== 'succeeded' || view.stage.startsWith('正在')) view.stage = ''
  }
}

interface ReplayToken {
  failures: number
  due: number
  running: boolean
}

function createReplayQueue() {
  const queue = markRaw({
    pending: new Map<string, ReplayToken>(),
    timer: 0, running: 0, online: window.rtStreamOnline === true,
  })
  onScopeDispose(() => {
    window.clearTimeout(queue.timer)
    queue.pending.clear()
  })
  return queue
}

export const useJobsStore = defineStore('jobs', {
  state: () => ({
    // 创建请求尚无 ID，不能进入任务列表或建立 SSE。
    startingCount: 0,
    jobs: new Map<string, JobView>(),
    channels: new Map<string, EventSource>(),
    poll: createReplayQueue(),
    snapshotRequest: 0,
    historyRequest: 0,
    historyLoading: false,
    historyFailed: false,
    historyMore: false,
    historyOffset: 0,
    historyRetryMore: false,
    seenFailures: new Set<string>(),
    /** 历史任务（GET /api/jobs?limit=50；打开抽屉/终态时刷新，不轮询） */
    history: [] as JobRecord[],
  }),
  getters: {
    activeJobs(state): JobView[] {
      return [...state.jobs.values()].filter((j) => !TERMINAL.includes(j.status))
    },
    /** 本会话内失败/中断的任务视图（状态栏红字来源） */
    failedInView(state): JobView[] {
      return [...state.jobs.values()].filter(
        (j) => !state.seenFailures.has(j.id) && (j.status === 'failed' || j.status === 'interrupted'))
    },
    /** 等待确认的任务（状态栏/铃铛红点来源） */
    waitingJobs(): JobView[] {
      return [...this.jobs.values()].filter((j) => j.status === 'waiting_input')
    },
  },
  actions: {
    async prepare<T>(request: () => Promise<T>): Promise<T> {
      this.startingCount++
      try {
        return await request()
      } finally {
        this.startingCount--
      }
    },

    /** 拉取历史任务列表（与 SSE 活跃任务按 id 在展示层合并） */
    async refreshHistory() {
      return this.loadHistory(false, true)
    },
    async loadHistory(more = false, preserve = false) {
      const token = ++this.historyRequest
      const offset = more ? this.historyOffset : 0
      this.historyLoading = true
      this.historyFailed = false
      try {
        const rows = [...await api.get<JobRecord[]>('/api/jobs?limit=50' + (offset ? '&offset=' + offset : ''))]
        if (token !== this.historyRequest) return
        // 分页间新插入的任务会把上一页的尾部挤到下一页，游标按服务端返回数推进。
        const keep = preserve && this.historyOffset > 50
        if (keep) {
          // 一次离线可能积累了整页以上的新记录，取到与已加载历史交叠为止。
          const previous = new Set(this.history.map(row => row.id))
          let next = rows
          while (next.length === 50 && !next.some(row => previous.has(row.id))) {
            next = await api.get<JobRecord[]>('/api/jobs?limit=50&offset=' + rows.length)
            if (token !== this.historyRequest) return
            rows.push(...next)
          }
        }
        const merged = new Map((more ? this.history : []).map(row => [row.id, row]))
        for (const row of rows) {
          merged.set(row.id, row)
          const live = this.jobs.get(row.id)
          if (live && row.last_seq != null && TERMINAL.includes(row.status) && !TERMINAL.includes(live.status)) {
            applySnapshot(live, row)
            live.sseFailed = false
            if (!live.dialogOpen) this.poll.pending.delete(row.id)
          }
        }
        if (keep) {
          for (const row of this.history) if (!merged.has(row.id)) merged.set(row.id, row)
        }
        this.history = [...merged.values()]
        if (!keep) this.historyMore = rows.length === 50
        this.historyOffset = keep ? this.history.length : offset + rows.length
      } catch {
        if (token !== this.historyRequest) return
        this.historyRetryMore = more
        this.historyFailed = true
      } finally {
        if (token === this.historyRequest) this.historyLoading = false
      }
    },

    /** 打开抽屉时标记已读；返回未读数（之前的） */
    unreadFailedCount(): number {
      let seenAt = 0
      try { seenAt = Number(localStorage.getItem(seenKey()) || 0) } catch { /* 忽略 */ }
      return this.history.filter((r) =>
        (r.status === 'failed' || r.status === 'interrupted')
        && Date.parse(r.updated_at || r.created_at || '') > seenAt).length
    },

    markTasksSeen() {
      for (const job of this.failedInView) this.seenFailures.add(job.id)
      try { localStorage.setItem(seenKey(), String(Date.now())) } catch { /* 忽略 */ }
    },
    /** 应用启动时：拉取活跃任务并接管（刷新恢复入口）。
     *  只接管真正在跑/等输入的——interrupted 是历史终态，不弹窗。
     *  一般任务刷新后不自动打开对话框，由顶栏任务列表手动找回；
     *  例外：手动下载 SDK 属于用户应知情的安装流程，弹进度框。 */
    async restore() {
      const token = ++this.snapshotRequest
      const changed = new Set<string>()
      const remember = (event:Event) => changed.add((event as CustomEvent).detail.job_id)
      window.addEventListener('rt:job-summary', remember)
      try {
        const records = new Map<string, JobRecord>()
        for (let offset = 0; ; offset += 50) {
          const page = await api.get<JobRecord[]>('/api/jobs?active=1' + (offset ? '&offset=' + offset : ''))
          for (const rec of page) {
            if (rec.status === 'running' || rec.status === 'waiting_input') records.set(rec.id, rec)
          }
          if (page.length < 50) break
        }
        for (const rec of records.values()) {
          this.track(rec.id, rec, rec.kind === 'settings.sdk-download')
        }
        if (window.rtWorkspace && token === this.snapshotRequest) {
          const active = [...records.values()].filter(row => !TERMINAL.includes(this.jobs.get(row.id)!.status))
          window.parent.dispatchEvent(new CustomEvent('rt:job-counts', {
            detail: { records:active, frame:window.frameElement, changed },
          }))
        }
      } finally {
        window.removeEventListener('rt:job-summary', remember)
      }
    },

    /** 跟踪任务，接收工作区通知或旧页面 SSE。
     *  open=true 时打开进度对话框（并关闭其他对话框，避免多个叠加）；
     *  open=false 仅后台跟踪（页面刷新恢复用）。
     *  工作区首批快照同时补全元信息，避免每项单独请求。 */
    track(jobId: string, initial?: Partial<JobRecord>, open = true) {
      // Opening a historical failure is an acknowledgement, not a new failure.
      if (initial?.status === 'failed' || initial?.status === 'interrupted') {
        this.seenFailures.add(jobId)
      }
      const isNew = !this.jobs.has(jobId)
      if (isNew) {
        this.jobs.set(jobId, {
          id: jobId,
          kind: initial?.kind ?? '',
          label: initial?.label ?? '',
          status: initial?.status ?? 'running',
          progress: initial?.progress ?? 0,
          stage: initial?.stage ?? '',
          payload: initial?.payload ?? null,
          question: initial?.question ?? null,
          result: initial?.result ?? null,
          error: initial?.error ?? null,
          logs: [],
          activity: null,
          dialogOpen: false,
          sseFailed: false,
          cancelling: false,
        })
      }
      const view = this.jobs.get(jobId)!
      if (open) this.openDialog(jobId)
      if (!isNew && TERMINAL.includes(view.status) && initial?.status !== view.status) return
      if (initial) {
        applySnapshot(view, initial)
      } else if (!view.kind && !window.rtWorkspace) {
        // 补全任务元信息（kind 决定页面自动刷新分组）
        api.get<JobRecord>(`/api/jobs/${jobId}`).then((rec) => {
          if (this.jobs.get(jobId) !== view) return
          view.kind = rec.kind
          view.label = rec.label
          view.payload = rec.payload
          if (rec.last_seq != null) applySnapshot(view, rec)
        }).catch(() => { /* 记录拉取失败不影响事件流 */ })
      }
      if (!this.channels.has(jobId) && !this.poll.pending.has(jobId)
          && ((open && !view.logsComplete) || !TERMINAL.includes(view.status))) {
        this._connect(jobId, view.lastSeq ?? 0)
      }
    },

    activity(incoming: JobActivity) {
      const view = incoming.job_id && this.jobs.get(incoming.job_id)
      if (!view || view.status !== 'running' || view.aborting ||
          incoming.version < (view.activity_version ?? 0)) return
      const prev = view.activity
      if (prev && incoming.request_id === prev.request_id && incoming.kind !== 'clear'
          && (incoming.attempt < prev.attempt || (incoming.attempt === prev.attempt
              && incoming.seq > 0 && incoming.seq < prev.seq))) return
      view.activity_version = incoming.version
      view.activity = incoming.kind === 'clear' ? null : incoming
    },

    streamState(online: boolean) {
      this.poll.online = online
      for (const job of this.activeJobs) this.invalidate(job.id)
    },

    invalidate(id: string) {
      const job = this.jobs.get(id)
      if (!job || (TERMINAL.includes(job.status) && (job.logsComplete || !job.dialogOpen))) return
      const poll = this.poll
      const token = poll.pending.get(id)
      if (token) token.due = 0
      else poll.pending.set(id, { failures:0, due:0, running:false })
      this._scheduleReplay()
    },

    _scheduleReplay() {
      const poll = this.poll
      if (poll.running >= 3) return
      window.clearTimeout(poll.timer)
      let due = Infinity
      for (const token of poll.pending.values()) if (!token.running) due = Math.min(due, token.due)
      if (due === Infinity) return
      poll.timer = window.setTimeout(() => {
        const now = Date.now()
        const batch = [...poll.pending].filter(([,t]) => !t.running && t.due <= now).slice(0,16)
        if (batch.length) void this._replay(batch)
        this._scheduleReplay()
      }, Math.max(0, due - Date.now()))
    },

    async _replay(batch: [string, ReplayToken][]) {
      const poll = this.poll
      poll.running++
      for (const [,token] of batch) {
        token.running = true
        token.due = Infinity
      }
      const cursor = batch.map(([id]) => id + ':' + (this.jobs.get(id)?.lastSeq ?? 0)).join(',')
      try {
        const pages = await api.get<ReplayPage[]>('/api/jobs/events/replay?cursor=' + cursor,
          AbortSignal.timeout(10000)).catch(() => [])
        for (const [id, token] of batch) {
          const view = this.jobs.get(id)
          if (!view || poll.pending.get(id) !== token) continue
          const page = pages.find(p => p.id === id && p.snapshot.id === id)
          if (!page) {
            if (++token.failures >= 5) view.sseFailed = true
            token.due = Date.now() + Math.min(15000, 500 * 2 ** (token.failures - 1))
            continue
          }
          token.failures = 0
          view.sseFailed = false
          if (page.gap) appendLog(view, { text: '早期记录已清理，仅显示最近的任务记录' })
          for (const log of page.logs) {
            if (log.seq != null && log.seq > (view.lastSeq ?? 0)) {
              appendLog(view, log)
              view.lastSeq = log.seq
            }
          }
          view.lastSeq = page.next_seq
          applySnapshot(view, page.snapshot)
          if (view.status === 'running' && !view.aborting
              && (page.activity?.version ?? page.snapshot.activity_version ?? 0) >= (view.activity_version ?? 0)) {
            view.activity = page.activity
          }
          if (page.more) token.due = 0
          else if (TERMINAL.includes(view.status)) {
            view.logsComplete = true
            poll.pending.delete(id)
          } else if (!poll.online) {
            token.due = Math.min(token.due, Date.now() + (document.hidden || window.rtPageVisible === false ? 1200 : 350))
          }
        }
      } finally {
        for (const [,token] of batch) token.running = false
        poll.running--
        this._scheduleReplay()
      }
    },

    _connect(jobId: string, afterSeq: number, attempt = 0) {
      this.channels.get(jobId)?.close()
      const view = this.jobs.get(jobId)
      if (!view) return
      if (window.rtWorkspace) {
        this.poll.pending.delete(jobId)
        if (this.poll.online && window.rtPageVisible === false && !view.dialogOpen &&
            view.status === 'running' && view.last_seq != null) return
        this.invalidate(jobId)
        return
      }
      const es = markRaw(new EventSource(scopedUrl(`/api/jobs/${jobId}/events?after_seq=${afterSeq}`)))
      this.channels.set(jobId, es)
      let lastSeq = afterSeq
      let recoveringThrough = 0
      // 重连计数放闭包变量：连接成功即归零，
      // 否则长跑任务累计掉线 5 次会被永久误判 sseFailed
      let retryAttempt = attempt

      es.onopen = () => {
        if (!TERMINAL.includes(view.status)) retryAttempt = 0
      }

      const onEvent = (kind: string) => (ev: MessageEvent) => {
        if (this.channels.get(jobId) !== es) return
        // 已结束任务只读历史日志，绝不把旧问题、活动或进度恢复成当前状态。
        if (TERMINAL.includes(view.status) && kind !== 'log' && kind !== 'gap') {
          if (kind === 'status') {
            view.logsComplete = true
            view.sseFailed = false
            es.close()
            this.channels.delete(jobId)
          }
          return
        }
        let data: Record<string, unknown>
        try {
          data = JSON.parse(ev.data)
        } catch {
          return
        }
        if (kind === 'gap') {
          const reset = data.reason === 'cursor_ahead'
          const seq = Number(reset ? data.last_seq : data.seq)
          if (!reset && seq <= lastSeq) return
          if (Number.isSafeInteger(seq)) view.lastSeq = lastSeq = seq
          if (reset) {
            view.logs = []
            view.last_seq = seq
          }
          appendLog(view, data)
          const high = Number(data.last_seq) || lastSeq
          if (recoveringThrough && high <= recoveringThrough) return
          recoveringThrough = high
          api.get<JobRecord>(`/api/jobs/${jobId}`).then(row => {
            if (this.channels.get(jobId) !== es || recoveringThrough !== high) return
            applySnapshot(view, row)
            recoveringThrough = 0
          }).catch(() => es.onerror?.(new Event('error')))
          return
        }
        if (kind === 'activity') {
          if (TERMINAL.includes(view.status) || view.aborting) {
            view.activity = null
            return
          }
          const incoming = data as unknown as JobActivity
          const cur = view.activity
          if (incoming.version < (view.activity_version ?? 0)) return
          if (incoming.version != null) view.activity_version = incoming.version
          if (incoming.kind === 'clear') {
            if (!cur || (incoming.version ?? 0) >= (cur.version ?? 0)) {
              view.activity = null
            }
            return
          }
          // 丢弃过期版本号或同请求旧 attempt/seq 事件
          if (cur) {
            if (typeof incoming.version === 'number' && incoming.version < cur.version) return
            if (incoming.request_id === cur.request_id) {
              if (incoming.attempt < cur.attempt) return
              if (incoming.attempt === cur.attempt && incoming.seq > 0 && incoming.seq <= cur.seq) return
            }
          }
          view.activity = incoming
          return
        }
        if (typeof data.seq === 'number') {
          if (data.seq <= lastSeq) return
          view.lastSeq = lastSeq = data.seq
          if (data.seq <= Math.max(view.last_seq ?? 0, recoveringThrough)
              && !['log', 'stopping', 'status'].includes(kind)) return
        }
        if (kind === 'log') {
          appendLog(view, { ...data, seq: lastSeq })
        } else if (kind === 'progress') {
          const value = fraction(data.overall ?? data.value)
          if (value < view.progress || !updateStage(view, data)) return
          view.progress = value
          view.stage = (data.text as string) || view.stage
        } else if (kind === 'stopping') {
          markStopping(view, data.immediate === true)
        } else if (kind === 'stage') {
          if (!updateStage(view, data)) return
          view.stage = data.stage as string
        } else if (kind === 'question') {
          view.status = 'waiting_input'
          view.activity = null
          view.question = {
            question_id: data.question_id as string,
            type: data.type as string,
            payload: data.payload as Record<string, unknown>,
          }
        } else if (kind === 'answered') {
          view.status = 'running'
          view.question = null
        } else if (kind === 'status') {
          updateStage(view, data)
          view.question = null
          view.logsComplete = true
          const success = data.status === 'succeeded'
          const stage = typeof data.stage === 'string' ? data.stage : view.progress === 1 ? view.stage : ''
          view.progress = success ? 1 : fraction(data.progress ?? view.progress)
          view.stage = success && !stage.startsWith('正在') ? stage : ''
          view.sseFailed = false
          view.status = data.status as string
          view.activity = null
          if (data.error) view.error = data.detail ? `${data.error}\n${data.detail}` : (data.error as string)
          if (data.result) view.result = data.result as Record<string, unknown>
          es.close()
          this.channels.delete(jobId)
        }
      }
      for (const kind of ['gap', 'log', 'progress', 'stage', 'question', 'answered', 'status', 'activity', 'stopping']) {
        es.addEventListener(kind, onEvent(kind))
      }

      es.onerror = () => {
        if (this.channels.get(jobId) !== es) return
        es.close()
        this.channels.delete(jobId)
        // SSE 断流：退避重连（after_seq 从 db 回放补齐）；连续失败 → 响亮报错
        const view2 = this.jobs.get(jobId)
        if (!view2 || view2.logsComplete) return
        if (recoveringThrough) {
          // 快照尚未补齐就断线，下次必须再次遇到 gap，不能越过未恢复的问题。
          view2.logs = []
          view2.lastSeq = lastSeq = 0
        }
        if (retryAttempt >= 4) {
          view2.sseFailed = true
          return
        }
        setTimeout(() => {
          if (this.jobs.get(jobId) === view && !view.logsComplete && !this.channels.has(jobId)
              && (view.lastSeq ?? 0) === lastSeq) {
            this._connect(jobId, lastSeq, retryAttempt + 1)
          }
        }, 500 * 2 ** retryAttempt)
      }
    },

    /** SSE 连续失败后的手动重试 */
    retry(jobId: string) {
      const view = this.jobs.get(jobId)
      if (!view) return
      view.sseFailed = false
      // 全量回放前清空日志，避免整段重复（progress/stage 回放幂等，不用管）
      view.logs = []
      view.logsComplete = false
      view.lastSeq = 0
      this._connect(jobId, 0)
    },

    async answer(jobId: string, questionId: string, answer: Record<string, unknown>) {
      await api.post(`/api/jobs/${jobId}/answer`, { question_id: questionId, answer })
    },

    async cancel(jobId: string, immediate = false) {
      const view = this.jobs.get(jobId)
      if (view?.stopPending || view?.aborting || (view?.cancelling && !immediate)) return
      if (view) view.stopPending = true
      try {
        await api.post('/api/jobs/' + jobId + '/cancel' + (immediate ? '?immediate=true' : ''))
        if (view) markStopping(view, immediate || (!!view.kind && !canDrainJob(view.kind)))
      } finally {
        if (view) view.stopPending = false
      }
    },

    /** 切换项目时清空所有任务视图上的临时活动行 */
    clearActivities() {
      for (const j of this.jobs.values()) {
        j.activity = null
      }
    },

    /** 打开指定任务的对话框，同时关闭其他（同一时刻只开一个） */
    openDialog(jobId: string) {
      for (const j of this.jobs.values()) {
        j.dialogOpen = j.id === jobId
      }
    },

    closeDialog(jobId: string) {
      const view = this.jobs.get(jobId)
      if (view) view.dialogOpen = false
    },

    /** 清理已终结且关闭对话框的任务视图 */
    dismiss(jobId: string) {
      this.poll.pending.delete(jobId)
      if (!this.poll.pending.size) window.clearTimeout(this.poll.timer)
      this.channels.get(jobId)?.close()
      this.channels.delete(jobId)
      this.jobs.delete(jobId)
      this.seenFailures.delete(jobId)
    },
  },
})
