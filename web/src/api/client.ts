import { newOperationId } from './operationId'
export { newOperationId } from './operationId'
import { tr, uiLocale } from '../i18n'
/** API 客户端：统一错误形状（响亮失败——含 detail/traceback 直达 UI） */
import { h } from 'vue'
import { NButton } from 'naive-ui'
import type { MessageApi } from 'naive-ui'

export class ApiError extends Error {
  operationId?: string
  code: string
  detail: string
  status: number

  constructor(status: number, code: string, message: string, detail: string) {
    super(message)
    this.status = status
    this.code = code
    this.detail = detail
  }
}

/** 从错误响应体组装 ApiError：优先 error.code/message/detail，
 *  兼容 FastAPI 风格的 detail 字段（字符串或对象数组） */
function toApiError(status: number, statusText: string, data: unknown): ApiError {
  let code = 'HTTP_' + status
  let message = statusText
  let detail = ''
  const body = data as {
    error?: { code?: string; message?: string; detail?: string }
    detail?: unknown
  } | null
  if (body?.error) {
    code = body.error.code ?? code
    message = body.error.message ?? message
    detail = body.error.detail ?? ''
  } else if (body?.detail != null) {
    message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
  }
  if (uiLocale.value !== 'zh-Hans') {
    const conflict = /^无法同时执行，请等待「([\s\S]+)」结束后再试$/.exec(message)
    if (conflict) message = `${tr('冲突')} · ${conflict[1]}\n${tr('任务进行中，可在任务中心查看')}`
    if (code === 'UI_LOCALE_FIXED') message = '软件语言已变化，请重新加载'
    if (code === 'NOT_FOUND' && message.startsWith('配置不存在: ')) {
      // 只翻译固定前缀，用户配置名可能恰好也是一个词典键。
      return new ApiError(status, code, tr('配置不存在:') + message.slice('配置不存在:'.length), detail)
    }
    if (status === 422 && Array.isArray(body?.detail)) {
      const summaries = body.detail.map(item => {
        const raw = typeof item?.msg === 'string' ? item.msg.replace(/^Value error, /, '') : ''
        return raw && tr(raw) !== raw ? tr(raw) : ''
      })
      if (summaries.length && summaries.every(Boolean)) {
        detail = message
        message = summaries.join('\n')
      }
    }
  }
  return new ApiError(status, code, tr(message), detail)
}

/** 读取 fetch 错误响应体并抛出 ApiError（非 JSON 体退化为 HTTP_状态码） */
async function throwResponseError(resp: Response): Promise<never> {
  let data: unknown = null
  try { data = await resp.json() } catch { /* 非 JSON 错误体 */ }
  const error = toApiError(resp.status, resp.statusText, data)
  if (error.code === 'PROMPT_CONFIRM_REQUIRED') {
    try {
      const question = JSON.parse(error.detail)
      window.dispatchEvent(new CustomEvent('rt-prompt-confirm', { detail: question }))
      error.detail = ''
    } catch { /* 无法识别时保留原始错误提示 */ }
  }
  const id = resp.headers?.get('X-Error-ID')
  if (id) error.message += tr('（错误编号 ') + id + '）'
  throw error
}

import { scopedUrl } from '../workspace'

export interface OperationReceipt {
  operation_id: string
  status: string
  expires_at: number
  job_id?: string
  kind?: string
  created_at?: number
  cancellable?: boolean
  received?: number
  result?: unknown
}

const operations = '/api/operations'
const documentId = newOperationId()
const pending = new Map<string, Promise<unknown>>()
let initialized: Promise<void> | undefined
let otherWrites = 0

// Installed separately in the home document and every project frame. The
// shell only needs this boolean, never the request payload or operation ID.
window.rtHasPendingWrites = () => pending.size > 0 || otherWrites > 0
function writing<T>(attempt: Promise<T>): Promise<T> {
  otherWrites++
  return attempt.finally(() => { otherWrites-- })
}

async function json<T>(url: string, options: RequestInit): Promise<T> {
  const resp = await fetch(url, options)
  if (!resp.ok) await throwResponseError(resp)
  return resp.json() as Promise<T>
}

function initialize(): Promise<void> {
  // Serialize the first cookie handshake even when two windows open together.
  const init = async () => { await json(operations, { method: 'GET' }) }
  return initialized ??= (navigator.locks ? navigator.locks.request('rt.operations', init) : init())
    .catch(error => { initialized = undefined; throw error })
}

async function receipt(id: string, cancel: boolean): Promise<OperationReceipt> {
  if (!/^[a-f0-9]{32}$/.test(id)) throw new ApiError(400, 'BAD_OPERATION', tr('操作编号无效'), '')
  const row = await json<OperationReceipt>(operations + '/' + id + (cancel ? '/cancel' : ''),
    { method: cancel ? 'POST' : 'GET' })
  if (row.operation_id !== id) throw new ApiError(409, 'OPERATION_CONFLICT', tr('操作编号无效'), '')
  return row
}

function operation(id: string): Promise<OperationReceipt> {
  return receipt(id, false)
}

function cancelOperation(id: string): Promise<OperationReceipt> {
  return receipt(id, true)
}

function cancelled(): ApiError {
  return new ApiError(0, 'UPLOAD_CANCELLED', tr('上传已取消'), '')
}

async function recover<T>(id: string, error: unknown): Promise<T> {
  if (error instanceof ApiError && error.code !== 'OPERATION_PENDING') {
    // A structured application failure (including 5xx) is an actual reply.
    const gateway = error.status >= 500 && error.code === 'HTTP_' + error.status
    if (error.code === 'UPLOAD_CANCELLED' || (error.status > 0 && !gateway)) throw error
  }
  // Lost response, timeout or truncated JSON. Never reconstruct or repeat the mutation.
  const row = await operation(id).catch(() => undefined)
  if (row?.status === 'succeeded' && row.result !== undefined) return row.result as T
  if (row?.status === 'cancelled' || (row?.status === 'cancelling' && !row.job_id)) throw cancelled()
  if (row?.status === 'succeeded') {
    const completed = new ApiError(0, 'OPERATION_COMPLETED', tr('操作已完成，请刷新查看结果'), id)
    completed.operationId = id
    throw completed
  }
  const uncertain = new ApiError(0, 'OPERATION_PENDING', tr('请在任务中心核对操作结果，请勿重复提交'), id)
  uncertain.operationId = id
  throw uncertain
}

function tracked(url: string): boolean {
  // Match the actual destination after scopedUrl. Unbound /current requests have no writable target.
  const path = url.split('?')[0]
  const project = path.match(/^\/api\/sessions\/[^/]+\/(.+)$/)
  if (project) return !/^(?:drafts(?:\/|$)|operations(?:\/|$)|renew$|transfer$|abort$)/.test(project[1])
  if (path === '/api/prompts/confirm-target' || path === '/api/projects/pick-files'
      || path.endsWith('/packages/reveal')) return false
  return /^\/api\/(?:projects|backups|fonts|jobs|prompts|scheduled|configs|quota|settings\/sdk)(?:\/|$)/.test(path)
}

async function request<T>(method: string, url: string, body?: unknown, signal?: AbortSignal,
                          operationId?: string): Promise<T> {
  const target = scopedUrl(url)
  const headers: Record<string, string> = body !== undefined ? { 'Content-Type': 'application/json' } : {}
  const payload = body === undefined ? undefined : JSON.stringify(body)
  const options = { method, signal, headers, body: payload }
  if (method === 'GET') return json<T>(target, options)
  if (!tracked(target)) {
    const attempt = json<T>(target, options)
    // The shell and private draft store manage their own leases and persistence.
    const control = /^\/api\/(?:events\/subscriptions|sessions(?:$|\/[^/]+(?:$|\/(?:renew|abort|transfer|drafts\/)))|home\/drafts\/|transfers\/)/.test(target)
    return control ? attempt : writing(attempt)
  }
  // Live requests only. Do not put this key or any payload into browser storage.
  const key = JSON.stringify([operationId, method, target, payload])
  const existing = pending.get(key)
  if (existing) return existing as Promise<T>
  const id = operationId || newOperationId()
  headers['X-Operation-ID'] = id
  const attempt = initialize().then(() =>
    json<T>(target, options).catch(error => recover<T>(id, error))
  ).finally(() => pending.delete(key))
  pending.set(key, attempt)
  return attempt
}

type Progress = (pct: number, loaded?: number, total?: number) => void

function transfer<T>(url: string, form: FormData, onProgress: Progress, headers?: Record<string, string>) {
  const xhr = new XMLHttpRequest()
  const promise = new Promise<T>((resolve, reject) => {
    xhr.open('POST', url)
    if (headers) for (const [key, value] of Object.entries(headers)) xhr.setRequestHeader(key, value)
    xhr.upload.onprogress = e => {
      const total = e.lengthComputable && e.total > 0 ? e.total : undefined
      onProgress(total ? e.loaded / total : 0, e.loaded, total)
    }
    xhr.onload = () => {
      let data: unknown = null
      try { data = JSON.parse(xhr.responseText) } catch { /* Non-JSON error or lost reply */ }
      if (xhr.status >= 200 && xhr.status < 300) {
        if (headers && data === null) reject(new TypeError('Incomplete response'))
        else resolve(data as T)
      } else reject(toApiError(xhr.status, xhr.statusText, data))
    }
    xhr.onabort = () => reject(cancelled())
    xhr.onerror = xhr.ontimeout = () => reject(new ApiError(0, 'NETWORK', tr('网络错误'), ''))
    xhr.send(form)
  })
  return { promise, abort: () => xhr.abort() }
}

function upload<T>(url: string, form: FormData, onProgress?: Progress, id = newOperationId()) {
  const path = scopedUrl(url)
  const fields: Record<string, string> = Object.create(null)
  const files: { field: string; name: string; size: number }[] = []
  const snapshot = new FormData()
  form.forEach((part, field) => {
    snapshot.append(field, part)
    if (typeof part === 'string') fields[field] = part
    else files.push({ field, name: part.name, size: part.size })
  })
  let stop: (() => void) | undefined
  let stopping = false
  const run = async () => {
    await initialize()
    if (stopping) throw cancelled()
    const scope = path.match(/^\/api\/sessions\/[^/]+/)?.[0] ?? '/api'
    const registration = await json<OperationReceipt & { permit?: string }>(scope + '/operations', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path, operation_id: id, document_id: documentId, fields, files }),
    })
    if (!registration.permit || registration.operation_id !== id) {
      if (registration.operation_id === id && registration.status === 'succeeded'
          && registration.result !== undefined) return registration.result as T
      throw new ApiError(409, 'OPERATION_PENDING', tr('请在任务中心核对操作结果，请勿重复提交'), id)
    }
    if (stopping) {
      await cancelOperation(id)
      throw cancelled()
    }
    const headers = { 'X-Operation-ID': id, 'X-Document-ID': documentId, 'X-Upload-Permit': registration.permit }
    if (!onProgress) return json<T>(path, { method: 'POST', headers, body: snapshot })
    const handle = transfer<T>(path, snapshot, onProgress, headers)
    stop = handle.abort
    return handle.promise
  }
  const promise = writing(run().catch(error => recover<T>(id, error))).finally(() => { stop = undefined })
  return {
    promise, operationId: id,
    abort() {
      if (stopping) return
      stopping = true
      // A late cancel must not hide a job already committed. Keep listening for its receipt.
      if (stop) void cancelOperation(id).then(row => {
        if (row.status === 'cancelled' || (row.status === 'cancelling' && !row.job_id)) stop?.()
      }).catch(() => { /* The original request is still authoritative. */ })
    },
  }
}

export const api = {
  operation, cancelOperation,
  async recentOperations(uploads = false) {
    await initialize()
    return json<{ operations: OperationReceipt[] }>(operations + (uploads ? '?uploads=true' : ''), { method: 'GET' })
  },
  get: <T>(url: string, signal?: AbortSignal) => request<T>('GET', url, undefined, signal),
  post: <T>(url: string, body?: unknown, id?: string) => request<T>('POST', url, body, undefined, id),
  put: <T>(url: string, body?: unknown, id?: string) => request<T>('PUT', url, body, undefined, id),
  patch: <T>(url: string, body?: unknown, id?: string) => request<T>('PATCH', url, body, undefined, id),
  del: <T>(url: string, id?: string) => request<T>('DELETE', url, undefined, undefined, id),
  postForm<T>(url: string, form: FormData, id?: string): Promise<T> {
    if (tracked(scopedUrl(url))) return upload<T>(url, form, undefined, id).promise
    return writing(json<T>(scopedUrl(url), { method: 'POST', body: form }))
  },
  postFormProgress<T>(url: string, form: FormData, onProgress: Progress, id?: string) {
    if (tracked(scopedUrl(url))) return upload<T>(url, form, onProgress, id)
    const handle = transfer<T>(scopedUrl(url), form, onProgress)
    return { ...handle, promise: writing(handle.promise), operationId: '' }
  },
}

/** 上传被用户中断（UPLOAD_CANCELLED）——按非错误处理，不上抛错误提示 */
export function isUploadCancelled(e: unknown): boolean {
  return e instanceof ApiError && e.code === 'UPLOAD_CANCELLED'
}

/** 复制到剪贴板（clipboard API 不可用时回退 execCommand，兼容 pywebview 环境） */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch { /* 继续回退 */ }
  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.cssText = 'position:fixed;opacity:0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  } catch {
    return false
  }
}

/** 带复制按钮的复制操作 + 结果提示（alert 内复制按钮共用） */
export async function copyWithFeedback(message: MessageApi, text: string): Promise<void> {
  if (await copyText(text)) message.success(tr('已复制'))
  else message.warning(tr('复制失败，请手动选择文本复制'))
}

/** 在 message.error 中展示错误（含可折叠 detail） */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.detail ? `${e.message}\n${e.detail}` : e.message
  return String(e)
}

/** 统一错误提示：10000ms + closable + 复制按钮（全项目规范，不再逐页写 duration） */
export function toastError(message: MessageApi, e: unknown): void {
  if (e instanceof ApiError && e.code === 'PROMPT_CONFIRM_REQUIRED' && !e.detail) return
  const text = errorText(e)
  message.error(() => h('div', {
    style: 'display: flex; align-items: flex-start; gap: 8px; max-width: 560px',
  }, [
    h('span', {
      style: 'white-space: pre-wrap; word-break: break-all; user-select: text',
    }, text),
    h(NButton, {
      size: 'tiny', quaternary: true, style: 'flex-shrink: 0',
      onClick: () => copyWithFeedback(message, text),
    }, () => tr('复制')),
  ]), { duration: 10000, closable: true })
}

/** 统一成功提示：默认时长 */
export function toastOk(message: MessageApi, text: string): void {
  message.success(text)
}
