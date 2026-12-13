import { describe, expect, it } from 'vitest'
import {
  CHOICE_DEFAULT, CHOICE_KEEP, choiceOf, formatFontSize, isFontFile, replacementsOf,
} from '../src/lib/fontConfig'

describe('字体配置页的替换关系映射', () => {
  it('没有记录的字体跟随默认字体', () => {
    expect(choiceOf('file:a.ttf', {})).toBe(CHOICE_DEFAULT)
    expect(choiceOf('file:b.ttf', { 'file:a.ttf': null })).toBe(CHOICE_DEFAULT)
  })

  it('null 是替换，记录的字体名是单独指定', () => {
    expect(choiceOf('file:a.ttf', { 'file:a.ttf': null })).toBe(CHOICE_KEEP)
    expect(choiceOf('file:a.ttf', { 'file:a.ttf': '' })).toBe(CHOICE_KEEP)
    expect(choiceOf('file:a.ttf', { 'file:a.ttf': 'MiSans.ttf' })).toBe('MiSans.ttf')
  })

  it('保存时默认字体不记录，不替换记 null，其余记字体名', () => {
    const rows = [
      { id: 'engine:DejaVuSans.ttf', choice: CHOICE_DEFAULT },
      { id: 'file:a.ttf', choice: CHOICE_KEEP },
      { id: 'file:b.ttf', choice: 'MiSans.ttf' },
    ]
    expect(replacementsOf(rows)).toEqual({
      'file:a.ttf': null,
      'file:b.ttf': 'MiSans.ttf',
    })
  })

  it('往返一致：读出的选择保存后读回不变', () => {
    const saved = { 'file:a.ttf': null, 'file:b.ttf': 'MiSans.ttf' }
    const rows = ['file:a.ttf', 'file:b.ttf', 'file:c.ttf']
      .map((id) => ({ id, choice: choiceOf(id, saved) }))
    expect(replacementsOf(rows)).toEqual(saved)
  })
})

describe('字体大小显示', () => {
  it('按字节、KB、MB 分档', () => {
    expect(formatFontSize(512)).toBe('512 B')
    expect(formatFontSize(2048)).toBe('2.0 KB')
    expect(formatFontSize(5 * 1024 * 1024)).toBe('5.0 MB')
  })
})

describe('拖拽导入的字体文件判定', () => {
  it('只认 .ttf、.otf、.ttc，扩展名不分大小写', () => {
    expect(isFontFile('a.ttf')).toBe(true)
    expect(isFontFile('A.TTF')).toBe(true)
    expect(isFontFile('b.otf')).toBe(true)
    expect(isFontFile('c.ttc')).toBe(true)
    expect(isFontFile('d.txt')).toBe(false)
    expect(isFontFile('e.ttf.exe')).toBe(false)
    expect(isFontFile('ttf')).toBe(false)
    expect(isFontFile('')).toBe(false)
  })
})
