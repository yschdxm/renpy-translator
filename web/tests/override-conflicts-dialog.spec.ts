import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
import { createMemoryHistory, createRouter, isNavigationFailure, NavigationFailureType } from 'vue-router'
import { flushPromises, mount } from '@vue/test-utils'
import { NMessageProvider } from 'naive-ui'

const { api } = vi.hoisted(() => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}))
vi.mock('../src/api/client', () => ({
  api, toastError: vi.fn(), toastOk: vi.fn(),
}))
import OverrideConflictsDialog from '../src/components/OverrideConflictsDialog.vue'

// fixture 与 GET /api/current/export/override-conflicts 的 rows 同形
// （后端契约见 tests/test_export_override_conflicts.py::test_conflict_list_endpoint_returns_full_list）
const glossaryRow = {
  kind: 'glossary', label: '术语表', original: "Temptation's Ballad",
  entry: '诱惑之', injected: '旧译名',
  revision: 'r1', entry_kind: 'ui', entry_id: 403, variable: '', term_type: 'ui', source: 'ai',
}
const nameRow = {
  kind: 'name', label: '人名表', original: 'Stephanie',
  entry: '斯蒂芬妮', injected: '史蒂芬妮',
  revision: 'r2', entry_kind: 'dialogue', entry_id: 12, variable: 'stephanie',
  term_type: '', source: '',
}

let host: ReturnType<typeof mount> | null = null

function mountDialog() {
  const Host = defineComponent({
    props: { show: { type: Boolean, default: false } },
    setup: (props) => () => h(NMessageProvider, null,
      { default: () => h(OverrideConflictsDialog, { show: props.show, project: 'sample', hasTranslator: true }) }),
  })
  host = mount(Host, { props: { show: false } })
  return host.findComponent(OverrideConflictsDialog)
}

async function open() {
  await host!.setProps({ show: true })
  await flushPromises()
}

// 对话框内容 teleport 到 body，按 body 查询
function inputs() {
  return Array.from(document.body.querySelectorAll('.revision-field textarea[aria-label]')) as HTMLTextAreaElement[]
}

function buttonsByText(text: string) {
  return Array.from(document.body.querySelectorAll('button'))
    .filter((b) => b.textContent?.trim() === text) as HTMLButtonElement[]
}

async function type(el: HTMLTextAreaElement, value: string) {
  el.value = value
  el.dispatchEvent(new Event('input'))
  await flushPromises()
}

afterEach(() => {
  host?.unmount()
  host = null
})

beforeEach(() => {
  api.get.mockReset(); api.post.mockReset(); api.patch.mockReset()
  api.get.mockResolvedValue({ project: 'sample', model_revision: 'model-A', rows: [glossaryRow] })
  api.patch.mockResolvedValue({ ok: true })
  api.post.mockResolvedValue({ draft: 'AI 译名' })
})

describe('同名冲突逐条修订对话框', () => {
  it('打开时拉取完整清单并渲染', async () => {
    const dialog = mountDialog()
    await open()
    expect(api.get).toHaveBeenCalledWith('/api/current/export/override-conflicts')
    const fields = document.body.querySelectorAll('.revision-field')
    expect(fields).toHaveLength(2)
    for (const field of fields) {
      expect(field.querySelector('textarea[aria-label]')).toBeTruthy()
      expect(field.querySelector('.revision-field__actions button:last-child')?.textContent?.trim()).toBe('保存')
    }
    expect(inputs()).toHaveLength(2)
    expect(inputs()[0].value).toBe('诱惑之')
    expect(inputs()[1].value).toBe('旧译名')
    expect(document.body.textContent).toContain("Temptation's Ballad")
    expect(dialog.emitted('changed')).toBeUndefined()
  })

  it('保存条目译文后重拉清单并通知页面', async () => {
    const dialog = mountDialog()
    await open()
    await type(inputs()[0], '新条目译名')
    buttonsByText('保存')[0].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/quality/ui/403', {
      action: 'save', project: 'sample', revision: 'r1', reference: 'glossary', variable: '', translation: '新条目译名',
    })
    expect(api.get).toHaveBeenCalledTimes(2)
    expect(dialog.emitted('changed')).toHaveLength(1)
  })

  it('确认后只生成草稿，保存其他行不丢失输入', async () => {
    api.get.mockResolvedValue({ project: 'sample', model_revision: 'model-A', rows: [glossaryRow, nameRow] })
    const dialog = mountDialog()
    await open()
    buttonsByText('AI 重译')[0].click()
    await flushPromises()
    expect(api.post).not.toHaveBeenCalled()
    expect(document.body.textContent).toContain('仅生成草稿')
    const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
    buttons[buttons.length - 1].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/quality/ui/403', {
      action: 'suggest', project: 'sample', revision: 'r1', reference: 'glossary', variable: '', translation: '', model_revision: 'model-A',
    })
    expect(inputs()[0].value).toBe('AI 译名')
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(dialog.emitted('changed')).toBeUndefined()
    await type(inputs()[2], '第二条')
    api.get.mockResolvedValueOnce({ project: 'sample', rows: [glossaryRow] })
    buttonsByText('保存')[2].click()
    await flushPromises()
    expect(inputs()[0].value).toBe('AI 译名')
    expect(dialog.emitted('changed')).toHaveLength(1)
    expect(api.patch).not.toHaveBeenCalled()
  })

  it('模型切换后阻止所有行重译，刷新后只按新确认发送', async () => {
    const list = { project: 'sample', rows: [glossaryRow, nameRow] }
    api.get.mockResolvedValueOnce({ ...list, model_revision: 'model-A' })
      .mockResolvedValueOnce({ ...list, model_revision: 'model-B' })
    api.post.mockRejectedValueOnce({ code: 'SCOPE_CHANGED', status: 409 })
    mountDialog()
    await open()
    async function confirm() {
      const buttons = document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')
      buttons[buttons.length - 1].click()
      await flushPromises()
    }
    buttonsByText('AI 重译')[0].click()
    await flushPromises()
    await confirm()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).toContain('审查范围或配置已变化，请重新预览')
    expect(buttonsByText('AI 重译').filter(b => !b.disabled)).toHaveLength(0)
    expect(inputs()[0].readOnly).toBe(false)
    buttonsByText('刷新')[0].click()
    await flushPromises()
    expect(document.body.textContent).not.toContain('仅生成草稿')
    buttonsByText('AI 重译')[1].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledTimes(1)
    await confirm()
    expect(api.post).toHaveBeenCalledTimes(2)
    expect(api.post).toHaveBeenLastCalledWith('/api/current/quality/dialogue/12',
      expect.objectContaining({ action: 'suggest', model_revision: 'model-B' }))
    expect(inputs()[2].value).toBe('AI 译名')
  })

  it('保存术语译名并保留提取来源', async () => {
    mountDialog()
    await open()
    expect(document.body.textContent).toContain('术语表译名')
    await type(inputs()[1], '新术语')
    buttonsByText('保存')[1].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/quality/ui/403', {
      action: 'save_reference', project: 'sample', revision: 'r1', reference: 'glossary', variable: '', translation: '新术语',
    })
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('缺少模型版本时禁用重译，保存人名译名仍带变量', async () => {
    api.get.mockResolvedValue({ project: 'sample', rows: [nameRow] })
    mountDialog()
    await open()
    expect(buttonsByText('AI 重译')[0].disabled).toBe(true)
    await type(inputs()[1], '新名')
    buttonsByText('保存')[1].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/quality/dialogue/12', {
      action: 'save_reference', project: 'sample', revision: 'r2', reference: 'name', variable: 'stephanie', translation: '新名',
    })
  })

  it('保存失败不重拉清单、不发 changed、保留输入', async () => {
    api.post.mockRejectedValue(new Error('boom'))
    const dialog = mountDialog()
    await open()
    await type(inputs()[0], '新条目译名')
    buttonsByText('保存')[0].click()
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(dialog.emitted('changed')).toBeUndefined()
    expect(inputs()[0].value).toBe('新条目译名')
  })

  it('缺定位字段时条目一侧禁用', async () => {
    api.get.mockResolvedValue({ project: 'sample', rows: [{ ...glossaryRow, entry_kind: '', entry_id: 0 }] })
    mountDialog()
    await open()
    expect(buttonsByText('保存')[0].disabled).toBe(true)
    expect(buttonsByText('AI 重译')[0].disabled).toBe(true)
    expect(buttonsByText('保存')[1].disabled).toBe(true)
  })

  it('清空输入时保存禁用', async () => {
    mountDialog()
    await open()
    await type(inputs()[0], '   ')
    expect(buttonsByText('保存')[0].disabled).toBe(true)
  })

  it('超过一页时分页', async () => {
    const rows = Array.from({ length: 25 }, (_, i) => ({
      ...glossaryRow, original: `词${i}`, entry: `条目${i}`, injected: `术语${i}`,
    }))
    api.get.mockResolvedValue({ project: 'sample', rows })
    mountDialog()
    await open()
    expect(inputs()).toHaveLength(40)
    expect(document.body.querySelector('.n-pagination')).not.toBeNull()
  })

  it('拒绝旧版本并保护草稿，关闭和刷新都不能静默丢弃', async () => {
    const dialog = mountDialog()
    await open()
    await type(inputs()[0], '我的修订')
    api.post.mockRejectedValueOnce({ code: 'QUALITY_CONFLICT' })
    buttonsByText('保存')[0].click()
    await flushPromises()
    expect(inputs()[0].value).toBe('我的修订')
    expect(inputs()[0].readOnly).toBe(true)
    expect(buttonsByText('AI 重译')[0].disabled).toBe(true)
    dialog.getComponent({ name: 'Modal' }).vm.$emit('update:show', false)
    await flushPromises()
    expect(document.body.textContent).toContain('放弃未保存的修改')
    expect(dialog.emitted('update:show')).toBeUndefined()
    document.querySelector<HTMLButtonElement>('.n-dialog__action button')!.click()
    await flushPromises()
    expect(inputs()[0].value).toBe('我的修订')
    const unload = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(unload)
    expect(unload.defaultPrevented).toBe(true)
    api.get.mockResolvedValueOnce({ project: 'sample', rows: [{ ...glossaryRow, entry: '人工修订', revision: 'new' }] })
    buttonsByText('取消')[0].click()
    await flushPromises()
    expect(inputs()[0].value).toBe('人工修订')
    expect(inputs()[0].readOnly).toBe(false)
  })

  it('失败可重试，过期项目的响应不回填', async () => {
    api.get.mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce({ project: 'another', rows: [glossaryRow] })
    mountDialog()
    await open()
    expect(document.body.textContent).toContain('检查失败')
    buttonsByText('刷新')[0].click()
    await flushPromises()
    expect(inputs()).toHaveLength(0)
    expect(document.body.textContent).toContain('检查失败')
    buttonsByText('刷新')[0].click()
    await flushPromises()
    expect(inputs()).toHaveLength(2)
  })

  it('关闭后忽略未完成加载，当条目消失时保留其他草稿供复制', async () => {
    let release!: (data: unknown) => void
    api.get.mockImplementationOnce(() => new Promise(r => { release = r }))
      .mockResolvedValueOnce({ project: 'sample', rows: [glossaryRow, nameRow] })
      .mockResolvedValueOnce({ project: 'sample', rows: [] })
    mountDialog()
    await open()
    await host!.setProps({ show: false })
    release({ project: 'sample', rows: [glossaryRow] })
    await flushPromises()
    await open()
    await type(inputs()[1], '术语草稿')
    await type(inputs()[2], '另一条修订')
    buttonsByText('保存')[2].click()
    await flushPromises()
    expect(inputs()).toHaveLength(2)
    expect(inputs()[1].value).toBe('术语草稿')
    expect(inputs()[1].readOnly).toBe(true)
    expect(buttonsByText('保存')[1].disabled).toBe(true)
  })

  it('无冲突时显示空状态', async () => {
    api.get.mockResolvedValue({ project: 'sample', rows: [] })
    mountDialog()
    await open()
    expect(inputs()).toHaveLength(0)
    expect(document.body.textContent).toContain('没有同名冲突')
  })
})

it('批量重译仅发送可编辑且未改动的行，错误后停止并保留后续选择', async () => {
  api.get.mockResolvedValue({ project: 'sample', model_revision: 'model-A',
    rows: [glossaryRow, nameRow, { ...nameRow, entry_id: 13 }, { ...nameRow, entry_id: 14 }] })
  api.post.mockResolvedValueOnce({ draft: '第一条草稿' }).mockRejectedValueOnce(new Error('offline'))
  const dialog = mountDialog()
  await open()
  document.querySelector<HTMLElement>('.selection-bar [role=checkbox]')!.click()
  await flushPromises()
  await type(inputs()[6], '手工草稿')
  buttonsByText('AI 重译 (3)')[0].click()
  await flushPromises()
  expect(api.post).not.toHaveBeenCalled()
  Array.from(document.querySelectorAll<HTMLButtonElement>('.n-popconfirm button')).at(-1)!.click()
  await flushPromises()
  expect(api.post.mock.calls.map(c => c[0])).toEqual(['/api/current/quality/ui/403', '/api/current/quality/dialogue/12'])
  expect(inputs()[0].value).toBe('第一条草稿')
  expect(inputs()[6].value).toBe('手工草稿')
  expect(buttonsByText('AI 重译 (1)')).toHaveLength(1)
  expect(dialog.emitted('changed')).toBeUndefined()
})

it('路由离开与关闭冲突窗口共用草稿保护，取消保留输入，确认后继续导航', async () => {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/export', component: OverrideConflictsDialog, props: { show: true, project: 'sample', hasTranslator: true } },
      { path: '/other', component: { template: '<p>Other</p>' } },
    ],
  })
  await router.push('/export')
  host = mount({ components: { NMessageProvider }, template: '<n-message-provider><router-view /></n-message-provider>' },
    { global: { plugins: [router], stubs: { transition: false } }, attachTo: document.body })
  await flushPromises()
  await type(inputs()[0], '未保存手稿')
  const action = (text: string) => buttonsByText(text).find(b => b.closest('.n-dialog'))!
  const first = router.push('/other')
  await flushPromises()
  action('继续编辑').click()
  expect(isNavigationFailure(await first, NavigationFailureType.aborted)).toBe(true)
  expect(router.currentRoute.value.path).toBe('/export')
  expect(inputs()[0].value).toBe('未保存手稿')
  const second = router.push('/other')
  await flushPromises()
  expect(action('放弃修改并继续').classList.contains('n-button--warning-type')).toBe(true)
  action('放弃修改并继续').click()
  await second
  expect(router.currentRoute.value.path).toBe('/other')
  expect(api.post).not.toHaveBeenCalled()
})
