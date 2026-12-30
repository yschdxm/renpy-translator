import { describe, expect, it } from 'vitest'
import { projectRepairRoute } from '../src/composables/projectRepairPrompt'

describe('概览修复项目入口', () => {
  it('当前项目跳转到对应修复对话框', () => {
    expect(projectRepairRoute('demo', 'id-1', 3)).toEqual({
      path: '/projects', query: { repair: 'demo', project_id: 'id-1', generation: '3' },
    })
  })

  it('没有当前项目时不生成入口', () => {
    expect(projectRepairRoute('', 'id', 1)).toBeNull()
    expect(projectRepairRoute('demo', '', 1)).toBeNull()
    for (const generation of [0, -1, 1.5, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1])
      expect(projectRepairRoute('demo', 'id', generation)).toBeNull()
  })
})
