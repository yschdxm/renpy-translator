import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NMessageProvider, NPagination } from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import FailedBatchesDialog from '../src/components/FailedBatchesDialog.vue'
import { useJobsStore } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function makeItem(id: number, overrides: Partial<Record<string, unknown>> = {}) {
  return {
    batch_id: 1,
    id,
    character: 'Alice',
    original_text: `Line ${id}`,
    reason: '缺少占位符',
    rejected: `候选 ${id}`,
    created_at: '2026-01-01',
    ...overrides,
  }
}

function findButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.body.querySelectorAll('button'))
    .find(el => el.textContent?.trim() === text) as HTMLButtonElement | undefined
}

function mountDialog(contentType: 'ui' | 'dialogue' = 'dialogue') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  const jobs = useJobsStore()
  const onUpdateShow = vi.fn()
  const onChanged = vi.fn()
  const wrapper = mount(defineComponent({
    data: () => ({ show: false }),
    render() {
      return h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(FailedBatchesDialog, {
            show: this.show,
            contentType,
            'onUpdate:show': (v: boolean) => { onUpdateShow(v); this.show = v },
            onChanged,
          })))
    },
  }), { attachTo: document.body, global: { plugins: [pinia] } })
  return { wrapper, onUpdateShow, onChanged, session, jobs }
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('FailedBatchesDialog', () => {
  it('预填被拒译文，支持采用单条、回车保存、采用本页与单条 AI 翻译', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).startsWith('/api/current/texts/dialogue/failed-batches?')) {
        return jsonResponse({
          count: 3,
          items: [
            makeItem(1, { rejected: '  人工修订1  ' }),
            makeItem(2, { rejected: '候选2' }),
            makeItem(3, { rejected: '' }),
          ],
        })
      }
      if (url === '/api/current/texts/dialogue/1' && init?.method === 'PATCH') {
        return jsonResponse({ ok: true })
      }
      if (url === '/api/current/texts/dialogue/2' && init?.method === 'PATCH') {
        return jsonResponse({ ok: true })
      }
      if (url === '/api/current/texts/dialogue/3/translate' && init?.method === 'POST') {
        return jsonResponse({ translated_text: '新译文3' })
      }
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const { wrapper, onChanged } = mountDialog('dialogue')
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      expect(document.body.textContent).toContain('全部重试（3 条）')
      expect(document.body.textContent).toContain('采用本页（2 条）')

      // 第 1 条点「采用」会 trim 后 PATCH 并移除
      const adoptBtns = Array.from(document.body.querySelectorAll('button'))
        .filter(b => b.textContent?.trim() === '采用') as HTMLButtonElement[]
      expect(adoptBtns).toHaveLength(3)
      expect(adoptBtns[2].disabled).toBe(true) // 空译文框不可采用

      adoptBtns[0].click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/1',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ translated_text: '人工修订1' }),
        }),
      )
      expect(document.body.textContent).toContain('已保存')
      expect(document.body.textContent).toContain('全部重试（2 条）')
      expect(onChanged).toHaveBeenCalledTimes(1)

      // 第 2 条通过「采用本页」保存
      findButton('采用本页（1 条）')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/2',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ translated_text: '候选2' }),
        }),
      )
      expect(onChanged).toHaveBeenCalledTimes(2)

      // 第 3 条通过 AI 翻译移除 -> 展示空状态
      findButton('AI翻译')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/3/translate',
        expect.objectContaining({ method: 'POST' }),
      )
      expect(document.body.textContent).toContain('没有翻译失败的条目')
      expect(onChanged).toHaveBeenCalledTimes(3)
    } finally {
      wrapper.unmount()
    }
  })

  it('全部重试携带 chunk_size 发起任务并在终态后刷新列表', async () => {
    let listCalls = 0
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).startsWith('/api/current/texts/ui/failed-batches?')) {
        listCalls++
        if (listCalls === 1) {
          return jsonResponse({ count: 1, items: [makeItem(10, { character: '' })] })
        }
        return jsonResponse({ count: 0, items: [] })
      }
      if (url === '/api/current/texts/ui/failed-batches/retry' && init?.method === 'POST') {
        return jsonResponse({ job_id: 'job-retry-1' })
      }
      if (url === '/api/jobs/job-retry-1') {
        return jsonResponse({
          id: 'job-retry-1', kind: 'texts.retry', label: '重试失败条目',
          status: 'succeeded', progress: 1, message: '', result: {},
        })
      }
      if (url === '/api/session') {
        return jsonResponse({
          current_project: 'p', has_translator: true, stats: {},
          project_version: '1', project_update_needed: false,
        })
      }
      return jsonResponse({})
    })

    const { wrapper, jobs, onChanged } = mountDialog('ui')
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation((id: string) => {
      jobs.jobs.set(id, {
        id,
        kind: 'texts.retry',
        label: '重试失败条目',
        status: 'succeeded',
        progress: 1,
        message: '',
        error: '',
        result: null,
        startedAt: 0,
      } as never)
    })

    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      findButton('全部重试（1 条）')!.click()
      await flushPromises()

      expect(trackSpy).toHaveBeenCalledWith('job-retry-1')
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/ui/failed-batches/retry',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ chunk_size: 10 }),
        }),
      )
      expect(listCalls).toBe(2)
      expect(onChanged).toHaveBeenCalledOnce()
    } finally {
      wrapper.unmount()
    }
  })

  it('清空暂存调用 DELETE 并通知父页（缺陷复现：total 未重置为 0）', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).startsWith('/api/current/texts/dialogue/failed-batches?')) {
        return jsonResponse({ count: 2, items: [makeItem(1), makeItem(2)] })
      }
      if (url === '/api/current/texts/dialogue/failed-batches' && init?.method === 'DELETE') {
        return jsonResponse({ ok: true })
      }
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const { wrapper, onChanged } = mountDialog('dialogue')
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      findButton('清空暂存')!.click()
      await flushPromises()
      // 点击 PersistentConfirm 的确认按钮
      const confirmBtn = Array.from(document.body.querySelectorAll('.n-popconfirm__action button'))
        .pop() as HTMLButtonElement
      confirmBtn.click()
      await flushPromises()

      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/failed-batches',
        expect.objectContaining({ method: 'DELETE' }),
      )
      expect(document.body.textContent).toContain('暂存已清空，条目保持未翻译')
      expect(onChanged).toHaveBeenCalledOnce()
      // 记录现有生产缺陷：clearAll 清空了 items 但忘记把 total 置 0
      expect(document.body.textContent).toContain('全部重试（2 条）')
    } finally {
      wrapper.unmount()
    }
  })

  it('接口失败时提示错误且保留条目不移除', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).startsWith('/api/current/texts/dialogue/failed-batches?')) {
        return jsonResponse({ count: 1, items: [makeItem(5)] })
      }
      if (url === '/api/current/texts/dialogue/5' && init?.method === 'PATCH') {
        return jsonResponse({ error: { code: 'FAIL', message: '保存失败', detail: '' } }, 500)
      }
      if (url === '/api/current/texts/dialogue/5/translate') {
        return jsonResponse({ error: { code: 'FAIL', message: '模型超时', detail: '' } }, 500)
      }
      if (url === '/api/current/texts/dialogue/failed-batches' && init?.method === 'DELETE') {
        return jsonResponse({ error: { code: 'FAIL', message: '清空失败', detail: '' } }, 500)
      }
      return jsonResponse({})
    })

    const { wrapper } = mountDialog('dialogue')
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      findButton('采用')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('保存失败')
      expect(document.body.textContent).toContain('Line 5')

      findButton('AI翻译')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('模型超时')

      findButton('清空暂存')!.click()
      await flushPromises()
      const confirmBtn = Array.from(document.body.querySelectorAll('.n-popconfirm__action button'))
        .pop() as HTMLButtonElement
      confirmBtn.click()
      await flushPromises()
      expect(document.body.textContent).toContain('清空失败')
    } finally {
      wrapper.unmount()
    }
  })

  it('分页清空末页后自动回退到上一页，首屏加载失败提示错误', async () => {
    const pages: number[] = []
    let failFirst = true
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const u = String(url)
      if (u.startsWith('/api/current/texts/dialogue/failed-batches?')) {
        if (failFirst) {
          failFirst = false
          return jsonResponse({ error: { code: 'E', message: '加载失败批次出错', detail: '' } }, 500)
        }
        const page = Number(new URL(u, 'http://localhost').searchParams.get('page'))
        pages.push(page)
        if (page === 1) {
          return jsonResponse({ count: 51, items: [] })
        }
        return jsonResponse({ count: 51, items: [makeItem(1)] })
      }
      return jsonResponse({})
    })

    const { wrapper } = mountDialog('dialogue')
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      expect(document.body.textContent).toContain('加载失败批次出错')

      findButton('刷新')!.click()
      await flushPromises()
      expect(pages).toEqual([0])

      // 切到第 2 页（返回空数组但 total=51）应自动回退到第 1 页
      // 注意：load() 内直接 page.value--; await load() 同时触发 watch(page)，会产生两次第 0 页请求（生产重复请求缺陷）
      const pagination = wrapper.findComponent(NPagination)
      pagination.vm.$emit('update:page', 2)
      await flushPromises()
      expect(pages[0]).toBe(0)
      expect(pages[1]).toBe(1)
      expect(pages[2]).toBe(0)
      expect(pages.length).toBeGreaterThanOrEqual(3)
    } finally {
      wrapper.unmount()
    }
  })
})
