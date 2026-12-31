import { applyPreferences } from '../src/i18n'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { NConfigProvider, NMessageProvider } from 'naive-ui'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import ImportTextsDialog from '../src/components/ImportTextsDialog.vue'
import FileDropSelect from '../src/components/FileDropSelect.vue'
import { useSessionStore } from '../src/stores/session'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function sessionBody() {
  return {
    current_project: 'demo',
    has_translator: true,
    stats: { ui: { total: 10, translated: 6, untranslated: 4 } },
    project_version: '1',
    project_update_needed: false,
  }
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
  target.click()
}

function mountImport(filterScope?: {
  content_type: 'dialogue' | 'ui'
  filter_mode: string
  search: string
  character: string
} | null) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.currentProject = 'demo'
  const onUpdateShow = vi.fn()
  const onImported = vi.fn()
  const wrapper = mount(defineComponent({
    data: () => ({ show: false }),
    render() {
      return h(NConfigProvider, null, () =>
        h(NMessageProvider, null, () =>
          h(ImportTextsDialog, {
            show: this.show,
            presetTypes: ['ui'],
            filterScope,
            'onUpdate:show': (v: boolean) => { onUpdateShow(v); this.show = v },
            onImported,
          })))
    },
  }), { attachTo: document.body, global: { plugins: [pinia] } })
  return { wrapper, onUpdateShow, onImported, session }
}

afterEach(() => {
  vi.restoreAllMocks()
  document.body.innerHTML = ''
})

describe('ImportTextsDialog', () => {
  it('英文导入结果保留类型、写入和未匹配数量', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async url =>
      url === '/api/current/import/texts'
        ? jsonResponse({ counts: { ui: 4 }, total: 4, stats: { ui: { unmatched: 2 } } })
        : jsonResponse(sessionBody()))
    const { wrapper } = mountImport()
    try {
      await applyPreferences({ ui_locale: 'en' })
      await wrapper.setData({ show: true })
      await flushPromises()
      wrapper.findComponent(FileDropSelect).vm.$emit('update:modelValue', new File(['{}'], 'texts.json'))
      await flushPromises()
      findButton('Import')!.click()
      await flushPromises()
      expect(document.body.textContent).toContain('Import complete: UI Strings 4 entries (unmatched 2 entries)')
    } finally {
      wrapper.unmount()
      await applyPreferences({ ui_locale: 'zh-Hans' })
    }
  })

  it('拦截不支持的扩展名，JSON 导入提交 FormData 并提示未匹配条数', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (url === '/api/current/import/texts') {
        return jsonResponse({
          counts: { ui: 4 },
          total: 4,
          stats: { ui: { unmatched: 2 } },
        })
      }
      if (url === '/api/session') return jsonResponse(sessionBody())
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const { wrapper, onUpdateShow, onImported } = mountImport()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      // 不支持的扩展名被清空并提示警告
      const drop = wrapper.findComponent(FileDropSelect)
      drop.vm.$emit('update:modelValue', new File(['bad'], 'notes.txt', { type: 'text/plain' }))
      await flushPromises()
      expect(document.body.textContent).toContain('仅支持 .json 或翻译 .docx 文件')
      expect(findButton('导入')!.disabled).toBe(true)

      // 合法 JSON 文件
      const jsonFile = new File(['{}'], 'texts.json', { type: 'application/json' })
      drop.vm.$emit('update:modelValue', jsonFile)
      await flushPromises()
      expect(document.body.textContent).toContain('JSON：按原文匹配写回译文')
      expect(findButton('导入')!.disabled).toBe(false)

      findButton('导入')!.click()
      findButton('导入')!.click()
      await flushPromises()
      expect(fetchMock.mock.calls.filter(([url]) => url === '/api/current/import/texts')).toHaveLength(1)

      const uploadCall = fetchMock.mock.calls.find(([u]) => u === '/api/current/import/texts')
      expect(uploadCall).toBeTruthy()
      const form = uploadCall![1]?.body as FormData
      expect(form.get('file')).toBe(jsonFile)
      expect(form.get('types')).toBeNull()
      expect(form.get('filter')).toBeNull()

      expect(document.body.textContent).toContain('导入完成：UI 字符串 4 条（未匹配 2 条）')
      expect(onUpdateShow).toHaveBeenCalledWith(false)
      expect(onImported).toHaveBeenCalledOnce()
    } finally {
      wrapper.unmount()
    }
  })

  it('翻译 Word 导入校验类型非空，按筛选范围上传 types 和 filter', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      if (url === '/api/current/import/texts') {
        return jsonResponse({ counts: {}, total: 0, stats: {} })
      }
      if (url === '/api/session') return jsonResponse(sessionBody())
      throw new Error(`unexpected fetch: ${String(url)}`)
    })

    const filterScope = {
      content_type: 'ui' as const,
      filter_mode: 'untranslated',
      search: 'Save',
      character: '',
    }
    const { wrapper, onUpdateShow } = mountImport(filterScope)
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      const drop = wrapper.findComponent(FileDropSelect)
      const docxFile = new File(['docx'], 'ui.docx')
      drop.vm.$emit('update:modelValue', docxFile)
      await flushPromises()
      expect(document.body.textContent).toContain('翻译 Word：按行顺序对应写回译文')

      const typeLabels = Array.from(document.querySelectorAll('.n-checkbox'), el => el.textContent?.trim())
      expect(typeLabels).toEqual(expect.arrayContaining(['术语表', 'UI 字符串']))
      // 取消类型勾选 -> 警告不提交
      clickCheckbox('UI 字符串')
      await flushPromises()
      findButton('导入')!.click()
      await flushPromises()
      expect(fetchMock).not.toHaveBeenCalled()
      expect(document.body.textContent).toContain('请选择与导出时一致的内容类型')

      // 勾回类型并选择当前筛选范围
      clickCheckbox('UI 字符串')
      await flushPromises()
      clickRadio('仅当前筛选结果（需与导出时相同筛选）')
      await flushPromises()
      findButton('导入')!.click()
      await flushPromises()

      const form = fetchMock.mock.calls[0][1]?.body as FormData
      expect(JSON.parse(String(form.get('types')))).toEqual(['ui'])
      expect(JSON.parse(String(form.get('filter')))).toEqual(filterScope)
      expect(document.body.textContent).toContain('导入完成：无变更')
      expect(onUpdateShow).toHaveBeenCalledWith(false)
    } finally {
      wrapper.unmount()
    }
  })

  it('导入失败时提示错误且不关闭弹窗，取消按钮可正常关闭', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      jsonResponse({ error: { code: 'BAD_DOCX', message: '段落数不匹配', detail: '' } }, 400))

    const { wrapper, onUpdateShow, onImported } = mountImport()
    try {
      await wrapper.setData({ show: true })
      await flushPromises()

      wrapper.findComponent(FileDropSelect).vm.$emit(
        'update:modelValue', new File(['{}'], 'bad.json'))
      await flushPromises()
      findButton('导入')!.click()
      await flushPromises()

      expect(document.body.textContent).toContain('段落数不匹配')
      expect(onUpdateShow).not.toHaveBeenCalled()
      expect(onImported).not.toHaveBeenCalled()

      findButton('取消')!.click()
      await flushPromises()
      expect(onUpdateShow).toHaveBeenCalledWith(false)
    } finally {
      wrapper.unmount()
    }
  })
})
