import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const env = vi.hoisted(() => ({sessionId:'session',projectId:'p'}))
const post = vi.hoisted(() => vi.fn())
vi.mock('../src/workspace', () => env)
vi.mock('../src/api/client', () => ({api:{post}}))
vi.mock('../src/api/native', () => ({nativeReady:async () => !!window.pywebview}))
const record = (value:unknown, revision = 1, dirty = true) => ({value, revision, dirty})
const project = (records:object = {}) => ({language:'en',records})
const home = (revision:number) => ({language:'', records:{
  layout:record([{name:'old'}],revision,false), prompts:record('shared',3)}})
const key = 'rt.draft.p.en.texts.ui'
const nativeProfile = 'a'.repeat(64)

function desktop(profile:() => Promise<string|null> = async () => nativeProfile) {
  env.sessionId = env.projectId = ''
  window.pywebview = {api:{draft_profile:profile}} as any
}
beforeEach(() => {
  vi.resetModules()
  post.mockReset()
  env.sessionId = 'session'
  env.projectId = 'p'
  sessionStorage.clear()
  localStorage.clear()
})
afterEach(() => {
  vi.restoreAllMocks()
  delete window.pywebview
})

it.each(['evict','full','legacy'])('启动恢复遇到配额不足仍允许保存另一资源，且不丢失恢复快照 %s', async mode => {
  const draft = await import('../src/lib/workspaceDraft')
  const legacy = 'rt.draft.p.texts.ui'
  const selection = key + '.selection'
  const other = 'rt.draft.p.fr.texts.ui.selection'
  sessionStorage.setItem(selection, JSON.stringify(record({1:'token'},0,false)))
  sessionStorage.setItem(other,'untouched')
  if (mode === 'legacy') sessionStorage.setItem(legacy, JSON.stringify({dirty:true,value:'人工草稿'}))
  const original = Storage.prototype.setItem
  const storage = vi.spyOn(Storage.prototype,'setItem').mockImplementation(function (this: Storage,k,v) {
    if (this === sessionStorage && k === key && (mode !== 'evict' || sessionStorage.getItem(selection)))
      throw new DOMException('full','QuotaExceededError')
    original.call(this,k,v)
  })
  post.mockResolvedValueOnce(project(mode === 'legacy' ? {} : {'texts.ui':record('人工草稿',4)}))
    .mockResolvedValue({revision:1})
  await draft.prepareDrafts(true)
  expect(draft.draftProfile()).toMatch(/^[a-f0-9]{64}$/)
  expect(draft.readDraft('texts.ui')).toBe('人工草稿')
  expect(sessionStorage.getItem(selection)).toBeNull()
  expect(sessionStorage.getItem(other)).toBe('untouched')
  if (mode === 'legacy') expect(sessionStorage.getItem(legacy)).toContain('人工草稿')
  draft.writeDraft('glossary.edit',{text:'新术语'},true)
  if (mode === 'evict') await draft.persistDrafts()
  else await expect(draft.persistDrafts()).rejects.toThrow('full')
  expect(post.mock.calls.filter(([path]) => path.endsWith('/read'))).toHaveLength(1)
  expect(post.mock.calls.at(-1)![1]).toMatchObject({resource:'glossary.edit',value:{text:'新术语'},revision:0})
  expect(draft.readDraft('texts.ui')).toBe('人工草稿')
  const count = post.mock.calls.length
  storage.mockRestore()
  await draft.persistDrafts()
  expect(post).toHaveBeenCalledTimes(count)
  expect(sessionStorage.getItem(legacy)).toBeNull()
  expect(JSON.parse(sessionStorage.getItem(key)!)).toMatchObject({value:'人工草稿',revision:mode === 'legacy' ? 1 : 4})
})

it('外壳同步读取脏状态时，缓存超额不能取消已排队的人工草稿保存', async () => {
  const draft = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(project({'texts.ui':record('恢复',4)})).mockResolvedValue({revision:1})
  const original = Storage.prototype.setItem
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(function (this: Storage,k,v) {
    if (k === key) throw new DOMException('full','QuotaExceededError')
    original.call(this,k,v)
  })
  await draft.prepareDrafts(true)
  vi.useFakeTimers()
  try {
    draft.writeDraft('glossary.edit','新术语',true)
    expect(draft.flushDrafts).toThrow('full')
    await vi.advanceTimersByTimeAsync(300)
    expect(post.mock.calls.slice(1).map(([,data]) => data.value)).toEqual(['新术语'])
    expect(draft.readDraft('texts.ui')).toBe('恢复')
    expect(draft.draftStatus.value).toBe('failed')
  } finally { vi.useRealTimers() }
})

it.each([2, 100000])('选区有 %i 条时超额不能阻断人工草稿，重开不恢复过期选区', async count => {
  const draft = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(project()).mockResolvedValueOnce({revision:1})
  await draft.prepareDrafts(true)
  const selection = key + '.selection'
  sessionStorage.setItem(selection, JSON.stringify(record({1:'stale'}, 0, false)))
  const write = Storage.prototype.setItem
  const attempted: string[] = []
  vi.spyOn(Storage.prototype,'setItem').mockImplementation(function (this: Storage, k, v) {
    if (k === selection) {
      attempted.push(k)
      throw new DOMException('full','QuotaExceededError')
    }
    return write.call(this,k,v)
  })
  const versions = Object.fromEntries(Array.from({length:count}, (_,i) => [i+1,'a'.repeat(64)]))
  draft.writeDraft('texts.ui.selection',versions,false)
  draft.writeDraft('texts.ui',{text:'手工校对'},true)
  await draft.persistDrafts()
  expect(attempted.length).toBe(count === 2 ? 1 : 0)
  expect(sessionStorage.getItem(selection)).toBeNull()
  expect(post.mock.calls[1][1]).toMatchObject({resource:'texts.ui',value:{text:'手工校对'},dirty:true})
  expect(draft.draftStatus.value).toBe('saved')
  expect(JSON.parse(sessionStorage.getItem(key)!)).toMatchObject({pending:false,revision:1})
})

it('其他缓存耗尽容量时仍向草稿库提交全部人工输入，保留本地失败提示和重试', async () => {
  const draft = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(project()).mockResolvedValue({revision:1})
  await draft.prepareDrafts(true)
  const other = 'rt.draft.other.en.texts.ui.selection'
  sessionStorage.setItem(other,'foreign')
  draft.writeDraft('texts.ui.selection',{1:'token'},false)
  draft.writeDraft('texts.ui','甲',true)
  draft.writeDraft('names.edit','乙',true)
  const storage = vi.spyOn(Storage.prototype,'setItem').mockImplementation(() => {
    throw new DOMException('full','QuotaExceededError')
  })
  await expect(draft.persistDrafts()).rejects.toThrow('full')
  expect(post.mock.calls.slice(1).map(([,data]) => data.value)).toEqual(['甲','乙'])
  expect(draft.draftStatus.value).toBe('failed')
  expect(draft.readDraft('names.edit')).toBe('乙')
  expect(sessionStorage.getItem(key + '.selection')).toBeNull()
  expect(sessionStorage.getItem(other)).toBe('foreign')
  storage.mockRestore()
  await draft.persistDrafts()
  expect(post).toHaveBeenCalledTimes(3)
  expect(draft.draftStatus.value).toBe('saved')
  expect(JSON.parse(sessionStorage.getItem(key)!)).toMatchObject({value:'甲',revision:1})
})

it('晋升只刷新布局修订，保存使用最新标签，不借用另一个窗口的模板修订',async () => {
  desktop()
  const draft = await import('../src/lib/workspaceDraft')
  const layout = await import('../src/lib/workspaceLayout')
  post.mockResolvedValueOnce(home(2))
  await draft.prepareDrafts(true)
  let release!: (data:unknown) => void
  post.mockImplementationOnce(() => new Promise(done => { release = done }))
  const promoted = layout.promoteDesktopLayout()
  layout.saveDesktopLayout([{name:'initial'}])
  layout.saveDesktopLayout([{name:'latest'}])
  await vi.waitFor(() => expect(post).toHaveBeenCalledTimes(2))
  expect(post.mock.calls[1][0]).toBe('/api/home/drafts/read')
  post.mockResolvedValueOnce({revision:9})
  release({language:'',records:{layout:record([],8,false),prompts:record('newer',5)}})
  await promoted
  await layout.persistDesktopLayout()
  expect(post.mock.calls[2][1]).toMatchObject({resource:'layout',revision:8,value:[{name:'latest'}]})
  expect(draft.readDraft('prompts')).toBe('shared')
  draft.writeDraft('prompts','mine',true)
  post.mockResolvedValueOnce({revision:4})
  await draft.persistDrafts()
  expect(post.mock.calls.at(-1)![1]).toMatchObject({resource:'prompts',revision:3})
})

it('重载核对乱序字段和清除墓碑，保留本地筛选，不重发已保存内容', async () => {
  const draft = await import('../src/lib/workspaceDraft')
  const original = {z:'first',a:[{y:1,x:2}]}
  sessionStorage.setItem(key,JSON.stringify({...record(original,2),pending:true}))
  sessionStorage.setItem('rt.draft.p.en.texts.dialogue',JSON.stringify({
    ...record({page:2},4,false),pending:true}))
  post.mockResolvedValueOnce(project({'texts.ui':record({a:[{x:2,y:1}],z:'first'},3),
    'texts.dialogue':record(null,5,false)}))
  await draft.prepareDrafts(true)
  expect(draft.draftStatus.value).toBe('saved')
  expect(draft.readDraft('texts.dialogue')).toEqual({page:2})
  expect(post).toHaveBeenCalledTimes(1)
})

it('前次保存已生效但回包丢失，后到输入只能基于确认的修订继续写',async () => {
  const draft = await import('../src/lib/workspaceDraft')
  post.mockResolvedValueOnce(project())
  await draft.prepareDrafts(true)
  let reject!: (reason:Error) => void
  post.mockImplementationOnce(() => new Promise((_,fail) => {reject = fail}))
    .mockResolvedValueOnce(project({'texts.ui':record('first')}))
    .mockResolvedValueOnce({revision:2})
  draft.writeDraft('texts.ui','first',true)
  const saving = draft.persistDrafts()
  await vi.waitFor(() => expect(post).toHaveBeenCalledTimes(2))
  draft.writeDraft('texts.ui','later',true)
  reject(Error('lost'))
  await saving
  expect(post.mock.calls.map(([path]) => path.split('/').pop())).toEqual(['read','save','read','save'])
  expect(post.mock.calls[3][1]).toMatchObject({value:'later',revision:1})
  expect(draft.readDraft('texts.ui')).toBe('later')
})

it('旧语言无前缀草稿仅迁移当前项目、代次和匹配的语言，确认后移除旧键',async () => {
  const draft = await import('../src/lib/workspaceDraft')
  const saved = JSON.stringify({dirty:true,value:{edit:{row:{tl_language:'en'},text:'legacy'}}})
  const legacy = 'rt.draft.p.texts.ui'
  sessionStorage.setItem(legacy,saved)
  sessionStorage.setItem('rt.draft.p.texts.dialogue',saved.replace('"en"','"fr"'))
  sessionStorage.setItem('rt.draft.p.v2.texts.ui',saved)
  sessionStorage.setItem('rt.draft.p.fr.texts.ui',saved)
  sessionStorage.setItem('rt.draft.other.texts.ui',saved)
  post.mockResolvedValueOnce(project()).mockResolvedValueOnce({revision:1})
  await draft.prepareDrafts(true)
  expect(draft.readDraft('texts.ui')).toEqual(JSON.parse(saved).value)
  expect(post.mock.calls[1][1]).toMatchObject({resource:'texts.ui',language:'en',revision:0})
  expect(sessionStorage.getItem(legacy)).toBeNull()
  expect(draft.readDraft('texts.dialogue')).toBeUndefined()
  expect(sessionStorage.getItem('rt.draft.p.texts.dialogue')).toBeTruthy()
  expect(sessionStorage.getItem('rt.draft.p.v2.texts.ui')).toBe(saved)
  expect(sessionStorage.getItem('rt.draft.p.fr.texts.ui')).toBe(saved)
  expect(sessionStorage.getItem('rt.draft.other.texts.ui')).toBe(saved)
})

it('一个冲突被放弃时另一个仍需比对，禁止清空或自动覆盖',async () => {
  const draft = await import('../src/lib/workspaceDraft')
  for (const name of ['texts.ui','prompts']) sessionStorage.setItem('rt.draft.p.en.' + name,
    JSON.stringify({...record('mine',1),pending:true}))
  post.mockResolvedValueOnce(project({'texts.ui':record('theirs',2),prompts:record('other',3)}))
  await draft.prepareDrafts(true)
  expect(draft.draftStatus.value).toBe('conflict')
  const first = draft.conflictResource.value
  draft.discardConflict()
  expect(draft.draftStatus.value).toBe('conflict')
  expect(draft.conflictResource.value).not.toBe(first)
  expect(draft.readDraft(draft.conflictResource.value)).toBe('mine')
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(post).toHaveBeenCalledTimes(1)
})

it('原生身份不可用时不切浏览器身份，空窗允许退出，未保存输入阻止退出，恢复后重新读版本',async () => {
  let available = false
  desktop(async () => available ? nativeProfile : null)
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  expect(draft.draftProfile()).toBe('')
  await draft.persistDrafts()
  expect(localStorage.getItem('rt.private.profile')).toBeNull()
  draft.writeDraft('prompts','pending',true)
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(post).not.toHaveBeenCalled()
  available = true
  post.mockResolvedValueOnce({language:'',records:{}}).mockResolvedValueOnce({revision:1})
  await draft.persistDrafts()
  expect(post.mock.calls[0][0]).toBe('/api/home/drafts/read')
  expect(post.mock.calls[1][1]).toMatchObject({resource:'prompts',value:'pending',revision:0})
  expect(draft.draftProfile()).toBe(nativeProfile)
})

it('晋升刷新失败不使用旧修订写入，重试只发送最后布局',async () => {
  desktop()
  const draft = await import('../src/lib/workspaceDraft')
  const layout = await import('../src/lib/workspaceLayout')
  post.mockResolvedValueOnce(home(1)).mockRejectedValueOnce(Error('offline'))
  await draft.prepareDrafts(true)
  await expect(layout.promoteDesktopLayout()).rejects.toThrow()
  layout.saveDesktopLayout([{name:'last'}])
  expect(post.mock.calls.every(([path]) => path.endsWith('/read'))).toBe(true)
  post.mockResolvedValueOnce(home(8)).mockResolvedValueOnce({revision:9})
  await layout.persistDesktopLayout()
  expect(post.mock.calls.at(-1)![1]).toMatchObject({revision:8,value:[{name:'last'}]})
})

it('重载时上一笔修订已确认且下一笔输入仍待保存，不覆盖后来的输入',async () => {
  sessionStorage.setItem(key, JSON.stringify({...record('second',2),pending:true,
    sent:{value:'first',dirty:true}}))
  post.mockResolvedValueOnce(project({'texts.ui':record('first',3)})).mockResolvedValueOnce({revision:4})
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  expect(post.mock.calls[1][1]).toMatchObject({revision:3,value:'second'})
  expect(draft.readDraft('texts.ui')).toBe('second')
  expect(draft.draftStatus.value).toBe('saved')
})

it('存在清除回执待核对时，身份不可用不能当作干净空窗关闭',async () => {
  desktop(async () => null)
  sessionStorage.setItem('rt.draft.@home.prompts',JSON.stringify({...record(null,3,false),pending:true}))
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(post).not.toHaveBeenCalled()
})

it('同名旧键遇到已有的远端清除记录，不会复活已放弃的草稿',async () => {
  sessionStorage.setItem('rt.draft.p.texts.ui',JSON.stringify({dirty:true,value:'old'}))
  post.mockResolvedValueOnce(project({'texts.ui':record(null,3,false)}))
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  expect(draft.draftStatus.value).toBe('conflict')
  expect(draft.readDraft('texts.ui')).toBe('old')
  draft.writeDraft('texts.ui',null,false)
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(draft.readDraft('texts.ui')).toBe('old')
  expect(post).toHaveBeenCalledTimes(1)
})

it('身份不可用时，未加载语言的页面默认状态不得覆盖旧草稿',async () => {
  window.pywebview = {api:{draft_profile:async () => null}} as any
  const legacy = 'rt.draft.p.texts.ui'
  sessionStorage.setItem(legacy,JSON.stringify({dirty:true,value:'old'}))
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  draft.writeDraft('texts.ui',{page:2},false)
  draft.flushDrafts()
  expect(JSON.parse(sessionStorage.getItem(legacy)!)).toMatchObject({dirty:true,value:'old'})
  expect(post).not.toHaveBeenCalled()
})

it('身份恢复时不会忽略更旧的语言隔离草稿并覆盖旧版本',async () => {
  const draft = await import('../src/lib/workspaceDraft')
  sessionStorage.setItem(key, JSON.stringify({...record('older',2),pending:true}))
  post.mockRejectedValueOnce(Error('offline'))
  await draft.prepareDrafts(true)
  draft.writeDraft('texts.ui','new while offline',true)
  post.mockResolvedValueOnce(project({'texts.ui':record('remote',2)}))
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(post.mock.calls.every(([path]) => path.endsWith('/read'))).toBe(true)
  expect(draft.readDraft('texts.ui')).toBe('new while offline')
  expect(draft.draftStatus.value).toBe('conflict')
})

it.each([1,3])('已确认的本地草稿遇到旧库或相同修订不同内容时保留对照（远端版本 %s）',async revision => {
  sessionStorage.setItem(key,JSON.stringify(record('local',3)))
  post.mockResolvedValueOnce(project({'texts.ui':record('other',revision)}))
  const draft = await import('../src/lib/workspaceDraft')
  await draft.prepareDrafts(true)
  expect(draft.readDraft('texts.ui')).toBe('local')
  expect(draft.draftStatus.value).toBe('conflict')
  expect(draft.conflictCopy.value).toContain('other')
  await expect(draft.persistDrafts()).rejects.toBeTruthy()
  expect(post).toHaveBeenCalledTimes(1)
})

it('刚晋升的空窗无可用身份时允许退出，不能覆盖上一个主窗的布局',async () => {
  desktop(async () => null)
  const draft = await import('../src/lib/workspaceDraft')
  const layout = await import('../src/lib/workspaceLayout')
  await draft.prepareDrafts(true)
  await expect(layout.promoteDesktopLayout()).rejects.toBeTruthy()
  layout.saveDesktopLayout([])
  await layout.persistDesktopLayout()
  expect(post).not.toHaveBeenCalled()
  expect(sessionStorage.getItem('rt.draft.@home.layout')).toBeNull()
})
