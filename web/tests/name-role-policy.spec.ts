import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NMessageProvider } from 'naive-ui'
import { defineComponent, h, nextTick } from 'vue'

const { mockGet, mockPost, mockOk, mockError } = vi.hoisted(() => ({
  mockGet: vi.fn(), mockPost: vi.fn(), mockOk: vi.fn(), mockError: vi.fn(),
}))
vi.mock('../src/api/client', () => ({
  api: { get: mockGet, post: mockPost },
  toastOk: mockOk,
  toastError: mockError,
}))

import NameRolePolicyWorkspace from '../src/components/NameRolePolicyWorkspace.vue'
import { applyPreferences } from '../src/i18n'

function role(id: number, display_name: string, overrides: Record<string, unknown> = {}) {
  return {
    id, variable: display_name.toLowerCase(), display_name, cn_name: '', keep_original: false,
    effective_name: display_name, is_dynamic: false, aliases: [], lines_count: 2,
    is_anonymous: false, mention_rows: 1, case_counts: { exact: 1, lower: 0, upper: 0, other: 0 },
    samples: [], spoken_samples: [], policy_mode: 'auto', policy_paused: false, policy_paused_reason: '',
    identity_primary_id: null, identity_is_primary: false, identity_paused: false,
    identity_paused_reason: '', suggested_mode: '', suggest_reason: '', ...overrides,
  }
}

function makeReport() {
  const all = role(1, 'All', {
    variable: 'all', cn_name: '众人', lines_count: 4, mention_rows: 5, pending_rows: 3,
    suggested_mode: 'speaker_only', suggest_reason: '「All」可能是通用称呼',
    samples: [
      { key: 'dialogue-1', kind: 'dialogue', speaker: 'a', original: '🤖 All, All!',
        highlights: [{ start: 2, end: 5, text: 'All' }, { start: 7, end: 10, text: 'All' }] },
      { key: 'dialogue-2', kind: 'dialogue', speaker: 'a', original: '<img src=x onerror=alert(1)> All', raw: '<b>译文</b>' },
    ],
  })
  const heroA = role(2, 'Hero', { variable: 'hero_a', lines_count: 8 })
  const heroB = role(3, 'Heroine', { variable: 'hero_b', cn_name: '女英雄', lines_count: 5 })
  const lake1 = role(4, 'Lake', { variable: 'lake_1', lines_count: 3 })
  const lake2 = role(5, 'Lake', { variable: 'lake_2', lines_count: 2 })
  const rose1 = role(6, 'Rose', { variable: 'rose_1' })
  const rose2 = role(7, 'Rose', { variable: 'rose_2' })
  const alice = role(8, 'Alice', { variable: 'alice', mention_rows: 8, lines_count: 9 })
  const guard = role(9, 'Guard', { variable: 'guard', policy_paused: true, policy_paused_reason: '角色信息发生变化，请重新设置', lines_count: 1, mention_rows: 0 })
  const twin1 = role(10, 'Twin', { variable: 'twin_a', lines_count: 1 })
  const twin2 = role(11, 'Twin', { variable: 'twin_b', lines_count: 1 })
  return {
    revision: 1, project_language: 'en', role_issues_count: 5,
    speaker_suggestions: [all],
    shared_dynamic_groups: [{
      source_var: 'hero_name', display_name: 'Hero', pending: true, status: 'suggested', primary_id: 2,
      can_confirm_spelling: true, block_reasons: [], has_hidden_state: true, has_player_input: false,
      impact_rows: 4, pending_rows: 2, samples: [],
      members: [
        { id: 2, variable: 'hero_a', display_name: 'Hero', cn_name: '英雄', lines_count: 8, def_file: 'hero.rpy', def_line: 4 },
        { id: 3, variable: 'hero_b', display_name: 'Heroine', cn_name: '女英雄', lines_count: 5, def_file: 'hero.rpy', def_line: 9 },
      ],
    }],
    duplicate_groups: [
      {
        display_name: 'Lake', pending: true, status: 'suggested', primary_id: 4, can_group: true, block_reasons: [],
        impact_rows: 6, pending_rows: 4, samples: [], members: [
          { ...lake1, spoken_samples: ['By the lake.'] }, { ...lake2, spoken_samples: [] },
        ],
      },
      {
        display_name: 'Twin', pending: true, status: 'suggested', primary_id: 10, can_group: true, block_reasons: [],
        impact_rows: 2, pending_rows: 1, samples: [], members: [{ ...twin1, spoken_samples: [] }, { ...twin2, spoken_samples: [] }],
      },
      {
        display_name: 'Rose', pending: false, status: 'grouped', primary_id: 6, can_group: true, block_reasons: [],
        impact_rows: 3, pending_rows: 0, samples: [], members: [{ ...rose1, spoken_samples: [] }, { ...rose2, spoken_samples: [] }],
      },
    ],
    paused_alerts: [{ kind: 'policy', message: 'Guard 的设置暂停，请重新设置', character_id: 9 }],
    roles: [all, heroA, heroB, lake1, lake2, rose1, rose2, alice, guard, twin1, twin2],
    history: [] as { id: number; revision: number; action: string; summary: string; created_at: string }[],
  }
}

function previewData(overrides: Record<string, unknown> = {}) {
  return {
    revision: 1, summary: '将 All 设置为正文不关联', conflicts: [], can_apply: true, digest: 'digest-1',
    impact: {
      affected_rows: 3, source_refreshed: 2, historical_bound_count: 0,
      historical_bound_warnings: [],
      samples: [{ key: 'dialogue-1', original: 'All is well.', before_source: '@@RTN1@@ is well.', after_source: 'All is well.', before_unresolved: 1, after_unresolved: 0 }],
    },
    ...overrides,
  }
}

function mountWorkspace(report = makeReport()) {
  const Wrapper = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(NameRolePolicyWorkspace, { report, contextKey: 'demo' }),
      })
    },
  })
  return mount(Wrapper, { attachTo: document.body })
}

function button(wrapper: ReturnType<typeof mount>, text: string) {
  const found = wrapper.findAll('button').find(item => item.text().includes(text))
  if (!found) throw new Error('找不到按钮：' + text)
  return found
}

function entry(wrapper: ReturnType<typeof mount>, text: string) {
  const found = wrapper.findAll('.role-entry').find(item => item.find('.entry-main strong').text() === text)
  if (!found) throw new Error('找不到列表项：' + text)
  return found
}

describe('角色与称呼工作台', () => {
  beforeEach(() => {
    mockGet.mockReset()
    mockPost.mockReset()
    mockOk.mockReset()
    mockError.mockReset()
  })

  it('待确认称呼可明确选择自动判断并预览', async () => {
    mockPost.mockResolvedValue(previewData())
    const wrapper = mountWorkspace()
    await wrapper.get('input[value="auto"]').setValue()
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', expect.objectContaining({
      operations: [{ op: 'set_policy', character_id: 1, mode: 'auto', confirm_auto: true }],
    }))
    expect(button(wrapper, '应用并下一项').attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })

  it('优先展示仅译文命中的待审例句并可进入本句审查', async () => {
    const report = makeReport()
    report.speaker_suggestions = [role(1, 'All', {
      suggested_mode: 'auto', pending_rows: 1, reverse_rows: 1,
      samples: [{ key: 'dialogue-77', original: 'Example', raw: '示例', highlights: [], reverse_spans: [{ start: 0, end: 2, text: '示例' }] }],
    })]
    const wrapper = mountWorkspace(report)
    try {
      expect(wrapper.text()).toContain('仅译文命中')
      expect(wrapper.text()).toContain('需人工判断')
      expect(wrapper.find('.example-source').text()).toContain('Example')
      expect(wrapper.get('.example-translation .nh-state-pending').text()).toBe('示例')
      await button(wrapper, '审查本句').trigger('click')
      expect(wrapper.getComponent(NameRolePolicyWorkspace).emitted('example')?.[0]?.[0]).toBe('dialogue-77')
    } finally { wrapper.unmount() }
  })

  it('旧报告缺少分类时保守展示为通用标签，按影响排序并安全高亮真实例句', async () => {
    const wrapper = mountWorkspace()
    expect(wrapper.findAll('.view-tabs button').map(item => item.text().replace(/\s+/g, ' '))).toEqual([
      '待处理 5', '已处理 1', '全部角色 7',
    ])
    expect(wrapper.findAll('.role-group__head h3').map(item => item.text().replace(/\s+/g, ' '))).toEqual([
      '称呼与通用标签 1', '共用名字 1', '重名角色 2', '需要单独处理 1',
    ])
    expect(wrapper.findAll('.role-entry .entry-main strong').map(item => item.text())).toEqual([
      'All', 'Hero', 'Lake', 'Twin', 'Guard',
    ])
    expect(wrapper.findAll('.role-entry').filter(item => item.find('.entry-main strong').text() === 'Lake')).toHaveLength(1)

    const marks = wrapper.findAll('.example-source .nh-mark').map(item => item.text())
    // Only the first example has confirmed offsets. The unlocated spelling stays plain.
    expect(marks).toEqual(['All', 'All'])
    expect(wrapper.findAll('.example-source')[1]!.find('.nh-mark').exists()).toBe(false)
    expect(wrapper.find('.example-source img').exists()).toBe(false)
    expect(wrapper.find('.example-translation b').exists()).toBe(false)
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>')
    expect(wrapper.text()).toContain('<b>译文</b>')
    expect(wrapper.text()).toContain('待确认行')
    expect(wrapper.text()).toContain('写法分布')

    await wrapper.get('input[type="search"]').setValue('hero_b')
    await nextTick()
    expect(wrapper.findAll('.role-entry .entry-main strong').map(item => item.text())).toEqual(['Hero'])
    expect(wrapper.get('.detail-head h3').text()).toBe('Hero')
    expect(wrapper.findAll('.example-source .nh-mark')).toHaveLength(0)

    await wrapper.get('input[type="search"]').setValue('')
    await button(wrapper, '已处理').trigger('click')
    await nextTick()
    expect(wrapper.findAll('.role-entry .entry-main strong').map(item => item.text())).toEqual(['Rose'])
    await button(wrapper, '全部角色').trigger('click')
    await nextTick()
    expect(wrapper.findAll('.role-entry')).toHaveLength(7)
    wrapper.unmount()
  })

  it('多语言语义冲突不批量排除正文', async () => {
    const report = makeReport()
    const mixed = role(18, 'Guard', { speaker_kind: 'generic', suggested_mode: 'auto' })
    report.roles.push(mixed)
    report.speaker_suggestions = [mixed]
    const wrapper = mountWorkspace(report)
    expect(wrapper.text()).toContain('Guard')
    expect(wrapper.text()).not.toContain('批量预览')
    wrapper.unmount()
  })

  it('分开职业和通用标签，筛选同时缩小建议和批量范围，重复建议只发送一次', async () => {
    const report = makeReport()
    const doctor = role(12, '医師', { speaker_kind: 'occupation', suggested_mode: 'speaker_only' })
    const family = role(13, '엄마', { speaker_kind: 'generic', suggested_mode: 'speaker_only' })
    report.roles.push(doctor, family)
    report.speaker_suggestions = [family, role(12, '医師'), family, report.roles[0]!]
    mockPost.mockResolvedValue(previewData())
    const wrapper = mountWorkspace(report)
    const scope = () => wrapper.getComponent(NameRolePolicyWorkspace).emitted('scope')?.at(-1)?.[0]
    const sections = wrapper.findAll('.role-group')
    expect(sections.map(s => s.get('h3').text())).toEqual([
      '职业 1', '称呼与通用标签 2', '共用名字 1', '重名角色 2', '需要单独处理 1',
    ])
    expect(sections[0]!.get('p').text()).toContain('职业')
    expect(sections[0]!.get('strong').text()).toBe('医師')
    expect(sections[1]!.get('p').text()).toMatch(/代词.*群体.*亲属.*系统/)
    expect(sections[1]!.findAll('strong').map(e => e.text())).toEqual(['All', '엄마'])
    expect(scope()).toEqual(['addressing:12', 'addressing:1', 'addressing:13', 'shared:hero_name',
      'duplicate:Lake', 'duplicate:Twin', 'individual:9'])
    await wrapper.get('input[value="auto"]').setValue()
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_policy', character_id: 12, mode: 'auto', confirm_auto: true }],
    })
    await wrapper.get('#role-policy-search').setValue('엄마')
    expect(scope()).toEqual(['addressing:13'])
    expect(wrapper.get('.role-group h3').text()).toBe('称呼与通用标签 1')
    await wrapper.get('.bulk-action').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenLastCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_policy', character_id: 13, mode: 'speaker_only' }],
    })
    await wrapper.get('#role-policy-search').setValue('missing')
    expect(wrapper.find('.bulk-action').exists()).toBe(false)
    expect(scope()).toEqual([])
    wrapper.unmount()
  })

  it('已处理职业和通称按分类恢复自动判断，个人恢复自动时不确认称呼', async () => {
    const report = makeReport()
    report.roles.push(
      role(12, 'Nurse', { speaker_kind: 'occupation', policy_mode: 'proper' }),
      role(13, 'They', { speaker_kind: 'generic', policy_mode: 'review' }),
      role(14, 'Ari', { speaker_kind: 'individual', policy_mode: 'speaker_only' }),
    )
    mockPost.mockResolvedValue(previewData())
    const wrapper = mountWorkspace(report)
    await button(wrapper, '已处理').trigger('click')
    for (const [name, id, group, label] of [
      ['Ari', 14, '需要单独处理', '正文不关联'],
      ['Nurse', 12, '职业', '优先按人名识别'],
      ['They', 13, '称呼与通用标签', '逐句确认'],
    ] as const) {
      const item = entry(wrapper, name)
      expect(item.element.closest('section')?.querySelector('h3')?.textContent).toContain(group)
      await item.trigger('click')
      expect(wrapper.get('.detail-state').text()).toBe(label)
      await wrapper.get('input[value="auto"]').setValue()
      await button(wrapper, '预览影响').trigger('click')
      await flushPromises()
      expect(mockPost).toHaveBeenLastCalledWith('/api/current/names/policy/preview', {
        operations: [{ op: 'set_policy', character_id: id, mode: 'auto', ...(id === 14 ? {} : { confirm_auto: true }) }],
      })
    }
    expect(wrapper.find('.bulk-action').exists()).toBe(false)
    wrapper.unmount()
  })

  it('重名和共用名字保留成员的独立策略，暂停提示定位到成员，批量排除暂停和已处理项', async () => {
    const report = makeReport()
    Object.assign(report.roles[1]!, { speaker_kind: 'generic', policy_paused: true, policy_paused_reason: '需要重新确认' })
    Object.assign(report.roles[2]!, { speaker_kind: 'individual', auto_confirmed: true })
    Object.assign(report.roles[3]!, { speaker_kind: 'occupation', policy_mode: 'review' })
    Object.assign(report.roles[4]!, { speaker_kind: 'individual', policy_mode: 'speaker_only' })
    report.paused_alerts = [{ kind: 'policy', character_id: 2, message: '暂停' }]
    report.speaker_suggestions.push(report.roles[0]!)
    const wrapper = mountWorkspace(report)
    await wrapper.get('#role-policy-search').setValue('Twin')
    await button(wrapper, '前往处理').trigger('click')
    expect(wrapper.get('.detail-subtitle').text()).toContain('hero_a')
    expect(wrapper.get('.detail-state').text()).toBe('设置暂停')
    expect(wrapper.get('.role-detail').text()).toContain('需要重新确认')
    expect(wrapper.get('.bulk-action').text()).toContain('（1）')
    expect(wrapper.findAll('.role-entry')).toHaveLength(11)
    const scope = wrapper.getComponent(NameRolePolicyWorkspace).emitted('scope')?.at(-1)?.[0] as string[]
    expect(scope).toContain('shared:hero_name')
    expect(scope).toContain('duplicate:Lake')
    expect(new Set(scope).size).toBe(6)
    expect(scope).toHaveLength(6)
    await button(wrapper, '已处理').trigger('click')
    expect(wrapper.findAll('.role-entry')).toHaveLength(4)
    for (const [variable, label] of [['hero_b', '自动判断'], ['lake_1', '逐句确认'], ['lake_2', '正文不关联']] as const) {
      await wrapper.get('#role-policy-search').setValue(variable)
      expect(wrapper.get('.detail-state').text()).toBe(label)
    }
    wrapper.unmount()
  })

  it('批量跨页保留筛选命中的待办，排除服务端会联动修改筛选外成员的同一人组', async () => {
    const report = makeReport()
    const twins = [6, 7].map(id => role(id, 'Rose', {
      variable: 'rose_' + id, speaker_kind: 'generic', identity_primary_id: 6,
    }))
    const others = Array.from({ length: 31 }, (_, i) => role(20 + i, 'Nurse' + i, { speaker_kind: 'occupation' }))
    report.roles = [...twins, ...others]
    report.speaker_suggestions = [...twins, ...others]
    report.shared_dynamic_groups = []
    report.duplicate_groups = [report.duplicate_groups[2]!]
    report.paused_alerts = []
    mockPost.mockResolvedValue(previewData())
    const wrapper = mountWorkspace(report)
    expect(wrapper.get('.bulk-action').text()).toContain('（33）')
    await wrapper.get('#role-policy-search').setValue('rose_6')
    expect(wrapper.get('.detail-head h3').text()).toBe('Rose')
    expect(wrapper.find('.bulk-action').exists()).toBe(false)
    await wrapper.get('#role-policy-search').setValue('Nurse')
    expect(wrapper.findAll('.role-entry')).toHaveLength(30)
    await wrapper.get('.bulk-action').trigger('click')
    await flushPromises()
    const operations = mockPost.mock.calls[0]![1].operations
    expect(operations).toHaveLength(31)
    expect(operations).toEqual(expect.arrayContaining(others.map(r => ({
      op: 'set_policy', character_id: r.id, mode: 'speaker_only',
    }))))
    wrapper.unmount()
  })

  it('选中项不变时也作废已完成和在途的批量预览，不能套用旧范围', async () => {
    const report = makeReport()
    report.speaker_suggestions.push(role(12, 'Other', { speaker_kind: 'generic' }))
    let resolveOld!: (value: unknown) => void
    mockPost.mockResolvedValueOnce(previewData())
      .mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
      .mockResolvedValueOnce(previewData({ digest: 'filtered' }))
      .mockResolvedValueOnce({ revision: 2 })
    mockGet.mockResolvedValue(makeReport())
    const wrapper = mountWorkspace(report)
    await wrapper.get('.bulk-action').trigger('click')
    await flushPromises()
    expect(wrapper.find('.preview-bulk').exists()).toBe(true)
    await button(wrapper, '全部角色').trigger('click')
    expect(wrapper.get('.detail-head h3').text()).toBe('All')
    expect(wrapper.find('.preview-panel').exists()).toBe(false)
    await wrapper.get('.bulk-action').trigger('click')
    await wrapper.get('#role-policy-search').setValue('All')
    expect(wrapper.get('.bulk-action').attributes('disabled')).toBeUndefined()
    await wrapper.get('.bulk-action').trigger('click')
    await flushPromises()
    resolveOld(previewData({ summary: '过期批量预览' }))
    await flushPromises()
    expect(wrapper.text()).not.toContain('过期批量预览')
    await button(wrapper, '确认批量应用').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenLastCalledWith('/api/current/names/policy/apply', {
      operations: [{ op: 'set_policy', character_id: 1, mode: 'speaker_only' }], digest: 'filtered',
    })
    wrapper.unmount()
  })

  it('已确认的个人策略只在单独处理组展示一次，保留生效方式和暂停状态', async () => {
    const report = makeReport()
    report.speaker_suggestions = []
    report.roles = [
      role(12, 'Ada', { speaker_kind: 'individual', policy_mode: 'speaker_only' }),
      role(13, 'Bo', { speaker_kind: 'individual', auto_confirmed: true, suggested_mode: 'speaker_only' }),
      role(14, 'Cy', { speaker_kind: 'individual', policy_mode: 'speaker_only', policy_paused: true }),
      role(15, 'Guard', { speaker_kind: 'occupation', auto_confirmed: true }),
      role(16, 'We', { speaker_kind: 'generic', policy_mode: 'speaker_only' }),
      role(17, 'Doctor', { policy_mode: 'speaker_only' }),
    ]
    report.shared_dynamic_groups = []
    report.duplicate_groups = []
    report.paused_alerts = []
    const wrapper = mountWorkspace(report)
    expect(wrapper.get('.role-group h3').text()).toBe('需要单独处理 1')
    expect(entry(wrapper, 'Cy').get('.state-pending').text()).toBe('设置暂停')
    await button(wrapper, '已处理').trigger('click')
    expect(wrapper.findAll('.role-group').map(s => [
      s.get('h3').text(), ...s.findAll('strong').map(e => e.text()),
    ])).toEqual([
      ['职业 1', 'Guard'], ['称呼与通用标签 2', 'Doctor', 'We'], ['需要单独处理 2', 'Ada', 'Bo'],
    ])
    for (const [name, mode, label] of [['Ada', 'speaker_only', '正文不关联'], ['Bo', 'auto', '自动判断']] as const) {
      await entry(wrapper, name).trigger('click')
      expect(wrapper.get('.detail-state.state-processed').text()).toBe(label)
      expect(wrapper.get('input:checked').attributes('value')).toBe(mode)
      expect(button(wrapper, '预览影响').attributes('disabled')).toBeDefined()
    }
    expect(wrapper.find('.bulk-action').exists()).toBe(false)
    expect(mockPost).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('切换全部 40 个语言包时更新两组标题、提示和状态，保留当前选择', async () => {
    const packs = import.meta.glob<Record<string, string>>('../src/i18n/locales/*.json', { import: 'default' })
    expect(Object.keys(packs)).toHaveLength(40)
    const report = makeReport()
    report.speaker_suggestions.push(role(12, 'Doctor', { speaker_kind: 'occupation' }))
    const wrapper = mountWorkspace(report)
    try {
      await entry(wrapper, 'All').trigger('click')
      for (const [path, load] of Object.entries(packs)) {
        const code = path.split('/').pop()!.split('.')[0]!
        const pack = await load()
        await applyPreferences({ ui_locale: code })
        await nextTick()
        const groups = wrapper.findAll('.role-group__head')
        expect(groups[0]!.get('h3').text(), code).toBe(pack['职业'] + ' 1')
        expect(groups[0]!.get('p').text(), code).toBe(pack['判断正文中的职业名称是指特定角色，还是泛指该职业。'])
        expect(groups[1]!.get('h3').text(), code).toBe(pack['称呼与通用标签'] + ' 1')
        expect(groups[1]!.get('p').text(), code).toBe(pack['检查代词、群体称呼、亲属称谓和系统标签等是否指向特定角色。'])
        expect(wrapper.get('.detail-head h3').text(), code).toBe('All')
        expect(wrapper.get('.detail-state').text(), code).toBe(pack['待确认'])
      }
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  }, 30000)

  it('先预览再应用并定位下一项，撤销时复用预览摘要与历史编号', async () => {
    const fresh = makeReport()
    fresh.revision = 4
    fresh.speaker_suggestions = []
    fresh.roles[0] = { ...fresh.roles[0], policy_mode: 'speaker_only', pending_rows: 0 }
    fresh.history = [{ id: 5, revision: 4, action: 'apply', summary: '将 All 设置为正文不关联', created_at: '2026-01-01' }]
    const restored = makeReport()
    restored.revision = 5
    restored.history = [{ id: 6, revision: 5, action: 'undo', summary: '撤销', created_at: '2026-01-01' }]
    let getCount = 0
    mockGet.mockImplementation(async (url: string) => {
      expect(url).toBe('/api/current/names/policy/report')
      getCount += 1
      return getCount === 1 ? fresh : restored
    })
    mockPost.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/policy/preview') return previewData()
      if (url === '/api/current/names/policy/apply') return { revision: 4, summary: '将 All 设置为正文不关联' }
      if (url === '/api/current/names/policy/undo/preview') {
        return previewData({ summary: '撤销：将 All 设置为正文不关联', digest: 'undo-digest', history_id: 5 })
      }
      if (url === '/api/current/names/policy/undo/apply') return { revision: 5 }
      throw new Error('意外请求 ' + url)
    })
    const wrapper = mountWorkspace()
    const apply = () => button(wrapper, '应用并下一项')
    expect(apply().attributes('disabled')).toBeDefined()
    expect(wrapper.get('.detail-head h3').text()).toBe('All')

    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_policy', character_id: 1, mode: 'speaker_only' }],
    })
    expect(wrapper.get('.preview-panel').text()).toContain('影响 3 行')
    expect(wrapper.get('.preview-panel').text()).toContain('关联角色：All → 无')
    expect(apply().attributes('disabled')).toBeUndefined()

    await apply().trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/apply', {
      operations: [{ op: 'set_policy', character_id: 1, mode: 'speaker_only' }], digest: 'digest-1',
    })
    expect(wrapper.get('.detail-head h3').text()).toBe('Hero')
    expect(wrapper.text()).toContain('已应用：将 All 设置为正文不关联')
    expect(mockOk).toHaveBeenCalled()
    const child = wrapper.findComponent(NameRolePolicyWorkspace)
    expect(child.emitted('update:report')?.at(-1)?.[0]).toMatchObject({ revision: 4 })
    expect(child.emitted('changed')).toBeTruthy()

    mockPost.mockClear()
    await wrapper.get('.undo-global').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/undo/preview', { history_id: null })
    expect(wrapper.get('.preview-panel').text()).toContain('撤销预览')
    expect(button(wrapper, '确认撤销').attributes('disabled')).toBeUndefined()
    await button(wrapper, '确认撤销').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/undo/apply', { history_id: 5, digest: 'undo-digest' })
    expect(child.emitted('update:report')?.at(-1)?.[0]).toMatchObject({ revision: 5 })
    expect(wrapper.text()).toContain('已撤销：撤销：将 All 设置为正文不关联')
    wrapper.unmount()
  })

  it('按类别生成准确操作，并在更改选项或切换项目后使旧预览失效', async () => {
    let resolveOld: ((value: unknown) => void) | undefined
    mockPost.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
      .mockImplementation(async () => previewData())
    const wrapper = mountWorkspace()

    await button(wrapper, '预览影响').trigger('click')
    expect(wrapper.text()).toContain('正在计算影响范围')
    await entry(wrapper, 'Hero').trigger('click')
    await nextTick()
    expect(wrapper.text()).not.toContain('正在计算影响范围')
    resolveOld?.(previewData({ summary: '过期的 All 预览' }))
    await flushPromises()
    expect(wrapper.find('.preview-panel').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('过期的 All 预览')
    expect(button(wrapper, '应用并下一项').attributes('disabled')).toBeDefined()

    mockPost.mockClear()
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_shared_dynamic_spelling', primary_id: 2, surface_form: 'Hero' }],
    })
    await wrapper.get('.select-field select').setValue('3')
    expect(wrapper.find('.preview-panel').exists()).toBe(false)
    expect(button(wrapper, '应用并下一项').attributes('disabled')).toBeDefined()
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenLastCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_shared_dynamic_spelling', primary_id: 3, surface_form: 'Hero' }],
    })

    mockPost.mockClear()
    await entry(wrapper, 'Lake').trigger('click')
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'set_identity_group', primary_id: 4, member_ids: [4, 5] }],
    })
    await wrapper.get('input[type="radio"][value="distinct"]').setValue()
    expect(wrapper.find('.preview-panel').exists()).toBe(false)
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenLastCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'mark_distinct', display_name: 'Lake', member_ids: [4, 5] }],
    })

    await button(wrapper, '已处理').trigger('click')
    await entry(wrapper, 'Rose').trigger('click')
    mockPost.mockClear()
    await button(wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'ungroup_identity', primary_id: 6 }],
    })
    expect(button(wrapper, '应用修改').attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })

  it('保留批量预览正文不关联，去重操作并在应用后进入下一项', async () => {
    const report = makeReport()
    report.speaker_suggestions = [report.roles[0], { ...report.roles[0] }]
    const fresh = makeReport()
    fresh.revision = 3
    fresh.speaker_suggestions = []
    fresh.roles[0] = { ...fresh.roles[0], policy_mode: 'speaker_only', pending_rows: 0 }
    fresh.history = [{ id: 9, revision: 3, action: 'apply', summary: '批量设置称呼', created_at: '2026-01-01' }]
    mockGet.mockResolvedValue(fresh)
    mockPost.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/policy/preview') return previewData({ summary: '批量设置 1 个称呼' })
      if (url === '/api/current/names/policy/apply') return { revision: 3, summary: '批量设置称呼' }
      throw new Error('意外请求 ' + url)
    })
    const wrapper = mountWorkspace(report)
    const bulk = button(wrapper, '批量预览：正文不关联（1）')
    expect(bulk.attributes('disabled')).toBeUndefined()
    await bulk.trigger('click')
    await flushPromises()
    const operations = [{ op: 'set_policy', character_id: 1, mode: 'speaker_only' }]
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', { operations })
    expect(wrapper.get('.preview-panel').text()).toContain('批量预览')
    await button(wrapper, '确认批量应用').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/apply', { operations, digest: 'digest-1' })
    expect(wrapper.get('.detail-head h3').text()).toBe('Hero')
    expect(wrapper.text()).toContain('已应用：批量设置称呼')
    wrapper.unmount()
  })
})
