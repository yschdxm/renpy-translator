import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { h } from 'vue'
import { NConfigProvider, zhCN } from 'naive-ui'
import { flushPromises, mount } from '@vue/test-utils'
import FontPreview from '../src/components/FontPreview.vue'
import ExportPage from '../src/pages/ExportPage.vue'
import FontConfigPage from '../src/pages/FontConfigPage.vue'
import { api } from '../src/api/client'
import { useSessionStore } from '../src/stores/session'
import {
  CJK_PROBE,
  PREVIEW_SAMPLE,
  checkGlyphCoverage,
  fontFamilyFor,
  fontSampleFor,
  type FontTargetInfo,
} from '../src/composables/useFontFace'

const mockPush = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: mockPush }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}</header>' },
}))
vi.mock('../src/components/OverrideConflictsDialog.vue', () => ({
  default: { props: ['show'], template: '<div v-if="show" />' },
}))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn() },
  toastError: vi.fn(),
  toastOk: vi.fn(),
}))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('naive-ui', async importOriginal => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => ({ warning: vi.fn(), info: vi.fn(), error: vi.fn(), success: vi.fn() }),
}))

class FakeFontFace {
  static fail = false
  constructor(public family: string, public source: string) {}
  load() {
    return FakeFontFace.fail
      ? Promise.reject(new Error('load error'))
      : Promise.resolve(this)
  }
}

function stubCanvas(missing: Set<string>) {
  const saved = HTMLCanvasElement.prototype.getContext
  HTMLCanvasElement.prototype.getContext = function () {
    const ctx = {
      font: '',
      textBaseline: '',
      clearRect() { /* noop */ },
      fillText() { /* noop */ },
      getImageData(_x: number, _y: number, w: number) {
        const fallback = /,\s*(serif|sans-serif|monospace)$/.exec(ctx.font)?.[1] ?? ''
        const lacks = [...missing].some((f) => ctx.font.includes(`"${f}"`))
        return { data: new Uint8ClampedArray(w * 4).fill(lacks ? fallback.length : 0) }
      },
    }
    return ctx
  } as unknown as typeof HTMLCanvasElement.prototype.getContext
  return () => { HTMLCanvasElement.prototype.getContext = saved }
}

const AR_TARGET: FontTargetInfo = {
  locale: 'ar',
  name: '阿拉伯语',
  native: 'العربية',
  layer: 'arabic',
  directory: 'arabic',
  rtl: true,
}

const JA_TARGET: FontTargetInfo = {
  locale: 'ja',
  name: '日语',
  native: '日本語',
  layer: 'japanese',
  directory: 'japanese',
  rtl: false,
}

const TH_TARGET: FontTargetInfo = {
  locale: 'th',
  name: '泰语',
  native: 'ไทย',
  layer: 'thai',
  directory: 'thai',
  rtl: false,
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
  FakeFontFace.fail = false
  ;(globalThis as unknown as { FontFace: unknown }).FontFace = FakeFontFace
  ;(document as unknown as { fonts: unknown }).fonts = { add: vi.fn() }
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('fontSampleFor 与 checkGlyphCoverage', () => {
  it('默认或 zh-Hans 保持原有中文示例与探针', () => {
    const spec = fontSampleFor(null)
    expect(spec.sample).toBe(PREVIEW_SAMPLE)
    expect(spec.probe).toBe(CJK_PROBE)
    expect(spec.dir).toBe('ltr')
    expect(spec.rtl).toBe(false)
    expect(spec.verifiable).toBe(true)
  })

  it('RTL 语言返回 dir=rtl 与风险提醒，泰语返回排版风险提醒', () => {
    for (const code of ['ar', 'fa', 'he', 'ur']) {
      const spec = fontSampleFor({ locale: code, rtl: true })
      expect(spec.rtl).toBe(true)
      expect(spec.dir).toBe('rtl')
      expect(spec.verifiable).toBe(true)
      expect(spec.riskNote).toContain('RTL')
    }
    const th = fontSampleFor(TH_TARGET)
    expect(th.rtl).toBe(false)
    expect(th.riskNote).toContain('泰语')
  })

  it('塞尔维亚语原文按识别的文字系统检查字形', () => {
    expect(fontSampleFor({ locale: 'sr-Latn' }).probe).toContain('čoveče')
    expect(fontSampleFor({ locale: 'sr' }).probe).toContain('Здраво')
  })

  it('未知目标语言标记为不可自动校验且不提供虚假探针', () => {
    const spec = fontSampleFor({ locale: 'zz-Custom', name: '自定义语', rtl: false })
    expect(spec.verifiable).toBe(false)
    expect(spec.probe).toBe('')
    expect(spec.riskNote).toContain('无法自动检测')
  })

  it('checkGlyphCoverage 区分已覆盖、缺字与不可检测', () => {
    expect(checkGlyphCoverage('rt-x', '')).toBe('unknown')
    expect(checkGlyphCoverage('rt-x', CJK_PROBE)).toBe('unknown')

    const restoreOk = stubCanvas(new Set())
    expect(checkGlyphCoverage('rt-ok', 'مرحبابالعالم')).toBe('covered')
    restoreOk()

    const restoreMiss = stubCanvas(new Set(['rt-miss']))
    expect(checkGlyphCoverage('rt-miss', 'مرحبابالعالم')).toBe('missing')
    restoreMiss()
  })
})

describe('FontPreview 目标语言预览与缺字风险', () => {
  it('软件字体只预览界面语言，项目字体同时预览目标，语言切换时去重', async () => {
    const restore = stubCanvas(new Set())
    const w = mount(FontPreview, { props: { src: '/api/fonts/switch.ttf' } })
    const samples = () => w.findAll('.font-preview__sample').map(el => el.text())
    try {
      await applyPreferences({ ui_locale: 'ja' })
      await flushPromises()
      expect(samples()).toEqual(['こんにちは 世界'])
      await w.setProps({ target: AR_TARGET })
      await flushPromises()
      expect(samples().sort()).toEqual(['こんにちは 世界', 'مرحبا بالعالم'].sort())
      await applyPreferences({ ui_locale: 'ar' })
      await flushPromises()
      expect(samples()).toEqual(['مرحبا بالعالم'])
      expect(w.get('.font-preview__sample').attributes('dir')).toBe('rtl')
    } finally {
      w.unmount()
      restore()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('阿拉伯语缺字时渲染方框与 RTL 提示，且不声称字体可用', async () => {
    const url = '/api/fonts/latin-for-ar.ttf'
    const restore = stubCanvas(new Set([fontFamilyFor(url)]))
    const w = mount(FontPreview, { props: { src: url, target: AR_TARGET } })
    await flushPromises()
    expect(w.text()).toContain('缺少阿拉伯语字形')
    expect(w.text()).toContain('请勿视为可用')
    expect(w.find('[data-testid="font-preview-rtl"]').exists()).toBe(true)
    expect(w.find('[data-testid="font-preview-risk"]').text()).toContain('RTL')
    expect(w.findAll('.font-preview__tofu:not(.font-preview__tofu--space)').length).toBeGreaterThan(0)
    restore()
    w.unmount()
  })

  it('画布不可用时非简中目标提示无法确认覆盖，不误报为可用', async () => {
    const w = mount(FontPreview, { props: { src: '/api/fonts/ja-unverified.ttf', target: JA_TARGET } })
    await flushPromises()
    const sample = w.find('.font-preview__sample')
    expect(sample.attributes('dir')).toBe('ltr')
    expect(sample.text()).toContain('こんにちは 世界')
    expect(w.text()).toContain('无法确认日语字形覆盖')
    expect(w.text()).toContain('请勿仅凭预览判定字体可用')
    w.unmount()
  })

  it('阿拉伯语字形覆盖完整时设置 dir=rtl 并保留 RTL 排版提示', async () => {
    const restore = stubCanvas(new Set())
    const w = mount(FontPreview, { props: { src: '/api/fonts/ar-ok.ttf', target: AR_TARGET } })
    await flushPromises()
    const sample = w.find('.font-preview__sample')
    expect(sample.attributes('dir')).toBe('rtl')
    expect(sample.text()).toContain('مرحبا بالعالم')
    expect(w.find('[data-testid="font-preview-rtl"]').exists()).toBe(true)
    restore()
    w.unmount()
  })
})

describe('ExportPage 与 FontConfigPage 目标字体检查', () => {
  it('ExportPage 未检测到字体时展示 RTL 风险与未覆盖提醒', async () => {
    useSessionStore().currentProject = 'ar-proj'
    vi.mocked(api.get).mockResolvedValueOnce({
      dialogue: { total: 4, translated: 4 },
      ui: { total: 1, translated: 1 },
      names: { total: 1, translated: 1 },
      total: 6,
      translated: 6,
      percent: 100,
      markup_issues: { count: 0, samples: [] },
      override_conflicts: { count: 0, samples: [] },
      exports_dir: 'D:/exports',
      has_shell: false,
      legacy_no_backup: false,
      language_inline_available: true,
      language_native_switch: false,
      target: AR_TARGET,
    })

    const w = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(ExportPage)))
    await flushPromises()
    const card = w.get('[data-testid="export-font-check"]')
    expect(card.text()).toContain('右向（RTL）')
    expect(card.text()).not.toContain('مرحبا بالعالم')
    expect(w.findComponent(FontPreview).exists()).toBe(false)
    expect(w.get('[data-testid="export-rtl-warning"]').text()).toContain('RTL')
    expect(w.get('[data-testid="export-font-unverified"]').text()).toContain('不会自动下载或引入字体')
    w.unmount()
  })

  it('ExportPage 在后端报告缺字时显示缺字提醒与示例字符', async () => {
    useSessionStore().currentProject = 'ja-proj'
    vi.mocked(api.get).mockResolvedValueOnce({
      dialogue: { total: 2, translated: 2 },
      ui: { total: 0, translated: 0 },
      names: { total: 0, translated: 0 },
      total: 2,
      translated: 2,
      percent: 100,
      markup_issues: { count: 0, samples: [] },
      override_conflicts: { count: 0, samples: [] },
      exports_dir: 'D:/exports',
      has_shell: false,
      legacy_no_backup: false,
      language_inline_available: true,
      language_native_switch: false,
      target: JA_TARGET,
      font_preview: {
        name: 'latin.ttf',
        src: '/api/fonts/latin.ttf/file',
        available: true,
        coverage: 'missing',
        missing_chars: ['こ', 'ん'],
      },
    })

    const w = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(ExportPage)))
    await flushPromises()
    const warn = w.get('[data-testid="export-font-missing"]')
    expect(warn.text()).toContain('缺少日语字形')
    expect(warn.text()).toContain('こ ん')
    expect(warn.text()).toContain('请勿视为可用字体')
    w.unmount()
  })

  it('字体配置的默认、原字体和替换预览均显示游戏原文，刷新后去重或移除旧样文', async () => {
    const cfg = {
      detected: [{ id: 'file:a.ttf', name: 'a.ttf', path: 'a.ttf', source: 'file', preview: true }],
      software: [{ name: 'demo.ttf' }], default: 'demo.ttf', replacements: {},
      target: JA_TARGET,
    }
    vi.mocked(api.get).mockResolvedValueOnce({ ...cfg, source_locale: 'ar' })
    const restore = stubCanvas(new Set())
    const w = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(FontConfigPage)))
    try {
      await flushPromises()
      const samples = () => w.findAll('.font-previews').map(group =>
        group.findAll('.font-preview__sample').map(el => el.text()))
      const expected = ['こんにちは 世界', 'مرحبا بالعالم', PREVIEW_SAMPLE]
      expect(samples()).toEqual([expected, expected, expected])
      expect(w.get('[lang="ar"] .font-preview__sample').attributes('dir')).toBe('rtl')
      for (const source_locale of ['ja', 'zh-Hans', null, undefined]) {
        vi.mocked(api.get).mockResolvedValueOnce({ ...cfg, source_locale })
        await w.get('button[aria-label="刷新"]').trigger('click')
        await flushPromises()
        expect(samples()).toEqual(Array(3).fill(['こんにちは 世界', PREVIEW_SAMPLE]))
      }
      expect(api.put).not.toHaveBeenCalled()
    } finally {
      w.unmount()
      restore()
    }
  })

  it('FontConfigPage 从接口读取 target 后展示风险提醒', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      detected: [],
      software: [],
      default: '',
      replacements: {},
      target: AR_TARGET,
    })

    const w = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(FontConfigPage)))
    await flushPromises()
    expect(w.get('[data-testid="font-config-risk"]').text()).toContain('RTL')
    w.unmount()
  })
})
