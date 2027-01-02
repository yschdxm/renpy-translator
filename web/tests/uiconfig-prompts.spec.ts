import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { NButton, NDropdown, NInput, NSelect, NTabs } from 'naive-ui'
import PromptsPage from '../src/pages/PromptsPage.vue'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'
import { uiLocale } from '../src/i18n'
import { api, toastError, toastOk } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'

enableAutoUnmount(afterEach)

const messageSpy = {
  success: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
}


vi.mock('../src/api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
  },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))

vi.mock('../src/composables/usePageScroll', () => ({
  usePageScroll: vi.fn(),
}))

vi.mock('../src/components/PageHeader.vue', () => ({
  default: defineComponent({
    name: 'PageHeaderStub',
    props: ['title'],
    setup(props) {
      return () => h('header', props.title)
    },
  }),
}))

vi.mock('naive-ui', async (importOriginal) => {
  const actual = await importOriginal<typeof import('naive-ui')>()
  return {
    ...actual,
    useMessage: () => messageSpy,
  }
})

const promptFixtures = [
  {
    id: 'trans/dialogue',
    category: '翻译',
    name: '对话翻译',
    description: '翻译角色对话',
    default_text: '默认对话提示词 [[src]]',
    global_override: '全局对话提示词 [[src]]',
    project_override: null,
    effective_text: '全局对话提示词 [[src]]',
    source: 'global' as const,
    placeholders: [{ token: 'src', desc: '原文内容' }],
    contract_anchors: ['<<<END>>>'],
    cache_note: '前缀缓存友好',
    version: 2,
    kind: 'business' as const,
    impact: '影响对话批量翻译',
    required: ['[[src]]'],
  },
  {
    id: 'review/name',
    category: '审查',
    name: '人名审查',
    description: '核对人名一致性',
    default_text: '默认人名提示词',
    global_override: null,
    project_override: '项目人名提示词',
    effective_text: '项目人名提示词',
    source: 'project' as const,
    placeholders: [],
    contract_anchors: [],
    cache_note: '',
    version: 3,
    kind: 'protocol' as const,
    impact: '影响人名审查解析',
    required: ['默认'],
  },
  {
    id: 'sys/safety',
    category: '其他',
    name: '只读规则',
    description: '系统保护规则',
    default_text: '内置只读文本',
    global_override: null,
    project_override: null,
    effective_text: '内置只读文本',
    source: 'default' as const,
    placeholders: [],
    contract_anchors: [],
    cache_note: '',
    version: 1,
    kind: 'protected' as const,
    impact: '全局系统边界',
    required: [],
  },
]

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

function findItemByName(wrapper: ReturnType<typeof mount>, name: string) {
  return wrapper.findAll('.prompts-item').find(d => d.text().includes(name))!
}

function findEditorTextarea(wrapper: ReturnType<typeof mount>) {
  return wrapper.find('.prompts-editor textarea')
}

async function openPanel(wrapper: ReturnType<typeof mount>, label: string) {
  const tab = wrapper.findAll('.n-tabs-tab').find(item => item.text() === label)
  expect(tab, label).toBeDefined()
  await tab!.trigger('click')
  await flushPromises()
}

function findEditorInput(wrapper: ReturnType<typeof mount>) {
  return wrapper.find('.prompts-editor').findComponent(NInput)
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

describe('PromptsPage 提示词工作台', () => {
  let pinia: ReturnType<typeof createPinia>

  beforeEach(() => {
    vi.resetAllMocks()
    uiLocale.value = 'zh-Hans'
    pinia = createPinia()
    setActivePinia(pinia)
  })

  it('切换模板语言保留草稿，预览、历史和保存独立于软件语言', async () => {
    const catalog = (locale: string) => ({
      prompts: [{ ...promptFixtures[0], global_override: locale + ' text' },
        ...['zh-Hans', 'en', 'ja'].map(code => ({ ...promptFixtures[0], id: 'target.' + code, name: code }))],
      template_locale: locale, revision: 'rev-' + locale, categories: ['翻译'], has_project: true,
    })
    const history = deferred<unknown>()
    vi.mocked(api.get).mockImplementation(async url => {
      if (url.includes('/history')) return url.endsWith('=en') ? history.promise : { history: [] }
      return catalog(new URL(url, 'http://localhost').searchParams.get('template_locale') ?? 'zh-Hans')
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const picker = wrapper.findAllComponents(NSelect).find(c => c.attributes('aria-label') === '编辑模板语言')!
    const change = async (code: string) => {
      picker.vm.$emit('update:value', code)
      await flushPromises()
    }
    await findEditorTextarea(wrapper).setValue('简中草稿')
    await change('en')
    expect(picker.props('value')).toBe('zh-Hans')
    await findButton(wrapper, '保留草稿并切换')!.trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('en text')
    expect(wrapper.text()).toContain('仅当软件语言切换')
    await findButton(wrapper, '预览请求')!.trigger('click')
    expect(api.post).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue/preview',
      { text: 'en text', template_locale: 'en' })
    await wrapper.findComponent(NTabs).vm.$emit('update:value', 'history')
    expect(api.get).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue/history?scope=global&template_locale=en',
      expect.any(AbortSignal))
    await change('zh-Hans')
    history.resolve({ history: [{ text: 'late', saved_at: 'old', version: 2 }] })
    await flushPromises()
    expect(wrapper.text()).not.toContain('late')
    expect(findEditorInput(wrapper).props('value')).toBe('简中草稿')
    await findButton(wrapper, '撤销修改')!.trigger('click')
    await change('en')
    await wrapper.getComponent(NDropdown).vm.$emit('select', 'ja')
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('ja text')
    expect(api.put).not.toHaveBeenCalled()
    vi.mocked(api.put).mockResolvedValueOnce({ ok: true })
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue', {
      scope: 'global', text: 'ja text', expected: 'en text', template_locale: 'en', revision: 'rev-en',
    })
  })

  it('切换失败保留原语言和输入，软件语言变化不覆盖草稿，全部恢复保留共享规则草稿', async () => {
    const data = {
      prompts: [promptFixtures[0], ...['zh-Hans', 'en'].map(code => ({
        ...promptFixtures[0], id: 'target.' + code, name: code + ' 规则',
      }))], categories: ['翻译'], has_project: true, revision: 'rev',
    }
    vi.mocked(api.get).mockResolvedValue(data)
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const picker = wrapper.findAllComponents(NSelect).find(c => c.attributes('aria-label') === '编辑模板语言')!
    await findEditorTextarea(wrapper).setValue('draft')
    vi.mocked(api.get).mockRejectedValueOnce(new Error('offline'))
    picker.vm.$emit('update:value', 'en')
    await flushPromises()
    await findButton(wrapper, '保留草稿并切换')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(picker.props('value')).toBe('zh-Hans')
    uiLocale.value = 'en'
    await flushPromises()
    expect(picker.props('value')).toBe('zh-Hans')
    expect(findEditorInput(wrapper).props('value')).toBe('draft')
    expect(wrapper.text()).toContain('仅当软件语言切换')
    await findButton(wrapper, '撤销修改')!.trigger('click')
    picker.vm.$emit('update:value', 'en')
    await flushPromises()
    expect(wrapper.text()).not.toContain('仅当软件语言切换')
    await findItemByName(wrapper, 'en 规则').trigger('click')
    expect(wrapper.text()).toContain('所有模板语言共享')
    expect(findButton(wrapper, '复制为草稿')).toBeUndefined()
    await findEditorTextarea(wrapper).setValue('shared draft')
    await wrapper.findAllComponents(PersistentConfirm)[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/prompts/reset', { template_locale: 'en', revision: 'rev' })
    expect(findEditorInput(wrapper).props('value')).toBe('shared draft')
    expect(api.put).not.toHaveBeenCalled()
    await findButton(wrapper, '撤销修改')!.trigger('click')
    uiLocale.value = 'zh-Hans'
    await flushPromises()
    expect(picker.props('value')).toBe('zh-Hans')
  })

  it('预览目标与模板语言独立，项目切换后丢弃仍在读取的复制结果', async () => {
    const data = {
      prompts: [{ ...promptFixtures[0], placeholders: [{ token: 'target_language', desc: '语言' }] },
        ...['zh-Hans', 'ja', 'en'].map(code => ({
          ...promptFixtures[0], id: 'target.' + code, name: code === 'en' ? '英语 · English' : code,
        }))],
      categories: ['翻译'], has_project: true,
    }
    vi.mocked(api.get).mockResolvedValue(data)
    uiLocale.value = 'en'
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const preview = wrapper.findAllComponents(NSelect).find(c => c.attributes('aria-label') === '仅切换预览语言')!
    expect(wrapper.get('.page-toolbar__meta').text()).toContain('English')
    expect(wrapper.get('.page-toolbar__meta').text()).not.toContain('英语 · English')
    expect(preview.props('options')).toContainEqual({ label: 'English', value: 'en' })
    preview.vm.$emit('update:value', 'ja')
    await findButton(wrapper, '预览请求')!.trigger('click')
    expect(api.post).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue/preview',
      { text: promptFixtures[0].global_override, template_locale: 'en', target_locale: 'ja' })
    const late = deferred<unknown>()
    vi.mocked(api.get).mockReturnValueOnce(late.promise)
    wrapper.getComponent(NDropdown).vm.$emit('select', 'ja')
    useSessionStore().currentProject = 'new-project'
    await flushPromises()
    late.resolve({ ...data, prompts: [{ ...promptFixtures[0], global_override: 'old project' }] })
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe(promptFixtures[0].global_override)
    expect(api.put).not.toHaveBeenCalled()
    vi.mocked(api.get).mockResolvedValueOnce({ ...data, prompts: [{ ...promptFixtures[0], version: 99 }] })
    wrapper.getComponent(NDropdown).vm.$emit('select', 'ja')
    await flushPromises()
    expect(toastError).toHaveBeenCalledWith(messageSpy, expect.objectContaining({ message: '模板版本不匹配' }))
    expect(findEditorInput(wrapper).props('value')).toBe(promptFixtures[0].global_override)
  })

  it('编辑协议删掉必填项后拦截保存，编辑中到达的旧预览不能显示', async () => {
    vi.mocked(api.get).mockResolvedValue({
      prompts: promptFixtures, categories: ['翻译', '审查', '其他'], has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    await findItemByName(wrapper, '人名审查').trigger('click')
    await findButton(wrapper, '解锁高级编辑')!.trigger('click')
    const preview = deferred<unknown>()
    vi.mocked(api.post).mockReturnValueOnce(preview.promise)
    await findButton(wrapper, '预览请求')!.trigger('click')
    await findEditorInput(wrapper).vm.$emit('update:value', '# 默认')
    preview.resolve({ note: '过期结果', messages: [], tools: [], warnings: [] })
    await flushPromises()
    expect(wrapper.text()).not.toContain('过期结果')
    expect(wrapper.text()).toContain('缺少必填项')
    expect(findButton(wrapper, '保存（全局）')!.props('disabled')).toBe(true)
    wrapper.unmount()
  })

  it('筛选与编辑分区，格式版本只在详情解释，切换辅助面板保留正文和选中模板', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures, categories: ['翻译', '审查', '其他'], has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    expect(wrapper.get('.prompts-sidebar').text()).not.toMatch(/v\d+/)
    expect(wrapper.get('.prompts-head').text()).not.toContain('v2')
    const search = wrapper.get('.page-shell__head .page-filters input')
    await search.setValue('人名审查')
    expect(wrapper.findAll('.prompts-item')).toHaveLength(1)
    await openPanel(wrapper, '模板详情')
    expect(wrapper.get('.prompts-tabs').text()).toContain('模板格式版本 v2')
    expect(wrapper.get('.prompts-tabs').text()).toContain('导入')
    expect(wrapper.get('.prompts-tabs').text()).toContain('审查缓存')
    expect(wrapper.get('.prompts-tabs').text()).toContain('不代表修改次数')
    await findItemByName(wrapper, '人名审查').trigger('click')
    expect(wrapper.get('.prompts-tabs').text()).toContain('模板格式版本 v3')
    expect(wrapper.get('.prompts-tabs').text()).toContain('核对人名一致性')
    expect(wrapper.get('.prompts-tabs').text()).not.toContain('翻译角色对话')
    await findButton(wrapper, '解锁高级编辑')!.trigger('click')
    await findEditorTextarea(wrapper).setValue('默认协议草稿')
    await openPanel(wrapper, '差异对照')
    expect(wrapper.get('.prompt-diff').text()).toContain('默认协议草稿')
    await openPanel(wrapper, '模板详情')
    expect(findEditorInput(wrapper).props('value')).toBe('默认协议草稿')
    expect(wrapper.get('.prompts-head').text()).toContain('未保存')
    expect(api.put).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('扩大编辑区保留草稿，预览请求自动恢复辅助面板并显示当前草稿的结果', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures, categories: ['翻译', '审查', '其他'], has_project: false,
    })
    const wrapper = mount(PromptsPage, { attachTo: document.body, global: { plugins: [pinia] } })
    await flushPromises()
    const editor = findEditorTextarea(wrapper)
    await editor.setValue('离线样例 [[src]]')
    await wrapper.get('button[aria-label="扩大编辑区"]').trigger('click')
    expect(wrapper.get('.prompts-tabs').isVisible()).toBe(false)
    await wrapper.get('button[aria-label="还原编辑区"]').trigger('click')
    expect(wrapper.get('.prompts-tabs').isVisible()).toBe(true)
    await wrapper.get('button[aria-label="扩大编辑区"]').trigger('click')
    vi.mocked(api.post).mockResolvedValueOnce({
      messages: [{ role: 'user', content: '离线样例 ABC' }], warnings: [],
    })
    await findButton(wrapper, '预览请求')!.trigger('click')
    await flushPromises()
    expect(wrapper.get('.prompt-preview__msg').isVisible()).toBe(true)
    expect(wrapper.get('.prompt-preview__msg').text()).toContain('离线样例 ABC')
    expect(findEditorTextarea(wrapper).element).toBe(editor.element)
    expect(findEditorInput(wrapper).props('value')).toBe('离线样例 [[src]]')
    expect(api.put).not.toHaveBeenCalled()
  })

  it('按分类加载并选中首项，展示版本/影响范围/来源/标记/缓存说明，支持占位符与注释插入', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他', '空分类'],
      has_project: true,
    })
    const session = useSessionStore()
    session.currentProject = 'demo-proj'

    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    expect(wrapper.text()).toContain('对话翻译')
    await openPanel(wrapper, '模板详情')
    expect(wrapper.text()).toContain('v2')
    expect(wrapper.text()).toContain('影响对话批量翻译')
    expect(wrapper.text()).toContain('全局自定义')
    expect(wrapper.text()).toContain('项目覆盖')
    expect(wrapper.text()).toContain('只读规则')
    expect(wrapper.text()).toContain('<<<END>>>')
    expect(wrapper.text()).toContain('前缀缓存友好')
    expect(wrapper.text()).not.toContain('空分类')

    const taEl = findEditorTextarea(wrapper).element as HTMLTextAreaElement
    expect(taEl.value).toBe('全局对话提示词 [[src]]')

    taEl.setSelectionRange(2, 2)
    await openPanel(wrapper, '插入变量')
    await findButton(wrapper, '[[src]]')!.trigger('click')
    await flushPromises()
    expect(taEl.value).toContain('全局[[src]]对话提示词')

    taEl.setSelectionRange(0, 0)
    await findButton(wrapper, '[[?src]]')!.trigger('click')
    await flushPromises()
    expect(taEl.value.startsWith('[[?src]]')).toBe(true)

    taEl.setSelectionRange(0, 0)
    await findButton(wrapper, '# 注释')!.trigger('click')
    await flushPromises()
    expect(taEl.value.startsWith('# ')).toBe(true)

    // 撤销修改恢复当前作用域文本
    await findButton(wrapper, '撤销修改')!.trigger('click')
    await flushPromises()
    expect(taEl.value).toBe('全局对话提示词 [[src]]')
  })

  it('搜索、分类与类型筛选，以及只读规则与协议模板解锁校验', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 搜索过滤
    const searchInput = wrapper.find('.prompts-filters').findComponent(NInput)
    await searchInput.vm.$emit('update:value', '人名一致性')
    await flushPromises()
    expect(wrapper.findAll('.prompts-item').length).toBe(1)
    expect(wrapper.text()).toContain('人名审查')

    // 无匹配提示
    await searchInput.vm.$emit('update:value', '完全不存在')
    await flushPromises()
    expect(wrapper.text()).toContain('无匹配的提示词模板')
    await searchInput.vm.$emit('update:value', '')
    await flushPromises()

    // 类型筛选：只看只读规则
    const selects = wrapper.find('.prompts-filters').findAllComponents(NSelect)
    await selects[1].vm.$emit('update:value', 'protected')
    await flushPromises()
    expect(wrapper.findAll('.prompts-item').length).toBe(1)
    await findItemByName(wrapper, '只读规则').trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('readonly')).toBe(true)
    expect(findButton(wrapper, '保存（全局）')!.props('disabled')).toBe(true)
    expect(findButton(wrapper, '恢复默认')!.props('disabled')).toBe(true)
    expect(findButton(wrapper, '导入 JSON')!.props('disabled')).toBe(true)

    // 切回全部类型，选中协议模板
    await selects[1].vm.$emit('update:value', '__all__')
    await flushPromises()
    await findItemByName(wrapper, '人名审查').trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('readonly')).toBe(true)
    expect(findButton(wrapper, '保存（全局）')!.props('disabled')).toBe(true)

    // 解锁高级编辑
    await findButton(wrapper, '解锁高级编辑')!.trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('readonly')).toBe(false)
    expect(findButton(wrapper, '保存（全局）')!.props('disabled')).toBe(false)
  })

  it('无项目时禁用项目作用域，并支持切换条目与作用域继承', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: false,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    const scopeSelect = wrapper.findComponent('.prompts-scope') as unknown as ReturnType<typeof wrapper.findComponent<typeof NSelect>>
    const opts = scopeSelect.props('options') as { value: string; disabled?: boolean }[]
    expect(opts.find(o => o.value === 'project')?.disabled).toBe(true)

    await findItemByName(wrapper, '人名审查').trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('默认人名提示词')
    await openPanel(wrapper, '插入变量')
    expect(wrapper.text()).toContain('（无占位符）')

    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    await scopeSelect.vm.$emit('update:value', 'project')
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('项目人名提示词')

    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: false,
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(scopeSelect.props('value')).toBe('global')
    expect(findEditorInput(wrapper).props('value')).toBe('默认人名提示词')
  })

  it('保存发送 expected 与 project，保留保存警告并处理空文本/异常', async () => {
    vi.mocked(api.get).mockResolvedValue({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const session = useSessionStore()
    session.currentProject = 'proj-a'

    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    await findEditorInput(wrapper).vm.$emit('update:value', '   ')
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(api.put).not.toHaveBeenCalled()

    await findEditorInput(wrapper).vm.$emit('update:value', '自定义文本缺失标记')
    vi.mocked(api.put).mockResolvedValueOnce({
      ok: true,
      warnings: [{ kind: 'anchor', message: '缺少 <<<END>>>' }],
    })
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith(
      '/api/prompts/trans%2Fdialogue',
      {
        scope: 'global',
        text: '自定义文本缺失标记',
        template_locale: 'zh-Hans',
        expected: '全局对话提示词 [[src]]',
      },
    )
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已保存（1 条警告）')
    // 警告在 reload 后仍然保留展示
    expect(wrapper.text()).toContain('缺少 <<<END>>>')

    vi.mocked(api.put).mockResolvedValueOnce({ ok: true, warnings: [] })
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已保存')

    vi.mocked(api.put).mockRejectedValueOnce(new Error('save error'))
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    const scopeSelect = wrapper.findComponent('.prompts-scope') as unknown as ReturnType<typeof wrapper.findComponent<typeof NSelect>>
    await scopeSelect.vm.$emit('update:value', 'project')
    await flushPromises()
    vi.mocked(api.put).mockResolvedValueOnce({ ok: true, warnings: [] })
    await findButton(wrapper, '保存（本项目）')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenLastCalledWith(
      '/api/prompts/trans%2Fdialogue',
      {
        scope: 'project',
        text: '全局对话提示词 [[src]]',
        template_locale: 'zh-Hans',
        expected: null,
        project: 'proj-a',
      },
    )
  })

  it('差异对照、离线请求预览与迟到响应丢弃', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 差异对照 tab
    await wrapper.findComponent(NTabs).vm.$emit('update:value', 'diff')
    await flushPromises()
    expect(wrapper.text()).toContain('默认对话提示词')

    // 请求预览：并发发两次，旧响应晚返回应被丢弃
    const req1 = deferred<Record<string, unknown>>()
    const req2 = deferred<Record<string, unknown>>()
    vi.mocked(api.post).mockReturnValueOnce(req1.promise).mockReturnValueOnce(req2.promise)

    await findButton(wrapper, '预览请求')!.trigger('click')
    await findButton(wrapper, '预览请求')!.trigger('click')

    req2.resolve({
      messages: [{ role: 'system', content: '最新系统消息' }],
      tools: [{ name: 'submit_batch' }],
      input_tokens: 120,
      prefix_tokens: 80,
      tokenizer: 'approx-v1',
      warnings: [{ kind: 'cache', message: '前缀提示' }],
      note: '完全离线估算',
    })
    await flushPromises()
    req1.resolve({
      messages: [{ role: 'system', content: '过期系统消息' }],
      tools: [],
      input_tokens: 999,
      prefix_tokens: 0,
      tokenizer: 'old',
      warnings: [],
      note: '',
    })
    await flushPromises()

    expect(wrapper.text()).toContain('最新系统消息')
    expect(wrapper.text()).not.toContain('过期系统消息')
    expect(wrapper.text()).toContain('120 tok')
    expect(wrapper.text()).toContain('80 tok')
    expect(wrapper.text()).toContain('approx-v1')
    expect(wrapper.text()).toContain('submit_batch')
    expect(wrapper.text()).toContain('完全离线估算')
  })

  it('历史恢复只加载到草稿不自动保存，且丢弃过期历史响应', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    const h1 = deferred<{ history: { text: string; saved_at: string; version: number }[] }>()
    const h2 = deferred<{ history: { text: string; saved_at: string; version: number }[] }>()
    vi.mocked(api.get).mockReturnValueOnce(h1.promise).mockReturnValueOnce(h2.promise)

    await wrapper.findComponent(NTabs).vm.$emit('update:value', 'history')
    await flushPromises()
    // 切换到另一条提示词，触发第二次历史请求 h2；先返回的 h2 生效，晚返回的 h1 被丢弃
    await findItemByName(wrapper, '人名审查').trigger('click')
    await flushPromises()

    h2.resolve({
      history: [{ text: '历史版本正文 [[src]]', saved_at: '2026-01-02 10:00', version: 2 }],
    })
    await flushPromises()
    h1.resolve({
      history: [{ text: '过期历史正文', saved_at: '2026-01-01 09:00', version: 1 }],
    })
    await flushPromises()

    expect(wrapper.text()).toContain('历史版本正文')
    expect(wrapper.get('.prompt-history__meta').text()).toContain('2026-01-02 10:00')
    expect(wrapper.get('.prompt-history__meta').text()).not.toContain('v2')
    expect(wrapper.text()).not.toContain('过期历史正文')

    await findButton(wrapper, '恢复到草稿')!.trigger('click')
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('历史版本正文 [[src]]')
    expect(api.put).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('未保存')
  })

  it('单模板 JSON 导出与导入校验（仅加载到草稿）', async () => {
    const createUrl = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock')
    const revokeUrl = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    await findButton(wrapper, '导出 JSON')!.trigger('click')
    expect(createUrl).toHaveBeenCalled()
    expect(clickSpy).toHaveBeenCalled()
    expect(revokeUrl).toHaveBeenCalled()
    const exported = createUrl.mock.calls[0][0] as Blob
    const serialized = await new Promise<string>(resolve => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.readAsText(exported)
    })
    expect(JSON.parse(serialized)).toMatchObject({
      template_locale: 'zh-Hans', version: 2, id: 'trans/dialogue', text: promptFixtures[0].global_override,
    })

    await findButton(wrapper, '导入 JSON')!.trigger('click')
    await flushPromises()
    const ta = wrapper.findAllComponents(NInput).find(i => i.props('placeholder')?.includes('JSON'))!
    await ta.vm.$emit('update:value', JSON.stringify({ id: 'wrong', version: 2, text: 'x' }))
    await findButton(wrapper, '加载到草稿')!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('模板 ID 不匹配')

    await ta.vm.$emit('update:value', JSON.stringify({ id: 'trans/dialogue', version: 99, text: 'x' }))
    await findButton(wrapper, '加载到草稿')!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('模板版本不匹配')

    await ta.vm.$emit('update:value', serialized.replace('zh-Hans', 'en'))
    await findButton(wrapper, '加载到草稿')!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('模板语言不匹配')
    expect(findEditorInput(wrapper).props('value')).toBe(promptFixtures[0].global_override)

    // 文件导入成功与读取失败
    const inputs = document.body.querySelectorAll('input[type="file"]')
    const fileInput = inputs[inputs.length - 1] as HTMLInputElement
    const goodFile = new File([JSON.stringify({ id: 'trans/dialogue', version: 2, text: '文件导入 [[src]]' })], 'p.json', { type: 'application/json' })
    Object.defineProperty(goodFile, 'text', { value: vi.fn().mockResolvedValue(JSON.stringify({ id: 'trans/dialogue', version: 2, text: '文件导入 [[src]]' })) })
    Object.defineProperty(fileInput, 'files', { value: [goodFile], configurable: true })
    fileInput.dispatchEvent(new Event('change'))
    await flushPromises()
    expect(ta.props('value')).toContain('文件导入')

    const badFile = new File(['x'], 'bad.json', { type: 'application/json' })
    Object.defineProperty(badFile, 'text', { value: vi.fn().mockRejectedValue(new Error('read fail')) })
    Object.defineProperty(fileInput, 'files', { value: [badFile], configurable: true })
    fileInput.dispatchEvent(new Event('change'))
    await flushPromises()
    expect(document.body.textContent).toContain('读取文件失败')

    // 异步读文件时手工粘贴的内容优先。
    const pendingFile = deferred<string>()
    const delayed = new File(['x'], 'pending.json')
    Object.defineProperty(delayed, 'text', { value: () => pendingFile.promise })
    Object.defineProperty(fileInput, 'files', { value: [delayed], configurable: true })
    fileInput.dispatchEvent(new Event('change'))
    await ta.vm.$emit('update:value', '粘贴的新内容')
    pendingFile.resolve('延迟到达的文件')
    await flushPromises()
    expect(ta.props('value')).toBe('粘贴的新内容')

    // 取消关闭
    await findButton(wrapper, '取消')!.trigger('click')
    await flushPromises()

    // 验证主页面接收导入仅加载草稿，不自动保存
    const importText = async (text: string) => {
      await findButton(wrapper, '导入 JSON')!.trigger('click')
      await flushPromises()
      const input = wrapper.findAllComponents(NInput).find(i => i.props('placeholder')?.includes('JSON'))!
      await input.vm.$emit('update:value', text)
      await findButton(wrapper, '加载到草稿')!.trigger('click')
      await flushPromises()
    }
    await importText(JSON.stringify({ id: 'trans/dialogue', version: 2, text: '导入到工作台 [[src]]' }))
    expect(findEditorInput(wrapper).props('value')).toBe('导入到工作台 [[src]]')
    expect(api.put).not.toHaveBeenCalled()

    await importText(serialized)
    expect(document.querySelector('.n-dialog__action .n-button--warning-type')?.textContent).toContain('放弃')
    expect(document.body.textContent).toContain('存在未保存修改')
    const cancel = Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === '继续编辑')!
    cancel.click()
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('导入到工作台 [[src]]')
    createUrl.mockRestore()
    revokeUrl.mockRestore()
    clickSpy.mockRestore()
  })

  it('未保存修改保护与项目切换处理', async () => {
    vi.mocked(api.get).mockResolvedValue({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const session = useSessionStore()
    session.currentProject = 'proj-1'

    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 制造未保存修改
    await findEditorInput(wrapper).vm.$emit('update:value', '修改后的未保存草稿')
    await flushPromises()
    expect(wrapper.text()).toContain('未保存')

    // 切换条目弹出确认，选择继续编辑
    await findItemByName(wrapper, '人名审查').trigger('click')
    await flushPromises()
    expect(document.querySelector('.n-dialog__action .n-button--warning-type')?.textContent).toContain('放弃')
    expect(document.body.textContent).toContain('存在未保存修改')
    const stayBtn = Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === '继续编辑')!
    stayBtn.click()
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('修改后的未保存草稿')

    // 项目切换时有未保存修改：展示过期提示条而非静默覆盖
    session.currentProject = 'proj-2'
    await flushPromises()
    expect(wrapper.text()).toContain('proj-2')
    expect(wrapper.text()).toContain('重新加载当前项目')
    expect(findButton(wrapper, '保存（全局）')!.props('disabled')).toBe(true)
    expect(findButton(wrapper, '恢复默认')!.props('disabled')).toBe(true)

    // 点击重新加载并确认放弃修改
    await findButton(wrapper, '重新加载当前项目')!.trigger('click')
    await flushPromises()
    const discardBtn = Array.from(document.body.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === '放弃修改并继续')!
    discardBtn.click()
    await flushPromises()
    expect(findEditorInput(wrapper).props('value')).toBe('全局对话提示词 [[src]]')

    // 无未保存修改时切换项目自动重新加载
    const getCallsBefore = vi.mocked(api.get).mock.calls.length
    session.currentProject = 'proj-3'
    await flushPromises()
    expect(vi.mocked(api.get).mock.calls.length).toBeGreaterThan(getCallsBefore)
  })

  it('单条与全部恢复默认经 PersistentConfirm 确认并处理成功/失败', async () => {
    vi.mocked(api.get).mockResolvedValue({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    const confirms = wrapper.findAllComponents(PersistentConfirm)
    expect(confirms.length).toBe(2)

    vi.mocked(api.post).mockResolvedValueOnce({})
    await confirms[1].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue/reset', { template_locale: 'zh-Hans' })
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '对话翻译 已恢复默认')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('reset one fail'))
    await confirms[1].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    vi.mocked(api.post).mockResolvedValueOnce({})
    await confirms[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/prompts/reset', { template_locale: 'zh-Hans' })
    expect(toastOk).toHaveBeenCalledWith(messageSpy, expect.stringContaining('保留共享语言规则'))

    vi.mocked(api.post).mockRejectedValueOnce(new Error('reset all fail'))
    await confirms[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('空列表与初始加载失败展示占位空态', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: [],
      categories: [],
      has_project: true,
    })
    const emptyWrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    expect(emptyWrapper.text()).toContain('暂无可用提示词')
    emptyWrapper.unmount()

    vi.mocked(api.get).mockRejectedValueOnce(new Error('prompts load error'))
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.text()).toContain('加载中...')
  })

  it('差异基准切换、预览失败与历史失败/空态/长摘要', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 切换到 diff tab 并切换基准到 global（与草稿一致）
    await wrapper.findComponent(NTabs).vm.$emit('update:value', 'diff')
    await flushPromises()
    const diffSelect = wrapper.find('.prompt-diff').findComponent(NSelect)
    await diffSelect.vm.$emit('update:value', 'global')
    await flushPromises()
    expect(wrapper.text()).toContain('与基准一致')

    // 切换到有 project_override 的模板，对比 project 基准
    await findItemByName(wrapper, '人名审查').trigger('click')
    await flushPromises()
    const diffSelect2 = wrapper.find('.prompt-diff').findComponent(NSelect)
    await diffSelect2.vm.$emit('update:value', 'project')
    await flushPromises()
    expect(wrapper.text()).toContain('项目人名提示词')

    // 预览失败展示错误提示
    vi.mocked(api.post).mockRejectedValueOnce(new Error('preview offline err'))
    await findButton(wrapper, '预览请求')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('preview offline err')

    // 历史失败与空态
    vi.mocked(api.get).mockRejectedValueOnce(new Error('history err'))
    await wrapper.findComponent(NTabs).vm.$emit('update:value', 'history')
    await flushPromises()
    expect(wrapper.text()).toContain('history err')

    vi.mocked(api.get).mockResolvedValueOnce({
      history: [{ text: '长'.repeat(120), saved_at: '2026-01-03 12:00', version: 3 }],
    })
    await findButton(wrapper, '刷新历史（全局）')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('…')
  })
})
