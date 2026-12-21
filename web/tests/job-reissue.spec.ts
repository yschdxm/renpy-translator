import { expect, it, vi } from 'vitest'
import { jobReissue } from '../src/lib/jobMeta'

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
