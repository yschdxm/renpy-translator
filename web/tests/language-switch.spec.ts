import { describe, expect, it } from 'vitest'
import {
  disabledReasons, isModeEnabled, modeHint, resolveMode,
  type LanguageSwitchInfo,
} from '../src/lib/languageSwitch'

const normal: LanguageSwitchInfo = {
  language_inline_available: true, language_native_switch: false,
}
const sileo: LanguageSwitchInfo = {
  language_inline_available: false, language_native_switch: false,
}
const native: LanguageSwitchInfo = {
  language_inline_available: true, language_native_switch: true,
}

describe('语言切换方式的可选性', () => {
  it('普通游戏三种都可用', () => {
    expect(isModeEnabled('default', normal)).toBe(true)
    expect(isModeEnabled('float', normal)).toBe(true)
    expect(isModeEnabled('inline', normal)).toBe(true)
  })

  it('找不到内嵌位置时只有内嵌按钮不可用', () => {
    expect(isModeEnabled('default', sileo)).toBe(true)
    expect(isModeEnabled('float', sileo)).toBe(true)
    expect(isModeEnabled('inline', sileo)).toBe(false)
  })

  it('游戏自带语言切换时，浮标与默认中文不可用', () => {
    expect(isModeEnabled('default', native)).toBe(false)
    expect(isModeEnabled('float', native)).toBe(false)
    expect(isModeEnabled('inline', native)).toBe(true)
  })
})

describe('当前选择不可用时的退回', () => {
  it('可用的选择不变', () => {
    expect(resolveMode('float', normal)).toBe('float')
    expect(resolveMode('default', sileo)).toBe('default')
  })

  it('不可用时退到内嵌按钮', () => {
    expect(resolveMode('inline', sileo)).toBe('default')
    expect(resolveMode('default', native)).toBe('inline')
    expect(resolveMode('float', native)).toBe('inline')
  })

  it('全都不可用时保持默认中文（导出时什么也不加）', () => {
    const none = { language_inline_available: false, language_native_switch: true }
    expect(resolveMode('float', none)).toBe('default')
    expect(isModeEnabled('default', none)).toBe(false)
  })
})

describe('说明文案', () => {
  it('选中项的说明', () => {
    expect(modeHint('default', normal)).toContain('启动即中文')
    expect(modeHint('float', normal)).toContain('浮标')
    expect(modeHint('inline', normal)).toContain('设置界面')
    expect(modeHint('inline', native)).toContain('游戏自带')
  })

  it('没有不可选项时不给原因', () => {
    expect(disabledReasons(normal)).toEqual([])
  })

  it('每个不可选项各有一条原因', () => {
    expect(disabledReasons(sileo)).toEqual([
      '内嵌按钮不可用：这个游戏里找不到可以注入按钮的设置界面。',
    ])
    expect(disabledReasons(native)).toHaveLength(2)
    expect(disabledReasons(native).join('')).toContain('默认中文不可用')
    expect(disabledReasons(native).join('')).toContain('浮标不可用')
    expect(disabledReasons({
      language_inline_available: false, language_native_switch: true,
    })).toHaveLength(3)
  })
})
