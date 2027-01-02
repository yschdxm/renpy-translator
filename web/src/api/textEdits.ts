import { api } from './client'

export interface TextBaseline {
  id: number
  translated_text?: string
  row_revision?: number
  source_version?: string
  tl_language?: string
}

/** 人工编辑与失败条目采用共用打开时的基线，不能在保存前重新读取并替换它。 */
export function patchText(kind: 'ui' | 'dialogue', row: TextBaseline, text: string) {
  return api.patch(`/api/current/texts/${kind}/${row.id}`, {
    translated_text: text,
    ...(row.row_revision === undefined ? {} : {
      expected_revision: row.row_revision, source_version: row.source_version,
      expected_translation: row.translated_text || '', tl_language: row.tl_language || '',
    }),
  })
}
