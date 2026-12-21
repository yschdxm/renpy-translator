/** 活动任务以终态为准，避免将 99.6% 四舍五入成完成。 */
export function fraction(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value)
    ? Math.min(1, Math.max(0, value)) : 0
}

export function percent(value: number, processing = false): number {
  const n = fraction(value)
  if (!processing && n === 1) return 100
  return Math.min(99, Math.round(n * 100))
}

export function activeProgress(value: number): string {
  return percent(value, true) + '%'
}
