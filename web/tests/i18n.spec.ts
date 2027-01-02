import { afterEach, expect, it, vi } from 'vitest'
import { applyPreferences, defaultTarget, detectLanguage, languageLabel, rtl, tr, uiLocale } from '../src/i18n'
import { componentLocale, dateLocale, isRTL } from '../src/i18n/naive'
import { jobKindMeta } from '../src/lib/jobMeta'
import { REPEAT_OPTIONS, SCHEDULE_TYPE_OPTIONS } from '../src/lib/scheduledKinds'
import { MAX_TOKEN_LIMIT, parseTokensInput, validateCapacityPair } from '../src/lib/tokenUnits'

afterEach(() => { applyPreferences({ ui_locale: 'zh-Hans' }) })

it('打开的任务中心和定时表单随软件切换，原任务、路由与循环设置不变', async () => {
  const cases = [
    ['project.create', '创建项目', 'Create Project', '/projects'],
    ['project.import', '导入项目', 'Import project', '/projects'],
    ['project.update', '更新版本', 'Update project', '/projects'],
    ['project.delete', '删除项目', 'Delete project', '/projects'],
    ['project.export-zip', '导出项目包', 'Export project package', '/projects'],
    ['texts.translate-page.ui', '翻译本页（字符串）', 'Translate this page (strings)', '/strings'],
    ['names.review', '人名关联审查', 'Review name links', '/names'],
    ['names.refresh-characters', '刷新角色列表', 'Refresh character list', '/names'],
    ['embedded.scan', '内嵌提取审查', 'Embedded text extraction review', '/strings'],
    ['embedded.auto', '扫描内嵌文本', 'Scan for embedded text', '/strings'],
    ['ui.hints-rebuild', '重建字符串上下文', 'Rebuild string context', '/strings'],
    ['settings.sdk-download', 'SDK 下载', 'Download SDK', '/settings'],
  ]
  const menu = cases.map(([kind]) => jobKindMeta(kind))
  expect(menu.map(m => m.label)).toEqual(cases.map(row => row[1]))
  await applyPreferences({ ui_locale: 'en' })
  expect(menu.map(m => [m.label, m.route])).toEqual(cases.map(row => row.slice(2)))
  expect(SCHEDULE_TYPE_OPTIONS.map(o => [o.value, o.label])).toEqual([
    ['delay', 'Countdown'], ['at', 'Specific time'], ['window', 'Time range'],
  ])
  expect(REPEAT_OPTIONS.map(o => [o.value, o.label])).toEqual([['once', 'Once'], ['daily', 'Repeat daily']])
})

it('英文模式的模型容量错误保留具体字段和上限，拒绝非整数 Token', async () => {
  await applyPreferences({ ui_locale: 'en' })
  expect(parseTokensInput(Infinity, 'K', '上下文窗口').error).toMatch(/context window.*invalid/i)
  expect(parseTokensInput(0.00000001, 'K', '最大输出长度').error).toMatch(/maximum output.*whole number/i)
  for (const [window, output, label] of [[0, 256, /context window/i], [1024, 0, /output/i],
    [MAX_TOKEN_LIMIT + 1, 12, /context window.*limit/i], [1024, MAX_TOKEN_LIMIT + 1, /output.*limit/i]] as const)
    expect(validateCapacityPair(window, output)).toMatch(label)
  expect(validateCapacityPair(1, 1024, true)).toMatch(/at least.*256/)
  expect(validateCapacityPair(1024, 2048, true)).toBe('')
})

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
    for (const key of [
      '已保存的局域网地址已失效', '无法启动 HTTPS，请检查本机 IP、端口占用和证书',
      '请设置 12 至 256 位的访问密码', '请选择本机局域网 IPv4 地址并设置访问密码',
      '局域网服务未启动，请检查地址、端口、证书、密码和环境变量', '局域网配置由 RT_LAN 环境变量管理',
      '请在服务所在电脑上操作', '局域网请使用上传或原游戏备份',
      '只读', '未归属', '在主页查看全部任务和未归属的历史记录',
      '发现已有译文', '保留译文并继续', '查看语言标识', '本项目使用的标识', '不会导入的译文标识',
      '游戏中的部分译文使用了不同的语言标识。这些译文会保留在游戏副本中，但不会导入本项目。',
      '游戏和本项目使用的语言标识不同。继续后，已有译文会保留在游戏副本中，但不会导入本项目。',
    ]) {
      expect(tr(key), code).toBe(pack[key])
      expect(tr(key), code).not.toBe(key)
    }
    expect(componentLocale.value.name).toBeTruthy()
    expect(dateLocale.value.name).toBeTruthy()
    const reverse = ['ar', 'fa', 'he', 'ur'].includes(code)
    expect(rtl.value).toBe(reverse)
    expect(!!isRTL.value).toBe(reverse)
    expect(document.documentElement.dir).toBe(reverse ? 'rtl' : 'ltr')
  }
}, 30000)
it('定时任务的日期、时间和月份使用当前语言', async () => {
  for (const code of ['bg', 'bn', 'el', 'fi', 'fil', 'he', 'hi', 'hu', 'mr', 'ms', 'my', 'ro', 'sr', 'ta', 'te', 'ur']) {
    await applyPreferences({ ui_locale: code })
    const labels = componentLocale.value
    expect(labels.DatePicker.datetimePlaceholder, code).not.toBe('Select Date and Time')
    expect(labels.TimePicker.negativeText, code).toBe(tr('取消'))
    expect(labels.DatePicker.clear, code).toBe(tr('清空'))
    expect(dateLocale.value.locale.localize.month(0, { width: 'wide' }), code)
      .toBe(new Intl.DateTimeFormat(code, { month: 'long' }).format(new Date(2026, 0, 1)))
  }
})

it('已加载图谱图例和桌面窗口跟随语言切换', async () => {
  const { CATEGORY_META } = await import('../src/components/graph-theme')
  const change = vi.fn().mockResolvedValue(undefined)
  vi.stubGlobal('pywebview', { api: { set_ui_locale: change } })
  try {
    await applyPreferences({ ui_locale: 'en' })
    expect(CATEGORY_META.family.label).toBe('Family')
    expect(change).toHaveBeenCalledWith('en')
    await applyPreferences({ ui_locale: 'zh-Hans' })
    expect(CATEGORY_META.family.label).toBe('亲属')
    expect(change).toHaveBeenLastCalledWith('zh-Hans')
  } finally {
    vi.unstubAllGlobals()
  }
})
