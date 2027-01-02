import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { NConfigProvider } from 'naive-ui'

vi.mock('../src/helpContent', () => ({
  renderMd: (s: string) => s,
  helpSections: {},
  getHelp: () => '',
}))

vi.mock('../src/AppInner.vue', () => ({
  default: defineComponent({
    name: 'AppInner',
    setup: () => () => h('div', { class: 'mock-app-inner' }, 'inner'),
  }),
}))

const scope = vi.hoisted(() => ({ project: '' }))
vi.mock('../src/workspace', async importOriginal => ({
  ...await importOriginal<typeof import('../src/workspace')>(),
  get projectId() { return scope.project },
}))
import router from '../src/router'
import { useSessionStore } from '../src/stores/session'
import { useThemeStore } from '../src/theme/theme'
import App from '../src/App.vue'

class FakeEventSource extends EventTarget {
  close() {}
}

beforeEach(() => {
  scope.project = ''
  setActivePinia(createPinia())
  vi.stubGlobal('EventSource', FakeEventSource)
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({}), { status: 200 })))
  localStorage.clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  vi.resetModules()
})

describe('router 导航守卫与错误恢复', () => {
  it('主页固定进入项目库，只有绑定项目的文档进入概览', async () => {
    const session = useSessionStore()
    session.loaded = true
    await router.push('/')
    await router.isReady()
    expect(router.currentRoute.value.path).toBe('/projects')
    session.currentProject = 'stale'
    await router.push('/overview')
    expect(router.currentRoute.value.path).toBe('/projects')
    scope.project = 'demo-id'
    await router.push('/')
    expect(router.currentRoute.value.path).toBe('/overview')
  })

  it('未绑定文档不进入项目路由，已绑定文档保留各页面参数', async () => {
    const session = useSessionStore()
    session.loaded = true
    session.currentProject = ''
    for (const path of ['/project-language', '/names', '/strings', '/dialogue', '/glossary', '/story-graph', '/relations', '/font-config', '/export']) {
      await router.push(path)
      expect(router.currentRoute.value.path).toBe('/projects')
    }

    for (const path of ['/api-logs', '/diagnostics']) {
      await router.push(path + '?logId=42')
      expect(router.currentRoute.value.fullPath).toBe('/usage?logId=42')
    }
    await router.push('/logs')
    expect(router.currentRoute.value.path).toBe('/logs')

    scope.project = 'demo-id'
    // 有项目时正常进入并保留路由 props
    session.currentProject = 'demo-game'
    await router.push('/project-language')
    expect(router.currentRoute.value.path).toBe('/project-language')

    await router.push('/strings')
    expect(router.currentRoute.value.path).toBe('/strings')
    expect(router.currentRoute.value.matched[0].props.default).toEqual({ contentType: 'ui' })

    await router.push('/dialogue')
    expect(router.currentRoute.value.path).toBe('/dialogue')
    expect(router.currentRoute.value.matched[0].props.default).toEqual({ contentType: 'dialogue' })

    // 确认 /mcp-access 已注册且未使用与后端冲突的 /mcp
    expect(router.getRoutes().some((r) => r.path === '/mcp-access')).toBe(true)
    expect(router.getRoutes().some((r) => r.path === '/mcp')).toBe(false)
  })

  it('大小写和尾斜杠不能跨越页面归属', async () => {
    await router.push('/TRANSLATION/')
    expect(router.currentRoute.value.path).toBe('/projects')
    const home = vi.fn()
    window.rtWorkspace = {home, open:vi.fn(), close:vi.fn()}
    try {
      scope.project = 'scope'
      await router.push('/dialogue')
      await router.push('/MoDeLs/?new=1')
      expect(home).toHaveBeenCalledWith('/models?new=1')
      expect(router.currentRoute.value.path).toBe('/dialogue')
    } finally { delete window.rtWorkspace }
  })

  it('检测到动态 chunk 加载失败时触发整页刷新，普通错误不刷新', () => {
    const reload = vi.fn()
    const origLocation = window.location
    Object.defineProperty(window, 'location', {
      value: { ...origLocation, reload },
      configurable: true,
    })

    // 通过内部注册的 onError 钩子模拟真实路由异步加载错误
    const errSpy = vi.spyOn(router, 'onError')
    expect(errSpy).toBeDefined()
    const triggerError = async (msg: string) => {
      const route = router.resolve('/preferences')
      const matched = route.matched[0]
      const origComp = matched.components?.default
      matched.components = { default: () => Promise.reject(new Error(msg)) }
      try {
        await router.push('/preferences')
      } catch {
        // 预期路由 reject
      } finally {
        matched.components = { default: origComp! }
      }
    }

    return (async () => {
      await router.push('/projects')
      await triggerError('Failed to fetch dynamically imported module: /assets/foo.js')
      await triggerError('Importing a module script failed.')
      await triggerError('error loading dynamically imported module')
      await triggerError('Failed to fetch')
      expect(reload).toHaveBeenCalledTimes(4)

      await triggerError('ordinary render error')
      expect(reload).toHaveBeenCalledTimes(4)
      Object.defineProperty(window, 'location', { value: origLocation, configurable: true })
    })()
  })
})

describe('main.ts 启动与全局故障上报', () => {
  it('挂载应用、移除 boot-status，并将 vue/window/promise 故障上报给 reportClientFault', async () => {
    const reportClientFault = vi.fn()
    let capturedErrorHandler: ((err: unknown, inst: unknown, info: string) => void) | undefined
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})

    document.body.innerHTML = '<div id="app"></div><div id="boot-status">loading</div>'

    vi.doMock('../src/lib/clientFault', () => ({ reportClientFault }))
    vi.doMock('../src/App.vue', () => ({
      default: defineComponent({
        name: 'MockApp',
        setup() {
          const instance = (this as unknown)
          void instance
          return () => h('div', { class: 'mounted-app' }, 'ok')
        },
        mounted() {
          capturedErrorHandler = this.$?.appContext?.config?.errorHandler
        },
      }),
    }))

    vi.doMock('../src/api/native', async importOriginal => ({
      ...await importOriginal<typeof import('../src/api/native')>(), nativeReady: async () => false,
    }))
    await import('../src/main')
    await vi.waitFor(() => expect(document.querySelector('#app > .mounted-app')).not.toBeNull())

    expect(document.querySelector('#app > .mounted-app')).not.toBeNull()
    expect(document.getElementById('boot-status')).toBeNull()
    expect(capturedErrorHandler).toBeTypeOf('function')

    const vueErr = new Error('vue boom')
    capturedErrorHandler?.(vueErr, null, 'render')
    expect(consoleError).toHaveBeenCalledWith(vueErr)
    expect(reportClientFault).toHaveBeenCalledWith('vue', vueErr, 'render')

    const winErr = new Error('win boom')
    window.dispatchEvent(new ErrorEvent('error', { error: winErr }))
    expect(reportClientFault).toHaveBeenCalledWith('window', winErr)

    const rejErr = new Error('promise boom')
    const rejEv = new Event('unhandledrejection') as PromiseRejectionEvent
    Object.defineProperty(rejEv, 'reason', { value: rejErr })
    window.dispatchEvent(rejEv)
    expect(reportClientFault).toHaveBeenCalledWith('promise', rejErr)
  })
})

describe('App.vue 根配置提供者', () => {
  it('绑定 theme store 到 NConfigProvider 并随主题模式切换更新', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const theme = useThemeStore()
    theme.setMode('light')

    const wrapper = mount(App, {
      global: {
        plugins: [pinia, router],
        stubs: {
          AppInner: { template: '<div class="stub-app-inner">inner</div>' },
        },
      },
    })

    const provider = wrapper.getComponent(NConfigProvider)
    expect((provider.props('theme') as { name?: string })?.name).toBe('light')
    expect(provider.props('themeOverrides')).toEqual(theme.themeOverrides)

    theme.setMode('dark')
    await wrapper.vm.$nextTick()
    expect((provider.props('theme') as { name?: string })?.name).toBe('dark')
    wrapper.unmount()
  })
})
