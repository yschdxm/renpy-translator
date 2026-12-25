import { afterEach, describe, expect, it } from 'vitest'
import { applyPreferences } from '../src/i18n'
import {
  projectDetectionComplete, projectDetectionSummary, projectLanguageEvidence,
  projectLanguageLabel, projectLanguageName,
} from '../src/i18n/projectLanguage'
import messages from '../src/i18n/projectLanguageMessages.json'

const translatedLocales = Object.keys(import.meta.glob('../src/i18n/locales/*.json'))
  .map(path => path.split('/').pop()!.slice(0, -5)).sort()

const evidence = [
  '西语倒标点 ¡/¿ 4 处', '字符 ñ 6 处', '德语 ß 7 处',
  '乌克兰语特有字母 11 处', '塞尔维亚西里尔字母 12 处',
  '日文假名 13 字', '汉字 14 字（无假名）', '脚本 Hani 占 14/52',
  '脚本 Cyrl，缺少足够的语种功能词证据', '主脚本 Latn，功能词与特征字符领先',
  '纯汉字过短，无法可靠区分中文与日文', '文本过短，保留 und 继承上文',
  '近邻候选分差不足，仅启用通用安全规则',
]

describe('project language localization', () => {
  afterEach(() => applyPreferences({ ui_locale: 'zh-Hans' }))

  it('covers the 40 translated locales with matching message keys and placeholders', () => {
    expect(translatedLocales).toHaveLength(40)
    expect(Object.keys(messages).sort()).toEqual(translatedLocales)
    const placeholders = (text: string) => text.match(/\{\d+\}/g)?.sort() ?? []
    for (const pack of Object.values(messages)) {
      expect(Object.keys(pack).sort()).toEqual(Object.keys(messages.en).sort())
      for (const [key, text] of Object.entries(pack)) {
        expect(text.trim()).toBeTruthy()
        expect(placeholders(text)).toEqual(placeholders(key))
      }
    }
  })

  it.each(translatedLocales)('renders historical detection data and target names in %s', async locale => {
    await applyPreferences({ ui_locale: locale })
    const names = new Intl.DisplayNames(locale, { type: 'language' })
    for (const target of ['zh-Hans', ...translatedLocales]) {
      expect(projectLanguageName(target)).toBe(names.of(target))
    }
    expect(projectLanguageName('印尼语')).toBe(names.of('id'))
    expect(projectLanguageName('西班牙语')).toBe(names.of('es'))
    expect(projectLanguageLabel('sr-Cyrl')).toContain('sr-Cyrl')
    expect(projectLanguageLabel('ja')).toContain(names.of('ja'))

    // Old payloads may only have the summary and the primary profile.
    const old = { summary: '正文主要为西班牙语，公共界面含英语', project: { language: 'es' } }
    const summary = projectDetectionSummary(old)
    expect(summary).toContain(names.of('es'))
    expect(summary).toContain(names.of('en'))
    expect(summary).not.toBe(old.summary)
    expect(projectDetectionSummary({ summary: '正文主要为日语，界面文本含德语' })).toContain(names.of('de'))
    expect(projectDetectionSummary({ summary: '正文主要为西班牙语' })).toContain(names.of('es'))
    expect(projectDetectionSummary({ summary: '暂无可检测语料' })).not.toBe('暂无可检测语料')

    const localized = evidence.map(projectLanguageEvidence)
    if (locale !== 'zh-Hant') localized.forEach((text, i) => expect(text).not.toBe(evidence[i]))
    else expect(localized[0]).toBe('西語倒標點 ¡/¿ 4 處')
    expect(localized[0]).toContain('¡/¿')
    expect(localized[1]).toContain('ñ')
    expect(localized[2]).toContain('ß')
    expect(localized[7]).toContain('14/52')
    expect(localized[9]).toContain('Latn')
    expect(projectDetectionComplete(true, true)).not.toContain('${')
  })

  it('preserves unrecognized records and the Simplified Chinese source evidence', () => {
    expect(evidence.map(projectLanguageEvidence)).toEqual(evidence)
    expect(projectLanguageName('not/a-language')).toBe('not/a-language')
    expect(projectLanguageLabel('und')).toBe('未确定（und）')
    const summary = '自定义旧摘要'
    expect(projectDetectionSummary({ summary })).toBe(summary)
  })
})
