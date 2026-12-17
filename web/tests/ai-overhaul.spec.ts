import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import {
  formatTokensBrief, parseTokensInput, pickDisplayUnit,
  switchDisplayUnit, validateCapacityPair,
} from '../src/lib/tokenUnits'
import { formatJobSummary, jobKindMeta } from '../src/lib/jobMeta'
import LiveActivityLine from '../src/components/LiveActivityLine.vue'
import { useJobsStore } from '../src/stores/jobs'

describe('模型容量单位无损换算与校验 (tokenUnits)', () => {
  it('128K = 131072 Tokens 与 M 单位往返无损', () => {
    const parsedK = parseTokensInput(128, 'K', '上下文窗口')
    expect(parsedK.error).toBe('')
    expect(parsedK.tokens).toBe(131072)

    const toM = switchDisplayUnit(131072, 'M')
    expect(toM.unit).toBe('M')
    expect(toM.value).toBe(0.125)
    expect(parseTokensInput(toM.value, toM.unit, '上下文窗口').tokens).toBe(131072)

    const toTokens = switchDisplayUnit(131072, 'tokens')
    expect(toTokens.unit).toBe('tokens')
    expect(toTokens.value).toBe(131072)
  })

  it('合法 1000 Tokens 保留且不可整除切换 M 时无损回显 Tokens', () => {
    expect(pickDisplayUnit(1000)).toEqual({ value: 1000, unit: 'tokens' })
    expect(parseTokensInput(1000, 'tokens', '最大输出长度').tokens).toBe(1000)
    // 1000 / 1048576 小数位数过多会回显 Tokens，绝不丢精度
    const toM = switchDisplayUnit(1000, 'M')
    expect(toM.fellBackToTokens).toBe(true)
    expect(toM.unit).toBe('tokens')
    expect(toM.value).toBe(1000)
    expect(formatTokensBrief(1000)).toBe('1,000 Tokens')
  })

  it('拒绝空值、零、负数、非整数 Token、溢出与共享窗口越界', () => {
    expect(parseTokensInput(null, 'K', '上下文窗口').error).toContain('上下文窗口')
    expect(parseTokensInput(0, 'K', '上下文窗口').error).toContain('大于 0')
    expect(parseTokensInput(-4, 'K', '上下文窗口').error).toContain('大于 0')
    expect(parseTokensInput(1.3, 'tokens', '上下文窗口').error).toContain('整数')
    expect(parseTokensInput(200, 'M', '上下文窗口').error).toContain('上限')

    expect(validateCapacityPair(4096, 4096)).toContain('小于')
    expect(validateCapacityPair(4096, 4000)).toContain('256')
    expect(validateCapacityPair(4096, 1000)).toBe('')
  })
})

describe('进度条下方实时活动组件 (LiveActivityLine)', () => {
  it('展示等待计时、思考文本、工具名称并在非活跃时零占位', () => {
    const empty = mount(LiveActivityLine, {
      props: { activity: null, active: true },
    })
    expect(empty.html()).toBe('<!--v-if-->')

    const waiting = mount(LiveActivityLine, {
      props: {
        active: true,
        activity: {
          request_id: 'r1', attempt: 1, seq: 1, kind: 'waiting',
          label: '等待模型响应', text: '', started_at: Date.now() / 1000 - 15, version: 1,
        },
      },
    })
    expect(waiting.text()).toContain('等待模型响应 · 已等待 00:15')
    expect(waiting.find('.live-activity').attributes('aria-live')).toBe('off')

    const thinking = mount(LiveActivityLine, {
      props: {
        active: true,
        activity: {
          request_id: 'r1', attempt: 1, seq: 2, kind: 'thinking',
          label: '思考', text: '正在判断角色归属', started_at: Date.now() / 1000, version: 2,
        },
      },
    })
    expect(thinking.text()).toContain('思考')
    expect(thinking.text()).toContain('正在判断角色归属')

    const inactive = mount(LiveActivityLine, {
      props: {
        active: false,
        activity: {
          request_id: 'r1', attempt: 1, seq: 2, kind: 'content',
          label: '生成中', text: '译文', started_at: Date.now() / 1000, version: 2,
        },
      },
    })
    expect(inactive.html()).toBe('<!--v-if-->')
  })
})

describe('任务元数据与活动状态管理 (jobMeta & jobs store)', () => {
  it('覆盖 names.review 与审查/翻译汇总文案', () => {
    expect(jobKindMeta('names.review').label).toBe('人名关联审查')
    expect(jobKindMeta('names.review').route).toBe('/names')
    expect(jobKindMeta('embedded.auto').route).toBe('/strings')

    expect(formatJobSummary({
      manual_skipped: 3, cache_reused: 12, sent: 10, decided: 8, manual_needed: 2, failed: 0,
    })).toBe('人工跳过 3 · 缓存复用 12 · 送审 10 · 明确 8 · 待判断 2')

    expect(formatJobSummary({ translated: 18, total: 20, stashed: 2 })).toBe('成功 18/20 · 待重试 2')
  })

  it('切换项目时清空所有任务视图上的临时活动行', () => {
    setActivePinia(createPinia())
    const store = useJobsStore()
    store.jobs.set('j1', {
      id: 'j1', kind: 'texts.translate-all.dialogue', label: '对话翻译',
      status: 'running', progress: 0.5, stage: '翻译中',
      payload: null, question: null, result: null, error: null, logs: [],
      activity: {
        request_id: 'r1', attempt: 1, seq: 3, kind: 'content',
        label: '生成中', text: '你好', started_at: 1000, version: 3,
      },
      dialogOpen: false, sseFailed: false, cancelling: false,
    })
    store.clearActivities()
    expect(store.jobs.get('j1')?.activity).toBeNull()
  })
})
