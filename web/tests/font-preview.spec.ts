import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import FontPreview from '../src/components/FontPreview.vue'
import { PREVIEW_SAMPLE, fontFamilyFor, loadFontFace } from '../src/composables/useFontFace'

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
    const w = mount(FontPreview)
    await flushPromises()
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
