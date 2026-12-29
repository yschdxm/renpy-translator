import { applyPreferences } from '../src/i18n'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import FontPreview from '../src/components/FontPreview.vue'
import {
  CJK_PROBE, PREVIEW_SAMPLE, fontFamilyFor, hasGlyphs, loadFontFace,
} from '../src/composables/useFontFace'

enableAutoUnmount(afterEach)

class FakeFontFace {
  static instances: FakeFontFace[] = []
  static fail = false
  constructor(public family: string, public source: string) {
    FakeFontFace.instances.push(this)
  }
  load() {
    return FakeFontFace.fail
      ? Promise.reject(new Error('字体文件损坏'))
      : Promise.resolve(this)
  }
}

beforeEach(() => {
  FakeFontFace.instances = []
  FakeFontFace.fail = false
  ;(globalThis as unknown as { FontFace: unknown }).FontFace = FakeFontFace
  ;(document as unknown as { fonts: unknown }).fonts = { add: vi.fn() }
})

describe('useFontFace 字体加载', () => {
  it('同一个 URL 的字体族名固定，不同 URL 互不相同', () => {
    const a = fontFamilyFor('/api/fonts/a.ttf')
    expect(fontFamilyFor('/api/fonts/a.ttf')).toBe(a)
    expect(fontFamilyFor('/api/fonts/b.ttf')).not.toBe(a)
  })

  it('同一个 URL 只加载一次，并注册进 document.fonts', async () => {
    const add = (document as unknown as { fonts: { add: ReturnType<typeof vi.fn> } }).fonts.add
    const before = FakeFontFace.instances.length
    const [x, y] = await Promise.all([
      loadFontFace('/api/fonts/once.ttf'),
      loadFontFace('/api/fonts/once.ttf'),
    ])
    await loadFontFace('/api/fonts/once.ttf')
    expect(x).toBe(y)
    expect(FakeFontFace.instances.length).toBe(before + 1)
    expect(add).toHaveBeenCalledTimes(1)
    expect(FakeFontFace.instances.at(-1)!.source).toContain('/api/fonts/once.ttf')
  })

  it('加载失败不缓存，重试会重新请求', async () => {
    FakeFontFace.fail = true
    await expect(loadFontFace('/api/fonts/retry.ttf')).rejects.toThrow()
    FakeFontFace.fail = false
    await expect(loadFontFace('/api/fonts/retry.ttf')).resolves.toMatch(/^rt-font-preview-/)
  })

  it('已按段编码的查询参数不再二次编码，裸空格补编码', async () => {
    await loadFontFace('/api/current/fonts/file?id=file%3AInterface%2FFonts%2Fa.ttf')
    expect(FakeFontFace.instances.at(-1)!.source)
      .toBe('url("/api/current/fonts/file?id=file%3AInterface%2FFonts%2Fa.ttf")')
    await loadFontFace('/api/fonts/未 命名.ttf')
    expect(FakeFontFace.instances.at(-1)!.source)
      .toBe('url("/api/fonts/%E6%9C%AA%20%E5%91%BD%E5%90%8D.ttf")')
  })

  it('环境不支持 FontFace 时拒绝', async () => {
    const saved = (globalThis as unknown as { FontFace: unknown }).FontFace
    ;(globalThis as unknown as { FontFace: unknown }).FontFace = undefined
    await expect(loadFontFace('/api/fonts/none.ttf')).rejects.toThrow()
    ;(globalThis as unknown as { FontFace: unknown }).FontFace = saved
  })
})

describe('FontPreview 字体预览', () => {
  it('加载完成后用注册的字体族名渲染示例文字', async () => {
    const w = mount(FontPreview, { props: { src: '/api/fonts/a.ttf' } })
    expect(w.text()).toContain('滚动到此处后加载预览')
    await flushPromises()
    const sample = w.find('.font-preview__sample')
    expect(sample.text()).toBe(PREVIEW_SAMPLE)
    expect(sample.attributes('style')).toContain(fontFamilyFor('/api/fonts/a.ttf'))
  })

  it('后端标记不可预览时不发请求，直接说明', async () => {
    const w = mount(FontPreview, {
      props: { src: '/api/current/fonts/file?id=x.ttc', available: false },
    })
    await flushPromises()
    expect(w.text()).toContain('无法预览')
    expect(FakeFontFace.instances.length).toBe(0)
  })

  it('没有字体地址时说明没有可预览的文件', async () => {
    const w = mount(FontPreview, { props: { target: { locale: 'ja' }, sourceLocale: 'en' } })
    await flushPromises()
    expect(w.findAll('.font-preview')).toHaveLength(1)
    expect(w.text()).toContain('没有可预览')
  })

  it('字体加载失败时说明失败原因', async () => {
    FakeFontFace.fail = true
    const w = mount(FontPreview, { props: { src: '/api/fonts/bad.ttf' } })
    await flushPromises()
    expect(w.text()).toContain('加载失败')
  })

  it('切换字体后改用新字体的族名', async () => {
    const w = mount(FontPreview, { props: { src: '/api/fonts/one.ttf' } })
    await flushPromises()
    await w.setProps({ src: '/api/fonts/two.ttf' })
    await flushPromises()
    expect(w.find('.font-preview__sample').attributes('style'))
      .toContain(fontFamilyFor('/api/fonts/two.ttf'))
  })
})

/** 画布打桩：有字形的字体配三种回退字体画出来一致；
 *  缺字时回退到的系统字体不同，像素不同 */
function stubCanvas(missing: Set<string>) {
  const saved = HTMLCanvasElement.prototype.getContext
  HTMLCanvasElement.prototype.getContext = function () {
    const ctx = {
      font: '',
      textBaseline: '',
      clearRect() { /* noop */ },
      fillText() { /* noop */ },
      getImageData(_x: number, _y: number, w: number, _h: number) {
        const fallback = /,\s*(serif|sans-serif|monospace)$/.exec(ctx.font)?.[1] ?? ''
        const lacks = [...missing].some((f) => ctx.font.includes(`"${f}"`))
        return { data: new Uint8ClampedArray(w * 4).fill(lacks ? fallback.length : 0) }
      },
    }
    return ctx
  } as unknown as typeof HTMLCanvasElement.prototype.getContext
  return () => { HTMLCanvasElement.prototype.getContext = saved }
}

describe('引擎渲染兜底', () => {
  const RealImage = globalThis.Image

  class FakeImage {
    static fail = false
    onload: (() => void) | null = null
    onerror: (() => void) | null = null
    set src(_v: string) {
      Promise.resolve().then(() => {
        if (FakeImage.fail) this.onerror?.()
        else this.onload?.()
      })
    }
  }

  beforeEach(() => {
    FakeImage.fail = false
    ;(globalThis as unknown as { Image: unknown }).Image = FakeImage
  })
  afterEach(() => {
    ;(globalThis as unknown as { Image: unknown }).Image = RealImage
  })

  it('浏览器解析失败时改用引擎渲染的预览图', async () => {
    FakeFontFace.fail = true
    const w = mount(FontPreview, {
      props: { src: '/api/fonts/odd.ttf', fallbackSrc: '/api/fonts/odd.ttf/preview' },
    })
    await flushPromises()
    const img = w.find('img.font-preview__image')
    expect(img.exists()).toBe(true)
    expect(new URL(img.attributes('src')!, 'http://localhost').searchParams.get('text')).toBe('天地玄黄 宇宙洪荒')
    expect(w.text()).not.toContain('加载失败')
  })

  it('仅提供引擎地址时按语言传递样本，保留字体 ID', async () => {
    const w = mount(FontPreview, { props: { available: false, fallbackSrc: '/api/current/fonts/preview?id=file%3Aa' } })
    try {
      await applyPreferences({ ui_locale: 'ja' })
      await flushPromises()
      const url = new URL(w.get('img').attributes('src')!, 'http://localhost')
      expect(url.searchParams.get('text')).toBe('こんにちは 世界')
      expect(url.searchParams.get('id')).toBe('file:a')
      await w.setProps({ target: { locale: 'ja' }, sourceLocale: 'en' })
      await flushPromises()
      const images = w.findAll('img').map(img => new URL(img.attributes('src')!, 'http://localhost'))
      expect(images.map(img => img.searchParams.get('text'))).toEqual(['こんにちは 世界', 'Hello world'])
      expect(images.map(img => img.searchParams.get('id'))).toEqual(['file:a', 'file:a'])
    } finally {
      w.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('兜底图也取不到时说明加载失败', async () => {
    FakeFontFace.fail = true
    FakeImage.fail = true
    const w = mount(FontPreview, {
      props: { src: '/api/fonts/odd.ttf', fallbackSrc: '/api/fonts/odd.ttf/preview' },
    })
    await flushPromises()
    expect(w.text()).toContain('加载失败')
  })

  it('浏览器无法预览的格式（如 .ttc）直接走引擎渲染', async () => {
    const w = mount(FontPreview, {
      props: {
        src: '/api/fonts/c.ttc/file', available: false,
        fallbackSrc: '/api/fonts/c.ttc/preview',
      },
    })
    await flushPromises()
    expect(w.find('img.font-preview__image').exists()).toBe(true)
    expect(FakeFontFace.instances.length).toBe(0)
  })

  it('没有兜底地址时保持原来的失败提示', async () => {
    FakeFontFace.fail = true
    const w = mount(FontPreview, { props: { src: '/api/fonts/odd.ttf' } })
    await flushPromises()
    expect(w.text()).toContain('加载失败')
  })
})

describe('中文字形判定', () => {
  it('字体自己有字形时三次回退画出来一致', () => {
    const restore = stubCanvas(new Set())
    expect(hasGlyphs('rt-font-preview-x', CJK_PROBE)).toBe(true)
    restore()
  })

  it('缺字时回退字体不同，判定为没有中文字形', () => {
    const restore = stubCanvas(new Set(['rt-font-preview-x']))
    expect(hasGlyphs('rt-font-preview-x', CJK_PROBE)).toBe(false)
    expect(hasGlyphs('rt-font-preview-y', CJK_PROBE)).toBe(true)
    restore()
  })

  it('画布不可用时不拦预览', () => {
    expect(hasGlyphs('rt-font-preview-x', CJK_PROBE)).toBe(true)
  })

  it('不含中文字形的字体：中文画成方框，不附加拉丁对照', async () => {
    const url = '/api/fonts/latin-only.ttf'
    const restore = stubCanvas(new Set([fontFamilyFor(url)]))
    const w = mount(FontPreview, { props: { src: url } })
    await flushPromises()
    const sample = w.find('.font-preview__sample')
    expect(sample.exists()).toBe(true)
    // 不显示系统回退字形或固定英文
    expect(sample.text()).not.toContain('AaBb 0123')
    expect(sample.text()).not.toMatch(/[一-鿿]/)
    // 八个汉字各一个方框（中间空格不画框）
    expect(sample.findAll('.font-preview__tofu:not(.font-preview__tofu--space)')).toHaveLength(8)
    expect(w.text()).toContain('不含中文字形')
    restore()
  })
})
