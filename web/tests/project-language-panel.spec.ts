import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { NMessageProvider, NSelect } from 'naive-ui'
import { defineComponent, h, nextTick } from 'vue'

const { mockGet, mockPost, toastOk, toastError } = vi.hoisted(() => ({
  mockGet: vi.fn(), mockPost: vi.fn(), toastOk: vi.fn(), toastError: vi.fn(),
}))

vi.mock('../src/api/client', () => ({
  api: { get: mockGet, post: mockPost, put: vi.fn(), patch: vi.fn(), del: vi.fn() },
  toastOk, toastError,
}))

import ProjectLanguagePanel from '../src/components/ProjectLanguagePanel.vue'
import { useSessionStore } from '../src/stores/session'
import { applyPreferences } from '../src/i18n'

function languageFixture(overrides: Record<string, unknown> = {}) {
  return {
    mode: 'auto', project_language: 'es',
    tl_target_language: 'chinese',
    detected: {
      summary: '正文主要为西班牙语', detector_version: 'offline-script-lex-test',
      project: {
        language: 'es', confidence: 'high', script: 'Latn',
        evidence: ['西语倒标点 ¡/¿ 4 处'],
        candidates: [{ lang: 'es', score: 12.3 }, { lang: 'fr', score: 1.2 }],
      },
    },
    supported_languages: [
      { code: 'es', name_zh: '西班牙语', support_tier: 'full' },
      { code: 'ja', name_zh: '日语', support_tier: 'full' },
      { code: 'fr', name_zh: '法语', support_tier: 'full' },
      { code: 'en', name_zh: '英语', support_tier: 'full' },
    ],
    ...overrides,
  }
}

function layerFixture(overrides: Record<string, unknown> = {}) {
  return {
    db_summary: {
      target_language: 'chinese', has_multiple_layers: true,
      layers: [
        { tl_language: 'chinese', is_active_layer: true, total: 10, translated: 6, dialogue_count: 8, ui_count: 2 },
        { tl_language: 'Chinese', is_active_layer: false, total: 4, translated: 3, dialogue_count: 3, ui_count: 1 },
      ],
    },
    disk_audit: null,
    archive_batches: [
      { id: 8, target_language: 'chinese', status: 'archived', created_at: '2026-12-20T01:00:00Z', summary: { archive_count: 2 } },
      { id: 7, target_language: 'chinese', status: 'restored', restored_at: '2026-12-19T23:00:00Z', summary: { archive_count: 1 } },
    ],
    ...overrides,
  }
}

function scopesFixture() {
  return {
    project: { effective: 'es', detected: 'es', source: 'auto_detected', mode: 'auto', override: '' },
    files: [{
      key: 'game/Dia 1.rpy', total: 2, dialogue: 2, ui: 0, effective: 'es', detected: 'es',
      source: 'auto_detected', mode: 'auto', override: '',
    }],
    scenes: [{
      key: 'intro', total: 2, dialogue: 2, ui: 0, effective: 'es', detected: 'es',
      source: 'auto_detected', mode: 'auto', override: '',
    }],
    rows: [],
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
  const found = Array.from(document.body.querySelectorAll('button')).find(b => b.textContent?.trim() === label)
  if (!found) throw new Error(`button ${label} not in: ${Array.from(document.body.querySelectorAll('button')).map(b => JSON.stringify(b.textContent?.trim())).join(', ')}`)
  return found as HTMLButtonElement
}

async function click(label: string) {
  const target = button(label)
  expect(target.disabled).toBe(false)
  target.click()
  await settle()
}

describe('项目概览语言面板', () => {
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
    wrappers.splice(0).forEach(w => w.unmount())
    document.body.innerHTML = ''
    applyPreferences({ ui_locale: 'zh-Hans' })
  })

  function setup(language = languageFixture(), layers = layerFixture(), scopes = scopesFixture()) {
    mockGet.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language') return structuredClone(language)
      if (url === '/api/current/names/layers') return structuredClone(layers)
      if (url.startsWith('/api/current/names/language/scopes')) return structuredClone(scopes)
      if (url === '/api/current/names/layers?include_disk=true') return structuredClone({ ...layers, disk_audit: { has_multiple_layers: true } })
      throw new Error(`unexpected GET ${url}`)
    })
    const wrapper = mountPanel()
    wrappers.push(wrapper)
    return wrapper
  }

  it('把识别语言与证据、生效模式、写入层、译文语言分开展示', async () => {
    setup()
    await settle()
    const text = (id: string) => document.body.querySelector(`[data-testid="${id}"]`)?.textContent || ''
    expect(text('language-detected')).toContain('西班牙语（es）')
    expect(text('language-detected')).toContain('高置信')
    expect(text('language-detected')).toContain('正文主要为西班牙语')
    expect(text('language-evidence')).toContain('西语倒标点 ¡/¿ 4 处')
    expect(text('language-evidence')).toContain('西班牙语（es） · 12.3')
    expect(text('language-mode')).toContain('自动识别')
    expect(text('language-mode')).toContain('auto')
    expect(text('language-write-layer')).toContain('chinese')
    expect(text('language-write-layer')).toContain('只写活动层')
    expect(text('language-write-layer')).toContain('已译 6')
    expect(text('language-target')).toContain('简体中文')
    expect(text('language-target')).not.toContain('chinese')
    expect(text('language-target')).toContain('译文语言')
    expect(text('language-write-layer')).not.toContain('译文语言')
  })

  it('切换界面语言时翻译旧检测结果、候选和模式，保留原始层标识', async () => {
    const wrapper = setup(languageFixture({
      mode: 'locked',
      target: { locale: 'zh-Hans', name: '简体中文', native: '简体中文', layer: 'chinese', directory: 'chinese' },
      detected: {
        summary: '正文主要为西班牙语，公共界面含英语',
        project: {
          language: 'es', confidence: 'high', script: 'Latn',
          evidence: ['西语倒标点 ¡/¿ 4 处', '字符 ñ 6 处', '主脚本 Latn，功能词与特征字符领先'],
          candidates: [{ lang: 'fr', score: 1.2 }],
        },
        engine_ui: { language: 'en' },
      },
    }))
    await settle()
    expect(wrapper.text()).toContain('西班牙语')
    const reads = mockGet.mock.calls.length
    await applyPreferences({ ui_locale: 'en' })
    await settle()

    const text = (id: string) => wrapper.get(`[data-testid="${id}"]`).text()
    expect(text('language-detected')).toContain('Spanish (es)')
    expect(text('language-detected')).toContain('High confidence')
    expect(text('language-detected')).toContain('Main text is mostly Spanish')
    expect(text('language-detected')).toContain('Common UI contains English')
    expect(text('language-evidence')).toContain('Spanish inverted punctuation ¡/¿')
    expect(text('language-evidence')).toContain('Character ñ')
    expect(text('language-evidence')).toContain('Main script Latn')
    expect(text('language-evidence')).toContain('French (fr) · 1.2')
    expect(text('language-mode')).toContain('Specify manually')
    expect(text('language-mode')).toContain('Always use Spanish (es)')
    expect(text('language-target')).toContain('Simplified Chinese')
    expect(text('language-target')).not.toContain('简体中文')
    expect(text('language-write-layer')).toContain('chinese')
    expect(text('reidentify-language')).toBe('Detect language again')
    expect(mockGet.mock.calls).toHaveLength(reads)
    expect(mockPost).not.toHaveBeenCalled()
  })

  it('重新识别会刷新证据，但保留手动锁定和人工设置', async () => {
    const language = languageFixture({
      mode: 'locked', project_language: 'fr',
      detected: {
        summary: '正文主要为西班牙语',
        project: { language: 'es', confidence: 'high', evidence: ['旧证据'] },
      },
    })
    const wrapper = setup(language)
    await settle()
    mockPost.mockImplementation(async (url: string) => {
      if (url === '/api/current/names/language/detect') {
        language.detected = { summary: '更新后的识别摘要', project: { language: 'es', confidence: 'high', evidence: ['新证据：ñ 6 处'] } }
        return { changed: true, status: 'ready' }
      }
      throw new Error(`unexpected POST ${url}`)
    })
    await click('重新识别语言')
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/detect', { save: true })
    expect(document.body.querySelector('[data-testid="language-evidence"]')?.textContent).toContain('新证据：ñ 6 处')
    expect(document.body.querySelector('[data-testid="language-mode"]')?.textContent).toContain('手动指定')
    expect(document.body.querySelector('[data-testid="language-mode"]')?.textContent).toContain('法语（fr）')
    expect(toastOk).toHaveBeenCalledWith(expect.objectContaining({}), expect.stringContaining('已保留手动锁定'))
    expect(wrapper.findComponent(ProjectLanguagePanel).emitted('changed')).toHaveLength(1)
  })

  it('项目语言变更先预览影响，确认时只把预览摘要交给 apply', async () => {
    setup()
    await settle()
    mockPost.mockImplementation(async (url: string, body: any) => {
      if (url === '/api/current/names/language/preview') return {
        affected_rows: 7, added_auto: 3, removed_auto: 1, historical_bound_impact: 2,
        samples: [{ before_lang: 'und', after_lang: 'es', original: 'Hola Jack' }], digest: 'digest-project',
      }
      if (url === '/api/current/names/language/apply') return { ok: true, impact: { affected_rows: 7 } }
      throw new Error(`unexpected POST ${url} ${JSON.stringify(body)}`)
    })
    await click('手动指定')
    expect(mockPost).toHaveBeenCalledTimes(1)
    expect(mockPost.mock.calls[0]).toEqual([
      '/api/current/names/language/preview',
      { scope_type: 'project', scope_key: '', mode: 'locked', language: 'es' },
    ])
    expect(document.body.textContent).toContain('预计影响行数')
    expect(document.body.textContent).toContain('已有历史译文的绑定不会自动解绑')
    expect(document.body.textContent).toContain('Hola Jack')
    expect(mockPost.mock.calls.some(([url]) => url === '/api/current/names/language/apply')).toBe(false)

    await click('确认应用')
    const apply = mockPost.mock.calls.find(([url]) => url === '/api/current/names/language/apply')
    expect(apply?.[1]).toEqual({
      scope_type: 'project', scope_key: '', mode: 'locked', language: 'es', digest: 'digest-project',
    })
    expect(toastOk).toHaveBeenCalledWith(expect.objectContaining({}), expect.stringContaining('影响 7 行'))
  })

  it('高级按文件纠正会读取范围清单并严格经预览后应用覆盖', async () => {
    const wrapper = setup()
    await settle()
    await click('高级：按范围纠正与翻译层管理')
    expect(mockGet).toHaveBeenCalledWith('/api/current/names/language/scopes')
    expect(document.body.querySelector('[data-testid="selected-scope-state"]')?.textContent).toContain('当前生效西班牙语（es）')
    expect(wrapper.find('[data-testid="preview-scope-override"]').exists()).toBe(true)
    const selects = wrapper.findAllComponents(NSelect)
    expect(selects.length).toBe(2)
    expect(selects[0].props('value')).toBe('game/Dia 1.rpy')
    selects[selects.length - 1].vm.$emit('update:value', 'ja')
    await settle()
    expect(wrapper.find('[data-testid="preview-scope-override"]').exists()).toBe(true)
    mockPost.mockImplementation(async (url: string, body: any) => {
      if (url === '/api/current/names/language/preview') {
        expect(body).toEqual({ scope_type: 'file', scope_key: 'game/Dia 1.rpy', mode: 'locked', language: 'ja' })
        return { affected_rows: 3, added_auto: 1, removed_auto: 0, historical_bound_impact: 0, samples: [], digest: 'digest-file' }
      }
      if (url === '/api/current/names/language/apply') return { ok: true, impact: { affected_rows: 3 } }
      throw new Error(`unexpected POST ${url}`)
    })
    await click('预览手动纠正')
    expect(mockPost).toHaveBeenCalledTimes(1)
    expect(mockPost.mock.calls[0][0]).toBe('/api/current/names/language/preview')
    await click('确认应用')
    expect(mockPost.mock.calls.find(([url]) => url === '/api/current/names/language/apply')?.[1]).toEqual({
      scope_type: 'file', scope_key: 'game/Dia 1.rpy', mode: 'locked', language: 'ja', digest: 'digest-file',
    })
    expect(wrapper.findComponent(ProjectLanguagePanel).emitted('changed')?.length).toBeGreaterThanOrEqual(1)
  })

  it('翻译层迁移、归档、恢复均先预览，冲突时禁用应用，确认后携带摘要', async () => {
    setup()
    await settle()
    await click('高级：按范围纠正与翻译层管理')
    let allowArchive = false
    mockPost.mockImplementation(async (url: string, body: any) => {
      if (url === '/api/current/names/layers/migrate/preview') return {
        source_language: 'Chinese', target_language: 'chinese', migratable_translated: 3,
        skipped_already_translated: 2, unique_in_source_only: 1, digest: 'digest-migrate',
      }
      if (url === '/api/current/names/layers/migrate/apply') return { migrated: 3, target_language: 'chinese' }
      if (url === '/api/current/names/layers/archive/preview') return {
        target_language: 'chinese', active_rows: 10, unlocated_rows: 0, archive_count: 4,
        archive_translated: 3, archive_manual_or_bound: 1, digest: 'digest-archive',
        can_apply: allowArchive, conflicts: allowArchive ? [] : ['failed_batches #2 引用了 1 条待归档行'],
        blocking_refs: [], samples: [{ kind: 'dialogue', id: 9, tl_language: 'Chinese', original: 'Hola Jack', is_translated: true }],
      }
      if (url === '/api/current/names/layers/archive/apply') return { batch_id: 9, archived_count: 4 }
      if (url === '/api/current/names/layers/restore/preview') return {
        batch_id: 8, target_language: 'chinese', restore_count: 2, can_apply: false,
        conflicts: ['主表已有 1 个目标 ID 被占用'], id_conflicts: [{ kind: 'dialogue', id: 3 }], digest: 'digest-restore',
      }
      throw new Error(`unexpected POST ${url} ${JSON.stringify(body)}`)
    })

    await click('预览迁移')
    expect(mockPost).toHaveBeenCalledTimes(1)
    expect(document.body.textContent).toContain('可安全迁入活动层的已译条目')
    expect(mockPost.mock.calls.some(([url]) => url.endsWith('/migrate/apply'))).toBe(false)
    await click('确认迁入 3 条')
    expect(mockPost.mock.calls.find(([url]) => url.endsWith('/migrate/apply'))?.[1]).toEqual({ source_language: 'Chinese', digest: 'digest-migrate' })

    const beforeArchive = mockPost.mock.calls.length
    await click('预览归档非活动层')
    expect(mockPost.mock.calls.length).toBe(beforeArchive + 1)
    expect(document.body.textContent).toContain('failed_batches #2')
    expect(document.body.textContent).toContain('Hola Jack')
    expect(button('确认归档 4 条').disabled).toBe(true)
    expect(mockPost.mock.calls.some(([url]) => url.endsWith('/archive/apply'))).toBe(false)
    await click('关闭')

    allowArchive = true
    await click('预览归档非活动层')
    expect(button('确认归档 4 条').disabled).toBe(false)
    await click('确认归档 4 条')
    expect(mockPost.mock.calls.find(([url]) => url.endsWith('/archive/apply'))?.[1]).toEqual({ target_language: 'chinese', digest: 'digest-archive' })

    await click('预览恢复')
    expect(mockPost.mock.calls.find(([url]) => url.endsWith('/restore/preview'))?.[1]).toEqual({ batch_id: 8 })
    expect(document.body.textContent).toContain('主表已有 1 个目标 ID 被占用')
    expect(button('确认恢复 2 条').disabled).toBe(true)
    expect(mockPost.mock.calls.some(([url]) => url.endsWith('/restore/apply'))).toBe(false)
  })

  it('单行专注模式自动打开该行，并把纠正范围限定到稳定 row_key', async () => {
    const scopes = scopesFixture()
    scopes.rows = [{
      row_key: 'ui-7', kind: 'ui', id: 7, file: 'renpy/common/00gui.rpy', line: 42,
      label: 'main_menu', speaker: '', original: 'Start Game', effective: 'en', detected: '',
      source: 'local_script_switch', override: '',
    }]
    setup(languageFixture(), layerFixture(), scopes)
    const wrapper = mountPanel({ focusRow: { contentType: 'ui', id: 7, original: 'Start Game', file: 'renpy/common/00gui.rpy', line: 42 } })
    wrappers.push(wrapper)
    await settle()
    expect(mockGet).toHaveBeenCalledWith('/api/current/names/language/scopes?row_key=ui-7')
    const focusText = document.body.querySelector('[data-testid="focused-language-row"]')?.textContent || ''
    expect(focusText).toContain('#7')
    expect(focusText).toContain('renpy/common/00gui.rpy')
    expect(focusText).toContain('第 42 行')
    expect(focusText).toContain('Start Game')
    expect(document.body.querySelector('[data-testid="language-layers"]')).toBeNull()

    // 直接设置下拉选择，随后验证预览请求始终用 ui-7。
    const selects = wrapper.findAllComponents(NSelect)
    const scopeSelect = selects[selects.length - 1]
    scopeSelect.vm.$emit('update:value', 'ja')
    await settle()
    mockPost.mockResolvedValueOnce({ affected_rows: 1, added_auto: 0, removed_auto: 0, historical_bound_impact: 0, samples: [], digest: 'digest-row' })
    await click('预览手动纠正')
    expect(mockPost).toHaveBeenCalledWith('/api/current/names/language/preview', {
      scope_type: 'row', scope_key: 'ui-7', mode: 'locked', language: 'ja',
    })
  })
})
