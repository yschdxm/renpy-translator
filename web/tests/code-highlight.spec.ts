import { describe, expect, it } from 'vitest'
import { highlightCode } from '../src/lib/codeHighlight'

describe('源码着色', () => {
  it('Ren\'Py 语句关键字与字符串着色', () => {
    expect(highlightCode('label IntroDay1:')).toContain('hljs-keyword">label')
    expect(highlightCode('show diego happy with dissolve'))
      .toContain('hljs-keyword">show')
    const line = highlightCode('diego "Hello there"')
    expect(line).toContain('hljs-string')
    expect(line).toContain('Hello there')
  })

  it('Python 关键字、数字与注释着色', () => {
    expect(highlightCode('if x:')).toContain('hljs-keyword">if')
    expect(highlightCode('$ x = 42')).toContain('hljs-number">42')
    expect(highlightCode('$ x = 1  # 备注')).toContain('hljs-comment')
  })

  it('HTML 特殊字符转义', () => {
    const html = highlightCode('x = "<b>" & 1')
    expect(html).toContain('&lt;b&gt;')
    expect(html).not.toContain('<b>')
  })

  it('候选字面量只标第一处', () => {
    const html = highlightCode(`$ affinity['Diego'] = affinity['Diego'] + 1`, `'Diego'`)
    expect(html.match(/<mark/g)).toHaveLength(1)
    expect(html).toContain('<mark class="code-snippet__mark">')
    // 标记里外的内容完整保留（去掉标签、解开转义后与原文一致）
    const plain = html.replace(/<[^>]*>/g, '')
      .replace(/&#x27;/g, "'").replace(/&quot;/g, '"')
      .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
    expect(plain).toBe(`$ affinity['Diego'] = affinity['Diego'] + 1`)
  })

  it('字面量不在行内时不标', () => {
    expect(highlightCode('x = 1', '"Nope"')).not.toContain('<mark')
    expect(highlightCode('x = 1')).not.toContain('<mark')
  })

  it('不把标签属性里的文本当成字面量', () => {
    expect(highlightCode('x = "abc"', '"hl')).not.toContain('<mark')
  })

  it('空行与无法解析的行不抛异常', () => {
    expect(highlightCode('')).toBe('')
    expect(() => highlightCode('"""未闭合的字符串')).not.toThrow()
  })
})
