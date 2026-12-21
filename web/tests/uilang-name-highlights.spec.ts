import { describe, expect, it } from 'vitest'
import {
  buildContextHighlights,
  buildDiscoverySpans,
  buildEditorHighlights,
  buildHighlightSegments,
  buildPreviewWithHighlights,
  buildRowHighlights,
  classifyEditorPosition,
  isValidCodePointSpan,
  legacyDiscoverySpans,
  windowTextAndSpans,
  type HighlightSpan,
  type HighlightableRow,
} from '../src/lib/nameHighlights'
import type { NameReviewPosition } from '../src/lib/nameReviewPositions'

function pos(overrides: Partial<NameReviewPosition> = {}): NameReviewPosition {
  return {
    occurrence_id: 'occ-1',
    source: 'Alice',
    source_n: 1,
    start: 0,
    end: 5,
    candidates: [1],
    decision: 'bind',
    id: 1,
    target: '爱丽丝',
    target_n: 1,
    excluded: false,
    origin: 'rule',
    reason: '',
    ...overrides,
  }
}

describe('nameHighlights 边界与窗口切片', () => {
  it('校验码点区间边界，拒绝非法/越界/非整数索引', () => {
    expect(isValidCodePointSpan(5, 0, 5)).toBe(true)
    expect(isValidCodePointSpan(5, 2, 3)).toBe(true)
    expect(isValidCodePointSpan(5, undefined, 3)).toBe(false)
    expect(isValidCodePointSpan(5, 0, undefined)).toBe(false)
    expect(isValidCodePointSpan(5, 0.5, 3)).toBe(false)
    expect(isValidCodePointSpan(5, -1, 2)).toBe(false)
    expect(isValidCodePointSpan(5, 3, 3)).toBe(false)
    expect(isValidCodePointSpan(5, 4, 2)).toBe(false)
    expect(isValidCodePointSpan(5, 0, 6)).toBe(false)
  })

  it('无有效命中时截断超长文本，保留末尾省略号', () => {
    const res = windowTextAndSpans('abcdefghij', [], 6)
    expect(res).toEqual({
      text: 'abcde…',
      spans: [],
      truncatedStart: false,
      truncatedEnd: true,
    })
  })

  it('maxLength 无效或文本未超限时原样返回并过滤越界区间', () => {
    const valid: HighlightSpan = { id: 'a', start: 0, end: 3, state: 'ready' }
    const bad: HighlightSpan = { id: 'b', start: 0, end: 99, state: 'conflict' }
    expect(windowTextAndSpans('hello', [valid, bad], 0)).toEqual({
      text: 'hello',
      spans: [valid],
      truncatedStart: false,
      truncatedEnd: false,
    })
    expect(windowTextAndSpans('hello', [valid, bad], 10).spans).toEqual([valid])
  })

  it('窗口聚焦支持按 pairKeys 定位、长命中贴左以及贴尾回退', () => {
    const text = '0123456789abcdefghijKLMNOPQRST'
    const spans: HighlightSpan[] = [
      { id: 'first', start: 2, end: 5, state: 'ready', pairKey: 'k1' },
      { id: 'target', start: 25, end: 28, state: 'pending', pairKeys: ['k2', 'k3'] },
    ]
    const nearEnd = windowTextAndSpans(text, spans, 10, ['k3'])
    expect(nearEnd.truncatedStart).toBe(true)
    expect(nearEnd.truncatedEnd).toBe(false)
    expect(nearEnd.text.startsWith('…')).toBe(true)
    expect(nearEnd.spans[0]?.id).toBe('target')

    const wide = windowTextAndSpans('xxLONGTARGETyy', [{ id: 'w', start: 2, end: 12, state: 'pending' }], 6, 'w')
    expect(wide.text.length).toBeLessThanOrEqual(8)
    expect(wide.spans[0]?.id).toBe('w')

    const nearStart = windowTextAndSpans('Alice walked far away from home today', [{ id: 's', start: 0, end: 5, state: 'ready' }], 12)
    expect(nearStart.truncatedStart).toBe(false)
    expect(nearStart.truncatedEnd).toBe(true)
    expect(nearStart.text.endsWith('…')).toBe(true)
  })

  it('空文本与无有效区间时返回预期片段', () => {
    expect(buildHighlightSegments('', [])).toEqual([])
    expect(buildHighlightSegments('hello', [{ id: 'bad', start: 10, end: 20, state: 'ready' }])).toEqual([
      {
        text: 'hello',
        start: 0,
        end: 5,
        marked: false,
        pairKeys: [],
        selected: false,
        linked: false,
      },
    ])
  })

  it('支持 hoveredKey 触发 linked 且不污染 selected，并去重合并 pairKeys', () => {
    const spans: HighlightSpan[] = [
      { id: 's1', start: 0, end: 4, state: 'ready', pairKey: 'p1', pairKeys: ['p1', 'p2'] },
      { id: 's2', start: 0, end: 4, state: 'pending', pairKey: 'p2', pairKeys: ['p2', 'p3'] },
    ]
    const segs = buildHighlightSegments('Rose garden', spans, { hoveredKey: 'p3' })
    expect(segs[0]).toMatchObject({
      text: 'Rose',
      marked: true,
      id: 's2',
      state: 'pending',
      pairKeys: ['p2', 'p3', 'p1'],
      selected: false,
      linked: true,
    })
    expect(segs[1]).toMatchObject({ text: ' garden', marked: false })
  })

  it('同一区间被同一主 span 覆盖切分时合并相邻高亮片段', () => {
    const spans: HighlightSpan[] = [
      { id: 'outer', start: 0, end: 10, state: 'conflict', pairKey: 'o' },
      { id: 'inner', start: 3, end: 6, state: 'confirmed', pairKey: 'i' },
    ]
    const segs = buildHighlightSegments('0123456789', spans)
    // inner 优先级低于 outer，因此 0..3 与 6..10 为 outer，中间因 pairKeys 多了 i 而拆开
    expect(segs.map(s => [s.text, s.state, s.pairKeys])).toEqual([
      ['012', 'conflict', ['o']],
      ['345', 'conflict', ['o', 'i']],
      ['6789', 'conflict', ['o']],
    ])
  })
})

describe('nameHighlights 疑似新名与旧版兼容', () => {
  it('buildDiscoverySpans 处理空数组、无过滤和按 norm 过滤', () => {
    expect(buildDiscoverySpans(undefined)).toEqual([])
    expect(buildDiscoverySpans([])).toEqual([])
    const input = [
      { start: 0, end: 5, text: 'Vance', norm: 'vance' },
      { start: 10, end: 16, text: 'Avalon', norm: 'avalon' },
    ]
    expect(buildDiscoverySpans(input).map(s => s.id)).toEqual(['discovery:0:5', 'discovery:10:16'])
    expect(buildDiscoverySpans(input, 'AVALON').map(s => s.label)).toEqual(['Avalon'])
  })

  it('legacyDiscoverySpans 转义正则特殊字符、优先长词并按码点计偏移', () => {
    expect(legacyDiscoverySpans('', ['Alice'])).toEqual([])
    expect(legacyDiscoverySpans('Alice', ['', ''])).toEqual([])
    const text = '😀 Met A.B+C and A.B+C2, not xA.B+Cy'
    const spans = legacyDiscoverySpans(text, ['A.B', 'A.B+C', 'A.B+C2'])
    expect(spans.map(s => [s.start, s.end, s.label])).toEqual([
      [6, 11, 'A.B+C'],
      [16, 22, 'A.B+C2'],
    ])
  })
})

describe('nameHighlights 行级分类与兜底路径', () => {
  it('ignored 行忽略所有高亮，ui_speaker_label 保留 excluded 项并区分冲突态', () => {
    const ignored: HighlightableRow = {
      original: 'Alice',
      status: 'ignored',
      positions: [pos({ decision: 'bind' })],
    }
    expect(buildRowHighlights(ignored).source).toEqual([])

    const uiSpeaker: HighlightableRow = {
      original: 'Guard',
      status: 'uncertain',
      reason_codes: ['ui_speaker_label'],
      positions: [
        pos({ occurrence_id: 'u1', source: 'Guard', decision: 'ordinary', excluded: true, origin: 'rule' }),
      ],
    }
    expect(buildRowHighlights(uiSpeaker).source[0]?.state).toBe('pending')

    const uiSpeakerConflict: HighlightableRow = {
      ...uiSpeaker,
      status: 'wrong',
    }
    expect(buildRowHighlights(uiSpeakerConflict).source[0]?.state).toBe('conflict')

    const excludedRuleSpeaker: HighlightableRow = {
      original: 'Guard',
      status: 'uncertain',
      reason_codes: ['ui_speaker_label'],
      positions: [
        pos({ occurrence_id: 'u2', source: 'Guard', decision: 'bind', excluded: true, origin: 'rule' }),
      ],
    }
    expect(buildRowHighlights(excludedRuleSpeaker).source[0]?.state).toBe('pending')
  })

  it('低置信度规则绑定标记为 pending，常规规则标记为 ready，越界或无 occurrence_id 安全处理', () => {
    const row: HighlightableRow = {
      original: 'Alice saw Bob',
      raw: '爱丽丝看见鲍勃',
      before: '爱丽丝看见鲍勃',
      status: 'rule',
      confidence: 'low',
      positions: [
        pos({ occurrence_id: '', source: 'Alice', start: 0, end: 5, target_start: 0, target_end: 3 }),
        pos({ occurrence_id: 'bad', source: 'X', start: 100, end: 105 }),
      ],
    }
    const res = buildRowHighlights(row)
    expect(res.source).toHaveLength(1)
    expect(res.source[0]).toMatchObject({ id: 'pos:0:5', state: 'pending' })
    expect(res.target[0]).toMatchObject({ id: 'pos:0:5:target', start: 0, end: 3, state: 'pending' })
  })

  it('before 模式优先使用 rendered_target，其次在未改写时回退 target_start 或文本匹配', () => {
    const row: HighlightableRow = {
      original: 'Alice and Bob',
      raw: '爱丽丝和鲍勃',
      before: '（改）爱丽丝和鲍勃',
      status: 'rule',
      positions: [
        pos({
          occurrence_id: 'r1',
          source: 'Alice',
          start: 0,
          end: 5,
          rendered_target_start: 3,
          rendered_target_end: 6,
          target: '爱丽丝',
          target_n: 1,
        }),
        pos({
          occurrence_id: 'r2',
          source: 'Bob',
          source_n: 1,
          start: 10,
          end: 13,
          target: '鲍勃',
          target_n: 1,
        }),
      ],
    }
    const res = buildRowHighlights(row)
    // before 与 raw 不同且缺少 rendered_target_start/end 时，r2 不应猜测配对
    expect(res.target.map(t => [t.pairKey, t.start, t.end])).toEqual([
      ['r1', 3, 6],
    ])
    const rawRes = buildRowHighlights(row, { targetMode: 'raw' })
    expect(rawRes.target.map(t => [t.pairKey, t.start, t.end])).toEqual([
      ['r1', 0, 3],
      ['r2', 4, 6],
    ])
  })

  it('无 positions 时按状态兜底 links 和 parts，并保护 ignored/不匹配 target_parts', () => {
    const ready: HighlightableRow = {
      original: 'Alice left',
      raw: '爱丽丝走了',
      before: '爱丽丝走了',
      status: 'rule',
      confidence: 'high',
      linked: false,
      links: [{ source: 'Alice', source_n: 1, id: 1, target: '爱丽丝', target_n: 1 }],
    }
    const readyRes = buildRowHighlights(ready)
    expect(readyRes.source[0]?.state).toBe('ready')
    expect(readyRes.target[0]?.state).toBe('ready')

    const conflict: HighlightableRow = {
      original: 'Alice left',
      raw: '爱丽丝走了',
      status: 'wrong',
      source_parts: [{ text: 'Alice', marked: true }, { text: ' left', marked: false }],
      target_parts: [{ text: '错误的译文', marked: true }],
    }
    const conflictRes = buildRowHighlights(conflict)
    expect(conflictRes.source[0]?.state).toBe('conflict')
    expect(conflictRes.target).toEqual([])

    const ignored: HighlightableRow = {
      original: 'Alice',
      status: 'ignored',
      links: [{ source: 'Alice', source_n: 1, id: 1, target: '爱丽丝', target_n: 1 }],
    }
    expect(buildRowHighlights(ignored)).toEqual({ source: [], target: [] })
  })
})

describe('nameHighlights 编辑器、预览与上下文高亮', () => {
  it('classifyEditorPosition 覆盖普通词、待定、缺少 override 冲突、缺 id、目标缺失与手动确认', () => {
    expect(classifyEditorPosition(pos({ decision: 'ordinary' }), '爱丽丝')).toBeNull()
    expect(classifyEditorPosition(pos({ decision: 'omitted' }), '爱丽丝')).toBeNull()
    expect(classifyEditorPosition(pos({ decision: 'pending' }), '爱丽丝')).toBe('pending')
    expect(
      classifyEditorPosition(pos({ occurrence_id: 'manual:0:5', decision: 'bind', override: false }), '爱丽丝'),
    ).toBe('conflict')
    expect(
      classifyEditorPosition(pos({ decision: 'bind', origin: 'rule', candidates: [2], id: 1, override: false }), '爱丽丝'),
    ).toBe('conflict')
    expect(classifyEditorPosition(pos({ id: 0 }), '爱丽丝')).toBe('pending')
    expect(classifyEditorPosition(pos({ target: '不存在' }), '爱丽丝')).toBe('pending')
    expect(classifyEditorPosition(pos({ origin: 'manual' }), '爱丽丝')).toBe('confirmed')
    expect(classifyEditorPosition(pos({}), '爱丽丝', new Set(['occ-1']))).toBe('confirmed')
    expect(classifyEditorPosition(pos({}), '爱丽丝')).toBe('ready')
  })

  it('buildEditorHighlights 正确联动 pronoun 目标并跳过越界位置', () => {
    const res = buildEditorHighlights('Alice met her', '爱丽丝见到她', [
      pos({ occurrence_id: 'p1', source: 'Alice', start: 0, end: 5, target: '爱丽丝', target_n: 1 }),
      pos({ occurrence_id: 'p2', source: 'her', start: 10, end: 13, decision: 'pronoun', target: '她', target_n: 1 }),
      pos({ occurrence_id: 'p3', source: 'ghost', start: 20, end: 25 }),
    ])
    expect(res.source.map(s => s.id)).toEqual(['p1', 'p2'])
    expect(res.target.map(t => t.pairKey)).toEqual(['p1', 'p2'])
  })

  it('buildPreviewWithHighlights 合并同区间同角色替换并升级优先级，重叠时返回 null', () => {
    const merged = buildPreviewWithHighlights(
      'Alice left',
      '爱丽丝走了',
      [
        pos({ occurrence_id: 'a1', source: 'Alice', start: 0, end: 5, origin: 'manual', target: '爱丽丝', target_n: 1 }),
        pos({ occurrence_id: 'a2', source: 'Alice', start: 0, end: 5, origin: 'rule', target: '爱丽丝', target_n: 1 }),
        pos({ occurrence_id: 'skip1', decision: 'ordinary' }),
        pos({ occurrence_id: 'skip2', id: 99 }),
      ],
      id => (id === 1 ? '亚历丝' : ''),
    )
    expect(merged.sourceText).toBe('亚历丝 left')
    expect(merged.sourceSpans[0]?.pairKeys).toEqual(['a1', 'a2'])
    expect(merged.sourceSpans[0]?.state).toBe('ready')
    expect(merged.targetText).toBe('亚历丝走了')
    expect(merged.targetSpans[0]?.pairKeys).toEqual(['a1', 'a2'])

    const overlap = buildPreviewWithHighlights(
      'Alice left',
      '爱丽丝走了',
      [
        pos({ occurrence_id: 'o1', source: 'Alice', start: 0, end: 5 }),
        pos({ occurrence_id: 'o2', source: 'lice ', start: 1, end: 6 }),
      ],
      () => '亚历丝',
    )
    expect(overlap.sourceText).toBeNull()
    expect(overlap.sourceSpans).toEqual([])
  })

  it('buildContextHighlights 覆盖 links、hits、discovery_refs、CJK 无边界限制与重叠占用', () => {
    expect(buildContextHighlights('', { original: 'Alice', status: 'rule' })).toEqual([])
    expect(buildContextHighlights('Nothing here', { original: 'Alice', status: 'ignored' })).toEqual([])

    const fromLinks = buildContextHighlights('Alice and Alicia met New Avalon.', {
      original: 'Alice met New Avalon.',
      status: 'approved',
      links: [{ source: 'Alice', source_n: 1, id: 1, target: '爱丽丝', target_n: 1 }],
      discovery_refs: ['New Avalon'],
    })
    expect(fromLinks.map(s => [s.label, s.state])).toEqual([
      ['Alice', 'confirmed'],
      ['New Avalon', 'discovery'],
    ])

    const fromHitsCjk = buildContextHighlights('梅见到了梅子', {
      original: '梅',
      status: 'wrong',
      hits: ['梅'],
    })
    expect(fromHitsCjk.map(s => [s.start, s.end, s.state])).toEqual([
      [0, 1, 'conflict'],
      [4, 5, 'conflict'],
    ])

    const fromRuleHits = buildContextHighlights('Bob called Bob.', {
      original: 'Bob',
      status: 'partial',
      hits: ['Bob'],
    })
    expect(fromRuleHits.every(s => s.state === 'pending')).toBe(true)

    const readyLinks = buildContextHighlights('Eve arrived.', {
      original: 'Eve',
      status: 'rule',
      links: [{ source: 'Eve', source_n: 1, id: 3, target: '伊芙', target_n: 1 }],
    })
    expect(readyLinks[0]?.state).toBe('ready')

    // 同一词多状态取高优先级；拒绝左右紧贴字母的假命中；unknown_spans 叠加且跳过空词
    const priorityAndBoundary = buildContextHighlights('xAlice Alice Alicex Lord Vance', {
      original: 'Alice Lord Vance',
      status: 'uncertain',
      positions: [
        pos({ occurrence_id: 'c1', source: 'Alice', decision: 'bind', origin: 'manual' }),
        pos({ occurrence_id: 'c2', source: 'Alice', decision: 'pending' }),
        pos({ occurrence_id: 'c3', source: '   ', decision: 'pending' }),
        pos({ occurrence_id: 'c4', source: 'left', decision: 'ordinary' }),
      ],
      unknown_spans: [{ start: 0, end: 10, text: 'Lord Vance', norm: 'lord vance' }],
    })
    expect(priorityAndBoundary.map(s => [s.label, s.state])).toEqual([
      ['Alice', 'pending'],
      ['Lord Vance', 'discovery'],
    ])

    // links 冲突与待定态，hits 已确认态
    const conflictLinks = buildContextHighlights('Jack spoke.', {
      original: 'Jack',
      status: 'wrong',
      links: [{ source: 'Jack', source_n: 1, id: 4, target: '杰克', target_n: 1 }],
    })
    expect(conflictLinks[0]?.state).toBe('conflict')

    const approvedHits = buildContextHighlights('Mina smiled.', {
      original: 'Mina',
      status: 'approved',
      hits: ['Mina'],
    })
    expect(approvedHits[0]?.state).toBe('confirmed')
  })
})
