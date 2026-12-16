import { describe, expect, it } from 'vitest'
import { checklistRoute, projectChecklist } from '../src/composables/onboarding'

describe('新手引导', () => {
  it('首次使用能看到完整流程，后续步骤未完成', () => {
    const items = projectChecklist({ currentProject: '', hasTranslator: false, stats: {} }, false)
    expect(items.map(i => i.key)).toEqual(['model', 'project', 'names', 'ui', 'trial', 'export'])
    expect(items.every(i => !i.done)).toBe(true)
    expect(items.map(i => checklistRoute(i.key))).toEqual([
      '/settings?new=1', '/projects', '/names', '/strings', '/dialogue', '/export',
    ])
  })

  it('跳过没有文本的步骤，试译和导出分别记录进度', () => {
    const session = { currentProject: 'demo', hasTranslator: true, stats: {
      names: { total: 0, translated: 0 }, dialogue: { total: 50, translated: 1 },
    } }
    expect(projectChecklist(session, false).filter(i => !i.done).map(i => i.key)).toEqual(['export'])
    expect(projectChecklist(session, true).every(i => i.done)).toBe(true)
  })
})
