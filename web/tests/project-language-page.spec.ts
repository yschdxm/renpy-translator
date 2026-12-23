import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { defineComponent, h, KeepAlive, nextTick, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import ProjectLanguagePage from '../src/pages/ProjectLanguagePage.vue'
import { useSessionStore } from '../src/stores/session'

const mockPush = vi.hoisted(() => vi.fn())
const mockRefresh = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: mockPush }),
  useRoute: () => ({ path: '/project-language' }),
}))

vi.mock('../src/components/ProjectLanguagePanel.vue', () => ({
  default: defineComponent({
    name: 'ProjectLanguagePanel',
    props: { focusRow: { type: Object, default: undefined } },
    emits: ['changed'],
    setup(props, { expose, emit }) {
      expose({ refresh: mockRefresh })
      return () => h('div', {
        class: 'lang-panel-stub',
        'data-has-focus-row': String(!!props.focusRow),
      }, [
        h('button', {
          class: 'emit-changed',
          onClick: () => emit('changed'),
        }, 'change'),
      ])
    },
  }),
}))

function mountPage(project = 'Demo') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = project
  const refreshSession = vi.spyOn(session, 'refresh').mockResolvedValue(undefined as never)
  const wrapper = mount(() => h(NConfigProvider, null, () => h(ProjectLanguagePage)), {
    global: { plugins: [pinia] },
  })
  return { wrapper, session, refreshSession }
}

describe('ProjectLanguagePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockRefresh.mockResolvedValue(undefined)
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('未打开项目时展示空状态并可跳转项目库', async () => {
    const { wrapper } = mountPage('')
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('未打开项目')
      expect(wrapper.find('.lang-panel-stub').exists()).toBe(false)
      await wrapper.findAll('button').find(b => b.text() === '前往项目库')!.trigger('click')
      expect(mockPush).toHaveBeenCalledWith('/projects')
    } finally {
      wrapper.unmount()
    }
  })

  it('使用 PageShell/PageToolbar/PageHeader 复用 ProjectLanguagePanel（无 focusRow），支持工具栏刷新与 changed 刷新会话', async () => {
    const { wrapper, refreshSession } = mountPage('Demo')
    try {
      await flushPromises()
      expect(wrapper.find('.page-shell').exists()).toBe(true)
      expect(wrapper.find('.page-toolbar').exists()).toBe(true)
      expect(wrapper.find('.page-header__title').text()).toBe('项目语言')
      expect(wrapper.find('.page-header__subtitle').text()).toBe('Demo')

      const panel = wrapper.find('.lang-panel-stub')
      expect(panel.exists()).toBe(true)
      expect(panel.attributes('data-has-focus-row')).toBe('false')

      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(mockRefresh).toHaveBeenCalledTimes(1)

      await wrapper.get('.emit-changed').trigger('click')
      await flushPromises()
      expect(refreshSession).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  it('keep-alive 首次挂载不重复刷新，停用后再激活会刷新面板', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const session = useSessionStore()
    session.currentProject = 'Demo'
    const view = ref<'lang' | 'other'>('lang')
    const OtherStub = defineComponent({ setup: () => () => h('div', 'other') })

    const Host = defineComponent({
      setup() {
        return () => h(NConfigProvider, null, () =>
          h(KeepAlive, null, {
            default: () => view.value === 'lang'
              ? h(ProjectLanguagePage, { key: 'lang' })
              : h(OtherStub, { key: 'other' }),
          }))
      },
    })

    const wrapper = mount(Host, { global: { plugins: [pinia] } })
    try {
      await flushPromises()
      expect(mockRefresh).not.toHaveBeenCalled()

      view.value = 'other'
      await nextTick()
      view.value = 'lang'
      await flushPromises()
      expect(mockRefresh).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })
})
