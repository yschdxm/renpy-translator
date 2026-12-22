import { describe, expect, it } from 'vitest'
import {
  buildPromptExport,
  diffLines,
  getPromptKind,
  getPromptRequired,
  getPromptVersion,
  getScopeBaseline,
  getScopeExpected,
  matchesPromptFilter,
  parsePromptImport,
  promptKindMeta,
  promptSourceMeta,
  tokenizePromptHighlight,
  validatePromptDraft,
  type PromptItem,
} from '../src/components/prompt/promptUtils'

const basePrompt: PromptItem = {
  id: 'trans/dialogue',
  category: '翻译',
  name: '对话翻译',
  description: '翻译角色对话',
  default_text: '默认文本 [[src]] <<<END>>>',
  global_override: '全局文本 [[src]] <<<END>>>',
  project_override: '项目文本 [[src]] <<<END>>>',
  effective_text: '项目文本 [[src]] <<<END>>>',
  source: 'project',
  placeholders: [
    { token: 'src', desc: '原文' },
    { token: 'glossary', desc: '术语表' },
  ],
  contract_anchors: ['<<<END>>>'],
  cache_note: '前缀稳定',
  version: 2,
  kind: 'protocol',
  impact: '影响对话批量翻译',
  required: ['[[src]]'],
}

describe('promptUtils', () => {
  it('规范化 kind/version/required 与作用域基准', () => {
    expect(getPromptKind({})).toBe('business')
    expect(getPromptKind({ kind: 'protocol' })).toBe('protocol')
    expect(getPromptKind({ kind: 'protected' })).toBe('protected')
    expect(getPromptVersion({})).toBe(1)
    expect(getPromptVersion({ version: 3 })).toBe(3)
    expect(getPromptRequired({})).toEqual([])
    expect(getPromptRequired({ required: ['[[src]]'] })).toEqual(['[[src]]'])

    expect(getScopeBaseline(basePrompt, 'global')).toBe('全局文本 [[src]] <<<END>>>')
    expect(getScopeBaseline(basePrompt, 'project')).toBe('项目文本 [[src]] <<<END>>>')
    expect(getScopeExpected(basePrompt, 'global')).toBe('全局文本 [[src]] <<<END>>>')
    expect(getScopeExpected(basePrompt, 'project')).toBe('项目文本 [[src]] <<<END>>>')

    const noOv: PromptItem = { ...basePrompt, global_override: null, project_override: null }
    expect(getScopeBaseline(noOv, 'global')).toBe(noOv.default_text)
    expect(getScopeBaseline(noOv, 'project')).toBe(noOv.default_text)
    expect(getScopeExpected(noOv, 'project')).toBeNull()

    expect(promptKindMeta('protected').label).toBe('只读规则')
    expect(promptKindMeta('protocol').label).toBe('协议模板')
    expect(promptKindMeta('business').label).toBe('业务模板')
    expect(promptSourceMeta('default').text).toBe('默认')
    expect(promptSourceMeta('global').text).toBe('全局自定义')
    expect(promptSourceMeta('project').text).toBe('项目覆盖')
  })

  it('按关键词、分类与类型过滤', () => {
    expect(matchesPromptFilter(basePrompt, '', '__all__', '__all__')).toBe(true)
    expect(matchesPromptFilter(basePrompt, '', '审查', '__all__')).toBe(false)
    expect(matchesPromptFilter(basePrompt, '', '__all__', 'business')).toBe(false)
    expect(matchesPromptFilter(basePrompt, '', '__all__', 'protocol')).toBe(true)
    expect(matchesPromptFilter(basePrompt, '对话批量', '__all__', '__all__')).toBe(true)
    expect(matchesPromptFilter(basePrompt, '协议模板', '__all__', '__all__')).toBe(true)
    expect(matchesPromptFilter(basePrompt, '不存在的词', '__all__', '__all__')).toBe(false)
  })

  it('校验草稿：空文本、缺失必填、缺失锚点、未闭合与未知变量', () => {
    expect(validatePromptDraft(basePrompt, '   ')[0].kind).toBe('empty')
    expect(validatePromptDraft(basePrompt, '[[src]] <<<END>>>')).toEqual([])

    const issues = validatePromptDraft(basePrompt, '只有普通文本 [[bad]] [[unclosed')
    const kinds = issues.map(i => i.kind)
    expect(kinds).toContain('required')
    expect(kinds).toContain('anchor')
    expect(kinds).toContain('syntax')
    expect(kinds).toContain('unknown_token')
  })

  it('高亮分词：注释、必填变量、普通变量、可选段落、未知变量、锚点、语法错误', () => {
    const text = '# 注释行\n## 小标题\n[[src]] [[?glossary]] [[foo]] <<<END>>> [[oops'
    const segs = tokenizePromptHighlight(
      text,
      basePrompt.placeholders,
      ['[[src]]'],
      ['<<<END>>>'],
    )
    const types = segs.map(s => s.type)
    expect(types).toContain('comment')
    expect(types).toContain('required-token')
    expect(types).toContain('opt-token')
    expect(types).toContain('unknown-token')
    expect(types).toContain('anchor')
    expect(types).toContain('error')

    const invalid = tokenizePromptHighlight('[[?bad field]] [[src]]', basePrompt.placeholders, [], [])
    expect(invalid.map(s => s.type)).toEqual(['error', 'text', 'token'])

    const plain = tokenizePromptHighlight('普通 [[src]]', basePrompt.placeholders, [], [])
    expect(plain.some(s => s.type === 'token')).toBe(true)
  })

  it('行级差异对照', () => {
    expect(diffLines('a\nb', 'a\nb')).toEqual({
      lines: [
        { type: 'same', text: 'a', oldLine: 1, newLine: 1 },
        { type: 'same', text: 'b', oldLine: 2, newLine: 2 },
      ],
      added: 0,
      removed: 0,
    })
    const res = diffLines('a\nb\nc', 'a\nB\nc\nd')
    expect(res.added).toBe(2)
    expect(res.removed).toBe(1)
    expect(res.lines.some(l => l.type === 'del' && l.text === 'b')).toBe(true)
    expect(res.lines.some(l => l.type === 'add' && l.text === 'B')).toBe(true)
    expect(res.lines.some(l => l.type === 'add' && l.text === 'd')).toBe(true)
  })

  it('JSON 导出与导入校验（ID、版本、格式、空文本、只读规则）', () => {
    const exp = buildPromptExport(basePrompt, '导出文本', 'global')
    expect(exp.id).toBe(basePrompt.id)
    expect(exp.version).toBe(2)
    expect(exp.kind).toBe('protocol')
    expect(exp.scope).toBe('global')
    expect(exp.text).toBe('导出文本')

    expect(parsePromptImport(JSON.stringify(exp), basePrompt)).toEqual({ ok: true, text: '导出文本' })
    expect(parsePromptImport('{bad', basePrompt).ok).toBe(false)
    expect(parsePromptImport('[]', basePrompt).ok).toBe(false)
    expect(parsePromptImport(JSON.stringify({ ...exp, id: 'other' }), basePrompt).ok).toBe(false)
    expect(parsePromptImport(JSON.stringify({ ...exp, version: 99 }), basePrompt).ok).toBe(false)
    expect(parsePromptImport(JSON.stringify({ ...exp, text: '  ' }), basePrompt).ok).toBe(false)

    const ro: PromptItem = { ...basePrompt, kind: 'protected' }
    expect(parsePromptImport(JSON.stringify(exp), ro).ok).toBe(false)
  })
})

it('只校验会发送的正文，变量带入的标题无需重复填写', () => {
  const injected = { ...basePrompt, value_titles: { src: '<<<END>>>' } }
  expect(validatePromptDraft(injected, '# [[bad]]\n[[src]]')).toEqual([])
  expect(validatePromptDraft(injected, '# [[src]] <<<END>>>\n正文').map(i => i.kind))
    .toEqual(['required', 'anchor'])
  expect(validatePromptDraft({ ...injected, placeholders: [] }, '[[bad]]').map(i => i.kind))
    .toContain('unknown_token')
})

it('超长导入文件的整段对比保留全部行和行号', () => {
  const result = diffLines('原文\n'.repeat(1000), '译文\n'.repeat(1000))
  expect(result.added).toBe(1001)
  expect(result.removed).toBe(1001)
  expect(result.lines[1001]).toEqual({ type: 'add', text: '译文', newLine: 1 })
})

it('仅标出完整协议字段，保留原文并忽略变量内部与注释中的同名片段', () => {
  const anchors = ['links', 'action', 'id', 'translations', 'submit_translations']
  const text = '# action\nfixed_links allowed_actions identity [[id]] 提交submit_translations，"links"：action / id'
  const parts = tokenizePromptHighlight(text, [], [], anchors)
  expect(parts.map(p => p.text).join('')).toBe(text)
  expect(parts.filter(p => p.type === 'anchor').map(p => p.text))
    .toEqual(['submit_translations', 'links', 'action', 'id'])
  expect(parts.find(p => p.text === '[[id]]')?.type).toBe('unknown-token')
  const warnings = validatePromptDraft({ ...basePrompt, contract_anchors: anchors },
    '# action\nfixed_links allowed_actions identity [[id]] submit_translations')
  expect(warnings.filter(w => w.kind === 'anchor')).toHaveLength(4)
})
