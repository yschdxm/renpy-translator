import { mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import { h } from 'vue'
import PageToolbar from '../src/components/PageToolbar.vue'
import PageRefresh from '../src/components/PageRefresh.vue'
import SelectionActions from '../src/components/SelectionActions.vue'

it('切换选区只保留一组可操作按钮，数量播报和取消状态跟随选择', async () => {
  const clear = vi.fn()
  const page = mount(SelectionActions, {
    props: { count: 0, onClear: clear },
    slots: { default: '<button>导出</button>', primary: '<button>翻译</button>', selected: '<button>清空</button>' },
  })
  const visible = () => page.get('.toolbar-actions-group:not([inert])')
  expect(visible().text()).toBe('导出')
  expect(page.get('[role="status"]').text()).toBe('')
  await page.setProps({ count: 3, disabled: true })
  expect(page.get('[role="status"]').text()).toContain('3')
  expect(page.get('[inert][aria-hidden="true"]').text()).toBe('导出')
  expect(visible().findAll('button').map(b => b.text())).toEqual(['翻译', '清空', '取消选择（Esc）'])
  const cancel = visible().findAll('button')[2]!
  await cancel.trigger('click')
  expect(clear).not.toHaveBeenCalled()
  await page.setProps({ disabled: false, people: true })
  expect(page.get('[role="status"]').text()).toContain('3 人')
  await cancel.trigger('click')
  expect(clear).toHaveBeenCalledTimes(1)
  await page.setProps({ count: 0 })
  expect(visible().text()).toBe('导出')
  page.unmount()
})

it('刷新固定在操作末尾，图标有读屏名称，执行期间禁止重复触发', async () => {
  const refresh = vi.fn()
  const page = mount(PageToolbar, {
    slots: {
      refresh: () => h(PageRefresh, { onRefresh: refresh }),
      actions: '<button>新建</button>',
    },
  })
  const button = page.get('.page-toolbar__actions > button:last-child')
  expect(button.attributes('aria-label')).toBe('刷新')
  expect(button.text()).toBe('')
  await button.trigger('click')
  expect(refresh).toHaveBeenCalledTimes(1)
  const retry = mount(PageRefresh, { props: { loading: true, failed: true, onRefresh: refresh } })
  expect(retry.get('[role="alert"]').text()).toBe('加载失败')
  await retry.get('button').trigger('click')
  expect(refresh).toHaveBeenCalledTimes(1)
  await retry.setProps({ loading: false })
  await retry.get('button[aria-label="重试"]').trigger('click')
  expect(refresh).toHaveBeenCalledTimes(2)
  retry.unmount()
  page.unmount()
})
