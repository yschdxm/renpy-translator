import { tr } from '../../i18n'
/** 提示词工作台：类型契约与纯计算辅助（无 Vue 依赖） */

export type PromptKind = 'business' | 'protocol' | 'protected'
export type PromptScope = 'global' | 'project'
export type PromptSource = 'default' | 'global' | 'project'

export interface PromptPlaceholder {
  token: string
  desc: string
}

export interface PromptItem {
  id: string
  category: string
  name: string
  description: string
  default_text: string
  global_override: string | null
  project_override: string | null
  effective_text: string
  source: PromptSource
  placeholders: PromptPlaceholder[]
  contract_anchors: string[]
  cache_note: string
  version?: number
  kind?: PromptKind
  impact?: string
  required?: string[]
  value_titles?: Record<string, string>
}

export interface PromptWarning {
  kind: string
  message: string
}

export interface PromptPreviewMessage {
  role: string
  content: string
}

export interface PromptPreviewResult {
  messages: PromptPreviewMessage[]
  tools: unknown[]
  input_tokens: number
  prefix_tokens: number
  tokenizer: string
  warnings: PromptWarning[]
  note: string
}

export interface PromptHistoryItem {
  text: string
  saved_at: string
  version: number
}

export interface PromptExportPayload {
  id: string
  name: string
  version: number
  kind: PromptKind
  scope: PromptScope
  text: string
  exported_at: string
}

export interface PromptHighlightSegment {
  type: 'text' | 'token' | 'opt-token' | 'required-token' | 'unknown-token' | 'comment' | 'anchor' | 'error'
  text: string
  title?: string
}

export interface PromptDiffLine {
  type: 'same' | 'add' | 'del'
  text: string
  oldLine?: number
  newLine?: number
}

export function getPromptKind(p: Pick<PromptItem, 'kind'>): PromptKind {
  if (p.kind === 'protocol' || p.kind === 'protected') return p.kind
  return 'business'
}

export function getPromptVersion(p: Pick<PromptItem, 'version'>): number {
  return typeof p.version === 'number' && Number.isFinite(p.version) ? p.version : 1
}

export function getPromptRequired(p: Pick<PromptItem, 'required'>): string[] {
  return Array.isArray(p.required) ? p.required : []
}

export function getScopeBaseline(p: PromptItem, scope: PromptScope): string {
  return scope === 'project'
    ? (p.project_override ?? p.global_override ?? p.default_text)
    : (p.global_override ?? p.default_text)
}

export function getScopeExpected(p: PromptItem, scope: PromptScope): string | null {
  return scope === 'project' ? p.project_override : p.global_override
}

export function promptKindMeta(kind: PromptKind): {
  label: string
  type: 'default' | 'info' | 'warning' | 'error'
} {
  if (kind === 'protected') return { get label() { return tr('只读规则') }, type: 'error' }
  if (kind === 'protocol') return { get label() { return tr('协议模板') }, type: 'warning' }
  return { get label() { return tr('业务模板') }, type: 'info' }
}

export function promptSourceMeta(source: PromptSource): {
  text: string
  type: 'default' | 'info' | 'warning'
} {
  return {
    default: { text: tr('默认'), type: 'default' as const },
    global: { text: tr('全局自定义'), type: 'info' as const },
    project: { text: tr('项目覆盖'), type: 'warning' as const },
  }[source]
}

export function matchesPromptFilter(
  p: PromptItem,
  query: string,
  category: string,
  kindFilter: string,
): boolean {
  if (category && category !== '__all__' && p.category !== category) return false
  const kind = getPromptKind(p)
  if (kindFilter && kindFilter !== '__all__' && kind !== kindFilter) return false
  const q = query.trim().toLowerCase()
  if (!q) return true
  const haystack = [
    p.id,
    p.name,
    p.category,
    p.description,
    p.impact ?? '',
    promptKindMeta(kind).label,
    kind,
  ].join(' ').toLowerCase()
  return haystack.includes(q)
}

/** 校验草稿：必填标记、契约锚点、未闭合占位符与未知变量 */
export function validatePromptDraft(p: PromptItem, text: string): PromptWarning[] {
  const issues: PromptWarning[] = []
  if (!text.trim()) {
    issues.push({ kind: 'empty', message: tr('提示词不能为空；要恢复默认请使用「恢复默认」') })
    return issues
  }
  text = text.split('\n').filter(line => !/^\s*#(?!#)/.test(line)).join('\n')
  const required = getPromptRequired(p)
  for (const req of required) {
    if (!text.includes(req)) {
      issues.push({ kind: 'required', message: `${tr('缺少必填项：')}${req}` })
    }
  }
  const found = new Set(tokenizePromptHighlight(text, p.placeholders, required, p.contract_anchors)
    .filter(seg => seg.type === 'anchor').map(seg => seg.text))
  for (const anchor of p.contract_anchors) {
    const injected = Object.entries(p.value_titles ?? {}).some(([token, title]) =>
      title.includes(anchor) && (text.includes(`[[${token}]]`) || text.includes(`[[?${token}]]`)))
    if (!injected && !found.has(anchor)) {
      issues.push({ kind: 'anchor', message: `${tr('缺少固定标记：')}${anchor}` })
    }
  }
  // 检查未闭合的 [[
  const unclosedMatches = text.replace(/\[\[\??[a-z0-9_]+\]\]/g, '').match(/\[\[/g)
  if (unclosedMatches?.length) {
    issues.push({ kind: 'syntax', message: `${tr('存在 ')}${unclosedMatches.length}${tr(' 处格式错误或未闭合的 [[ 占位符')}` })
  }
  // 无变量模板中的标签同样属于未知占位符。
  if (text.includes('[[')) {
    const known = new Set(p.placeholders.map(ph => ph.token))
    const unknown = new Set<string>()
    const re = /\[\[\??([a-zA-Z0-9_.-]+)\]\]/g
    let m: RegExpExecArray | null
    while ((m = re.exec(text)) !== null) {
      if (!known.has(m[1])) unknown.add(m[1])
    }
    for (const tok of unknown) {
      issues.push({ kind: 'unknown_token', message: `${tr('未知占位符：[[')}${tok}]]` })
    }
  }
  return issues
}

/** 把单行文本中的占位符与固定标记拆为高亮片段（无 v-html） */
export function tokenizePromptHighlight(
  text: string,
  placeholders: PromptPlaceholder[],
  required: string[],
  contractAnchors: string[],
): PromptHighlightSegment[] {
  const known = new Set(placeholders.map(ph => ph.token))
  const descMap = new Map(placeholders.map(ph => [ph.token, ph.desc]))
  const reqSet = new Set(required)
  const anchors = [...contractAnchors].filter(Boolean).sort((a, b) => b.length - a.length)

  const segments: PromptHighlightSegment[] = []
  const lines = text.split('\n')

  lines.forEach((line, lineIdx) => {
    if (lineIdx > 0) segments.push({ type: 'text', text: '\n' })
    // # 单行注释（## 开头为正文小标题，不是注释）
    if (/^\s*#(?!#)/.test(line)) {
      segments.push({ type: 'comment', text: line, get title() { return tr('注释行：发送给 AI 前自动剔除') } })
      return
    }
    let pos = 0
    while (pos < line.length) {
      // 检查固定标记（锚点）
      const matchedAnchor = anchors.find(a => {
        if (!line.startsWith(a, pos)) return false
        if (!/^[\x00-\x7F]+$/.test(a)) return true
        return !/[a-zA-Z0-9_]/.test(line[pos - 1] ?? '')
          && !/[a-zA-Z0-9_]/.test(line[pos + a.length] ?? '')
      })
      if (matchedAnchor) {
        segments.push({
          type: 'anchor',
          text: matchedAnchor,
          title: reqSet.has(matchedAnchor) ? tr('必填固定标记') : tr('固定标记'),
        })
        pos += matchedAnchor.length
        continue
      }
      // 检查 [[...]]
      if (line.startsWith('[[', pos)) {
        const end = line.indexOf(']]', pos + 2)
        if (end < 0) {
          segments.push({
            type: 'error',
            text: line.slice(pos),
            get title() { return tr('未闭合的占位符') },
          })
          break
        }
        const raw = line.slice(pos, end + 2)
        const inner = line.slice(pos + 2, end)
        const isOpt = inner.startsWith('?')
        const tok = isOpt ? inner.slice(1) : inner
        if (!/^[a-z0-9_]+$/.test(tok)) {
          segments.push({ type: 'error', text: raw, get title() { return tr('占位符格式错误') } })
        } else if (reqSet.has(raw) || reqSet.has(tok)) {
          segments.push({
            type: 'required-token',
            text: raw,
            title: `${tr('必填变量：')}${descMap.get(tok) ?? tok}`,
          })
        } else if (!known.has(tok)) {
          segments.push({
            type: 'unknown-token',
            text: raw,
            title: `${tr('未声明的占位符：')}${tok}`,
          })
        } else if (isOpt) {
          segments.push({
            type: 'opt-token',
            text: raw,
            title: `${tr('可选段落：')}${descMap.get(tok) ?? tok}`,
          })
        } else {
          segments.push({
            type: 'token',
            text: raw,
            title: `${tr('纯注入变量：')}${descMap.get(tok) ?? tok}`,
          })
        }
        pos = end + 2
        continue
      }
      // 普通文本累积到下一个特殊位置
      let next = line.length
      const nextBracket = line.indexOf('[[', pos)
      if (nextBracket >= 0 && nextBracket < next) next = nextBracket
      for (const a of anchors) {
        const idx = line.indexOf(a, pos + 1)
        if (idx >= 0 && idx < next) next = idx
      }
      segments.push({ type: 'text', text: line.slice(pos, next) })
      pos = next
    }
  })

  return segments
}

/** 计算两段文本的行级差异（LCS） */
export function diffLines(baseText: string, draftText: string): {
  lines: PromptDiffLine[]
  added: number
  removed: number
} {
  if (baseText === draftText) {
    const same = baseText ? baseText.split('\n') : []
    return {
      lines: same.map((text, i) => ({ type: 'same' as const, text, oldLine: i + 1, newLine: i + 1 })),
      added: 0,
      removed: 0,
    }
  }
  const a = baseText.split('\n')
  const b = draftText.split('\n')
  const m = a.length
  const n = b.length
  // 避免超长导入文本构造平方大小的数组。大文件保持原行号，整段显示替换。
  if (m * n > 1_000_000) {
    return {
      lines: [
        ...a.map((text, i) => ({ type: 'del' as const, text, oldLine: i + 1 })),
        ...b.map((text, i) => ({ type: 'add' as const, text, newLine: i + 1 })),
      ],
      added: n,
      removed: m,
    }
  }
  const dp: number[][] = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0))
  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (a[i] === b[j]) dp[i][j] = dp[i + 1][j + 1] + 1
      else dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }
  const lines: PromptDiffLine[] = []
  let i = 0
  let j = 0
  let added = 0
  let removed = 0
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      lines.push({ type: 'same', text: a[i], oldLine: i + 1, newLine: j + 1 })
      i++
      j++
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      lines.push({ type: 'del', text: a[i], oldLine: i + 1 })
      removed++
      i++
    } else {
      lines.push({ type: 'add', text: b[j], newLine: j + 1 })
      added++
      j++
    }
  }
  while (i < m) {
    lines.push({ type: 'del', text: a[i], oldLine: i + 1 })
    removed++
    i++
  }
  while (j < n) {
    lines.push({ type: 'add', text: b[j], newLine: j + 1 })
    added++
    j++
  }
  return { lines, added, removed }
}

/** 构造单模板 JSON 导出载荷 */
export function buildPromptExport(
  p: PromptItem,
  text: string,
  scope: PromptScope,
): PromptExportPayload {
  return {
    id: p.id,
    name: p.name,
    version: getPromptVersion(p),
    kind: getPromptKind(p),
    scope,
    text,
    exported_at: new Date().toISOString(),
  }
}

/** 校验并解析单模板 JSON 导入（只返回文本，不直接保存） */
export function parsePromptImport(
  raw: string,
  target: PromptItem,
): { ok: true; text: string } | { ok: false; error: string } {
  if (getPromptKind(target) === 'protected') {
    return { ok: false, error: '只读规则不允许导入覆盖' }
  }
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    return { ok: false, error: 'JSON 格式无效，请检查文件内容' }
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    return { ok: false, error: 'JSON 顶层必须是对象' }
  }
  const obj = parsed as Record<string, unknown>
  if (typeof obj.id !== 'string' || obj.id !== target.id) {
    return {
      ok: false,
      error: `${tr('模板 ID 不匹配：期望 ')}${target.id}${tr('，实际 ')}${String(obj.id ?? '缺失')}`,
    }
  }
  const expectedVer = getPromptVersion(target)
  if (typeof obj.version !== 'number' || obj.version !== expectedVer) {
    return {
      ok: false,
      error: `${tr('模板版本不匹配：期望 v')}${expectedVer}${tr('，实际 ')}${String(obj.version ?? '缺失')}`,
    }
  }
  if (typeof obj.text !== 'string' || !obj.text.trim()) {
    return { ok: false, error: '导入的模板文本不能为空' }
  }
  return { ok: true, text: obj.text }
}
