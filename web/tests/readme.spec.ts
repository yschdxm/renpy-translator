import { expect, it } from 'vitest'

const source = (await import('../../README.md?raw')).default
const localized = import.meta.glob<string>('../../docs/*/README.md', { query: '?raw', import: 'default' })

// 翻译可改变句式，章节层级、表格、图示、示例命令和外链应与中文页一致。
function outline(md: string) {
  return md.split(/\r?\n/).flatMap(line => {
    if (line.startsWith('|')) return ['table:' + line.split('|').length]
    const token = /^(#+ |\s*[-*] |\d+\. |\s*<\/?[a-z]+|> \[!\w+\]|```\w*|(?:uv |npm |git |cd |ISCC|Copy-Item|Compress-Archive).+?(?=\s+#|$))/.exec(line)
    return [token?.[0] ?? (line.trim() ? 'text' : '')]
  })
}

it('各语言 README 保留中文页的结构、命令与配图，并指向自己的说明书', async () => {
  const urls = (md: string) => md.match(/https:\/\/[^)\s"<>]+/g)
  const assets = (md: string) => md.match(/\.github\/assets\/[-\w.]+/g)
  const languages = (md: string) => Array.from(
    md.matchAll(/\]\((?:docs|\.\.)\/([a-zA-Z-]+)\/README\.md\)/g), match => match[1],
  )
  expect(source.match(/\]\(docs\/使用说明\.md\)/g)).toHaveLength(2)
  expect(languages(source)).toHaveLength(Object.keys(localized).length)
  for (const [path, read] of Object.entries(localized)) {
    const md = await read()
    expect(outline(md), path).toEqual(outline(source))
    expect(languages(md), path).toEqual(languages(source))
    expect(assets(md), path).toEqual(assets(source))
    expect(urls(md), path).toEqual(urls(source))
    expect(md.match(/\]\(guide\.md\)/g), path).toHaveLength(2)
    expect(md).not.toContain('docs/使用说明.md')
  }
})
