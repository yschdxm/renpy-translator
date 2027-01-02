import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NMessageProvider, NSelect } from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import ImportFromProjectDialog from '../src/components/ImportFromProjectDialog.vue'
import { useSessionStore } from '../src/stores/session'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function findButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.body.querySelectorAll('button'))
    .find(el => el.textContent?.trim() === text) as HTMLButtonElement | undefined
}

function clickCheckbox(labelText: string) {
  const boxes = Array.from(document.body.querySelectorAll('.n-checkbox'))
  const target = boxes.find(el => el.textContent?.trim() === labelText) as HTMLElement | undefined
  if (!target) throw new Error(`未找到复选项: ${labelText}`)
  target.click()
}

function mountDialog() {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().currentProject = 'target'
  const onUpdateShow = vi.fn()
  const onImported = vi.fn()
  const wrapper = mount(defineComponent({
    data: () => ({ show: false }),
    render() {
      return h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(ImportFromProjectDialog, {
            show: this.show,
            presetTypes: ['dialogue'],
            'onUpdate:show': (v: boolean) => { onUpdateShow(v); this.show = v },
            onImported,
          })))
    },
  }), { attachTo: document.body, global: { plugins: [pinia] } })
  return { wrapper, onUpdateShow, onImported }
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('ImportFromProjectDialog', () => {
  it('两段式预览与批量选择后按 expected_digest 应用导入', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (url === '/api/current/import/from-projects') {
        return jsonResponse({ projects: [{ name: 'old-game' }, { name: 'other' }] })
      }
      if (url === '/api/current/import/from-project/preview') {
        return jsonResponse({
          direct: [
            { type: 'dialogue', key: 1, original: 'Hi', source_original: 'Hi', current: '', incoming: '嗨', score: 1, kind: 'exact' },
          ],
          conflict: [
            { type: 'dialogue', key: 2, original: 'Bye', source_original: 'Bye', current: '再见', incoming: '拜拜', score: 1, kind: 'exact' },
          ],
          review: [
            { type: 'dialogue', key: 3, original: 'Good morning!', source_original: 'Good morning', current: '', incoming: '早上好', score: 0.92, kind: 'fuzzy' },
            { type: 'dialogue', key: 4, original: 'Look out', source_original: 'Look up', current: '', incoming: '抬头看', score: 0.72, kind: 'fuzzy' },
          ],
          same: { dialogue: 5 },
          digest: 'dig-abc',
        })
      }
      if (url === '/api/current/import/from-project/apply' && init?.method === 'POST') {
        return jsonResponse({ counts: { dialogue: 3 } })
      }
      if (url === '/api/session') {
        return jsonResponse({
          current_project: 'target',
          has_translator: true,
          stats: {},
          project_version: '1',
          project_update_needed: false,
        })
      }
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const { wrapper, onUpdateShow, onImported } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      // 未选源项目 -> 警告
      findButton('预览')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('请选择源项目')

      // 选择源项目
      const select = wrapper.findComponent(NSelect)
      select.vm.$emit('update:value', 'old-game')
      await flushPromises()

      // 取消类型勾选 -> 警告
      clickCheckbox('对话')
      await flushPromises()
      findButton('预览')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('请选择内容类型')

      // 勾回类型 -> 进入预览
      clickCheckbox('对话')
      await flushPromises()
      findButton('预览')!.click()
      await flushPromises()

      // 默认：direct 1 勾选，conflict 保留当前，review 不勾选，same 5
      expect(document.body.textContent).toContain('可直接导入 1')
      expect(document.body.textContent).toContain('冲突 1')
      expect(document.body.textContent).toContain('疑似匹配 2')
      expect(document.body.textContent).toContain('相同跳过 5 条 · 已选 1 条')

      // 批量操作：direct 全不选 -> 已选 0；再全选 -> 1
      findButton('全不选')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 0 条')
      findButton('全选')!.click()
      await flushPromises()

      // 冲突全部用源 -> 2
      findButton('全部用源')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 2 条')

      // 疑似匹配 >=90% 全部导入 -> 3（仅 key=3 score=0.92）
      findButton('≥90% 全部导入')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 3 条')

      findButton('全部导入')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 4 条')
      findButton('≥90% 全部导入')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 3 条')

      // 确认导入
      findButton('导入 3 条')!.click()
      await flushPromises()

      const applyCall = fetchMock.mock.calls.find(([u]) => u === '/api/current/import/from-project/apply')
      expect(applyCall).toBeTruthy()
      const body = JSON.parse(String(applyCall![1]?.body))
      expect(body).toEqual({
        source_project: 'old-game',
        types: ['dialogue'],
        expected_digest: 'dig-abc',
        selections: [
          { type: 'dialogue', key: 1 },
          { type: 'dialogue', key: 3 },
          { type: 'dialogue', key: 2 },
        ],
      })
      expect(document.body.textContent).toContain('已导入 3 条译文')
      expect(onUpdateShow).toHaveBeenCalledWith(false)
      expect(onImported).toHaveBeenCalledOnce()
    } finally {
      wrapper.unmount()
    }
  })

  it('空预览展示空状态，支持返回第一步与冲突单行切换', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (url === '/api/current/import/from-projects') {
        return jsonResponse({ projects: [{ name: 'empty-proj' }] })
      }
      if (url === '/api/current/import/from-project/preview') {
        return jsonResponse({ direct: [], conflict: [], review: [], same: {}, digest: 'd0' })
      }
      return jsonResponse({})
    })

    const { wrapper, onUpdateShow } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      wrapper.findComponent(NSelect).vm.$emit('update:value', 'empty-proj')
      await flushPromises()
      findButton('预览')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('没有可导入的条目')

      findButton('返回')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('源项目')

      findButton('取消')!.click()
      await flushPromises()
      expect(onUpdateShow).toHaveBeenCalledWith(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('预览接口或应用接口失败时提示错误并保持打开', async () => {
    let failApply = true
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (url === '/api/current/import/from-projects') {
        return jsonResponse({ projects: [{ name: 'src' }] })
      }
      if (url === '/api/current/import/from-project/preview') {
        return jsonResponse({
          direct: [],
          conflict: [
            { type: 'dialogue', key: 9, original: 'Q', source_original: 'Q', current: 'A', incoming: 'B', score: 1, kind: 'exact' },
          ],
          review: [],
          same: {},
          digest: 'stale',
        })
      }
      if (url === '/api/current/import/from-project/apply' && failApply) {
        return jsonResponse({ error: { code: 'STALE', message: '预览已过期，请重新预览', detail: '' } }, 409)
      }
      return jsonResponse({ counts: {} })
    })

    const { wrapper, onUpdateShow } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      wrapper.findComponent(NSelect).vm.$emit('update:value', 'src')
      await flushPromises()
      findButton('预览')!.click()
      await flushPromises()

      // 通过表格内 NRadioGroup 切换冲突单行到 source
      const radioGroup = document.body.querySelectorAll('.n-radio-button')
      const useSource = Array.from(radioGroup).find(el => el.textContent?.trim() === '用源') as HTMLElement
      useSource.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已选 1 条')

      findButton('导入 1 条')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('预览已过期，请重新预览')
      expect(onUpdateShow).not.toHaveBeenCalled()
    } finally {
      wrapper.unmount()
    }
  })

  it('加载源项目列表失败时提示错误', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      jsonResponse({ error: { code: 'ERR', message: '读取项目列表失败', detail: '' } }, 500))
    const { wrapper } = mountDialog()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()
      expect(document.body.textContent).toContain('读取项目列表失败')
    } finally {
      wrapper.unmount()
    }
  })
})
