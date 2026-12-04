import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PageShell from '../src/components/PageShell.vue'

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
