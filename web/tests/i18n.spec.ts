import { afterEach, expect, it } from 'vitest'
import { applyPreferences, defaultTarget, detectLanguage, languageLabel, rtl, tr, uiLocale } from '../src/i18n'
import { componentLocale, dateLocale, isRTL } from '../src/i18n/naive'

afterEach(() => { applyPreferences({ ui_locale: 'zh-Hans' }) })

it.each([
  [['fr_CA', 'de'], 'fr'], [['zh-Hans-TW'], 'zh-Hans'], [['zh-Hant-CN'], 'zh-Hant'],
  [['zh-HK'], 'zh-Hant'], [['zh-MO'], 'zh-Hant'], [['zh-SG'], 'zh-Hans'],
  [['xx', 'nb-NO'], 'no'], [['nn'], 'no'], [['tl'], 'fil'], [['iw'], 'he'],
  [['in'], 'id'], [['unknown'], 'en'], [[], 'en'],
] as const)('解析系统语言 %j', (codes, locale) => {
  expect(detectLanguage(codes)).toBe(locale)
})

it('较晚的手动切换覆盖尚未载入的包，切换前保持语言、方向和目标一致', async () => {
  const stale = applyPreferences({ ui_locale: 'ar', default_target: 'ja' })
  expect(uiLocale.value).toBe('zh-Hans')
  expect(defaultTarget.value).toBe('zh-Hans')
  await applyPreferences({ ui_locale: 'system', default_target: 'zh-Hant' }, 'en')
  await stale
  expect(defaultTarget.value).toBe('zh-Hant')
  expect(document.documentElement.dir).toBe('ltr')
  expect(document.title).toBe("Ren'Py Translator")
  expect(tr('  用量统计 ')).toBe('  Usage ')
  expect(tr('玩家 [name] [[token]]')).toBe('玩家 [name] [[token]]')
  expect(languageLabel('ja', '日本語')).toContain('日本語')
  await applyPreferences({ ui_locale: 'invalid', default_target: 'invalid' })
  expect(defaultTarget.value).toBe('zh-Hans')
  expect(tr('用量统计')).toBe('用量统计')
})

it('切换所有语言包，词条和组件方向完整，显式目标独立于界面', async () => {
  const packs = import.meta.glob<Record<string, string>>('../src/i18n/locales/*.json', { import: 'default' })
  expect(Object.keys(packs)).toHaveLength(40)
  let keys: string[] | undefined
  for (const [path, load] of Object.entries(packs)) {
    const code = path.split('/').pop()!.split('.')[0]
    const pack = await load()
    keys ??= Object.keys(pack).sort()
    expect(Object.keys(pack).sort(), code).toEqual(keys)
    expect(Object.values(pack).every(s => !!s.trim()), code).toBe(true)
    await applyPreferences({ ui_locale: code, default_target: 'de' })
    expect(document.documentElement.lang).toBe(code)
    expect(defaultTarget.value).toBe('de')
    expect(tr('偏好设置')).toBe(pack['偏好设置'])
    expect(tr('软件语言')).toBe(pack['软件语言'])
    expect(componentLocale.value.name).toBeTruthy()
    expect(dateLocale.value.name).toBeTruthy()
    const reverse = ['ar', 'fa', 'he', 'ur'].includes(code)
    expect(rtl.value).toBe(reverse)
    expect(!!isRTL.value).toBe(reverse)
    expect(document.documentElement.dir).toBe(reverse ? 'rtl' : 'ltr')
  }
}, 30000)
