import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { NPagination } from 'naive-ui'
import Pager from '../src/components/Pager.vue'

describe('Pager 分页条', () => {
  it('显示总数，页码与每页条数变化原样抛给父组件', async () => {
    const w = mount(Pager, { props: { page: 2, pageSize: 50, itemCount: 810 } })
    expect(w.text()).toContain('共 810 条')

    const pager = w.findComponent(NPagination)
    expect(pager.props('page')).toBe(2)
    expect(pager.props('pageSize')).toBe(50)
    expect(pager.props('itemCount')).toBe(810)

    await pager.vm.$emit('update:page', 3)
    await pager.vm.$emit('update:pageSize', 100)
    expect(w.emitted('update:page')).toEqual([[3]])
    expect(w.emitted('update:pageSize')).toEqual([[100]])
  })

  it('每页条数选项默认 20/50/100，可关闭选择器', () => {
    const w = mount(Pager, { props: { page: 1, pageSize: 50, itemCount: 10 } })
    const pager = w.findComponent(NPagination)
    expect(pager.props('pageSizes')).toEqual([20, 50, 100])
    expect(pager.props('showSizePicker')).toBe(true)

    const noPicker = mount(Pager, {
      props: { page: 1, pageSize: 50, itemCount: 10, showSizePicker: false },
    })
    expect(noPicker.findComponent(NPagination).props('showSizePicker')).toBe(false)
  })
})
