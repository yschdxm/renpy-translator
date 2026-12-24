import { mount } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import PageHelp from '../src/components/PageHelp.vue'
import { pageHelp, renderMd } from '../src/helpContent'
import { applyPreferences, tr } from '../src/i18n'

afterEach(() => { applyPreferences({ ui_locale: 'zh-Hans' }) })

it('打开项目语言帮助，切换界面语言后仍显示原章节，隐藏截图并保留代码', async () => {
  const w = mount(PageHelp, { props: { section: '21,16' }, attachTo: document.body })
  try {
    await w.get('button').trigger('click')
    await vi.waitFor(() => expect(document.body.textContent).toContain('21. 项目语言'))
    await applyPreferences({ ui_locale: 'en' })
    await vi.waitFor(() => expect(document.body.textContent).toMatch(/21\. Project language/i))
    expect(w.get('button').attributes('aria-label')).toBe(tr('使用说明'))
    expect(document.body.textContent).not.toMatch(/项目语言|screenshots\//)
    expect(document.body.textContent).toContain('/mcp/')
    expect(document.body.querySelectorAll('.help-body')).toHaveLength(2)
  } finally {
    w.unmount()
  }
})

it('每个软件语言都能从本地手册打开所有章节，不回退到中文或旧章节', async () => {
  const packs = import.meta.glob('../src/i18n/locales/*.json')
  const locales = ['zh-Hans', ...Object.keys(packs).map(path => path.split('/').pop()!.split('.')[0])]
  const guides = import.meta.glob<string>('../../docs/*/guide.md', { query: '?raw', import: 'default' })
  const readmes = import.meta.glob<string>('../../docs/*/README.md', { query: '?raw', import: 'default' })
  const home = (await import('../../README.md?raw')).default
  const chinese = (await import('../../docs/使用说明.md?raw')).default
  expect(home).toContain('](docs/使用说明.md)')
  expect(Object.keys(readmes)).toHaveLength(locales.length - 1)
  expect(Object.keys(guides)).toHaveLength(locales.length - 1)
  for (const locale of locales) {
    await applyPreferences({ ui_locale: locale })
    const raw = locale === 'zh-Hans'
      ? chinese
      : await guides[`../../docs/${locale}/guide.md`]()
    if (locale !== 'zh-Hans') {
      expect(home).toContain(`](docs/${locale}/README.md)`)
      expect(chinese).toContain(`](${locale}/guide.md)`)
      expect(raw).toContain('](../使用说明.md)')
      const readme = await readmes[`../../docs/${locale}/README.md`]()
      expect(readme).toContain('](guide.md)')
      expect(readme).toContain('](../../README.md)')
      expect(raw).toContain('](README.md)')
    }
    const headings = Array.from(raw.matchAll(/^## (.+)$/gm), match => match[1].trim())
    expect(headings, locale).toHaveLength(22)
    for (let i = 1; i <= 22; i++) {
      const section = await pageHelp(String(i))
      expect(section?.title, locale).toMatch(new RegExp('^' + i + '[.] '))
      expect(section?.html, locale + i).toMatch(/<p>|<li>/)
      expect(section?.title, locale).toBe(headings[i - 1])
      if (i === 13) expect(section?.html).toContain('[[target_language]]')
      if (i === 16) expect(section?.html).toContain('wait_job')
      if (i === 19) expect(section?.html).toContain('v0.5.16')
      expect(section?.html).not.toContain('screenshots/')
      if (!['zh-Hans', 'zh-Hant', 'ja'].includes(locale))
        expect(section?.html, locale + i).not.toMatch(/[\u4e00-\u9fff]/)
    }
  }
  expect(await pageHelp('999')).toBeNull()
}, 30000)

it('手册中的示例只作为文本，表格分隔线不生成一行', () => {
  const html = renderMd('| A | B |\r\n|---|---|\r\n| <img> | **x** |\r\n\r\n> `<x>`')
  expect(html.match(/<tr>/g)).toHaveLength(2)
  expect(html).toContain('&lt;img&gt;')
  expect(html).toContain('<strong>x</strong>')
  expect(html).toContain('<blockquote><code>&lt;x&gt;</code></blockquote>')
})
