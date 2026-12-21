import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import ListSearch from '../src/components/ListSearch.vue'

it('输入法组合期间不提交，回车与显式按钮各触发一次搜索', async () => {
  const wrapper = mount(ListSearch, { props: { value: '', placeholder: '搜索', explicit: true } })
  const input = wrapper.get('input')
  await input.setValue('港口')
  expect(wrapper.emitted('update:value')).toEqual([['港口']])
  await input.trigger('keydown', { key: 'Enter', isComposing: true })
  await input.trigger('keydown', { key: 'Enter', keyCode: 229 })
  expect(wrapper.emitted('submit')).toBeUndefined()
  await input.trigger('keydown', { key: 'Enter' })
  await wrapper.get('button').trigger('click')
  expect(wrapper.emitted('submit')).toHaveLength(2)
  await wrapper.setProps({ explicit: false })
  expect(wrapper.find('button').exists()).toBe(false)
  wrapper.unmount()
})
