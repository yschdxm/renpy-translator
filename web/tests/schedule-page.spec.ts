import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { h, KeepAlive, nextTick, ref } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { useJobsStore } from '../src/stores/jobs'
import { flushPromises, mount } from '@vue/test-utils'
import SchedulePage from '../src/pages/SchedulePage.vue'
import { api, toastError } from '../src/api/client'

const info = vi.hoisted(() => vi.fn())
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { template: '<header><slot name="actions" /></header>' },
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn() }, toastError: vi.fn(), toastOk: vi.fn(),
}))
vi.mock('../src/stores/projects', () => ({ useProjectsStore: () => ({ list: [] }) }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({ info }),
}))

const task = {
  id: 'task1', kind: 'texts.translate-all.ui', project: 'sample', project_id: 'sample-id', revision: 5, name: '夜间翻译',
  schedule_type: 'delay', schedule: { minutes: 10 }, repeat_policy: 'once', enabled: false,
}
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

it('目标离线时仍能停用原计划，但不能开启、编辑或立即执行', async () => {
  const offline = { ...task, target_available: false }
  vi.mocked(api.get).mockResolvedValueOnce({ tasks: [{ ...offline, enabled: true }] })
    .mockResolvedValueOnce({ tasks: [{ ...offline, revision: 6 }] })
  vi.mocked(api.put).mockResolvedValueOnce({ ok: true })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    for (const name of ['立即执行', '编辑']) {
      expect(wrapper.findAll('button').find(b => b.text() === name)!.element.disabled).toBe(true)
    }
    await wrapper.get('[role="switch"]').trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/scheduled/task1', { revision: 5, enabled: false })
    await wrapper.get('[role="switch"]').trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledTimes(1)
    expect(wrapper.get('[role="switch"]').attributes('aria-checked')).toBe('false')
  } finally { wrapper.unmount() }
})

it('主页隐藏时停止刷新，重新可见只补一次，路由失活期间不能被可见性通知唤醒', async () => {
  vi.useFakeTimers()
  const scrollTo = Element.prototype.scrollTo
  Element.prototype.scrollTo = vi.fn()
  vi.mocked(api.get).mockResolvedValue({ tasks: [task] })
  const active = ref(true)
  async function visible(value: boolean) {
    vi.stubGlobal('rtPageVisible', value)
    window.dispatchEvent(new Event('rt:visibility'))
    await nextTick()
    await flushPromises()
  }
  const wrapper = mount(() => h(NConfigProvider, null, () =>
    h(KeepAlive, null, active.value ? [h(SchedulePage)] : [])))
  try {
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(1)
    await visible(false)
    vi.advanceTimersByTime(90_000)
    expect(api.get).toHaveBeenCalledTimes(1)
    await visible(true)
    await visible(true)
    expect(api.get).toHaveBeenCalledTimes(2)
    vi.advanceTimersByTime(30_000)
    expect(api.get).toHaveBeenCalledTimes(3)
    active.value = false
    await nextTick()
    await visible(false)
    await visible(true)
    vi.advanceTimersByTime(60_000)
    expect(api.get).toHaveBeenCalledTimes(3)
    active.value = true
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(4)
  } finally {
    wrapper.unmount()
    Element.prototype.scrollTo = scrollTo
  }
})

it('主页初始隐藏时不读列表，切回后丢弃上次显示期间的迟到结果', async () => {
  vi.stubGlobal('rtPageVisible', false)
  let finish!: (value: unknown) => void
  vi.mocked(api.get).mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
    .mockResolvedValueOnce({ tasks: [task] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    expect(api.get).not.toHaveBeenCalled()
    for (const shown of [true, false, true]) {
      vi.stubGlobal('rtPageVisible', shown)
      window.dispatchEvent(new Event('rt:visibility'))
      await nextTick()
    }
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(2)
    finish({ tasks: [] })
    await flushPromises()
    expect(wrapper.text()).toContain(task.name)
  } finally { wrapper.unmount() }
})

it('定时任务立即执行后打开本次进度，不等待刷新列表', async () => {
  vi.stubGlobal('EventSource', EventTarget)
  vi.mocked(api.get).mockResolvedValueOnce({ tasks: [task] })
    .mockResolvedValueOnce({ kind: task.kind, label: task.name })
    .mockResolvedValueOnce({ tasks: [task] })
  vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'scheduled', message: '已发起执行' })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '立即执行')!.trigger('click')
    await flushPromises()
    expect(useJobsStore().jobs.get('scheduled')).toMatchObject({
      kind: task.kind, dialogOpen: true, status: 'running',
    })
  } finally {
    wrapper.unmount()
  }
})

it('未知归属只允许删除，不可立即执行、编辑或重新启用', async () => {
  vi.mocked(api.get).mockResolvedValueOnce({ tasks: [{ ...task, target_available: false }] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    for (const label of ['立即执行', '编辑', '删除']) {
      const button = wrapper.findAll('button').find(b => b.text() === label)!
      expect(button.element.disabled).toBe(label !== '删除')
    }
    await wrapper.get('[role="switch"]').trigger('click')
    expect(api.put).not.toHaveBeenCalled()
  } finally {
    wrapper.unmount()
  }
})

it('手动刷新失败后可以重新加载空列表', async () => {
  vi.mocked(api.get).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({ tasks: [] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    expect(toastError).toHaveBeenCalledOnce()
    expect(wrapper.text()).not.toContain('还没有定时任务')
    await wrapper.get('button[title="重试"]').trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(2)
    expect(api.get).toHaveBeenLastCalledWith('/api/scheduled?refresh=true')
    expect(wrapper.text()).toContain('还没有定时任务')
  } finally {
    wrapper.unmount()
  }
})

it('立即执行无剩余条目时保留服务端原因，不能误报已触发', async () => {
  const message = '没有需要翻译的条目'
  vi.mocked(api.get).mockResolvedValueOnce({ tasks: [task] })
    .mockResolvedValueOnce({ tasks: [{ ...task, last_status: message }] })
  vi.mocked(api.post).mockResolvedValueOnce({ job_id: null, message: '未能发起' })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    expect(wrapper.text()).toContain('10 分钟后（一次性）')
    await wrapper.findAll('button').find(b => b.text() === '立即执行')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/scheduled/task1/run-now?revision=5')
    expect(info).toHaveBeenCalledWith('未能发起')
    expect(wrapper.text()).toContain(message)
    expect(wrapper.text()).not.toContain('已触发')
  } finally {
    wrapper.unmount()
  }
})

it('倒计时重新启用会提交新的起算时间，服务端拒绝时保持停用', async () => {
  vi.mocked(api.get).mockResolvedValueOnce({ tasks: [task] })
  vi.mocked(api.put).mockRejectedValueOnce(new Error('offline'))
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    const toggle = wrapper.get('[role="switch"]')
    const start = Date.now()
    await toggle.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/scheduled/task1', { revision: 5, enabled: true, armed_at: expect.any(String) })
    const payload = vi.mocked(api.put).mock.calls[0][1] as { armed_at: string }
    expect(Date.parse(payload.armed_at)).toBeGreaterThanOrEqual(start)
    expect(toastError).toHaveBeenCalledOnce()
    expect(toggle.attributes('aria-checked')).toBe('false')
  } finally {
    wrapper.unmount()
  }
})
