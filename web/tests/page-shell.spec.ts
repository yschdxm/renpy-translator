import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PageShell from '../src/components/PageShell.vue'
import PageToolbar from '../src/components/PageToolbar.vue'
import PageHeader from '../src/components/PageHeader.vue'
import { h, ref } from 'vue'

it('工具栏只读时不留空操作区，切换选区时保留标题并独立更新操作与状态', async () => {
  const selected = ref(false)
  const w = mount(() => h(PageShell, null, {
    head: () => h(PageToolbar, null, {
      title: () => h(PageHeader, { title: '项目概览', subtitle: 'Demo' }),
      ...(selected.value ? {
        actions: () => h('button', { onClick: () => { selected.value = false } }, '取消选择'),
        meta: () => '已选 1 条',
      } : {}),
    }),
    default: () => h('button', { onClick: () => { selected.value = true } }, '选择'),
  }))
  const head = w.get('.page-shell__head')
  expect(head.find('.page-toolbar__actions').exists()).toBe(false)
  expect(head.find('.page-toolbar__meta').exists()).toBe(false)
  await w.get('.page-shell__body button').trigger('click')
  expect(head.get('.page-toolbar__title h2').text()).toBe('项目概览')
  expect(head.get('.page-toolbar__meta').text()).toBe('已选 1 条')
  await head.get('.page-toolbar__actions button').trigger('click')
  expect(head.text()).toBe('项目概览Demo')
  w.unmount()
})

describe('PageShell 页面骨架', () => {
  it('渲染 head/body/foot 三槽', () => {
    const w = mount(PageShell, {
      slots: {
        head: '<div class="h">工具栏</div>',
        default: '<div class="b">内容</div>',
        foot: '<div class="f">分页</div>',
      },
    })
    expect(w.find('.page-shell__head .h').text()).toBe('工具栏')
    expect(w.find('.page-shell__body .b').text()).toBe('内容')
    expect(w.find('.page-shell__foot .f').text()).toBe('分页')
  })

  it('缺省槽位不渲染对应容器（无 head/foot 时不留空行）', () => {
    const w = mount(PageShell, { slots: { default: 'x' } })
    expect(w.find('.page-shell__head').exists()).toBe(false)
    expect(w.find('.page-shell__foot').exists()).toBe(false)
    expect(w.find('.page-shell__body').exists()).toBe(true)
  })

  it('padded 默认带内边距类；padded=false（全幅布局）不带', () => {
    const padded = mount(PageShell, { slots: { head: 'h', default: 'x' } })
    expect(padded.find('.page-shell__head--pad').exists()).toBe(true)
    expect(padded.find('.page-shell__body--pad').exists()).toBe(true)
    const full = mount(PageShell, { props: { padded: false }, slots: { head: 'h', default: 'x' } })
    expect(full.find('.page-shell__head--pad').exists()).toBe(false)
    expect(full.find('.page-shell__body--pad').exists()).toBe(false)
  })
})
