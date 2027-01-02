import { afterEach, expect, it, vi } from 'vitest'
import { defineComponent, h, watchEffect } from 'vue'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { NDropdown, NMessageProvider } from 'naive-ui'
import AppInner from '../src/AppInner.vue'
import { api } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'
import { useJobsStore } from '../src/stores/jobs'
import { applyPreferences, defaultTarget, tr } from '../src/i18n'

vi.mock('../src/workspace', async original => ({
  ...await original<typeof import('../src/workspace')>(), projectId: 'test-id', sessionId: 'test-session',
}))
enableAutoUnmount(afterEach)
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

async function openFrame(options: { active?: boolean; fail?: boolean } = {}) {
  const mounted: string[] = []
  const pinia = createPinia()
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/overview', component: defineComponent({
      setup() {
        mounted.push(useSessionStore().currentProject)
        return () => h('div', 'overview')
      },
    }) },
  ] })
  await router.push('/overview')
  const response = { current_project: 'sample', stats: {}, active_jobs: options.active ? [{ id: 'job' }] : [], has_translator: false }
  let finish!: () => void
  const waiting = new Promise<void>(resolve => { finish = resolve })
  let attempts = 0
  const get = vi.spyOn(api, 'get').mockImplementation(async url => {
    if (url === '/api/session') {
      await waiting
      if (++attempts === 1 && options.fail) throw Error('offline')
      return response
    }
    if (url === '/api/jobs?active=1' && options.active)
      return [{ id: 'job', status: 'running', kind: 'translate', cancellable: true }]
    if (url === '/api/preferences') return { values: { ui_locale: 'zh-Hans' } }
    return []
  })
  const view = mount({ render: () => h(NMessageProvider, null, { default: () => h(AppInner) }) },
    { global: { plugins: [pinia, router], stubs: { JobsDrawer: true, UploadProgressDialog: true } } })
  await flushPromises()
  finish()
  await flushPromises()
  return { view, mounted, get, jobs: useJobsStore(pinia) }
}

it('路由早于会话就绪也只挂载一次已绑定的项目页面', async () => {
  expect((await openFrame()).mounted).toEqual(['sample'])
})

it('会话读取失败保持页面未挂载，重试成功后仅挂载一次', async () => {
  const { view, mounted } = await openFrame({ fail: true })
  expect(mounted).toEqual([])
  await view.get('.app-main button').trigger('click')
  await flushPromises()
  expect(mounted).toEqual(['sample'])
})

it('存在活跃任务时获取实时任务状态并恢复跟踪', async () => {
  vi.stubGlobal('rtWorkspace', {})
  const { jobs, get } = await openFrame({ active: true })
  try {
    expect(get).toHaveBeenCalledWith('/api/jobs?active=1')
    expect(jobs.jobs.get('job')).toMatchObject({ status: 'running', cancellable: true })
  } finally { jobs.dismiss('job') }
})

it('已有工作区语言时项目首屏直接使用对应语言包和方向，后续切换不写原生标题', async () => {
  const host = { rtDisplayLanguage: { locale: 'ar', target: 'ja', pack: { '项目库': 'library' } } }
  vi.stubGlobal('parent', host)
  const change = vi.fn()
  vi.stubGlobal('pywebview', { api: { set_ui_locale: change } })
  const { view, get } = await openFrame()
  expect(document.documentElement.dir).toBe('rtl')
  expect(defaultTarget.value).toBe('ja')
  expect(tr('项目库')).toBe('library')
  host.rtDisplayLanguage = { locale: 'en', target: 'ui', pack: { '项目库': 'Projects' } }
  window.dispatchEvent(new Event('rt:display-language'))
  expect(document.documentElement.dir).toBe('ltr')
  expect(tr('项目库')).toBe('Projects')
  expect(defaultTarget.value).toBe('en')
  window.dispatchEvent(new Event('focus'))
  await flushPromises()
  expect(get).not.toHaveBeenCalledWith('/api/preferences')
  expect(change).not.toHaveBeenCalled()
  view.unmount()
})

it('打开项目不扫描全部项目库，展开项目菜单才取列表，空任务快照无需再次查询', async () => {
  const { view, get } = await openFrame()
  expect(get.mock.calls.map(([url]) => url)).toEqual(['/api/session'])
  view.findAllComponents(NDropdown).find(c => c.props('options')?.some(o => o.key === 'create'))!
    .vm.$emit('update:show', true)
  await flushPromises()
  expect(get).toHaveBeenCalledWith('/api/projects')
})

it('重复同步相同语言不重写活动标题、触发整窗翻译刷新或重复调用原生桥', async () => {
  const change = vi.fn().mockResolvedValue(undefined)
  vi.stubGlobal('pywebview', { api: { set_ui_locale: change } })
  await applyPreferences({ ui_locale: 'zh-Hans' })
  document.title = 'active project'
  const render = vi.fn()
  const stop = watchEffect(() => render(tr('项目库')))
  try {
    await applyPreferences({ ui_locale: 'zh-Hans' })
    await flushPromises()
    expect(document.title).toBe('active project')
    expect(render).toHaveBeenCalledOnce()
    expect(change).toHaveBeenCalledOnce()
  } finally { stop() }
})
