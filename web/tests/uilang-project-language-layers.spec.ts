import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { NMessageProvider } from 'naive-ui'
import { defineComponent, h, nextTick, ref } from 'vue'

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

import ProjectLanguageLayers from '../src/components/ProjectLanguageLayers.vue'

function mountLayers(initialProps: Record<string, unknown> = {}) {
  const project = ref(String(initialProps.project ?? 'demo'))
  const audit = ref<Record<string, unknown> | null>(
    (initialProps.audit as Record<string, unknown> | null | undefined) ?? null,
  )
  const targetLanguage = ref(String(initialProps.targetLanguage ?? 'chinese'))
  const disabled = ref(Boolean(initialProps.disabled ?? false))
  const events: { changed: number; updated: unknown[] } = { changed: 0, updated: [] }

  const Wrapper = defineComponent({
    setup() {
      return () => h(NMessageProvider, null, {
        default: () => h(ProjectLanguageLayers, {
          audit: audit.value as never,
          targetLanguage: targetLanguage.value,
          project: project.value,
          disabled: disabled.value,
          onChanged: () => { events.changed += 1 },
          onUpdated: (value: unknown) => { events.updated.push(value) },
        }),
      })
    },
  })
  const wrapper = mount(Wrapper, { attachTo: document.body })
  return { wrapper, project, audit, targetLanguage, disabled, events }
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

function richAudit() {
  return {
    db_summary: {
      target_language: 'chinese',
      has_multiple_layers: true,
      layers: [
        { tl_language: 'chinese', is_active_layer: true, total: 10, translated: 6, dialogue_count: 8, ui_count: 2 },
        { tl_language: 'Chinese', is_active_layer: false, total: 4, translated: 2, dialogue_count: 3, ui_count: 1 },
      ],
    },
    disk_audit: null,
    archive_batches: [
      { id: 11, target_language: 'chinese', status: 'archived', created_at: '2026-12-20T01:00:00Z', summary: { archive_count: 3 } },
      { id: 10, target_language: 'chinese', status: 'restored', restored_at: '2026-12-19T12:00:00Z', summary: { archive_count: 2 } },
      { id: 9, target_language: 'chinese', status: 'partial', summary: {} },
    ],
  }
}

describe('ProjectLanguageLayers 翻译层管理', () => {
  const mounted: ReturnType<typeof mount>[] = []

  beforeEach(() => {
    mockGet.mockReset()
    mockPost.mockReset()
    toastOk.mockReset()
    toastError.mockReset()
  })

  afterEach(() => {
    mounted.splice(0).forEach(w => w.unmount())
    document.body.innerHTML = ''
  })

  it('空审计状态展示提示，多大小写但无已译旧层时禁用迁移并给出提示', async () => {
    const empty = mountLayers({ audit: null, targetLanguage: 'schinese' })
    mounted.push(empty.wrapper)
    expect(document.body.textContent).toContain('暂无可统计的翻译层记录')
    expect(document.body.textContent).toContain('暂无归档批次')
    expect(button('预览归档非活动层').disabled).toBe(true)
    empty.wrapper.unmount()

    const noTranslated = mountLayers({
      audit: {
        db_summary: {
          target_language: 'chinese',
          has_multiple_layers: true,
          layers: [
            { tl_language: 'chinese', is_active_layer: true, total: 5, translated: 3, dialogue_count: 5, ui_count: 0 },
            { tl_language: 'CHINESE', is_active_layer: false, total: 2, translated: 0, dialogue_count: 2, ui_count: 0 },
          ],
        },
        archive_batches: [],
      },
    })
    mounted.push(noTranslated.wrapper)
    expect(document.body.textContent).toContain('非活动层暂无可迁入的已译内容')
    expect(button('预览迁移').disabled).toBe(true)
    expect(button('预览归档非活动层').disabled).toBe(false)
  })

  it('核对磁盘层处理有结果、空结果、错误及循环对象展示', async () => {
    const circular: Record<string, unknown> = { ok: true }
    circular.self = circular
    const ctx = mountLayers({ audit: { ...richAudit(), disk_audit: circular } })
    mounted.push(ctx.wrapper)
    expect(document.body.querySelector('.disk-audit pre')?.textContent).toContain('[object Object]')

    mockGet.mockResolvedValueOnce({ ...richAudit(), disk_audit: null })
    button('核对磁盘层').click()
    await settle()
    expect(ctx.events.updated).toHaveLength(1)
    expect(toastOk).not.toHaveBeenCalled()

    mockGet.mockResolvedValueOnce({ ...richAudit(), disk_audit: { dirs: ['chinese'] } })
    button('核对磁盘层').click()
    await settle()
    expect(ctx.events.updated).toHaveLength(2)
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '已完成磁盘翻译层核对')

    const err = new Error('disk failed')
    mockGet.mockRejectedValueOnce(err)
    button('核对磁盘层').click()
    await settle()
    expect(toastError).toHaveBeenCalledWith(expect.anything(), err)
  })

  it('迁移、归档、恢复成功与 409/普通错误路径均正确提示并触发 changed', async () => {
    const ctx = mountLayers({ audit: richAudit() })
    mounted.push(ctx.wrapper)

    // 1. 迁移无条目时禁用应用
    mockPost.mockResolvedValueOnce({
      source_language: 'Chinese',
      target_language: 'chinese',
      migratable_translated: 0,
      skipped_already_translated: 2,
      unique_in_source_only: 0,
      digest: 'd-0',
    })
    button('预览迁移').click()
    await settle()
    expect(button('没有可迁入条目').disabled).toBe(true)
    expect(document.body.textContent).toContain('没有可执行内容。')
    button('关闭').click()
    await settle()

    // 2. 迁移 409 冲突错误
    mockPost.mockResolvedValueOnce({
      source_language: 'Chinese',
      target_language: 'chinese',
      migratable_translated: 2,
      skipped_already_translated: 0,
      unique_in_source_only: 0,
      digest: 'd-mig',
    })
    button('预览迁移').click()
    await settle()
    mockPost.mockRejectedValueOnce(Object.assign(new Error('conflict'), { status: 409 }))
    button('确认迁入 2 条').click()
    await settle()
    expect(toastError).toHaveBeenCalled()
    expect(ctx.events.changed).toBe(1)
    expect(document.body.querySelector('[data-testid="layer-preview"]')).toBeNull()

    // 3. 归档包含 by_layer、blocking_refs、samples，且应用成功
    mockPost.mockResolvedValueOnce({
      target_language: 'chinese',
      active_rows: 10,
      unlocated_rows: 1,
      archive_count: 4,
      archive_translated: 2,
      archive_manual_or_bound: 1,
      by_layer: { Chinese: { dialogue: 3, ui: 1, translated: 2 } },
      blocking_refs: [{ table: 'jobs', batch_id: 5, reason: '存在关联任务' }],
      conflicts: [],
      can_apply: true,
      digest: 'd-arc',
      samples: [
        { kind: 'dialogue', id: 1, tl_language: 'Chinese', original: 'Hi', is_translated: false },
      ],
    })
    button('预览归档非活动层').click()
    await settle()
    const previewText = document.body.querySelector('[data-testid="layer-preview"]')?.textContent || ''
    expect(previewText).toContain('非活动层 Chinese')
    expect(previewText).toContain('jobs #5：存在关联任务')
    expect(previewText).toContain('未译')
    mockPost.mockResolvedValueOnce({ batch_id: 12, archived_count: 4 })
    button('确认归档 4 条').click()
    await settle()
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '已归档 4 条，批次 #12 可恢复')
    expect(ctx.events.changed).toBe(2)

    // 4. 恢复预览包含 id_conflicts 与 ref_conflicts，并成功恢复
    mockPost.mockResolvedValueOnce({
      batch_id: 11,
      restore_count: 3,
      conflicts: [],
      id_conflicts: [{ id: 1 }],
      ref_conflicts: [{ id: 2 }],
      can_apply: true,
      digest: 'd-res',
    })
    button('预览恢复').click()
    await settle()
    expect(document.body.textContent).toContain('主表 ID 被占用：1 项')
    expect(document.body.textContent).toContain('关联记录冲突：1 项')
    mockPost.mockResolvedValueOnce({ batch_id: 11, restored_count: 3 })
    button('确认恢复 3 条').click()
    await settle()
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '已从批次 #11 原样恢复 3 条')
    expect(ctx.events.changed).toBe(3)
    expect(document.body.textContent).toContain('partial')
    expect(document.body.textContent).toContain('不可再次恢复')
    expect(document.body.textContent).toContain('恢复于 2026-12-19T12:00:00Z')
  })

  it('切换项目会作废在途请求与预览弹窗，避免串项目提示', async () => {
    let resolveDisk!: (v: unknown) => void
    mockGet.mockImplementationOnce(() => new Promise(r => { resolveDisk = r }))
    const ctx = mountLayers({ audit: richAudit(), project: 'proj-a' })
    mounted.push(ctx.wrapper)

    button('核对磁盘层').click()
    await nextTick()
    ctx.project.value = 'proj-b'
    await nextTick()
    resolveDisk({ ...richAudit(), disk_audit: { stale: true } })
    await settle()

    expect(ctx.events.updated).toEqual([])
    expect(toastOk).not.toHaveBeenCalled()

    // 预览失败同样提示错误
    mockPost.mockRejectedValueOnce(new Error('migrate boom'))
    button('预览迁移').click()
    await settle()
    mockPost.mockRejectedValueOnce(new Error('archive boom'))
    button('预览归档非活动层').click()
    await settle()
    mockPost.mockRejectedValueOnce(new Error('restore boom'))
    button('预览恢复').click()
    await settle()
    expect(toastError).toHaveBeenCalledTimes(3)
  })

  it('应用过程中禁止关闭弹窗，缺 digest 或空 target_language/created_at 安全兜底，普通应用错误不弹 409 警告', async () => {
    const ctx = mountLayers({ audit: richAudit() })
    mounted.push(ctx.wrapper)

    // 1. 恢复预览缺省字段（无 batch_id/target_language/digest）
    mockPost.mockResolvedValueOnce({
      restore_count: 1,
      can_apply: true,
      digest: '',
    })
    button('预览恢复').click()
    await settle()
    const pv = document.body.querySelector('[data-testid="layer-preview"]')?.textContent || ''
    expect(pv).toContain('chinese')
    expect(button('确认恢复 1 条').disabled).toBe(true)
    button('关闭').click()
    await settle()

    // 2. 迁移成功无 target_language 字段时仍正常提示，且 applying 期间禁用关闭
    mockPost.mockResolvedValueOnce({
      source_language: 'Chinese',
      target_language: 'chinese',
      migratable_translated: 1,
      skipped_already_translated: 0,
      unique_in_source_only: 0,
      digest: 'd-ok',
    })
    button('预览迁移').click()
    await settle()

    let resolveApply!: (v: unknown) => void
    mockPost.mockImplementationOnce(() => new Promise(r => { resolveApply = r }))
    button('确认迁入 1 条').click()
    await nextTick()
    expect(button('关闭').disabled).toBe(true)
    resolveApply({ migrated: 1 })
    await settle()
    expect(toastOk).toHaveBeenCalledWith(expect.anything(), '已安全迁入 1 条译文')

    // 3. 归档预览无 blocking_refs.batch_id，普通 500 应用错误触发 toastError 与 changed
    mockPost.mockResolvedValueOnce({
      target_language: '',
      active_rows: 10,
      unlocated_rows: 0,
      archive_count: 2,
      archive_translated: 0,
      archive_manual_or_bound: 0,
      blocking_refs: [{ table: 'notes', reason: '提醒引用' }, { table: 'empty' }],
      can_apply: true,
      digest: 'd-arc-err',
      samples: [],
    })
    button('预览归档非活动层').click()
    await settle()
    expect(document.body.textContent).toContain('notes：提醒引用')

    mockPost.mockRejectedValueOnce(new Error('internal error'))
    button('确认归档 2 条').click()
    await settle()
    expect(toastError).toHaveBeenCalled()
    expect(document.body.querySelector('[data-testid="layer-preview"]')).toBeNull()
    expect(ctx.events.changed).toBe(2)

    // 4. disabled 状态阻止核对与预览动作
    ctx.disabled.value = true
    await nextTick()
    expect(button('核对磁盘层').disabled).toBe(true)
    expect(button('预览归档非活动层').disabled).toBe(true)
    expect(button('预览迁移').disabled).toBe(true)
    expect(button('预览恢复').disabled).toBe(true)
  })
})
