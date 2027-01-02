import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, h } from 'vue'
import { NButton, NCollapse, NCollapseItem, NInput, NInputNumber, NModal, NSelect, NSwitch } from 'naive-ui'
import SettingsPage from '../src/pages/SettingsPage.vue'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'
import { api, toastError, toastOk } from '../src/api/client'
import { openUrl } from '../src/api/native'
import type { ProviderPreset } from '../src/composables/providerPresets'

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

vi.mock('../src/api/native', () => ({
  openUrl: vi.fn(),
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

const presetFixtures: ProviderPreset[] = [
  {
    id: 'deepseek',
    name: 'DeepSeek',
    api_base: 'https://api.deepseek.com',
    api_key_url: 'https://platform.deepseek.com/keys',
    models_url: 'https://api.deepseek.com/models',
    models: [
      { id: 'deepseek-flash', max_context: 131072, thinking_modes: ['default', 'disabled'] },
      { id: 'deepseek-reasoner', max_context: 65536, thinking_modes: ['default', 'enabled'] },
    ],
    thinking_style: 'deepseek',
    thinking_modes: ['default', 'enabled', 'disabled'],
    temperature_managed: true,
  },
  {
    id: 'openai',
    name: 'OpenAI',
    api_base: 'https://api.openai.com/v1',
    api_key_url: '',
    models_url: 'https://api.openai.com/v1/models',
    models: [],
    thinking_style: 'none',
    thinking_modes: ['default'],
    temperature_managed: false,
  },
  {
    id: 'dashscope',
    name: '阿里云百炼',
    api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    api_key_url: '',
    models_url: '',
    models: [
      {
        id: 'qwen3.8-flash',
        max_context: 131072,
        thinking_modes: ['default', 'enabled', 'disabled'],
        explicit_cache: {
          min_tokens: 1024,
          ttl_seconds: 300,
          pricing: '按标准输入单价 125% 计费',
        },
      },
      {
        id: 'qwen-plus',
        max_context: 131072,
        thinking_modes: ['default'],
      },
    ],
    thinking_style: 'dashscope',
    thinking_modes: ['default'],
    temperature_managed: false,
  },
]

const configFixtures = [
  {
    name: '主配置',
    provider: 'deepseek',
    api_base: 'https://api.deepseek.com',
    api_key: 'sk-****',
    model: 'deepseek-flash',
    temperature: 0.2,
    max_tokens: 8192,
    max_context: 131072,
    thinking: 'enabled', // 对 deepseek-flash 不适用，编辑时应归一化为 default
    is_active: true,
    capacity_valid: true,
  },
  {
    name: '待补容量',
    provider: 'custom',
    api_base: 'http://127.0.0.1:8000/v1',
    api_key: 'sk-****',
    model: 'local-model',
    temperature: null,
    max_tokens: null,
    max_context: null,
    thinking: 'default',
    is_active: false,
    capacity_valid: false,
  },
]

function makeRouter(path = '/settings') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/settings', component: SettingsPage },
      { path: '/other', component: defineComponent({ template: '<div />' }) },
    ],
  })
  return router
}

function findButton(wrapper: ReturnType<typeof mount>, text: string) {
  return wrapper.findAllComponents(NButton).find(b => b.text().trim() === text)
}

function setupGetMocks(configs = configFixtures) {
  vi.mocked(api.get).mockImplementation(async (url: string) => {
    if (url === '/api/configs') return configs
    if (url === '/api/config-presets') return presetFixtures
    if (url.endsWith('/key')) return { api_key: 'sk-synthetic-real-key' }
    return {}
  })
}

describe('SettingsPage 模型配置页', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockReset()
    vi.mocked(api.post).mockReset()
    vi.mocked(api.put).mockReset()
    vi.mocked(api.del).mockReset()
    setupGetMocks()
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('切换服务商后不展示上一个服务商的模型结果', async () => {
    const router = makeRouter()
    await router.push('/settings')
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()
    await findButton(wrapper, '新建配置')!.trigger('click')
    await flushPromises()
    const provider = wrapper.getComponent(NModal).getComponent(NSelect)
    let done!: () => void
    vi.mocked(api.post).mockReturnValueOnce(new Promise(resolve => {
      done = () => resolve({ models: ['stale-model'] })
    }))
    await findButton(wrapper, '获取模型列表')!.trigger('click')
    provider.vm.$emit('update:value', 'custom')
    done()
    await flushPromises()
    expect(toastOk).not.toHaveBeenCalled()
    expect(findButton(wrapper, '获取模型列表')!.props('loading')).toBe(false)
    wrapper.unmount()
  })

  it('无配置时显示空态，有配置时显示激活与需补全容量徽标及格式化窗口', async () => {
    setupGetMocks([])
    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()
    expect(wrapper.text()).toContain('暂无模型配置')
    wrapper.unmount()

    setupGetMocks(configFixtures)
    const wrapper2 = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()
    expect(wrapper2.text()).toContain('主配置')
    expect(wrapper2.text()).toContain('已激活')
    expect(wrapper2.text()).toContain('待补容量')
    expect(wrapper2.text()).toContain('需补全容量')
    expect(wrapper2.text()).toContain('128K')
    expect(wrapper2.text()).toContain('8K')
  })

  it('路由 ?new=1 自动打开新建弹窗并清理 query；embedded 模式忽略 query', async () => {
    const router = makeRouter()
    await router.push('/settings?new=1')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()
    expect(wrapper.findComponent(NModal).props('show')).toBe(true)
    expect(router.currentRoute.value.query).toEqual({})
    wrapper.unmount()

    await router.push('/settings?new=1')
    const embeddedWrapper = mount(SettingsPage, {
      props: { embedded: true },
      global: { plugins: [router] },
    })
    await flushPromises()
    expect(embeddedWrapper.findComponent(NModal).props('show')).toBe(false)
    embeddedWrapper.unmount()
  })

  it('新建配置：容量单位换算无损回退、校验拦截、获取模型列表、测试连接与保存', async () => {
    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()

    await findButton(wrapper, '新建配置')!.trigger('click')
    await flushPromises()
    const modal = wrapper.findComponent(NModal)
    expect(modal.props('show')).toBe(true)
    expect(modal.props('title')).toBe('新建配置')

    // 切到 custom 显示 API Base
    const selects = modal.findAllComponents(NSelect)
    const providerSelect = selects[0]
    await providerSelect.vm.$emit('update:value', 'custom')
    await flushPromises()
    expect(document.body.textContent).toContain('API Base')
    expect(document.body.textContent).toContain('已切换服务商或模型')

    // 切到 openai（无默认模型）
    await providerSelect.vm.$emit('update:value', 'openai')
    await flushPromises()
    expect(document.body.textContent).toContain('当前服务商没有内置默认模型')

    // 缺模型提交被拦截
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请获取模型列表或手动输入模型 ID')
    expect(api.post).not.toHaveBeenCalled()

    // 获取模型列表：空结果 -> 非空 -> 错误
    vi.mocked(api.post).mockResolvedValueOnce({ models: [] })
    await findButton(wrapper, '获取模型列表')!.trigger('click')
    await flushPromises()
    expect(messageSpy.info).toHaveBeenCalledWith('接口返回的模型列表为空，请手动输入模型 ID')

    vi.mocked(api.post).mockResolvedValueOnce({ models: ['gpt-test-1', 'gpt-test-2'] })
    await findButton(wrapper, '获取模型列表')!.trigger('click')
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已获取 2 个模型')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('401'))
    await findButton(wrapper, '获取模型列表')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 切回 deepseek（有 api_key_url，支持 openUrl）
    await providerSelect.vm.$emit('update:value', 'deepseek')
    await flushPromises()
    await findButton(wrapper, '获取 API Key')!.trigger('click')
    expect(openUrl).toHaveBeenCalledWith('https://platform.deepseek.com/keys')

    // 未填容量时保存被拦截
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith('请填写「上下文窗口」')

    // 先切到 Tokens，再填 1001（1001 / 1024 超过 7 位小数，切回 K 应提示回退为 Tokens）
    const numInputs = modal.findAllComponents(NInputNumber)
    const unitSelects = modal.findAllComponents(NSelect).filter(s =>
      Array.isArray(s.props('options')) && s.props('options').some((o: { value: string }) => o.value === 'tokens'))
    await unitSelects[0].vm.$emit('update:value', 'tokens')
    await numInputs[0].vm.$emit('update:value', 1001)
    await unitSelects[0].vm.$emit('update:value', 'K')
    await flushPromises()
    expect(messageSpy.info).toHaveBeenCalledWith('当前数值无法在该单位下精确整除，已保留为 Tokens 显示')

    // 填写最大输出 800 (>= 1000 - 256)，校验容量关系失败
    await unitSelects[1].vm.$emit('update:value', 'tokens')
    await numInputs[1].vm.$emit('update:value', 800)
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(messageSpy.warning).toHaveBeenCalledWith(expect.stringContaining('至少需保留 256 Tokens'))

    // 修正容量（当前处于 Tokens 单位，直接填入精确整数 Token 后切到 K 显示）并测试连接（成功与失败）
    await numInputs[0].vm.$emit('update:value', 131072)
    await unitSelects[0].vm.$emit('update:value', 'K')
    await numInputs[1].vm.$emit('update:value', 8192)
    await unitSelects[1].vm.$emit('update:value', 'K')

    vi.mocked(api.post).mockResolvedValueOnce({ model: 'deepseek-flash', response: 'ok' })
    await findButton(wrapper, '测试连接')!.trigger('click')
    await flushPromises()
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '连接成功（deepseek-flash）')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('timeout'))
    await findButton(wrapper, '测试连接')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    // 保存成功：关闭弹窗并 emit saved
    vi.mocked(api.post).mockResolvedValueOnce({})
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/configs', expect.objectContaining({
      name: 'DeepSeek',
      provider: 'deepseek',
      max_context: 131072,
      max_tokens: 8192,
    }))
    expect(wrapper.emitted('saved')).toBeTruthy()
    expect(modal.props('show')).toBe(false)
  })

  it('编辑配置回显真实 key、思考模式不兼容时自动归一化、保存更新及失败处理', async () => {
    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()

    // 点击「主配置」的编辑
    const editBtns = wrapper.findAllComponents(NButton).filter(b => b.text().trim() === '编辑')
    await editBtns[0].trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenCalledWith('/api/configs/%E4%B8%BB%E9%85%8D%E7%BD%AE/key')

    const modal = wrapper.findComponent(NModal)
    expect(modal.props('title')).toBe('编辑配置')
    // 展开高级设置以核对归一化警告和温度/思考模式说明
    await modal.findComponent(NCollapse).vm.$emit('update:expandedNames', ['advanced'])
    await flushPromises()
    const collapseHeader = document.body.querySelector('.n-collapse-item__header-main') as HTMLElement | null
    if (collapseHeader) {
      collapseHeader.click()
      await flushPromises()
    }
    expect(document.body.textContent).toContain('原配置的思考模式不适用于当前模型，已改为跟随默认')
    const keyInput = modal.findAllComponents(NInput).find(i => i.props('type') === 'password')!
    expect(keyInput.props('value')).toBe('sk-synthetic-real-key')

    // 编辑时切换服务商不应覆盖配置名称
    const providerSelect = modal.findAllComponents(NSelect)[0]
    await providerSelect.vm.$emit('update:value', 'openai')
    await flushPromises()
    const nameInput = modal.findAllComponents(NInput)[0]
    expect(nameInput.props('value')).toBe('主配置')
    expect(nameInput.props('disabled')).toBe(true)

    // 切回 deepseek 并手动选模型触发 modelChange
    await providerSelect.vm.$emit('update:value', 'deepseek')
    await flushPromises()
    await modal.findAllComponents(NSelect)[1].vm.$emit('update:value', 'deepseek-reasoner')
    await flushPromises()

    // 保存编辑
    vi.mocked(api.put).mockResolvedValueOnce({})
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith(
      '/api/configs/%E4%B8%BB%E9%85%8D%E7%BD%AE',
      expect.objectContaining({ name: '主配置', model: 'deepseek-reasoner' }),
    )
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '配置已保存')

    // 编辑获取 key 失败时仍打开弹窗并 toastError
    vi.mocked(api.get).mockImplementationOnce(async () => { throw new Error('key err') })
    await editBtns[1].trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('激活与删除配置：成功与失败处理', async () => {
    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()

    vi.mocked(api.post).mockResolvedValueOnce({})
    await findButton(wrapper, '激活')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/configs/%E5%BE%85%E8%A1%A5%E5%AE%B9%E9%87%8F/activate')
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '已激活: 待补容量')

    vi.mocked(api.post).mockRejectedValueOnce(new Error('activate fail'))
    await findButton(wrapper, '激活')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalled()

    const confirms = wrapper.findAllComponents(PersistentConfirm)
    vi.mocked(api.del).mockResolvedValueOnce({})
    await confirms[1].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(api.del).toHaveBeenCalledWith('/api/configs/%E5%BE%85%E8%A1%A5%E5%AE%B9%E9%87%8F')
    expect(toastOk).toHaveBeenCalledWith(messageSpy, '配置已删除')

    vi.mocked(api.del).mockRejectedValueOnce(new Error('del fail'))
    await confirms[0].props('onPositiveClick')(new MouseEvent('click'))
    await flushPromises()
    expect(toastError).toHaveBeenCalled()
  })

  it('显式缓存：支持端点默认关闭，切换模型/服务商/Key 时自动复位', async () => {
    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()

    await findButton(wrapper, '新建配置')!.trigger('click')
    await flushPromises()
    const modal = wrapper.findComponent(NModal)
    const collapseHeader = document.body.querySelector('.n-collapse-item__header-main') as HTMLElement | null
    collapseHeader?.click()
    await flushPromises()

    // deepseek 不支持显式缓存
    expect(modal.findAllComponents(NSwitch)).toHaveLength(0)

    // 切到 dashscope 官方预设与 qwen3.8-flash，开关出现且默认关闭
    const providerSelect = modal.findAllComponents(NSelect)[0]
    await providerSelect.vm.$emit('update:value', 'dashscope')
    await flushPromises()
    const cacheSwitch = modal.findComponent(NSwitch)
    expect(cacheSwitch.exists()).toBe(true)
    expect(cacheSwitch.props('value')).toBe(false)
    expect(document.body.textContent).toContain('1,024 Tokens')
    expect(document.body.textContent).toContain('5 分钟')
    expect(document.body.textContent).toContain('按标准输入单价 125% 计费')

    // 手动开启后切换模型 -> 隐藏并复位
    await cacheSwitch.vm.$emit('update:value', true)
    await flushPromises()
    expect(modal.findComponent(NSwitch).props('value')).toBe(true)

    const modelSelect = modal.findAllComponents(NSelect)[1]
    await modelSelect.vm.$emit('update:value', 'qwen-plus')
    await flushPromises()
    expect(modal.findAllComponents(NSwitch)).toHaveLength(0)

    // 切回支持模型仍应为关闭态
    await modelSelect.vm.$emit('update:value', 'qwen3.8-flash')
    await flushPromises()
    expect(modal.findComponent(NSwitch).props('value')).toBe(false)

    // 再次开启后切换服务商再切回 -> 应保持关闭态
    await modal.findComponent(NSwitch).vm.$emit('update:value', true)
    await providerSelect.vm.$emit('update:value', 'custom')
    await flushPromises()
    expect(modal.findAllComponents(NSwitch)).toHaveLength(0)
    await providerSelect.vm.$emit('update:value', 'dashscope')
    await flushPromises()
    expect(modal.findComponent(NSwitch).props('value')).toBe(false)

    // 填容量并开启后保存，payload 必须包含 explicit_cache: true
    await modal.findComponent(NSwitch).vm.$emit('update:value', true)
    const numInputs = modal.findAllComponents(NInputNumber)
    await numInputs[0].vm.$emit('update:value', 32)
    await numInputs[1].vm.$emit('update:value', 4)
    vi.mocked(api.post).mockResolvedValueOnce({})
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith(
      '/api/configs',
      expect.objectContaining({
        provider: 'dashscope',
        model: 'qwen3.8-flash',
        explicit_cache: true,
      }),
    )
  })

  it('显式缓存：编辑保留已开启态、改 Key 自动关闭、过期 /key 响应不覆盖新输入', async () => {
    const cachedConfigs = [
      {
        name: '缓存配置',
        provider: 'dashscope',
        api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key: '***',
        model: 'qwen3.8-flash',
        temperature: null,
        max_tokens: 4096,
        max_context: 32768,
        thinking: 'default',
        explicit_cache: true,
        is_active: false,
        capacity_valid: true,
      },
      {
        name: '脏缓存配置',
        provider: 'openai',
        api_base: 'https://api.openai.com/v1',
        api_key: '***',
        model: 'gpt-4o',
        temperature: null,
        max_tokens: 4096,
        max_context: 32768,
        thinking: 'default',
        explicit_cache: true,
        is_active: false,
        capacity_valid: true,
      },
    ]

    let resolveKey!: (val: { api_key: string }) => void
    vi.mocked(api.get).mockImplementation(async (url: string) => {
      if (url === '/api/configs') return cachedConfigs
      if (url === '/api/config-presets') return presetFixtures
      if (url.includes('%E7%BC%93%E5%AD%98%E9%85%8D%E7%BD%AE/key')) {
        return new Promise<{ api_key: string }>((resolve) => { resolveKey = resolve })
      }
      return { api_key: 'sk-synthetic-other-key' }
    })

    const router = makeRouter()
    await router.push('/settings')
    await router.isReady()
    const wrapper = mount(SettingsPage, { global: { plugins: [router] } })
    await flushPromises()

    const editBtns = wrapper.findAllComponents(NButton).filter(b => b.text().trim() === '编辑')
    await editBtns[0].trigger('click')
    await flushPromises()
    const modal = wrapper.findComponent(NModal)
    const collapseHeader = document.body.querySelector('.n-collapse-item__header-main') as HTMLElement | null
    collapseHeader?.click()
    await flushPromises()

    // 已有配置且支持端点，初始应为开启态
    expect(modal.findComponent(NSwitch).props('value')).toBe(true)

    // 在 /key 返回前用户修改了 API Key -> explicit_cache 立即关闭，且过期响应不得覆盖新 Key
    const keyInput = modal.findAllComponents(NInput).find(i => i.props('type') === 'password')!
    await keyInput.vm.$emit('update:value', 'sk-user-new-key')
    await flushPromises()
    expect(modal.findComponent(NSwitch).props('value')).toBe(false)

    resolveKey({ api_key: 'sk-stale-old-key' })
    await flushPromises()
    expect(keyInput.props('value')).toBe('sk-user-new-key')

    vi.mocked(api.put).mockResolvedValueOnce({})
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith(
      '/api/configs/%E7%BC%93%E5%AD%98%E9%85%8D%E7%BD%AE',
      expect.objectContaining({
        api_key: 'sk-user-new-key',
        explicit_cache: false,
      }),
    )

    // 编辑不支持但残留 explicit_cache: true 的配置 -> 隐藏开关并提交 false
    await editBtns[1].trigger('click')
    await flushPromises()
    expect(modal.findAllComponents(NSwitch)).toHaveLength(0)
    vi.mocked(api.put).mockResolvedValueOnce({})
    await findButton(wrapper, '保存')!.trigger('click')
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith(
      '/api/configs/%E8%84%8F%E7%BC%93%E5%AD%98%E9%85%8D%E7%BD%AE',
      expect.objectContaining({
        explicit_cache: false,
      }),
    )
  })
})
