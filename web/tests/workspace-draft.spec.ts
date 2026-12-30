import { afterEach, expect, it, vi } from 'vitest'
import { flushDrafts, hasDirtyDrafts, readDraft, writeDraft } from '../src/lib/workspaceDraft'

const context = vi.hoisted(() => ({ projectId: 'a' }))
vi.mock('../src/workspace', () => context)

afterEach(() => {
  vi.restoreAllMocks()
  context.projectId = 'a'
  flushDrafts()
  sessionStorage.clear()
})

it('仅刷新当前项目私有草稿，干净筛选不会触发退出保护', () => {
  writeDraft('texts.ui', { text: 'a' }, true)
  writeDraft('texts.dialogue', { search: 'line' }, false)
  expect(hasDirtyDrafts()).toBe(true)
  flushDrafts()
  expect(sessionStorage.getItem('rt.draft.a.texts.ui')).toContain('"text":"a"')
  expect(localStorage.getItem('rt.draft.a.texts.ui')).toBeNull()
  context.projectId = 'b'
  expect(hasDirtyDrafts()).toBe(false)
  expect(readDraft('texts.ui')).toBeUndefined()
  context.projectId = 'a'
  expect(readDraft('texts.ui')).toEqual({ text: 'a' })
  writeDraft('texts.ui', { search: 'line' }, false)
  flushDrafts()
  expect(hasDirtyDrafts()).toBe(false)
})

it('存储不足时移交失败且保留内存草稿，重试使用最后输入', () => {
  const storage = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw Error('quota') })
  writeDraft('texts.ui', { text: 'one' }, true)
  expect(flushDrafts).toThrow('quota')
  expect(hasDirtyDrafts()).toBe(true)
  expect(readDraft('texts.ui')).toEqual({ text: 'one' })
  writeDraft('texts.ui', { text: 'two' }, true)
  storage.mockRestore()
  flushDrafts()
  expect(readDraft('texts.ui')).toEqual({ text: 'two' })
})
