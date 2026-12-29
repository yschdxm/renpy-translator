import { tr, uiLocale } from '../i18n'
/** API 客户端：统一错误形状（响亮失败——含 detail/traceback 直达 UI） */
import { h } from 'vue'
import { NButton } from 'naive-ui'
import type { MessageApi } from 'naive-ui'

export class ApiError extends Error {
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

async function request<T>(method: string, url: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const resp = await fetch(url, {
    method,
    signal,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!resp.ok) await throwResponseError(resp)
  return resp.json() as Promise<T>
}

export const api = {
  get: <T>(url: string, signal?: AbortSignal) => request<T>('GET', url, undefined, signal),
  post: <T>(url: string, body?: unknown) => request<T>('POST', url, body),
  put: <T>(url: string, body?: unknown) => request<T>('PUT', url, body),
  patch: <T>(url: string, body?: unknown) => request<T>('PATCH', url, body),
  del: <T>(url: string) => request<T>('DELETE', url),
  /** multipart 表单（文件上传；不能设 Content-Type，浏览器自带 boundary） */
  postForm: async <T>(url: string, form: FormData): Promise<T> => {
    const resp = await fetch(url, { method: 'POST', body: form })
    if (!resp.ok) await throwResponseError(resp)
    return resp.json() as Promise<T>
  },
  /** 带上传进度的 multipart（fetch 不支持上传进度，用 XHR）。
   *  返回 promise 与 abort：abort() 中断上传，promise 以
   *  UPLOAD_CANCELLED 拒绝（调用方按非错误处理）。 */
  postFormProgress<T>(url: string, form: FormData,
                      onProgress: (pct: number, loaded?: number, total?: number) => void): {
    promise: Promise<T>
    abort: () => void
  } {
    const xhr = new XMLHttpRequest()
    const promise = new Promise<T>((resolve, reject) => {
      xhr.open('POST', url)
      xhr.upload.onprogress = (e) => {
        const total = e.lengthComputable && e.total > 0 ? e.total : undefined
        onProgress(total ? e.loaded / total : 0, e.loaded, total)
      }
      xhr.onload = () => {
        let data: unknown = null
        try { data = JSON.parse(xhr.responseText) } catch { /* 非 JSON */ }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data as T)
        } else {
          reject(toApiError(xhr.status, xhr.statusText, data))
        }
      }
      xhr.onabort = () =>
        reject(new ApiError(0, 'UPLOAD_CANCELLED', tr('上传已取消'), ''))
      xhr.onerror = () => reject(new ApiError(0, 'NETWORK', tr('网络错误'), ''))
      xhr.send(form)
    })
    return { promise, abort: () => xhr.abort() }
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
