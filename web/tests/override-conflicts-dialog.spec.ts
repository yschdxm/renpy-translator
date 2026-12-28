import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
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
  entry_kind: 'ui', entry_id: 403, variable: '', term_type: 'ui', source: 'ai',
}
const nameRow = {
  kind: 'name', label: '人名表', original: 'Stephanie',
  entry: '斯蒂芬妮', injected: '史蒂芬妮',
  entry_kind: 'dialogue', entry_id: 12, variable: 'stephanie',
  term_type: '', source: '',
}

let host: ReturnType<typeof mount> | null = null

function mountDialog() {
  const Host = defineComponent({
    props: { show: { type: Boolean, default: false } },
    setup: (props) => () => h(NMessageProvider, null,
      { default: () => h(OverrideConflictsDialog, { show: props.show }) }),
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
  return Array.from(document.body.querySelectorAll('input')) as HTMLInputElement[]
}

function buttonsByText(text: string) {
  return Array.from(document.body.querySelectorAll('button'))
    .filter((b) => b.textContent?.trim() === text) as HTMLButtonElement[]
}

async function type(el: HTMLInputElement, value: string) {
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
  api.get.mockResolvedValue({ rows: [glossaryRow] })
  api.patch.mockResolvedValue({ ok: true })
  api.post.mockResolvedValue({ translated_text: 'AI 译名' })
})

describe('同名冲突逐条修订对话框', () => {
  it('打开时拉取完整清单并渲染', async () => {
    const dialog = mountDialog()
    await open()
    expect(api.get).toHaveBeenCalledWith('/api/current/export/override-conflicts')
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
    expect(api.patch).toHaveBeenCalledWith('/api/current/texts/ui/403',
      { translated_text: '新条目译名' })
    expect(api.get).toHaveBeenCalledTimes(2)
    expect(dialog.emitted('changed')).toHaveLength(1)
  })

  it('AI 重译条目后重拉清单并通知页面', async () => {
    const dialog = mountDialog()
    await open()
    buttonsByText('AI 重译')[0].click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/texts/ui/403/translate')
    expect(api.get).toHaveBeenCalledTimes(2)
    expect(dialog.emitted('changed')).toHaveLength(1)
  })

  it('保存术语译名并保留提取来源', async () => {
    mountDialog()
    await open()
    expect(document.body.textContent).toContain('术语表译名')
    await type(inputs()[1], '新术语')
    buttonsByText('保存')[1].click()
    await flushPromises()
    expect(api.patch).toHaveBeenCalledWith(
      "/api/current/glossary/Temptation's%20Ballad",
      { cn_term: '新术语', term_type: 'ui' })
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('保存人名译名带变量', async () => {
    api.get.mockResolvedValue({ rows: [nameRow] })
    mountDialog()
    await open()
    await type(inputs()[1], '新名')
    buttonsByText('保存')[1].click()
    await flushPromises()
    expect(api.patch).toHaveBeenCalledWith('/api/current/names/Stephanie',
      { cn_name: '新名', variable: 'stephanie' })
  })

  it('保存失败不重拉清单、不发 changed、保留输入', async () => {
    api.patch.mockRejectedValue(new Error('boom'))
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
    api.get.mockResolvedValue({ rows: [{ ...glossaryRow, entry_kind: '', entry_id: 0 }] })
    mountDialog()
    await open()
    expect(buttonsByText('保存')[0].disabled).toBe(true)
    expect(buttonsByText('AI 重译')[0].disabled).toBe(true)
    expect(buttonsByText('保存')[1].disabled).toBe(false)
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
    api.get.mockResolvedValue({ rows })
    mountDialog()
    await open()
    expect(inputs()).toHaveLength(40)
    expect(document.body.querySelector('.n-pagination')).not.toBeNull()
  })

  it('无冲突时显示空状态', async () => {
    api.get.mockResolvedValue({ rows: [] })
    mountDialog()
    await open()
    expect(inputs()).toHaveLength(0)
    expect(document.body.textContent).toContain('没有同名冲突')
  })
})
