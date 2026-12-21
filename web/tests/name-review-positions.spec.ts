import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { NCheckbox, NDialogProvider, NMessageProvider, NSelect } from 'naive-ui'
import { createPinia, setActivePinia } from 'pinia'
import { h } from 'vue'
import NameDecisionHistory from '../src/components/NameDecisionHistory.vue'
import NameReviewDialog from '../src/components/NameReviewDialog.vue'
import NameReviewPositionEditor from '../src/components/NameReviewPositionEditor.vue'
import { useSessionStore } from '../src/stores/session'
import {
  initializePositions, reviewPreview, textOccurrences,
  type NameReviewPosition,
} from '../src/lib/nameReviewPositions'

const { mockPost } = vi.hoisted(() => ({ mockPost: vi.fn() }))
vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: mockPost },
  toastOk: vi.fn(), toastError: vi.fn(),
}))

const roles = [{ label: 'May (may)', value: 1 }, { label: 'Bob (bob)', value: 2 }]
const displayName = (id: number) => id === 1 ? '梅伊' : id === 2 ? '小鲍' : ''

function position(p: Partial<NameReviewPosition> = {}): NameReviewPosition {
  return {
    occurrence_id: 'known-2', source: 'May', source_n: 2, start: 17, end: 20,
    candidates: [1], decision: 'pending', id: 1, target: '', target_n: 1,
    excluded: false, origin: 'rule', reason: '', ...p,
  }
}

function mountEditor(overrides: Partial<InstanceType<typeof NameReviewPositionEditor>['$props']> = {}) {
  return mount(NameReviewPositionEditor, {
    attachTo: document.body,
    props: {
      original: '😀 May I speak to May?', raw: '五月能见到梅吗？', positions: [
        position({ occurrence_id: 'known-1', source_n: 1, start: 2, end: 5, decision: 'ordinary', excluded: true, id: 0 }),
        position(),
      ],
      existingLinks: [], roles, displayName, saving: false, disabled: false, ...overrides,
    },
  })
}

describe('人名位置编辑', () => {
  it('从疑似新名进入只定位指定的重复词，不自动绑定', () => {
    const wrapper = mountEditor({ positions: [], discoverySpans: [{ text: 'May', start: 17, end: 20 }] })
    expect(wrapper.get('.positions button').text()).toContain('第 2 处')
    expect(wrapper.get('.positions button').text()).toContain('待判断')
    expect(wrapper.emitted('save')).toBeUndefined()
    wrapper.unmount()
  })
  it('按整个句子匹配，补充位置时保留码点偏移和相同片段的真实序号', async () => {
    const wrapper = mountEditor({ positions: [] })
    await wrapper.findAll('button').find(b => b.text() === '手动补位置')!.trigger('click')
    await wrapper.get('input').setValue('May')
    const add = () => wrapper.findAll('button').find(b => b.text() === '添加所选位置')!
    expect(add().attributes('disabled')).toBeDefined()
    await wrapper.get('select').setValue('2')
    await add().trigger('click')
    const save = () => wrapper.findAll('button').find(b => b.text() === '保存进度')!
    expect(save().attributes('disabled')).toBeDefined()
    const override = wrapper.findAllComponents(NCheckbox).find(c => c.text().includes('确认覆盖'))!
    override.vm.$emit('update:checked', true)
    await wrapper.vm.$nextTick()
    await save().trigger('click')
    expect(wrapper.emitted('save')?.[0]).toEqual([[expect.objectContaining({
      source: 'May', source_n: 2, start: 17, end: 20, decision: 'pending', override: true,
    })], true])
    wrapper.unmount()
  })

  it('保存部分进度，允许将单处重置而保留其他位置', async () => {
    const wrapper = mountEditor({ positions: [
      position({ occurrence_id: 'known-1', source_n: 1, start: 2, end: 5, decision: 'ordinary', excluded: true, id: 0 }),
      position({ decision: 'bind', target: '梅', target_n: 1 }),
    ] })
    const button = (label: string) => wrapper.findAll('button').find(b => b.text() === label)!
    expect(button('确认本句').attributes('disabled')).toBeUndefined()
    await wrapper.get('[aria-label="May 第 2 处"]').trigger('click')
    await button('重置此处为待判断').trigger('click')
    expect(button('确认本句').attributes('disabled')).toBeDefined()
    await button('保存进度').trigger('click')
    expect(wrapper.emitted('save')?.[0]).toEqual([[expect.objectContaining({
      occurrence_id: 'known-1', decision: 'ordinary',
    }), expect.objectContaining({
      occurrence_id: 'known-2', decision: 'pending', id: 0, target: '',
    })], true])
    wrapper.unmount()
  })

  it('候选外角色需要预览并显式覆盖，重复译文重新选择后使覆盖失效', async () => {
    const wrapper = mountEditor({
      raw: '梅先见到梅',
      positions: [position({ decision: 'bind', target: '梅', target_n: 2 })],
    })
    const confirm = () => wrapper.findAll('button').find(b => b.text() === '确认本句')!
    expect(wrapper.text()).toContain('梅先见到梅伊')
    wrapper.findAllComponents(NCheckbox).find(c => c.text().includes('显示全部角色'))!
      .vm.$emit('update:checked', true)
    await wrapper.vm.$nextTick()
    expect(wrapper.getComponent(NSelect).props('options')).toHaveLength(2)
    wrapper.getComponent(NSelect).vm.$emit('update:value', 2)
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('梅先见到小鲍')
    expect(confirm().attributes('disabled')).toBeDefined()
    wrapper.findAllComponents(NCheckbox).find(c => c.text().includes('确认覆盖'))!
      .vm.$emit('update:checked', true)
    await wrapper.vm.$nextTick()
    expect(confirm().attributes('disabled')).toBeUndefined()
    await wrapper.findAll('select')[1]!.setValue('1')
    expect(wrapper.text()).toContain('小鲍先见到梅')
    expect(confirm().attributes('disabled')).toBeDefined()
    wrapper.findAllComponents(NCheckbox).find(c => c.text().includes('确认覆盖'))!
      .vm.$emit('update:checked', true)
    await wrapper.vm.$nextTick()
    await confirm().trigger('click')
    expect(wrapper.emitted('save')?.[0]).toEqual([[expect.objectContaining({
      source_n: 2, target_n: 1, id: 2, override: true,
    })], false])
    wrapper.unmount()
  })

  it('保留已有链接，拒绝错误序号，允许同一角色共用相同译文区间', () => {
    const original = '😀 May and May'
    const positions = initializePositions(original, [position({ start: 10, end: 13 })],
      [{ id: 1, source: 'May', source_n: 1, target: '梅', target_n: 1 }])
    expect(positions[0]).toMatchObject({ source_n: 1, start: 2, end: 5, decision: 'bind', origin: 'legacy' })
    positions[0]!.override = true
    Object.assign(positions[1]!, { decision: 'bind', target: '梅' })
    expect(reviewPreview(original, '😀梅', positions, displayName))
      .toMatchObject({ source: '😀 梅伊 and 梅伊', target: '😀梅伊', error: '' })
    expect(reviewPreview(original, '😀梅', [{ ...positions[1]!, id: 2 }, positions[0]!], displayName).error)
      .toContain('片段重叠')
    expect(reviewPreview(original, '梅', [{ ...positions[1]!, source_n: 1 }], displayName).error)
      .toContain('与当前原文不一致')
    expect(textOccurrences('😀 May may May', 'May')).toEqual([
      { start: 2, end: 5, n: 1 }, { start: 10, end: 13, n: 2 },
    ])
  })

  it('可为同角色的两个原文位置反复选择同一译文选区', async () => {
    const wrapper = mountEditor({
      original: 'May met May', raw: '😀梅',
      positions: [
        position({ occurrence_id: 'known-1', source_n: 1, start: 0, end: 3, decision: 'bind' }),
        position({ source_n: 2, start: 8, end: 11, decision: 'bind' }),
      ],
    })
    const selection = document.getSelection()!
    const button = (label: string) => wrapper.findAll('button').find(b => b.text() === label)!
    try {
      for (const n of [1, 2]) {
        await wrapper.get(`[aria-label="May 第 ${n} 处"]`).trigger('click')
        const target = wrapper.findAll('p')[1]!.element.firstChild!
        const range = document.createRange()
        range.setStart(target, 2)
        range.setEnd(target, 3)
        selection.removeAllRanges()
        selection.addRange(range)
        await button('使用译文选区').trigger('click')
      }
      expect(wrapper.text()).toContain('😀梅伊')
      await button('确认本句').trigger('click')
      expect(wrapper.emitted('save')?.[0]).toEqual([[expect.objectContaining({
        source_n: 1, target: '梅', target_n: 1,
      }), expect.objectContaining({
        source_n: 2, target: '梅', target_n: 1,
      })], false])
    } finally {
      selection.removeAllRanges()
      wrapper.unmount()
    }
  })

  it('弹窗提交位置决定和范围，历史撤销后加载当前页及新的文本指纹', async () => {
    setActivePinia(createPinia())
    useSessionStore().currentProject = 'mock-position-project'
    let fingerprint = 'first'
    const pending = position()
    mockPost.mockReset()
    mockPost.mockImplementation(async (url: string) => {
      if (url.endsWith('/apply')) {
        fingerprint = 'saved'
        return { updated: 1 }
      }
      return {
        tab: 'check', page: 1, total: 1, counts: { check: 1 }, chosen: [],
        proposed: {}, digest: '', smart_count: 0, ai_count: 0,
        rows: [{
          key: 'dialogue-25', fingerprint, kind: 'dialogue', original: '😀 May I speak to May?',
          file: 'script.rpy', line: 25, raw: '', before: '', after: '', speaker: '',
          status: 'partial', confidence: 'rule', reason: '', candidates: [1], links: [],
          context: [], hits: ['May'], linked: false, positions: [pending],
        }],
      }
    })
    const wrapper = mount({
      render: () => h(NMessageProvider, null, { default: () => h(NDialogProvider, null, {
        default: () => h(NameReviewDialog, {
          initialCheck: true,
          characters: [{ id: 1, variable: 'may', original: 'May', translated: '梅伊', keep_original: false }],
        }),
      }) }),
    }, { attachTo: document.body })
    const click = async (label: string) => {
      const buttons = Array.from(document.body.querySelectorAll('button'))
      buttons.find(button => button.textContent?.trim() === label)!.click()
      await flushPromises()
    }
    try {
      await flushPromises()
      await click('手动关联')
      const history = wrapper.getComponent(NameDecisionHistory)
      expect(history.props()).toMatchObject({ pending: true, deep: true, disabled: false })
      fingerprint = 'restored'
      history.vm.$emit('restored')
      await flushPromises()
      expect(wrapper.getComponent(NameDecisionHistory).props('row').fingerprint).toBe('restored')
      await wrapper.getComponent(NameReviewPositionEditor).get('select').setValue('deferred')
      await click('保存进度')
      expect(mockPost).toHaveBeenCalledWith('/api/current/names/review/apply', {
        pending: true, deep: true,
        changes: [{
          key: 'dialogue-25', fingerprint: 'restored', partial_save: true,
          positions: [expect.objectContaining({ occurrence_id: 'known-2', source_n: 2, decision: 'deferred' })],
        }],
      })
      expect(wrapper.findComponent(NameReviewPositionEditor).exists()).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })
})
