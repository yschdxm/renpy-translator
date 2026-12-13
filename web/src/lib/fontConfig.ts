/** 字体配置页的替换关系映射：页面上的三种选择在接口数据之间互转。
 *
 * 每个检测到的字体有三种选择：
 *  - CHOICE_DEFAULT：跟随默认替换字体（接口里不记录，导出时取默认字体）
 *  - CHOICE_KEEP：不替换（接口里记 null）
 *  - 具体字体文件名：单独指定（接口里记文件名）
 */
export const CHOICE_DEFAULT = '__default__'
export const CHOICE_KEEP = '__keep__'

export interface ChoiceRow {
  id: string
  choice: string
}

/** 接口返回的替换关系 → 页面上的选择 */
export function choiceOf(id: string,
                         replacements: Record<string, string | null>): string {
  if (!(id in replacements)) return CHOICE_DEFAULT
  const value = replacements[id]
  return value == null || value === '' ? CHOICE_KEEP : value
}

/** 页面上的选择 → 接口的替换关系 */
export function replacementsOf(
  rows: ChoiceRow[]): Record<string, string | null> {
  const out: Record<string, string | null> = {}
  for (const row of rows) {
    if (row.choice === CHOICE_DEFAULT) continue
    out[row.id] = row.choice === CHOICE_KEEP ? null : row.choice
  }
  return out
}

/** 字体文件大小的显示 */
export function formatFontSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** 是不是字体文件（按扩展名判断，拖拽导入时用） */
export function isFontFile(name: string): boolean {
  return /\.(ttf|otf|ttc)$/i.test(name)
}
