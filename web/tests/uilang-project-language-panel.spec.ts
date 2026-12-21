import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { NMessageProvider, NSelect } from 'naive-ui'
import { defineComponent, h, nextTick } from 'vue'

const { mockGet, mockPost, toastOk, toastError } = vi.hoisted(() => ({
  mockGet: vi.fn(),
  mockPost: vi.fn(),
  toastOk: vi.fn(),
  toastError: vi.fn(),
}))

vi.mock('../src/api/client', () => ({
  api: { get: mockGet, post: mockPost },
  toastOk,
  toastError,
}))

import ProjectLanguagePanel from '../src/components/ProjectLanguagePanel.vue'
import { useSessionStore } from '../src/stores/session'

function languageFixture(overrides: Record<string, unknown> = {}) {
  return {
    mode: 'auto',
    project_language: 'en',
    tl_target_language: 'chinese',
    detected: {
      summary: '',
      project: {
        language: 'und',
        confidence: 'medium',
        script: '',
        evidence: [],
        candidates: [],
      },
    },
    supported_languages: [
      { code: 'en', name_zh: '英语' },
      { code: 'ja', name_zh: '日语' },
      { code: 'es', name_zh: '西班牙语' },
    ],
    ...overrides,
  }
}

function layerFixture(overrides: Record<string, unknown> = {}) {
  return {
    db_summary: { target_language: 'chinese', has_multiple_layers: false, layers: [] },
    disk_audit: null,
    archive_batches: [],
    ...overrides,
  }
}

function scopesFixture(overrides: Record<string, unknown> = {}) {
  return {
    project: { effective: 'en', detected: 'en', source: 'project_inherited', mode: 'auto', override: '' },
    files: [
      { key: 'game/ch1.rpy', total: 4, dialogue: 4, ui: 0, effective: 'en', detected: 'en', source: 'auto_file_profile', mode: 'auto', override: '' },
    ],
    scenes: [
      { key: 'scene_one', total: 2, dialogue: 2, ui: 0, effective: 'ja', detected: 'ja', source: 'scene_override', mode: 'locked', override: 'ja' },
    ],
    rows: [],
    ...overrides,
  }
}

function mountPanel(props: Record<string, unknown> = {}) {
  const Wrapper = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(ProjectLanguagePanel, props),
      })
    },
  })
  return mount(Wrapper, { attachTo: document.body })
}

async function settle() {
  await flushPromises()
  await nextTick()
  await flushPromises()
}

function button(label: string): HTMLButtonElement {
  const found = Array.from(document.body.querySelectorAll('button')).find(
    b => b.textContent?.trim() === label,
  )
  if (!found) {
    throw new Error(`找不到按钮 ${label}，现有：${Array.from(document.body.querySelectorAll('button')).map(b => b.textContent?.trim()).join(', ')}`)
  }
  return found as HTMLButtonElement
}

describe('ProjectLanguagePanel 边界与异常场景', () => {
  const wrappers: ReturnType<typeof mount>[] = []

  beforeEach(() => {
    setActivePinia(createPinia())
    useSessionStore().currentProject = 'demo'
    mockGet.mockReset()
    mockPost.mockReset()
    toastOk.mockReset()
    toastError.mockReset()
  })

  afterEach(() => {
    vi.useRealTimers()
    wrappers.splice(0).forEach(w => w.unmount())
    document.body.innerHTML = ''
  })

  it('无当前项目时不发请求；双接口失败展示警告并弹出错误提示', async () => {
    useSessionStore().currentProject = ''
    const w1 = mountPanel()
    wrappers.push(w1)
    await settle()
    expect(mockGet).not.toHaveBeenCalled()

    const err = new Error('server down')
    mockGet.mockRejectedValue(err)
    useSessionStore().currentProject = 'broken'
    await settle()
    expect(document.body.textContent).toContain('项目语言信息暂时不可用')
    expect(toastError).toHaveBeenCalledWith(expect.anything(), err)
  })

  it('渲染各种证据格式（数字/布尔/对象/循环引用）及未知置信度与缺省写入层', async () => {
    const circular: Record<string, unknown> = { k: 1 }
    circular.self = circular
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') {
        return languageFixture({
          tl_target_language: '',
          detected: {
            project: {
              language: 'und',
              confidence: 'experimental',
              evidence: ['', null, '纯文本', 42, true, { note: 'custom' }, circular],
              candidates: [{ language: 'ja', confidence: 0.8 }, { lang: 'es' }],
            },
          },
        })
      }
      if (url === '/api/current/names/layers') return layerFixture()
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    const evidence = document.body.querySelector('[data-testid="language-evidence"]')?.textContent || ''
    expect(evidence).toContain('纯文本')
    expect(evidence).toContain('42')
    expect(evidence).toContain('true')
    expect(evidence).toContain('{"note":"custom"}')
    expect(evidence).toContain('[object Object]')
    expect(evidence).toContain('日语（ja） · 0.8')
    expect(evidence).toContain('西班牙语（es）')
    expect(document.body.querySelector('[data-testid="language-detected"]')?.textContent).toContain('experimental')
    expect(document.body.querySelector('[data-testid="language-write-layer"]')?.textContent).toContain('尚未读取到写入层')
  })

  it('重新识别覆盖 no_corpus、无变化、失败路径', async () => {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture({ mode: 'locked', project_language: 'ja' })
      if (url === '/api/current/names/layers') return layerFixture()
      if (url.startsWith('/api/current/names/language/scopes')) return scopesFixture()
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    mockPost.mockResolvedValueOnce({ status: 'no_corpus' })
    button('重新识别语言').click()
    await settle()
    expect(toastOk).not.toHaveBeenCalled()

    mockPost.mockResolvedValueOnce({ changed: false, status: 'ready' })
    button('重新识别语言').click()
    await settle()
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '识别完成，结果无变化，已保留手动锁定')

    mockPost.mockRejectedValueOnce(new Error('detect error'))
    button('重新识别语言').click()
    await settle()
    expect(toastError).toHaveBeenCalled()
  })

  it('模式切换覆盖 und/locked/auto 回退逻辑、取消预览以及应用 409/普通错误', async () => {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture({ mode: 'und', project_language: 'und' })
      if (url === '/api/current/names/layers') return layerFixture()
      if (url.startsWith('/api/current/names/language/scopes')) return scopesFixture()
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    // 点击当前已激活模式应无操作
    button('未知（保守）').click()
    await settle()
    expect(mockPost).not.toHaveBeenCalled()

    // und 切 locked 且无 detected/project_language 时默认回退 en
    mockPost.mockResolvedValueOnce({ affected_rows: 0, digest: '' })
    button('手动指定').click()
    await settle()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/preview', {
      scope_type: 'project', scope_key: '', mode: 'locked', language: 'en',
    })
    expect(button('确认应用').disabled).toBe(true)
    button('取消').click()
    await settle()
    expect(document.body.querySelector('[data-testid="language-preview"]')).toBeNull()

    // 预览失败
    mockPost.mockRejectedValueOnce(new Error('preview failed'))
    button('自动识别').click()
    await settle()
    expect(toastError).toHaveBeenCalledTimes(1)

    // 应用 409 冲突
    mockPost.mockResolvedValueOnce({ affected_rows: 2, digest: 'd-409' })
    button('自动识别').click()
    await settle()
    mockPost.mockRejectedValueOnce(Object.assign(new Error('stale'), { status: 409 }))
    button('确认应用').click()
    await settle()
    expect(toastError).toHaveBeenCalledTimes(2)
    expect(w.findComponent(ProjectLanguagePanel).emitted('changed')).toHaveLength(1)
  })

  it('锁定模式下切换项目语言下拉直接触发预览', async () => {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture({ mode: 'locked', project_language: 'ja' })
      if (url === '/api/current/names/layers') return layerFixture()
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    mockPost.mockResolvedValueOnce({ affected_rows: 3, digest: 'd-lang' })
    const select = w.findComponent(NSelect)
    select.vm.$emit('update:value', 'es')
    await settle()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/preview', {
      scope_type: 'project', scope_key: '', mode: 'locked', language: 'es',
    })
  })

  it('高级范围支持场景覆盖清除、单行防抖搜索/回车/无结果/选中以及范围加载失败重试', async () => {
    vi.useFakeTimers()
    let failScopes = true
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture()
      if (url === '/api/current/names/layers') return layerFixture()
      if (url.startsWith('/api/current/names/language/scopes')) {
        if (failScopes) throw new Error('scopes down')
        if (url.includes('q=missing')) return scopesFixture({ rows: [] })
        if (url.includes('q=hello')) {
          return scopesFixture({
            rows: [{
              row_key: 'dialogue-5', kind: 'dialogue', id: 5, file: 'game/a.rpy', line: 12,
              label: 'start', speaker: 'Alice', original: 'Hello there', effective: 'en', detected: '',
              source: 'custom_source', override: '',
            }],
          })
        }
        return scopesFixture()
      }
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    button('高级：按范围纠正与翻译层管理').click()
    await settle()
    expect(document.body.textContent).toContain('范围清单暂时不可用')

    // 重试成功
    failScopes = false
    button('重试').click()
    await settle()
    expect(document.body.textContent).toContain('选择文件')

    // 切到按场景，验证已存在覆盖可以预览清除
    button('按场景').click()
    await settle()
    expect(document.body.querySelector('[data-testid="selected-scope-state"]')?.textContent).toContain('日语（ja）')
    mockPost.mockResolvedValueOnce({ affected_rows: 1, digest: 'd-clear' })
    button('预览清除覆盖').click()
    await settle()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/preview', {
      scope_type: 'scene', scope_key: 'scene_one', mode: 'auto', language: 'und', clear: true,
    })
    button('取消').click()
    await settle()

    // 切到按单行，验证空输入提示、防抖搜索无结果、清空后搜索并选中行
    button('按单行').click()
    await settle()
    expect(document.body.textContent).toContain('输入原文、文件或行号搜索要纠正的单行')

    const input = w.get('[data-testid="language-row-search"] input')
    await input.setValue('missing')
    vi.advanceTimersByTime(300)
    await settle()
    expect(document.body.textContent).toContain('没有匹配的文本行')

    await input.setValue('')
    await settle()
    expect(document.body.textContent).toContain('输入原文、文件或行号搜索要纠正的单行')

    await input.setValue('hello')
    button('搜索').click()
    await settle()
    expect(document.body.textContent).toContain('Hello there')
    expect(document.body.querySelector('[data-testid="selected-scope-state"]')?.textContent).toContain('custom_source')
  })

  it('focusRow 未在后端返回时使用 props 兜底展示原文信息，切换目标行会重新请求', async () => {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture()
      if (url === '/api/current/names/layers') return layerFixture()
      if (url.startsWith('/api/current/names/language/scopes')) return scopesFixture({ rows: [] })
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel({
      focusRow: { contentType: 'dialogue', id: 99, original: 'Fallback line', file: 'game/f.rpy', line: 3 },
    })
    wrappers.push(w)
    await settle()
    const focus = document.body.querySelector('[data-testid="focused-language-row"]')?.textContent || ''
    expect(focus).toContain('#99')
    expect(focus).toContain('Fallback line')
    expect(mockGet).toHaveBeenCalledWith('/api/current/names/language/scopes?row_key=dialogue-99')
  })

  it('覆盖高级展开刷新、语言模式 auto/locked 切换无 detected、未知语言码及普通应用错误', async () => {
    const lang = languageFixture({
      mode: 'locked',
      project_language: 'zz',
      detected: {
        summary: '识别摘要',
        project: { language: 'und', confidence: 'low', script: 'Latn', evidence: [], candidates: [] },
      },
    })
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return structuredClone(lang)
      if (url === '/api/current/names/layers') {
        return layerFixture({
          db_summary: {
            target_language: 'chinese',
            has_multiple_layers: false,
            layers: [{ tl_language: 'chinese', is_active_layer: true, total: 3, translated: 1, dialogue_count: 2, ui_count: 1 }],
          },
        })
      }
      if (url.startsWith('/api/current/names/language/scopes')) {
        return scopesFixture({ files: [], scenes: [], rows: [] })
      }
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()

    expect(document.body.querySelector('[data-testid="language-detected"]')?.textContent).toContain('低置信')
    expect(document.body.querySelector('[data-testid="language-mode"]')?.textContent).toContain('zz')

    // 打开高级范围，覆盖空范围清单文案与收起高级设置
    button('高级：按范围纠正与翻译层管理').click()
    await settle()
    expect(document.body.textContent).toContain('当前范围没有可选择项')

    // 点击刷新按钮在高级展开时同步重拉 scopes
    mockGet.mockClear()
    const refreshBtn = w.get('[title="刷新语言设置"]')
    await refreshBtn.trigger('click')
    await settle()
    expect(mockGet).toHaveBeenCalledWith('/api/current/names/language/scopes')

    button('收起高级设置').click()
    await settle()
    expect(document.body.querySelector('[data-testid="language-advanced"]')).toBeNull()

    // locked -> auto（无 detected）沿用 project_language: 'zz'，且普通应用失败也刷新并触发 changed
    mockPost.mockResolvedValueOnce({ affected_rows: 1, digest: 'd-auto' })
    button('自动识别').click()
    await settle()
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/preview', {
      scope_type: 'project', scope_key: '', mode: 'auto', language: 'zz',
    })
    mockPost.mockRejectedValueOnce(new Error('apply failed'))
    button('确认应用').click()
    await settle()
    expect(toastError).toHaveBeenCalled()
    expect(w.findComponent(ProjectLanguagePanel).emitted('changed')).toHaveLength(1)

    // locked -> und 应用成功且影响 0 行
    mockPost.mockResolvedValueOnce({ affected_rows: 0, digest: 'd-und' })
    button('未知（保守）').click()
    await settle()
    mockPost.mockResolvedValueOnce({ ok: true })
    button('确认应用').click()
    await settle()
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '语言设置已应用')
  })

  it('单接口（仅 language）失败时仍渲染降级错误，另一接口（layers）失败不影响主信息', async () => {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return languageFixture({ tl_target_language: 'chinese' })
      if (url === '/api/current/names/layers') throw new Error('layers down')
      throw new Error(`unexpected ${url}`)
    })
    const w = mountPanel()
    wrappers.push(w)
    await settle()
    expect(document.body.querySelector('[data-testid="language-write-layer"]')?.textContent).toContain('活动层统计暂不可用')
    expect(toastError).not.toHaveBeenCalled()
  })
})
