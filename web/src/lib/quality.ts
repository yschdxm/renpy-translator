export type QualityKind = 'name' | 'ui' | 'dialogue'
export interface QualitySummary {
  total: number
  counts: Record<QualityKind, number>
}
export interface QualityRow {
  id: number
  original: string
  translation: string
  draft: string
  speaker: string
  file: string
  line: number
  origin?: string
  markers?: [string[], string[]] | null
  revision: string
  issues: string[]
  reasons: string[]
  ignored: boolean
  error: boolean
  conflict?: boolean
  stale?: boolean
  uncertain?: boolean
  grouped?: boolean
}
export const ruleLabels: Record<string, string> = {
  note: '疑似译注', markup: '标记损坏', format: '格式占位符异常', newline: '异常换行',
  repeat: '疑似重复', short: '疑似漏译', missing: '缺少显示标签', speaker: '疑似说话人前缀',
  long: '译文过长', empty: '译文为空', code: '疑似代码改动', same: '与原文相同',
}
