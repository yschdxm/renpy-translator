export interface NameReviewLink {
  id: number
  source: string
  source_n: number
  target: string
  target_n: number
}

export type PositionDecision = 'pending' | 'bind' | 'ordinary' | 'omitted' | 'pronoun' | 'deferred'

export interface NameReviewPosition extends NameReviewLink {
  occurrence_id: string
  start: number
  end: number
  candidates: number[]
  decision: PositionDecision
  excluded: boolean
  origin: string
  evidence?: string
  reason: string
  override?: boolean
}

export interface TextOccurrence {
  start: number
  end: number
  n: number
}

// Match the server's literal, non-overlapping search across the full string.
// JS string indices are UTF-16 offsets, whereas the review API uses code points.
export function textOccurrences(text: string, fragment: string): TextOccurrence[] {
  if (!fragment.trim()) return []
  const matches: TextOccurrence[] = []
  const width = Array.from(fragment).length
  let cursor = 0
  let end = 0
  for (let index = text.indexOf(fragment); index >= 0; index = text.indexOf(fragment, cursor)) {
    const start = end + Array.from(text.slice(cursor, index)).length
    end = start + width
    matches.push({ start, end, n: matches.length + 1 })
    cursor = index + fragment.length
  }
  return matches
}

export function makeManualPosition(source: string, match: TextOccurrence): NameReviewPosition {
  return {
    occurrence_id: `manual:${match.start}:${match.end}`,
    source, source_n: match.n, start: match.start, end: match.end,
    decision: 'pending', candidates: [], id: 0, target: '', target_n: 1,
    excluded: false, origin: 'manual', reason: '',
  }
}

export function initializePositions(
  original: string, positions: NameReviewPosition[], links: NameReviewLink[],
): NameReviewPosition[] {
  const draft = positions.map(position => ({ ...position, candidates: [...position.candidates] }))
  // Older templates can contain associations outside today's analyzer results.
  for (const link of links) {
    const match = textOccurrences(original, link.source)[link.source_n - 1]
    if (!match) continue
    const exact = draft.find(p => p.start === match.start && p.end === match.end)
    if (exact) {
      if (exact.origin === 'rule' && exact.decision !== 'bind') Object.assign(exact, link, { decision: 'bind' })
      continue
    }
    if (draft.some(p => p.start < match.end && match.start < p.end)) continue
    draft.push({
      ...makeManualPosition(link.source, match), ...link,
      decision: 'bind', origin: 'legacy',
    })
  }
  return draft.sort((a, b) => a.start - b.start || a.end - b.end)
}

export function needsRole(decision: PositionDecision): boolean {
  return decision === 'bind' || decision === 'omitted' || decision === 'pronoun'
}

export function needsOverride(position: NameReviewPosition): boolean {
  return position.occurrence_id.startsWith('manual:') ||
    (needsRole(position.decision) && position.id > 0 &&
      (position.excluded || !position.candidates.includes(position.id)))
}

export function isPending(position: NameReviewPosition): boolean {
  return position.decision === 'pending' || position.decision === 'deferred'
}

export function reviewPreview(
  original: string, raw: string, positions: NameReviewPosition[], displayName: (id: number) => string,
) {
  const sourceSpans: Replacement[] = []
  const targetSpans: Replacement[] = []
  let error = ''
  let unconfirmedOverride = false
  for (const p of positions) {
    const label = `「${p.source}」第 ${p.source_n} 处`
    const sourceMatch = textOccurrences(original, p.source)[p.source_n - 1]
    if (!sourceMatch || sourceMatch.start !== p.start || sourceMatch.end !== p.end) {
      error ||= `${label}与当前原文不一致，请刷新后重试。`
      continue
    }
    if (needsOverride(p) && !p.override) unconfirmedOverride = true
    if (!needsRole(p.decision)) continue
    const value = displayName(p.id)
    if (!value) {
      error ||= `请选择${label}对应的角色。`
      continue
    }
    sourceSpans.push({ ...sourceMatch, value, id: p.id })
    if (raw && p.decision === 'bind') {
      const targetMatch = textOccurrences(raw, p.target)[p.target_n - 1]
      if (!targetMatch) {
        error ||= `请选择${label}对应的译文位置。`
        continue
      }
      targetSpans.push({ ...targetMatch, value, id: p.id })
    }
  }
  const source = replaceSpans(original, sourceSpans)
  const target = replaceSpans(raw, targetSpans)
  if (source === null || target === null) error ||= '所选片段重叠，请检查各处关联。'
  return { source, target, error, unconfirmedOverride }
}

interface Replacement {
  start: number
  end: number
  value: string
  id: number
}

function replaceSpans(text: string, spans: Replacement[]): string | null {
  const chars = Array.from(text)
  let cursor = 0
  let previous: Replacement | undefined
  let result = ''
  for (const span of spans.sort((a, b) => a.start - b.start || a.end - b.end)) {
    if (span.start < cursor) {
      if (span.start === previous?.start && span.end === previous.end && span.id === previous.id) continue
      return null
    }
    result += chars.slice(cursor, span.start).join('') + span.value
    cursor = span.end
    previous = span
  }
  return result + chars.slice(cursor).join('')
}
