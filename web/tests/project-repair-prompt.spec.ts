import { describe, expect, it } from 'vitest'
import { shouldPromptProjectRepair } from '../src/composables/projectRepairPrompt'

describe('旧项目更新提醒', () => {
  it('旧项目在更新日志检查完成且未显示时提示', () => {
    expect(shouldPromptProjectRepair('demo', true, true, false, new Set())).toBe(true)
  })

  it('无项目或项目已是最新版本时不提示', () => {
    expect(shouldPromptProjectRepair('', true, true, false, new Set())).toBe(false)
    expect(shouldPromptProjectRepair('demo', false, true, false, new Set())).toBe(false)
  })

  it('更新日志尚未检查完成或仍在显示时不叠加提醒', () => {
    expect(shouldPromptProjectRepair('demo', true, false, false, new Set())).toBe(false)
    expect(shouldPromptProjectRepair('demo', true, true, true, new Set())).toBe(false)
  })

  it('同一运行期间跳过同一项目后不重复提示', () => {
    const skipped = new Set(['demo'])
    expect(shouldPromptProjectRepair('demo', true, true, false, skipped)).toBe(false)
    expect(shouldPromptProjectRepair('other', true, true, false, skipped)).toBe(true)
  })
})
