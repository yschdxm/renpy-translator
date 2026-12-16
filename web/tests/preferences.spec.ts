import { describe, expect, it } from 'vitest'
import { bytes, modes, status, type Original } from '../src/composables/preferences'

const item: Original = {
  id: 'one', name: 'demo', version: '1.0', created: '', size: 512, folder: '',
  current: [], retained: [], history: [], verified: null, missing: false,
}

describe('全局偏好与原游戏备份', () => {
  it('沿用项目的四种翻译模式', () => {
    expect(modes.map(m => m.value)).toEqual(['deep','light','bulk','custom'])
    expect(modes[0]?.label).toBe('深度')
  })
  it('其他项目仍在使用的版本不能归入可清理历史', () => {
    const old = {...item, history:['A']}
    expect(status(item)).toBe('未关联')
    expect(status(old)).toBe('可清理历史')
    expect(status({...old, retained:['A']})).toBe('历史版本')
    expect(status({...old, current:['B']})).toBe('当前使用')
  })
  it('优先显示损坏和缺失', () => {
    const damaged = {...item, current:['A'], verified:false}
    expect(status(damaged)).toBe('损坏')
    expect(status({...damaged, missing:true})).toBe('缺失')
  })
  it('明确区分未知空间与空间耗尽', () => {
    expect(bytes(null)).toBe('未知')
    expect(bytes(0)).toBe('0 B')
    expect(bytes(2 ** 30)).toBe('1.0 GiB')
  })
})
