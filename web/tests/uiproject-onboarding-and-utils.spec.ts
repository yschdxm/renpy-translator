import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NSwitch, NUpload } from 'naive-ui'
import { h, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import {
  checklistRoute,
  isChecklistDismissed,
  nextStep,
  projectChecklist,
  setChecklistDismissed,
} from '../src/composables/onboarding'
import SetupChecklist from '../src/components/SetupChecklist.vue'
import BackupChoice from '../src/components/BackupChoice.vue'
import FileDropSelect from '../src/components/FileDropSelect.vue'
import UploadProgressDialog from '../src/components/UploadProgressDialog.vue'
import { useProjectsStore } from '../src/stores/projects'
import { useUploadsStore } from '../src/stores/uploads'
import { api, isUploadCancelled } from '../src/api/client'

vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    postFormProgress: vi.fn(),
  },
  isUploadCancelled: vi.fn((e: unknown) => (e as { code?: string })?.code === 'UPLOAD_CANCELLED'),
}))

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
  vi.clearAllMocks()
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('新手引导算法与持久化', () => {
  it('按业务优先级计算下一步：模型 → 项目 → 人名 → UI → 对话 → 标记 → 导出', () => {
    expect(nextStep({ hasTranslator: false, currentProject: '', stats: {} })).toBe('model')
    expect(nextStep({ hasTranslator: true, currentProject: '', stats: {} })).toBe('project')
    expect(nextStep({
      hasTranslator: true,
      currentProject: 'demo',
      stats: { names: { total: 5, translated: 2 }, ui: { total: 10, translated: 0 }, dialogue: { total: 20, translated: 0 } },
    })).toBe('names')
    expect(nextStep({
      hasTranslator: true,
      currentProject: 'demo',
      stats: { names: { total: 5, translated: 5 }, ui: { total: 10, translated: 4 }, dialogue: { total: 20, translated: 0 } },
    })).toBe('ui')
    expect(nextStep({
      hasTranslator: true,
      currentProject: 'demo',
      stats: { names: { total: 5, translated: 5 }, ui: { total: 10, translated: 10 }, dialogue: { total: 20, translated: 3 } },
    })).toBe('dialogue')
    expect(nextStep({
      hasTranslator: true,
      currentProject: 'demo',
      stats: { names: { total: 5, translated: 5 }, ui: { total: 10, translated: 10 }, dialogue: { total: 20, translated: 20 } },
    }, 2)).toBe('markup')
    expect(nextStep({
      hasTranslator: true,
      currentProject: 'demo',
      stats: { names: { total: 5, translated: 5 }, ui: { total: 10, translated: 10 }, dialogue: { total: 20, translated: 20 } },
    }, 0)).toBe('export')
  })

  it('未知路由回退到概览，检查单在建项后跳过空分类并正确判定完成态', () => {
    expect(checklistRoute('unknown')).toBe('/overview')
    expect(checklistRoute('project')).toBe('/projects')
    expect(checklistRoute('trial')).toBe('/dialogue')
    expect(checklistRoute('export')).toBe('/export')

    const items = projectChecklist({
      hasTranslator: true,
      currentProject: 'demo',
      stats: {
        names: { total: 0, translated: 0 },
        ui: { total: 4, translated: 4 },
        dialogue: { total: 10, translated: 0 },
      },
    }, false)
    expect(items.map(i => i.key)).toEqual(['model', 'project', 'ui', 'trial', 'export'])
    expect(items.find(i => i.key === 'ui')?.done).toBe(true)
    expect(items.find(i => i.key === 'trial')?.done).toBe(false)
    expect(items.find(i => i.key === 'export')?.done).toBe(false)
  })

  it('读写引导关闭状态，localStorage 异常时安全降级', () => {
    expect(isChecklistDismissed('demo')).toBe(false)
    setChecklistDismissed('demo', true)
    expect(isChecklistDismissed('demo')).toBe(true)
    setChecklistDismissed('demo', false)
    expect(isChecklistDismissed('demo')).toBe(false)

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked') })
    expect(isChecklistDismissed('demo')).toBe(false)
    expect(() => setChecklistDismissed('demo', true)).not.toThrow()
  })
})

describe('SetupChecklist 组件', () => {
  it('展示当前步骤按钮、浏览模式按钮、完成总结并触发 action/dismiss 事件', async () => {
    const items = [
      { key: 'model', title: '配置 AI 模型', desc: '说明一', done: true },
      { key: 'project', title: '新建项目', desc: '说明二', done: false },
      { key: 'export', title: '导出游戏', desc: '说明三', done: false },
    ]
    const onAction = vi.fn()
    const onDismiss = vi.fn()
    const wrapper = mount(() => h(NConfigProvider, null, () => h(SetupChecklist, {
      items,
      currentKey: 'project',
      currentCta: '去处理',
      dismissLabel: '暂不显示',
      onAction,
      onDismiss,
    })))
    expect(wrapper.text()).toContain('✓')
    expect(wrapper.text()).not.toContain('说明一')
    expect(wrapper.text()).toContain('说明二')
    expect(wrapper.text()).toContain('暂不显示')
    expect(wrapper.text()).not.toContain('已完成 3/3')

    await wrapper.findAll('button').find(b => b.text() === '去处理')!.trigger('click')
    await wrapper.findAll('button').find(b => b.text() === '暂不显示')!.trigger('click')
    expect(onAction).toHaveBeenCalledWith('project')
    expect(onDismiss).toHaveBeenCalledTimes(1)
    wrapper.unmount()

    const doneItems = items.map(i => ({ ...i, done: true }))
    const doneWrapper = mount(() => h(NConfigProvider, null, () => h(SetupChecklist, {
      items: doneItems,
      currentCta: '查看',
      browse: true,
    })))
    expect(doneWrapper.text()).toContain('说明一')
    expect(doneWrapper.text()).toContain('已完成 3/3')
    expect(doneWrapper.text()).toContain('不再显示')
    doneWrapper.unmount()
  })
})

describe('BackupChoice 组件', () => {
  it('覆盖加载中、已有原游戏备份、关闭/开启备份与 ZIP/默认估算文案', async () => {
    const loadingW = mount(BackupChoice, {
      props: { loading: true, estimate: '', backup: false, version: '' },
    })
    expect(loadingW.text()).toContain('正在读取备份设置')
    loadingW.unmount()

    const origW = mount(BackupChoice, {
      props: {
        loading: false,
        estimate: '',
        backup: true,
        version: '',
        original: { name: 'game.zip', version: '1.0', size: 2048 },
      },
    })
    expect(origW.text()).toContain('game.zip')
    expect(origW.text()).toContain('1.0')
    expect(origW.text()).toContain('使用前自动校验')
    origW.unmount()

    const backup = ref(false)
    const version = ref('')
    const wrapper = mount({
      setup() {
        return () => h(NConfigProvider, null, () => h(BackupChoice, {
          loading: false,
          estimate: '约 500 MB',
          zip: new File([new Uint8Array(1024)], 'demo.zip'),
          backup: backup.value,
          'onUpdate:backup': (v: boolean) => { backup.value = v },
          version: version.value,
          'onUpdate:version': (v: string) => { version.value = v },
        }))
      },
    })
    expect(wrapper.text()).toContain('请自行保留原游戏')
    await wrapper.getComponent(NSwitch).trigger('click')
    await flushPromises()
    expect(backup.value).toBe(true)
    expect(wrapper.text()).toContain('ZIP 大小')
    await wrapper.get('input').setValue('v1.2')
    expect(version.value).toBe('v1.2')
    wrapper.unmount()

    const customEst = mount(BackupChoice, {
      props: { loading: false, estimate: '约 120 MB', backup: true, version: '' },
    })
    expect(customEst.text()).toContain('约 120 MB')
    customEst.unmount()

    const fallbackEst = mount(BackupChoice, {
      props: { loading: false, estimate: '', backup: true, version: '' },
    })
    expect(fallbackEst.text()).toContain('完整备份约占一份原游戏的空间')
    fallbackEst.unmount()
  })
})

describe('FileDropSelect 组件', () => {
  it('展示占位文案与选中文件名，并在选择/清空时发出 update:modelValue', async () => {
    const file = new File(['abc'], 'patch.zip')
    const onUpdate = vi.fn()
    const wrapper = mount(FileDropSelect, {
      props: { modelValue: null, accept: '.zip', placeholder: '选 ZIP', 'onUpdate:modelValue': onUpdate },
    })
    expect(wrapper.text()).toContain('选 ZIP')
    const upload = wrapper.getComponent(NUpload)
    upload.vm.$emit('change', { fileList: [{ file }] })
    expect(onUpdate).toHaveBeenLastCalledWith(file)
    upload.vm.$emit('change', { fileList: [] })
    expect(onUpdate).toHaveBeenLastCalledWith(null)
    wrapper.unmount()

    const named = mount(FileDropSelect, { props: { modelValue: file } })
    expect(named.text()).toContain('patch.zip')
    named.unmount()

    const fallback = mount(FileDropSelect, { props: { modelValue: null } })
    expect(fallback.text()).toContain('点击或拖拽选择文件')
    fallback.unmount()
  })
})

describe('projects store', () => {
  it('refresh 从 /api/projects 更新项目列表', async () => {
    const items = [{
      name: 'demo',
      game_dir: '/g/demo',
      total_dialogues: 10,
      translated_dialogues: 5,
      total_strings: 2,
      translated_strings: 1,
      updated_at: '2026-01-01',
      progress_percent: 50,
      progress_text: '6/12',
      is_current: true,
      sdk_version: '8.3.0',
      sdk_exact: true,
    }]
    vi.mocked(api.get).mockResolvedValueOnce(items)
    const store = useProjectsStore()
    await store.refresh()
    expect(api.get).toHaveBeenCalledWith('/api/projects')
    expect(store.list).toEqual(items)
  })
})

describe('uploads store 与 UploadProgressDialog', () => {
  it('上传成功时更新进度并自动清理任务', async () => {
    let onProgress!: (pct: number) => void
    let resolveUpload!: (v: { job_id: string }) => void
    vi.mocked(api.postFormProgress).mockImplementationOnce((_url, _form, cb) => {
      onProgress = cb
      return {
        abort: vi.fn(),
        promise: new Promise(resolve => { resolveUpload = resolve }),
      }
    })
    const store = useUploadsStore()
    const p = store.upload<{ job_id: string }>('create', '上传 demo.zip', '/api/projects', new FormData())
    expect(store.ofKind('create')?.pct).toBe(0)
    expect(store.backgroundTasks).toHaveLength(0)

    onProgress(0.42)
    expect(store.ofKind('create')?.pct).toBe(0.42)

    store.setDialogOpen('create', false)
    expect(store.backgroundTasks).toHaveLength(1)

    resolveUpload({ job_id: 'j1' })
    expect(await p).toEqual({ job_id: 'j1' })
    expect(store.tasks.size).toBe(0)
    expect(store.ofKind('create')).toBeNull()
  })

  it('上传失败在对话框打开时保留 8 秒后清理，关闭时立即清理', async () => {
    vi.useFakeTimers()
    let rejectFirst!: (e: Error) => void
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: new Promise((_r, reject) => { rejectFirst = reject }),
    }))
    const store = useUploadsStore()
    const p1 = store.upload('import', '导入包', '/api/import', new FormData()).catch(e => e)
    const id1 = [...store.tasks.keys()][0]
    rejectFirst(new Error('network down'))
    const err1 = await p1
    expect(err1.message).toBe('network down')
    expect(store.tasks.get(id1)?.status).toBe('failed')
    expect(store.tasks.get(id1)?.error).toBe('network down')
    vi.advanceTimersByTime(8000)
    expect(store.tasks.has(id1)).toBe(false)

    let rejectSecond!: (e: unknown) => void
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: new Promise((_r, reject) => { rejectSecond = reject }),
    }))
    const p2 = store.upload('update', '更新包', '/api/update', new FormData()).catch(e => e)
    store.setDialogOpen('update', false)
    rejectSecond('raw-error')
    await p2
    expect(store.tasks.size).toBe(0)
  })

  it('对话框支持查看后台上传、取消上传、关闭保留运行以及关闭终态任务', async () => {
    vi.useFakeTimers()
    const abort = vi.fn()
    let rejectUpload!: (e: unknown) => void
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort,
      promise: new Promise((_r, reject) => { rejectUpload = reject }),
    }))
    const store = useUploadsStore()
    const promise = store.upload('create', '上传 game.zip', '/api/projects', new FormData()).catch(e => e)
    const id = [...store.tasks.keys()][0]
    store.setDialogOpen('create', false)
    store.openDialog(id)

    const wrapper = mount(() => h(NConfigProvider, null, () => h(UploadProgressDialog)), {
      attachTo: document.body,
    })
    await flushPromises()
    expect(document.body.textContent).toContain('上传 game.zip')
    expect(document.body.textContent).toContain('上传中')
    expect(document.body.textContent).toContain('关闭（后台继续）')

    const cancelBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.includes('取消上传'))!
    cancelBtn.click()
    expect(abort).toHaveBeenCalledTimes(1)

    rejectUpload({ code: 'UPLOAD_CANCELLED' })
    await promise
    await flushPromises()
    expect(isUploadCancelled).toHaveBeenCalled()
    expect(document.body.textContent).toContain('已取消')
    expect(document.body.textContent).toContain('已取消上传')

    const closeBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '关闭')!
    closeBtn.click()
    await flushPromises()
    expect(store.dialogTask).toBeNull()
    expect(store.tasks.has(id)).toBe(false)
    wrapper.unmount()
  })

  it('运行中关闭对话框转入后台而不中断上传', async () => {
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: new Promise(() => {}),
    }))
    const store = useUploadsStore()
    void store.upload('create', '后台上传.zip', '/api/projects', new FormData())
    const id = [...store.tasks.keys()][0]
    store.openDialog(id)
    const wrapper = mount(() => h(NConfigProvider, null, () => h(UploadProgressDialog)), {
      attachTo: document.body,
    })
    await flushPromises()
    const closeBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.includes('关闭（后台继续）'))!
    closeBtn.click()
    await flushPromises()
    expect(store.dialogId).toBe('')
    expect(store.backgroundTasks.map(t => t.id)).toEqual([id])
    wrapper.unmount()
  })

  it('上传失败时在对话框展示错误标签与告警，点击关闭后清理', async () => {
    vi.useFakeTimers()
    let rejectUpload!: (e: Error) => void
    vi.mocked(api.postFormProgress).mockImplementationOnce(() => ({
      abort: vi.fn(),
      promise: new Promise((_r, reject) => { rejectUpload = reject }),
    }))
    const store = useUploadsStore()
    const promise = store.upload('import', '失败包.zip', '/api/import', new FormData()).catch(e => e)
    const id = [...store.tasks.keys()][0]
    store.openDialog(id)

    const wrapper = mount(() => h(NConfigProvider, null, () => h(UploadProgressDialog)), {
      attachTo: document.body,
    })
    rejectUpload(new Error('server 500'))
    await promise
    await flushPromises()
    expect(document.body.textContent).toContain('失败')
    expect(document.body.textContent).toContain('上传未完成')
    expect(document.body.textContent).toContain('server 500')

    const closeBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '关闭')!
    closeBtn.click()
    await flushPromises()
    expect(store.tasks.has(id)).toBe(false)
    wrapper.unmount()
  })
})
