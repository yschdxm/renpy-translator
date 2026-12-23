import { afterEach, expect, it, vi } from 'vitest'
import { h, nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { NMessageProvider } from 'naive-ui'
import { api } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'
import TargetPromptConfirm from '../src/components/TargetPromptConfirm.vue'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  document.body.replaceChildren()
  push.mockReset()
})

it.each([
  ['取消', 'cancel'], ['确认沿用', 'continue'], ['改用内置', 'builtin'], ['去编辑', 'cancel'],
])('旧模板首次确认 %s 不重放模型请求', async (button, choice) => {
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.currentProject = 'demo'
  const wrapper = mount({ render: () => h(NMessageProvider, null, {
    default: () => h(TargetPromptConfirm),
  }) }, { attachTo: document.body })
  const detail = JSON.stringify({
    project: 'demo', target: '日语', ticket: 'one',
    items: [{ id: 'ui.system', name: 'UI 翻译', source: 'project', missing: ['target_language_rules'] }],
  })
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({
      error: { code: 'PROMPT_CONFIRM_REQUIRED', message: '待确认', detail },
    }), { status: 409 }))
    .mockResolvedValueOnce(new Response('{"ok":true}'))
  vi.stubGlobal('fetch', fetch)
  await expect(api.post('/api/current/texts/ui/translate-all', {})).rejects.toThrow('待确认')
  await nextTick()
  expect(document.body.textContent).toContain('日语')
  expect(document.body.textContent).toContain('不会注入语言规则')
  const el = Array.from(document.querySelectorAll('button')).find(b => b.textContent === button)!
  el.click()
  el.click()
  await flushPromises()
  expect(fetch).toHaveBeenCalledTimes(2)
  expect(fetch.mock.calls[1][0]).toBe('/api/prompts/confirm-target')
  expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({ choice, ticket: 'one', project: 'demo' })
  if (button === '去编辑') expect(push).toHaveBeenCalledWith({
    path: '/prompts', query: { template: 'ui.system', scope: 'project' },
  })
  else expect(push).not.toHaveBeenCalled()
  wrapper.unmount()
})
