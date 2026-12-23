import { tr } from '../i18n'
export type Mode = 'deep' | 'light' | 'bulk' | 'custom'
export const modes = [
  { get label() { return tr('深度') }, value: 'deep' }, { get label() { return tr('轻量') }, value: 'light' },
  { get label() { return tr('纯批量') }, value: 'bulk' }, { get label() { return tr('自定义') }, value: 'custom' },
]
export const switches = [
  ['term_extract', '术语提取'], ['glossary', '术语表注入'], ['names', '人名表'],
  ['style_guide', '风格指南'], ['context', '上下文'],
] as const
type Flags = Record<typeof switches[number][0], boolean> & { character_profile: string }
export interface Defaults {
  ui_locale: string
  default_target: string
  preset: Mode
  flags: Flags
  style: string
  keep_names: boolean
  backup: boolean
  directory: string
  history: number
  auto_check: boolean
}
export interface Setup {
  system_locale: string
  resolved_locale: string
  values: Defaults
  presets: Record<Exclude<Mode, 'custom'>, Flags>
  existing: boolean
  completed: boolean
  home: string
  default_dir: string
}
export interface Original {
  id: string
  name: string
  version: string
  size: number
  created: string
  verified: boolean | null
  missing: boolean
  current: string[]
  history: string[]
  retained: string[]
  folder: string
}
export interface Inventory {
  items: Original[]
  free: number | null
  folder: string
  unreadable: string[]
}
export function bytes(n: number | null) {
  if (n === null) return tr('未知')
  if (n < 1024) return n + ' B'
  const unit = Math.min(3, Math.floor(Math.log2(n) / 10))
  return (n / 1024 ** unit).toFixed(1) + ' ' + ['B', 'KiB', 'MiB', 'GiB'][unit]
}
export function status(row: Original) {
  if (row.missing) return tr('缺失')
  if (row.verified === false) return tr('损坏')
  if (row.current.length) return tr('当前使用')
  if (row.retained.length) return tr('历史版本')
  if (row.history.length) return tr('可清理历史')
  return tr('未关联')
}
