import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NDialogProvider, NMessageProvider } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h } from 'vue'
import NameReviewDialog from '../src/components/NameReviewDialog.vue'
import { textOccurrences, type NameReviewPosition } from '../src/lib/nameReviewPositions'
import { useSessionStore } from '../src/stores/session'

const { mockGet, mockPost } = vi.hoisted(() => ({ mockGet: vi.fn(), mockPost: vi.fn() }))
vi.mock('../src/api/client', () => ({
  api: { get: mockGet, post: mockPost },
  toastOk: vi.fn(), toastError: vi.fn(),
}))

const emptyPage = {
  tab: 'ready', page: 1, total: 0, counts: {}, chosen: [], proposed: {},
  digest: '', ai_count: 0, smart_count: 0, rows: [],
}

function mountDialog(props: Record<string, unknown> = {}) {
  setActivePinia(createPinia())
  useSessionStore().currentProject = 'highlight-project'
  return mount({
    render: () => h(NMessageProvider, null, { default: () => h(NDialogProvider, null, {
      default: () => h(NameReviewDialog, { characters: [
        { id: 2, variable: 'may', original: 'May', translated: '梅', keep_original: false },
      ], ...props }),
    }) }),
  }, { attachTo: document.body })
}

describe('NameReviewDialog unified highlights', () => {
  beforeEach(() => {
    mockPost.mockReset()
    mockGet.mockReset()
    document.body.innerHTML = ''
  })

  it('highlights real positions in list, detail, translation and context with long hits visible', async () => {
    const prefix = 'A very long opening that pushes the name far beyond the compact preview. '.repeat(3)
    const original = prefix + '😀 May met May and may today.'
    const before = '😀 梅见到梅，也许今天。'.padStart(prefix.length + 1, '·')
    const matches = textOccurrences(original, 'May')
    const ordinary = textOccurrences(original, 'may')
    const base = (p: Partial<NameReviewPosition>): NameReviewPosition => ({
      occurrence_id: 'occ', source: 'May', source_n: 1, start: 0, end: 3,
      candidates: [2], decision: 'pending', id: 2, target: '', target_n: 1,
      excluded: false, origin: 'rule', reason: '', ...p,
    })
    const targetOffset = Array.from(before).indexOf('梅')
    const positions = [
      {
        ...base({ occurrence_id: 'occ-1', source_n: 1, start: matches[0]!.start, end: matches[0]!.end,
          decision: 'bind', target: '梅', target_n: 1 }),
        target_start: targetOffset, target_end: targetOffset + 1,
        rendered_target_start: targetOffset, rendered_target_end: targetOffset + 1,
      },
      base({ occurrence_id: 'occ-2', source_n: 2, start: matches[1]!.start, end: matches[1]!.end }),
      base({ occurrence_id: 'occ-3', source: 'may', source_n: 1, start: ordinary[0]!.start,
        end: ordinary[0]!.end, decision: 'ordinary', id: 0, excluded: true }),
    ]
    mockPost.mockImplementation(async (url: string) => {
      if (url.endsWith('/review/page')) return {
        ...emptyPage, tab: 'check', total: 1, counts: { check: 1 }, rows: [{
          key: 'dialogue-1', fingerprint: 'fp', kind: 'dialogue', file: 'script.rpy', line: 4,
          original, raw: before, before, after: before, speaker: 'na', status: 'partial',
          confidence: 'rule', reason: '', candidates: [2], links: [], linked: false,
          context: ['Earlier May met May while may stayed home.'], hits: ['May'], positions,
        }],
      }
      return { updated: 1 }
    })
    const wrapper = mountDialog({ initialCheck: true })
    try {
      await flushPromises()
      expect(document.body.querySelector('.entry .summary .mini span')?.textContent).toBe('对话')
      const summarySource = Array.from(document.body.querySelectorAll('.entry .summary b [data-highlight="true"]'))
      expect(summarySource.map(el => [el.textContent, el.getAttribute('data-state')])).toEqual([
        ['May', 'ready'], ['May', 'pending'],
      ])
      expect(document.body.querySelector('.entry .summary b')?.textContent).toContain('…')
      expect(document.body.querySelector('.entry .summary b')?.textContent).toContain('May')
      expect(document.body.querySelectorAll('.entry .summary [data-highlight="true"]')).toHaveLength(3)

      const exampleRows = Array.from(document.body.querySelectorAll('.example > div'))
      const sourceMarks = Array.from(exampleRows[0]!.querySelectorAll('[data-highlight="true"]'))
      const targetMarks = Array.from(exampleRows[1]!.querySelectorAll('[data-highlight="true"]'))
      expect(sourceMarks.map(el => [el.textContent, el.getAttribute('data-state')])).toEqual([
        ['May', 'ready'], ['May', 'pending'],
      ])
      expect(targetMarks.map(el => [el.textContent, el.getAttribute('data-state')])).toEqual([['梅', 'ready']])

      const targetEl = targetMarks[0] as HTMLElement
      targetEl.click()
      await flushPromises()
      expect(sourceMarks[0]!.getAttribute('data-selected')).toBe('true')
      expect(sourceMarks[1]!.getAttribute('data-selected')).toBe('false')
      expect(targetMarks[0]!.getAttribute('data-selected')).toBe('true')

      const contextMarks = Array.from(document.body.querySelectorAll('details p [data-highlight="true"]'))
      expect(contextMarks.map(el => [el.textContent, el.getAttribute('data-state')])).toEqual([
        ['May', 'pending'], ['May', 'pending'],
      ])
    } finally {
      wrapper.unmount()
    }
  })

  it('uses backend code-point spans for discovery list and sentence examples', async () => {
    const prefix = 'Discovery preview prefix pushes the word out of the opening window. '.repeat(2)
    const original = prefix + '😀 Zorblax met zorblax.'
    const spans = [
      ...textOccurrences(original, 'Zorblax').map(m => ({
        start: m.start, end: m.end, text: 'Zorblax', norm: 'zorblax',
      })),
      ...textOccurrences(original, 'zorblax').map(m => ({
        start: m.start, end: m.end, text: 'zorblax', norm: 'zorblax',
      })),
    ]
    mockPost.mockImplementation(async (url: string) => {
      if (url.endsWith('/review/page')) return emptyPage
      if (url.endsWith('/review/discovery')) return {
        word_count: 1, row_count: 1, dismissed: [], items: [{
          word: 'Zorblax', norm: 'zorblax', variants: ['Zorblax', 'zorblax'],
          count: 2, row_count: 1, speakers: {}, row_keys: ['dialogue-1'],
        }],
        sentences: { 'dialogue-1': {
          original, kind: 'dialogue', speaker: '', hits: { zorblax: 2 }, spans,
        } },
      }
      return {}
    })
    const wrapper = mountDialog({ initialView: 'discovery' })
    try {
      await flushPromises()
      const summary = Array.from(document.body.querySelectorAll('.subview .entry .marked'))
      expect(summary.map(el => [el.textContent, el.getAttribute('data-state')])).toEqual([
        ['Zorblax', 'discovery'], ['zorblax', 'discovery'],
      ])
      expect(document.body.querySelector('.subview .entry .summary')?.textContent).toContain('…')
      const sentence = Array.from(document.body.querySelectorAll('.discovery-sentence [data-highlight="true"]'))
      expect(sentence.map(el => el.textContent)).toEqual(['Zorblax', 'zorblax'])
      expect(sentence.every(el => el.getAttribute('data-state') === 'discovery')).toBe(true)
    } finally {
      wrapper.unmount()
    }
  })
})
