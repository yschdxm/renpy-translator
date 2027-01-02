import { applyPreferences } from '../src/i18n'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NMessageProvider } from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import ExportTextsDialog from '../src/components/ExportTextsDialog.vue'
import { useSessionStore } from '../src/stores/session'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function mountDialog(props: {
  show: boolean
  presetTypes: Array<'dialogue' | 'ui' | 'names' | 'glossary'>
  filterScope?: {
    content_type: 'dialogue' | 'ui'
    filter_mode: string
    search: string
    character: string
  } | null
}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = 'demo game'
  const onUpdateShow = vi.fn()
  const Host = defineComponent({
    setup() {
      return () => h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(ExportTextsDialog, {
            ...props,
            'onUpdate:show': onUpdateShow,
          })))
    },
  })
  const wrapper = mount(Host, {
    attachTo: document.body,
    global: { plugins: [pinia] },
  })
  return { wrapper, onUpdateShow, session }
}

function findButton(text: string): HTMLButtonElement | undefined {
  return Array.from(document.body.querySelectorAll('button'))
    .find(el => el.textContent?.trim() === text) as HTMLButtonElement | undefined
}

function clickRadio(labelText: string) {
  const radios = Array.from(document.body.querySelectorAll('.n-radio'))
  const target = radios.find(el => el.textContent?.trim() === labelText) as HTMLElement | undefined
  if (!target) throw new Error(`未找到单选项: ${labelText}`)
  target.click()
}

function clickCheckbox(labelText: string) {
  const boxes = Array.from(document.body.querySelectorAll('.n-checkbox'))
  const target = boxes.find(el => el.textContent?.trim() === labelText) as HTMLElement | undefined
  if (!target) throw new Error(`未找到复选项: ${labelText}`)
  ;(target.querySelector('.n-checkbox-box') as HTMLElement | null)?.click() || target.click()
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('ExportTextsDialog', () => {
  it('打开时预选当前类型和默认列，支持带筛选快照导出并展示下载/定位入口', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (url === '/api/current/export/texts' && init?.method === 'POST') {
        return jsonResponse({
          file: 'my export.xlsx',
          counts: { dialogue: 12, ui: 3 },
        })
      }
      if (String(url).includes('/packages/reveal')) {
        return jsonResponse({ ok: true })
      }
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const pinia = createPinia()
    setActivePinia(pinia)
    useSessionStore().currentProject = 'demo game'
    const updateShow = vi.fn()
    const w = mount(defineComponent({
      data: () => ({ show: false }),
      render() {
        return h(NConfigProvider, null, () =>
          h(NMessageProvider, null, () =>
            h(ExportTextsDialog, {
              show: this.show,
              presetTypes: ['dialogue'],
              filterScope: {
                content_type: 'dialogue',
                filter_mode: 'untranslated',
                search: 'hello',
                character: 'Alice',
              },
              'onUpdate:show': (v: boolean) => {
                updateShow(v)
                this.show = v
              },
            })))
      },
    }), { attachTo: document.body, global: { plugins: [pinia] } })

    try {
      await w.setData({ show: true })
      await flushPromises()
      expect(document.body.textContent).toContain('导出翻译文本')
      const typeLabels = Array.from(document.querySelectorAll('.n-checkbox'), el => el.textContent?.trim())
      expect(typeLabels).toEqual(expect.arrayContaining(['术语表', 'UI 字符串']))
      expect(document.body.textContent).toContain('对话翻译 · 导出列')

      try {
        await applyPreferences({ ui_locale: 'en' })
        await flushPromises()
        expect(document.body.textContent).toContain('UI Strings')
        expect(document.body.textContent).not.toMatch(/人名表|对话翻译|术语表/)
      } finally {
        await applyPreferences({ ui_locale: 'zh-Hans' })
        await flushPromises()
      }
      clickCheckbox('术语表')
      await flushPromises()
      expect(document.body.textContent).toContain('提取来源')
      expect(document.body.textContent).toContain('录入方式')
      clickCheckbox('术语表')
      await flushPromises()
      // 选择仅当前筛选结果，校验筛选摘要
      clickRadio('仅当前筛选结果')
      await flushPromises()
      expect(document.body.textContent).toContain('未翻译')
      expect(document.body.textContent).toContain('角色「Alice」')
      expect(document.body.textContent).toContain('搜索「hello」')

      // 追加 UI 字符串并填写带空格的文件名
      clickCheckbox('UI 字符串')
      await flushPromises()
      const nameInput = document.body.querySelector('input[placeholder*="文件名"]') as HTMLInputElement
      nameInput.value = '  my export  '
      nameInput.dispatchEvent(new Event('input'))
      await flushPromises()

      findButton('导出')!.click()
      findButton('导出')!.click()
      await flushPromises()
      expect(fetchMock.mock.calls.filter(([url]) => url === '/api/current/export/texts')).toHaveLength(1)

      const exportCall = fetchMock.mock.calls.find(([u]) => u === '/api/current/export/texts')
      expect(exportCall).toBeTruthy()
      const payload = JSON.parse(String(exportCall![1]?.body))
      expect(payload).toEqual({
        types: ['dialogue', 'ui'],
        format: 'xlsx',
        columns: {
          dialogue: ['original', 'translated'],
          ui: ['original', 'translated'],
        },
        filename: 'my export',
        filter: {
          content_type: 'dialogue',
          filter_mode: 'untranslated',
          search: 'hello',
          character: 'Alice',
        },
      })

      // 结果态：下载链接编码空格 + 定位目录 + 完成关闭
      expect(document.body.textContent).toContain('已导出：my export.xlsx')
      expect(document.body.textContent).toContain('对话翻译 12 条')
      expect(document.body.textContent).toContain('UI 字符串 3 条')
      const anchor = document.body.querySelector('a[download]') as HTMLAnchorElement
      expect(anchor.getAttribute('href')).toBe('/api/projects/demo%20game/packages/my%20export.xlsx')

      findButton('打开所在目录')!.click()
      await flushPromises()
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/projects/demo%20game/packages/reveal?file=my%20export.xlsx',
        expect.objectContaining({ method: 'POST' }),
      )

      findButton('完成')!.click()
      await flushPromises()
      expect(updateShow).toHaveBeenCalledWith(false)
    } finally {
      w.unmount()
    }
  })

  it('校验空内容类型与空导出列，翻译 Word 格式跳过列校验', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      jsonResponse({ file: 'tword.docx', counts: { dialogue: 5 } }))

    const pinia = createPinia()
    setActivePinia(pinia)
    useSessionStore().currentProject = 'p1'
    const w = mount(defineComponent({
      data: () => ({ show: false }),
      render() {
        return h(NConfigProvider, null, () =>
          h(NMessageProvider, null, () =>
            h(ExportTextsDialog, {
              show: this.show,
              presetTypes: ['dialogue'],
              filterScope: {
                content_type: 'dialogue',
                filter_mode: 'all',
                search: '',
                character: '',
              },
              'onUpdate:show': (v: boolean) => { this.show = v },
            })))
      },
    }), { attachTo: document.body, global: { plugins: [pinia] } })

    try {
      await w.setData({ show: true })
      await flushPromises()

      // 无筛选条件时「仅当前筛选结果」应禁用
      const filterRadio = Array.from(document.body.querySelectorAll('.n-radio'))
        .find(el => el.textContent?.trim() === '仅当前筛选结果')!
      expect(filterRadio.className).toContain('disabled')

      // 取消全部导出列 -> 警告且不发请求
      clickCheckbox('原文')
      await flushPromises()
      clickCheckbox('译文')
      await flushPromises()
      findButton('导出')!.click()
      await flushPromises()
      expect(fetchMock).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('「对话翻译」请至少选择一列')

      // 取消对话翻译类型 -> 警告且不发请求
      clickCheckbox('对话翻译')
      await flushPromises()
      findButton('导出')!.click()
      await flushPromises()
      expect(fetchMock).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('请至少选择一项导出内容')

      // 重新选中对话翻译并切换到翻译 Word：无需选列即可导出
      clickCheckbox('对话翻译')
      clickRadio('翻译 Word (.docx)')
      await flushPromises()
      expect(document.body.textContent).toContain('仅导出原文、每条一行')
      findButton('导出')!.click()
      await flushPromises()

      expect(fetchMock).toHaveBeenCalledOnce()
      const payload = JSON.parse(String(fetchMock.mock.calls[0][1]?.body))
      expect(payload.format).toBe('tword')
      expect(payload.filter).toBeNull()
      expect(document.body.textContent).toContain('已导出：tword.docx')
    } finally {
      w.unmount()
    }
  })

  it('导出与定位目录失败时保留对话框并提示错误', async () => {
    let failReveal = false
    let failExport = true
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (url === '/api/current/export/texts') {
        if (failExport) {
          return jsonResponse({ error: { code: 'EXPORT_FAIL', message: '磁盘已满', detail: '' } }, 500)
        }
        return jsonResponse({ file: 'ok.json', counts: { ui: 2 } })
      }
      if (String(url).includes('/packages/reveal') && failReveal) {
        return jsonResponse({ error: { code: 'REVEAL_FAIL', message: '无法打开目录', detail: '' } }, 500)
      }
      return jsonResponse({})
    })

    const pinia = createPinia()
    setActivePinia(pinia)
    useSessionStore().currentProject = 'p1'
    const updateShow = vi.fn()
    const w = mount(defineComponent({
      data: () => ({ show: false }),
      render() {
        return h(NConfigProvider, null, () =>
          h(NMessageProvider, null, () =>
            h(ExportTextsDialog, {
              show: this.show,
              presetTypes: ['ui'],
              'onUpdate:show': (v: boolean) => { updateShow(v); this.show = v },
            })))
      },
    }), { attachTo: document.body, global: { plugins: [pinia] } })

    try {
      await w.setData({ show: true })
      await flushPromises()
      clickRadio('JSON (.json)')
      await flushPromises()
      findButton('导出')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('磁盘已满')
      expect(document.body.textContent).not.toContain('已导出：')
      expect(updateShow).not.toHaveBeenCalled()

      // 重试导出成功，然后打开目录失败
      failExport = false
      failReveal = true
      findButton('导出')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('已导出：ok.json')
      findButton('打开所在目录')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('无法打开目录')
    } finally {
      w.unmount()
    }
  })

  it('导出进行中点击取消不关闭弹窗', async () => {
    let finish!: () => void
    vi.spyOn(globalThis, 'fetch').mockReturnValueOnce(new Promise<Response>(resolve => {
      finish = () => resolve(jsonResponse({ file: 'slow.xlsx', counts: { ui: 1 } }))
    }))

    const pinia = createPinia()
    setActivePinia(pinia)
    useSessionStore().currentProject = 'p1'
    const updateShow = vi.fn()
    const w = mount(defineComponent({
      data: () => ({ show: false }),
      render() {
        return h(NConfigProvider, null, () =>
          h(NMessageProvider, null, () =>
            h(ExportTextsDialog, {
              show: this.show,
              presetTypes: ['ui'],
              'onUpdate:show': (v: boolean) => { updateShow(v); this.show = v },
            })))
      },
    }), { attachTo: document.body, global: { plugins: [pinia] } })

    try {
      await w.setData({ show: true })
      await flushPromises()
      findButton('导出')!.click()
      await flushPromises()
      const cancelBtn = findButton('取消')!
      expect(cancelBtn.disabled).toBe(true)
      cancelBtn.click()
      expect(updateShow).not.toHaveBeenCalled()
      finish()
      await flushPromises()
      expect(document.body.textContent).toContain('已导出：slow.xlsx')
    } finally {
      w.unmount()
    }
  })
})
