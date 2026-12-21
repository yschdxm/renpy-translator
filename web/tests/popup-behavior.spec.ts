import { expect, it, vi } from 'vitest'
import { h } from 'vue'
import { NodeTypes, parse, type TemplateChildNode } from '@vue/compiler-dom'
import { flushPromises, mount } from '@vue/test-utils'
import { NPopconfirm } from 'naive-ui'
import PersistentConfirm from '../src/components/PersistentConfirm.vue'

const sources = import.meta.glob<string>('../src/**/*.vue', { eager: true, query: '?raw', import: 'default' })

it('所有模态框、抽屉和确认框均禁止点击空白关闭', () => {
  const violations: string[] = []
  for (const [path, source] of Object.entries(sources)) {
    function check(nodes: TemplateChildNode[]) {
      for (const node of nodes) {
        if (node.type !== NodeTypes.ELEMENT) continue
        const tag = node.tag.replaceAll('-', '').toLowerCase()
        if (tag === 'nmodal' || tag === 'ndrawer') {
          const locked = node.props.some(prop => prop.type === NodeTypes.DIRECTIVE &&
            prop.name === 'bind' && prop.arg?.loc.source === 'mask-closable' && prop.exp?.loc.source === 'false')
          if (!locked) violations.push(path + ':' + node.loc.start.line)
        }
        check(node.children)
      }
    }
    check(parse(source, { parseMode: 'sfc' }).children)
    if (!path.endsWith('/PersistentConfirm.vue') && /\bNPopconfirm\b|<n-popconfirm\b/.test(source)) {
      violations.push(path + ' 请使用 PersistentConfirm')
    }
    if (/\bdialog\.(?:warning|info|error|success|create)\((?!\s*\{\s*maskClosable:\s*false\b)/.test(source)) {
      violations.push(path + ' 对话框未禁用遮罩关闭')
    }
  }
  expect(Object.keys(sources).length).toBeGreaterThan(0)
  expect(violations).toEqual([])
})

it('气泡确认保留外部点击和操作拒绝时的状态，显式确认或取消才关闭', async () => {
  const action = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
  const wrapper = mount(PersistentConfirm, {
    props: { onPositiveClick: action },
    slots: { trigger: () => h('button', '打开'), default: () => '确认操作？' },
  })
  const popup = wrapper.getComponent(NPopconfirm)
  const request = async (value: boolean) => {
    popup.vm.$emit('update:show', value)
    await flushPromises()
  }
  await request(true)
  await request(false)
  expect(popup.props('show')).toBe(true)
  expect(action).not.toHaveBeenCalled()
  await popup.props('onPositiveClick')!(new MouseEvent('click'))
  expect(popup.props('show')).toBe(true)
  await popup.props('onPositiveClick')!(new MouseEvent('click'))
  expect(popup.props('show')).toBe(false)
  await request(true)
  popup.props('onNegativeClick')!(new MouseEvent('click'))
  await flushPromises()
  expect(popup.props('show')).toBe(false)
  expect(action).toHaveBeenCalledTimes(2)
  wrapper.unmount()
})
