import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import {
  NCheckbox, NConfigProvider, NDataTable, NDialogProvider, NDropdown, NMessageProvider, NRadioGroup,
} from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import TextsPage from '../src/pages/TextsPage.vue'
import { applyPreferences } from '../src/i18n'
import Pager from '../src/components/Pager.vue'
import { useSessionStore } from '../src/stores/session'
import { flushDrafts, hasDirtyDrafts } from '../src/lib/workspaceDraft'

const workspace = vi.hoisted(() => ({ projectId: '' }))
vi.mock('../src/workspace', async importOriginal => ({
  ...await importOriginal<typeof import('../src/workspace')>(),
  get projectId() { return workspace.projectId },
  scopedUrl: (url: string) => url,
}))

vi.mock('../src/components/PageHeader.vue', () => ({
  default: defineComponent({
    name: 'PageHeader',
    props: { title: { type: String, default: '' } },
    template: '<header>{{ title }}</header>',
  }),
}))

vi.mock('../src/components/EmbeddedWorkspace.vue', () => ({
  default: defineComponent({
    name: 'EmbeddedWorkspace',
    props: { initialTab: { type: String, default: undefined } },
    emits: ['close', 'changed'],
    template: '<div data-test="embedded-workspace" :data-tab="initialTab || \'\'"><button data-test="embedded-close" @click="$emit(\'close\')">close</button><button data-test="embedded-changed" @click="$emit(\'changed\')">changed</button></div>',
  }),
}))

vi.mock('../src/components/ProjectLanguagePanel.vue', () => ({
  default: defineComponent({
    name: 'ProjectLanguagePanel',
    props: { focusRow: { type: Object, required: true } },
    emits: ['changed'],
    template: '<div data-test="language-panel">{{ focusRow.original }}<button data-test="lang-changed" @click="$emit(\'changed\')">changed</button></div>',
  }),
}))

vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

interface TextRow {
  id: number
  character?: string
  original_text: string
  translated_text: string
  file_path?: string
  line_number?: number
  label?: string
}

function makeRows(): TextRow[] {
  return [
    { id: 1, character: 'a', original_text: 'Hello world', translated_text: '你好世界', file_path: 'script.rpy', line_number: 10, label: 'start' },
    { id: 2, character: '', original_text: 'A very long narration line for testing truncation', translated_text: '' },
  ]
}

function defaultFetchHandler(overrides?: (url: string, init?: RequestInit) => Response | Promise<Response> | undefined) {
  return async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const custom = overrides?.(url, init)
    if (custom) return custom
    if (url.startsWith('/api/current/texts/dialogue/failed-batches/count')
      || url.startsWith('/api/current/texts/ui/failed-batches/count')) {
      return jsonResponse({ count: 0 })
    }
    if (url.startsWith('/api/current/texts/dialogue/characters')) {
      return jsonResponse({ characters: ['a', 'b'], variable_map: { a: 'Alice' } })
    }
    if (url.startsWith('/api/current/translate-options')) {
      return jsonResponse({
        preset: 'deep',
        flags: {
          term_extract: true, glossary: true, names: true, style_guide: true,
          character_profile: 'full', context: true,
        },
        context_lines: 3,
      })
    }
    if (url.startsWith('/api/current/texts/dialogue?') || url.startsWith('/api/current/texts/ui?')) {
      return jsonResponse({ rows: makeRows(), total: 2 })
    }
    if (url === '/api/session') {
      return jsonResponse({
        current_project: 'demo',
        has_translator: true,
        stats: { dialogue: { total: 2, translated: 1, untranslated: 1 } },
        project_version: '1',
        project_update_needed: false,
      })
    }
    return jsonResponse({})
  }
}

async function mountTextsPage(
  contentType: 'ui' | 'dialogue',
  options: { hasTranslator?: boolean; route?: string; withKeepAlive?: boolean } = {},
) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = 'demo'
  session.hasTranslator = options.hasTranslator ?? true
  session.stats = {
    dialogue: { total: 2, translated: 1, untranslated: 1 },
    ui: { total: 2, translated: 1, untranslated: 1 },
  }

  const UiRoutePage = defineComponent({ name: 'UiRoutePage', render: () => h(TextsPage, { contentType: 'ui' }) })
  const DialogueRoutePage = defineComponent({ name: 'DialogueRoutePage', render: () => h(TextsPage, { contentType: 'dialogue' }) })
  const EmptyPage = defineComponent({ template: '<div data-test="other-page">other</div>' })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/strings', component: UiRoutePage },
      { path: '/dialogue', component: DialogueRoutePage },
      { path: '/settings', component: EmptyPage },
      { path: '/export', component: EmptyPage },
      { path: '/other', component: EmptyPage },
    ],
  })
  await router.push(options.route ?? (contentType === 'dialogue' ? '/dialogue' : '/strings'))
  await router.isReady()

  const CachedRoutes = defineComponent({
    template: '<router-view v-slot="{ Component }"><keep-alive><component :is="Component" /></keep-alive></router-view>',
  })
  const Host = defineComponent({
    setup() {
      if (options.withKeepAlive) {
        return () => h(NConfigProvider, null, () =>
          h(NMessageProvider, null, () =>
            h(NDialogProvider, null, () =>
              h(CachedRoutes))))
      }
      return () => h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(NDialogProvider, null, () => h(TextsPage, { contentType }))))
    },
  })

  const wrapper = mount(Host, {
    attachTo: document.body,
    global: { plugins: [pinia, router] },
  })
  await flushPromises()
  return { wrapper, router, session, pinia }
}

function findButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.body.querySelectorAll('button'))
    .find(el => !el.closest('[inert]') && el.textContent?.trim() === text) as HTMLButtonElement | undefined
}

afterEach(() => {
  workspace.projectId = ''
  sessionStorage.removeItem('rt.draft.alpha.texts.ui')
  sessionStorage.removeItem('rt.draft.beta.texts.ui')
  applyPreferences({ ui_locale: 'zh-Hans' })
  vi.useRealTimers()
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('TextsPage 列表、筛选、排序与分页', () => {
  it('英文字符串页按原文排序后，迟到的失败数不能覆盖新结果', async () => {
    await applyPreferences({ ui_locale: 'en' })
    let finish!: (r: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    let counts = 0
    const queries: URLSearchParams[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url => {
      if (url.startsWith('/api/current/texts/ui?')) {
        queries.push(new URL(url, 'http://localhost').searchParams)
      }
      if (url === '/api/current/texts/ui/failed-batches/count') {
        return ++counts === 1 ? pending : jsonResponse({ count: 2 })
      }
    }))
    const { wrapper } = await mountTextsPage('ui')
    try {
      expect(counts).toBe(1)
      await wrapper.findAll('thead th').find(th => th.text().includes('Source text'))!.trigger('click')
      await flushPromises()
      expect(queries.at(-1)?.get('sort_by')).toBe('original_text')
      expect(queries.at(-1)?.get('page')).toBe('0')
      expect(counts).toBe(2)
      expect(findButton('Failed entries (2)')).toBeDefined()
      finish(jsonResponse({ count: 0 }))
      await flushPromises()
      expect(findButton('Failed entries (2)')).toBeDefined()
    } finally {
      wrapper.unmount()
    }
  })

  it('对话模式加载角色列表（含 variable_map 与旁白兜底）并忽略过期搜索响应', async () => {
    let resolveFirst!: (r: Response) => void
    let listCall = 0
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url) => {
      if (url.startsWith('/api/current/texts/dialogue?')) {
        listCall++
        if (listCall === 1) {
          return new Promise<Response>(res => { resolveFirst = res }) as unknown as Response
        }
        return jsonResponse({
          rows: [{ id: 9, character: '', original_text: 'Fresh line', translated_text: '新台词' }],
          total: 1,
        })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      // 字符映射已加载
      const charCall = fetchMock.mock.calls.find(([u]) => String(u).includes('/characters'))
      expect(charCall).toBeTruthy()
      const page = wrapper.findComponent(TextsPage)
      expect(page.vm).toBeTruthy()

      // 通过搜索输入回车立即触发第二次请求，旧请求随后返回应被丢弃
      const searchInput = wrapper.get('.list-search input')
      await searchInput.setValue('Fresh')
      await searchInput.trigger('keydown', { key: 'Enter' })
      await flushPromises()

      expect(wrapper.text()).toContain('Fresh line')
      expect(wrapper.text()).toContain('旁白')

      resolveFirst(jsonResponse({
        rows: [{ id: 1, character: 'a', original_text: 'Stale line', translated_text: '过期台词' }],
        total: 1,
      }))
      await flushPromises()

      expect(wrapper.text()).toContain('Fresh line')
      expect(wrapper.text()).not.toContain('Stale line')
    } finally {
      wrapper.unmount()
    }
  })

  it('UI 模式加载失败提示错误，失败批次计数接口失败不阻断页面，搜索防抖 300ms 触发', async () => {
    vi.useFakeTimers()
    let listCall = 0
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url) => {
      if (url.startsWith('/api/current/texts/ui?')) {
        listCall++
        if (listCall === 1) {
          return jsonResponse({ error: { code: 'DB_ERR', message: '查询文本失败', detail: '' } }, 500)
        }
        return jsonResponse({ rows: [], total: 0 })
      }
      if (url.startsWith('/api/current/texts/ui/failed-batches/count')) {
        return jsonResponse({}, 500)
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('ui')
    try {
      expect(document.body.textContent).toContain('查询文本失败')

      const searchInput = wrapper.get('.list-search input')
      await searchInput.setValue('Menu')
      expect(listCall).toBe(1)

      vi.advanceTimersByTime(300)
      await flushPromises()
      expect(listCall).toBe(2)
      const secondUrl = String(fetchMock.mock.calls.filter(([u]) => String(u).startsWith('/api/current/texts/ui?'))[1][0])
      expect(secondUrl).toContain('search=Menu')
      expect(wrapper.text()).toContain('暂无文本')
    } finally {
      wrapper.unmount()
    }
  })

  it('切换状态筛选、排序与分页更新请求参数', async () => {
    const requestedUrls: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url) => {
      if (url.startsWith('/api/current/texts/dialogue?')) {
        requestedUrls.push(url)
        return jsonResponse({ rows: makeRows(), total: 120 })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      // 状态筛选
      const radioGroup = wrapper.get('.page-shell__head .page-toolbar + .page-filters').getComponent(NRadioGroup)
      radioGroup.vm.$emit('update:value', 'untranslated')
      await flushPromises()
      expect(requestedUrls.at(-1)).toContain('filter_mode=untranslated')
      expect(requestedUrls.at(-1)).toContain('page=0')

      // 服务端排序：升序 -> 降序 -> 取消
      const table = wrapper.findComponent(NDataTable)
      wrapper.findAllComponents(NCheckbox)[1].vm.$emit('update:checked', true)
      await flushPromises()
      expect(wrapper.text()).toContain('已选 1 条（跨页）')
      table.vm.$emit('update:sorter', { columnKey: 'original_text', order: 'ascend' })
      await flushPromises()
      expect(wrapper.text()).not.toContain('已选 1 条（跨页）')
      expect(requestedUrls.at(-1)).toContain('sort_by=original_text')
      expect(requestedUrls.at(-1)).toContain('sort_order=asc')

      table.vm.$emit('update:sorter', { columnKey: 'character', order: 'descend' })
      await flushPromises()
      expect(requestedUrls.at(-1)).toContain('sort_by=character')
      expect(requestedUrls.at(-1)).toContain('sort_order=desc')

      table.vm.$emit('update:sorter', null)
      await flushPromises()
      expect(requestedUrls.at(-1)).toContain('sort_by=')

      // 分页条切页和改每页大小
      const pager = wrapper.findComponent(Pager)
      pager.vm.$emit('update:page', 2)
      await flushPromises()
      expect(requestedUrls.at(-1)).toContain('page=1')

      wrapper.findAllComponents(NCheckbox)[1].vm.$emit('update:checked', true)
      await flushPromises()
      expect(wrapper.text()).toContain('已选 1 条（跨页）')
      pager.vm.$emit('update:pageSize', 100)
      await flushPromises()
      expect(wrapper.text()).not.toContain('已选 1 条（跨页）')
      expect(requestedUrls.at(-1)).toContain('page=0')
      expect(requestedUrls.at(-1)).toContain('size=100')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('TextsPage 编辑、单行翻译与行内菜单', () => {
  it('直接链接带搜索和页码时复核筛选外的草稿，原文变更只能对照复制', async () => {
    workspace.projectId = 'alpha'
    const row = { ...makeRows()[0], id:7, tl_language:'chinese', row_revision:3, source_version:'before' }
    sessionStorage.setItem('rt.draft.alpha.texts.ui', JSON.stringify({
      value:{edit:{row,text:'本机输入',cursor:2}},dirty:true,
    }))
    const urls: string[] = []
    const writes: string[] = []
    vi.spyOn(globalThis,'fetch').mockImplementation(defaultFetchHandler((url,init) => {
      if (init?.method === 'PATCH') writes.push(url)
      if (url.endsWith('?item_id=7')) return jsonResponse({rows:[
        {...row,original_text:'Different',translated_text:'新译文',source_version:'after',row_revision:4},
      ]})
      if (url.includes('/texts/ui?')) urls.push(url)
    }))
    const {wrapper,router} = await mountTextsPage('ui',{route:'/strings?search=Harbor&page=2'})
    const previous = Object.getOwnPropertyDescriptor(navigator,'clipboard')
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('denied'))
    Object.defineProperty(navigator,'clipboard',{value:{writeText},configurable:true})
    try {
      await flushPromises()
      expect(urls[0]).toContain('search=Harbor')
      expect(urls[0]).toContain('page=1')
      const modal = document.querySelector('.n-modal')!
      expect(modal.textContent).toContain('Different')
      expect(modal.textContent).toContain('新译文')
      expect(findButton('确认覆盖')).toBeUndefined()
      const field = modal.querySelector('textarea')!
      field.dispatchEvent(new FocusEvent('focus'))
      expect(field.selectionStart).toBe(2)
      field.value = '组合输入'
      field.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true}))
      await flushPromises()
      findButton('复制')!.click()
      await flushPromises()
      expect(writeText).toHaveBeenCalledWith('组合输入')
      findButton('复制')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('剪贴板不可用')
      await router.push('/strings?q=other&page=invalid')
      await flushPromises()
      expect(urls.at(-1)).toContain('page=0')
      expect(urls.at(-1)).toContain('search=other')
      expect(field.value).toBe('组合输入')
      expect(writes).toEqual([])
    } finally {
      wrapper.unmount()
      if (previous) Object.defineProperty(navigator,'clipboard',previous)
      else Reflect.deleteProperty(navigator,'clipboard')
    }
  })

  it.each(['missing','offline','stale'])('草稿行不在当前页时保留输入，忽略迟到的校验结果 %s', async outcome => {
    workspace.projectId = 'alpha'
    const row = { ...makeRows()[0],id:77,tl_language:'chinese',row_revision:1,source_version:'old' }
    sessionStorage.setItem('rt.draft.alpha.texts.ui', JSON.stringify({
      value:{edit:{row,text:'草稿保留',cursor:0}},dirty:true,
    }))
    let finish!: (r:Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    vi.spyOn(globalThis,'fetch').mockImplementation(defaultFetchHandler(url => {
      if (url.endsWith('?item_id=77')) return pending
    }))
    const {wrapper} = await mountTextsPage('ui')
    try {
      if (outcome === 'stale') findButton('取消')!.click()
      finish(outcome === 'offline' ? jsonResponse({error:{code:'OFFLINE',message:'校验离线'}},503)
        : jsonResponse({rows:outcome === 'missing' ? [] : [{...row,row_revision:2}]}))
      await flushPromises()
      if (outcome === 'stale') {
        expect(document.body.textContent).not.toContain('保存版本已变化')
        expect(sessionStorage.getItem('rt.draft.alpha.texts.ui')).not.toContain('草稿保留')
      } else {
        expect(document.querySelector('textarea')!.value).toBe('草稿保留')
        expect(document.body.textContent).toContain(outcome === 'missing' ? '选中条目已变化' : '校验离线')
      }
    } finally { wrapper.unmount() }
  })
  it('移交重挂载恢复筛选与草稿，版本冲突须明确比对后再提交', async () => {
    workspace.projectId = 'alpha'
    const row = { ...makeRows()[0], tl_language: '', row_revision: 1, source_version: 'source' }
    const writes: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.startsWith('/api/current/texts/ui?')) return jsonResponse({ rows: [row], total: 1 })
      if (init?.method === 'PATCH') {
        writes.push(JSON.parse(String(init.body)))
        if (writes.length === 1) {
          row.row_revision++
          row.translated_text = '另一个窗口'
          return jsonResponse({ error: { code: 'TEXT_CONFLICT', message: '冲突' } }, 409)
        }
        return jsonResponse({ ok: true })
      }
    }))
    const first = await mountTextsPage('ui')
    await first.wrapper.get('.list-search input').setValue('Hello')
    await first.wrapper.get('.list-search input').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    await first.wrapper.findAll('span').find(s => s.text() === '你好世界')!.trigger('click')
    await flushPromises()
    const field = document.querySelector('textarea')!
    field.value = '尚未保存'
    field.dispatchEvent(new Event('input', { bubbles: true }))
    first.wrapper.unmount()
    await flushPromises()
    workspace.projectId = 'beta'
    const second = await mountTextsPage('ui')
    expect(document.querySelector('textarea')).toBeNull()
    expect(second.wrapper.get<HTMLInputElement>('.list-search input').element.value).toBe('')
    second.wrapper.unmount()
    workspace.projectId = 'alpha'
    const { wrapper } = await mountTextsPage('ui')
    try {
      expect(wrapper.get<HTMLInputElement>('.list-search input').element.value).toBe('Hello')
      expect(document.querySelector('textarea')!.value).toBe('尚未保存')
      expect(writes).toEqual([])
      findButton('保存')!.click()
      await flushPromises()
      expect(writes).toEqual([{ translated_text: '尚未保存', expected_revision: 1,
        expected_translation: '你好世界', source_version: 'source', tl_language: '' }])
      expect(document.querySelector('textarea')!.value).toBe('尚未保存')
      expect(document.querySelector('.n-modal')!.textContent).toContain('另一个窗口')
      findButton('确认覆盖')!.click()
      await flushPromises()
      expect(writes[1]).toMatchObject({ expected_revision: 2, expected_translation: '另一个窗口' })
      expect(sessionStorage.getItem('rt.draft.alpha.texts.ui')).not.toContain('尚未保存')
    } finally { wrapper.unmount() }
  })

  it('切换项目后旧保存回调不关闭新编辑器或回写原列表', async () => {
    let finish!: (response: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((_, init) =>
      init?.method === 'PATCH' ? pending : undefined))
    const { wrapper, session } = await mountTextsPage('ui')
    try {
      await wrapper.findAll('span').find(s => s.text() === '你好世界')!.trigger('click')
      await flushPromises()
      findButton('保存')!.click()
      await flushPromises()
      session.currentProject = 'other'
      await flushPromises()
      expect(document.querySelector('textarea')).toBeNull()
      finish(jsonResponse({ ok: true }))
      await flushPromises()
      expect(document.body.textContent).not.toContain('译文已保存')
    } finally { wrapper.unmount() }
  })

  it('缓存页停用后旧保存成功不清除新草稿，移交时保留组合输入和光标', async () => {
    // jsdom 未实现 Naive UI 滚动条重新激活时调用的 Element.scrollTo。
    const scrollTo = Element.prototype.scrollTo
    Element.prototype.scrollTo = vi.fn()
    workspace.projectId = 'alpha'
    let finish!: (response: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((_, init) =>
      init?.method === 'PATCH' ? pending : undefined))
    const { wrapper, router } = await mountTextsPage('ui', { withKeepAlive: true })
    try {
      await wrapper.findAll('span').find(s => s.text() === '你好世界')!.trigger('click')
      await flushPromises()
      const first = document.querySelector('textarea')!
      first.value = '已提交'
      first.dispatchEvent(new Event('input', { bubbles: true }))
      await flushPromises()
      findButton('保存')!.click()
      await flushPromises()
      await router.push('/other')
      await flushPromises()
      expect(document.querySelector('textarea')).toBeNull()
      await router.push('/strings')
      await flushPromises()
      const restored = document.querySelector('textarea')!
      expect(restored.value).toBe('已提交')
      restored.value = '新的输入'
      restored.setSelectionRange(2, 2)
      restored.dispatchEvent(new InputEvent('input', { bubbles: true, isComposing: true }))
      flushDrafts()
      expect(hasDirtyDrafts()).toBe(true)
      finish(jsonResponse({ ok: true }))
      await flushPromises()
      expect(document.querySelector('textarea')!.value).toBe('新的输入')
      expect(JSON.parse(sessionStorage.getItem('rt.draft.alpha.texts.ui')!).value.edit)
        .toMatchObject({ text: '新的输入', cursor: 2 })
      findButton('取消')!.click()
      await flushPromises()
      expect(hasDirtyDrafts()).toBe(false)
    } finally {
      wrapper.unmount()
      Element.prototype.scrollTo = scrollTo
    }
  })

  it('批量清空绑定已看到的版本，全选后取消一条不改动其余票据', async () => {
    const writes: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.startsWith('/api/current/texts/ui?')) {
        return jsonResponse({ rows: makeRows().map(r => ({ ...r, edit_token: 'shown' + r.id })), total: 3 })
      }
      if (url.includes('/ids?')) return jsonResponse({ ids: [1, 2, 3], versions: { 1: 'changed', 2: 'b', 3: 'c' } })
      if (url.endsWith('/clear')) {
        writes.push(JSON.parse(String(init?.body)))
        return jsonResponse({ error: { code: 'TEXT_CONFLICT', message: '已变化' } }, 409)
      }
    }))
    const { wrapper } = await mountTextsPage('ui')
    try {
      wrapper.getComponent(NDataTable).getComponent(NDropdown).vm.$emit('select', 'filtered')
      await flushPromises()
      wrapper.findAllComponents(NCheckbox)[2].vm.$emit('update:checked', false)
      await flushPromises()
      findButton('清空所选译文')!.click()
      await flushPromises()
      document.querySelectorAll<HTMLButtonElement>('.n-popconfirm__action button')[1].click()
      await flushPromises()
      expect(writes).toEqual([{ ids: [1, 3], versions: { 1: 'shown1', 3: 'c' } }])
      expect(wrapper.text()).toContain('已选 2 条')
    } finally { wrapper.unmount() }
  })

  it('英文界面的旁白上下文区分未译前文与已译后文，不翻译游戏文本', async () => {
    await applyPreferences({ ui_locale: 'en' })
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url => {
      if (url === '/api/current/texts/dialogue/2/context?n=5') {
        return jsonResponse({
          before: [{ id: 1, character: 'Ada', original_text: '开始翻译', translated_text: '' }],
          after: [{ id: 3, character: '', original_text: 'The end', translated_text: '终章' }],
        })
      }
    }))
    const { wrapper, session } = await mountTextsPage('dialogue')
    try {
      expect(wrapper.text()).toContain('test 10 entries first')
      session.stats = {}
      await flushPromises()
      expect(wrapper.text()).not.toContain('test 10 entries first')
      expect(wrapper.text()).toContain('Dialogue translation')
      expect(wrapper.text()).toContain('Translation (click to edit)')
      const menu = wrapper.findAll('tbody tr')[1].getComponent(NDropdown)
      expect(menu.props('options')!.map(o => o.label)).toEqual(['Context', 'Language details / Correct source language'])
      menu.vm.$emit('select', 'context')
      await flushPromises()
      const modal = document.querySelector('.n-modal')!
      expect(modal.textContent).toContain('Context')
      expect(modal.textContent).toContain('Ada: 开始翻译')
      expect(Array.from(modal.querySelectorAll('.rt-primary'), el => el.textContent?.trim())).toEqual(['→ 终章'])
      await applyPreferences({ ui_locale: 'zh-Hans' })
      await flushPromises()
      expect(modal.textContent).toContain('上下文')
      expect(modal.querySelector('b')!.textContent).toBe('旁白: ' + makeRows()[1].original_text)
      expect(modal.textContent).toContain('旁白: The end')
      expect(fetchMock.mock.calls.filter(([url]) => String(url).includes('/context?'))).toHaveLength(1)
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('未翻译行从空草稿开始，⌘+Enter 连按两次只保存一次，并刷新英文界面', async () => {
    await applyPreferences({ ui_locale: 'en' })
    let finish!: (r: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    const rows = makeRows()
    const writes: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.startsWith('/api/current/texts/ui?')) return jsonResponse({ rows, total: rows.length })
      if (init?.method === 'PATCH') {
        writes.push([url, JSON.parse(String(init.body))])
        return pending
      }
    }))
    const { wrapper } = await mountTextsPage('ui')
    try {
      const row = wrapper.findAll('tbody tr')[1]
      await row.get('span.rt-t3').trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('Edit translation')
      const input = document.querySelector('textarea')!
      expect(input.value).toBe('')
      input.value = '手动输入'
      input.dispatchEvent(new Event('input', { bubbles: true }))
      await flushPromises()
      for (let i = 0; i < 2; i++) {
        input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', metaKey: true, bubbles: true }))
      }
      await flushPromises()
      expect(writes).toEqual([['/api/current/texts/ui/2', { translated_text: '手动输入' }]])
      rows[1].translated_text = '手动输入'
      finish(jsonResponse({ ok: true }))
      await flushPromises()
      expect(document.body.textContent).toContain('Translation saved')
      expect(wrapper.get('tbody').text()).toContain('手动输入')
    } finally {
      wrapper.unmount()
    }
  })

  it('点击译文弹出编辑窗，IME 回车不提交，Ctrl+Enter 保存成功，失败保留草稿', async () => {
    let failPatch = true
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/texts/dialogue/1' && init?.method === 'PATCH') {
        if (failPatch) {
          return jsonResponse({ error: { code: 'ERR', message: '写入失败', detail: '' } }, 500)
        }
        return jsonResponse({ ok: true })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      // 点击第 1 行译文打开编辑窗
      const cell = wrapper.findAll('span').find(el => el.text() === '你好世界')!
      await cell.trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('编辑译文')

      const textarea = document.body.querySelector('textarea') as HTMLTextAreaElement
      textarea.value = '新译文'
      textarea.dispatchEvent(new Event('input'))
      await flushPromises()

      // IME 组合期间 Ctrl+Enter 不保存
      textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', ctrlKey: true, isComposing: true, bubbles: true }))
      await flushPromises()
      expect(fetchMock.mock.calls.filter(([u]) => u === '/api/current/texts/dialogue/1')).toHaveLength(0)

      // 真实 Ctrl+Enter 保存失败 -> 弹窗保持打开并保留草稿
      textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', ctrlKey: true, bubbles: true }))
      await flushPromises()
      expect(document.body.textContent).toContain('写入失败')
      expect(document.body.textContent).toContain('编辑译文')
      expect((document.body.querySelector('textarea') as HTMLTextAreaElement).value).toBe('新译文')

      // 再次点击「保存」成功 -> 关闭并提示
      failPatch = false
      findButton('保存')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('译文已保存')
    } finally {
      wrapper.unmount()
    }
  })

  it('单行 AI 翻译成功刷新会话，失败提示错误；无模型时禁用按钮', async () => {
    let failTranslate = false
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/texts/dialogue/2/translate' && init?.method === 'POST') {
        if (failTranslate) {
          return jsonResponse({ error: { code: 'API_ERR', message: '配额不足', detail: '' } }, 429)
        }
        return jsonResponse({ translated_text: '长旁白译文' })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      const buttons = wrapper.findAll('tbody button').filter(b => b.text().trim() === 'AI翻译')
      expect(buttons).toHaveLength(2)

      await buttons[1].trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('长旁白译文')
      expect(fetchMock.mock.calls.some(([u]) => u === '/api/session')).toBe(true)

      failTranslate = true
      await buttons[1].trigger('click')
      await flushPromises()
      expect(document.body.textContent).toContain('配额不足')
    } finally {
      wrapper.unmount()
    }

    const noModel = await mountTextsPage('dialogue', { hasTranslator: false })
    try {
      const btn = noModel.wrapper.findAll('tbody button').find(b => b.text().trim() === 'AI翻译')!
      expect(btn.attributes('disabled')).toBeDefined()
    } finally {
      noModel.wrapper.unmount()
    }
  })

  it('行内更多菜单支持查看上下文、语言详情弹窗与确认清空译文', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/texts/dialogue/1/context?n=5') {
        return jsonResponse({
          before: [{ id: 0, character: '', original_text: 'Prev', translated_text: '前文' }],
          after: [{ id: 2, character: 'b', original_text: 'Next', translated_text: '' }],
        })
      }
      if (url === '/api/current/texts/dialogue/1' && init?.method === 'PATCH') {
        return jsonResponse({ ok: true })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      // 找到第一行操作列的 NDropdown
      const rowDropdowns = wrapper.findAll('tbody').map(t => t.findAllComponents(NDropdown))[0]
      // 打开上下文
      rowDropdowns[0].vm.$emit('select', 'context')
      await flushPromises()
      expect(document.body.textContent).toContain('Prev')
      expect(document.body.textContent).toContain('→ 前文')
      expect(document.body.textContent).toContain('Next')
      // 关闭上下文弹窗
      const closeIcons = document.body.querySelectorAll('.n-base-close')
      ;(closeIcons[closeIcons.length - 1] as HTMLElement)?.click()
      await flushPromises()

      // 打开语言详情弹窗并触发 changed
      rowDropdowns[0].vm.$emit('select', 'language')
      await flushPromises()
      expect(document.body.textContent).toContain('本行语言详情')
      const langChanged = document.body.querySelector('[data-test="lang-changed"]') as HTMLButtonElement
      langChanged.click()
      await flushPromises()
      const langClose = document.body.querySelectorAll('.n-base-close')
      ;(langClose[langClose.length - 1] as HTMLElement)?.click()
      await flushPromises()

      // 清空译文 -> 确认框点击「清空」
      rowDropdowns[0].vm.$emit('select', 'clear')
      await flushPromises()
      expect(document.body.textContent).toContain('确定清空')
      findButton('清空')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/1',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ translated_text: '' }),
        }),
      )
      expect(document.body.textContent).toContain('译文已清空')
    } finally {
      wrapper.unmount()
    }
  })

  it('查看上下文失败与清空译文失败均提示错误', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.includes('/context?n=5')) {
        return jsonResponse({ error: { code: 'ERR', message: '无法读取上下文', detail: '' } }, 500)
      }
      if (url === '/api/current/texts/dialogue/1' && init?.method === 'PATCH') {
        return jsonResponse({ error: { code: 'ERR', message: '清空失败', detail: '' } }, 500)
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue')
    try {
      const dd = wrapper.findAll('tbody')[0].findAllComponents(NDropdown)[0]
      dd.vm.$emit('select', 'context')
      await flushPromises()
      expect(document.body.textContent).toContain('无法读取上下文')

      dd.vm.$emit('select', 'clear')
      await flushPromises()
      findButton('清空')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('清空失败')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('TextsPage 多选与 keep-alive 路由联动', () => {
  it('深链接加载后立即选择不受旧搜索定时器影响，缓存页重新激活可接收新链接', async () => {
    vi.useFakeTimers()
    const fetcher = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router } = await mountTextsPage('ui', { route: '/strings?q=A', withKeepAlive: true })
    const scrollTo = Element.prototype.scrollTo
    Element.prototype.scrollTo = vi.fn()
    try {
      await wrapper.get('tbody .n-checkbox').trigger('click')
      await vi.advanceTimersByTimeAsync(350)
      expect(wrapper.get('.selection-count').text()).toContain('已选 1 条')
      expect(fetcher.mock.calls.filter(([url]) => String(url).includes('/texts/ui?'))).toHaveLength(1)
      await router.push('/other')
      await flushPromises()
      await router.push('/strings?search=B&page=3')
      await flushPromises()
      expect(wrapper.get<HTMLInputElement>('.list-search input').element.value).toBe('B')
      expect(wrapper.get('.selection-count').text()).toBe('')
      expect(router.currentRoute.value.fullPath).toBe('/strings')
    } finally {
      wrapper.unmount()
      Element.prototype.scrollTo = scrollTo
    }
  })

  it.each([
    ['ui', '/strings', 'search'],
    ['dialogue', '/dialogue', 'q'],
  ] as const)('%s 移窗时不能用已消费的链接覆盖新筛选和跨页选择', async (kind, path, key) => {
    workspace.projectId = 'alpha'
    const draft = 'rt.draft.alpha.texts.' + kind
    const urls: string[] = []
    const versions = { 1: 'first', 99: 'another-page' }
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url => {
      if (url.includes('/ids?')) return jsonResponse({ ids: [1, 99], versions })
      if (url.includes('/texts/' + kind + '?')) urls.push(url)
    }))
    const link = path + '?' + key + '=A&page=2&keep=yes#row'
    let page = await mountTextsPage(kind, { route: link, withKeepAlive: true })
    try {
      expect(urls[0]).toContain('page=1')
      expect(urls[0]).toContain('search=A')
      const input = page.wrapper.get('.list-search input')
      await input.setValue('B')
      await input.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      page.wrapper.findComponent(NDataTable).findComponent(NDropdown).vm.$emit('select', 'filtered')
      await flushPromises()
      expect(page.wrapper.get('.selection-count').text()).toContain('已选 2 条')
      const savedPath = page.router.currentRoute.value.fullPath
      page.wrapper.unmount()
      expect(JSON.parse(sessionStorage.getItem(draft + '.selection')!).value).toEqual(versions)
      urls.length = 0
      page = await mountTextsPage(kind, { route: savedPath, withKeepAlive: true })
      expect(urls[0]).toContain('search=B')
      expect(page.wrapper.get('.selection-count').text()).toContain('已选 2 条')
      flushDrafts()
      expect(JSON.parse(sessionStorage.getItem(draft + '.selection')!).value).toEqual(versions)
      expect(savedPath).toBe(path + '?keep=yes#row')
      await page.router.push(link)
      await flushPromises()
      expect(urls.at(-1)).toContain('search=A')
      expect(page.wrapper.get('.selection-count').text()).toBe('')
      flushDrafts()
      expect(JSON.parse(sessionStorage.getItem(draft + '.selection')!).value).toEqual({})
    } finally {
      page.wrapper.unmount()
      sessionStorage.removeItem(draft)
      sessionStorage.removeItem(draft + '.selection')
    }
  })

  it('无模型时翻译选中跳转配置，不创建付费任务', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router } = await mountTextsPage('ui', { hasTranslator: false })
    try {
      await wrapper.get('tbody .n-checkbox').trigger('click')
      findButton('翻译选中（1）')!.click()
      await flushPromises()
      expect(router.currentRoute.value.fullPath).toBe('/settings?new=1')
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('重复确认只提交一次，启动失败保留选区，切换项目后丢弃原选区', async () => {
    let finish!: (res: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    const submit = vi.fn(() => pending)
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url =>
      url.endsWith('/translate-selected') ? submit() : undefined))
    const { wrapper, session } = await mountTextsPage('dialogue')
    try {
      await wrapper.get('thead .n-checkbox').trigger('click')
      findButton('翻译选中（2）')!.click()
      await flushPromises()
      const start = findButton('开始翻译')!
      start.click()
      start.click()
      await flushPromises()
      expect(submit).toHaveBeenCalledTimes(1)
      finish(jsonResponse({ error: { code: 'JOB_ACTIVE', message: '任务仍在运行' } }, 409))
      await flushPromises()
      expect(document.body.textContent).toContain('任务仍在运行')
      expect(findButton('翻译选中（2）')!.disabled).toBe(false)
      session.currentProject = 'other'
      await flushPromises()
      expect(findButton('翻译选中（2）')).toBeUndefined()
      expect(submit).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  it.each(['ui', 'dialogue'] as const)('%s 跨页勾选后确认翻译只提交选中 ID，保留已有译文', async kind => {
    const posts: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.includes('/ids?')) return jsonResponse({ ids: [1, 2, 99] })
      if (init?.method === 'POST') {
        posts.push([url, JSON.parse(String(init.body))])
        return jsonResponse({ job_id: null })
      }
    }))
    const { wrapper } = await mountTextsPage(kind)
    try {
      const dropdown = wrapper.findComponent(NDataTable).findComponent(NDropdown)
      dropdown.vm.$emit('select', 'filtered')
      await flushPromises()
      wrapper.findAllComponents(NCheckbox)[1].vm.$emit('update:checked', false)
      await flushPromises()
      expect(wrapper.get('.selection-count').text()).toContain('已选 2 条（跨页）')
      expect(wrapper.get('.page-toolbar__actions').text()).toContain('翻译选中（2）')
      findButton('翻译选中（2）')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('保留已有译文')
      expect(posts).toEqual([])
      findButton('开始翻译')!.click()
      await flushPromises()
      expect(posts).toEqual([[`/api/current/texts/${kind}/translate-selected`, { project: 'demo', ids: [2, 99] }]])
      expect(document.body.textContent).toContain('选中项中没有待翻译的内容')
    } finally {
      wrapper.unmount()
    }
  })

  it('支持单行勾选、本页全选、全选筛选结果、Esc 清除与批量清空所选译文', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url.startsWith('/api/current/texts/dialogue/ids?')) {
        return jsonResponse({ ids: [1, 2, 99] })
      }
      if (url === '/api/current/texts/dialogue/clear' && init?.method === 'POST') {
        return jsonResponse({ cleared: 3 })
      }
      return undefined
    }))

    const { wrapper } = await mountTextsPage('dialogue', { withKeepAlive: true })
    try {
      // 勾选第一行 -> 进入选区态，隐藏行内按钮
      const checkboxes = wrapper.findAllComponents(NCheckbox)
      // checkboxes[0] 是表头全选，[1] 是第一行
      checkboxes[1].vm.$emit('update:checked', true)
      await flushPromises()
      expect(wrapper.text()).toContain('已选 1 条（跨页）')
      expect(wrapper.findAll('tbody button').filter(b => b.text().trim() === 'AI翻译')).toHaveLength(0)

      // 编辑弹窗打开时按 Esc 不得清除选区
      await wrapper.findAll('span').find(el => el.text() === '你好世界')!.trigger('click')
      await flushPromises()
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await flushPromises()
      expect(wrapper.text()).toContain('已选 1 条（跨页）')
      findButton('取消')!.click()
      await flushPromises()

      // 无弹窗时 Esc 清除选区
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await flushPromises()
      expect(wrapper.text()).not.toContain('已选 1 条（跨页）')

      // 表头下拉选择「全选筛选结果」（按 options 精准定位，直接触发 onSelect）
      const headerDropdown = wrapper.findComponent(NDataTable).findAllComponents(NDropdown)
        .find(d => (d.props('options') as Array<{ key?: string }> | undefined)?.some(o => o.key === 'filtered'))!
      ;(headerDropdown.props('onSelect') as (key: string) => void)('filtered')
      await flushPromises()
      await flushPromises()
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes('/ids?'))).toBe(true)
      await vi.waitFor(() => expect(wrapper.text()).toContain('已选 3 条（跨页）'))
      expect(document.body.textContent).toContain('已选中 3 条')

      // 批量清空所选译文
      findButton('清空所选译文')!.click()
      await flushPromises()
      const confirmBtn = Array.from(document.body.querySelectorAll('.n-popconfirm__action button'))
        .pop() as HTMLButtonElement
      confirmBtn.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/clear',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ids: [1, 2, 99] }),
        }),
      )
      expect(document.body.textContent).toContain('已清空 3 条译文')

      // 表头下拉本页全选 & 清除
      ;(headerDropdown.props('onSelect') as (key: string) => void)('page')
      await flushPromises()
      expect(wrapper.text()).toContain('已选 2 条（跨页）')
      ;(headerDropdown.props('onSelect') as (key: string) => void)('clear')
      await flushPromises()
      expect(wrapper.text()).not.toContain('已选 2 条（跨页）')
    } finally {
      wrapper.unmount()
    }
  })

  it('带 review=risk 路由进入字符串页自动打开内嵌文本审查并清理 query，失活后关闭', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router } = await mountTextsPage('ui', {
      route: '/strings?review=risk',
      withKeepAlive: true,
    })
    try {
      const embedded = wrapper.find('[data-test="embedded-workspace"]')
      expect(embedded.exists()).toBe(true)
      expect(embedded.attributes('data-tab')).toBe('risk')
      expect(router.currentRoute.value.fullPath).toBe('/strings')

      // 切走失活后关闭内嵌审查弹窗
      await router.push('/other')
      await flushPromises()
      expect(wrapper.find('[data-test="embedded-workspace"]').exists()).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })
})

it.each(['filter', 'manual', 'escape'])('全选请求进行中 %s 改变后不允许旧结果覆盖当前选区', async action => {
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url =>
    url.includes('/dialogue/ids?') ? pending : undefined))
  const { wrapper } = await mountTextsPage('dialogue')
  try {
    const menu = wrapper.getComponent(NDataTable).findAllComponents(NDropdown)
      .find(d => (d.props('options') as Array<{ key: string }>).some(o => o.key === 'filtered'))!
    menu.vm.$emit('select', 'filtered')
    if (action === 'filter') {
      await wrapper.get('.list-search input').setValue('different')
      await wrapper.get('.list-search input').trigger('keydown', { key: 'Enter' })
    } else if (action === 'escape') {
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    } else {
      wrapper.findAllComponents(NCheckbox)[1].vm.$emit('update:checked', true)
    }
    await flushPromises()
    finish(jsonResponse({ ids: [1, 2, 99] }))
    await flushPromises()
    expect(wrapper.text()).not.toContain('已选 3 条')
    expect(wrapper.text().includes('已选 1 条')).toBe(action === 'manual')
    expect(document.body.textContent).not.toContain('已选中 3 条')
  } finally {
    wrapper.unmount()
  }
})

it('清空只发送确认时的选区，返回时保留之后手选的另一行', async () => {
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url =>
    url.endsWith('/dialogue/clear') ? pending : undefined))
  const { wrapper } = await mountTextsPage('dialogue')
  try {
    const check = async (row: number, value: boolean) => {
      wrapper.findAllComponents(NCheckbox)[row].vm.$emit('update:checked', value)
      await flushPromises()
    }
    await check(0, true)
    await check(0, false)
    expect(wrapper.text()).not.toContain('已选 2 条')
    await check(1, true)
    findButton('清空所选译文')!.click()
    await flushPromises()
    const buttons = document.body.querySelectorAll<HTMLButtonElement>('.n-popconfirm__action button')
    buttons[buttons.length - 1].click()
    await flushPromises()
    expect(fetchMock).toHaveBeenCalledWith('/api/current/texts/dialogue/clear',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ ids: [1] }) }))
    await check(1, false)
    await check(2, true)
    finish(jsonResponse({ cleared: 1 }))
    await flushPromises()
    expect(wrapper.text()).toContain('已选 1 条')
    expect(wrapper.findAllComponents(NCheckbox)[2].props('checked')).toBe(true)
  } finally {
    wrapper.unmount()
  }
})

it.each([false, true])('全选请求返回错误时只显示当前操作的失败提示，旧请求已失效 %s', async obsolete => {
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler(url =>
    url.includes('/dialogue/ids?') ? pending : undefined))
  const { wrapper } = await mountTextsPage('dialogue')
  try {
    const menu = wrapper.getComponent(NDataTable).findAllComponents(NDropdown)
      .find(d => (d.props('options') as Array<{ key: string }>).some(o => o.key === 'filtered'))!
    menu.vm.$emit('select', 'filtered')
    if (obsolete) wrapper.findAllComponents(NCheckbox)[2].vm.$emit('update:checked', true)
    finish(jsonResponse({ error: { code: 'BUSY', message: '选区读取失败' } }, 409))
    await flushPromises()
    expect(document.body.textContent?.includes('选区读取失败')).toBe(!obsolete)
    expect(wrapper.text().includes('已选 1 条')).toBe(obsolete)
  } finally {
    wrapper.unmount()
  }
})

it.each([
  { kind: 'ui' as const, locale: 'zh-Hans' as const, expected: '已选 1 条（跨页）' },
  { kind: 'dialogue' as const, locale: 'zh-Hans' as const, expected: '已选 1 条（跨页）' },
  { kind: 'ui' as const, locale: 'en' as const, expected: 'Entries selected (all pages): 1' },
  { kind: 'dialogue' as const, locale: 'en' as const, expected: 'Entries selected (all pages): 1' },
])('$kind ($locale) 勾选与取消保持工具栏槽位常驻，动态按钮共享同一网格槽位', async ({ kind, locale, expected }) => {
  await applyPreferences({ ui_locale: locale })
  vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
  const { wrapper } = await mountTextsPage(kind)
  try {
    const metaSlot = wrapper.get('.selection-count')
    const announcement = wrapper.get('.selection-announcement[role=status]')
    expect(announcement.element.closest('[inert]')).toBeNull()
    const stack = wrapper.get('.page-toolbar__actions .toolbar-actions-stack')
    const [selectedGroup, defaultGroup] = stack.findAll('.toolbar-actions-group')

    expect(metaSlot.text().trim()).toBe('')
    expect(announcement.text()).toBe('')
    expect(selectedGroup.attributes('aria-hidden')).toBe('true')
    expect(selectedGroup.attributes('inert')).toBeDefined()
    expect(defaultGroup.attributes('aria-hidden')).toBeUndefined()
    expect(defaultGroup.attributes('inert')).toBeUndefined()

    wrapper.findAllComponents(NCheckbox)[1].vm.$emit('update:checked', true)
    await flushPromises()

    expect(wrapper.get('.selection-count').element).toBe(metaSlot.element)
    expect(metaSlot.text()).toContain(expected)
    expect(announcement.text()).toBe(expected)
    expect(selectedGroup.attributes('aria-hidden')).toBeUndefined()
    expect(selectedGroup.attributes('inert')).toBeUndefined()
    expect(defaultGroup.attributes('aria-hidden')).toBe('true')
    expect(defaultGroup.attributes('inert')).toBeDefined()

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()

    expect(metaSlot.text().trim()).toBe('')
    expect(announcement.text()).toBe('')
    expect(selectedGroup.attributes('aria-hidden')).toBe('true')
    expect(selectedGroup.attributes('inert')).toBeDefined()
    expect(defaultGroup.attributes('aria-hidden')).toBeUndefined()
    expect(defaultGroup.attributes('inert')).toBeUndefined()
  } finally {
    wrapper.unmount()
  }
})
