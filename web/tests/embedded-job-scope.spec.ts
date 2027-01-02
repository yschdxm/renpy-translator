import { expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { h, ref } from 'vue'
import { NMessageProvider } from 'naive-ui'
import EmbeddedReviewDialog from '../src/components/EmbeddedReviewDialog.vue'
import { api } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'
import type { JobView } from '../src/stores/jobs'

it('binds requests to the question and discards queued work and results after replacement', async () => {
  setActivePinia(createPinia())
  // 前台未配置模型时，仍应由任务自己的运行时判断能否精判。
  useSessionStore().hasTranslator = false
  const qid = ref('first')
  const rows = [1, 2, 3].map(id => ({ id, text: 'mock', ai_keep: -1, raw: 'mock', file: 'local.rpy', line: 2 }))
  let finish!: () => void
  const pending = new Promise<void>(resolve => { finish = resolve })
  const post = vi.spyOn(api, 'post').mockReturnValue(pending.then(() => ({ ai_keep: 1 })))
  const get = vi.spyOn(api, 'get').mockReturnValue(pending.then(() => ({
    lines: [{ no: 2, text: 'obsolete', is_target: true }],
  })))
  const wrapper = mount(NMessageProvider, { slots: { default: () => h(EmbeddedReviewDialog, {
    job: { id: 'scan' } as JobView, question: { question_id: qid.value, payload: { rows } },
  }) } })
  try {
    const buttons = (name: string) => wrapper.findAll('button').filter(b => b.text() === name)
    await buttons('源码')[0].trigger('click')
    await Promise.all(buttons('精判').map(b => b.trigger('click')))
    await flushPromises()
    expect(post).toHaveBeenCalledTimes(2)
    qid.value = 'next'
    await flushPromises()
    finish()
    await flushPromises()
    expect(post).toHaveBeenCalledTimes(2)
    expect(post).toHaveBeenCalledWith('/api/current/embedded/review/scan/first/rows/1/refine')
    expect(get).toHaveBeenCalledWith('/api/current/embedded/review/scan/first/rows/1/snippet')
    expect(wrapper.text()).toContain('已选 0/3')
    expect(wrapper.text()).not.toContain('obsolete')
    get.mockResolvedValueOnce({ lines: [{ no: 2, text: 'new source', is_target: true }] })
    await buttons('源码')[0].trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('/api/current/embedded/review/scan/next/rows/1/snippet')
    expect(wrapper.text()).toContain('new source')
  } finally {
    finish()
    wrapper.unmount()
    vi.restoreAllMocks()
  }
})
