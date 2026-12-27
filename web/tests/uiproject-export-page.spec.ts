import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { h } from 'vue'
import { NCheckbox, NConfigProvider, NRadioGroup } from 'naive-ui'
import { flushPromises, mount } from '@vue/test-utils'
import ExportPage from '../src/pages/ExportPage.vue'
import FontPreview from '../src/components/FontPreview.vue'
import { api, toastError } from '../src/api/client'
import { applyPreferences } from '../src/i18n'
import { fontSampleFor } from '../src/composables/useFontFace'
import { useJobsStore } from '../src/stores/jobs'
import { useSessionStore } from '../src/stores/session'

vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}</header>' },
}))
vi.mock('../src/components/MarkupIssuesDialog.vue', () => ({
  default: {
    props: ['show'],
    emits: ['update:show', 'changed'],
    template: '<div data-test="markup-dialog" v-if="show"><button data-test="markup-changed" @click="$emit(\'changed\')">fixed</button></div>',
  },
}))
vi.mock('../src/components/OverrideConflictsDialog.vue', () => ({
  default: {
    props: ['show'],
    emits: ['update:show', 'changed'],
    template: '<div data-test="conflicts-dialog" v-if="show"><button data-test="conflicts-changed" @click="$emit(\'changed\')">resolved</button></div>',
  },
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...await importOriginal<typeof import('naive-ui')>(),
  useMessage: () => ({}),
}))

const fullInfo = {
  dialogue: { total: 10, translated: 10 },
  ui: { total: 5, translated: 5 },
  names: { total: 2, translated: 2 },
  total: 17,
  translated: 17,
  percent: 100,
  markup_issues: { count: 0, samples: [] },
  override_conflicts: { count: 0, samples: [] },
  exports_dir: 'D:/exports',
  has_shell: true,
  legacy_no_backup: false,
  language_inline_available: true,
  language_native_switch: false,
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  const session = useSessionStore()
  session.currentProject = 'demo game'
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('ExportPage 导出游戏页', () => {
  it('从同一项目同时导出两个桌面平台包', async () => {
    vi.mocked(api.get).mockResolvedValueOnce(fullInfo)
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'targets' })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    for (const title of ['PC · Windows', 'macOS · .app']) {
      await wrapper.findAllComponents(NCheckbox).find(c => c.text().includes(title))!.trigger('click')
    }
    await wrapper.findAll('button').find(b => b.text() === '开始导出')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/export/game',
      expect.objectContaining({ targets: ['pc', 'mac'] }))
    expect(track).toHaveBeenCalledWith('targets')
    wrapper.unmount()
  })

  it('全部完成时直接导出并跟踪后台任务，支持切换语言模式和关闭 macOS 壳', async () => {
    vi.mocked(api.get).mockResolvedValueOnce(fullInfo)
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'exp-1' }).mockResolvedValueOnce({})
    const jobs = useJobsStore()
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation(() => {})

    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    expect(wrapper.text()).toContain('demo game-translated.zip')
    expect(wrapper.text()).toContain('17/17')
    expect(wrapper.text()).toContain('100%')

    // 取消 macOS 壳，切换到 inline
    const shellCheck = wrapper.getComponent(NCheckbox)
    shellCheck.vm.$emit('update:checked', false)
    const radio = wrapper.getComponent(NRadioGroup)
    radio.vm.$emit('update:value', 'inline')
    await flushPromises()

    await wrapper.findAll('button').find(b => b.text() === '开始导出')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/export/game', {
      shell: false,
      language_switch: 'inline',
    })
    expect(trackSpy).toHaveBeenCalledWith('exp-1')

    await wrapper.findAll('button').find(b => b.text() === '打开导出目录')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/projects/demo%20game/packages/reveal')
    wrapper.unmount()
  })

  it('存在未翻译、标记问题、旧项目无备份与覆盖冲突时展示警告并可逐条修订刷新', async () => {
    const partialInfo = {
      ...fullInfo,
      dialogue: { total: 10, translated: 6 },
      ui: { total: 0, translated: 0 },
      names: { total: 0, translated: 0 },
      total: 10,
      translated: 6,
      percent: 60,
      has_shell: false,
      legacy_no_backup: true,
      language_inline_available: false,
      markup_issues: {
        count: 3,
        samples: [{ kind: 'dialogue', original: 'Hi [p]', translation: '你好', reason: '缺少 [p]' }],
      },
      override_conflicts: {
        count: 1,
        samples: [{ file: 'ui.rpy', key: 'start', original: 'Start', current: '开始', reason: 'conflict' }],
      },
    }
    vi.mocked(api.get).mockResolvedValueOnce(partialInfo).mockResolvedValueOnce(fullInfo)

    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    expect(wrapper.text()).toContain('还有 4 条未翻译')
    expect(wrapper.text()).toContain('3 条译文破坏了原文的')
    expect(wrapper.text()).toContain('其余 2 条同理')
    expect(wrapper.text()).toContain('未备份游戏原始脚本字节码')
    expect(wrapper.find('[data-test="markup-dialog"]').exists()).toBe(false)

    await wrapper.findAll('button').find(b => b.text() === '逐条修订')!.trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="markup-dialog"]').exists()).toBe(true)
    await wrapper.get('[data-test="markup-changed"]').trigger('click')
    await flushPromises()
    expect(api.get).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('刷新泰语字体时从不可用状态切换到实际预览，确认覆盖后仍保留排版提醒', async () => {
    const target = { locale: 'th', name: '泰语', native: 'ไทย' }
    const src = '/api/current/export/font/file?name=thai.ttf'
    const fallback = '/api/current/export/font/preview?name=thai.ttf&revision=fixture'
    const info = { ...fullInfo, target }
    const preview = { name: 'thai.ttf', src, fallback_src: fallback }
    vi.mocked(api.get)
      .mockResolvedValueOnce({ ...info, font_preview: { src: null } })
      .mockResolvedValueOnce({ ...info, font_preview: { ...preview, src: null, coverage: 'unknown' } })
      .mockResolvedValueOnce({ ...info, font_preview: { ...preview, coverage: 'unverified' } })
      .mockResolvedValueOnce({ ...info, font_preview: { ...preview, coverage: 'covered' } })
      .mockRejectedValueOnce(new Error('font info unavailable'))

    const imageLoaded = vi.fn()
    vi.stubGlobal('Image', class {
      onload: (() => void) | null = null
      set src(url: string) {
        imageLoaded(url)
        queueMicrotask(() => this.onload?.())
      }
    })
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    const refresh = async () => {
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
    }
    const unverified = '[data-testid="export-font-unverified"]'
    try {
      await flushPromises()
      expect(wrapper.find('.font-preview__sample').exists()).toBe(false)
      expect(wrapper.get('[data-testid="export-font-check"]').text()).not.toContain('สวัสดีชาวโลก')
      expect(wrapper.get(unverified).text()).toContain('尚未确认当前字体对泰语')
      expect(imageLoaded).not.toHaveBeenCalled()

      await refresh()
      expect(wrapper.getComponent(FontPreview).props()).toMatchObject({
        target, src: null, fallbackSrc: fallback, available: false,
      })
      expect(wrapper.find('.font-preview__sample').exists()).toBe(false)
      const images = wrapper.findAll('img.font-preview__image').map(
        img => new URL(img.attributes('src')!, 'http://localhost'),
      )
      expect(images.map(url => url.searchParams.get('text'))).toEqual([
        fontSampleFor(target).text, fontSampleFor({ locale: 'zh-Hans' }).text,
      ])
      expect(images.every(url => url.searchParams.get('revision') === 'fixture')).toBe(true)
      expect(wrapper.get('[data-testid="export-font-check"]').text()).toContain('thai.ttf')
      expect(wrapper.find(unverified).exists()).toBe(true)

      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(wrapper.get('[data-testid="export-font-check"]').text()).toContain('Thai（th')
      expect(wrapper.get(unverified).text()).toContain('Thai')
      expect(wrapper.get(unverified).text()).not.toContain('ไทย')
      await applyPreferences({ ui_locale: 'zh-Hans' })
      await flushPromises()

      await refresh()
      expect(wrapper.getComponent(FontPreview).props('src')).toBe(src)
      expect(wrapper.get(unverified).text()).toContain('请勿假定字体可用')
      expect(wrapper.find('[data-testid="export-font-missing"]').exists()).toBe(false)

      await refresh()
      expect(wrapper.find(unverified).exists()).toBe(false)
      expect(wrapper.get('[data-testid="export-script-warning"]').text()).toContain('泰语含声调')
      expect(wrapper.find('[data-testid="export-rtl-warning"]').exists()).toBe(false)
      await refresh()
      expect(wrapper.findComponent(FontPreview).exists()).toBe(false)
      expect(wrapper.get(unverified).exists()).toBe(true)
      expect(api.post).not.toHaveBeenCalled()
    } finally {
      wrapper.unmount()
      vi.unstubAllGlobals()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('旧项目的慢响应和旧刷新失败均无法覆盖当前项目的字体', async () => {
    const initial = { ...fullInfo, target: { locale: 'ja', name: '日语', native: '日本語' } }
    const current = { ...fullInfo, target: { locale: 'ar', name: '阿拉伯语', native: 'العربية' } }
    let finishOld!: (value: typeof initial) => void
    let failRefresh!: (reason: Error) => void
    vi.mocked(api.get)
      .mockImplementationOnce(() => new Promise(resolve => { finishOld = resolve }))
      .mockImplementationOnce(() => new Promise((_, reject) => { failRefresh = reject }))
      .mockResolvedValueOnce(current)
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await wrapper.get('button[title="刷新"]').trigger('click')
    useSessionStore().currentProject = 'other'
    await flushPromises()

    finishOld(initial)
    failRefresh(new Error('obsolete request'))
    await flushPromises()
    expect(wrapper.get('[data-testid="export-font-check"]').text()).toContain('阿拉伯语')
    expect(wrapper.find('[data-testid="export-rtl-warning"]').exists()).toBe(true)
    expect(toastError).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('刷新为空项目后清除旧统计，四条进度归零且不提示未翻译', async () => {
    const empty = { total: 0, translated: 0 }
    vi.mocked(api.get).mockResolvedValueOnce(fullInfo).mockResolvedValueOnce({
      ...fullInfo, ...empty, percent: 0, dialogue: empty, ui: empty, names: empty,
    })
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    const progress = () => wrapper.findAll('[role="progressbar"]').map(bar => bar.attributes('aria-valuenow'))
    expect(progress()).toEqual(['100', '100', '100', '100'])

    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('总体进度: 0/0')
    expect(wrapper.text()).toContain('对话翻译: 0/0')
    expect(progress()).toEqual(['0', '0', '0', '0'])
    expect(wrapper.text()).not.toContain('条未翻译')
    expect(api.post).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('刷新后切换方式全部禁用时只解释原因，恢复内嵌模式后按新选择导出', async () => {
    const native = { ...fullInfo, language_native_switch: true }
    vi.mocked(api.get).mockResolvedValueOnce(fullInfo)
      .mockResolvedValueOnce({ ...native, language_inline_available: false })
      .mockResolvedValueOnce(native)
    vi.mocked(api.post).mockResolvedValueOnce({ job_id: 'exp-native' })
    const track = vi.spyOn(useJobsStore(), 'track').mockImplementation(() => {})
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    const hints = () => wrapper.get('.lang-switch__hints').text()
    await wrapper.get('input[type="radio"][value="float"]').setValue()
    expect(hints()).toContain('可拖动的语言浮标')

    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('input[type="radio"]:disabled')).toHaveLength(3)
    expect(hints()).toContain('默认中文不可用')
    expect(hints()).toContain('浮标不可用')
    expect(hints()).toContain('内嵌按钮不可用')
    expect(hints()).not.toContain('可拖动的语言浮标')
    expect(hints()).not.toContain('游戏启动即中文')

    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('input[type="radio"]:checked').attributes('value')).toBe('inline')
    expect(hints()).toContain('沿用游戏自带的语言切换按钮')
    expect(hints()).not.toContain('内嵌按钮不可用')
    expect(api.post).not.toHaveBeenCalled()
    await wrapper.findAll('button').find(b => b.text() === '开始导出')!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/export/game', { shell: true, language_switch: 'inline' })
    expect(track).toHaveBeenCalledWith('exp-native')
    wrapper.unmount()
  })

  it('接口失败时通过 toastError 报告错误', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('load fail'))
    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    expect(toastError).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('导出与打开目录失败时提示错误，且不调用 jobsStore.track', async () => {
    vi.mocked(api.get).mockResolvedValueOnce(fullInfo)
    vi.mocked(api.post).mockRejectedValueOnce(new Error('export fail')).mockRejectedValueOnce(new Error('reveal fail'))
    const jobs = useJobsStore()
    const trackSpy = vi.spyOn(jobs, 'track').mockImplementation(() => {})

    const wrapper = mount(() => h(NConfigProvider, null, () => h(ExportPage)))
    await flushPromises()
    await wrapper.findAll('button').find(b => b.text() === '开始导出')!.trigger('click')
    await flushPromises()
    expect(trackSpy).not.toHaveBeenCalled()
    expect(toastError).toHaveBeenCalledTimes(1)

    await wrapper.findAll('button').find(b => b.text() === '打开导出目录')!.trigger('click')
    await flushPromises()
    expect(toastError).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })
})
