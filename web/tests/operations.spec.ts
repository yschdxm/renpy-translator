import { afterEach, expect, it, vi } from 'vitest'
import { api } from '../src/api/client'

afterEach(() => { vi.unstubAllGlobals() })

it('明确的业务失败即使是 HTTP 500 也保留原始错误，不当作丢包', async () => {
  const fetcher = vi.fn(async (url: string) => url === '/api/operations'
    ? Response.json({ operations: [] })
    : Response.json({ error: { code: 'SAVE_FAILED', message: '开关保存失败', detail: 'fixture' } }, { status: 500 }))
  vi.stubGlobal('fetch', fetcher)
  await expect(api.put('/api/sessions/abc/translate-options', {})).rejects.toMatchObject({
    status: 500, code: 'SAVE_FAILED', message: '开关保存失败', detail: 'fixture',
  })
  expect(fetcher.mock.calls.some(([url]) => url.startsWith('/api/operations/'))).toBe(false)
})

it('丢回包只查询原操作，同时提交复用一次请求', async () => {
  const writes: string[] = []
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/operations') return Response.json({ operations: [] })
    if (url.startsWith('/api/operations/')) {
      expect(url).toBe('/api/operations/' + writes[0])
      return Response.json({ operation_id: writes[0], status: 'succeeded', result: { job_id: 'existing' } })
    }
    writes.push(new Headers(init?.headers).get('X-Operation-ID') || '')
    throw new TypeError('lost')
  })
  vi.stubGlobal('fetch', fetcher)
  const start = () => api.post('/api/sessions/' + 'a'.repeat(32) + '/texts/ui/translate-all', { rows: [1] })
  const attempts = [start(), start()]
  expect(window.rtHasPendingWrites?.()).toBe(true)
  expect(await Promise.all(attempts)).toEqual([{ job_id: 'existing' }, { job_id: 'existing' }])
  expect(window.rtHasPendingWrites?.()).toBe(false)
  expect(writes).toEqual([expect.stringMatching(/^[a-f0-9]{32}$/)])
})

it('私有草稿不经过操作登记', async () => {
  const f = vi.fn(async () => Response.json({ ok: true }))
  vi.stubGlobal('fetch', f)
  for (const path of ['/api/sessions/test/drafts/read', '/api/home/drafts/save', '/api/drafts/save'])
    await api.post(path, { text: 'private' })
  expect(f).toHaveBeenCalledTimes(3)
  for (const [, options] of f.mock.calls as unknown as [string, RequestInit][])
    expect(new Headers(options.headers).has('X-Operation-ID')).toBe(false)
})


it('上传先登记，丢回包后不重复传文件，查询只带操作编号', async () => {
  const id = '1'.repeat(32)
  const file = new File(['abc'], 'fixture.zip')
  const form = new FormData()
  form.append('name', 'demo')
  form.append('file', file)
  const order: string[] = []
  let doc = ''
  const fetcher = vi.fn(async (url: string, init: RequestInit) => {
    if (url === '/api/operations' && init.method === 'GET') return Response.json({ operations: [] })
    order.push(url)
    if (url === '/api/operations') {
      const body = JSON.parse(String(init.body))
      doc = body.document_id
      expect(body).toEqual({ operation_id: id, document_id: expect.stringMatching(/^[a-f0-9]{32}$/),
        path: '/api/projects/import', fields: { name: 'demo' },
        files: [{ field: 'file', name: file.name, size: 3 }] })
      return Response.json({ operation_id: id, permit: 'one-use', status: 'ready' })
    }
    if (url === '/api/projects/import') {
      expect(init.body).toBeInstanceOf(FormData)
      expect((init.body as FormData).get('name')).toBe('demo')
      expect(init.headers).toEqual({ 'X-Operation-ID': id, 'X-Upload-Permit': 'one-use', 'X-Document-ID': doc })
      return new Response('{', { status: 200 })
    }
    return Response.json({ operation_id: id, status: 'succeeded', result: { job_id: 'job' } })
  })
  vi.stubGlobal('fetch', fetcher)
  const result = api.postForm('/api/projects/import', form, id)
  expect(window.rtHasPendingWrites?.()).toBe(true)
  form.set('name', 'another')
  await expect(result).resolves.toEqual({ job_id: 'job' })
  expect(window.rtHasPendingWrites?.()).toBe(false)
  expect(order).toEqual(['/api/operations', '/api/projects/import', '/api/operations/' + id])
})

it('超时后只查询，未确认结果带原操作编号', async () => {
  const id = '2'.repeat(32)
  const calls: string[] = []
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/operations') return Response.json({ operations: [] })
    calls.push(url)
    if (url.startsWith('/api/operations/')) return Response.json({ operation_id: id, status: 'unknown' })
    throw new DOMException('timeout', 'TimeoutError')
  }))
  await expect(api.post('/api/jobs/abc/resume', undefined, id))
    .rejects.toMatchObject({ code: 'OPERATION_PENDING', operationId: id })
  expect(calls).toEqual(['/api/jobs/abc/resume', '/api/operations/' + id])
})

it.each([true, false])('XHR 在服务端裁决后才中止，允许取消 %s', async allowed => {
  const id = '3'.repeat(32)
  let xhr!: Upload
  class Upload {
    upload = {}
    headers: Record<string, string> = {}
    onabort?: () => void
    onload?: () => void
    abort = vi.fn(() => this.onabort?.())
    status = 200
    responseText = '{"job_id":"job"}'
    open() { xhr = this }
    setRequestHeader(key: string, value: string) { this.headers[key] = value }
    send = vi.fn()
  }
  vi.stubGlobal('XMLHttpRequest', Upload)
  let decisions = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit) => {
    if (url === '/api/operations' && init.method === 'GET') return Response.json({ operations: [] })
    if (url === '/api/operations') return Response.json({ operation_id: id, permit: 'one-use' })
    expect(url).toBe('/api/operations/' + id + '/cancel')
    decisions++
    return allowed ? Response.json({ operation_id: id, status: 'cancelling' })
      : Response.json({ error: { code: 'NOT_CANCELLABLE' } }, { status: 409 })
  }))
  const form = new FormData()
  form.append('file', new File(['abc'], 'fixture.zip'))
  const handle = api.postFormProgress('/api/projects/import', form, () => {}, id)
  const outcome = handle.promise.catch(e => e)
  expect(handle.operationId).toBe(id)
  await vi.waitFor(() => expect(xhr?.send).toHaveBeenCalledTimes(1))
  expect(xhr.headers['X-Upload-Permit']).toBe('one-use')
  handle.abort()
  handle.abort()
  await vi.waitFor(() => expect(decisions).toBe(1))
  if (allowed) expect(await outcome).toMatchObject({ code: 'UPLOAD_CANCELLED' })
  else {
    xhr.onload?.()
    expect(await outcome).toEqual({ job_id: 'job' })
    expect(xhr.abort).not.toHaveBeenCalled()
  }
})


it('查询返回不属于原操作的回执时不接管其他任务', async () => {
  const id = '4'.repeat(32)
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/operations') return Response.json({ operations: [] })
    if (url.endsWith(id)) return Response.json({
      operation_id: '5'.repeat(32), status: 'succeeded', result: { job_id: 'another' },
    })
    throw new TypeError('lost')
  }))
  await expect(api.post('/api/jobs/example/resume', undefined, id))
    .rejects.toMatchObject({ code: 'OPERATION_PENDING', operationId: id })
})


it('项目文档先固定 sid，再为真实业务地址握手和登记上传', async () => {
  const sid = 'a'.repeat(32)
  const base = '/api/sessions/' + sid
  const frame = document.createElement('iframe')
  frame.dataset.sid = sid
  frame.dataset.project = 'sample'
  const binding = vi.spyOn(window, 'frameElement', 'get').mockReturnValue(frame)
  const calls: string[] = []
  const fetcher = vi.fn(async (url: string, options: RequestInit) => {
    calls.push(url)
    if (url === '/api/operations') return Response.json({ operations: [] })
    if (url === base + '/operations') {
      const data = JSON.parse(String(options.body))
      expect(data.path).toBe(base + '/import/texts')
      return Response.json({ operation_id: data.operation_id, permit: 'ticket' })
    }
    const headers = new Headers(options.headers)
    expect(headers.get('X-Operation-ID')).toMatch(/^[0-9a-f]{32}$/)
    if (url.endsWith('/import/texts')) expect(headers.get('X-Upload-Permit')).toBe('ticket')
    return Response.json({ ok: true })
  })
  try {
    vi.resetModules()
    vi.stubGlobal('fetch', fetcher)
    const { api: scoped } = await import('../src/api/client')
    const save = () => scoped.patch('/api/current/texts/ui/1', { translated_text: 'fixture' })
    await Promise.all([save(), save()])
    const form = new FormData()
    form.append('file', new File(['{}'], 'fixture.json'))
    await scoped.postForm('/api/current/import/texts', form)
    expect(calls).toEqual(['/api/operations', base + '/texts/ui/1', base + '/operations', base + '/import/texts'])
  } finally {
    binding.mockRestore()
    vi.resetModules()
  }
})

it('查询确认已成功但没有可安全重放的响应时明确提示已完成', async () => {
  const id = '9'.repeat(32)
  const fetcher = vi.fn(async (url: string) => {
    if (url === '/api/operations') return Response.json({ operations: [] })
    if (url.endsWith(id)) return Response.json({ operation_id: id, status: 'succeeded' })
    throw new TypeError('lost')
  })
  vi.stubGlobal('fetch', fetcher)
  await expect(api.post('/api/projects/example/rename', {}, id)).rejects.toMatchObject({
    code: 'OPERATION_COMPLETED', operationId: id,
  })
  expect(fetcher.mock.calls.filter(([url]) => url.includes('rename'))).toHaveLength(1)
})

it('窗口保护覆盖没有操作回执的写入，查询与租约续期不阻止关闭', async () => {
  const {api} = await import('../src/api/client')
  let finish!: (response: Response) => void
  const slow = new Promise<Response>(resolve => { finish = resolve })
  vi.stubGlobal('fetch', (url: string) => url === '/api/settings' ? slow : Promise.resolve(Response.json({})))
  const read = api.get('/api/projects')
  const renew = api.post('/api/sessions/abc/renew')
  expect(window.rtHasPendingWrites?.()).toBe(false)
  const write = api.put('/api/settings', {})
  expect(window.rtHasPendingWrites?.()).toBe(true)
  await Promise.all([read, renew])
  expect(window.rtHasPendingWrites?.()).toBe(true)
  finish(Response.json({error:{code:'FAIL', message:'conflict'}},{status:409}))
  await expect(write).rejects.toMatchObject({status:409})
  expect(window.rtHasPendingWrites?.()).toBe(false)
})
