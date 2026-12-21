import { expect, it, vi } from 'vitest'
import { jobReissue } from '../src/lib/jobMeta'

it.each(['texts.translate-all.dialogue', 'texts.translate-all.ui', 'names.translate-all.both',
  'texts.translate-page.dialogue', 'unknown'])('never reissues %s without a verified scope', (kind) => {
  const post = vi.fn()
  expect(jobReissue(kind, post)).toBeNull()
  expect(post).not.toHaveBeenCalled()
})
