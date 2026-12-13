/** 源码着色：Ren'Py 脚本语法（Python 的超集：语句关键字 + 屏幕语言关键字）。
 *
 * 用 highlight.js 的 Python 语法打底，再补 Ren'Py 自己的关键字；逐行着色
 * （源码片段每行独立，跨行字符串不追求）。输出是已转义的 HTML，候选字面量
 * 用 <mark> 包一层。
 */
import hljs from 'highlight.js/lib/core'
import python from 'highlight.js/lib/languages/python'

/** Ren'Py 语句、屏幕语言语句与常见属性 */
const RENPY_KEYWORDS = [
  // 脚本语句
  'label', 'jump', 'call', 'return', 'menu', 'scene', 'show', 'hide',
  'with', 'at', 'as', 'onlayer', 'zorder', 'image', 'define', 'default',
  'transform', 'screen', 'init', 'python', 'translate', 'style',
  'layeredimage', 'camera', 'testcase', 'pause', 'stop', 'play', 'queue',
  'voice', 'window', 'nvl', 'use', 'has', 'add', 'null',
  // 屏幕语言
  'text', 'textbutton', 'imagebutton', 'hotspot', 'input', 'frame', 'vbox',
  'hbox', 'grid', 'fixed', 'side', 'viewport', 'imagemap', 'bar', 'vbar',
  'slider', 'scrollbar', 'key', 'timer', 'drag', 'draggroup', 'mousearea',
  'transclude', 'condition', 'on', 'action', 'hovered', 'unhovered',
  'selected', 'insensitive',
  // 常见属性
  'xalign', 'yalign', 'xpos', 'ypos', 'xsize', 'ysize', 'spacing', 'padding',
  'align', 'layout', 'sensitive', 'id',
]

hljs.registerLanguage('python', python)
hljs.registerLanguage('renpy', (api) => {
  const def = python(api)
  const keywords = def.keywords as Record<string, unknown>
  const base = keywords.keyword
  const list = Array.isArray(base)
    ? (base as string[])
    : String(base ?? '').split(/\s+/).filter(Boolean)
  return { ...def, keywords: { ...keywords, keyword: [...list, ...RENPY_KEYWORDS] } }
})

const ESCAPES: Record<string, string> = {
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#x27;',
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ESCAPES[c])
}

/** 在已着色的 HTML 里把候选字面量的第一处包上 <mark>。
 *
 * 只在标签之外的可见文本里找：字面量被着色标签切成几段时（跨标签边界）
 * 不标，避免把标签属性当成文本。 */
function markLiteral(html: string, literal: string): string {
  const needle = escapeHtml(literal)
  if (!needle) return html
  const parts = html.match(/<[^>]*>|[^<]+/g) ?? []
  for (let i = 0; i < parts.length; i++) {
    const part = parts[i]
    if (part.startsWith('<')) continue
    const at = part.indexOf(needle)
    if (at === -1) continue
    if (at + needle.length > part.length) return html
    parts[i] = `${part.slice(0, at)}<mark class="code-snippet__mark">`
      + `${part.slice(at, at + needle.length)}</mark>${part.slice(at + needle.length)}`
    return parts.join('')
  }
  return html
}

/** 一行源码 → 着色后的安全 HTML；literal 给出时把它的第一处标出来 */
export function highlightCode(text: string, literal = ''): string {
  const html = hljs.highlight(text, { language: 'renpy', ignoreIllegals: true }).value
  return literal ? markLiteral(html, literal) : html
}
