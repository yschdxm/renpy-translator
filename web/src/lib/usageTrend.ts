import { tr } from '../i18n'
import { formatNumber, money, type BucketUnit, type Metrics, type UsageBucket } from './usage'

export const metrics = { tokens: 'Token', input: '输入', output: '输出', cache_read: '缓存读取', count: '请求次数' }
export type TrendMetric = keyof typeof metrics | `cost:${string}`
export type TrendGroup = 'model' | 'token' | 'project'
type Reading = number | string | null
interface Stack {
  id: string
  name: string
  values: Reading[]
}

const lengths = { hour: 13, day: 10, month: 7, year: 4 }
export function calendar(series: UsageBucket[], bucket: BucketUnit, start: string, end: string) {
  const length = lengths[bucket]
  const rows = new Map<string, UsageBucket | undefined>()
  for (const row of series) {
    const time = row.bucket.replace(' ', 'T')
    // 历史日汇总没有小时信息，禁止把它放在零点。
    if (bucket === 'hour' ? time.length < length : time.length !== length) continue
    rows.set(time.slice(0, length), row)
  }
  // UTC 只用于递增日历标签，避免夏令时跳时。过长范围只显示有记录的时段。
  const cursor = new Date(start.slice(0, length))
  const last = end.slice(0, length) + (bucket === 'hour' ? 'T23' : '')
  const gaps: string[] = []
  for (let i = 0; rows.size && i <= 744 && Number.isFinite(cursor.getTime()); i++) {
    const key = cursor.toISOString().slice(0, length)
    if (key > last) {
      for (const gap of gaps) rows.set(gap, undefined)
      break
    }
    if (!rows.has(key)) gaps.push(key)
    if (bucket === 'year') cursor.setUTCFullYear(cursor.getUTCFullYear() + 1)
    else if (bucket === 'month') cursor.setUTCMonth(cursor.getUTCMonth() + 1)
    else cursor.setUTCHours(cursor.getUTCHours() + (bucket === 'day' ? 24 : 1))
  }
  return [...rows.keys()].sort().map(time => {
    const date = length <= 7 || start.slice(0, 4) !== end.slice(0, 4) ? time : time.slice(5)
    const label = bucket === 'hour' ? (start === end ? time.slice(11) : date.replace('T', ' ')) + ':00' : date
    return { time, label, row: rows.get(time) }
  })
}

export function reading(row: Metrics, metric: TrendMetric): Reading {
  return metric.startsWith('cost:') ? row.costs[metric.slice(5)] ?? null : row[metric as keyof typeof metrics]
}
export function display(value: Reading, currency: string) {
  if (value == null) return tr('未知')
  return typeof value === 'string' ? money(currency, value) : formatNumber(value)
}

export function stacks(points: ReturnType<typeof calendar>, metric: TrendMetric, group: TrendGroup, label: string) {
  const items = new Map<string, Stack>()
  function put(index: number, id: string, name: string, value: Reading) {
    if (!items.has(id)) items.set(id, { id, name, values: Array(points.length).fill(null) })
    items.get(id)!.values[index] = value
  }
  points.forEach(({ row }, i) => {
    if (!row) return
    if (group === 'token' && (metric === 'tokens' || metric === 'input')) {
      const { input, cache_read: read, cache_write: write } = row
      // 优先用每条请求归一化后的普通输入。旧接口只在分项完整时回推。
      const cached = (read ?? 0) + (write ?? 0)
      const valid = input != null && cached <= input
      const ordinary = row.uncached !== undefined ? row.uncached
        : valid && read != null && write != null && row.cache_measured === row.count ? input - cached : null
      const known = valid && ordinary != null && ordinary + cached <= input ? ordinary : null
      put(i, 'input', tr('普通输入'), known)
      put(i, 'cache_read', tr('缓存读取'), valid ? read : null)
      put(i, 'cache_write', tr('缓存写入'), valid ? write : null)
      if (metric === 'tokens') put(i, 'output', tr('输出'), row.output)
      const remainder = (input ?? 0) - (valid ? cached : 0) - (known ?? 0)
      if (remainder > 0) put(i, 'remainder', tr('未细分输入'), remainder)
      return
    }
    const groups = group === 'model' ? row.models : group === 'project' ? row.projects : undefined
    if (groups?.length) {
      for (const item of groups) {
        const builtin = group === 'project' && (item.key === 'none' || item.key === 'legacy')
        const name = builtin ? tr(item.label) : item.label
        put(i, group + ':' + item.key, name || tr('未知'), reading(item, metric))
      }
    } else {
      // 旧版汇总和不能按 Token 类型拆分的指标只绘制一次总量。
      put(i, 'total:' + metric, label, reading(row, metric))
    }
  })
  return [...items.values()]
}
