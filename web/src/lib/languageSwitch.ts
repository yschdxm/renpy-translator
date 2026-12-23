import { tr, languageLabel, uiLocale } from '../i18n'
/** 导出页「语言切换方式」的可选性与说明 */

export type LanguageSwitchMode = 'default' | 'float' | 'inline'

export interface TranslationTarget {
  locale: string
  name: string
  native: string
  layer?: string
  directory?: string
  rtl?: boolean
}

export interface LanguageSwitchInfo {
  /** 游戏里有没有可注入内嵌按钮的设置界面 */
  language_inline_available: boolean
  /** 游戏是否自带语言切换按钮 */
  language_native_switch: boolean
  /** 项目固定目标语言（缺省视为 zh-Hans 以兼容旧服务端与旧测试） */
  target?: TranslationTarget
}

export function isZhHansTarget(info?: Pick<LanguageSwitchInfo, 'target'>): boolean {
  return !info?.target?.locale || info.target.locale === 'zh-Hans'
}

export function targetLabel(target?: TranslationTarget): string {
  if (!target) return tr('译文')
  if (uiLocale.value !== 'zh-Hans' && target.locale && target.native)
    return languageLabel(target.locale, target.native)
  return target.name || target.native || target.locale
}

export function defaultModeLabel(info?: Pick<LanguageSwitchInfo, 'target'>): string {
  if (isZhHansTarget(info)) return tr('默认中文')
  const name = targetLabel(info?.target)
  return `${tr('默认')}${name}`
}

export const MODE_LABEL: Record<LanguageSwitchMode, string> = {
  default: '默认中文',
  float: '浮标',
  inline: '内嵌按钮',
}

/** 游戏自带语言切换按钮时，浮标与默认中文都不做 */
export function isModeEnabled(mode: LanguageSwitchMode,
                              info: LanguageSwitchInfo): boolean {
  if (mode === 'inline') return info.language_inline_available
  return !info.language_native_switch
}

/** 当前选择不可用时退到可用项（优先内嵌按钮）；全都不可用时保持默认中文 */
export function resolveMode(mode: LanguageSwitchMode,
                            info: LanguageSwitchInfo): LanguageSwitchMode {
  if (isModeEnabled(mode, info)) return mode
  if (isModeEnabled('inline', info)) return 'inline'
  return 'default'
}

/** 选中项的说明 */
export function modeHint(mode: LanguageSwitchMode,
                         info: LanguageSwitchInfo): string {
  if (mode === 'float') return tr('主菜单和设置界面左上角显示可拖动的语言浮标')
  if (mode === 'inline') {
    return info.language_native_switch
      ? tr('沿用游戏自带的语言切换按钮，不添加任何内容')
      : tr('把按钮加进游戏自己的设置界面')
  }
  if (isZhHansTarget(info)) return tr('游戏启动即中文，不加切换按钮')
  const name = targetLabel(info.target)
  return `${tr('游戏启动即')}${name}${tr('，不加切换按钮')}`
}

/** 每个不可选项各一条原因 */
export function disabledReasons(info: LanguageSwitchInfo): string[] {
  const out: string[] = []
  if (info.language_native_switch) {
    out.push(`${defaultModeLabel(info)}${tr('不可用：游戏自带语言切换按钮，语言由玩家在游戏里选择。')}`)
    out.push(tr('浮标不可用：游戏自带语言切换按钮，再加浮标会重复。'))
  }
  if (!info.language_inline_available) {
    out.push(tr('内嵌按钮不可用：这个游戏里找不到可以注入按钮的设置界面。'))
  }
  return out
}
