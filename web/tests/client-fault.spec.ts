import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { reportClientFault } from '../src/lib/clientFault'

afterEach(() => {
  vi.restoreAllMocks()
  document.body.replaceChildren()
})

it('界面错误编号与脱敏上报一致，短时间去重，日志服务故障时保留可复制的提示', async () => {
  const now = vi.spyOn(Date, 'now').mockReturnValue(10000)
  const send = vi.spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(new Response('{}'))
    .mockResolvedValueOnce(new Response('', { status: 503 }))
    .mockRejectedValueOnce(new TypeError('offline'))
  const error = new TypeError('private-input')
  error.stack = 'TypeError: private-input\n    at render (http://localhost/assets/app.js:44:13?token=fixture)'
  reportClientFault('vue', error, 'private-component')
  reportClientFault('window', error)
  await flushPromises()
  expect(send).toHaveBeenCalledTimes(1)
  const [url, request] = send.mock.calls[0]
  expect(url).toBe('/api/logs/client')
  expect(request?.method).toBe('POST')
  const payload = JSON.parse(String(request?.body))
  expect(payload).toEqual({
    id: expect.stringMatching(/^[0-9a-f]{12}$/), source: 'vue', type: 'TypeError', frame: 'app.js:44:13',
  })
  const alert = () => document.querySelector<HTMLButtonElement>('[role=alert]')!
  expect(alert().textContent).toContain(payload.id)
  expect(alert().textContent).not.toContain('private')
  now.mockReturnValue(12000)
  reportClientFault('promise', 'private-reason')
  await flushPromises()
  expect(document.querySelectorAll('[role=alert]')).toHaveLength(1)
  expect(alert().textContent).toContain('日志服务不可用')
  expect(alert().textContent).toContain('promise Error')
  expect(send.mock.calls[1][1]?.body).not.toContain('private-reason')
  now.mockReturnValue(14000)
  error.name = 'private input'
  error.stack = ''
  reportClientFault('window', error)
  await flushPromises()
  expect(alert().textContent).toContain('window Error')
  expect(alert().textContent).not.toContain('private')
  alert().click()
  expect(alert()).toBeNull()
})
