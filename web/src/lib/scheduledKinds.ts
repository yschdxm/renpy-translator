import { tr, uiLocale } from '../i18n'
/** 可定时任务类型：展示名 + 参数表单形态（细粒度与直接执行一致） */

export type ParamKind = 'scope' | 'mode' | 'shell' | 'chunk' | 'none'

export const KIND_META: Record<string, { label: string; paramKind: ParamKind }> = {
  'texts.translate-all.dialogue': { get label() { return tr('对话批量翻译') }, paramKind: 'scope' },
  'texts.translate-all.ui': { get label() { return tr('UI 字符串翻译') }, paramKind: 'scope' },
  'names.translate-all.both': { get label() { return tr('人名翻译+分析') }, paramKind: 'mode' },
  'names.translate-all.name': { get label() { return tr('人名翻译') }, paramKind: 'mode' },
  'names.translate-all.analyze': { get label() { return tr('角色分析') }, paramKind: 'mode' },
  'export.game': { get label() { return tr('导出游戏') }, paramKind: 'shell' },
  'embedded.scan': { get label() { return tr('提取内嵌文本') }, paramKind: 'none' },
  'embedded.auto': {
    get label() {
      return uiLocale.value === 'zh-Hans' ? '自动扫描内嵌文本' : tr('扫描内嵌文本') + ' · ' + tr('本地规则')
    },
    paramKind: 'none',
  },
  'backup.verify': {
    get label() {
      return uiLocale.value === 'zh-Hans' ? '校验原游戏备份' : tr('校验') + ' · ' + tr('原游戏备份')
    },
    paramKind: 'none',
  },
  'ui.hints-rebuild': { get label() { return tr('重建字符串上下文') }, paramKind: 'none' },
  'graph.story-build': { get label() { return tr('构建剧情图') }, paramKind: 'none' },
  'graph.relations-build': { get label() { return tr('构建关系图') }, paramKind: 'none' },
  'texts.failed-retry.dialogue': { get label() { return tr('失败条目重试（对话）') }, paramKind: 'chunk' },
  'texts.failed-retry.ui': { get label() { return tr('失败条目重试（字符串）') }, paramKind: 'chunk' },
  'project.export-zip': { get label() { return tr('导出项目包') }, paramKind: 'none' },
}

export type ScheduleType = 'delay' | 'at' | 'window'

export const SCHEDULE_TYPE_OPTIONS = [
  { get label() { return tr('倒计时') }, value: 'delay' },
  { get label() { return tr('时间点') }, value: 'at' },
  { get label() { return tr('时间段') }, value: 'window' },
]

export const REPEAT_OPTIONS = [
  { get label() { return tr('仅一次') }, value: 'once' },
  { get label() { return tr('每天循环') }, value: 'daily' },
]

/** 各类型的默认参数 */
export function defaultParams(paramKind: ParamKind): Record<string, unknown> {
  switch (paramKind) {
    case 'scope': return { filter_mode: 'all', search: '', character: '' }
    case 'mode': return { mode: 'both' }
    case 'shell': return { shell: true }
    case 'chunk': return { chunk_size: 10 }
    default: return {}
  }
}

export function kindLabel(kind: string): string {
  return KIND_META[kind]?.label || kind
}
