import { tr, uiLocale } from './index'
import messages from './projectLanguageMessages.json'

// The overview API used these Chinese names in place of language tags.
const legacyCodes = new Map(Object.entries({
  英语: 'en', 西班牙语: 'es', 法语: 'fr', 葡萄牙语: 'pt', 意大利语: 'it', 德语: 'de',
  荷兰语: 'nl', 瑞典语: 'sv', 丹麦语: 'da', 挪威语: 'no', 芬兰语: 'fi', 波兰语: 'pl',
  捷克语: 'cs', 罗马尼亚语: 'ro', 匈牙利语: 'hu', 土耳其语: 'tr', 越南语: 'vi',
  印尼语: 'id', 马来语: 'ms', 菲律宾语: 'fil', 俄语: 'ru', 乌克兰语: 'uk',
  保加利亚语: 'bg', 塞尔维亚语: 'sr', 希腊语: 'el', 阿拉伯语: 'ar', 波斯语: 'fa',
  希伯来语: 'he', 乌尔都语: 'ur', 印地语: 'hi', 孟加拉语: 'bn', 马拉地语: 'mr',
  泰米尔语: 'ta', 泰卢固语: 'te', 中文: 'zh', 简体中文: 'zh-Hans', 繁体中文: 'zh-Hant',
  日语: 'ja', 韩语: 'ko', 泰语: 'th', 高棉语: 'km', 缅甸语: 'my', 未确定: 'und',
}))

const displayNames = new Map<string, Intl.DisplayNames>()

export function projectLanguageName(value?: string): string {
  const locale = uiLocale.value
  const code = legacyCodes.get(value ?? '') ?? value?.replaceAll('_', '-')
  if (!code || code === 'und') return tr('未确定')
  try {
    let formatter = displayNames.get(locale)
    if (!formatter) {
      formatter = new Intl.DisplayNames(locale, { type: 'language', fallback: 'none' })
      displayNames.set(locale, formatter)
    }
    const name = formatter.of(code)
    // CLDR expands these to “Simplified Chinese” and “Traditional Chinese” in most locales.
    if (name) return name
  } catch {
    // Older webviews and custom identifiers can lack a display name.
  }
  return code
}

export function projectLanguageLabel(code?: string): string {
  if (!code || code === 'und') return tr('未确定（und）')
  const name = projectLanguageName(code)
  if (name === code) return code
  return uiLocale.value === 'zh-Hans' || uiLocale.value === 'zh-Hant'
    ? `${name}（${code}）`
    : `${name} (${code})`
}

const confidenceKeys = new Map([
  ['high', '高置信'], ['medium', '中置信'], ['low', '低置信'], ['none', '暂无置信度'],
])

export function projectLanguageConfidence(value = 'none'): string {
  return tr(confidenceKeys.get(value || 'none') ?? value)
}

type MessageKey = keyof typeof messages.en
const projectMessages: Record<string, Record<MessageKey, string>> = messages

function formatDetection(key: MessageKey, ...values: string[]): string {
  const template = projectMessages[uiLocale.value]?.[key] ?? key
  return template.replace(/\{(\d+)\}/g, (_, i: string) => values[Number(i)] ?? '')
}

type DetectionSummary = {
  summary?: string
  project?: { language?: string }
  engine_ui?: { language?: string }
  ui?: { language?: string }
}

export function projectDetectionSummary(detected: DetectionSummary): string {
  const { summary } = detected
  if (!summary) return tr('尚未生成语言识别摘要')
  if (summary === '暂无可检测语料') return tr('暂无可用于识别的原文')
  if (uiLocale.value === 'zh-Hans') return summary

  const main = /^正文主要为([^，]+)(?:，(公共界面含|界面文本含)([^，]+))?$/u.exec(summary)
  if (!main) return summary
  const [, mainName, uiKind, uiName] = main
  const mainText = formatDetection('正文主要为{0}', projectLanguageName(detected.project?.language || mainName))
  if (!uiKind) return mainText
  const engine = uiKind === '公共界面含'
  const uiCode = (engine ? detected.engine_ui : detected.ui)?.language
  const uiText = formatDetection(engine ? '公共界面含{0}' : '界面文本含{0}', projectLanguageName(uiCode || uiName))
  return typeof Intl.ListFormat === 'function'
    ? new Intl.ListFormat(uiLocale.value, { type: 'unit' }).format([mainText, uiText])
    : `${mainText} · ${uiText}`
}

export function projectDetectionComplete(changed: boolean, locked: boolean): string {
  const result = formatDetection(changed ? '离线识别完成，原文语言与证据已更新' : '识别完成，结果无变化')
  if (!locked) return result
  const separator = uiLocale.value.startsWith('zh-') ? '，' : ' · '
  return result + separator + tr('已保留手动锁定')
}

const evidencePatterns: [RegExp, (...parts: string[]) => string][] = [
  [/^西语倒标点 ¡\/¿ (\d+) 处$/u, count => formatDetection('西语倒标点 ¡/¿ {0} 处', count)],
  [/^字符 (\S+) (\d+) 处$/u, (char, count) => formatDetection('字符 {0} {1} 处', char, count)],
  [/^德语 (ß) (\d+) 处$/u, (char, count) => formatDetection('{0} {1} {2} 处', projectLanguageName('de'), char, count)],
  [/^乌克兰语特有字母 (\d+) 处$/u, count => formatDetection('{0}特有字母 {1} 处', projectLanguageName('uk'), count)],
  [/^塞尔维亚西里尔字母 (\d+) 处$/u, count => formatDetection('{0}字母 {1} 处', projectLanguageName('sr-Cyrl'), count)],
  [/^日文假名 (\d+) 字$/u, count => formatDetection('日文假名 {0} 字', count)],
  [/^汉字 (\d+) 字（无假名）$/u, count => formatDetection('汉字 {0} 字（无假名）', count)],
  [/^脚本 (\w+) 占 (\d+)\/(\d+)$/u, (script, count, total) => formatDetection('脚本 {0} 占 {1}/{2}', script, count, total)],
  [/^脚本 (\w+)，缺少足够的语种功能词证据$/u, script => formatDetection('脚本 {0}，缺少足够的语种功能词证据', script)],
  [/^主脚本 (\w+)，功能词与特征字符领先$/u, script => formatDetection('主脚本 {0}，功能词与特征字符领先', script)],
]

export function projectLanguageEvidence(value: string): string {
  if (uiLocale.value === 'zh-Hans') return value
  for (const [pattern, format] of evidencePatterns) {
    const match = pattern.exec(value)
    if (match) return format(...match.slice(1))
  }
  switch (value) {
    case '纯汉字过短，无法可靠区分中文与日文': return formatDetection(value)
    case '文本过短，保留 und 继承上文': return formatDetection(value)
    case '近邻候选分差不足，仅启用通用安全规则': return formatDetection(value)
    default: return value
  }
}
