import { tr } from '../i18n'
/** 模型上下文窗口与最大输出长度的 Token / K / M 无损换算与校验。
 *
 * 约定：1 K = 1,024 Tokens，1 M = 1,048,576 Tokens。
 * 切换单位保持真实整数 Token 数不变；若目标单位下无法在安全精度内无损表达，
 * 自动回显为 Tokens，避免精度丢失。
 */

export type TokenUnit = 'tokens' | 'K' | 'M'

export const UNIT_FACTORS: Record<TokenUnit, number> = {
  tokens: 1,
  K: 1024,
  M: 1024 * 1024,
}

export const MAX_TOKEN_LIMIT = 100_000_000
export const MIN_SHARED_REQUEST_HEADROOM = 256

export const TOKEN_UNIT_OPTIONS: { label: string; value: TokenUnit }[] = [
  { label: 'Tokens', value: 'tokens' },
  { label: 'K', value: 'K' },
  { label: 'M', value: 'M' },
]

/** 根据整数 Token 数选择最直观的初始显示单位。 */
export function pickDisplayUnit(tokens: number | null | undefined): {
  value: number | null
  unit: TokenUnit
} {
  if (tokens == null || !Number.isFinite(tokens) || tokens <= 0) {
    return { value: null, unit: 'K' }
  }
  if (Number.isInteger(tokens)) {
    if (tokens % UNIT_FACTORS.M === 0) {
      return { value: tokens / UNIT_FACTORS.M, unit: 'M' }
    }
    if (tokens % UNIT_FACTORS.K === 0) {
      return { value: tokens / UNIT_FACTORS.K, unit: 'K' }
    }
  }
  return { value: tokens, unit: 'tokens' }
}

/** 用高精度十进制乘法把 (value, unit) 转为精确整数 Token。
 *  不合法（空、非正数、非整数 Token、溢出）时返回 { tokens: null, error }。
 */
export function parseTokensInput(
  value: number | null | undefined,
  unit: TokenUnit,
  label: string,
): { tokens: number | null; error: string } {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return { tokens: null, error: `${tr('请填写「')}${tr(label)}」` }
  }
  if (!Number.isFinite(value)) {
    return { tokens: null, error: `「${tr(label)}${tr('」数值无效')}` }
  }
  if (value <= 0) {
    return { tokens: null, error: `「${tr(label)}${tr('」必须大于 0')}` }
  }
  const factor = UNIT_FACTORS[unit]
  // 使用字符串精确缩放避免浮点尾数误差（如 0.125 * 1048576）
  const rawStr = value.toString()
  let exact: number
  if (/^[+-]?\d+(?:\.\d+)?$/.test(rawStr)) {
    const dot = rawStr.indexOf('.')
    if (dot < 0) {
      exact = Number(rawStr) * factor
    } else {
      const fracLen = rawStr.length - dot - 1
      const scale = 10 ** fracLen
      const intVal = Number(rawStr.replace('.', ''))
      const prod = intVal * factor
      if (prod % scale !== 0) {
        return { tokens: null, error: `「${tr(label)}${tr('」换算后不是整数 Token，请改用 Tokens 输入精确值')}` }
      }
      exact = prod / scale
    }
  } else {
    exact = value * factor
    if (!Number.isInteger(exact)) {
      return { tokens: null, error: `「${tr(label)}${tr('」换算后不是整数 Token，请改用 Tokens 输入精确值')}` }
    }
  }
  if (!Number.isSafeInteger(exact) || exact <= 0) {
    return { tokens: null, error: `「${tr(label)}${tr('」必须为正整数 Token')}` }
  }
  if (exact > MAX_TOKEN_LIMIT) {
    return {
      tokens: null,
      error: `「${tr(label)}${tr('」超出上限（最大 ')}${MAX_TOKEN_LIMIT.toLocaleString()} Tokens）`,
    }
  }
  return { tokens: exact, error: '' }
}

/** 切换显示单位，保持真实整数 Token 数无损。
 *  若目标单位下小数无法精确还原同一整数 Token，则回显 Tokens。
 */
export function switchDisplayUnit(
  exactTokens: number | null,
  targetUnit: TokenUnit,
): { value: number | null; unit: TokenUnit; fellBackToTokens: boolean } {
  if (exactTokens === null || exactTokens === undefined) {
    return { value: null, unit: targetUnit, fellBackToTokens: false }
  }
  if (targetUnit === 'tokens') {
    return { value: exactTokens, unit: 'tokens', fellBackToTokens: false }
  }
  const factor = UNIT_FACTORS[targetUnit]
  const divided = exactTokens / factor
  // 检验往返：divided 在 JS 字符串表示下转回整数 Token 必须完全相等，且小数位不过长
  const str = divided.toString()
  const roundTrip = parseTokensInput(divided, targetUnit, '')
  const decPart = str.includes('.') ? str.split('.')[1] : ''
  const isClean = !str.includes('e') && !str.includes('E') && decPart.length <= 7
  if (roundTrip.tokens === exactTokens && isClean) {
    return { value: divided, unit: targetUnit, fellBackToTokens: false }
  }
  return { value: exactTokens, unit: 'tokens', fellBackToTokens: true }
}

/** 校验上下文窗口与最大输出长度关系（与后端 validate_model_capacity 对齐）。 */
export function validateCapacityPair(
  maxContext: number | null,
  maxTokens: number | null,
  independentOutputLimit = false,
): string {
  if (maxContext === null || !Number.isInteger(maxContext) || maxContext <= 0) {
    return tr('请填写有效的「上下文窗口」（正整数 Token）')
  }
  if (maxContext > MAX_TOKEN_LIMIT) {
    return `${tr('「上下文窗口」超出上限（最大 ')}${MAX_TOKEN_LIMIT.toLocaleString()} Tokens）`
  }
  if (maxTokens === null || !Number.isInteger(maxTokens) || maxTokens <= 0) {
    return tr('请填写有效的「最大输出长度」（正整数 Token）')
  }
  if (maxTokens > MAX_TOKEN_LIMIT) {
    return `${tr('「最大输出长度」超出上限（最大 ')}${MAX_TOKEN_LIMIT.toLocaleString()} Tokens）`
  }
  if (independentOutputLimit) {
    if (maxContext < MIN_SHARED_REQUEST_HEADROOM) {
      return `${tr('「上下文窗口」至少需要 ')}${MIN_SHARED_REQUEST_HEADROOM}${tr(' Tokens 以容纳最小请求')}`
    }
    return ''
  }
  if (maxTokens >= maxContext) {
    return tr('「最大输出长度」必须小于「上下文窗口」')
  }
  if (maxContext - maxTokens < MIN_SHARED_REQUEST_HEADROOM) {
    return `${tr('「上下文窗口」减去「最大输出长度」至少需保留 ')}${MIN_SHARED_REQUEST_HEADROOM}${tr(' Tokens 以容纳最小请求')}`
  }
  return ''
}

export function formatTokensBrief(tokens: number | null | undefined): string {
  if (tokens == null || tokens <= 0) return tr('未设置')
  if (tokens % UNIT_FACTORS.M === 0) return `${tokens / UNIT_FACTORS.M}M`
  if (tokens % UNIT_FACTORS.K === 0) return `${tokens / UNIT_FACTORS.K}K`
  return `${tokens.toLocaleString()} Tokens`
}
