/** 任务 store：活跃任务跟踪 + SSE 通道（刷新后自动重连回放） */
import { defineStore } from 'pinia'
import { markRaw } from 'vue'
import { api } from '../api/client'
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

export interface JobView {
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

export interface JobRecord {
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
  created_at?: string
  updated_at?: string
}

const TERMINAL = ['succeeded', 'failed', 'cancelled', 'interrupted']

/** 任务终态列表（页面 watch 刷新用） */
export const JOB_TERMINAL_STATUS = TERMINAL

/** 任务中心未读时间戳（localStorage 键） */
export const TASKS_SEEN_KEY = 'rt.tasks.lastSeenJobAt'

export const useJobsStore = defineStore('jobs', {
  state: () => ({
    // 创建请求尚无 ID，不能进入任务列表或建立 SSE。
    startingCount: 0,
    jobs: new Map<string, JobView>(),
    channels: new Map<string, EventSource>(),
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
    async loadHistory() {
      try {
        const rows = await api.get<JobRecord[]>('/api/jobs?limit=50')
        this.history = rows
      } catch { /* 打开抽屉失败不致命，保留旧列表 */ }
    },

    /** 打开抽屉时标记已读；返回未读数（之前的） */
    unreadFailedCount(): number {
      let seenAt = 0
      try { seenAt = Number(localStorage.getItem(TASKS_SEEN_KEY) || 0) } catch { /* 忽略 */ }
      return this.history.filter((r) =>
        (r.status === 'failed' || r.status === 'interrupted')
        && Date.parse(r.created_at || '') > seenAt).length
    },

    markTasksSeen() {
      for (const job of this.failedInView) this.seenFailures.add(job.id)
      try { localStorage.setItem(TASKS_SEEN_KEY, String(Date.now())) } catch { /* 忽略 */ }
    },
    /** 应用启动时：拉取活跃任务并接管（刷新恢复入口）。
     *  只接管真正在跑/等输入的——interrupted 是历史终态，不弹窗。
     *  一般任务刷新后不自动打开对话框，由顶栏任务列表手动找回；
     *  例外：手动下载 SDK 属于用户应知情的安装流程，弹进度框。 */
    async restore() {
      const records = await api.get<JobRecord[]>('/api/jobs?active=1')
      for (const rec of records) {
        if (rec.status === 'running' || rec.status === 'waiting_input') {
          this.track(rec.id, rec, rec.kind === 'settings.sdk-download')
        }
      }
    },

    /** 跟踪任务：建立 SSE 通道。
     *  open=true 时打开进度对话框（并关闭其他对话框，避免多个叠加）；
     *  open=false 仅后台跟踪（页面刷新恢复用）。
     *  未传 initial 时先拉任务记录（补全 kind/label/payload——
     *  页面的按类刷新依赖 kind） */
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
        Object.assign(view, {
          kind: initial.kind ?? view.kind,
          label: initial.label ?? view.label,
          status: initial.status ?? view.status,
          progress: initial.progress ?? view.progress,
          stage: initial.stage ?? view.stage,
          payload: initial.payload ?? view.payload,
          question: initial.question ?? view.question,
          result: initial.result ?? view.result,
          error: initial.error ?? view.error,
        })
      } else if (!view.kind) {
        // 补全任务元信息（kind 决定页面自动刷新分组）
        api.get<JobRecord>(`/api/jobs/${jobId}`).then((rec) => {
          view.kind = rec.kind
          view.label = rec.label
          view.payload = rec.payload
        }).catch(() => { /* 记录拉取失败不影响事件流 */ })
      }
      view.progress = view.status === 'succeeded' ? 1 : fraction(view.progress)
      if (TERMINAL.includes(view.status)) view.question = null
      if (TERMINAL.includes(view.status) && (view.status !== 'succeeded' || view.stage.startsWith('正在'))) {
        view.stage = ''
      }
      if (!this.channels.has(jobId) && ((open && !view.logsComplete) || !TERMINAL.includes(view.status))) {
        this._connect(jobId, view.lastSeq ?? 0)
      }
    },

    _connect(jobId: string, afterSeq: number, attempt = 0) {
      this.channels.get(jobId)?.close()
      const view = this.jobs.get(jobId)
      if (!view) return
      const es = markRaw(new EventSource(`/api/jobs/${jobId}/events?after_seq=${afterSeq}`))
      this.channels.set(jobId, es)
      let lastSeq = afterSeq
      // 重连计数放闭包变量：连接成功即归零，
      // 否则长跑任务累计掉线 5 次会被永久误判 sseFailed
      let retryAttempt = attempt

      es.onopen = () => {
        if (!TERMINAL.includes(view.status)) retryAttempt = 0
      }

      const onEvent = (kind: string) => (ev: MessageEvent) => {
        if (this.channels.get(jobId) !== es) return
        // 已结束任务只读历史日志，绝不把旧问题、活动或进度恢复成当前状态。
        if (TERMINAL.includes(view.status) && kind !== 'log') {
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
        if (kind === 'activity') {
          if (TERMINAL.includes(view.status) || view.aborting) {
            view.activity = null
            return
          }
          const incoming = data as unknown as JobActivity
          const cur = view.activity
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
        }
        if (kind === 'log') {
          if (typeof data.text !== 'string') return
          view.logs.push(typeof data.time === 'string' && typeof data.category === 'string'
            ? { time: data.time, category: data.category, text: data.text, seq: lastSeq }
            : data.text)
          if (view.logs.length > 2000) view.logs.splice(0, 500)
        } else if (kind === 'progress') {
          if (fraction(data.value) < view.progress) return
          view.progress = fraction(data.value)
          view.stage = (data.text as string) || view.stage
        } else if (kind === 'stopping') {
          markStopping(view, data.immediate === true)
        } else if (kind === 'stage') {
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
      for (const kind of ['log', 'progress', 'stage', 'question', 'answered', 'status', 'activity', 'stopping']) {
        es.addEventListener(kind, onEvent(kind))
      }

      es.onerror = () => {
        if (this.channels.get(jobId) !== es) return
        es.close()
        this.channels.delete(jobId)
        // SSE 断流：退避重连（after_seq 从 db 回放补齐）；连续失败 → 响亮报错
        const view2 = this.jobs.get(jobId)
        if (!view2 || view2.logsComplete) return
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
      this.channels.get(jobId)?.close()
      this.channels.delete(jobId)
      this.jobs.delete(jobId)
      this.seenFailures.delete(jobId)
    },
  },
})
