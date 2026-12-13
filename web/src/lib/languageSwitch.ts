/** 导出页「语言切换方式」的可选性与说明 */

export type LanguageSwitchMode = 'default' | 'float' | 'inline'

export interface LanguageSwitchInfo {
  /** 游戏里有没有可注入内嵌按钮的设置界面 */
  language_inline_available: boolean
  /** 游戏是否自带语言切换按钮 */
  language_native_switch: boolean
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
  if (mode === 'float') return '主菜单和设置界面左上角显示可拖动的语言浮标'
  if (mode === 'inline') {
    return info.language_native_switch
      ? '沿用游戏自带的语言切换按钮，不添加任何内容'
      : '把按钮加进游戏自己的设置界面'
  }
  return '游戏启动即中文，不加切换按钮'
}

/** 每个不可选项各一条原因 */
export function disabledReasons(info: LanguageSwitchInfo): string[] {
  const out: string[] = []
  if (info.language_native_switch) {
    out.push('默认中文不可用：游戏自带语言切换按钮，语言由玩家在游戏里选择。')
    out.push('浮标不可用：游戏自带语言切换按钮，再加浮标会重复。')
  }
  if (!info.language_inline_available) {
    out.push('内嵌按钮不可用：这个游戏里找不到可以注入按钮的设置界面。')
  }
  return out
}
