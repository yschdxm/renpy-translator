import { tr } from '../i18n'
import {
  isPending,
  needsOverride,
  needsRole,
  textOccurrences,
  type NameReviewLink,
  type NameReviewPosition,
} from './nameReviewPositions'

export type HighlightState = 'pending' | 'ready' | 'confirmed' | 'conflict' | 'discovery'

export interface HighlightSpan {
  id: string
  start: number
  end: number
  state: HighlightState
  pairKey?: string
  pairKeys?: string[]
  label?: string
  ariaLabel?: string
}

export interface HighlightSegment {
  text: string
  start: number
  end: number
  marked: boolean
  id?: string
  state?: HighlightState
  pairKeys: string[]
  label?: string
  ariaLabel?: string
  selected: boolean
  linked: boolean
}

export interface ReverseSpan { start: number; end: number; text: string }

export interface UnknownSpan {
  start: number
  end: number
  text: string
  norm: string
}

export interface HighlightablePosition extends NameReviewPosition {
  target_start?: number
  target_end?: number
  rendered_target_start?: number
  rendered_target_end?: number
}

export interface HighlightableRow {
  key?: string
  original: string
  raw?: string
  before?: string
  status: string
  confidence?: string
  linked?: boolean
  invalid_binding?: boolean
  is_translated?: boolean
  reason_codes?: string[]
  links?: NameReviewLink[]
  positions?: HighlightablePosition[]
  unknown_spans?: UnknownSpan[]
  reverse_spans?: ReverseSpan[]
  discovery_refs?: string[]
  hits?: string[]
  source_parts?: { text: string; marked: boolean }[]
  target_parts?: { text: string; marked: boolean }[]
}

export const HIGHLIGHT_PRIORITY: Record<HighlightState, number> = {
  conflict: 5,
  pending: 4,
  discovery: 3,
  ready: 2,
  confirmed: 1,
}

export function isValidCodePointSpan(charLength: number, start?: number, end?: number): boolean {
  return (
    typeof start === 'number' &&
    typeof end === 'number' &&
    Number.isInteger(start) &&
    Number.isInteger(end) &&
    start >= 0 &&
    end > start &&
    end <= charLength
  )
}

function normalizeKeySet(keys?: string | readonly string[] | null): Set<string> {
  if (!keys) return new Set()
  if (typeof keys === 'string') return keys ? new Set([keys]) : new Set()
  return new Set(keys.filter(Boolean))
}

function spanPairKeys(span: HighlightSpan): string[] {
  const out: string[] = []
  if (span.pairKeys?.length) {
    for (const k of span.pairKeys) {
      if (k && !out.includes(k)) out.push(k)
    }
  }
  if (span.pairKey && !out.includes(span.pairKey)) out.push(span.pairKey)
  if (!out.length && span.id) out.push(span.id)
  return out
}

export function windowTextAndSpans(
  text: string,
  spans: readonly HighlightSpan[],
  maxLength?: number,
  focusKeys?: string | readonly string[] | null,
): { text: string; spans: HighlightSpan[]; truncatedStart: boolean; truncatedEnd: boolean } {
  const chars = Array.from(text)
  const len = chars.length
  const validSpans = spans.filter(s => isValidCodePointSpan(len, s.start, s.end))
  if (!maxLength || maxLength <= 0 || len <= maxLength) {
    return { text, spans: validSpans, truncatedStart: false, truncatedEnd: false }
  }

  const sorted = [...validSpans].sort((a, b) => a.start - b.start || a.end - b.end)
  const focusSet = normalizeKeySet(focusKeys)
  const focus =
    (focusSet.size
      ? sorted.find(s => focusSet.has(s.id) || spanPairKeys(s).some(k => focusSet.has(k)))
      : undefined) || sorted[0]

  if (!focus) {
    const budget = Math.max(1, maxLength - 1)
    return {
      text: chars.slice(0, budget).join('') + '…',
      spans: [],
      truncatedStart: false,
      truncatedEnd: true,
    }
  }

  const spanLen = focus.end - focus.start
  const lead = spanLen >= maxLength ? 0 : Math.floor((maxLength - spanLen) * 0.35)
  let winStart = Math.max(0, focus.start - lead)
  let winEnd = Math.min(len, winStart + maxLength)
  if (winEnd === len) {
    winStart = Math.max(0, len - maxLength)
  }
  if (focus.start < winStart) {
    winStart = focus.start
    winEnd = Math.min(len, winStart + maxLength)
  }

  const truncatedStart = winStart > 0
  const truncatedEnd = winEnd < len
  const offset = truncatedStart ? 1 : 0
  const snippet =
    (truncatedStart ? '…' : '') +
    chars.slice(winStart, winEnd).join('') +
    (truncatedEnd ? '…' : '')

  const shifted: HighlightSpan[] = []
  for (const s of sorted) {
    const a = Math.max(s.start, winStart)
    const b = Math.min(s.end, winEnd)
    if (b <= a) continue
    shifted.push({
      ...s,
      start: a - winStart + offset,
      end: b - winStart + offset,
    })
  }
  return { text: snippet, spans: shifted, truncatedStart, truncatedEnd }
}

export function buildHighlightSegments(
  text: string,
  spans: readonly HighlightSpan[],
  options: {
    selectedKey?: string | readonly string[] | null
    hoveredKey?: string | readonly string[] | null
    maxLength?: number
  } = {},
): HighlightSegment[] {
  const windowed = windowTextAndSpans(text, spans, options.maxLength, options.selectedKey)
  const chars = Array.from(windowed.text)
  const len = chars.length
  if (!len) return []

  const selectedSet = normalizeKeySet(options.selectedKey)
  const hoveredSet = normalizeKeySet(options.hoveredKey)
  const validSpans = windowed.spans.filter(s => isValidCodePointSpan(len, s.start, s.end))

  if (!validSpans.length) {
    return [{
      text: windowed.text,
      start: 0,
      end: len,
      marked: false,
      pairKeys: [],
      selected: false,
      linked: false,
    }]
  }

  const boundarySet = new Set<number>([0, len])
  for (const s of validSpans) {
    boundarySet.add(s.start)
    boundarySet.add(s.end)
  }
  const boundaries = Array.from(boundarySet).sort((a, b) => a - b)

  const segments: HighlightSegment[] = []
  for (let i = 0; i < boundaries.length - 1; i++) {
    const a = boundaries[i]!
    const b = boundaries[i + 1]!
    if (b <= a) continue
    const covering = validSpans.filter(s => s.start <= a && s.end >= b)
    const sliceText = chars.slice(a, b).join('')
    if (!covering.length) {
      const prev = segments[segments.length - 1]
      if (prev && !prev.marked && prev.end === a) {
        prev.text += sliceText
        prev.end = b
      } else {
        segments.push({
          text: sliceText,
          start: a,
          end: b,
          marked: false,
          pairKeys: [],
          selected: false,
          linked: false,
        })
      }
      continue
    }

    covering.sort((x, y) =>
      (HIGHLIGHT_PRIORITY[y.state] - HIGHLIGHT_PRIORITY[x.state]) ||
      (x.start - y.start) ||
      (y.end - x.end) ||
      x.id.localeCompare(y.id),
    )
    const primary = covering[0]!
    const pairKeys: string[] = []
    for (const s of covering) {
      for (const k of spanPairKeys(s)) {
        if (!pairKeys.includes(k)) pairKeys.push(k)
      }
    }

    const selected = Boolean(
      selectedSet.size && (selectedSet.has(primary.id) || pairKeys.some(k => selectedSet.has(k))),
    )
    const linked = Boolean(
      (hoveredSet.size && (hoveredSet.has(primary.id) || pairKeys.some(k => hoveredSet.has(k)))) ||
      selected,
    )

    const prev = segments[segments.length - 1]
    if (
      prev &&
      prev.marked &&
      prev.end === a &&
      prev.id === primary.id &&
      prev.state === primary.state &&
      prev.pairKeys.length === pairKeys.length &&
      prev.pairKeys.every((k, idx) => k === pairKeys[idx])
    ) {
      prev.text += sliceText
      prev.end = b
    } else {
      segments.push({
        text: sliceText,
        start: a,
        end: b,
        marked: true,
        id: primary.id,
        state: primary.state,
        pairKeys,
        label: primary.label,
        ariaLabel: primary.ariaLabel,
        selected,
        linked,
      })
    }
  }
  return segments
}

export function buildDiscoverySpans(
  spans: readonly UnknownSpan[] | undefined,
  norm?: string,
): HighlightSpan[] {
  if (!spans?.length) return []
  const targetNorm = norm?.toLowerCase()
  const out: HighlightSpan[] = []
  for (const sp of spans) {
    if (targetNorm && sp.norm.toLowerCase() !== targetNorm) continue
    out.push({
      id: `discovery:${sp.start}:${sp.end}`,
      start: sp.start,
      end: sp.end,
      state: 'discovery',
      pairKey: `discovery:${sp.start}:${sp.end}`,
      label: sp.text,
      ariaLabel: `${tr('疑似新名 ')}${sp.text}`,
    })
  }
  return out
}

// Compatibility for cached/legacy discovery payloads that predate real spans.
export function legacyDiscoverySpans(text: string, variants: readonly string[]): HighlightSpan[] {
  const needles = variants.filter(Boolean).sort((a, b) => b.length - a.length)
    .map(v => v.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  if (!text || !needles.length) return []
  const pattern = new RegExp('(?<![\\p{L}\\p{M}])(' + needles.join('|') + ')(?![\\p{L}\\p{M}])', 'gu')
  const spans: HighlightSpan[] = []
  for (let match = pattern.exec(text); match; match = pattern.exec(text)) {
    const start = Array.from(text.slice(0, match.index)).length
    const width = Array.from(match[0]).length
    const id = `discovery:${start}:${start + width}`
    spans.push({
      id,
      start,
      end: start + width,
      state: 'discovery',
      pairKey: id,
      label: match[0],
      ariaLabel: `${tr('疑似新名 ')}${match[0]}`,
    })
  }
  return spans
}

function classifyPositionForRow(
  p: HighlightablePosition,
  row: HighlightableRow,
): HighlightState | null {
  const reasons = row.reason_codes || []
  const isConflictRow = Boolean(
    row.invalid_binding ||
    row.status === 'wrong' ||
    reasons.includes('ui_identity_conflict'),
  )
  const isConfirmedRow = row.status === 'approved' || row.status === 'linked'
  const isIgnoredRow = row.status === 'ignored'
  const isUiSpeaker = reasons.includes('ui_speaker_label')

  if (isIgnoredRow) return null

  if (p.decision === 'ordinary' || p.decision === 'omitted') {
    if (isUiSpeaker && p.excluded) {
      return isConflictRow ? 'conflict' : 'pending'
    }
    return null
  }
  if (p.excluded && p.origin === 'rule') {
    return isUiSpeaker ? 'pending' : null
  }

  if (isPending(p)) {
    return isConflictRow ? 'conflict' : 'pending'
  }

  if (p.decision === 'bind' || p.decision === 'pronoun') {
    if (isConflictRow) return 'conflict'
    if (isConfirmedRow || p.origin === 'manual' || p.origin === 'legacy') return 'confirmed'
    if (row.confidence === 'low') return 'pending'
    return 'ready'
  }

  return null
}

function resolvePositionTargetRange(
  p: HighlightablePosition,
  targetText: string,
  targetMode: 'before' | 'raw',
  rawText: string,
): { start: number; end: number } | null {
  const len = Array.from(targetText).length
  if (!len) return null

  if (targetMode === 'before') {
    if (isValidCodePointSpan(len, p.rendered_target_start, p.rendered_target_end)) {
      return { start: p.rendered_target_start!, end: p.rendered_target_end! }
    }
    if (targetText !== rawText) return null
    if (isValidCodePointSpan(len, p.target_start, p.target_end)) {
      return { start: p.target_start!, end: p.target_end! }
    }
  } else if (isValidCodePointSpan(len, p.target_start, p.target_end)) {
    return { start: p.target_start!, end: p.target_end! }
  }

  if (p.target && p.target_n >= 1) {
    const match = textOccurrences(targetText, p.target)[p.target_n - 1]
    if (match) return { start: match.start, end: match.end }
  }
  return null
}

function spansFromParts(
  parts: readonly { text: string; marked: boolean }[],
  state: HighlightState,
  prefix: string,
): HighlightSpan[] {
  const spans: HighlightSpan[] = []
  let cursor = 0
  let markIdx = 0
  for (const part of parts) {
    const width = Array.from(part.text).length
    if (part.marked && width > 0) {
      const id = `${prefix}:${markIdx}`
      spans.push({
        id,
        start: cursor,
        end: cursor + width,
        state,
        pairKey: id,
        label: part.text,
      })
      markIdx++
    }
    cursor += width
  }
  return spans
}

// 反查没有原文对应位置。仅复用服务端命中的码点区间，已选中的关联优先。
export function buildReverseHighlights(
  text: string, spans?: readonly ReverseSpan[], occupied: readonly HighlightSpan[] = [],
): HighlightSpan[] {
  if (!text || !spans?.length) return []
  const chars = Array.from(text)
  const result: HighlightSpan[] = []
  for (const span of spans) {
    const { start, end } = span
    if (!isValidCodePointSpan(chars.length, start, end) || chars.slice(start, end).join('') !== span.text) continue
    if (occupied.some(mark => start < mark.end && end > mark.start)) continue
    result.push({
      id: `reverse:${start}:${end}`, start, end, state: 'pending',
      label: span.text, ariaLabel: `${tr('仅译文命中')} ${span.text}`,
    })
  }
  return result
}

export function buildRowHighlights(
  row: HighlightableRow,
  options: { targetMode?: 'before' | 'raw' } = {},
): { source: HighlightSpan[]; target: HighlightSpan[] } {
  const targetMode = options.targetMode ?? 'before'
  const original = row.original || ''
  const rawText = row.raw || ''
  const targetText = targetMode === 'before' ? (row.before ?? rawText) : rawText
  const origLen = Array.from(original).length
  const source: HighlightSpan[] = []
  const target: HighlightSpan[] = []

  const positions = row.positions
  if (positions?.length) {
    for (const p of positions) {
      const state = classifyPositionForRow(p, row)
      if (!state) continue
      if (!isValidCodePointSpan(origLen, p.start, p.end)) continue
      const key = p.occurrence_id || `pos:${p.start}:${p.end}`
      source.push({
        id: key,
        start: p.start,
        end: p.end,
        state,
        pairKey: key,
        label: p.source,
        ariaLabel: `${p.source}${tr(' 第 ')}${p.source_n}${tr(' 处')}`,
      })
      if (targetText && (p.decision === 'bind' || p.decision === 'pronoun')) {
        const range = resolvePositionTargetRange(p, targetText, targetMode, rawText)
        if (range) {
          target.push({
            id: `${key}:target`,
            start: range.start,
            end: range.end,
            state,
            pairKey: key,
            label: p.target || Array.from(targetText).slice(range.start, range.end).join(''),
            ariaLabel: `${tr('译文对应 ')}${p.source}${tr(' 第 ')}${p.source_n}${tr(' 处')}`,
          })
        }
      }
    }
  } else {
    const reasons = row.reason_codes || []
    const isConflictRow = Boolean(
      row.invalid_binding || row.status === 'wrong' || reasons.includes('ui_identity_conflict'),
    )
    const isConfirmedRow = row.status === 'approved' || row.status === 'linked'
    const isReadyRow =
      (row.status === 'rule' || row.status === 'bind') &&
      row.confidence !== 'low' &&
      (row.links?.length ?? 0) > 0 &&
      !row.linked
    const fallbackState: HighlightState | null =
      row.status === 'ignored'
        ? null
        : isConflictRow
          ? 'conflict'
          : isConfirmedRow
            ? 'confirmed'
            : isReadyRow
              ? 'ready'
              : row.status === 'uncertain' || row.status === 'partial'
                ? 'pending'
                : null

    if (fallbackState && row.links?.length) {
      row.links.forEach((link, idx) => {
        const key = `link:${idx}`
        const sMatch = textOccurrences(original, link.source)[link.source_n - 1]
        if (sMatch) {
          source.push({
            id: key,
            start: sMatch.start,
            end: sMatch.end,
            state: fallbackState,
            pairKey: key,
            label: link.source,
            ariaLabel: `${link.source}${tr(' 第 ')}${link.source_n}${tr(' 处')}`,
          })
        }
        if (targetText && targetText === rawText && link.target && link.target_n >= 1) {
          const tMatch = textOccurrences(targetText, link.target)[link.target_n - 1]
          if (tMatch) {
            target.push({
              id: `${key}:target`,
              start: tMatch.start,
              end: tMatch.end,
              state: fallbackState,
              pairKey: key,
              label: link.target,
              ariaLabel: `${tr('译文对应 ')}${link.source}${tr(' 第 ')}${link.source_n}${tr(' 处')}`,
            })
          }
        }
      })
    } else if (fallbackState) {
      if (row.source_parts?.length) {
        source.push(...spansFromParts(row.source_parts, fallbackState, 'source-part'))
      }
      if (targetText && row.target_parts?.length && row.target_parts.map(part => part.text).join('') === targetText) {
        target.push(...spansFromParts(row.target_parts, fallbackState, 'target-part'))
      }
    }
  }

  if (targetText === rawText && row.is_translated !== false && row.status === 'uncertain') {
    target.push(...buildReverseHighlights(targetText, row.reverse_spans, target))
  }

  // Always include real unknown_spans (purple discovery highlights) without swallowing known spans.
  if (row.unknown_spans?.length) {
    source.push(...buildDiscoverySpans(row.unknown_spans))
  }

  return { source, target }
}

export function classifyEditorPosition(
  p: NameReviewPosition,
  raw: string,
  editedIds?: ReadonlySet<string>,
  confirmed = false,
): HighlightState | null {
  // Excluded / ordinary / omitted positions are never highlighted.
  if (p.decision === 'ordinary' || p.decision === 'omitted') return null
  if (isPending(p)) return 'pending'
  if (needsRole(p.decision)) {
    if (needsOverride(p) && !p.override) return 'conflict'
    if (!p.id) return 'pending'
    if (raw && p.decision === 'bind') {
      const targetMatch = textOccurrences(raw, p.target)[p.target_n - 1]
      if (!targetMatch) return 'pending'
    }
    if (confirmed || editedIds?.has(p.occurrence_id) || p.origin === 'manual' || p.origin === 'legacy') {
      return 'confirmed'
    }
    return 'ready'
  }
  return null
}

export function buildEditorHighlights(
  original: string,
  raw: string,
  positions: readonly NameReviewPosition[],
  options: { editedIds?: ReadonlySet<string>; confirmed?: boolean; reverseSpans?: ReverseSpan[] } = {},
): { source: HighlightSpan[]; target: HighlightSpan[] } {
  const origLen = Array.from(original).length
  const source: HighlightSpan[] = []
  const target: HighlightSpan[] = []

  for (const p of positions) {
    const state = classifyEditorPosition(p, raw, options.editedIds, options.confirmed)
    if (!state) continue
    if (!isValidCodePointSpan(origLen, p.start, p.end)) continue
    source.push({
      id: p.occurrence_id,
      start: p.start,
      end: p.end,
      state,
      pairKey: p.occurrence_id,
      label: p.source,
      ariaLabel: `${p.source}${tr(' 第 ')}${p.source_n}${tr(' 处')}`,
    })
    if (raw && (p.decision === 'bind' || (p.decision === 'pronoun' && p.target))) {
      const match = textOccurrences(raw, p.target)[p.target_n - 1]
      if (match) {
        target.push({
          id: `${p.occurrence_id}:target`,
          start: match.start,
          end: match.end,
          state,
          pairKey: p.occurrence_id,
          label: p.target,
          ariaLabel: `${tr('译文 ')}${p.target}${tr(' 第 ')}${p.target_n}${tr(' 处')}`,
        })
      }
    }
  }
  if (!options.confirmed) target.push(...buildReverseHighlights(raw, options.reverseSpans, target))
  return { source, target }
}

interface PreviewReplacement {
  start: number
  end: number
  value: string
  id: number
  pairKey: string
  state: HighlightState
}

function replaceWithHighlights(
  text: string,
  replacements: PreviewReplacement[],
): { text: string; spans: HighlightSpan[] } | null {
  const chars = Array.from(text)
  const sorted = [...replacements].sort((a, b) => a.start - b.start || a.end - b.end)
  let cursor = 0
  let outLen = 0
  let outText = ''
  const outSpans: HighlightSpan[] = []
  let previous: PreviewReplacement | undefined
  let previousSpan: HighlightSpan | undefined

  for (const rep of sorted) {
    if (rep.start < cursor) {
      if (
        previous &&
        previousSpan &&
        rep.start === previous.start &&
        rep.end === previous.end &&
        rep.id === previous.id
      ) {
        const keys = previousSpan.pairKeys ? [...previousSpan.pairKeys] : [previousSpan.pairKey || previousSpan.id]
        if (!keys.includes(rep.pairKey)) keys.push(rep.pairKey)
        previousSpan.pairKeys = keys
        if (HIGHLIGHT_PRIORITY[rep.state] > HIGHLIGHT_PRIORITY[previousSpan.state]) {
          previousSpan.state = rep.state
        }
        continue
      }
      return null
    }
    const literal = chars.slice(cursor, rep.start).join('')
    outText += literal
    outLen += rep.start - cursor
    const valWidth = Array.from(rep.value).length
    const span: HighlightSpan = {
      id: `preview:${rep.pairKey}:${outLen}`,
      start: outLen,
      end: outLen + valWidth,
      state: rep.state,
      pairKey: rep.pairKey,
      pairKeys: [rep.pairKey],
      label: rep.value,
    }
    outSpans.push(span)
    outText += rep.value
    outLen += valWidth
    cursor = rep.end
    previous = rep
    previousSpan = span
  }
  outText += chars.slice(cursor).join('')
  return { text: outText, spans: outSpans }
}

export function buildPreviewWithHighlights(
  original: string,
  raw: string,
  positions: readonly NameReviewPosition[],
  displayName: (id: number) => string,
  options: { editedIds?: ReadonlySet<string>; confirmed?: boolean } = {},
): {
  sourceText: string | null
  sourceSpans: HighlightSpan[]
  targetText: string | null
  targetSpans: HighlightSpan[]
} {
  const sourceReps: PreviewReplacement[] = []
  const targetReps: PreviewReplacement[] = []

  for (const p of positions) {
    if (!needsRole(p.decision)) continue
    const value = displayName(p.id)
    if (!value) continue
    const state = classifyEditorPosition(p, raw, options.editedIds, options.confirmed) || 'confirmed'
    const sourceMatch = textOccurrences(original, p.source)[p.source_n - 1]
    if (sourceMatch && sourceMatch.start === p.start && sourceMatch.end === p.end) {
      sourceReps.push({
        start: sourceMatch.start,
        end: sourceMatch.end,
        value,
        id: p.id,
        pairKey: p.occurrence_id,
        state,
      })
    }
    if (raw && p.decision === 'bind') {
      const targetMatch = textOccurrences(raw, p.target)[p.target_n - 1]
      if (targetMatch) {
        targetReps.push({
          start: targetMatch.start,
          end: targetMatch.end,
          value,
          id: p.id,
          pairKey: p.occurrence_id,
          state,
        })
      }
    }
  }

  const src = replaceWithHighlights(original, sourceReps)
  const dst = replaceWithHighlights(raw, targetReps)
  return {
    sourceText: src ? src.text : null,
    sourceSpans: src ? src.spans : [],
    targetText: dst ? dst.text : null,
    targetSpans: dst ? dst.spans : [],
  }
}

const WORD_CHAR_RE = /[\p{L}\p{M}\p{N}]/u
const SPACELESS_RE = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}]/u

function hasWordBoundaryAt(chars: readonly string[], start: number, end: number, term: string): boolean {
  if (SPACELESS_RE.test(term)) return true
  const left = start > 0 ? chars[start - 1]! : ''
  const right = end < chars.length ? chars[end]! : ''
  if (left && WORD_CHAR_RE.test(left)) return false
  if (right && WORD_CHAR_RE.test(right)) return false
  return true
}

export function buildContextHighlights(
  contextLine: string,
  row: HighlightableRow,
): HighlightSpan[] {
  if (!contextLine) return []
  const chars = Array.from(contextLine)
  const termStates = new Map<string, HighlightState>()

  const addTerm = (term: string, state: HighlightState) => {
    const clean = term.trim()
    if (!clean) return
    const existing = termStates.get(clean)
    if (!existing || HIGHLIGHT_PRIORITY[state] > HIGHLIGHT_PRIORITY[existing]) {
      termStates.set(clean, state)
    }
  }

  if (row.positions?.length) {
    for (const p of row.positions) {
      const state = classifyPositionForRow(p, row)
      if (state) addTerm(p.source, state)
    }
  } else if (row.links?.length) {
    const fallbackState: HighlightState =
      row.status === 'approved' || row.status === 'linked'
        ? 'confirmed'
        : row.invalid_binding || row.status === 'wrong'
          ? 'conflict'
          : row.status === 'rule' || row.status === 'bind'
            ? 'ready'
            : 'pending'
    for (const l of row.links) addTerm(l.source, fallbackState)
  } else if (row.hits?.length) {
    const fallbackState: HighlightState =
      row.status === 'approved' || row.status === 'linked'
        ? 'confirmed'
        : row.invalid_binding || row.status === 'wrong'
          ? 'conflict'
          : 'pending'
    for (const h of row.hits) addTerm(h, fallbackState)
  }

  if (row.unknown_spans?.length) {
    for (const u of row.unknown_spans) addTerm(u.text, 'discovery')
  } else if (row.discovery_refs?.length) {
    for (const w of row.discovery_refs) addTerm(w, 'discovery')
  }

  if (!termStates.size) return []

  const terms = Array.from(termStates.entries()).sort(
    (a, b) => Array.from(b[0]).length - Array.from(a[0]).length,
  )
  const occupied: [number, number][] = []
  const spans: HighlightSpan[] = []

  for (const [term, state] of terms) {
    const matches = textOccurrences(contextLine, term)
    for (const m of matches) {
      if (!hasWordBoundaryAt(chars, m.start, m.end, term)) continue
      if (occupied.some(([a, b]) => m.start < b && a < m.end)) continue
      occupied.push([m.start, m.end])
      spans.push({
        id: `ctx:${m.start}:${m.end}`,
        start: m.start,
        end: m.end,
        state,
        pairKey: `ctx:${m.start}:${m.end}`,
        label: term,
      })
    }
  }

  return spans.sort((a, b) => a.start - b.start || a.end - b.end)
}
