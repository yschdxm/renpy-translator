import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { enableAutoUnmount, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { NInput, NModal, NSwitch } from 'naive-ui'
import { api } from '../src/api/client'
import { flushDrafts, hasDirtyDrafts, prepareDrafts, readDraft } from '../src/lib/workspaceDraft'
import { useSessionStore } from '../src/stores/session'
import QualityCheck from '../src/components/QualityCheck.vue'
import OverrideConflictsDialog from '../src/components/OverrideConflictsDialog.vue'
import UsagePrices from '../src/components/UsagePrices.vue'
import QuotaSettings from '../src/components/QuotaSettings.vue'

vi.mock('naive-ui', async original => ({
  ...(await original<typeof import('naive-ui')>()),
  useMessage: () => ({ warning: vi.fn(), success: vi.fn() }),
}))
const get = vi.spyOn(api, 'get')
const post = vi.spyOn(api, 'post')
const put = vi.spyOn(api, 'put')
const button = (page: VueWrapper, label: string) => page.findAll('button').find(b => b.text() === label)!
const modalButton = (label: string) => [...document.querySelectorAll('button')].find(b => b.textContent?.trim() === label)!
enableAutoUnmount(afterEach)
beforeEach(async () => {
  setActivePinia(createPinia())
  useSessionStore().currentProject = 'demo'
  await prepareDrafts(false)
})
afterEach(() => {
  flushDrafts()
  sessionStorage.clear()
  vi.resetAllMocks()
})
const review = { id: 3, origin: 'origin', revision: 'old', original: 'word', translation: '译文',
  ignored: false, issues: ['note'], reasons: [], error: false, token: 'not-for-storage' }
async function quality(rows: object[]) {
  get.mockResolvedValueOnce({ project: 'demo', rows })
  const page = mount(QualityCheck, { props: { kind: 'ui' } })
  await page.get('[data-quality]').trigger('click')
  await flushPromises()
  return page
}
it('质量复核重建后逐条核版，确认覆盖只清除已提交行，已消失行仍可复制或取消', async () => {
  const first = await quality([review, { ...review, id: 4, origin: 'other', revision: 'second' }])
  first.findAllComponents(NInput).forEach((c,i) => c.vm.$emit('update:value', '修改' + i))
  flushDrafts()
  first.unmount()
  expect(hasDirtyDrafts()).toBe(true)
  expect(JSON.stringify(readDraft('quality.ui'))).not.toContain('not-for-storage')
  const next = await quality([{ ...review, revision: 'latest', translation: '新版' }])
  expect(next.findAllComponents(NInput).map(c => c.props('value'))).toEqual(['修改1', '修改0'])
  expect(next.findAllComponents(NInput)[0].props('readonly')).toBe(true)
  expect(post).not.toHaveBeenCalled()
  post.mockResolvedValueOnce({ row: null })
  modalButton('确认覆盖').click()
  await flushPromises()
  expect(post).toHaveBeenCalledWith('/api/current/quality/ui/3', expect.objectContaining({ revision: 'latest', translation: '修改0' }))
  expect(JSON.stringify(readDraft('quality.ui'))).toContain('修改1')
  expect(JSON.stringify(readDraft('quality.ui'))).not.toContain('修改0')
  get.mockResolvedValueOnce({ project: 'demo', rows: [] })
  modalButton('取消').click()
  await flushPromises()
  expect(hasDirtyDrafts()).toBe(false)
})

const conflict = { kind: 'name', entry_kind: 'dialogue', entry_id: 2, original: 'A', label: '人名表',
  entry: '甲', injected: '乙', variable: 'a', revision: 'r1', api_key: 'not-for-storage' }
async function conflicts(rows: object[]) {
  get.mockResolvedValueOnce({ project: 'demo', rows })
  const page = mount(OverrideConflictsDialog, { props: { project: 'demo', show: true, hasTranslator: false } })
  await flushPromises()
  return page
}
it('同名冲突保留参考译名草稿，版本失配锁定，确认丢弃才删除', async () => {
  const first = await conflicts([conflict])
  first.findAllComponents(NInput)[1].vm.$emit('update:value', '待保存')
  flushDrafts()
  first.unmount()
  expect(hasDirtyDrafts()).toBe(true)
  expect(JSON.stringify(readDraft('export.conflicts'))).not.toContain('not-for-storage')
  const next = await conflicts([{ ...conflict, revision: 'r2' }])
  const input = next.findAllComponents(NInput)[1]
  expect(input.props('value')).toBe('待保存')
  expect(input.props('readonly')).toBe(true)
  next.findAllComponents(NModal)[0].vm.$emit('update:show', false)
  await flushPromises()
  expect(hasDirtyDrafts()).toBe(true)
  modalButton('放弃修改并继续').click()
  await flushPromises()
  expect(hasDirtyDrafts()).toBe(false)
  expect(post).not.toHaveBeenCalled()
})

const price = { config: 'A', model: 'M', currency: 'USD', input: '1', output: '2', cache_read: null,
  cache_write: null, version: 1, password: 'not-for-storage' }
async function prices(items: object[], models = false) {
  get.mockResolvedValueOnce({ items })
  const page = mount(UsagePrices, { props: models ? { targets: [price] } : {} })
  await flushPromises()
  return page
}
it('费率按入口与目标恢复分时编辑，版本变化时保留草稿且禁止提交', async () => {
  const first = await prices([price])
  await first.get('input[inputmode="decimal"]').setValue('3.15')
  first.getComponent(NSwitch).vm.$emit('update:value', true)
  await flushPromises()
  await first.get('input[type="time"]').setValue('11:30')
  flushDrafts()
  first.unmount()
  expect(hasDirtyDrafts()).toBe(true)
  expect(JSON.stringify(readDraft('usage.prices'))).not.toContain('not-for-storage')
  const other = await prices([price], true)
  expect(other.get<HTMLInputElement>('input[inputmode="decimal"]').element.value).toBe('1')
  other.unmount()
  const next = await prices([{ ...price, model: 'B' }, { ...price, version: 2 }])
  expect(next.get<HTMLInputElement>('input[inputmode="decimal"]').element.value).toBe('3.15')
  expect(next.get<HTMLInputElement>('input[type="time"]').element.value).toBe('11:30')
  expect(next.text()).toContain('价格版本已变化')
  await next.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  get.mockResolvedValueOnce({ items: [price] })
  await button(next, '放弃草稿并重新加载').trigger('click')
  await flushPromises()
  expect(hasDirtyDrafts()).toBe(false)
})

const policy = { version: 1, concurrency: 2, rpm: 0, tpm: 0, budgets: [], limits: [], groups: {}, secret: 'not-for-storage' }
async function quota(version: number) {
  get.mockImplementation(async url => url === '/api/quota/policies' ? { ...policy, version } :
    { page: 1, size: 10, total: 1, items: [{ send_id: 's', status: 'pending', currency: 'USD', ts: '2026-01-01T00:00:00Z' }] })
  const page = mount(QuotaSettings)
  await flushPromises()
  return page
}
it('预算保留策略和基准版本，不存核实依据，过期策略禁止覆盖', async () => {
  const first = await quota(1)
  await first.get('[aria-label="RPM"]').setValue('62')
  await button(first, '待核对 (1)').trigger('click')
  await button(first, '核实费用').trigger('click')
  await first.get('[aria-label="核实依据"]').setValue('private-evidence')
  flushDrafts()
  expect(hasDirtyDrafts()).toBe(true)
  expect(JSON.stringify(sessionStorage)).not.toMatch(/private-evidence|not-for-storage/)
  const unload = new Event('beforeunload', { cancelable: true })
  window.dispatchEvent(unload)
  expect(unload.defaultPrevented).toBe(true)
  const close = vi.fn()
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  window.addEventListener('rt-window-closing', close)
  try {
    window.dispatchEvent(new Event('rt-window-closing'))
    expect(confirm).toHaveBeenCalledOnce()
    expect(close).not.toHaveBeenCalled()
    first.unmount()
    window.dispatchEvent(new Event('rt-window-closing'))
    expect(close).toHaveBeenCalledOnce()
  } finally {
    window.removeEventListener('rt-window-closing', close)
    confirm.mockRestore()
  }
  const next = await quota(2)
  expect(next.get<HTMLInputElement>('[aria-label="RPM"]').element.value).toBe('62')
  expect(next.text()).toContain('配额策略已更新')
  await next.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  await button(next, '放弃草稿并重新加载').trigger('click')
  await flushPromises()
  expect(hasDirtyDrafts()).toBe(false)
})

it('费率恢复后仍需确认覆盖历史，同版本不同计价范围也禁止覆盖', async () => {
  const source = { ...price, scope: 4 }
  const first = await prices([source], true)
  await first.get('input[inputmode="decimal"]').setValue('4.5')
  await first.get('input[type="checkbox"]').setValue(true)
  await first.get('form').trigger('submit')
  expect(first.text()).toContain('确认覆盖')
  flushDrafts()
  first.unmount()
  const next = await prices([source], true)
  expect(next.text()).not.toContain('确认覆盖')
  await next.get('form').trigger('submit')
  expect(next.text()).toContain('确认覆盖')
  expect(put).not.toHaveBeenCalled()
  next.unmount()
  const changed = await prices([{ ...source, scope: 5 }], true)
  expect(changed.text()).toContain('价格版本已变化')
  await changed.get('form').trigger('submit')
  expect(put).not.toHaveBeenCalled()
  changed.unmount()
  const removed = await prices([], true)
  expect(removed.text()).toContain('价格版本已变化')
  expect(removed.get<HTMLInputElement>('input[inputmode="decimal"]').element.value).toBe('4.5')
})

it('同版本费率与预算可分别保存，失败不清空，保存一个不影响另一个', async () => {
  const first = await prices([price])
  await first.get('input[inputmode="decimal"]').setValue('8.55')
  first.unmount()
  const initial = await quota(1)
  await initial.get('[aria-label="RPM"]').setValue('80')
  initial.unmount()
  flushDrafts()
  const next = await prices([price])
  put.mockRejectedValueOnce(Error('offline'))
  await next.get('form').trigger('submit')
  await flushPromises()
  expect(next.text()).toContain('offline')
  expect(readDraft('usage.prices')).toMatchObject({price:{input:'8.55'}})
  put.mockResolvedValueOnce({ ...price, version: 2, input: '8.55' })
  await next.get('form').trigger('submit')
  await flushPromises()
  expect(readDraft('usage.prices')).toBeNull()
  expect(hasDirtyDrafts()).toBe(true)
  const restored = await quota(1)
  expect(restored.get<HTMLInputElement>('[aria-label="RPM"]').element.value).toBe('80')
  put.mockResolvedValueOnce({ ...policy, version: 2, rpm: 80 })
  await restored.get('form').trigger('submit')
  await flushPromises()
  expect(put).toHaveBeenLastCalledWith('/api/quota/policies', expect.objectContaining({ version: 1, rpm: 80 }))
  expect(hasDirtyDrafts()).toBe(false)
})
