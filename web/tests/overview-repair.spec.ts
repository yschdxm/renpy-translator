import { describe, expect, it } from 'vitest'
import { projectRepairRoute } from '../src/composables/projectRepairPrompt'

describe('概览修复项目入口', () => {
  it('当前项目跳转到对应修复对话框', () => {
    expect(projectRepairRoute('demo')).toEqual({
      path: '/projects', query: { repair: 'demo' },
    })
  })

  it('没有当前项目时不生成入口', () => {
    expect(projectRepairRoute('')).toBeNull()
  })
})
