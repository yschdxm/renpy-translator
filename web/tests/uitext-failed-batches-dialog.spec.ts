import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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

// 消息卸载后仍有自动隐藏回调，必须在各自的 jsdom 窗口内处理完。
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
})

afterEach(() => {
  try {
    vi.runOnlyPendingTimers()
    expect(vi.getTimerCount()).toBe(0)
  } finally {
    vi.useRealTimers()
    vi.restoreAllMocks()
    document.body.innerHTML = ''
  }
})

describe('FailedBatchesDialog', () => {
  it.each(['terminal','empty'])('重试刷新保留无关条目的人工输入，过期草稿仅供比对 %s', async outcome => {
    let reads = 0
    const row = (id:number, overrides:Record<string,unknown> = {}) => makeItem(id,{
      source_version:'v'+id,tl_language:'en',row_revision:1,...overrides,
    })
    const writes:string[] = []
    vi.spyOn(globalThis,'fetch').mockImplementation(async (url,init) => {
      if (init?.method === 'POST' || init?.method === 'PATCH') writes.push(String(url))
      if (String(url).endsWith('/tasks')) return jsonResponse({jobs:[{
        id:'original',kind:'texts.translate-page.ui',label:'原任务',status:'failed',payload:{resume_version:1},
        remaining:1,created_at:'2026-01-01',
      }],unassigned:0})
      if (url === '/api/jobs/original/resume') return jsonResponse({job_id:outcome === 'empty' ? null : 'new'})
      if (String(url).includes('/failed-batches?')) {
        const items = ++reads === 1 ? [1,2,3,4,5,6,7].map(id => row(id)) : [
          row(4,{source_version:'other'}),row(2,{rejected:'新候选'}),row(3,{tl_language:'fr'}),row(5,{row_revision:2}),
          row(7,{batch_id:2}),
        ]
        return jsonResponse({items,count:items.length})
      }
      return jsonResponse({})
    })
    const {wrapper,jobs,session} = mountDialog('ui')
    vi.spyOn(session,'refresh').mockResolvedValue(undefined as never)
    vi.spyOn(jobs,'track').mockImplementation(id => {
      jobs.jobs.set(id,{id,kind:'texts.translate-page.ui',status:'succeeded'} as never)
    })
    try {
      await wrapper.setData({show:true})
      await flushPromises()
      const fields = () => Array.from(document.body.querySelectorAll('textarea'))
      for (const i of [2,3,4,5,6,7]) {
        const field = fields()[i-1]
        field.value = '手工'+i
        field.dispatchEvent(new Event('input',{bubbles:true}))
      }
      await flushPromises()
      findButton('全部重试（7 条）')!.click()
      await flushPromises()
      Array.from(document.body.querySelectorAll('button')).find(b => b.textContent?.includes('原任务'))!.click()
      await flushPromises()
      findButton('重试未完成条目')!.click()
      await flushPromises()
      expect(reads).toBe(2)
      expect(fields().map(el => el.value)).toEqual(['候选 4','手工2','候选 3','候选 5','候选 7'])
      for (const i of [3,4,5,6,7]) expect(document.body.querySelector('details')?.textContent).toContain('手工'+i)
      findButton('刷新')!.click()
      await flushPromises()
      expect(fields()[1].value).toBe('手工2')
      expect(document.body.textContent).toContain('手工6')
      expect(writes).toEqual(['/api/jobs/original/resume'])
    } finally { wrapper.unmount() }
  })
  it('旧查询不能重开选择框，无法核实来源时不允许重试', async () => {
    let release!: (r:Response) => void
    let count = 0
    const fetchMock = vi.spyOn(globalThis,'fetch').mockImplementation(async url => {
      if (!String(url).endsWith('/tasks')) return jsonResponse({count:1,items:[makeItem(1)]})
      if (++count === 1) return new Promise<Response>(resolve => { release = resolve })
      return jsonResponse({unassigned:1,jobs:[{id:'foreign',kind:'texts.translate-all.ui',
        remaining:1,status:'failed',payload:{resume_version:1}}]})
    })
    const {wrapper} = mountDialog('dialogue')
    try {
      await wrapper.setData({show:true})
      await flushPromises()
      findButton('全部重试（1 条）')!.click()
      await flushPromises()
      await wrapper.setData({show:false})
      await wrapper.setData({show:true})
      await flushPromises()
      release(jsonResponse({jobs:[],unassigned:1}))
      await flushPromises()
      expect(findButton('重试未完成条目')).toBeUndefined()
      findButton('全部重试（1 条）')!.click()
      await flushPromises()
      expect(findButton('重试未完成条目')?.disabled).toBe(true)
      expect(document.body.textContent).toContain('无法核实原范围')
      expect(fetchMock.mock.calls.some(([,init]) => init?.method === 'POST')).toBe(false)
    } finally { wrapper.unmount() }
  })
  it('关闭并重新打开后旧采用结果不移除新条目，也不再提交旧页的后续行', async () => {
    let finish!: (response: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    const writes: string[] = []
    let revision = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (init?.method === 'PATCH') {
        writes.push(String(url))
        return pending
      }
      revision++
      return jsonResponse({ count: 2, items: [1, 2].map(id => makeItem(id, {
        rejected: '候选版本' + revision, row_revision: revision, source_version: 's' + id, tl_language: '',
      })) })
    })
    const { wrapper, onChanged } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      findButton('采用本页（2 条）')!.click()
      await flushPromises()
      await wrapper.setData({ show: false })
      await wrapper.setData({ show: true })
      await flushPromises()
      finish(jsonResponse({ ok: true }))
      await flushPromises()
      expect(writes).toEqual(['/api/current/texts/dialogue/1'])
      expect(onChanged).not.toHaveBeenCalled()
      expect(Array.from(document.querySelectorAll('textarea'), el => el.value)).toEqual(['候选版本2', '候选版本2'])
    } finally { wrapper.unmount() }
  })
  it('采用本页逐行提交原版本，冲突保留输入，输入法回车不提交', async () => {
    const writes: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_, init) => {
      if (init?.method === 'PATCH') {
        writes.push(JSON.parse(String(init.body)))
        return writes.length === 1
          ? jsonResponse({ error: { code: 'TEXT_CONFLICT', message: '版本冲突' } }, 409)
          : jsonResponse({ ok: true })
      }
      return jsonResponse({ count: 2, items: [1, 2].map(id => makeItem(id, {
        translated_text: '', row_revision: id - 1, source_version: 'src' + id, tl_language: 'fr',
      })) })
    })
    const { wrapper, onChanged } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      const input = document.querySelector('textarea')!
      input.value = '手动修订'
      input.dispatchEvent(new Event('input', { bubbles: true }))
      input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true }))
      await flushPromises()
      expect(writes).toEqual([])
      expect(findButton('AI翻译')!.disabled).toBe(true)
      findButton('采用本页（2 条）')!.click()
      await flushPromises()
      expect(writes).toEqual([1, 2].map(id => ({
        translated_text: id === 1 ? '手动修订' : '候选 2', expected_translation: '',
        expected_revision: id - 1, source_version: 'src' + id, tl_language: 'fr',
      })))
      expect(document.querySelector('textarea')!.value).toBe('手动修订')
      expect(onChanged).toHaveBeenCalledOnce()
    } finally { wrapper.unmount() }
  })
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

  it('全部重试先核对任务，选择后仅发原任务 ID，终态后刷新列表', async () => {
    let listCalls = 0
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (String(url).startsWith('/api/current/texts/ui/failed-batches?')) {
        listCalls++
        if (listCalls === 1) {
          return jsonResponse({ count: 1, items: [makeItem(10, { character: '' })] })
        }
        return jsonResponse({ count: 0, items: [] })
      }
      if (url === '/api/current/texts/ui/failed-batches/tasks') {
        return jsonResponse({jobs:['one','two'].map(id => ({
          id,kind:'texts.translate-all.ui',status:'failed',payload:{resume_version:1},
          label:'原任务 ' + id,remaining:2,created_at:'2026-01-01',
        })),unassigned:1})
      }
      if (url === '/api/jobs/two/resume' && init?.method === 'POST') {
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
      expect(fetchMock.mock.calls.filter(([,init]) => init?.method === 'POST')).toHaveLength(0)
      expect(document.body.textContent).toContain('无法核实原范围')
      const choices = Array.from(document.body.querySelectorAll('button')).filter(b => b.textContent?.includes('原任务'))
      expect(choices).toHaveLength(2)
      choices[1].click()
      await flushPromises()
      const confirm = findButton('重试未完成条目')!
      confirm.click()
      confirm.click()
      await flushPromises()
      expect(fetchMock.mock.calls.filter(([,init]) => init?.method === 'POST')).toHaveLength(1)
      expect(trackSpy).toHaveBeenCalledWith('job-retry-1')
      expect(fetchMock).toHaveBeenCalledWith('/api/jobs/two/resume',expect.objectContaining({method:'POST'}))
      expect(fetchMock.mock.calls.find(([url]) => url === '/api/jobs/two/resume')![1]?.body).toBeUndefined()
      expect(listCalls).toBe(2)
      expect(onChanged).toHaveBeenCalledOnce()
    } finally {
      wrapper.unmount()
    }
  })

  it('清空暂存调用 DELETE 并通知父页，清除计数并禁止空列表重试', async () => {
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
      expect(findButton('全部重试（0 条）')!.disabled).toBe(true)
      expect(document.body.textContent).toContain('没有翻译失败的条目')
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
      const pagination = wrapper.findComponent(NPagination)
      pagination.vm.$emit('update:page', 2)
      await flushPromises()
      expect(pages).toEqual([0, 1, 0])
    } finally {
      wrapper.unmount()
    }
  })
})
