import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { NButton, NInput, NModal } from 'naive-ui'
import PathsPage from '../src/pages/PathsPage.vue'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { nativeReady, pickDirectory } from '../src/api/native'
import { useSessionStore } from '../src/stores/session'

enableAutoUnmount(afterEach)

const messageSpy = {
  success: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
}

const runJobMock = vi.fn()

vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))

vi.mock('../src/api/native', () => ({
  nativeReady: vi.fn(async () => false),
  pickDirectory: vi.fn(async () => null),
}))

vi.mock('../src/composables/useJobTask', () => ({
  useJobTask: () => ({ runJob: runJobMock }),
}))

vi.mock('../src/composables/usePageScroll', () => ({
  usePageScroll: vi.fn(),
}))

vi.mock('../src/components/PageHeader.vue', () => ({
  default: defineComponent({
    name: 'PageHeaderStub',
    props: ['title'],
    setup(props, { slots }) {
      return () => h('header', [props.title, slots.actions?.()])
    },
  }),
}))

vi.mock('naive-ui', async (importOriginal) => {
  const actual = await importOriginal<typeof import('naive-ui')>()
  return {
    ...actual,
    useMessage: () => messageSpy,
  }
})

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

describe('PathsPage 路径配置页', () => {
  let pinia: ReturnType<typeof createPinia>

  beforeEach(() => {
    vi.clearAllMocks()
    pinia = createPinia()
    setActivePinia(pinia)
    vi.mocked(nativeReady).mockResolvedValue(false)
    vi.mocked(pickDirectory).mockResolvedValue(null)
    runJobMock.mockReset()
  })

  it('刷新同步未编辑的目录，已手动清空的草稿保持为空', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data_dir: 'a' })
    const wrapper = mount(PathsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const field = wrapper.findAllComponents(NInput).find(i => i.props('placeholder') === '新数据目录')!
    for (const path of ['b', 'c']) {
      vi.mocked(api.get).mockResolvedValueOnce({ data_dir: path })
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(field.props('value')).toBe(path === 'b' ? 'b' : '')
      field.vm.$emit('update:value', '')
    }
  })

  it('无 SDK 时显示空提示，支持刷新和 GUI 浏览数据目录', async () => {
    vi.mocked(nativeReady).mockResolvedValueOnce(true)
    vi.mocked(api.get).mockResolvedValueOnce({ sdks: [], data_dir: 'C:\\rt-home' })
    const wrapper = mount(PathsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    expect(wrapper.text()).toContain('未安装任何 SDK')
    expect(wrapper.text()).toContain('当前：C:\\rt-home')
    expect(findButton(wrapper, '浏览')).toBeTruthy()

    vi.mocked(pickDirectory).mockResolvedValueOnce('D:\\rt-home-new')
    await findButton(wrapper, '浏览')!.trigger('click')
    await flushPromises()
    const dirInput = wrapper.findAllComponents(NInput).find(i => i.props('placeholder') === '新数据目录')!
    expect(dirInput.props('value')).toBe('D:\\rt-home-new')

    // 刷新加载到 SDK 后不应覆盖用户已输入的新目录
    vi.mocked(api.get).mockResolvedValueOnce({
      android: { '8.5.3': { api: '36', jdk: 21, build_tools: ['36.0.0'], platform: true } },
      sdks: [{ version: '8.5.3', version_tuple: [8, 5, 3], path: 'C:\\rt-home\\tools\\8.5.3', major: 8 }],
      data_dir: 'C:\\rt-home',
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('8.5.3')
    expect(wrapper.text()).toContain('JDK 21')
    expect(wrapper.text()).toContain('Build-Tools 36.0.0')
    expect(wrapper.text()).toContain('C:\\rt-home\\tools\\8.5.3')
    expect(dirInput.props('value')).toBe('D:\\rt-home-new')
  })

  it('下载预设与自定义版本 SDK，仅在任务 succeeded 时刷新并提示完成', async () => {
    vi.mocked(api.get).mockResolvedValue({ sdks: [], data_dir: 'C:\\rt-home' })
    const wrapper = mount(PathsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 空自定义版本按钮禁用
    expect(findButton(wrapper, '下载')!.props('disabled')).toBe(true)

    runJobMock.mockImplementationOnce(async (start: () => Promise<unknown>, onDone: (s: string) => Promise<void>) => {
      await start()
      await onDone('succeeded')
    })
    vi.mocked(api.post).mockResolvedValue({ job_id: 'j1' })
    await findButton(wrapper, '下载 8.5.3')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/settings/sdk/download', { version: '8.5.3' })
    expect(toastOk).toHaveBeenCalledWith(messageSpy, 'SDK 下载完成')
    expect(api.get).toHaveBeenCalledTimes(2)

    // 失败时不刷新、不提示完成
    runJobMock.mockImplementationOnce(async (start: () => Promise<unknown>, onDone: (s: string) => Promise<void>) => {
      await start()
      await onDone('failed')
    })
    const sdkInput = wrapper.findAllComponents(NInput).find(i => i.props('placeholder') === '如 8.4.1')!
    await sdkInput.vm.$emit('update:value', ' 8.4.1 ')
    await flushPromises()
    expect(findButton(wrapper, '下载')!.props('disabled')).toBe(false)
    await findButton(wrapper, '下载')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenLastCalledWith('/api/settings/sdk/download', { version: '8.4.1' })
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('迁移数据目录：相同或空目录警告，确认迁移成功含 leftover 日志提示与 session 刷新', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ sdks: [], data_dir: 'C:\\rt-home' })
    const session = useSessionStore()
    const refreshSpy = vi.spyOn(session, 'refresh').mockResolvedValue()
    const wrapper = mount(PathsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    const confirm = wrapper.findComponent(PersistentConfirm)
    // 未修改目录直接确认应警告
    await confirm.props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请输入与当前不同的新目录')
    expect(api.put).not.toHaveBeenCalled()

    // 输入新目录并确认迁移
    const dirInput = wrapper.findAllComponents(NInput).find(i => i.props('placeholder') === '新数据目录')!
    await dirInput.vm.$emit('update:value', 'D:\\rt-moved')
    vi.mocked(api.put).mockResolvedValueOnce({
      home: 'D:\\rt-moved',
      moved: ['projects', 'settings.json'],
      leftover: ['app.log'],
    })
    await confirm.props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/settings/data-dir', { path: 'D:\\rt-moved' })
    expect(refreshSpy).toHaveBeenCalled()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '数据目录已迁移（2 项）')
    expect(messageSpy.info).toHaveBeenCalledWith(
      expect.stringContaining('1 个被占用的日志文件已复制到新目录'),
      expect.objectContaining({ duration: 12000, closable: true }),
    )
    expect(wrapper.text()).toContain('当前：D:\\rt-moved')
    expect(wrapper.findComponent(NModal).props('show')).toBe(false)
  })

  it('迁移数据目录失败时提示错误并关闭进度弹窗', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ sdks: [], data_dir: 'C:\\rt-home' })
    const wrapper = mount(PathsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const dirInput = wrapper.findAllComponents(NInput).find(i => i.props('placeholder') === '新数据目录')!
    await dirInput.vm.$emit('update:value', 'Z:\\readonly')
    vi.mocked(api.put).mockRejectedValueOnce(new Error('目标不可写'))
    await wrapper.findComponent(PersistentConfirm).props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.text()).toContain('当前：C:\\rt-home')
    expect(wrapper.findComponent(NModal).props('show')).toBe(false)
  })
})
