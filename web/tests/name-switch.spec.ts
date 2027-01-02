import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it, vi } from 'vitest'
import { h, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { NDialogProvider, NMessageProvider, NSelect, NSwitch } from 'naive-ui'
import EmbeddedWorkspace from '../src/components/EmbeddedWorkspace.vue'
import ReviewAI from '../src/components/ReviewAI.vue'
import NameReviewDialog from '../src/components/NameReviewDialog.vue'
import NamesPage from '../src/pages/NamesPage.vue'

beforeEach(() => { setActivePinia(createPinia()) })

it('逐句候选按角色筛选，列表和送审预览使用同一 ID，清除后恢复', async () => {
  api.get.mockResolvedValue({})
  api.post.mockReset().mockResolvedValue({
    rows: [{ key: 'ui-1', status: 'uncertain', original: '…', raw: '诺瓦', before: '诺瓦', after: '诺瓦',
      reason_codes: ['reverse_only'], reverse_spans: [{ start: 0, end: 2, text: '诺瓦' }], positions: [],
      candidates: [12], context: [], hits: [], links: [], file: 'sample.rpy', kind: 'ui', confidence: 'rule' }],
    page: 1, total: 3, counts: { check: 3 }, tab: 'check', candidate_counts: { 12: 3 },
  })
  const wrapper = mount({
    render: () => h(NMessageProvider, null, {default: () => h(NDialogProvider, null, {
      default: () => h(NameReviewDialog, {initialCheck: true, characters: [
        {id: 12, original: 'Nova', variable: 'nv', translated: '诺瓦', keep_original: false},
      ]}),
    })}),
  })
  try {
    await flushPromises()
    const click = (label: string) => Array.from(document.querySelectorAll('button'))
      .find(b => b.textContent?.trim() === label)!.click()
    expect([...document.querySelectorAll('.nh-state-pending')].map(m => m.textContent)).toEqual(['诺瓦', '诺瓦'])
    click('筛选')
    await flushPromises()
    const select = wrapper.findAllComponents(NSelect).find(s =>
      s.props('options')?.some(o => o.value === 12 && String(o.label).includes('Nova')))!
    expect(select.props('options')?.[1]?.label).toContain('3')
    select.vm.$emit('update:value', 12)
    await vi.waitFor(() => expect(api.post.mock.calls.at(-1)?.[1]).toMatchObject({candidate_id:12, tab:'check', page:1}))
    expect(wrapper.getComponent(ReviewAI).props('filters')).toMatchObject({candidate_id:12})
    const one = wrapper.findAllComponents(ReviewAI).find(ai => ai.props('one') === 'ui-1')
    expect(one?.props('filters')).toMatchObject({ candidate_id: 12, tab: 'check' })
    const category = (label: string) => Array.from(document.querySelectorAll('button[aria-pressed]'))
      .find(b => b.textContent?.trim().startsWith(label))!.click()
    category('角色与称呼')
    await flushPromises()
    category('需要判断')
    await flushPromises()
    expect(wrapper.getComponent(ReviewAI).props('filters')).toMatchObject({candidate_id:12})
    click('清除筛选')
    await vi.waitFor(() => expect(api.post.mock.calls.at(-1)?.[1].candidate_id).toBeUndefined())
  } finally { wrapper.unmount() }
})

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn() }))
const toastError = vi.hoisted(() => vi.fn())
const toastOk = vi.hoisted(() => vi.fn())
vi.mock('../src/components/CodeSnippet.vue', () => ({ default: {template:'<div/>'} }))
vi.mock('../src/components/PageHeader.vue', () => ({ default: {} }))
vi.mock('../src/helpContent', () => ({}))
vi.mock('../src/api/client', () => ({ api, toastError, toastOk }))
vi.mock('../src/stores/session', () => ({
  useSessionStore: () => ({ hasTranslator: false, currentProject: 'Demo', refresh: vi.fn() }),
}))
vi.mock('../src/composables/useJobTask', () => ({ useJobTask: () => ({ isRunning: ref(false), activeJob: ref(null) }) }))
vi.mock('../src/composables/usePageScroll', () => ({ usePageScroll: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({}) }))

it('原名开关按角色 ID 更新，中文名仍可见', async () => {
  const row = {
    id: 12, original: 'Alice', translated: '爱丽丝', variable: 'a', lines: 3,
    keep_original: false, name_done: true, analyzed: false, aliases: [],
  }
  api.get.mockImplementation(async () => ({
    rows: [{ ...row }], total: 1, translated: 1, analyzed: 0,
  }))
  api.post.mockImplementation(async () => {
    row.keep_original = true
    return { updated: 1 }
  })
  const wrapper = mount({
    render: () => h(NMessageProvider, null, {
      default: () => h(NDialogProvider, null, { default: () => h(NamesPage) }),
    }),
  }, { global: { stubs: {
    PageHeader: true, ExportTextsDialog: true, ImportTextsDialog: true,
    ImportFromProjectDialog: true, Pager: true, ContextHint: true,
  } } })
  try {
    await flushPromises()
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/names/keep-original-all', {
      enabled: true, untranslated_only: false, ids: [12],
      expected_identities: { '12': { display_name: 'Alice', variable: 'a' } },
    })
    expect(api.patch).not.toHaveBeenCalled()
    expect(wrapper.getComponent(NSwitch).props('value')).toBe(true)
    expect(wrapper.text()).toContain('爱丽丝')
    expect(wrapper.text()).not.toContain('快速关联已有译文')
    const actions = wrapper.get('.page-toolbar__actions').findAll('button')
      .filter(b => !b.element.closest('[inert]')).map(b => b.text())
    expect(actions.slice(0, 4)).toEqual(['全部翻译+分析', '导出', '导入', '人名关联审查'])
    expect(wrapper.get('.toolbar-actions-group:not([inert])').findAll('button').map(b => b.text()).slice(0, 4))
      .toEqual(['全部翻译+分析', '导出', '导入', '人名关联审查'])

    // 批量选择含已消失的角色时不能仅提交剩余角色的快照。
    api.post.mockClear()
    api.get.mockResolvedValue({
      rows: [row, { ...row, id: 99, original: 'Bob', variable: 'b' }],
      total: 2, translated: 1, analyzed: 0,
    })
    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    await wrapper.get('thead .n-checkbox').trigger('click')
    expect(wrapper.text()).toContain('已选 2 人')
    api.get.mockResolvedValue({ rows: [row], total: 1, translated: 1, analyzed: 0 })
    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(api.post).not.toHaveBeenCalled()
    expect(wrapper.get('.toolbar-actions-group[inert][aria-hidden=true]').text()).toContain('关闭保留原名')
    expect(wrapper.get('.toolbar-actions-group:not([inert])').text()).not.toContain('关闭保留原名')
    expect(wrapper.text()).not.toContain('已选 1 人')
  } finally {
    wrapper.unmount()
  }
})


it('审查预览不调用模型，确认关联提交原文指纹和出现序号', async () => {
  const links = [{ id: 12, source: 'Alice', source_n: 1, target: '爱丽丝', target_n: 1 }]
  const item = {
    key: 'ui-1', fingerprint: 'snapshot', status: 'rule', original: 'Alice', raw: '爱丽丝',
    before: '爱丽丝', after: 'Alice', candidates: [12], context: [], hits: ['Alice'],
    kind: 'ui', file: 'screens.rpy', line: 3, links, confidence: 'rule',
  }
  const data = { rows: [item], tab: 'ready', page: 1, total: 1, proposed: {}, ai_count: 0,
    counts: { ready: 1, check: 0, more: 0, done: 0 } }
  api.post.mockReset().mockResolvedValueOnce(data).mockResolvedValueOnce({ updated: 1 })
    .mockResolvedValueOnce({ ...data, rows: [], total: 0, counts: { ...data.counts, ready: 0, done: 1 } })
    .mockResolvedValueOnce({ ...data, tab: 'done', rows: [{ ...item, status: 'ignored', links: [] }] })
    .mockResolvedValueOnce({ updated: 1 }).mockResolvedValueOnce(data)
  const wrapper = mount({
    render: () => h(NMessageProvider, null, {
      default: () => h(NDialogProvider, null, { default: () => h(NameReviewDialog, {
        characters: [{ id: 12, original: 'Alice', variable: 'a', translated: '爱丽丝', keep_original: true }],
      }) }),
    }),
  })
  try {
    await flushPromises()
    expect(document.querySelector<HTMLButtonElement>('button[title="重新扫描"]')?.disabled).toBe(false)
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).toHaveBeenCalledWith('/api/current/names/review/page',
      expect.objectContaining({ pending: true, deep: true, page: 1 }))
    const click = async (label: string) => {
      const button = Array.from(document.body.querySelectorAll('button')).find(el => el.textContent?.includes(label))
      expect(button).toBeTruthy()
      button!.click()
      await flushPromises()
    }
    expect(document.body.textContent).toContain('当前译文')
    expect(document.body.textContent).toContain('关联后')
    await click('确认关联')
    expect(api.post).toHaveBeenCalledWith('/api/current/names/review/apply', {
      pending: true, deep: true, changes: [{ key: 'ui-1', fingerprint: 'snapshot', ignore: false, links, proposed: {} }],
    })
    await click('已处理')
    await click('撤销忽略')
    expect(api.post).toHaveBeenCalledWith('/api/current/names/review/apply', {
      pending: true, deep: true, changes: [{ key: 'ui-1', fingerprint: 'snapshot', undo_ignore: true }],
    })
  } finally {
    wrapper.unmount()
  }
})

it.each(['names', 'embedded'] as const)('%s 按工作区默认范围预览，已勾选可切换并提交', async domain => {
  const names = domain === 'names'
  const runJob = vi.fn(async request => { await request() })
  api.post.mockClear().mockImplementation(async (_, body) => body.digest ? { job_id: 'demo' } :
    { total: 2, count: 1, manual: 1, cached: 0, digest: body.scope })
  const wrapper = mount(NMessageProvider, { slots: { default: () => h(ReviewAI, {
    domain, runJob, finished: vi.fn(), selected: ['1','2'], filters: { tab: 'check' }, disabled: false,
  }) } })
  await wrapper.get('button').trigger('click')
  await flushPromises()
  expect(api.post).toHaveBeenLastCalledWith('/api/current/review/ai', expect.objectContaining({
    domain, scope: 'selected', skip_cached: true, mode: 'smart', filters: { tab: 'check' },
    ...(names ? { permission: 'balanced', token_budget: 0, workspace: 'occurrence' } : {}),
  }))
  if (!names) expect(api.post.mock.calls.at(-1)![1]).not.toHaveProperty('permission')
  expect(document.body.textContent).toContain('实际送审 1 条')
  const inputs = document.body.querySelectorAll<HTMLInputElement>('input[type=radio]')
  inputs[2]!.click()
  await flushPromises()
  expect(runJob).not.toHaveBeenCalled()
  Array.from(document.body.querySelectorAll('button')).find(b=>b.textContent?.includes('开始审查'))!.click()
  await flushPromises()
  expect(runJob).toHaveBeenCalledOnce()
  expect(api.post).toHaveBeenLastCalledWith('/api/current/review/ai', expect.objectContaining({
    domain, digest: 'selected', scope: 'selected', keys: ['1','2'],
  }))
  wrapper.unmount()
})


it.each(['names','embedded'])('%s AI 审查完成后直接刷新当前全量列表，不进入隐藏筛选', async domain => {
  const names = domain === 'names'
  const keys = names ? ['ui-1','ui-2'] : ['1','2']
  const row = names ? {
    key: 'ui-1', fingerprint:'s', status:'bind', confidence:'high', original:'Alice', raw:'爱丽丝',
    before:'爱丽丝', after:'Alice', links:[], candidates:[], context:[], hits:[], file:'a', line:1, kind:'ui',
  } : { id:1, text:'Start', status:'pending', file:'a', line:1, raw:'Start', ai_keep:1, ai_reason:'展示' }
  api.get.mockResolvedValue({scanning:false})
  api.post.mockReset().mockResolvedValue({
    rows:[row], page:1, total:1, tab:names?'ready':'keep', proposed:{},
    counts:names ? {ready:1,conflict:1} : {keep:1,risk:1}, chosen:names?[row]:['1'],
  })
  const wrapper = mount({
    render: () => h(NMessageProvider,null,{default:()=> h(NDialogProvider,null,{
      default:()=> names ? h(NameReviewDialog,{characters:[]}) : h(EmbeddedWorkspace),
    })}),
  })
  try {
    await flushPromises()
    await wrapper.findComponent(ReviewAI).props('finished')(keys)
    await flushPromises()
    const [lastUrl, lastBody] = api.post.mock.calls.at(-1)!
    expect(lastUrl).toContain('/review/page')
    expect(lastBody).not.toHaveProperty('result_keys')
    expect(lastBody).toMatchObject({ tab: names ? 'ready' : 'keep', page: 1, selection: false })
    expect(document.body.textContent).not.toContain('本次 AI 审查')
    expect(document.body.querySelector('.entry.current.picked')).toBeFalsy()
    expect(document.body.querySelector('.entry.current')?.textContent).toContain(names?'AI · 建议关联':'AI · 建议提取')
    expect(api.post).toHaveBeenCalledTimes(2)
  } finally { wrapper.unmount() }
})


it.each(['names','embedded'])('%s 已处理表头只切换当前页，显式全选筛选结果才跨页撤销', async domain => {
  const names = domain === 'names'
  const row = names ? {
    key:'ui-1',fingerprint:'snapshot',status:'approved',confidence:'rule',original:'Alice',raw:'爱丽丝',
    before:'Alice', after:'Alice', bound:[12], linked:true, links:[], candidates:[], context:[], hits:[], file:'a', line:1, kind:'ui',
    source_parts:[{text:'Alice',marked:true}],target_parts:[{text:'Alice',marked:true}],
  } : {id:1,text:'Start',status:'marked',file:'a',line:1,raw:'Start',ai_keep:1,ai_reason:'展示'}
  api.get.mockResolvedValue({scanning:false})
  api.post.mockReset().mockResolvedValue({
    rows:[row],page:1,total:2,tab:'done',proposed:{},counts:{done:2},
    chosen:names?[row,{key:'ui-2',status:'ignored',fingerprint:'other'}]:['1','2'],
  })
  const wrapper = mount({
    render:()=>h(NMessageProvider,null,{default:()=>h(NDialogProvider,null,{
      default:()=>names?h(NameReviewDialog,{characters:[]}):h(EmbeddedWorkspace),
    })}),
  })
  try {
    await flushPromises()
    if (names) {
      expect(document.body.querySelectorAll('.entry .marked')).toHaveLength(2)
      expect(document.body.querySelectorAll('main .marked')).toHaveLength(2)
    }
    const click = async (label:string) => {
      const button = Array.from(document.body.querySelectorAll('button')).find(el=>el.textContent?.includes(label))
      expect(button).toBeTruthy()
      button!.click()
      await flushPromises()
    }
    const selectAll = document.body.querySelector<HTMLElement>('.list-head [role="checkbox"]')!
    const firstRow = document.body.querySelector<HTMLElement>('.entry [role="checkbox"]')!
    expect(selectAll.getAttribute('aria-checked')).toBe('false')
    firstRow.click()
    await flushPromises()
    expect(selectAll.getAttribute('aria-checked')).toBe('true')
    const requestCount = api.post.mock.calls.length
    selectAll.click()
    await flushPromises()
    expect(selectAll.getAttribute('aria-checked')).toBe('false')
    expect(firstRow.getAttribute('aria-checked')).toBe('false')
    expect(api.post).toHaveBeenCalledTimes(requestCount)
    await click('全选筛选结果')
    expect(selectAll.getAttribute('aria-checked')).toBe('true')
    expect(api.post).toHaveBeenLastCalledWith(expect.stringContaining('/review/page'),
      expect.objectContaining({ selection:true }))
    await click('撤销所选')
    expect(document.body.textContent).toContain(names?'撤销 1 条忽略':'统一重建翻译表')
    if (names) {
      await click('确认撤销')
      expect(api.post).toHaveBeenCalledWith('/api/current/names/review/apply',expect.objectContaining({
        changes:[{key:'ui-1',fingerprint:'snapshot',undo_processed:true},{key:'ui-2',fingerprint:'other',undo_processed:true}],
      }))
    }
  } finally { wrapper.unmount() }
})


it('同名组成员切换原名开关支持同步、解组、取消，检查失败时中止保存不降级', async () => {
  const row = {
    id: 1, original: 'Lake', translated: '莱克', variable: 'lake', lines: 10,
    keep_original: false, name_done: true, analyzed: false, aliases: [],
    identity_primary_id: 1, identity_is_primary: true,
  }
  const checkResp = {
    in_group: true,
    affected_rows: 3,
    digest: 'grp-digest-1',
    members: [
      { id: 1, variable: 'lake', display_name: 'Lake', is_primary: true, token_rows: 2 },
      { id: 2, variable: 'nvl_lake', display_name: 'Lake', is_primary: false, token_rows: 1 },
    ],
  }
  const mountPage = async () => {
    api.get.mockResolvedValue({ rows: [{ ...row }], total: 1, translated: 1, analyzed: 0 })
    const wrapper = mount({
      render: () => h(NMessageProvider, null, {
        default: () => h(NDialogProvider, null, { default: () => h(NamesPage) }),
      }),
    }, { global: { stubs: {
      PageHeader: true, ExportTextsDialog: true, ImportTextsDialog: true,
      ImportFromProjectDialog: true, Pager: true, ContextHint: true,
    } } })
    await flushPromises()
    return wrapper
  }

  // 1) 选择“同步全部成员” -> 带 group_action: 'sync'
  api.post.mockReset().mockImplementation(async (url: string) => (
    url.includes('rename-check') ? checkResp : { updated: 2 }
  ))
  let wrapper = await mountPage()
  try {
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    const btn = Array.from(document.body.querySelectorAll('button')).find(b => b.textContent?.includes('同步全部成员'))
    expect(btn).toBeTruthy()
    btn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/names/keep-original-all', {
      enabled: true, untranslated_only: false, ids: [1], group_action: 'sync', group_digest: 'grp-digest-1',
    })
  } finally { wrapper.unmount() }

  // 2) 选择“解组后仅改此人” -> 带 group_action: 'ungroup'
  api.post.mockReset().mockImplementation(async (url: string) => (
    url.includes('rename-check') ? checkResp : { updated: 1 }
  ))
  wrapper = await mountPage()
  try {
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    const btn = Array.from(document.body.querySelectorAll('button')).find(b => b.textContent?.includes('解组后仅改此人'))
    expect(btn).toBeTruthy()
    btn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/current/names/keep-original-all', {
      enabled: true, untranslated_only: false, ids: [1], group_action: 'ungroup', group_digest: 'grp-digest-1',
    })
  } finally { wrapper.unmount() }

  // 3) 取消弹窗 -> 不发送 keep-original-all
  api.post.mockReset().mockResolvedValueOnce(checkResp)
  wrapper = await mountPage()
  try {
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    const closeBtn = document.body.querySelector<HTMLElement>('.n-dialog__close')
    expect(closeBtn).toBeTruthy()
    closeBtn!.click()
    await flushPromises()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).not.toHaveBeenCalledWith('/api/current/names/keep-original-all', expect.anything())
  } finally { wrapper.unmount() }

  // 4) rename-check 接口失败 -> 弹错提示并中止保存，绝不降级成普通单人改名
  toastError.mockClear()
  api.post.mockReset().mockRejectedValueOnce(new Error('network error'))
  wrapper = await mountPage()
  try {
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    expect(toastError).toHaveBeenCalledOnce()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).not.toHaveBeenCalledWith('/api/current/names/keep-original-all', expect.anything())
  } finally { wrapper.unmount() }

  // 5) R7 P2-2：旧页面认为角色属于同名组但后端已失效/暂停（in_group=false）-> 中止保存并刷新列表，绝不退化为单人修改
  api.get.mockClear()
  api.post.mockReset().mockResolvedValueOnce({ in_group: false, affected_rows: 0, members: [], digest: '' })
  wrapper = await mountPage()
  try {
    const getsBefore = api.get.mock.calls.length
    wrapper.getComponent(NSwitch).vm.$emit('update:value', true)
    await flushPromises()
    expect(api.post).toHaveBeenCalledTimes(1)
    expect(api.post).not.toHaveBeenCalledWith('/api/current/names/keep-original-all', expect.anything())
    expect(api.get.mock.calls.length).toBeGreaterThan(getsBefore)
  } finally { wrapper.unmount() }
})

it('刷新返回同 ID 新 revision 时清空已选角色，不残留旧选择', async () => {
  const baseRow = {
    id: 12, original: 'Alice', translated: '爱丽丝', variable: 'a', lines: 3,
    keep_original: false, name_done: true, analyzed: true, aliases: [], revision: 'rev-1',
  }
  api.get.mockResolvedValue({ rows: [baseRow], total: 1, translated: 1, analyzed: 1 })
  const wrapper = mount({
    render: () => h(NMessageProvider, null, {
      default: () => h(NDialogProvider, null, { default: () => h(NamesPage) }),
    }),
  }, { global: { stubs: {
    PageHeader: true, ExportTextsDialog: true, ImportTextsDialog: true,
    ImportFromProjectDialog: true, Pager: true, ContextHint: true,
  } } })
  try {
    await flushPromises()
    await wrapper.get('tbody .n-checkbox').trigger('click')
    expect(wrapper.text()).toContain('已选 1 人')
    api.get.mockResolvedValue({ rows: [{ ...baseRow, revision: 'rev-2' }], total: 1, translated: 1, analyzed: 1 })
    await wrapper.get('button[title="刷新"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).not.toContain('已选 1 人')
    expect(wrapper.get('.toolbar-actions-group:not([inert])').text()).toContain('全部翻译+分析')
  } finally {
    wrapper.unmount()
  }
})
