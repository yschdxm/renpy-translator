import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import {
  NConfigProvider, NDialogProvider, NDropdown, NInputNumber, NMessageProvider, NSelect, NSwitch,
} from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import TextsPage from '../src/pages/TextsPage.vue'
import { applyPreferences, tr } from '../src/i18n'
import { useJobsStore } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'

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
    template: '<div data-test="embedded-workspace" />',
  }),
}))

vi.mock('../src/components/ProjectLanguagePanel.vue', () => ({
  default: defineComponent({
    name: 'ProjectLanguagePanel',
    template: '<div />',
  }),
}))

vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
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
      if (init?.method === 'PUT') {
        const body = JSON.parse(String(init.body))
        return jsonResponse({
          preset: body.preset ?? 'custom',
          flags: {
            term_extract: true, glossary: true, names: true, style_guide: true,
            character_profile: 'full', context: true,
            ...(body.flags ?? {}),
          },
          context_lines: body.context_lines ?? 3,
        })
      }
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
      return jsonResponse({
        rows: [{ id: 1, character: 'a', original_text: 'Hello', translated_text: '你好' }],
        total: 1,
      })
    }
    if (url === '/api/bootstrap') {
      return jsonResponse({
        current_project: 'demo',
        has_translator: true,
        stats: { dialogue: { total: 1, translated: 0, untranslated: 1 } },
        project_version: '1',
        project_update_needed: false,
      })
    }
    return jsonResponse({})
  }
}

async function mountPage(contentType: 'ui' | 'dialogue', hasTranslator = true) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  const jobs = useJobsStore()
  session.currentProject = 'demo'
  session.hasTranslator = hasTranslator
  session.stats = {
    dialogue: { total: 1, translated: 0, untranslated: 1 },
    ui: { total: 1, translated: 0, untranslated: 1 },
  }

  const EmptyPage = defineComponent({ template: '<div />' })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/strings', component: EmptyPage },
      { path: '/dialogue', component: EmptyPage },
      { path: '/settings', component: EmptyPage },
      { path: '/export', component: EmptyPage },
    ],
  })
  await router.push(contentType === 'dialogue' ? '/dialogue' : '/strings')
  await router.isReady()

  const wrapper = mount(defineComponent({
    setup() {
      return () => h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(NDialogProvider, null, () => h(TextsPage, { contentType }))))
    },
  }), {
    attachTo: document.body,
    global: { plugins: [pinia, router] },
  })
  await flushPromises()
  return { wrapper, router, session, jobs }
}

function findLastButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.body.querySelectorAll('button'))
    .filter(el => el.textContent?.trim() === text)
    .pop() as HTMLButtonElement | undefined
}

function stubSucceededJob(jobs: ReturnType<typeof useJobsStore>, jobId: string) {
  return vi.spyOn(jobs, 'track').mockImplementation((id: string) => {
    if (id === jobId) {
      jobs.jobs.set(id, {
        id, kind: 'texts.translate', label: '翻译任务',
        status: 'succeeded', progress: 1, message: '', error: '',
        result: null, startedAt: 0,
      } as never)
    }
  })
}

afterEach(() => {
  applyPreferences({ ui_locale: 'zh-Hans' })
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('TextsPage 翻译门禁、模式与微调', () => {
  it('英文字符串页微调兼容缺少参考行数的旧响应，保留默认值并跳过无效修改', async () => {
    await applyPreferences({ ui_locale: 'en' })
    const writes: unknown[] = []
    const flags = {
      glossary: true, term_extract: true, style_guide: true, names: true,
      character_profile: 'full', context: true,
    }
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url !== '/api/current/translate-options') return
      if (init?.method !== 'PUT') return jsonResponse({ preset: 'deep', flags })
      const body = JSON.parse(String(init.body))
      writes.push(body)
      return jsonResponse({ preset: body.preset ?? 'custom', flags: { ...flags, ...body.flags } })
    }))
    const { wrapper } = await mountPage('ui')
    try {
      expect(wrapper.text()).toContain('String translation')
      expect(wrapper.get('.list-search input').attributes('placeholder')).toBe('Search source or translation as you type')
      findLastButton('Fine-tune')!.click()
      await flushPromises()
      for (const label of ['Reference text count', 'Entries per batch', 'Auto-adjust', 'Character traits']) {
        expect(wrapper.text()).toContain(label)
      }
      const lines = wrapper.getComponent(NInputNumber)
      expect(lines.props('value')).toBe(3)
      lines.vm.$emit('update:value', null)
      lines.vm.$emit('update:value', 3)
      await flushPromises()
      expect(writes).toEqual([])

      const preset = wrapper.getComponent(NSelect)
      preset.vm.$emit('update:value', 'light')
      await flushPromises()
      expect(preset.props('value')).toBe('light')
      expect(lines.props('value')).toBe(3)
      const profile = wrapper.findAllComponents(NSelect).find(c => c.props('value') === 'full')!
      profile.vm.$emit('update:value', 'advice_only')
      await flushPromises()
      expect(profile.text()).toContain('Translation tips only')
      expect(preset.text()).toContain('Custom')
      preset.vm.$emit('update:value', 'custom')
      await wrapper.findAllComponents(NSwitch).at(-1)!.trigger('click')
      await flushPromises()
      expect(lines.props('disabled')).toBe(true)
      expect(lines.props('value')).toBe(3)
      expect(writes).toEqual([
        { preset: 'light' }, { flags: { character_profile: 'advice_only' } }, { flags: { context: false } },
      ])
      findLastButton('Hide adjustments')!.click()
      await flushPromises()
      expect(wrapper.findComponent(NInputNumber).exists()).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('开关请求未返回时不重复保存，失败后重新加载服务端配置并允许重试', async () => {
    let finish!: (r: Response) => void
    const pending = new Promise<Response>(resolve => { finish = resolve })
    const writes: unknown[] = []
    let reads = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url !== '/api/current/translate-options') return
      if (init?.method !== 'PUT') {
        reads++
        return
      }
      writes.push(JSON.parse(String(init.body)))
      if (writes.length === 1) return pending
    }))
    const { wrapper } = await mountPage('dialogue')
    try {
      findLastButton('微调')!.click()
      await flushPromises()
      const [terms, glossary] = wrapper.findAllComponents(NSwitch)
      const lines = wrapper.getComponent(NInputNumber)
      const preset = wrapper.getComponent(NSelect)
      // 在 Vue 把禁用状态渲染到控件前连续操作。
      terms.element.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      glossary.element.dispatchEvent(new MouseEvent('click', { bubbles: true }))
      lines.vm.$emit('update:value', 9)
      preset.vm.$emit('update:value', 'bulk')
      await flushPromises()
      expect(writes).toEqual([{ flags: { term_extract: false } }])
      expect(lines.props('disabled')).toBe(true)
      expect(preset.props('disabled')).toBe(true)
      finish(jsonResponse({ error: { code: 'SAVE_FAILED', message: '开关保存失败' } }, 500))
      await flushPromises()
      expect(document.body.textContent).toContain('开关保存失败')
      expect(reads).toBe(2)
      expect(terms.props('value')).toBe(true)
      expect(lines.props('value')).toBe(3)
      expect(preset.props('disabled')).toBe(false)
      await glossary.trigger('click')
      await flushPromises()
      expect(writes).toEqual([{ flags: { term_extract: false } }, { flags: { glossary: false } }])
      expect(glossary.props('value')).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it.each(['selected', 'role'])('确认 %s 翻译前模型已移除，跳转设置且不启动任务', async scope => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router, session, jobs } = await mountPage('dialogue')
    const track = vi.spyOn(jobs, 'track')
    try {
      if (scope === 'selected') {
        await wrapper.get('tbody .n-checkbox').trigger('click')
        findLastButton('翻译选中（1）')!.click()
        await flushPromises()
        expect(document.body.textContent).toContain('保留已有译文')
      } else {
        wrapper.getComponent(NDropdown).vm.$emit('select', 'role')
        await flushPromises()
        expect(findLastButton('开始翻译')!.disabled).toBe(true)
        const picker = wrapper.findAllComponents(NSelect).find(c => c.props('placeholder') === '选择角色')!
        picker.vm.$emit('update:value', 'a')
        await flushPromises()
      }
      session.hasTranslator = false
      await flushPromises()
      const confirm = findLastButton('开始翻译')!
      expect(confirm.closest('.n-modal')).not.toBeNull()
      confirm.click()
      await flushPromises()
      expect(router.currentRoute.value.fullPath).toBe('/settings?new=1')
      expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toEqual([])
      expect(track).not.toHaveBeenCalled()
    } finally {
      wrapper.unmount()
    }
  })

  it.each(['all', 'filtered'])('英文 %s 翻译确认显示请求范围，取消不发请求', async scope => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper } = await mountPage('dialogue')
    try {
      await applyPreferences({ ui_locale: 'en' })
      wrapper.getComponent(NDropdown).vm.$emit('select', scope)
      await flushPromises()
      const dialog = document.querySelector('.n-dialog')!
      expect(dialog.textContent).toContain(tr(scope === 'all' ? '全部翻译' : '翻译当前筛选'))
      expect(dialog.textContent).not.toMatch(/[一-鿿]/)
      if (scope === 'all') expect(dialog.textContent).toContain('may still incur charges')
      findLastButton('Cancel')!.click()
      await flushPromises()
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it.each(['page', 'filtered', 'all', 'row'])('模型失效后仍在屏幕上的 %s 操作不能发起付费请求', async scope => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router, session } = await mountPage('dialogue')
    try {
      const menu = wrapper.getComponent(NDropdown)
      const row = findLastButton('AI翻译')!
      expect(row.disabled).toBe(false)
      session.hasTranslator = false
      if (scope === 'row') row.click()
      else menu.vm.$emit('select', scope)
      await flushPromises()
      expect(router.currentRoute.value.fullPath).toBe('/settings?new=1')
      expect(document.querySelector('.n-dialog')).toBeNull()
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('未配置模型时点击开始翻译跳转设置页且不发翻译请求', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler())
    const { wrapper, router } = await mountPage('dialogue', false)
    try {
      findLastButton('开始翻译')!.click()
      await flushPromises()
      expect(router.currentRoute.value.fullPath).toBe('/settings?new=1')
      expect(fetchMock.mock.calls.some(([u]) => {
        const s = String(u)
        return s.includes('/translate-all') || s.includes('/translate-page') || s.endsWith('/translate')
      })).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('切换翻译模式与展开微调面板，支持开关与参考台词数修改及失败回滚', async () => {
    let failContextLines = true
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/translate-options' && init?.method === 'PUT') {
        const body = JSON.parse(String(init.body))
        if (body.context_lines !== undefined && failContextLines) {
          return jsonResponse({ error: { code: 'ERR', message: '保存选项失败', detail: '' } }, 500)
        }
      }
      return undefined
    }))

    const { wrapper } = await mountPage('dialogue')
    try {
      // 切换模式到轻量
      const presetSelect = wrapper.findComponent(NSelect)
      presetSelect.vm.$emit('update:value', 'light')
      await flushPromises()
      expect(document.body.textContent).toContain('翻译模式：轻量')

      // 展开微调面板
      findLastButton('微调')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('参考台词数')

      // 切换术语提取开关
      const switches = wrapper.findAllComponents(NSwitch)
      switches[0].vm.$emit('update:value', false)
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/translate-options',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ flags: { term_extract: false } }),
        }),
      )

      // 修改参考台词数失败应提示错误并回滚
      const inputNumber = wrapper.findComponent(NInputNumber)
      inputNumber.vm.$emit('update:value', 8)
      await flushPromises()
      expect(document.body.textContent).toContain('保存选项失败')
      expect(inputNumber.props('value')).toBe(3)

      // 再次修改成功
      failContextLines = false
      inputNumber.vm.$emit('update:value', 5)
      await flushPromises()
      expect(inputNumber.props('value')).toBe(5)
    } finally {
      wrapper.unmount()
    }
  })
})

describe('TextsPage 批量翻译、查找替换、风格指南与导航', () => {
  it('翻译全部/当前筛选/指定角色/本页菜单行为正确，存在失败批次时自动打开核验框', async () => {
    let failedCount = 0
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/texts/dialogue/failed-batches/count') {
        return jsonResponse({ count: failedCount })
      }
      if (url.startsWith('/api/current/texts/dialogue/failed-batches?')) {
        return jsonResponse({ count: 1, items: [{ batch_id: 1, id: 1, character: 'a', original_text: 'Hi', reason: 'miss', rejected: '', created_at: '' }] })
      }
      if (url === '/api/current/texts/dialogue/translate-all' && init?.method === 'POST') {
        failedCount = 1
        return jsonResponse({ job_id: 'job-all' })
      }
      if (url === '/api/current/texts/dialogue/translate-page' && init?.method === 'POST') {
        return jsonResponse({ job_id: null, message: '本页已全部译完' })
      }
      return undefined
    }))

    const { wrapper, jobs } = await mountPage('dialogue')
    stubSucceededJob(jobs, 'job-all')
    try {
      // The job progress control replaces the menu during submission.
      const translateDd = () => wrapper.findAllComponents(NDropdown)[0]

      // 本页翻译返回 job_id=null -> info 提示
      translateDd().vm.$emit('select', 'page')
      await flushPromises()
      expect(document.body.textContent).toContain('本页已全部译完')

      // 全部翻译 -> 确认框点「开始翻译」 -> 终态有失败批次自动打开 FailedBatchesDialog
      translateDd().vm.$emit('select', 'all')
      await flushPromises()
      expect(document.body.textContent).toContain('全部翻译')
      findLastButton('开始翻译')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('翻译失败的条目')

      // 关掉失败批次弹窗
      const closeBtn = document.body.querySelectorAll('.n-base-close')
      ;(closeBtn[closeBtn.length - 1] as HTMLElement)?.click()
      await flushPromises()

      // 角色说明只在选择角色时出现，避免常驻说明将表格额外下推。
      expect(wrapper.text()).not.toContain('人名和角色分析可逐步补充')
      translateDd().vm.$emit('select', 'role')
      await flushPromises()
      expect(document.body.textContent).toContain('翻译指定角色')
      expect(document.body.textContent).toContain('人名和角色分析可逐步补充')
      const modalSelect = wrapper.findAllComponents(NSelect)
        .find(s => s.props('placeholder') === '选择角色')!
      modalSelect.vm.$emit('update:value', 'a')
      await flushPromises()
      findLastButton('开始翻译')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/translate-all',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ character: 'a' }),
        }),
      )

      // 翻译当前筛选
      translateDd().vm.$emit('select', 'filtered')
      await flushPromises()
      expect(document.body.textContent).toContain('翻译当前筛选')
      findLastButton('开始翻译')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/dialogue/translate-all',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ filter_mode: 'all', search: '', character: '' }),
        }),
      )
    } finally {
      wrapper.unmount()
    }
  })

  it('风格指南支持打开、AI 生成（含失败）与保存', async () => {
    let failGen = true
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/style-guide' && init?.method === 'GET') {
        return jsonResponse({ style_guide: '旧风格', revision: 7 })
      }
      if (url === '/api/current/style-guide/generate' && init?.method === 'POST') {
        if (failGen) {
          return jsonResponse({ error: { code: 'ERR', message: '生成失败', detail: '' } }, 500)
        }
        return jsonResponse({ style_guide: '轻小说风格' })
      }
      if (url === '/api/current/style-guide' && init?.method === 'PUT') {
        return jsonResponse({ ok: true })
      }
      return undefined
    }))

    const { wrapper } = await mountPage('dialogue')
    try {
      const moreDd = wrapper.findAllComponents(NDropdown)[3]
      moreDd.vm.$emit('select', 'style')
      await flushPromises()
      expect(document.body.textContent).toContain('翻译风格指南')

      // AI 生成失败
      findLastButton('AI 生成')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('生成失败')

      // AI 生成成功并保存
      failGen = false
      findLastButton('AI 生成')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('风格指南已生成')

      findLastButton('保存')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/style-guide',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ style_guide: '轻小说风格', expected_revision: 7 }),
        }),
      )
      expect(document.body.textContent).toContain('风格指南已保存')
    } finally {
      wrapper.unmount()
    }
  })

  it('查找并替换译文先预览再按 digest 应用，修改查找词使预览失效', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(defaultFetchHandler((url, init) => {
      if (url === '/api/current/texts/ui/replace' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body))
        if (!body.expected_digest) {
          return jsonResponse({
            count: 1, occurrences: 2, digest: 'dig-1',
            samples: [{ id: 1, original_text: 'Ami', before: '阿米和阿米', after: '亚美和亚美' }],
          })
        }
        return jsonResponse({ count: 1, occurrences: 2, digest: 'dig-1', samples: [] })
      }
      if (url === '/api/current/texts/ui/hints/rebuild' && init?.method === 'POST') {
        return jsonResponse({ job_id: null, message: '无需重建' })
      }
      return undefined
    }))

    const { wrapper, router } = await mountPage('ui')
    try {
      const dropdowns = wrapper.findAllComponents(NDropdown)
      const exportDd = dropdowns[1]
      const importDd = dropdowns[2]
      const moreDd = dropdowns[3]

      // 导出菜单去导出游戏
      exportDd.vm.$emit('select', 'game')
      await flushPromises()
      expect(router.currentRoute.value.path).toBe('/export')

      // 打开导出/导入/跨项目导入弹窗
      exportDd.vm.$emit('select', 'texts')
      await flushPromises()
      expect(document.body.textContent).toContain('导出翻译文本')
      findLastButton('取消')!.click()
      await flushPromises()

      importDd.vm.$emit('select', 'texts')
      await flushPromises()
      expect(document.body.textContent).toContain('导入翻译文本')
      findLastButton('取消')!.click()
      await flushPromises()

      // 重建上下文（UI 独有）
      moreDd.vm.$emit('select', 'hints')
      await flushPromises()
      expect(document.body.textContent).toContain('无需重建')

      // 查找并替换译文
      moreDd.vm.$emit('select', 'replace')
      await flushPromises()
      expect(document.body.textContent).toContain('查找并替换译文')

      const findInput = document.body.querySelector('input[placeholder*="查找，例如"]') as HTMLInputElement
      const repInput = document.body.querySelector('input[placeholder*="替换为"]') as HTMLInputElement
      findInput.value = '阿米'
      findInput.dispatchEvent(new Event('input'))
      repInput.value = '亚美'
      repInput.dispatchEvent(new Event('input'))
      await flushPromises()

      findLastButton('预览')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('匹配 1 条译文，共 2 处')
      expect(document.body.textContent).toContain('替换后：亚美和亚美')

      // 修改查找词会使预览失效，确认按钮重新禁用
      findInput.value = '阿米!'
      findInput.dispatchEvent(new Event('input'))
      await flushPromises()
      expect(findLastButton('确认替换 0 条')!.disabled).toBe(true)

      // 重新预览并应用
      findLastButton('预览')!.click()
      await flushPromises()
      findLastButton('确认替换 1 条')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/current/texts/ui/replace',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            find: '阿米!', replacement: '亚美',
            filter_mode: 'all', search: '', character: '',
            expected_digest: 'dig-1',
          }),
        }),
      )
      expect(document.body.textContent).toContain('已替换 1 条译文中的 2 处文字')
    } finally {
      wrapper.unmount()
    }
  })
})
