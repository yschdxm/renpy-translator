import { applyPreferences } from '../src/i18n'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NMessageProvider } from 'naive-ui'
import { defineComponent, h, nextTick, ref } from 'vue'

const { mockGet, mockPost, mockOk, mockError } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
  mockOk: vi.fn(),
  mockError: vi.fn(),
}))

vi.mock('../src/api/client', () => ({
  api: { get: mockGet, post: mockPost },
  toastOk: mockOk,
  toastError: mockError,
}))

import NameRolePolicyWorkspace from '../src/components/NameRolePolicyWorkspace.vue'

function makeRole(id: number, display_name: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    variable: display_name.toLowerCase(),
    display_name,
    cn_name: '',
    keep_original: false,
    effective_name: display_name,
    is_dynamic: false,
    aliases: [],
    lines_count: 2,
    is_anonymous: false,
    mention_rows: 1,
    case_counts: { exact: 1, lower: 0, upper: 0, other: 0 },
    samples: [],
    spoken_samples: [],
    policy_mode: 'auto' as const,
    policy_paused: false,
    policy_paused_reason: '',
    identity_primary_id: null,
    identity_is_primary: false,
    identity_paused: false,
    identity_paused_reason: '',
    suggested_mode: '',
    suggest_reason: '',
    ...overrides,
  }
}

function makeRichReport() {
  const captain = makeRole(1, 'Captain', {
    cn_name: '队长',
    mention_rows: 4,
    pending_rows: 3,
    suggested_mode: 'speaker_only',
    suggest_reason: '通用称呼',
    samples: [
      { key: 'd-1', original: 'Captain arrived.', highlights: [{ start: 0, end: 7 }] },
      { key: 'd-2', original: 'Captain  arrived.' }, // 重复规范化后应去重
      { key: 'd-3', original: '   ' }, // 空白应跳过
      { key: 'd-4', original: 'Hello Captain 1' },
      { key: 'd-5', original: 'Hello Captain 2' },
      { key: 'd-6', original: 'Hello Captain 3' },
      { key: 'd-7', original: 'Hello Captain 4' },
      { key: 'd-8', original: 'Hello Captain 5' },
      { key: 'd-9', original: 'Hello Captain 6' },
    ],
  })
  const confirmedAddressing = makeRole(2, 'Doctor', {
    policy_mode: 'speaker_only',
    spoken_samples: ['Call the doctor.'],
  })
  const anon = makeRole(3, '???', {
    variable: 'anon',
    is_anonymous: true,
    policy_mode: 'auto',
    aliases: ['未知', 'Mystery'],
    is_dynamic: true,
    dynamic_source_var: 'who_var',
    identity_paused_reason: '身份信息有变化',
  })
  const pausedRole = makeRole(4, 'Knight', {
    variable: 'knight',
    policy_mode: 'proper',
    policy_paused: true,
    policy_paused_reason: '策略已暂停',
    mention_rows: 0,
    lines_count: 3,
  })
  const blockedShared = {
    source_var: 'dyn_blocked',
    display_name: 'Stranger',
    pending: false,
    status: 'blocked' as const,
    primary_id: 5,
    can_confirm_spelling: false,
    block_reasons: ['存在玩家输入'],
    has_hidden_state: true,
    has_player_input: true,
    impact_rows: 2,
    samples: [],
    members: [{ id: 5, variable: 's1', display_name: 'Stranger', cn_name: '', lines_count: 2, def_file: 'a.rpy', def_line: 1 }],
  }
  const confirmedShared = {
    source_var: 'dyn_ok',
    display_name: 'Partner',
    pending: false,
    status: 'confirmed' as const,
    primary_id: 6,
    can_confirm_spelling: true,
    block_reasons: [],
    has_hidden_state: false,
    has_player_input: false,
    impact_rows: 3,
    samples: [],
    members: [{ id: 6, variable: 'p1', display_name: 'Partner', cn_name: '搭档', lines_count: 3, def_file: 'b.rpy', def_line: 2 }],
  }
  const distinctDup = {
    display_name: 'Sam',
    pending: false,
    status: 'distinct' as const,
    primary_id: null,
    can_group: false,
    block_reasons: ['已确认不同人'],
    impact_rows: 2,
    samples: [],
    members: [
      { ...makeRole(7, 'Sam', { variable: 'sam1' }), spoken_samples: ['Hi'] },
      { ...makeRole(8, 'Sam', { variable: 'sam2' }), spoken_samples: [] },
    ],
  }
  const pausedDup = {
    display_name: 'Pat',
    pending: true,
    status: 'paused' as const,
    primary_id: 9,
    can_group: true,
    block_reasons: [],
    impact_rows: 1,
    samples: [],
    members: [
      { ...makeRole(9, 'Pat', { variable: 'pat1' }), spoken_samples: [] },
      { ...makeRole(10, 'Pat', { variable: 'pat2' }), spoken_samples: [] },
    ],
  }
  return {
    revision: 1,
    role_issues_count: 3,
    speaker_suggestions: [captain],
    shared_dynamic_groups: [blockedShared, confirmedShared],
    duplicate_groups: [distinctDup, pausedDup],
    paused_alerts: [
      { kind: 'policy', message: 'Knight 暂停', character_id: 4 },
      { kind: 'duplicate', message: 'Pat 暂停', primary_id: 9 },
      { kind: 'missing', message: '无目标提示', character_id: 999 },
    ],
    roles: [captain, confirmedAddressing, anon, pausedRole],
    history: [{ id: 1, revision: 1, action: 'apply', summary: '初始', created_at: '2026-01-01' }],
  }
}

function previewResponse(overrides: Record<string, unknown> = {}) {
  return {
    revision: 1,
    summary: '预览摘要',
    conflicts: [],
    can_apply: true,
    digest: 'dg-1',
    impact: {
      affected_rows: 2,
      source_refreshed: 1,
      historical_bound_count: 1,
      historical_bound_warnings: [
        { key: 'w1', original: 'a', raw: 'b', note: '历史警告 1' },
        { key: 'w2', original: 'c', raw: 'd', note: '历史警告 2' },
        { key: 'w3', original: 'e', raw: 'f', note: '历史警告 3' },
        { key: 'w4', original: 'g', raw: 'h', note: '历史警告 4' },
      ],
      samples: [
        {
          key: 's1',
          original: 'Captain left',
          before_source: '@@RTN999@@ left',
          after_source: 'plain left',
          before_unresolved: 1,
          after_unresolved: 0,
        },
      ],
    },
    ...overrides,
  }
}

function mountWorkspace(initialReport = makeRichReport()) {
  const report = ref(initialReport)
  const contextKey = ref('ctx-1')
  const disabled = ref(false)
  const emitted = {
    examples: [] as unknown[],
    reloads: 0,
    changed: 0,
    busy: [] as boolean[],
  }
  const Wrapper = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(NameRolePolicyWorkspace, {
          report: report.value,
          contextKey: contextKey.value,
          disabled: disabled.value,
          'onUpdate:report': (v: typeof initialReport) => { report.value = v },
          onExample: (key: string, focus?: unknown) => { emitted.examples.push({ key, focus }) },
          onReload: () => { emitted.reloads += 1 },
          onChanged: () => { emitted.changed += 1 },
          onBusy: (v: boolean) => { emitted.busy.push(v) },
        }),
      })
    },
  })
  const wrapper = mount(Wrapper, { attachTo: document.body })
  return { wrapper, report, contextKey, disabled, emitted }
}

function button(wrapper: ReturnType<typeof mount>, text: string) {
  const found = wrapper.findAll('button').find(b => b.text().includes(text))
  if (!found) throw new Error(`找不到按钮：${text}`)
  return found
}

describe('NameRolePolicyWorkspace 复杂分支与异常恢复', () => {
  beforeEach(() => {
    mockGet.mockReset()
    mockPost.mockReset()
    mockOk.mockReset()
    mockError.mockReset()
  })

  it('例句去重并上限 6 条，审查本句抛出偏移；预览冲突、历史警告和未知角色名正确展示', async () => {
    mockPost.mockResolvedValueOnce(previewResponse({ conflicts: ['存在规则冲突'], can_apply: false }))
    const ctx = mountWorkspace()
    expect(ctx.wrapper.findAll('.example-card')).toHaveLength(6)

    await button(ctx.wrapper, '审查本句').trigger('click')
    expect(ctx.emitted.examples[0]).toEqual({ key: 'd-1', focus: { start: 0, end: 7 } })

    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    const pvText = ctx.wrapper.get('.preview-panel').text()
    expect(pvText).toContain('存在规则冲突')
    expect(pvText).toContain('历史警告 1')
    expect(pvText).toContain('历史警告 3')
    expect(pvText).not.toContain('历史警告 4')
    expect(pvText).toContain('原角色已变更 → 无')
    try {
      await applyPreferences({ ui_locale: 'en' })
      await flushPromises()
      expect(ctx.wrapper.get('.preview-panel').text()).toContain('Original character changed → None')
    } finally {
      await applyPreferences({ ui_locale: 'zh-Hans' })
      await flushPromises()
    }
    expect(pvText).toContain('存在冲突，当前不可应用')
    expect(button(ctx.wrapper, '应用并下一项').attributes('disabled')).toBeDefined()

    // 收起按钮清除预览
    await button(ctx.wrapper, '收起').trigger('click')
    expect(ctx.wrapper.find('.preview-panel').exists()).toBe(false)
    ctx.wrapper.unmount()
  })

  it('覆盖暂停提示跳转、共用动态名清除、阻塞原因、匿名角色详情及不同人状态', async () => {
    const ctx = mountWorkspace()
    const alertButtons = ctx.wrapper.findAll('.alert-item button')
    // 跳转到无目标提示不应崩溃
    await alertButtons[2]!.trigger('click')
    // 跳转到 duplicate 暂停项 Pat
    await alertButtons[1]!.trigger('click')
    expect(ctx.wrapper.get('.detail-head h3').text()).toBe('Pat')
    expect(ctx.wrapper.find('input[value="ungroup"]').exists()).toBe(true)

    // 跳转到 Knight（individual 暂停）
    await alertButtons[0]!.trigger('click')
    expect(ctx.wrapper.get('.detail-head h3').text()).toBe('Knight')
    expect(ctx.wrapper.text()).toContain('策略已暂停')

    // 全部角色查看阻塞 shared、已确认 shared、distinct duplicate、匿名角色
    await button(ctx.wrapper, '全部角色').trigger('click')
    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('Stranger'))!.trigger('click')
    expect(ctx.wrapper.text()).toContain('存在玩家输入')
    expect(ctx.wrapper.text()).toContain('剧情揭示姓名前会保留隐藏称呼')
    expect(button(ctx.wrapper, '预览影响').attributes('disabled')).toBeDefined()

    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('Partner'))!.trigger('click')
    mockPost.mockResolvedValueOnce(previewResponse())
    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'clear_shared_dynamic_spelling', surface_form: 'Partner' }],
    })

    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('Sam'))!.trigger('click')
    expect(ctx.wrapper.text()).toContain('已确认不同人')
    expect(ctx.wrapper.text()).toContain('当前已标为不同人')

    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('???'))!.trigger('click')
    expect(ctx.wrapper.text()).toContain('匿名符号标签')
    expect(ctx.wrapper.text()).toContain('动态名称（who_var）')
    expect(ctx.wrapper.text()).toContain('身份信息有变化')
    ctx.wrapper.unmount()
  })

  it('预览/应用/刷新/撤销失败时给出错误提示，刷新失败触发 reload', async () => {
    const ctx = mountWorkspace()
    mockPost.mockRejectedValueOnce(new Error('preview boom'))
    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.get('[role="alert"]').text()).toContain('操作未完成')
    expect(mockError).toHaveBeenCalledTimes(1)

    // 预览成功但应用失败
    mockPost.mockResolvedValueOnce(previewResponse())
    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    mockPost.mockRejectedValueOnce(new Error('apply boom'))
    await button(ctx.wrapper, '应用并下一项').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.find('.preview-panel').exists()).toBe(false)
    expect(mockError).toHaveBeenCalledTimes(2)

    // 应用成功但刷新 report 失败 -> 触发 reload
    mockPost.mockResolvedValueOnce(previewResponse())
    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    mockPost.mockResolvedValueOnce({ revision: 2, summary: '完成' })
    mockGet.mockRejectedValueOnce(new Error('reload boom'))
    await button(ctx.wrapper, '应用并下一项').trigger('click')
    await flushPromises()
    expect(ctx.emitted.reloads).toBe(1)
    expect(ctx.emitted.changed).toBe(1)

    // 撤销预览成功但确认撤销失败
    mockPost.mockResolvedValueOnce(previewResponse({ history_id: 1 }))
    await ctx.wrapper.get('.undo-global').trigger('click')
    await flushPromises()
    mockPost.mockRejectedValueOnce(new Error('undo boom'))
    await button(ctx.wrapper, '确认撤销').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.find('.preview-panel').exists()).toBe(false)
    ctx.wrapper.unmount()
  })

  it('超过 30 个角色时触发分页切换，切换 contextKey 重置选择与在途状态', async () => {
    const manyRoles = Array.from({ length: 32 }, (_, i) =>
      makeRole(100 + i, `Role${String(i + 1).padStart(2, '0')}`, { mention_rows: 35 - i }),
    )
    const report = {
      revision: 1,
      role_issues_count: 0,
      speaker_suggestions: [],
      shared_dynamic_groups: [],
      duplicate_groups: [],
      paused_alerts: [],
      roles: manyRoles,
      history: [],
    }
    const ctx = mountWorkspace(report)
    await button(ctx.wrapper, '全部角色').trigger('click')
    await nextTick()
    expect(ctx.wrapper.find('.review-pages').exists()).toBe(true)

    const page2 = ctx.wrapper.findAll('.n-pagination-item').find(el => el.text().trim() === '2')
    expect(page2).toBeTruthy()
    await page2!.trigger('click')
    await nextTick()
    expect(ctx.wrapper.get('.detail-head h3').text()).toBe('Role31')

    ctx.contextKey.value = 'ctx-2'
    await nextTick()
    expect(ctx.emitted.busy.at(-1)).toBe(false)
    ctx.wrapper.unmount()
  })

  it('覆盖批量应用清空全部待处理、外部更新 report 重置选项及 disabled 锁定', async () => {
    const report = makeRichReport()
    const fresh = {
      ...report,
      revision: 2,
      speaker_suggestions: [],
      duplicate_groups: [],
      roles: report.roles.map(r => ({ ...r, policy_paused: false, policy_mode: 'speaker_only' as const })),
    }
    const ctx = mountWorkspace(report)
    mockPost.mockResolvedValueOnce(previewResponse({ summary: '批量设置完成' }))
    await button(ctx.wrapper, '批量预览：正文不关联').trigger('click')
    await flushPromises()

    mockPost.mockResolvedValueOnce({ revision: 2, summary: '批量完成' })
    mockGet.mockResolvedValueOnce(fresh)
    await button(ctx.wrapper, '确认批量应用').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.text()).toContain('待处理项已清空')

    // 外部传入新 report 应自动采纳并重置选项
    ctx.report.value = {
      ...fresh,
      revision: 3,
      roles: [makeRole(201, 'Newcomer', { policy_mode: 'review', mention_rows: 2, lines_count: 5 })],
    }
    await nextTick()
    await button(ctx.wrapper, '全部角色').trigger('click')
    await nextTick()
    expect(ctx.wrapper.text()).toContain('Newcomer')

    // 选中未变更的 Newcomer 提示已是生效设置
    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('Newcomer'))!.trigger('click')
    await nextTick()
    expect(ctx.wrapper.text()).toContain('当前选项已是生效设置')

    // 禁用态锁住按钮
    ctx.disabled.value = true
    await nextTick()
    expect(ctx.wrapper.get('.undo-global').attributes('disabled')).toBeDefined()
    ctx.wrapper.unmount()
  })

  it('覆盖批量应用失败、重复组无法建组默认选不同人以及撤销不可应用提示', async () => {
    const report = {
      ...makeRichReport(),
      speaker_suggestions: [makeRole(1, 'Captain', { suggested_mode: 'speaker_only', mention_rows: 3 })],
      duplicate_groups: [
        {
          display_name: 'Ghost',
          pending: true,
          status: 'suggested' as const,
          primary_id: null,
          can_group: false,
          block_reasons: ['缺少唯一主角色'],
          impact_rows: 2,
          samples: [{ key: 'g-1', original: 'Ghost passed by.', speaker: 'a', file: 'g.rpy', line: 9 }],
          members: [
            { ...makeRole(30, 'Ghost', { variable: 'g1' }), spoken_samples: [] },
            { ...makeRole(31, 'Ghost', { variable: 'g2' }), spoken_samples: [] },
          ],
        },
      ],
      roles: [makeRole(1, 'Captain', { suggested_mode: 'speaker_only', mention_rows: 3 })],
    }
    const ctx = mountWorkspace(report)

    // 批量应用失败清除预览并提示错误
    mockPost.mockResolvedValueOnce(previewResponse())
    await button(ctx.wrapper, '批量预览：正文不关联').trigger('click')
    await flushPromises()
    mockPost.mockRejectedValueOnce(new Error('bulk apply fail'))
    await button(ctx.wrapper, '确认批量应用').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.find('.preview-panel').exists()).toBe(false)
    expect(mockError).toHaveBeenCalled()

    // 切换 Ghost，验证不可建组原因、例句来源元数据与 mark_distinct 预览
    await ctx.wrapper.findAll('.role-entry').find(e => e.text().includes('Ghost'))!.trigger('click')
    await nextTick()
    expect(ctx.wrapper.text()).toContain('缺少唯一主角色')
    expect(ctx.wrapper.text()).toContain('g.rpy:9')
    mockPost.mockResolvedValueOnce(previewResponse({ can_apply: false, conflicts: ['冲突'] }))
    await button(ctx.wrapper, '预览影响').trigger('click')
    await flushPromises()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/policy/preview', {
      operations: [{ op: 'mark_distinct', display_name: 'Ghost', member_ids: [30, 31] }],
    })
    expect(button(ctx.wrapper, '应用并下一项').attributes('disabled')).toBeDefined()

    // 撤销预览失败显示错误
    mockPost.mockRejectedValueOnce(new Error('undo preview fail'))
    await ctx.wrapper.get('.undo-global').trigger('click')
    await flushPromises()
    expect(ctx.wrapper.get('[role="alert"]').text()).toContain('操作未完成')
    ctx.wrapper.unmount()
  })
})
