import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NConfigProvider, NSelect, zhCN } from 'naive-ui'
import { defineComponent, h, KeepAlive, nextTick, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import FontsPage from '../src/pages/FontsPage.vue'
import FontConfigPage from '../src/pages/FontConfigPage.vue'
import * as drafts from '../src/lib/workspaceDraft'
import { api, ApiError, toastError, toastOk } from '../src/api/client'

if (typeof Element !== 'undefined' && !Element.prototype.scrollTo) {
  Element.prototype.scrollTo = vi.fn()
}

const mockMessage = vi.hoisted(() => ({
  warning: vi.fn(),
  info: vi.fn(),
  error: vi.fn(),
  success: vi.fn(),
}))
const mockPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: mockPush }),
}))
vi.mock('../src/components/PageHeader.vue', () => ({
  default: { props: ['title'], template: '<header>{{ title }}<slot name="actions" /></header>' },
}))
vi.mock('../src/components/FontPreview.vue', () => ({
  default: {
    props: ['src', 'available', 'fallbackSrc'],
    template: '<div class="font-preview-stub" :data-src="src" :data-fallback="fallbackSrc" :data-available="String(available)" />',
  },
}))
vi.mock('../src/api/client', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../src/api/client')>()
  return {
    ...actual,
    api: {
      get: vi.fn(),
      postForm: vi.fn(),
      put: vi.fn(),
      del: vi.fn(),
    },
    toastError: vi.fn(),
    toastOk: vi.fn(),
  }
})
vi.mock('naive-ui', async (importOriginal) => ({
  ...(await importOriginal<typeof import('naive-ui')>()),
  useMessage: () => mockMessage,
}))

function wrapKeepAlive(Comp: unknown) {
  const show = ref(true)
  const Host = defineComponent({
    setup: () => () => h(NConfigProvider, { locale: zhCN }, () =>
      h(KeepAlive, null, show.value ? [h(Comp as never)] : [])),
  })
  return { Host, show }
}

function makeDragEvent(type: string, options: { types?: string[]; files?: File[] } = {}) {
  const ev = new Event(type, { bubbles: true, cancelable: true }) as DragEvent
  const files = options.files ?? []
  const types = options.types ?? (files.length ? ['Files'] : ['Files'])
  Object.defineProperty(ev, 'dataTransfer', {
    value: {
      types,
      files,
      dropEffect: 'none',
    },
  })
  return ev
}

describe('FontsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.resetAllMocks()
    vi.useRealTimers()
  })

  it('空列表与加载失败恢复，刷新并发去重', async () => {
    let finishFirst!: (v: unknown) => void
    vi.mocked(api.get)
      .mockReturnValueOnce(new Promise((res) => { finishFirst = res }))

    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(FontsPage)))
    try {
      // 请求进行中再次点击刷新不会发起重复 GET
      await wrapper.get('button[title="刷新"]').trigger('click')
      expect(api.get).toHaveBeenCalledTimes(1)

      finishFirst({ fonts: [], dir: '/data/fonts' })
      await flushPromises()
      expect(wrapper.text()).toContain('软件内还没有字体')
      expect(wrapper.text()).toContain('/data/fonts')

      vi.mocked(api.get).mockRejectedValueOnce(new Error('network'))
      await wrapper.get('button[title="刷新"]').trigger('click')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('加载失败')
      expect(wrapper.text()).not.toContain('软件内还没有字体')
      expect(wrapper.get('button[aria-label="重试"]').isVisible()).toBe(true)
    } finally {
      wrapper.unmount()
    }
  })

  it('通过文件选择上传多个字体，部分失败时仍继续上传其余并刷新列表', async () => {
    vi.mocked(api.get)
      .mockResolvedValueOnce({ fonts: [], dir: '/data/fonts' })
      .mockResolvedValueOnce({
        fonts: [{ name: 'ok.ttf', size: 2048, format: 'ttf', source: 'data' }],
        dir: '/data/fonts',
      })
    vi.mocked(api.postForm)
      .mockRejectedValueOnce(new Error('bad font'))
      .mockResolvedValueOnce({ ok: true })

    const wrapper = mount(() => h(NConfigProvider, null, () => h(FontsPage)))
    try {
      await flushPromises()
      const input = wrapper.get('input[type="file"]')
      const clickSpy = vi.spyOn(input.element as HTMLInputElement, 'click')
      const actions = wrapper.get('.page-shell__head .page-toolbar__actions')
      await actions.findAll('button').find(b => b.text().includes('添加字体'))!.trigger('click')
      expect(clickSpy).toHaveBeenCalledTimes(1)

      const bad = new File(['bad'], 'bad.ttf', { type: 'font/ttf' })
      const ok = new File(['ok'], 'ok.ttf', { type: 'font/ttf' })
      Object.defineProperty(input.element, 'files', {
        configurable: true,
        value: [bad, ok],
      })
      await input.trigger('change')
      await flushPromises()

      expect(api.postForm).toHaveBeenCalledTimes(2)
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已添加 1 个字体')
      expect(wrapper.text()).toContain('ok.ttf')
      expect(wrapper.text()).toContain('数据目录')
    } finally {
      wrapper.unmount()
    }
  })

  it('拖拽导入忽略非文件拖拽、过滤非字体文件并支持合法字体拖入', async () => {
    vi.mocked(api.get).mockResolvedValue({ fonts: [], dir: '' })
    vi.mocked(api.postForm).mockResolvedValue({ ok: true })

    const wrapper = mount(() => h(NConfigProvider, null, () => h(FontsPage)))
    try {
      await flushPromises()
      const shell = wrapper.get('.page-shell').element

      // 非文件拖拽不显示遮罩
      shell.dispatchEvent(makeDragEvent('dragenter', { types: ['text/plain'] }))
      await nextTick()
      expect(wrapper.find('.fonts-page__drop').exists()).toBe(false)

      // 文件拖拽进入显示遮罩，dragover 设置 dropEffect=copy，leave 归零隐藏
      shell.dispatchEvent(makeDragEvent('dragenter'))
      await nextTick()
      expect(wrapper.find('.fonts-page__drop').exists()).toBe(true)

      const overEv = makeDragEvent('dragover')
      shell.dispatchEvent(overEv)
      expect(overEv.defaultPrevented).toBe(true)
      expect(overEv.dataTransfer?.dropEffect).toBe('copy')

      shell.dispatchEvent(makeDragEvent('dragleave'))
      await nextTick()
      expect(wrapper.find('.fonts-page__drop').exists()).toBe(false)

      // 拖入仅含非字体文件 -> 提示警告，不上传
      const txt = new File(['hi'], 'readme.txt')
      shell.dispatchEvent(makeDragEvent('drop', { files: [txt] }))
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith('只支持 .ttf、.otf、.ttc 字体文件')
      expect(api.postForm).not.toHaveBeenCalled()

      // 混合拖入 -> 忽略非字体，仅上传字体文件
      const otf = new File(['otf'], 'custom.otf')
      shell.dispatchEvent(makeDragEvent('drop', { files: [txt, otf] }))
      await flushPromises()
      expect(mockMessage.warning).toHaveBeenCalledWith('已忽略 1 个非字体文件')
      expect(api.postForm).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })

  it('删除字体处理 FONT_IN_USE 强制删除弹窗，程序目录字体禁止删除，切回页面自动刷新', async () => {
    const fonts = [
      { name: 'user #1.ttf', size: 1024, format: 'ttf', source: 'data' },
      { name: 'builtin.ttc', size: 4096, format: 'ttc', source: 'app' },
    ]
    vi.mocked(api.get)
      .mockResolvedValueOnce({ fonts, dir: '/data/fonts' })
      .mockResolvedValueOnce({ fonts: [fonts[1]], dir: '/data/fonts' })
      .mockResolvedValueOnce({ fonts: [fonts[1]], dir: '/data/fonts' })
    vi.mocked(api.del)
      .mockRejectedValueOnce(new ApiError(409, 'FONT_IN_USE', '正在被项目 Demo 使用', ''))
      .mockResolvedValueOnce({ ok: true })

    const { Host, show } = wrapKeepAlive(FontsPage)
    const wrapper = mount(Host)
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('程序目录的字体不能删除')
      expect(wrapper.text()).toContain('程序目录')
      // ttc 标记 browser 不可直接预览
      const previews = wrapper.findAll('.font-preview-stub')
      expect(previews[1].attributes('data-available')).toBe('false')

      // 触发删除 -> Popconfirm 确认
      const delBtn = wrapper.findAll('button').find(b => b.text() === '删除')!
      await delBtn.trigger('click')
      await flushPromises()
      const confirmBtn = Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认')!
      confirmBtn.click()
      await flushPromises()

      expect(api.del).toHaveBeenCalledWith('/api/fonts/user%20%231.ttf')
      await nextTick()
      await flushPromises()
      expect(document.body.textContent).toContain('该字体正在被项目使用')
      expect(document.body.textContent).toContain('正在被项目 Demo 使用')

      // 点击「仍要删除」发送 force=true
      const forceBtn = Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '仍要删除')!
      forceBtn.click()
      await flushPromises()
      expect(api.del).toHaveBeenCalledWith('/api/fonts/user%20%231.ttf?force=true')
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '已删除字体 user #1.ttf')

      // keep-alive 失活再激活 -> 自动重新刷新
      show.value = false
      await nextTick()
      show.value = true
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(3)
    } finally {
      wrapper.unmount()
    }
  })

  it('删除字体遭遇非 FONT_IN_USE 错误直接提示错误', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      fonts: [{ name: 'a.ttf', size: 100, format: 'ttf', source: 'data' }],
      dir: '/data/fonts',
    })
    vi.mocked(api.del).mockRejectedValueOnce(new Error('disk error'))

    const wrapper = mount(() => h(NConfigProvider, { locale: zhCN }, () => h(FontsPage)))
    try {
      await flushPromises()
      await wrapper.findAll('button').find(b => b.text() === '删除')!.trigger('click')
      await flushPromises()
      Array.from(document.body.querySelectorAll('button'))
        .find(b => b.textContent?.trim() === '确认')!.click()
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })
})

describe('FontConfigPage', () => {
  it('恢复过期字体配置后可比对并明确放弃，失败刷新保留输入',async () => {
    const stored = {font:'旧字体',revision:'before',choices:{}}
    const read = vi.spyOn(drafts,'readDraft').mockReturnValue(stored)
    const save = vi.spyOn(drafts,'writeDraft')
    vi.mocked(api.get).mockResolvedValueOnce({default:'新字体',revision:'now',software:[],detected:[],replacements:{}})
      .mockRejectedValueOnce(Error('offline'))
    const wrapper = mount(() => h(NConfigProvider,null,() => h(FontConfigPage)))
    try {
      await flushPromises()
      expect(wrapper.get('[role="alert"]').text()).toContain('新字体')
      await wrapper.get('[aria-label="刷新"]').trigger('click')
      await flushPromises()
      expect(wrapper.getComponent(NSelect).props('value')).toBe('旧字体')
      expect(save).not.toHaveBeenCalled()
      await wrapper.findAll('button').find(b => b.text() === '放弃草稿并重新加载')!.trigger('click')
      expect(wrapper.getComponent(NSelect).props('value')).toBe('新字体')
      expect(save).toHaveBeenCalledExactlyOnceWith('font-config',null,false)
      expect(api.put).not.toHaveBeenCalled()
    } finally {wrapper.unmount(); read.mockRestore(); save.mockRestore()}
  })
  it.each(['conflict','refresh'])('保留字体草稿，冻结冲突并比对后重新应用 %s', async cause => {
    const initial = {
      revision:'v1', default:'A', replacements:{},
      detected:[{ id:'body', name:'Body', path:'body', source:'file', preview:false }],
      software:['A','B','C'].map(name => ({name})),
    }
    const current = {...initial, revision:'v2', default:'C', replacements:{body:'C'}}
    vi.mocked(api.get).mockResolvedValueOnce(initial).mockResolvedValue(current)
    if (cause === 'conflict') vi.mocked(api.put).mockRejectedValueOnce({code:'FONT_CONFLICT'})
    vi.mocked(api.put).mockResolvedValue({...current, default:'B', replacements:{body:null}})
    const wrapper = mount(() => h(NConfigProvider, null, () => h(FontConfigPage)))
    try {
      await flushPromises()
      const select = () => wrapper.findAllComponents(NSelect)
      const button = (text:string) => wrapper.findAll('button').find(b => b.text() === text)!
      select()[0].vm.$emit('update:value','B')
      select()[1].vm.$emit('update:value','__keep__')
      await nextTick()
      if (cause === 'conflict') await button('保存配置').trigger('click')
      else await wrapper.get('[aria-label="刷新"]').trigger('click')
      await flushPromises()
      expect(select()[0].props('value')).toBe('B')
      expect(select().every(s => s.props('disabled'))).toBe(true)
      expect(wrapper.get('[role="alert"]').text()).toContain('C')
      expect(wrapper.get('[role="alert"]').text()).toContain('不替换')
      await button('应用修改').trigger('click')
      expect(select()[0].props('disabled')).toBe(false)
      expect(api.put).toHaveBeenCalledTimes(cause === 'conflict' ? 1 : 0)
      await button('保存配置').trigger('click')
      await flushPromises()
      expect(api.put).toHaveBeenLastCalledWith('/api/current/fonts', {
        default:'B', replacements:{body:null}, expected_revision:'v2',
      })
    } finally { wrapper.unmount() }
  })
  afterEach(() => {
    vi.resetAllMocks()
  })

  it('软件内无字体时展示警告并可跳转到字体管理页', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({
      detected: [],
      software: [],
      default: '',
      replacements: {},
    })
    const wrapper = mount(() => h(NConfigProvider, null, () => h(FontConfigPage)))
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('软件内还没有字体')
      expect(wrapper.text()).toContain('没有检测到字体')
      await wrapper.findAll('button').find(b => b.text() === '去添加')!.trigger('click')
      expect(mockPush).toHaveBeenCalledWith('/fonts')
    } finally {
      wrapper.unmount()
    }
  })

  it('加载检测字体后渲染来源标签、预览地址与保留原字体状态，保存配置并处理未保存态的激活保护', async () => {
    const cfg = {
      detected: [
        { id: 'f1', name: 'DejaVuSans.ttf', path: 'DejaVuSans.ttf', source: 'engine' as const, archive: null, preview: true },
        { id: 'f2', name: 'Title.otf', path: 'gui/Title.otf', source: 'rpa' as const, archive: 'archive.rpa', preview: false, has_file: false },
        { id: 'ttc', name: 'Set.ttc', path: 'Set.ttc', source: 'file' as const, archive: null, preview: false, has_file: true },
        { id: 'f3', name: 'Body.ttf', path: 'fonts/Body.ttf', source: 'file' as const, archive: null, preview: true },
      ],
      software: [
        { name: 'Harmony.ttf', size: 1024, format: 'ttf', source: 'data' as const },
        { name: 'Noto.otf', size: 2048, format: 'otf', source: 'data' as const },
      ],
      default: 'Harmony.ttf',
      replacements: {
        f2: null,
        f3: 'Noto.otf',
      },
    }
    vi.mocked(api.get).mockResolvedValue(cfg)
    vi.mocked(api.put)
      .mockRejectedValueOnce(new Error('save fail'))
      .mockResolvedValueOnce({
        ...cfg,
        replacements: { f1: 'Noto.otf', f2: null, f3: 'Noto.otf' },
      })

    const { Host, show } = wrapKeepAlive(FontConfigPage)
    const wrapper = mount(Host)
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('引擎内置')
      expect(wrapper.text()).toContain('游戏包')
      expect(wrapper.text()).toContain('archive.rpa')
      expect(wrapper.text()).toContain('游戏文件')
      expect(wrapper.text()).toContain('gui/Title.otf')
      const urls = wrapper.findAll('.font-preview-stub').map(node => node.attributes('data-fallback'))
      expect(urls).not.toContain('/api/current/fonts/preview?id=f2')
      expect(urls).toContain('/api/current/fonts/preview?id=ttc')
      expect(urls).toContain('/api/current/fonts/preview?id=f1')
      expect(wrapper.text()).toContain('保持游戏原字体')

      const saveBtn = () => wrapper.findAll('button').find(b => b.text() === '保存配置')!
      expect(saveBtn().attributes('disabled')).toBeDefined()

      // 通过页面下拉选择把 f1 改成 Noto.otf
      const selects = wrapper.findAllComponents(NSelect)
      // selects[0] 是默认字体，selects[1] 是 f1
      selects[1].vm.$emit('update:value', 'Noto.otf')
      await nextTick()
      expect(wrapper.text()).toContain('有未保存的修改')
      expect(saveBtn().attributes('disabled')).toBeUndefined()

      // 有未保存修改时，keep-alive 失活再激活不会覆盖本地草稿
      show.value = false
      await nextTick()
      show.value = true
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(1)

      // 保存失败提示错误且保留未保存状态
      await saveBtn().trigger('click')
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('有未保存的修改')

      // 再次保存成功
      await saveBtn().trigger('click')
      await flushPromises()
      expect(api.put).toHaveBeenLastCalledWith('/api/current/fonts', {
        default: 'Harmony.ttf',
        replacements: { f1: 'Noto.otf', f2: null, f3: 'Noto.otf' },
      })
      expect(toastOk).toHaveBeenCalledWith(mockMessage, '字体配置已保存，重新导出后生效')
      expect(wrapper.text()).not.toContain('有未保存的修改')

      // 无未保存修改时，失活再激活会重新读取
      show.value = false
      await nextTick()
      show.value = true
      await flushPromises()
      expect(api.get).toHaveBeenCalledTimes(2)
    } finally {
      wrapper.unmount()
    }
  })

  it('加载失败提示错误', async () => {
    vi.mocked(api.get).mockRejectedValueOnce(new Error('load fail'))
    const wrapper = mount(() => h(NConfigProvider, null, () => h(FontConfigPage)))
    try {
      await flushPromises()
      expect(toastError).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('加载失败')
      expect(wrapper.text()).not.toContain('软件内还没有字体')
      expect(wrapper.get('button[aria-label="重试"]').isVisible()).toBe(true)
    } finally {
      wrapper.unmount()
    }
  })
})
