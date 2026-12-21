import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h } from 'vue'
import { NButton, NInput, NSelect } from 'naive-ui'
import PromptsPage from '../src/pages/PromptsPage.vue'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'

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
  },
  {
    id: 'misc/plain',
    category: '其他',
    name: '默认项',
    description: '内置默认',
    default_text: '内置文本',
    global_override: null,
    project_override: null,
    effective_text: '内置文本',
    source: 'default' as const,
    placeholders: [],
    contract_anchors: [],
    cache_note: '',
  },
]

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

describe('PromptsPage 提示词设置页', () => {
  let pinia: ReturnType<typeof createPinia>

  beforeEach(() => {
    vi.clearAllMocks()
    pinia = createPinia()
    setActivePinia(pinia)
  })

  it('按分类加载并选中首项，展示来源标签/固定标记/缓存说明，支持占位符与注释插入', async () => {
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
    expect(wrapper.text()).toContain('全局自定义')
    expect(wrapper.text()).toContain('项目覆盖')
    expect(wrapper.text()).toContain('<<<END>>>')
    expect(wrapper.text()).toContain('前缀缓存友好')
    expect(wrapper.text()).not.toContain('空分类')

    const textarea = wrapper.find('textarea')
    expect((textarea.element as HTMLTextAreaElement).value).toBe('全局对话提示词 [[src]]')

    // 将光标放到位置 2，插入占位符 / 可选段落 / 注释
    const taEl = textarea.element as HTMLTextAreaElement
    taEl.setSelectionRange(2, 2)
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

  it('无项目时禁用项目作用域，并支持切换条目与作用域继承', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: false,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    const scopeSelect = wrapper.findComponent(NSelect)
    const opts = scopeSelect.props('options') as { value: string; disabled?: boolean }[]
    expect(opts.find(o => o.value === 'project')?.disabled).toBe(true)

    // 切换到人名审查（global_override 为 null，应显示 default_text）
    const item = wrapper.findAll('div').find(d => d.text().includes('人名审查') && d.attributes('style')?.includes('cursor: pointer'))!
    await item.trigger('click')
    await flushPromises()
    const ta = wrapper.findComponent(NInput)
    expect(ta.props('value')).toBe('默认人名提示词')
    expect(wrapper.text()).toContain('（无占位符）')

    // 若重新加载且 has_project=true，可切到 project 层看到 project_override
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    await scopeSelect.vm.$emit('update:value', 'project')
    await flushPromises()
    expect(wrapper.findComponent(NInput).props('value')).toBe('项目人名提示词')

    // 再切回 has_project=false 时自动退回 global
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: false,
    })
    await wrapper.find('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(scopeSelect.props('value')).toBe('global')
    expect(wrapper.findComponent(NInput).props('value')).toBe('默认人名提示词')
  })

  it('保存：空文本被阻断、带警告保存展示警告、接口异常提示错误', async () => {
    vi.mocked(api.get).mockResolvedValue({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()

    // 清空文本阻止保存
    await wrapper.findComponent(NInput).vm.$emit('update:value', '   ')
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(api.put).not.toHaveBeenCalled()

    // 填入文本并带警告保存
    await wrapper.findComponent(NInput).vm.$emit('update:value', '自定义文本缺失标记')
    vi.mocked(api.put).mockResolvedValueOnce({
      ok: true,
      warnings: [{ kind: 'anchor', message: '缺少 <<<END>>>' }],
    })
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith(
      '/api/prompts/trans%2Fdialogue',
      { scope: 'global', text: '自定义文本缺失标记' },
    )
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已保存（1 条警告）')
    // 注意：save 后调用 load() -> refreshEdit() 会清 warnings；无警告保存同理验证
    vi.mocked(api.put).mockResolvedValueOnce({ ok: true, warnings: [] })
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已保存')

    // 保存失败提示错误
    vi.mocked(api.put).mockRejectedValueOnce(new Error('save error'))
    await findButton(wrapper, '保存（全局）')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 切换到项目作用域保存
    const scopeSelect = wrapper.findComponent(NSelect)
    await scopeSelect.vm.$emit('update:value', 'project')
    await flushPromises()
    vi.mocked(api.put).mockResolvedValueOnce({ ok: true, warnings: [] })
    await findButton(wrapper, '保存（本项目）')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenLastCalledWith(
      '/api/prompts/trans%2Fdialogue',
      { scope: 'project', text: '全局对话提示词 [[src]]' },
    )
  })

  it('空列表与无项目名称显示、光标选区替换插入', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: [],
      categories: [],
      has_project: true,
    })
    const emptyWrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    expect(emptyWrapper.text()).toContain('加载中...')
    emptyWrapper.unmount()

    vi.mocked(api.get).mockResolvedValueOnce({
      prompts: promptFixtures,
      categories: ['翻译', '审查', '其他'],
      has_project: true,
    })
    const session = useSessionStore()
    session.currentProject = ''
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    const scopeOpts = wrapper.findComponent(NSelect).props('options') as { label: string; value: string }[]
    expect(scopeOpts.find(o => o.value === 'project')?.label).toBe('本项目')

    // 选中一段文字后插入占位符应替换选区
    const taEl = wrapper.find('textarea').element as HTMLTextAreaElement
    taEl.setSelectionRange(0, 2)
    await findButton(wrapper, '[[src]]')!.trigger('click')
    await flushPromises()
    expect(taEl.value).toBe('[[src]]对话提示词 [[src]]')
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
    // confirms[0] = 全部恢复默认, confirms[1] = 单条恢复默认
    vi.mocked(api.post).mockResolvedValueOnce({})
    await confirms[1].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/prompts/trans%2Fdialogue/reset', {})
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '对话翻译 已恢复默认')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('reset one fail'))
    await confirms[1].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    vi.mocked(api.post).mockResolvedValueOnce({})
    await confirms[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/prompts/reset', {})
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '全部提示词已恢复默认')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('reset all fail'))
    await confirms[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('初始加载失败时提示错误并展示占位空态', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('prompts load error'))
    const wrapper = mount(PromptsPage, { global: { plugins: [pinia] } })
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(wrapper.text()).toContain('加载中...')
  })
})
