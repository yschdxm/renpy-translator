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
  const badgeLabels = (md: string) => Array.from(
    md.matchAll(/!\[([^\]]+)\]\(https:\/\/img\.shields\.io\//g), m => m[1],
  )
  const sourceBadges = badgeLabels(source)
  expect(sourceBadges).toEqual(['最新版本', '总下载量', '支持平台', "Ren'Py 引擎", 'License: MIT', '爱发电', 'Patreon'])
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
    // 徽章的显示文字取自本语言的替代文本和支持章节。地址、样式、平台与所有其他链接逐字核对。
    const badges = badgeLabels(md)
    expect(badges, path).toHaveLength(sourceBadges.length)
    expect(badges.at(-1), path).toBe('Patreon')
    const support = md.match(/^## 💝 (.+)$/m)?.[1]
    expect(support, path).toBeTruthy()
    const encoded = (label: string) => encodeURIComponent(label.trim()).replace(/[!'()*]/g,
      c => '%' + c.charCodeAt(0).toString(16).toUpperCase())
    const expected = source
      .replace('label=' + encoded('版本'), 'label=' + encoded(badges[0]))
      .replace('label=' + encoded('下载量'), 'label=' + encoded(badges[1]))
      .replace('/badge/' + encoded('平台') + '-', '/badge/' + encoded(badges[2]).replaceAll('-', '--') + '-')
      .replace('/badge/' + encoded('爱发电') + '-' + encoded('请我喝杯奶茶') + '-',
        '/badge/Afdian-' + encoded(support!).replaceAll('-', '--') + '-')
    expect(urls(md), path).toEqual(urls(expected))
    expect(md.match(/\]\(guide\.md\)/g), path).toHaveLength(2)
    expect(md).not.toContain('docs/使用说明.md')
  }
})
