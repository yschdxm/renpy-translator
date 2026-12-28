import { describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
import { mount } from '@vue/test-utils'
import { NMessageProvider } from 'naive-ui'

vi.mock('../src/api/client', () => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
  toastError: vi.fn(), toastOk: vi.fn(),
}))
import OverrideConflictsAlert from '../src/components/OverrideConflictsAlert.vue'

const glossarySample = {
  kind: 'glossary', label: '术语表', original: "Temptation's Ballad",
  entry: '诱惑之', injected: '旧译名',
}
const nameSample = {
  kind: 'name', label: '人名表', original: 'Stephanie',
  entry: '斯蒂芬妮', injected: '史蒂芬妮',
}

function mountAlert(props: { count: number; samples: unknown[] }) {
  const Host = defineComponent({
    setup: () => () => h(NMessageProvider, null,
      { default: () => h(OverrideConflictsAlert, props) }),
  })
  const w = mount(Host)
  return w.findComponent(OverrideConflictsAlert)
}

describe('同名冲突提示', () => {
  it('展开查看冲突条目与双方译名，不含输入框', async () => {
    const alert = mountAlert({ count: 2, samples: [glossarySample, nameSample] })
    expect(alert.get('details').element.open).toBe(false)
    await alert.get('summary').trigger('click')
    expect(alert.get('details').element.open).toBe(true)
    const text = alert.text()
    expect(text).toContain('2 条')
    expect(text).toContain("Temptation's Ballad")
    expect(text).toContain('诱惑之')
    expect(text).toContain('旧译名')
    expect(text).toContain('Stephanie')
    expect(text).toContain('斯蒂芬妮')
    expect(text).toContain('史蒂芬妮')
    expect(alert.findAll('input')).toHaveLength(0)
  })

  it('样例条数少于总数时提示其余条数', () => {
    const alert = mountAlert({ count: 5, samples: [glossarySample] })
    expect(alert.text()).toContain('其余 4 条')
  })

  it('无冲突时不渲染', () => {
    const alert = mountAlert({ count: 0, samples: [] })
    expect(alert.text()).toBe('')
  })

  it('逐条修订按钮发出 review', async () => {
    const alert = mountAlert({ count: 1, samples: [glossarySample] })
    await alert.find('button').trigger('click')
    expect(alert.emitted('review')).toHaveLength(1)
  })
})
