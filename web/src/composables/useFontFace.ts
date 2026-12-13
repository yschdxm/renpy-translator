/** 字体预览用：按 URL 把字体加载进浏览器，页面用唯一字体族名引用。
 *
 * 同一个 URL 只加载一次（各页面、各行共用）；加载失败不缓存，重试会重新请求。
 */

/** 预览用的固定示例文字：中文、拉丁字母与数字各占一部分 */
export const PREVIEW_SAMPLE = '天地玄黄 宇宙洪荒 AaBb 0123'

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
