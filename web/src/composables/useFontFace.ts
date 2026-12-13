/** 字体预览用：按 URL 把字体加载进浏览器，页面用唯一字体族名引用。
 *
 * 同一个 URL 只加载一次（各页面、各行共用）；加载失败不缓存，重试会重新请求。
 */

/** 预览用的固定示例文字：中文、拉丁字母与数字各占一部分 */
export const PREVIEW_CJK = '天地玄黄 宇宙洪荒'
export const PREVIEW_LATIN = 'AaBb 0123'
export const PREVIEW_SAMPLE = `${PREVIEW_CJK} ${PREVIEW_LATIN}`
/** 判定字体有没有中文字形用的探针文字 */
export const CJK_PROBE = '天地玄黄宇宙洪荒'

/** 字体本身是否提供这些字符的字形（缺字时浏览器会悄悄回退到系统字体）。
 *
 * 量宽度分不出回退；这里把同一段文字分别配三种回退字体画到画布上逐像素
 * 比较：字体自己有字形时三次完全一致，缺字时回退到的系统字体不同、画面
 * 也就不同。画布不可用时按「有」处理，不拦预览。 */
export function hasGlyphs(family: string, text: string): boolean {
  const canvas = document.createElement('canvas')
  // 画完要读回像素：声明 willReadFrequently，走软件画布（浏览器不再为此告警）
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return true
  const size = 48
  const width = Math.max(64, size * text.length * 2)
  const height = size * 2
  canvas.width = width
  canvas.height = height
  const draw = (fallback: string) => {
    ctx.font = `${size}px "${family}", ${fallback}`
    ctx.textBaseline = 'top'
    ctx.clearRect(0, 0, width, height)
    ctx.fillText(text, 0, 0)
    return ctx.getImageData(0, 0, width, height).data
  }
  const base = draw('serif')
  for (const fallback of ['sans-serif', 'monospace']) {
    const other = draw(fallback)
    for (let i = 0; i < base.length; i++) {
      if (base[i] !== other[i]) return false
    }
  }
  return true
}

const families = new Map<string, string>()
const pending = new Map<string, Promise<string>>()

/** 某个 URL 对应的字体族名（固定不变） */
export function fontFamilyFor(url: string): string {
  let family = families.get(url)
  if (!family) {
    family = `rt-font-preview-${families.size + 1}`
    families.set(url, family)
  }
  return family
}

/** 把地址写进 url("...")：只转义 CSS 字符串里不能直接出现的字符。
 *
 * 不能对整个地址做 encodeURI——调用方给的查询参数已经按段编码过，
 * 再编码一次会把 %3A 变成 %253A，服务器解不出来。 */
function cssUrl(url: string): string {
  return url.replace(/[^\x21-\x7e]|[<>"{}|\\]/g, (ch) => encodeURIComponent(ch))
}

/** 加载并注册字体，返回字体族名；失败以异常拒绝 */
export function loadFontFace(url: string): Promise<string> {
  const cached = pending.get(url)
  if (cached) return cached
  const family = fontFamilyFor(url)
  const task = (async () => {
    if (typeof FontFace === 'undefined' || typeof document === 'undefined'
        || !document.fonts) {
      throw new Error('当前环境不支持字体预览')
    }
    const face = new FontFace(family, `url("${cssUrl(url)}")`)
    await face.load()
    document.fonts.add(face)
    return family
  })()
  pending.set(url, task)
  task.catch(() => pending.delete(url))
  return task
}
