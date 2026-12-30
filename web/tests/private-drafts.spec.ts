import { beforeEach, expect, it, vi } from 'vitest'
const env = vi.hoisted(() => ({ sessionId: 'abc', projectId: 'p' }))
const post = vi.hoisted(() => vi.fn())
vi.mock('../src/workspace', () => env)
vi.mock('../src/api/client', () => ({api: {post}}))
vi.mock('../src/api/native', () => ({nativeReady: async () => !!window.pywebview}))
const read = (value: unknown = null, revision = 2) => ({
  language: 'en', records: {'texts.ui': {revision, dirty: !!value, value}} })
beforeEach(() => {
  vi.resetModules()
  post.mockReset()
  sessionStorage.clear()
  localStorage.clear()
  env.sessionId = 'abc'
  env.projectId = 'p'
  delete window.pywebview
})

it('恢复草稿并按修订顺序保存，等待期间的新输入不会被早期确认清除', async () => {
  const drafts = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(read('copy'))
  await drafts.prepareDrafts(true)
  expect(drafts.readDraft('texts.ui')).toBe('copy')
  expect(drafts.hasDirtyDrafts()).toBe(true)
  let release!: (value: unknown) => void
  post.mockImplementationOnce(() => new Promise(r => { release = r })).mockResolvedValueOnce({revision: 4})
  drafts.writeDraft('texts.ui', 'first', true)
  const pending = drafts.persistDrafts()
  await vi.waitFor(() => expect(post).toHaveBeenCalledTimes(2))
  drafts.writeDraft('texts.ui', 'later', true)
  release({revision: 3})
  await pending
  expect(post).toHaveBeenLastCalledWith('/api/sessions/abc/drafts/save',
    expect.objectContaining({resource: 'texts.ui', value:'later', revision:3, language:'en'}))
  expect(drafts.readDraft('texts.ui')).toBe('later')
  drafts.writeDraft('texts.ui', {query: {page: 1}}, false)
  post.mockResolvedValueOnce({revision:5})
  await drafts.persistDrafts()
  expect(post.mock.calls.at(-1)?.[1]).toMatchObject({value:null,dirty:false,revision:4})
  expect(drafts.hasDirtyDrafts()).toBe(false)
})

it('冲突不覆盖，刷新仍保留待保存文本，拒绝移窗', async () => {
  const drafts = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(read())
  await drafts.prepareDrafts(true)
  drafts.writeDraft('texts.ui', 'keep', true)
  post.mockRejectedValueOnce({code:'DRAFT_CONFLICT'}).mockResolvedValueOnce(read('server', 3))
  await expect(drafts.persistDrafts()).rejects.toBeTruthy()
  expect(drafts.draftStatus.value).toBe('conflict')
  vi.resetModules()
  const reloaded = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(read('server', 3))
  await reloaded.prepareDrafts(true)
  expect(reloaded.readDraft('texts.ui')).toBe('keep')
  expect(reloaded.draftStatus.value).toBe('conflict')
  expect(reloaded.conflictCopy.value).toContain('server')
})

it('局域网仅用当前窗口存储，主页与项目隔离', async () => {
  env.projectId = env.sessionId = ''
  const drafts = await import('../src/lib/workspaceDraft')
  await drafts.prepareDrafts(false)
  drafts.writeDraft('prompts', 'memory', true)
  await drafts.persistDrafts()
  expect(drafts.readDraft('prompts')).toBe('memory')
  expect(post).not.toHaveBeenCalled()
})

it('主窗在桌面端跨端口恢复布局，普通浏览器不开启桌面恢复', async () => {
  env.projectId = env.sessionId = ''
  window.pywebview = {api: {draft_profile: async () => 'a'.repeat(64)}} as any
  const drafts = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce({language:'', records: {layout: {revision:1, dirty:false, value:[{name:'one'}]}}})
  await drafts.prepareDrafts(true)
  const layout = await import('../src/lib/workspaceLayout')
  expect(await layout.readDesktopLayout()).toEqual([{name:'one'}])
  layout.saveDesktopLayout([{name:'two'}])
  post.mockResolvedValueOnce({revision:2})
  await layout.persistDesktopLayout()
  expect(post).toHaveBeenLastCalledWith('/api/home/drafts/save',
    expect.objectContaining({profile: 'a'.repeat(64), resource:'layout', revision:1, value:[{name:'two'}]}))
})
