type Amount = number | null
export interface Metrics {
  count: Amount
  failed: Amount
  retries?: Amount
  logical?: Amount
  input: Amount
  output: Amount
  tokens: Amount
  uncached?: Amount
  cache_read: Amount
  cache_write: Amount
  cache_rate: Amount
  measured: Amount
  cache_measured: Amount
  priced: Amount
  costs: Record<string, string>
}

export type BucketUnit = 'hour' | 'day' | 'month' | 'year'
export type UsageBucket = Metrics & { bucket: string, models?: UsageGroup[], projects?: UsageGroup[] }
export type UsageGroup = Metrics & { key: string, label: string, configs?: UsageGroup[] }
export type GroupBy = 'provider' | 'model' | 'project'
export type SortBy = 'time' | 'cost' | 'input' | 'output' | 'duration_ms'
export interface UsageRequest {
  id: number | string | null
  ts: string
  project: string | null
  project_id?: string
  provider: string
  model: string
  task: string
  config: string | null
  status: Amount
  ok: boolean
  input: Amount
  output: Amount
  cache_read: Amount
  cache_write: Amount
  cost: string | null
  currency: string | null
  duration_ms: Amount
  ttfb_ms: Amount
  first_text_ms: Amount
  speed: Amount
  attempt: Amount
}

export interface UsageReport {
  bucket?: BucketUnit
  timeline?: Pick<UsageRequest, 'id' | 'ts' | 'duration_ms' | 'ok' | 'model' | 'task'>[]
  warning?: string
  summary: Metrics
  series: UsageBucket[]
  groups: UsageGroup[]
  requests: UsageRequest[]
  total: number
  missing_hours?: number
  missing_prices?: Partial<Record<keyof typeof units, number>>
  filters: Record<'providers' | 'models' | 'projects' | 'tasks', string[]>
}

export const units = { input: '普通输入', output: '输出', cache_read: '缓存读取', cache_write: '缓存写入' }
export interface PricePeriod extends Record<keyof typeof units, string | null> {
  start: string
  end: string
}
export interface Price extends Record<keyof typeof units, string | null> {
  config: string
  model: string
  currency: string
  version: number
  effective_at?: string
  periods?: PricePeriod[]
  utc_offset?: number | null
}

import { uiLocale } from '../i18n'
import { computed } from 'vue'
const numbers = computed(() => new Intl.NumberFormat(uiLocale.value, { maximumFractionDigits: 2 }))
export const formatNumber = (n: Amount) => n == null ? '—' : numbers.value.format(n)
export const percent = (n: Amount) => n == null ? '—' : (n * 100).toFixed(1) + '%'
export function money(code: string | null, value: string | null) {
  if (!code || value == null) return '—'
  // 交易金额保留服务端十进制字符串，不让极小的已知费用显示成免费。
  const [whole, fraction = ''] = value.split('.')
  return (code === 'CNY' ? '¥' : code) + ' ' + whole + '.' + fraction.replace(/0+$/, '').padEnd(2, '0')
}
export function costs(row: Metrics) {
  const amounts = Object.entries(row.costs).map(([code, value]) => money(code, value))
  return amounts.length ? amounts : ['—']
}

const pad = (n: number) => String(n).padStart(2, '0')
export function localDate(date: Date) {
  return [date.getFullYear(), pad(date.getMonth() + 1), pad(date.getDate())].join('-')
}
export function localTime(ts: string) {
  const date = new Date(ts)
  return Number.isNaN(date.getTime()) ? ts : localDate(date) + ' ' + date.toTimeString().slice(0, 8)
}
export function dateRange(days: number) {
  const date = new Date()
  if (days === -1) date.setDate(date.getDate() - 1)
  const end = localDate(date)
  if (days > 1) date.setDate(date.getDate() - days + 1)
  return { start: localDate(date), end }
}
