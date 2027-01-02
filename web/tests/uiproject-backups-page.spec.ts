import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { KeepAlive, h } from 'vue'
import { NCheckbox, NConfigProvider, NSelect } from 'naive-ui'
import { flushPromises, mount } from '@vue/test-utils'
import BackupsPage from '../src/pages/BackupsPage.vue'
import { applyPreferences } from '../src/i18n'
import { api, toastError } from '../src/api/client'
import { isGui, openFolder, pickDirectory } from '../src/api/native'
import type { Inventory } from '../src/composables/preferences'
import { useProjectsStore } from '../src/stores/projects'

const push = vi.fn()
const success = vi.fn()
const warning = vi.fn()
const runJob = vi.fn(async (fn: () => Promise<unknown>, onDone?: () => Promise<void>) => {
  const res = await fn()
  if (onDone) await onDone()
  return res
})

vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}<slot name="actions" /></header>' },
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), postForm: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/api/native', () => ({
  isGui: vi.fn(() => false),
  openFolder: vi.fn(),
  pickDirectory: vi.fn(),
}))
vi.mock('../src/composables/useJobTask', () => ({
  useJobTask: () => ({ runJob }),
}))
vi.mock('../src/composables/pageActivation', () => ({
  usePageActivation: vi.fn(),
}))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({ success }),
  useDialog: () => ({ warning }),
}))

const sampleInventory: Inventory = {
  folder: 'D:/backups',
  free: 5000000,
  unreadable: ['broken-proj'],
  items: [
    {
      id: 'b1',
      name: 'Alpha',
      version: '1.0',
      size: 1024,
      created: '2026-01-01T10:00:00',
      folder: 'D:/backups',
      current: ['alpha'],
      history: [],
      missing: false,
      verified: true,
    },
    {
      id: 'b2',
      name: 'Beta',
      version: '2.0',
      size: 4096,
      created: '2026-01-02T10:00:00',
      folder: 'D:/backups',
      current: [],
      history: ['beta-old'],
      missing: false,
      verified: false,
    },
    {
      id: 'b3',
      name: 'Gamma',
      version: '0.9',
      size: 2048,
      created: '2026-01-03T10:00:00',
      folder: 'D:/backups',
      current: [],
      history: [],
      missing: true,
      verified: null,
    },
  ],
}

function mountPage() {
  return mount({
    setup() {
      return () => h(NConfigProvider, null, () => h(KeepAlive, null, () => h(BackupsPage)))
    },
  }, { attachTo: document.body })
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
  vi.mocked(isGui).mockReturnValue(false)
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('BackupsPage 游戏备份管理', () => {
  it('语言切换保留筛选语义和按大小排序，备份名称原样显示', async () => {
    vi.mocked(api.get).mockImplementation(async url => url === '/api/backups' ? sampleInventory : [])
    const wrapper = mountPage()
    try {
      await flushPromises()
      const [filter, sort] = wrapper.findAllComponents(NSelect)
      filter.vm.$emit('update:value', '当前使用')
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(wrapper.text()).toContain('Alpha')
      expect(wrapper.text()).not.toContain('· 无')
      expect(wrapper.text()).not.toContain('Beta')
      expect(filter.props('options')).toContainEqual({ label: 'In use', value: '当前使用' })
      filter.vm.$emit('update:value', '全部')
      sort.vm.$emit('update:value', '大小')
      await flushPromises()
      expect(wrapper.text()).toContain('Beta')
      expect(wrapper.text().indexOf('Beta')).toBeLessThan(wrapper.text().indexOf('Gamma'))
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })
  it('加载备份列表、指标、不可读项目警告，并支持搜索过滤空态', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/backups') return sampleInventory
      if (url === '/api/projects') return [{ name: 'alpha' }]
      return []
    })
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.text()).toContain('3 份')
    expect(wrapper.text()).toContain('无法读取以下项目')
    expect(wrapper.text()).toContain('broken-proj')
    expect(wrapper.text()).toContain('Alpha')
    expect(wrapper.text()).toContain('上次校验通过')
    expect(wrapper.text()).toContain('校验失败')
    expect(wrapper.text()).toContain('未校验')

    const search = wrapper.get('.page-shell__head .page-toolbar + .page-filters input[placeholder="查找游戏、版本或项目"]')
    await search.setValue('nonexistent')
    await flushPromises()
    expect(wrapper.text()).toContain('没有符合条件的原游戏备份')

    await search.setValue('beta-old')
    await flushPromises()
    expect(wrapper.text()).toContain('Beta')
    expect(wrapper.text()).not.toContain('Alpha')
    wrapper.unmount()
  })

  it('刷新失败时提示错误但不崩溃', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('offline'))
    const wrapper = mountPage()
    await flushPromises()
    expect(toastError).toHaveBeenCalledOnce()
    expect(wrapper.get('[role="alert"]').text()).toContain('加载失败')
    vi.mocked(api.get).mockResolvedValueOnce(sampleInventory).mockResolvedValueOnce([])
    await wrapper.get('button[aria-label="重试"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('原游戏备份')
    wrapper.unmount()
  })

  it('支持校验、GUI 打开目录、从备份建项与跳转修复项目', async () => {
    vi.mocked(isGui).mockReturnValue(true)
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/backups') return sampleInventory
      return [{ name: 'alpha', project_id: 'original', generation: 2 }]
    })
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'verify-1' })

    const wrapper = mountPage()
    await flushPromises()

    await wrapper.findAll('button').find(b => b.text() === '打开目录')!.trigger('click')
    expect(openFolder).toHaveBeenCalledWith('D:/backups')

    const repairBtn = wrapper.findAll('button').find(b => b.text() === '修复 alpha')!
    useProjectsStore().list[0].project_id = 'reused'
    await repairBtn.trigger('click')
    expect(push).toHaveBeenCalledWith({
      path: '/projects', query: { repair: 'alpha', project_id: 'original', generation: '2' },
    })

    const fromBackupBtns = wrapper.findAll('button').filter(b => b.text() === '从备份建项')
    // 默认按时间倒序：Gamma(missing) / Beta(verified=false) / Alpha(ok)
    await fromBackupBtns[2].trigger('click')
    expect(push).toHaveBeenCalledWith({ path: '/projects', query: { original: 'b1' } })

    await wrapper.findAll('button').find(b => b.text() === '校验')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/backups/b3/verify')
    wrapper.unmount()
  })

  it('支持全选、单选和删除关联备份（含成功与失败路径）', async () => {
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/backups') return sampleInventory
      return [{ name: 'alpha' }]
    })
    vi.mocked(api.post).mockResolvedValueOnce({}).mockRejectedValueOnce(new Error('delete failed'))

    const wrapper = mountPage()
    await flushPromises()

    const checkboxes = wrapper.findAllComponents(NCheckbox)
    checkboxes[1].vm.$emit('update:checked', true)
    await flushPromises()
    expect(checkboxes[0].props('indeterminate')).toBe(true)
    const search = wrapper.get('.page-filters input')
    await search.setValue('missing')
    await search.setValue('')
    expect(checkboxes[0].props('indeterminate')).toBe(false)
    expect(wrapper.findAll('button').some(b => b.text().startsWith('删除所选'))).toBe(false)
    // checkboxes[0] is 全选当前列表
    checkboxes[0].vm.$emit('update:checked', true)
    await flushPromises()
    const batchDel = wrapper.findAll('button').find(b => b.text().startsWith('删除所选'))!
    expect(batchDel.attributes('disabled')).toBeUndefined()
    await batchDel.trigger('click')
    expect(warning).toHaveBeenCalledTimes(1)
    const firstOpts = warning.mock.calls[0][0]
    expect(firstOpts.content).toContain('3 份备份')
    expect(firstOpts.content).toContain('存在关联项目')
    await firstOpts.onPositiveClick()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/backups/delete', {
      ids: ['b3', 'b2', 'b1'],
      confirm_linked: true,
    })
    expect(success).toHaveBeenCalledWith('已删除所选备份')

    // 取消选择后单删 b1 并触发失败分支
    checkboxes[1].vm.$emit('update:checked', true)
    checkboxes[1].vm.$emit('update:checked', false)
    await flushPromises()
    const singleDel = wrapper.findAll('button').find(b => b.text() === '删除')!
    await singleDel.trigger('click')
    await warning.mock.calls[1][0].onPositiveClick()
    await flushPromises()
    expect(toastError).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('为已有项目补备份弹窗支持 GUI 选目录并提交 FormData', async () => {
    vi.mocked(isGui).mockReturnValue(true)
    vi.mocked(pickDirectory).mockResolvedValueOnce('D:/games/alpha')
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/backups') return sampleInventory
      return [{ name: 'alpha' }, { name: 'beta' }]
    })
    vi.mocked(api.postForm).mockResolvedValueOnce({ job_id: 'attach-1' })

    const wrapper = mountPage()
    await flushPromises()

    await wrapper.findAll('button').find(b => b.text() === '为项目补备份')!.trigger('click')
    await flushPromises()

    // 选择项目
    const select = wrapper.findAllComponents(NSelect).at(-1)!
    select.vm.$emit('update:value', 'alpha')
    const verInput = [...document.body.querySelectorAll('input')].find(i => i.placeholder === '版本说明（可选）')!
    verInput.value = 'v1.1'
    verInput.dispatchEvent(new Event('input'))

    const browseBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '浏览')!
    browseBtn.click()
    await flushPromises()
    expect(pickDirectory).toHaveBeenCalledTimes(1)

    const submitBtn = [...document.body.querySelectorAll('button')].find(b => b.textContent?.trim() === '备份并关联')!
    submitBtn.click()
    await flushPromises()

    expect(api.postForm).toHaveBeenCalledTimes(1)
    const [url, form] = vi.mocked(api.postForm).mock.calls[0]
    expect(url).toBe('/api/backups/attach/alpha')
    expect((form as FormData).get('game_dir')).toBe('D:/games/alpha')
    expect((form as FormData).get('version')).toBe('v1.1')
    wrapper.unmount()
  })
})
