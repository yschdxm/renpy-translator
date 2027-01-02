import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NButton, NInput, NSelect, NSwitch } from 'naive-ui'
import McpPage from '../src/pages/McpPage.vue'
import { api, toastError, toastOk } from '../src/api/client'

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
    setup(props, { slots }) {
      return () => h('header', [props.title, slots.actions?.()])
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

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

describe('McpPage MCP 接入页', () => {
  const writeText = vi.fn(async () => {})

  beforeEach(() => {
    vi.clearAllMocks()
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })
  })

  it('读取失败必须先重试，重试恢复服务端值且不发写请求', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({
      enabled: true, tool_mode: 'full', endpoint: 'local', has_token: false,
    })
    const wrapper = mount(McpPage)
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe('加载失败')
    expect(wrapper.findComponent(NSwitch).exists()).toBe(false)
    await wrapper.get('button[aria-label="重试"]').trigger('click')
    await flushPromises()
    expect(wrapper.getComponent(NSwitch).props('value')).toBe(true)
    expect(wrapper.getComponent(NSelect).props('value')).toBe('full')
    expect(api.put).not.toHaveBeenCalled()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('开关写入未返回时禁止同时切模式或生成令牌', async () => {
    const state = { enabled: false, tool_mode: 'curated', has_token: false, endpoint: '' }
    vi.mocked(api.get).mockResolvedValueOnce(state)
    const wrapper = mount(McpPage)
    await flushPromises()
    let done!: () => void
    vi.mocked(api.put).mockReturnValueOnce(new Promise(resolve => { done = () => resolve(state) }))
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    wrapper.getComponent(NSelect).vm.$emit('update:value', 'full')
    await flushPromises()
    expect(api.put).toHaveBeenCalledTimes(1)
    expect(findButton(wrapper, '生成')!.props('disabled')).toBe(true)
    done()
    await flushPromises()
    expect(wrapper.getComponent(NSelect).props('disabled')).toBe(false)
  })

  it('加载初始状态并支持启用/关闭开关，失败时回滚刷新', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      enabled: false, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    const wrapper = mount(McpPage)
    await flushPromises()
    expect(wrapper.text()).toContain('http://127.0.0.1:7861/mcp/')
    expect(wrapper.text()).toContain('未设置')
    expect(wrapper.text()).not.toContain('Authorization: Bearer')

    vi.mocked(api.put).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/settings/mcp', { enabled: true })
    expect(toastOk).toHaveBeenCalledWith(messageSpy, 'MCP 已启用')

    vi.mocked(api.put).mockResolvedValueOnce({
      enabled: false, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSwitch).vm.$emit('update:value', false)
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, 'MCP 已关闭')

    // 失败时调用 refresh 回滚
    vi.mocked(api.put).mockRejectedValueOnce(new Error('启用失败'))
    vi.mocked(api.get).mockResolvedValueOnce({
      enabled: false, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('切换工具范围 full/curated，失败时回滚刷新', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    const wrapper = mount(McpPage)
    await flushPromises()

    vi.mocked(api.put).mockResolvedValueOnce({
      enabled: true, tool_mode: 'full', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'full')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/api/settings/mcp', { tool_mode: 'full' })
    expect(toastOk).toHaveBeenCalledWith(messageSpy, expect.stringContaining('全量工具'))

    vi.mocked(api.put).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'curated')
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, expect.stringContaining('精选工具'))

    vi.mocked(api.put).mockRejectedValueOnce(new Error('模式切换失败'))
    vi.mocked(api.get).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await wrapper.findComponent(NSelect).vm.$emit('update:value', 'full')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
    expect(api.get).toHaveBeenCalledTimes(2)
  })

  it('Token 生成仅展示一次、重新生成、复制与失败降级、清除后隐藏明文', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    const wrapper = mount(McpPage)
    await flushPromises()

    vi.mocked(api.post).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: true, endpoint: 'http://127.0.0.1:7861/mcp/',
      token: 'tok-synthetic-once-123',
    })
    await findButton(wrapper, '生成')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('已设置')
    expect(wrapper.text()).toContain('Authorization: Bearer')
    expect(findButton(wrapper, '重新生成')).toBeTruthy()
    const tokenInput = wrapper.findComponent(NInput)
    expect(tokenInput.props('value')).toBe('tok-synthetic-once-123')
    expect(toastOk).toHaveBeenCalledWith(messageSpy, expect.stringContaining('仅显示这一次'))

    // 复制端点成功，复制 token 剪贴板不可用时 warning
    const copyBtns = wrapper.findAllComponents(NButton).filter(b => b.text().trim() === '复制')
    expect(copyBtns.length).toBe(2)
    await copyBtns[0].trigger('click')
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith('http://127.0.0.1:7861/mcp/')

    writeText.mockRejectedValueOnce(new Error('denied'))
    await copyBtns[1].trigger('click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('剪贴板不可用，请手动复制')

    // 生成失败提示错误
    vi.mocked(api.post).mockRejectedValueOnce(new Error('gen failed'))
    await findButton(wrapper, '重新生成')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 清除 token 失败提示错误
    vi.mocked(api.del).mockRejectedValueOnce(new Error('del failed'))
    await findButton(wrapper, '清除')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 清除 token 成功清空明文并隐藏 Authorization 示例
    vi.mocked(api.del).mockResolvedValueOnce({
      enabled: true, tool_mode: 'curated', has_token: false, endpoint: 'http://127.0.0.1:7861/mcp/',
    })
    await findButton(wrapper, '清除')!.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(NInput).exists()).toBe(false)
    expect(wrapper.text()).toContain('未设置')
    expect(wrapper.text()).not.toContain('Authorization: Bearer')
  })
})
