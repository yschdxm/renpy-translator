import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import NameHighlight from '../src/components/NameHighlight.vue'
import NameReviewPositionEditor from '../src/components/NameReviewPositionEditor.vue'
import {
  buildContextHighlights,
  buildDiscoverySpans,
  buildHighlightSegments,
  buildRowHighlights,
  type HighlightSpan,
  type HighlightableRow,
} from '../src/lib/nameHighlights'
import type { NameReviewPosition } from '../src/lib/nameReviewPositions'

describe('nameHighlights core', () => {
  it('仅译文命中只标记与当前内容一致的码点区间，手动编辑时仍可见', () => {
    const row: HighlightableRow = {
      original: '…', raw: '😀 诺瓦 [诺瓦] 诺瓦', status: 'uncertain', reason_codes: ['reverse_only'],
      reverse_spans: [{ start: 2, end: 4, text: '诺瓦' }, { start: 10, end: 12, text: '诺瓦' }],
    }
    const { source, target } = buildRowHighlights(row)
    expect(source).toEqual([])
    expect(target.map(s => [s.start, s.end, s.state])).toEqual([[2, 4, 'pending'], [10, 12, 'pending']])
    expect(buildRowHighlights({ ...row, before: '另一译文' }).target).toEqual([])
    expect(buildRowHighlights({ ...row, raw: '😀 错误', positions: [] }).target).toEqual([])
    expect(buildRowHighlights({ ...row, status: 'ignored' }).target).toEqual([])
    const wrapper = mount(NameReviewPositionEditor, { props: {
      original: row.original, raw: row.raw!, positions: [], existingLinks: [], roles: [], displayName: () => '',
      disabled: false, saving: false, reverseSpans: row.reverse_spans,
    } })
    expect(wrapper.findAll('.position-text .nh-state-pending').map(el => el.text())).toEqual(['诺瓦', '诺瓦'])
    wrapper.unmount()
  })

  it('slices by Unicode code points with emoji prefix and repeated May without cross-wiring', () => {
    const original = '😀 May saw May and may go'
    const before = '😀 梅看见梅，也许会去'
    const row: HighlightableRow = {
      original,
      raw: before,
      before,
      status: 'partial',
      confidence: 'rule',
      positions: [
        {
          occurrence_id: 'occ-1',
          source: 'May',
          source_n: 1,
          start: 2,
          end: 5,
          candidates: [2],
          decision: 'bind',
          id: 2,
          target: '梅',
          target_n: 1,
          target_start: 2,
          target_end: 3,
          rendered_target_start: 2,
          rendered_target_end: 3,
          excluded: false,
          origin: 'rule',
          reason: '',
        },
        {
          occurrence_id: 'occ-2',
          source: 'May',
          source_n: 2,
          start: 10,
          end: 13,
          candidates: [2],
          decision: 'pending',
          id: 2,
          target: '',
          target_n: 1,
          excluded: false,
          origin: 'rule',
          reason: '待判断',
        },
        {
          occurrence_id: 'occ-3',
          source: 'may',
          source_n: 1,
          start: 18,
          end: 21,
          candidates: [2],
          decision: 'ordinary',
          id: 0,
          target: '',
          target_n: 1,
          excluded: true,
          origin: 'rule',
          reason: '普通词',
        },
      ],
    }

    const { source, target } = buildRowHighlights(row)
    // Excluded ordinary "may" must NOT be highlighted.
    expect(source).toHaveLength(2)
    expect(source[0]).toMatchObject({ id: 'occ-1', start: 2, end: 5, state: 'ready', pairKey: 'occ-1' })
    expect(source[1]).toMatchObject({ id: 'occ-2', start: 10, end: 13, state: 'pending', pairKey: 'occ-2' })
    expect(target).toHaveLength(1)
    expect(target[0]).toMatchObject({ start: 2, end: 3, state: 'ready', pairKey: 'occ-1' })

    const srcSegs = buildHighlightSegments(original, source, { selectedKey: 'occ-1' })
    expect(srcSegs.map(s => s.text).join('')).toBe(original)
    const marked = srcSegs.filter(s => s.marked)
    expect(marked.map(s => [s.text, s.state, s.selected])).toEqual([
      ['May', 'ready', true],
      ['May', 'pending', false],
    ])
  })

  it('merges many-to-one target spans so both source Mays link to one target', () => {
    const original = 'May and May'
    const before = '梅来了'
    const row: HighlightableRow = {
      original,
      raw: before,
      before,
      status: 'approved',
      confidence: 'rule',
      positions: [
        {
          occurrence_id: 'occ-1',
          source: 'May',
          source_n: 1,
          start: 0,
          end: 3,
          candidates: [2],
          decision: 'bind',
          id: 2,
          target: '梅',
          target_n: 1,
          target_start: 0,
          target_end: 1,
          rendered_target_start: 0,
          rendered_target_end: 1,
          excluded: false,
          origin: 'manual',
          reason: '',
        },
        {
          occurrence_id: 'occ-2',
          source: 'May',
          source_n: 2,
          start: 8,
          end: 11,
          candidates: [2],
          decision: 'bind',
          id: 2,
          target: '梅',
          target_n: 1,
          target_start: 0,
          target_end: 1,
          rendered_target_start: 0,
          rendered_target_end: 1,
          excluded: false,
          origin: 'manual',
          reason: '',
        },
      ],
    }

    const { source, target } = buildRowHighlights(row)
    const targetSegs = buildHighlightSegments(before, target, { selectedKey: 'occ-2' })
    expect(targetSegs[0]).toMatchObject({
      text: '梅',
      marked: true,
      state: 'confirmed',
      pairKeys: ['occ-1', 'occ-2'],
      selected: true,
    })

    // Selecting target's pairKeys highlights BOTH source occurrences.
    const srcSegs = buildHighlightSegments(original, source, { selectedKey: targetSegs[0]!.pairKeys })
    const markedSrc = srcSegs.filter(s => s.marked)
    expect(markedSrc).toHaveLength(2)
    expect(markedSrc.every(s => s.selected)).toBe(true)
  })

  it('maps conflict, discovery, and omitted states and resolves overlaps deterministically', () => {
    const row: HighlightableRow = {
      original: 'Alice met New Avalon',
      status: 'wrong',
      invalid_binding: true,
      positions: [
        {
          occurrence_id: 'occ-a',
          source: 'Alice',
          source_n: 1,
          start: 0,
          end: 5,
          candidates: [1],
          decision: 'bind',
          id: 1,
          target: '',
          target_n: 1,
          excluded: false,
          origin: 'rule',
          reason: '',
        },
      ],
      unknown_spans: [{ start: 10, end: 20, text: 'New Avalon', norm: 'new avalon' }],
    }
    const { source } = buildRowHighlights(row)
    expect(source.map(s => [s.start, s.end, s.state])).toEqual([
      [0, 5, 'conflict'],
      [10, 20, 'discovery'],
    ])

    // Partial overlap: conflict > pending > discovery > ready > confirmed, no lost text
    const overlapping: HighlightSpan[] = [
      { id: 'c1', start: 0, end: 6, state: 'confirmed' },
      { id: 'p1', start: 3, end: 9, state: 'conflict' },
    ]
    const segs = buildHighlightSegments('abcdefghi', overlapping)
    expect(segs.map(s => s.text).join('')).toBe('abcdefghi')
    expect(segs.map(s => [s.text, s.state])).toEqual([
      ['abc', 'confirmed'],
      ['def', 'conflict'],
      ['ghi', 'conflict'],
    ])
  })

  it('windows long sentences around hits by code points without splitting emoji', () => {
    const text = '😀'.repeat(60) + ' May ' + '🌟'.repeat(60)
    const spans: HighlightSpan[] = [{ id: 'occ-1', start: 61, end: 64, state: 'pending' }]
    const segs = buildHighlightSegments(text, spans, { maxLength: 30 })
    const rendered = segs.map(s => s.text).join('')
    expect(rendered.startsWith('…')).toBe(true)
    expect(rendered.endsWith('…')).toBe(true)
    expect(rendered).toContain('May')
    expect(segs.find(s => s.marked)?.text).toBe('May')
    // Ensure no lone UTF-16 surrogates exist in rendered snippet
    expect(Array.from(rendered).some(ch => /^[\uD800-\uDFFF]$/.test(ch))).toBe(false)
  })

  it('builds discovery spans from real offsets and context highlights with repeated words', () => {
    const dSpans = buildDiscoverySpans(
      [
        { start: 2, end: 12, text: 'Lord Vance', norm: 'lord vance' },
        { start: 17, end: 27, text: 'New Avalon', norm: 'new avalon' },
      ],
      'lord vance',
    )
    expect(dSpans).toHaveLength(1)
    expect(dSpans[0]).toMatchObject({ start: 2, end: 12, state: 'discovery' })

    const ctxSpans = buildContextHighlights('May met May yesterday.', {
      original: 'May smiled.',
      status: 'uncertain',
      positions: [
        {
          occurrence_id: 'occ-1',
          source: 'May',
          source_n: 1,
          start: 0,
          end: 3,
          candidates: [2],
          decision: 'pending',
          id: 0,
          target: '',
          target_n: 1,
          excluded: false,
          origin: 'rule',
          reason: '',
        },
      ],
    })
    expect(ctxSpans.map(s => [s.start, s.end, s.state])).toEqual([
      [0, 3, 'pending'],
      [8, 11, 'pending'],
    ])
  })
})

describe('NameHighlight.vue', () => {
  it('renders semantic data-state, preserves whitespace, and emits select/hover', async () => {
    const text = '  May\nAlice  '
    const spans: HighlightSpan[] = [
      { id: 'occ-1', start: 2, end: 5, state: 'pending', pairKey: 'occ-1', ariaLabel: 'May 第 1 处' },
      { id: 'occ-2', start: 6, end: 11, state: 'ready', pairKey: 'occ-2', ariaLabel: 'Alice 第 1 处' },
    ]
    const wrapper = mount(NameHighlight, {
      props: { text, spans, selectedKey: 'occ-1', interactive: true },
    })
    expect(wrapper.element.textContent).toBe(text)
    const marks = wrapper.findAll('[data-highlight="true"]')
    expect(marks).toHaveLength(2)
    expect(marks[0]!.attributes('data-state')).toBe('pending')
    expect(marks[0]!.attributes('data-selected')).toBe('true')
    expect(marks[1]!.attributes('data-state')).toBe('ready')
    expect(marks[1]!.attributes('data-selected')).toBe('false')

    await marks[1]!.trigger('click')
    expect(wrapper.emitted('select')?.[0]?.[0]).toMatchObject({ id: 'occ-2', text: 'Alice' })
    await marks[1]!.trigger('mouseenter')
    expect(wrapper.emitted('hover')?.[0]?.[0]).toEqual(['occ-2'])
  })
})

describe('NameReviewPositionEditor.vue highlight integration', () => {
  it('links source and target highlights, skips excluded ordinary May, and updates state live', async () => {
    const positions: NameReviewPosition[] = [
      {
        occurrence_id: 'occ-1',
        source: 'May',
        source_n: 1,
        start: 2,
        end: 5,
        candidates: [2],
        decision: 'bind',
        id: 2,
        target: '梅',
        target_n: 1,
        excluded: false,
        origin: 'rule',
        reason: '',
      },
      {
        occurrence_id: 'occ-2',
        source: 'May',
        source_n: 2,
        start: 10,
        end: 13,
        candidates: [2],
        decision: 'pending',
        id: 2,
        target: '',
        target_n: 1,
        excluded: false,
        origin: 'rule',
        reason: '',
      },
      {
        occurrence_id: 'occ-3',
        source: 'may',
        source_n: 1,
        start: 18,
        end: 21,
        candidates: [2],
        decision: 'ordinary',
        id: 0,
        target: '',
        target_n: 1,
        excluded: true,
        origin: 'rule',
        reason: '普通词',
      },
    ]

    const wrapper = mount(NameReviewPositionEditor, {
      props: {
        original: '😀 May saw May and may go',
        raw: '😀 梅看见梅，也许会去',
        positions,
        existingLinks: [],
        roles: [{ label: 'May → 梅', value: 2 }],
        displayName: (id: number) => (id === 2 ? '梅' : ''),
        disabled: false,
        saving: false,
      },
    })

    const paragraphs = wrapper.findAll('.position-text p')
    const sourceMarks = paragraphs[0]!.findAll('[data-highlight="true"]')
    // Excluded ordinary "may" is not highlighted.
    expect(sourceMarks).toHaveLength(2)
    expect(sourceMarks[0]!.attributes('data-state')).toBe('ready')
    expect(sourceMarks[1]!.attributes('data-state')).toBe('pending')
    // Active position defaults to first pending (occ-2)
    expect(sourceMarks[1]!.attributes('data-selected')).toBe('true')

    // Clicking target mark selects occ-1 and outlines both source occ-1 and target occ-1
    const targetMarks = paragraphs[1]!.findAll('[data-highlight="true"]')
    expect(targetMarks).toHaveLength(1)
    await targetMarks[0]!.trigger('click')
    expect(paragraphs[0]!.findAll('[data-highlight="true"]')[0]!.attributes('data-selected')).toBe('true')
    expect(paragraphs[1]!.findAll('[data-highlight="true"]')[0]!.attributes('data-selected')).toBe('true')

    // Changing occ-1 decision to ordinary removes its highlight immediately
    const decisionSelect = wrapper.find('select')
    await decisionSelect.setValue('ordinary')
    const afterMarks = paragraphs[0]!.findAll('[data-highlight="true"]')
    expect(afterMarks).toHaveLength(1)
    expect(afterMarks[0]!.text()).toBe('May')
    expect(afterMarks[0]!.attributes('data-state')).toBe('pending')
  })

  it('renders already linked rule positions as confirmed when requested', () => {
    const wrapper = mount(NameReviewPositionEditor, {
      props: {
        original: 'May met May', raw: '梅见到了梅',
        positions: [
          {
            occurrence_id: 'linked-1', source: 'May', source_n: 1, start: 0, end: 3,
            candidates: [2], decision: 'bind', id: 2, target: '梅', target_n: 1,
            excluded: false, origin: 'rule', reason: '',
          },
        ],
        existingLinks: [], roles: [{ label: 'May → 梅', value: 2 }],
        displayName: (id: number) => (id === 2 ? '梅' : ''),
        disabled: false, saving: false, confirmed: true,
      },
    })
    expect(wrapper.findAll('.position-text p')[0]!.find('[data-highlight="true"]').attributes('data-state'))
      .toBe('confirmed')
    wrapper.unmount()
  })
})

it('does not reuse old target ordinals or guess a pairing when rendered names have changed', () => {
  const row: HighlightableRow = {
    original:'May met May', raw:'梅见到梅', before:'May见到梅', status:'approved',
    links:[{source:'May',source_n:1,id:1,target:'梅',target_n:1}],
  }
  expect(buildRowHighlights(row).target).toEqual([])
  expect(buildRowHighlights(row, {targetMode:'raw'}).target[0]?.start).toBe(0)
  const parts = buildRowHighlights({
    ...row, links:[], source_parts:[{text:'May',marked:true},{text:' met May',marked:false}],
    target_parts:[{text:'May见到',marked:false},{text:'梅',marked:true}],
  })
  expect(parts.target[0]?.pairKey).not.toBe(parts.source[0]?.pairKey)
})
