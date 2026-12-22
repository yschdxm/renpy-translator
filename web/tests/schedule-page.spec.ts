import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { h } from 'vue'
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
vi.mock('../src/stores/session', () => ({ useSessionStore: () => ({ currentProject: 'sample' }) }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({ info }),
}))

const task = {
  id: 'task1', kind: 'texts.translate-all.ui', project: 'sample', name: '夜间翻译',
  schedule_type: 'delay', schedule: { minutes: 10 }, repeat_policy: 'once', enabled: false,
}
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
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

it('手动刷新失败后可以重新加载空列表', async () => {
  vi.mocked(api.get).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({ tasks: [] })
  const wrapper = mount(() => h(NConfigProvider, null, () => h(SchedulePage)))
  try {
    await flushPromises()
    expect(toastError).toHaveBeenCalledOnce()
    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(2)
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
    expect(api.post).toHaveBeenCalledWith('/api/scheduled/task1/run-now')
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
    expect(api.put).toHaveBeenCalledWith('/api/scheduled/task1', { enabled: true, armed_at: expect.any(String) })
    const payload = vi.mocked(api.put).mock.calls[0][1] as { armed_at: string }
    expect(Date.parse(payload.armed_at)).toBeGreaterThanOrEqual(start)
    expect(toastError).toHaveBeenCalledOnce()
    expect(toggle.attributes('aria-checked')).toBe('false')
  } finally {
    wrapper.unmount()
  }
})
