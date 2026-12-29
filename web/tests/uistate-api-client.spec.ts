import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { isVNode } from 'vue'
import type { MessageApi } from 'naive-ui'
import {
  ApiError,
  api,
  copyText,
  copyWithFeedback,
  errorText,
  isUploadCancelled,
  toastError,
  toastOk,
} from '../src/api/client'
import { isGui, nativeReady, openFolder, openUrl, pickDirectory, pickZip } from '../src/api/native'

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    statusText: status === 200 ? 'OK' : 'Error',
    headers: { 'Content-Type': 'application/json', ...headers },
  })
}

class FakeXHR {
  static instances: FakeXHR[] = []
  method = ''
  url = ''
  status = 0
  statusText = ''
  responseText = ''
  sentBody: unknown = null
  aborted = false
  upload = {
    onprogress: null as ((e: ProgressEvent) => void) | null,
  }
  onload: (() => void) | null = null
  onabort: (() => void) | null = null
  onerror: (() => void) | null = null

  constructor() {
    FakeXHR.instances.push(this)
  }

  open(method: string, url: string) {
    this.method = method
    this.url = url
  }

  send(body: unknown) {
    this.sentBody = body
  }

  abort() {
    this.aborted = true
    this.onabort?.()
  }

  emitProgress(loaded: number, total: number, lengthComputable = true) {
    this.upload.onprogress?.({ loaded, total, lengthComputable } as ProgressEvent)
  }

  emitLoad(status: number, body: string, statusText = 'Status') {
    this.status = status
    this.statusText = statusText
    this.responseText = body
    this.onload?.()
  }

  emitError() {
    this.onerror?.()
  }
}

function makeMessageApi(): MessageApi {
  return {
    success: vi.fn(),
    warning: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    loading: vi.fn(),
    create: vi.fn(),
    destroyAll: vi.fn(),
  } as unknown as MessageApi
}

beforeEach(() => {
  FakeXHR.instances = []
  vi.stubGlobal('XMLHttpRequest', FakeXHR)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  delete window.pywebview
})

describe('api/client request helpers', () => {
  it('按方法发送 JSON 与可选 AbortSignal', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(jsonResponse({ ok: true })))
    vi.stubGlobal('fetch', fetchMock)

    const ctrl = new AbortController()
    await expect(api.get('/api/a', ctrl.signal)).resolves.toEqual({ ok: true })
    expect(fetchMock).toHaveBeenLastCalledWith('/api/a', {
      method: 'GET',
      signal: ctrl.signal,
      headers: {},
      body: undefined,
    })

    await api.post('/api/b', { name: 'demo' })
    expect(fetchMock).toHaveBeenLastCalledWith('/api/b', {
      method: 'POST',
      signal: undefined,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'demo' }),
    })

    await api.put('/api/c', { x: 1 })
    expect(fetchMock).toHaveBeenLastCalledWith('/api/c', {
      method: 'PUT',
      signal: undefined,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x: 1 }),
    })

    await api.patch('/api/d', { y: 2 })
    expect(fetchMock).toHaveBeenLastCalledWith('/api/d', {
      method: 'PATCH',
      signal: undefined,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ y: 2 }),
    })

    await api.del('/api/e')
    expect(fetchMock).toHaveBeenLastCalledWith('/api/e', {
      method: 'DELETE',
      signal: undefined,
      headers: {},
      body: undefined,
    })
  })

  it('翻译已知错误和校验提示，保留用户配置名及原始校验详情', async () => {
    const detail = [{ loc: ['body', 'ui_locale'], msg: 'Value error, 请选择支持的语言' }]
    vi.stubGlobal('fetch', vi.fn()
      .mockResolvedValueOnce(jsonResponse({ error: { code: 'NOT_FOUND', message: '配置不存在: 取消' } }, 404))
      .mockResolvedValueOnce(jsonResponse({ detail }, 422))
      .mockResolvedValueOnce(jsonResponse({ error: { code: 'JOB_ACTIVE', message: '无法同时执行，请等待「Demo」结束后再试' } }, 409))
      .mockResolvedValueOnce(jsonResponse({ error: { code: 'UI_LOCALE_FIXED', message: '软件语言已更改，请重新加载偏好设置' } }, 409)))
    try {
      await applyPreferences({ ui_locale: 'en' })
      await expect(api.get('/a')).rejects.toMatchObject({ message: 'Configuration not found: 取消' })
      await expect(api.get('/b')).rejects.toMatchObject({
        message: 'Select a supported language', detail: JSON.stringify(detail),
      })
      await expect(api.post('/busy')).rejects.toMatchObject({
        code: 'JOB_ACTIVE', status: 409, message: expect.stringContaining('Conflict · Demo'),
      })
      await expect(api.get('/c')).rejects.toMatchObject({ message: 'The app language has changed. Reload the page.' })
    } finally {
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('解析标准 error 结构、FastAPI detail、非 JSON 响应和错误编号', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(
        { error: { code: 'BAD_KEY', message: '密钥无效', detail: '401 Unauthorized' } },
        401,
        { 'X-Error-ID': 'ERR-42' },
      ))
      .mockResolvedValueOnce(jsonResponse({ error: {} }, 500))
      .mockResolvedValueOnce(jsonResponse({ detail: '参数缺失' }, 422))
      .mockResolvedValueOnce(jsonResponse({ detail: [{ loc: ['body'], msg: 'required' }] }, 422))
      .mockResolvedValueOnce(new Response('gateway down', { status: 502, statusText: 'Bad Gateway' }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/e1')).rejects.toMatchObject({
      name: 'Error',
      status: 401,
      code: 'BAD_KEY',
      message: '密钥无效（错误编号 ERR-42）',
      detail: '401 Unauthorized',
    })
    await expect(api.get('/e2')).rejects.toMatchObject({
      status: 500,
      code: 'HTTP_500',
      message: 'Error',
      detail: '',
    })
    await expect(api.get('/e3')).rejects.toMatchObject({
      status: 422,
      code: 'HTTP_422',
      message: '参数缺失',
      detail: '',
    })
    await expect(api.get('/e4')).rejects.toMatchObject({
      status: 422,
      code: 'HTTP_422',
      message: JSON.stringify([{ loc: ['body'], msg: 'required' }]),
    })
    await expect(api.get('/e5')).rejects.toMatchObject({
      status: 502,
      code: 'HTTP_502',
      message: 'Bad Gateway',
      detail: '',
    })
  })

  it('postForm 发送 FormData 且不覆盖 Content-Type，失败时抛 ApiError', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ id: 'job-1' }))
      .mockResolvedValueOnce(jsonResponse({ error: { code: 'TOO_LARGE', message: '文件过大' } }, 413))
    vi.stubGlobal('fetch', fetchMock)

    const form = new FormData()
    form.append('file', new Blob(['hello']), 'a.zip')
    await expect(api.postForm('/api/upload', form)).resolves.toEqual({ id: 'job-1' })
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/upload', { method: 'POST', body: form })

    await expect(api.postForm('/api/upload', form)).rejects.toMatchObject({
      status: 413,
      code: 'TOO_LARGE',
      message: '文件过大',
    })
  })
})

describe('api/client postFormProgress', () => {
  it('报告可计算进度并在 2xx 返回解析后的 JSON', async () => {
    const form = new FormData()
    const onProgress = vi.fn()
    const handle = api.postFormProgress<{ job_id: string }>('/api/up', form, onProgress)
    const xhr = FakeXHR.instances[0]
    expect(xhr.method).toBe('POST')
    expect(xhr.url).toBe('/api/up')
    expect(xhr.sentBody).toBe(form)

    xhr.emitProgress(50, 100, false)
    expect(onProgress).toHaveBeenCalledWith(0, 50, undefined)
    xhr.emitProgress(25, 100, true)
    xhr.emitProgress(100, 100, true)
    expect(onProgress).toHaveBeenNthCalledWith(2, 0.25, 25, 100)
    expect(onProgress).toHaveBeenNthCalledWith(3, 1, 100, 100)

    xhr.emitLoad(200, JSON.stringify({ job_id: 'j9' }))
    await expect(handle.promise).resolves.toEqual({ job_id: 'j9' })
  })

  it('非 2xx、非 JSON 错误体、网络错误与主动取消均按约定拒绝', async () => {
    const form = new FormData()

    const h1 = api.postFormProgress('/api/up1', form, () => {})
    FakeXHR.instances[0].emitLoad(500, JSON.stringify({ error: { code: 'E500', message: '爆炸', detail: 'tb' } }), 'Internal')
    await expect(h1.promise).rejects.toMatchObject({ status: 500, code: 'E500', message: '爆炸', detail: 'tb' })

    const h2 = api.postFormProgress('/api/up2', form, () => {})
    FakeXHR.instances[1].emitLoad(503, 'not-json', 'Unavailable')
    await expect(h2.promise).rejects.toMatchObject({ status: 503, code: 'HTTP_503', message: 'Unavailable' })

    const h3 = api.postFormProgress('/api/up3', form, () => {})
    FakeXHR.instances[2].emitError()
    const err3 = await h3.promise.catch((e) => e)
    expect(err3).toBeInstanceOf(ApiError)
    expect(err3).toMatchObject({ status: 0, code: 'NETWORK', message: '网络错误' })
    expect(isUploadCancelled(err3)).toBe(false)

    const h4 = api.postFormProgress('/api/up4', form, () => {})
    h4.abort()
    const err4 = await h4.promise.catch((e) => e)
    expect(FakeXHR.instances[3].aborted).toBe(true)
    expect(isUploadCancelled(err4)).toBe(true)
    expect(err4).toMatchObject({ status: 0, code: 'UPLOAD_CANCELLED', message: '上传已取消' })
    expect(isUploadCancelled(new Error('other'))).toBe(false)
  })
})

describe('api/client clipboard and toast helpers', () => {
  it('copyText 优先使用 clipboard API，失败时回退 execCommand', async () => {
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('denied'))
    vi.stubGlobal('navigator', { clipboard: { writeText } })

    await expect(copyText('hello')).resolves.toBe(true)
    expect(writeText).toHaveBeenCalledWith('hello')

    // jsdom 未实现 execCommand，手动定义以模拟 pywebview 回退环境
    const exec = vi.fn().mockReturnValueOnce(true).mockReturnValueOnce(false).mockImplementationOnce(() => {
      throw new Error('blocked')
    })
    Object.defineProperty(document, 'execCommand', { value: exec, configurable: true })

    await expect(copyText('fallback-ok')).resolves.toBe(true)
    expect(exec).toHaveBeenCalledWith('copy')
    expect(document.querySelector('textarea')).toBeNull()

    writeText.mockRejectedValueOnce(new Error('denied'))
    await expect(copyText('fallback-fail')).resolves.toBe(false)

    writeText.mockRejectedValueOnce(new Error('denied'))
    await expect(copyText('fallback-throw')).resolves.toBe(false)
  })

  it('copyWithFeedback、errorText、toastError 和 toastOk 行为正确', async () => {
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('no'))
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    Object.defineProperty(document, 'execCommand', { value: vi.fn(() => false), configurable: true })

    const msg = makeMessageApi()
    await copyWithFeedback(msg, 'abc')
    expect(msg.success).toHaveBeenCalledWith('已复制')

    await copyWithFeedback(msg, 'def')
    expect(msg.warning).toHaveBeenCalledWith('复制失败，请手动选择文本复制')

    expect(errorText(new ApiError(500, 'E', '失败', '堆栈'))).toBe('失败\n堆栈')
    expect(errorText(new ApiError(400, 'E', '失败', ''))).toBe('失败')
    expect(errorText('plain error')).toBe('plain error')

    toastOk(msg, '保存成功')
    expect(msg.success).toHaveBeenCalledWith('保存成功')

    toastError(msg, new ApiError(500, 'E', '请求失败', '细节'))
    expect(msg.error).toHaveBeenCalledTimes(1)
    const [render, opts] = (msg.error as ReturnType<typeof vi.fn>).mock.calls[0]
    expect(opts).toEqual({ duration: 10000, closable: true })
    const vnode = render()
    expect(isVNode(vnode)).toBe(true)
    const children = vnode.children as ReturnType<typeof render>[]
    expect(children[0].children).toBe('请求失败\n细节')
    writeText.mockResolvedValueOnce(undefined)
    await children[1].props.onClick()
    expect(msg.success).toHaveBeenCalledWith('已复制')
  })
})

describe('api/native pywebview bridge', () => {
  it('浏览器模式 openUrl 使用 window.open，GUI 模式走原生桥', async () => {
    const openSpy = vi.spyOn(window, 'open').mockReturnValue(null)
    expect(isGui()).toBe(false)
    await openUrl('https://example.com')
    expect(openSpy).toHaveBeenCalledWith('https://example.com', '_blank', 'noopener')

    const bridge = {
      pick_directory: vi.fn().mockResolvedValue('D:/game'),
      pick_zip: vi.fn().mockResolvedValue('D:/game.zip'),
      open_folder: vi.fn().mockResolvedValue(undefined),
      open_url: vi.fn().mockResolvedValue(undefined),
    }
    window.pywebview = { api: bridge }
    expect(isGui()).toBe(true)
    await expect(nativeReady()).resolves.toBe(true)
    await expect(pickDirectory()).resolves.toBe('D:/game')
    await expect(pickZip()).resolves.toBe('D:/game.zip')
    await openFolder('D:/game')
    await openUrl('https://example.org')
    expect(bridge.open_folder).toHaveBeenCalledWith('D:/game')
    expect(bridge.open_url).toHaveBeenCalledWith('https://example.org')
  })

  it('无 pywebview 时等待超时退回浏览器模式，且原生对话框返回 null', async () => {
    vi.resetModules()
    vi.useFakeTimers()
    const freshNative = await import('../src/api/native')
    const readyPromise = freshNative.nativeReady()
    vi.advanceTimersByTime(2000)
    await expect(readyPromise).resolves.toBe(false)
    await expect(freshNative.pickDirectory()).resolves.toBeNull()
    await expect(freshNative.pickZip()).resolves.toBeNull()
    await expect(freshNative.openFolder('D:/game')).resolves.toBeUndefined()
    vi.useRealTimers()
  })

  it('pywebviewready 事件触发时 nativeReady 立即返回 true', async () => {
    vi.resetModules()
    const freshNative = await import('../src/api/native')
    const readyPromise = freshNative.nativeReady()
    window.dispatchEvent(new Event('pywebviewready'))
    await expect(readyPromise).resolves.toBe(true)
  })
})
