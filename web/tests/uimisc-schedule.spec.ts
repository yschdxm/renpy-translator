import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NModal, NSelect, zhCN } from 'naive-ui'
import { defineComponent, h, KeepAlive, nextTick, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import SchedulePage from '../src/pages/SchedulePage.vue'
import { defaultParams, kindLabel } from '../src/lib/scheduledKinds'
import { api, toastError, toastOk } from '../src/api/client'

const mockMessage = vi.hoisted(() => ({
  warning: vi.fn(),
  info: vi.fn(),
  error: vi.fn(),
  success: vi.fn(),
}))

vi.mock('../src/components/PageHeader.vue', () => ({
  default: { template: '<header><slot name="actions" /></header>' },
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn(), del: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/stores/projects', () => ({
  useProjectsStore: () => ({ list: [{ name: 'sample' }, { name: 'second' }] }),
}))
vi.mock('../src/stores/session', () => ({
  useSessionStore: () => ({ currentProject: 'sample' }),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async (importOriginal) => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => mockMessage,
}))

describe('scheduledKinds', () => {
  it('为所有参数形态返回默认参数并解析已知与未知标签', () => {
    expect(defaultParams('scope')).toEqual({ filter_mode: 'all', search: '', character: '' })
    expect(defaultParams('mode')).toEqual({ mode: 'both' })
    expect(defaultParams('shell')).toEqual({ shell: true })
    expect(defaultParams('chunk')).toEqual({ chunk_size: 10 })
    expect(defaultParams('none')).toEqual({})
    expect(kindLabel('export.game')).toBe('导出游戏')
    expect(kindLabel('unknown.kind')).toBe('unknown.kind')
  })
})

describe('SchedulePage', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-22T10:00:00'))
  })

  afterEach(() => {
    vi.resetAllMocks()
    vi.useRealTimers()
  })

  it('格式化 delay / at / window 调度摘要、下次运行时间及上次执行状态', async () => {
    const tasks = [
      {
        id: 't1', kind: 'texts.translate-all.dialogue', project: 'sample', name: '延迟',
        params: { filter_mode: 'all' }, schedule_type: 'delay', schedule: { minutes: 30 },
        repeat_policy: 'once', enabled: true,
        next_run_at: new Date('2026-12-22T10:25:00').toISOString(),
        last_status: '已触发',
      },
      {
        id: 't2', kind: 'export.game', project: 'sample', name: '每天时间点',
        params: { shell: true }, schedule_type: 'at',
        schedule: { at: '2026-12-23T12:30:00' }, repeat_policy: 'daily', enabled: true,
        next_run_at: new Date('2026-12-22T13:15:00').toISOString(),
        last_status: '失败原因：' + '超长错误信息'.repeat(20),
      },
      {
        id: 't3', kind: 'graph.story-build', project: 'sample', name: '一次性窗口',
        params: {}, schedule_type: 'window',
        schedule: { start: '01:00', end: '05:00' }, repeat_policy: 'once', enabled: false,
        next_run_at: new Date('2026-12-25T10:00:00').toISOString(),
        last_status: '',
      },
      {
        id: 't4', kind: 'graph.relations-build', project: 'sample', name: '每天窗口',
        params: {}, schedule_type: 'window',
        schedule: { start: '22:00', end: '23:00' }, repeat_policy: 'daily', enabled: true,
        next_run_at: new Date('2026-12-22T09:00:00').toISOString(),
      },
    ]
    vi.mocked(api.get).mockResolvedValueOnce({ tasks })
    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(SchedulePage)))
    try {
      await flushPromises()
      const text = wrapper.text()
      expect(text).toContain('30 分钟后（一次性）')
      expect(text).toContain('25 分钟后')
      expect(text).toContain('（每天）')
      expect(text).toContain('3 小时 15 分后')
      expect(text).toContain('失败：')
      expect(text).toContain('…')
      expect(text).toContain('今天 01:00–05:00')
      expect(text).toContain('3 天后')
      expect(text).toContain('每天 22:00–23:00')
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(wrapper.text()).toContain('Triggered')
      expect(wrapper.text()).toContain('Today 01:00–05:00')
      expect(wrapper.text()).not.toContain('已触发')
      expect(wrapper.text()).not.toContain('（每天）')
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('新建定时任务覆盖必填校验、已过时间拦截、参数形态切换与创建提交', async () => {
    vi.mocked(api.get).mockResolvedValue({ tasks: [] })
    vi.mocked(api.post).mockResolvedValueOnce({ id: 'new1' })

    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(SchedulePage)))
    try {
      await flushPromises()
      const actions = wrapper.get('.page-shell__head .page-toolbar__actions')
      await actions.findAll('button').find(b => b.text() === '新建定时任务')!.trigger('click')
      await nextTick()

      const submitBtn = () => Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '创建')!

      // 空名称拦截
      submitBtn().click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('请填写任务名称')
      expect(api.post).not.toHaveBeenCalled()

      // 填写名称
      const nameInput = document.body.querySelector('input[placeholder*="任务名称"]') as HTMLInputElement
      nameInput.value = '夜间任务'
      nameInput.dispatchEvent(new Event('input'))
      await nextTick()

      // 切换所有任务类型检查表单形态
      const modalSelects = wrapper.findComponent(NModal).findAllComponents(NSelect)
      // modalSelects[0]=project, modalSelects[1]=kind
      modalSelects[1].vm.$emit('update:value', 'names.translate-all.both')
      await nextTick()
      expect(document.body.textContent).toContain('翻译+分析')

      modalSelects[1].vm.$emit('update:value', 'export.game')
      await nextTick()
      expect(document.body.textContent).toContain('打包为 macOS 应用')

      modalSelects[1].vm.$emit('update:value', 'texts.failed-retry.dialogue')
      await nextTick()
      expect(document.body.textContent).toContain('每批')

      modalSelects[1].vm.$emit('update:value', 'texts.translate-all.dialogue')
      await nextTick()

      // 创建 delay 任务
      submitBtn().click()
      await flushPromises()
      expect(api.post).toHaveBeenCalledWith('/api/scheduled', expect.objectContaining({
        kind: 'texts.translate-all.dialogue',
        project: 'sample',
        name: '夜间任务',
        schedule_type: 'delay',
        repeat_policy: 'once',
        armed_at: expect.any(String),
      }))
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '定时任务已创建')
    } finally {
      wrapper.unmount()
    }
  })

  it('编辑已存在的时间点与时间段任务拦截已过时间，并支持删除、启停与失败提示', async () => {
    const pastAt = new Date('2026-12-22T09:00:00').toISOString()
    const tasks = [
      {
        id: 'at1', kind: 'export.game', project: 'sample', name: '导出',
        params: { shell: false }, schedule_type: 'at', schedule: { at: pastAt },
        repeat_policy: 'once', enabled: true,
      },
      {
        id: 'win1', kind: 'graph.story-build', project: 'sample', name: '窗口',
        params: {}, schedule_type: 'window', schedule: { start: '01:00', end: '05:00' },
        repeat_policy: 'once', enabled: false,
      },
    ]
    vi.mocked(api.get).mockResolvedValue({ tasks })
    vi.mocked(api.del).mockResolvedValueOnce({ ok: true })
    vi.mocked(api.put).mockResolvedValueOnce({ ok: true })

    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(SchedulePage)))
    try {
      await flushPromises()

      // 编辑已过时间点 -> 拦截
      const editBtns = wrapper.findAll('button').filter(b => b.text() === '编辑')
      await editBtns[0].trigger('click')
      await nextTick()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '保存')!.click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('触发时间必须晚于当前时刻（已过的时间不能设置）')
      expect(api.put).not.toHaveBeenCalled()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '取消')!.click()
      await nextTick()

      // 编辑今日已结束的仅一次窗口 -> 拦截
      await editBtns[1].trigger('click')
      await nextTick()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '保存')!.click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('「仅一次」的时间段限今天：结束时间需晚于当前时刻')
      expect(api.put).not.toHaveBeenCalled()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '取消')!.click()
      await nextTick()

      // 切换非 delay 任务停用 -> 不附带 armed_at
      await wrapper.findAll('[role="switch"]')[0].trigger('click')
      await flushPromises()
      expect(api.put).toHaveBeenCalledWith('/api/scheduled/at1', { enabled: false })

      // 删除任务
      await wrapper.findAll('button').filter(b => b.text() === '删除')[0].trigger('click')
      await flushPromises()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认')!.click()
      await flushPromises()
      expect(api.del).toHaveBeenCalledWith('/api/scheduled/at1')
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '定时任务已删除')
    } finally {
      wrapper.unmount()
    }
  })

  it('KeepAlive 激活期间每 30 秒静默同步且吞掉轮询错误，失活后停止轮询', async () => {
    vi.mocked(api.get)
      .mockResolvedValueOnce({ tasks: [] })
      .mockRejectedValueOnce(new Error('silent poll err'))
      .mockResolvedValueOnce({ tasks: [] })

    const show = ref(true)
    const Host = defineComponent({
      setup: () => () => h(NConfigProvider, null, () =>
        h(KeepAlive, null, show.value ? [h(SchedulePage)] : [])),
    })
    const wrapper = mount(Host)
    try {
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(1)

      vi.advanceTimersByTime(30_000)
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(2)
      expect(toastError).not.toHaveBeenCalled()

      // 失活后不再轮询
      show.value = false
      await nextTick()
      vi.advanceTimersByTime(60_000)
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(2)
    } finally {
      wrapper.unmount()
    }
  })

  it('覆盖空项目拦截、编辑倒计时保存、提交/执行/删除失败提示', async () => {
    const delayTask = {
      id: 'd1', kind: 'texts.translate-all.dialogue', project: 'sample', name: '延迟任务',
      params: { filter_mode: 'all' }, schedule_type: 'delay', schedule: { minutes: 15 },
      repeat_policy: 'once', enabled: true,
    }
    vi.mocked(api.get).mockResolvedValue({ tasks: [delayTask] })
    vi.mocked(api.put).mockRejectedValueOnce(new Error('save fail'))
    vi.mocked(api.post).mockRejectedValueOnce(new Error('run fail'))
    vi.mocked(api.del).mockRejectedValueOnce(new Error('del fail'))

    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(SchedulePage)))
    try {
      await flushPromises()
      // 立即执行失败
      await wrapper.findAll('button').find(b => b.text() === '立即执行')!.trigger('click')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)

      // 删除失败
      await wrapper.findAll('button').find(b => b.text() === '删除')!.trigger('click')
      await flushPromises()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认')!.click()
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(2)

      // 编辑延迟任务 -> 保存失败提示错误
      await wrapper.findAll('button').find(b => b.text() === '编辑')!.trigger('click')
      await nextTick()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '保存')!.click()
      await flushPromises()
      expect(api.put).toHaveBeenCalledWith('/api/scheduled/d1', expect.objectContaining({
        name: '延迟任务',
        schedule_type: 'delay',
        armed_at: expect.any(String),
      }))
      expect(toastError).toHaveBeenCalledTimes(3)

      // 清空项目选择 -> 拦截警告
      const modalSelects = wrapper.findComponent(NModal).findAllComponents(NSelect)
      modalSelects[0].vm.$emit('update:value', '')
      await nextTick()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '保存')!.click()
      await nextTick()
      expect(mockMessage.warning).toHaveBeenCalledWith('请选择目标项目')
    } finally {
      wrapper.unmount()
    }
  })
})
