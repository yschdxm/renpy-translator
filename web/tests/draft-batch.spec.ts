import { ref } from 'vue'
import { expect, it, vi } from 'vitest'
import { useDraftBatch } from '../src/composables/useDraftBatch'

function fixture() {
  const rows = ref([
    { id: 1, kind: 'ui', draft: '' },
    { id: 1, kind: 'dialogue', draft: '' },
    { id: 2, kind: 'ui', draft: '手工' },
    { id: 3, kind: 'ui', draft: '' },
  ])
  const enabled = ref(true)
  const model = ref('v1')
  const offset = ref(0)
  const request = vi.fn(async (row: typeof rows.value[number], version: string) =>
    ({ draft: [row.kind, row.id, version].join('-') }))
  const batch = useDraftBatch({
    filtered: () => rows.value, shown: () => rows.value.slice(offset.value, offset.value + 2),
    eligible: row => !row.draft, enabled: () => enabled.value, epoch: () => 1, valid: t => t === 1,
    model, busy: ref(false), loading: ref(false), label: row => row.kind + '#' + row.id,
    request, receive(row, draft) { row.draft = draft }, failed: vi.fn(),
  })
  return { ...batch, offset, model, enabled, rows, request }
}

it('取消本页保留其他页，跳过已编辑项，相同 ID 的不同类型分别提交', async () => {
  const { controls, offset, select, rows, request } = fixture()
  select(rows.value[0], true)
  expect(controls.value.page.partial).toBe(true)
  controls.value.selectFiltered()
  expect(controls.value.labels).toEqual(['ui#1', 'dialogue#1', 'ui#3'])
  offset.value = 2
  expect(controls.value.page.checked).toBe(true)
  controls.value.togglePage(false)
  expect(controls.value.labels).toEqual(['ui#1', 'dialogue#1'])
  expect(controls.value.page).toMatchObject({ checked: false, partial: false })
  const confirmed = controls.value.confirm
  await Promise.all([confirmed(), confirmed()])
  expect(request).toHaveBeenCalledTimes(2)
  expect(rows.value.map(r => r.draft)).toEqual(['ui-1-v1', 'dialogue-1-v1', '手工', ''])
})

it('模型变更或翻译不可用后旧确认不能重放，必须重新选择', async () => {
  const { controls, model, enabled, request } = fixture()
  controls.value.selectFiltered()
  const old = controls.value.confirm
  model.value = 'v2'
  expect(controls.value.labels).toEqual([])
  controls.value.togglePage(true)
  await old()
  expect(request).not.toHaveBeenCalled()
  const next = controls.value.confirm
  enabled.value = false
  controls.value.selectFiltered()
  expect(controls.value.disabled).toBe(true)
  expect(controls.value.labels).toEqual([])
  await next()
  expect(request).not.toHaveBeenCalled()
})

it('在途请求返回时保留新人工输入并停止发送后续条目', async () => {
  const { controls, rows, request } = fixture()
  controls.value.selectFiltered()
  const work = controls.value.confirm()
  rows.value[0].draft = '刚刚人工输入'
  await work
  expect(request).toHaveBeenCalledTimes(1)
  expect(rows.value[0].draft).toBe('刚刚人工输入')
  expect(controls.value.labels).toEqual(['dialogue#1', 'ui#3'])
})
