import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import FileDropSelect from '../src/components/FileDropSelect.vue'
import { api } from '../src/api/client'

vi.mock('../src/api/client', () => ({ api: { post: vi.fn() } }))

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  vi.clearAllMocks()
})

function area(game = true) {
  return mount(FileDropSelect, {
    props: {
      local: true, systemPicker: true, modelValue: null, paths: [],
      companions: game ? [] : undefined,
    },
  })
}

it('原生选包暂不可用可重试，路径被拒可改为上传，取消不报错', async () => {
  const pick = vi.fn().mockResolvedValueOnce(null).mockResolvedValueOnce({error:'unavailable'})
    .mockResolvedValueOnce({error:'invalid'}).mockResolvedValueOnce({paths:['D:/new.zip'],ticket:'a'.repeat(64)})
  vi.stubGlobal('pywebview', {api:{pick_package:pick, claim_package:vi.fn()}})
  const w = area()
  const click = vi.spyOn(w.get('input').element, 'click').mockImplementation(() => {})
  const choose = async () => { await w.get('.package-picker').trigger('click'); await flushPromises() }
  await choose()
  expect(w.find('[role=alert]').exists()).toBe(false)
  await choose()
  expect(w.get('[role=alert]').text()).toContain('重试')
  expect(w.get('[role=alert]').text()).toContain('暂时无法选择本机文件')
  expect(click).not.toHaveBeenCalled()
  await w.get('[data-test=package-retry]').trigger('click')
  await flushPromises()
  expect(w.text()).toContain('文件选择已失效，请重新选择')
  await w.get('[data-test=package-upload]').trigger('click')
  expect(click).toHaveBeenCalledOnce()
  await choose()
  expect(w.find('[role=alert]').exists()).toBe(false)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([['D:/new.zip']])
  w.unmount()
})

it('原生票据五分钟失效，换选重置计时，失效同步清理路径', async () => {
  vi.useFakeTimers()
  const w = area()
  await w.setProps({selection:{operationId:'a'.repeat(32),ticket:'1'.repeat(64)},paths:['D:/old.apk']})
  vi.advanceTimersByTime(290000)
  await w.setProps({selection:{operationId:'b'.repeat(32),ticket:'2'.repeat(64)},paths:['D:/new.apk']})
  vi.advanceTimersByTime(11000)
  expect(w.emitted('update:paths')).toBeUndefined()
  vi.advanceTimersByTime(290000)
  await w.vm.$nextTick()
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  expect(w.emitted('update:selection')?.at(-1)).toEqual([undefined])
  expect(w.get('[role=alert]').text()).toContain('文件选择已失效，请重新选择')
  w.unmount()
})

it('桌面拖放整组匹配才使用路径，超时或缺件保留完整文件，旧回调失效', async () => {
  vi.useFakeTimers()
  const enable = vi.fn(async () => 'channel')
  const send = vi.fn()
  vi.stubGlobal('chrome', {webview:{postMessageWithAdditionalObjects:send}})
  vi.stubGlobal('pywebview', { api: { enable_package_drop: enable, claim_package: vi.fn() } })
  const w = area()
  const files = [new File(['a'], 'a.apk'), new File(['b'], 'b.rpa')]
  const paths = ['D:\\a.apk', 'D:\\b.rpa']
  function drop() {
    const event = Object.assign(new Event('drop', { bubbles: true }), { dataTransfer: { files } })
    w.get('button').element.dispatchEvent(event)
    const [[name,payload,marker], objects] = send.mock.calls.at(-1)!
    expect([name,marker]).toEqual(['pywebviewEventHandler','rt-package-drop'])
    expect(objects[0]).toBe(files[0])
    expect(objects[1]).toBe(files[1])
    const message = JSON.parse(payload)
    expect(message.nodeId).toBe('channel')
    expect(message.event.dataTransfer.files[0]).toEqual({name:files[0].name,size:1,lastModified:files[0].lastModified})
    const token = message.event.rtPackageId
    expect(token).toBeTruthy()
    return (paths: string[], ticket = 'a'.repeat(64)) => window.dispatchEvent(new CustomEvent('rt-package-drop',
      { detail: { paths, ticket, token } }))
  }
  await flushPromises()
  expect(enable).toHaveBeenCalledOnce()
  const old = drop()
  const current = drop()
  old(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  current(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([paths])
  expect(w.emitted('update:modelValue')?.at(-1)).toEqual([null])
  expect(w.emitted('update:selection')?.at(-1)).toEqual([{
    operationId: expect.stringMatching(/^[a-f0-9]{32}$/), ticket: 'a'.repeat(64), expiresAt: Date.now() + 300000,
  }])
  drop()(paths, '')
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  drop()([paths[0]])
  expect(w.emitted('update:modelValue')?.at(-1)).toEqual([files[0]])
  expect(w.emitted('update:companions')?.at(-1)).toEqual([[files[1]]])
  const late = drop()
  vi.advanceTimersByTime(900)
  late(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  expect(w.emitted('update:companions')?.at(-1)).toEqual([[files[1]]])
  send.mockImplementationOnce(() => { throw new Error('unsupported') })
  drop()
  expect(w.emitted('update:modelValue')?.at(-1)?.[0]).toBe(files[0])
  expect(w.emitted('update:companions')?.at(-1)).toEqual([[files[1]]])
  w.unmount()
})

it('浏览器拖放替换旧路径，系统选框不可用自动改用文件控件', async () => {
  const w = area(false)
  const file = new File(['first'], 'project.zip')
  await w.setProps({ paths: ['D:/old.zip'] })
  await w.get('button').trigger('drop', { dataTransfer: { files: [file, new File([], 'other.zip')] } })
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  expect(w.emitted('update:modelValue')?.at(-1)).toEqual([file])
  await w.setProps({ paths: [], modelValue: file })
  expect(w.text()).toContain('project.zip')
  const click = vi.spyOn(w.get('input').element, 'click').mockImplementation(() => {})
  vi.mocked(api.post).mockResolvedValueOnce({ paths: null })
  await w.get('button').trigger('click')
  await flushPromises()
  await w.get('button').trigger('click')
  expect(api.post).toHaveBeenCalledExactlyOnceWith('/api/projects/pick-files', { project: true })
  expect(click).toHaveBeenCalledTimes(2)
  w.unmount()
})

it('系统选框请求失败可继续选文件，关闭后的响应不覆盖下次选择', async () => {
  const failed = area()
  vi.mocked(api.post).mockRejectedValueOnce(new Error('unavailable'))
  const click = vi.spyOn(failed.get('input').element, 'click').mockImplementation(() => {})
  await failed.get('button').trigger('click')
  await flushPromises()
  expect(click).toHaveBeenCalledOnce()
  failed.unmount()

  const w = area()
  let done!: (value: unknown) => void
  vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => { done = resolve }))
  await w.get('button').trigger('click')
  await w.get('button').trigger('click')
  w.unmount()
  done({ paths: ['D:/old.zip'] })
  await flushPromises()
  expect(w.emitted('update:paths')).toBeUndefined()
  expect(api.post).toHaveBeenCalledTimes(2)
})
