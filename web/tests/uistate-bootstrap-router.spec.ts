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

import router from '../src/router'
import { useSessionStore } from '../src/stores/session'
import { useThemeStore } from '../src/theme/theme'
import App from '../src/App.vue'

class FakeEventSource extends EventTarget {
  close() {}
}

beforeEach(() => {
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
  it('已知缺陷复现：根路径路由级 redirect 抢先执行，无项目时 beforeEach 的 / 分流未生效', async () => {
    const session = useSessionStore()
    session.loaded = true
    session.currentProject = ''
    await router.push('/')
    await router.isReady()
    // src/router.ts 同时配置了 { path: '/', redirect: '/overview' } 与 beforeEach 中的 to.path === '/'；
    // Vue Router 先执行路由级 redirect，导致守卫里的 '/' 分流成为不可达分支，无项目也会先落到 /overview。
    expect(router.currentRoute.value.path).toBe('/overview')

    session.currentProject = 'demo-game'
    await router.push('/')
    expect(router.currentRoute.value.path).toBe('/overview')
  })

  it('无项目且会话已加载时，需项目路由回退 /projects；有项目或未加载时放行', async () => {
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
      const route = router.resolve('/overview')
      const matched = route.matched[0]
      const origComp = matched.components?.default
      matched.components = { default: () => Promise.reject(new Error(msg)) }
      try {
        await router.push('/overview')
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

    await import('../src/main')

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
