import { expect, it, vi } from 'vitest'
import { jobReissue, jobKindMeta, needsNewSelection, formatJobSummary } from '../src/lib/jobMeta'

it.each(['export.game', 'texts.translate-all.ui'])('只读历史 %s 不能按旧结果重发', kind => {
  const post = vi.fn()
  expect(jobReissue(kind, post, { id: 'old', status: 'failed', history_only: true,
    payload: { resume_version: 1 }, result: { platform_errors: { mac: 'error' } } })).toBeNull()
  expect(post).not.toHaveBeenCalled()
})

it.each(['texts.translate-all.dialogue', 'texts.translate-all.ui', 'names.translate-all.both',
  'texts.translate-page.dialogue', 'unknown'])('never reissues %s without a verified scope', (kind) => {
  const post = vi.fn()
  expect(jobReissue(kind, post)).toBeNull()
  expect(post).not.toHaveBeenCalled()
})

it.each(['failed', 'interrupted'])('resumes a %s job only by server id', async status => {
  const post = vi.fn()
  const call = jobReissue('texts.translate-all.dialogue', post, {
    id: 'original', payload: { resume_version: 1 }, status,
  })
  await call?.()
  expect(post).toHaveBeenCalledExactlyOnceWith('/api/jobs/original/resume')
})

it.each([
  ['texts.failed-retry.ui', '/strings'], ['texts.failed-retry.dialogue', '/dialogue'],
  ['graph.relations-build', '/relations'], ['graph.story-build', '/story-graph'],
  ['names.translate-all.both', '/names'], ['future.job', undefined],
])('任务中心只导航到 %s 对应的页面', (kind, route) => {
  expect(jobKindMeta(kind).route).toBe(route)
})

it('没有有效范围、还在执行或已完成的任务不能直接重新计费', () => {
  const post = vi.fn()
  const kind = 'texts.translate-page.ui'
  for (const status of ['running', 'waiting_input', 'cancelled', 'succeeded', undefined]) {
    expect(jobReissue(kind, post, { id: 'previous', status, payload: { resume_version: 1 } })).toBeNull()
  }
  expect(jobReissue(kind, post, { id: 'old', status: 'failed', payload: {} })).toBeNull()
  expect(jobReissue('project.delete', post, { id: 'old', status: 'failed', payload: { resume_version: 1 } })).toBeNull()
  expect(needsNewSelection(kind)).toBe(true)
  expect(needsNewSelection()).toBe(false)
  expect(post).not.toHaveBeenCalled()
})

it('明确区分缺失的结果、审查零计数、部分失败和无失败翻译', () => {
  expect(formatJobSummary(null)).toBe('')
  expect(formatJobSummary({ sent: 0, failed: 2 })).toBe('送审 0 · 失败 2')
  expect(formatJobSummary({ sent: 1, decided: 0, manual_needed: 0 })).toBe('送审 1 · 明确 0 · 待判断 0')
  expect(formatJobSummary({ translated: 2, total: 2 })).toBe('成功 2/2')
  expect(formatJobSummary({ translated: 0, total: 1, stashed: 1 })).toBe('成功 0/1 · 待重试 1')
  expect(formatJobSummary({ translated: 1 })).toBe('')
  expect(formatJobSummary({})).toBe('')
})

it('导出结果显示服务端文件名，原任务重试仅发送任务 ID', async () => {
  expect(formatJobSummary({ package_name: 'demo-translated.zip', package: 'private/demo-translated.zip' }))
    .toBe('demo-translated.zip')
  const result = { packages: { pc: 'sample-pc.zip' }, platform_errors: { mac: 'SDK' } }
  expect(formatJobSummary(result)).toBe('sample-pc.zip')
  const post = vi.fn()
  const resume = jobReissue('export.game', post, { id: 'original', status: 'failed', result })
  await resume?.()
  expect(post).toHaveBeenCalledExactlyOnceWith('/api/jobs/original/resume')
})
