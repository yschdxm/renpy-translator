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

it('桌面拖放整组匹配才使用路径，超时或缺件保留完整文件，旧回调失效', async () => {
  vi.useFakeTimers()
  const enable = vi.fn(async () => {})
  vi.stubGlobal('pywebview', { api: { enable_package_drop: enable } })
  const w = area()
  const files = [new File(['a'], 'a.apk'), new File(['b'], 'b.rpa')]
  const paths = ['D:\\a.apk', 'D:\\b.rpa']
  function drop() {
    const event = Object.assign(new Event('drop', { bubbles: true }), { dataTransfer: { files }, rtPackageId: '' })
    w.get('button').element.dispatchEvent(event)
    expect(event.rtPackageId).toBeTruthy()
    return (paths: string[]) => window.dispatchEvent(new CustomEvent('rt-package-drop',
      { detail: { paths, token: event.rtPackageId } }))
  }
  expect(enable).toHaveBeenCalledOnce()
  const old = drop()
  const current = drop()
  old(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
  current(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([paths])
  expect(w.emitted('update:modelValue')?.at(-1)).toEqual([null])
  drop()([paths[0]])
  expect(w.emitted('update:modelValue')?.at(-1)).toEqual([files[0]])
  expect(w.emitted('update:companions')?.at(-1)).toEqual([[files[1]]])
  const late = drop()
  vi.advanceTimersByTime(900)
  late(paths)
  expect(w.emitted('update:paths')?.at(-1)).toEqual([[]])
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
