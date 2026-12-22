import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { mount } from '@vue/test-utils'
import { h } from 'vue'
import { NMessageProvider } from 'naive-ui'
import { useJobTask } from '../src/composables/useJobTask'
import { useJobsStore } from '../src/stores/jobs'
import ProgressLine from '../src/components/ProgressLine.vue'

class Events extends EventTarget {
  close() {}
  send(kind: string, data: object) {
    this.dispatchEvent(new MessageEvent(kind, { data: JSON.stringify(data) }))
  }
}
beforeEach(() => {
  setActivePinia(createPinia())
  vi.stubGlobal('EventSource', Events)
})
afterEach(() => vi.unstubAllGlobals())

it('旧版成功事件、历史记录和迟到的进度事件均不会让任务停在一半', () => {
  const store = useJobsStore()
  store.track('scan', { kind: 'names.prepare' })
  const stream = store.channels.get('scan') as unknown as Events
  const view = store.jobs.get('scan')!
  stream.send('progress', { value: .5, text: '正在整理结果' })
  expect(view.progress).toBe(.5)
  stream.send('status', { status: 'succeeded' })
  stream.send('progress', { value: .6, text: '正在扫描' })
  expect(view.progress).toBe(1)
  expect(view.stage).toBe('')
  store.track('old', { status: 'succeeded', progress: .5, stage: '正在复制' })
  expect(store.jobs.get('old')).toMatchObject({ progress: 1, stage: '' })
})

it.each(['cancelled', 'interrupted', 'failed'])('%s 保留实际进度', status => {
  const store = useJobsStore()
  store.track('id', { progress: .42, stage: '正在计算' })
  const stream = store.channels.get('id') as unknown as Events
  stream.send('status', { status })
  expect(store.jobs.get('id')).toMatchObject({ status, progress: .42, stage: '' })
})

it('任务默认打开统一进度窗口，手动关闭后可恢复同一任务', async () => {
  const store = useJobsStore()
  let task!: ReturnType<typeof useJobTask>
  const child = { setup() { task = useJobTask(); return () => null } }
  const wrapper = mount(NMessageProvider, { slots: { default: () => h(child) } })
  await task.runJob(async () => ({ job_id: 'scan' }))
  expect(task.activeJob.value?.dialogOpen).toBe(true)
  store.closeDialog('scan')
  const stream = store.channels.get('scan') as unknown as Events
  stream.send('progress', { value: .42, text: '正在扫描' })
  expect(task.activeJob.value?.dialogOpen).toBe(false)
  task.showProgress()
  expect(task.activeJob.value).toMatchObject({ id: 'scan', progress: .42, dialogOpen: true })
  expect(store.channels.get('scan')).toBe(stream)
  wrapper.unmount()
})

it('统一进度条保留原生指示器、8px 高度和终态进度值', async () => {
  const bar = mount(ProgressLine, { props: { value: 0, processing: true } })
  expect(bar.element.getAttribute('role')).toBe('progressbar')
  expect(bar.get('.n-progress-graph-line-rail').attributes('style')).toContain('height: 8px')
  expect(bar.text()).toBe('0%')
  await bar.setProps({ value: .5 })
  expect(bar.text()).toBe('50%')
  await bar.setProps({ value: .999 })
  expect(bar.text()).toBe('99%')
  await bar.setProps({ value: 1, status: 'success', processing: false })
  expect(bar.attributes('aria-valuenow')).toBe('100')
  await bar.setProps({ value: .4, status: 'warning' })
  expect(bar.attributes('aria-valuenow')).toBe('40')
  bar.unmount()
})


it('查看后清除失败气泡，保留记录和正在运行的任务，后续失败仍提醒', () => {
  const store = useJobsStore()
  for (const id of ['old', 'new']) store.track(id, { kind: 'names.review' }, false)
  const finish = (id: string) => (store.channels.get(id) as unknown as Events)
    .send('status', { status: 'failed', error: 'bad reply' })
  finish('old')
  expect(store.failedInView.map(job => job.id)).toEqual(['old'])
  store.markTasksSeen()
  expect(store.failedInView).toHaveLength(0)
  expect(store.jobs.get('old')?.error).toBe('bad reply')
  expect(store.activeJobs.map(job => job.id)).toEqual(['new'])
  store.dismiss('old')
  store.track('old', { status: 'failed' })
  expect(store.failedInView).toHaveLength(0)
  finish('new')
  expect(store.failedInView.map(job => job.id)).toEqual(['new'])
})

it('任务 ID 尚未返回就显示准备状态，拒绝重复提交，空结果和失败不残留假任务', async () => {
  const store = useJobsStore()
  let task!: ReturnType<typeof useJobTask>
  const child = { setup() { task = useJobTask(); return () => null } }
  const wrapper = mount(NMessageProvider, { slots: { default: () => h(child) } })
  let release!: (data: { job_id: string | null }) => void
  const request = vi.fn(() => new Promise<{job_id: string | null}>(r => { release = r }))
  const pending = task.runJob(request)
  expect(task.isRunning.value).toBe(true)
  expect(store.startingCount).toBe(1)
  expect(store.jobs.size).toBe(0)
  await task.runJob(request)
  expect(request).toHaveBeenCalledTimes(1)
  release({ job_id: null })
  await pending
  expect(task.isRunning.value).toBe(false)
  await task.runJob(async () => { throw new Error('无法创建任务') })
  expect(store.startingCount).toBe(0)
  expect(store.jobs.size).toBe(0)
  const success = task.runJob(request)
  release({ job_id: 'next' })
  await success
  expect(store.startingCount).toBe(0)
  expect(store.jobs.get('next')?.dialogOpen).toBe(true)
  wrapper.unmount()
})

it('重连回放等待和强停状态，迟到的普通停止不能覆盖强停', () => {
  const store = useJobsStore()
  store.track('running', { kind: 'texts.translate-all.ui' })
  const stream = store.channels.get('running') as unknown as Events
  const view = store.jobs.get('running')!
  stream.send('stopping', { immediate: false })
  expect(view.cancelling).toBe(true)
  expect(view.aborting).toBe(false)
  stream.send('stopping', { immediate: true })
  stream.send('stopping', { immediate: false })
  expect(view.aborting).toBe(true)
})
