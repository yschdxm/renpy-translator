import { computed, nextTick, onBeforeUnmount, onDeactivated, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client'
import { dateRange, type BucketUnit, type UsageReport, type GroupBy, type SortBy, type UsageGroup } from '../lib/usage'
import { usePageScroll } from './usePageScroll'

const defaults = () => ({
  ...dateRange(1), days: 1, bucket: 'hour' as BucketUnit, hour: '',
  provider: '', model: '', project: '', task: '', status: '', config: '',
})
export const size = 20
export function useUsageReport() {
  const route = useRoute()
  const filters = reactive(defaults())
  const page = ref(1)
  const tab = ref<GroupBy | 'requests'>('requests')
  const sort = ref<SortBy>('time')
  const order = ref<'asc' | 'desc'>('desc')
  const report = shallowRef<UsageReport>()
  // 编辑中的筛选条件不能用于解释上一次成功返回的时间序列。
  const shownRange = ref({ start: filters.start, end: filters.end, bucket: filters.bucket })
  const options = shallowRef<UsageReport['filters']>({ projects: [], providers: [], models: [], tasks: [] })
  const history = ref<ReturnType<typeof defaults>[]>([])
  const loading = ref(false)
  const error = ref('')
  const valid = computed(() => !!filters.start && !!filters.end && filters.start <= filters.end
    && (!filters.status || /^(success|error|[1-5]\d\d)$/.test(filters.status)))
  const group = computed(() => tab.value === 'requests' ? 'provider' : tab.value)
  const count = computed(() => tab.value === 'requests' ? report.value?.total : report.value?.groups.length)
  const offset = computed(() => (page.value - 1) * size)
  const ranked = computed(() => [...(report.value?.groups || [])].sort((a, b) => (b.tokens ?? -1) - (a.tokens ?? -1)))
  const groups = computed(() => ranked.value.slice(offset.value, offset.value + size))
  const projects = reactive(new Map<string, string>())

  function range(days: number) {
    filters.days = days
    if (days) Object.assign(filters, dateRange(days))
    setBucket()
  }
  function setBucket() {
    filters.bucket = filters.days === 1825 ? 'year' : filters.days === 365 ? 'month'
      : filters.start === filters.end ? 'hour' : 'day'
    filters.hour = ''
  }
  function switchBucket(unit: BucketUnit) {
    if (filters.days && (unit === 'month' || unit === 'year')) {
      range(unit === 'month' ? 365 : 1825)
      return
    }
    filters.bucket = unit
    filters.hour = ''
  }
  function drill(patch: Partial<typeof filters>) {
    history.value.push({ ...filters })
    Object.assign(filters, patch)
    tab.value = 'requests'
    page.value = 1
  }
  function pickTime(time: string) {
    if (/^\d{4}$/.test(time)) {
      drill({ days: 0, start: time + '-01-01', end: time + '-12-31', bucket: 'month', hour: '' })
      return
    }
    if (/^\d{4}-(0[1-9]|1[0-2])$/.test(time)) {
      const start = time + '-01'
      const last = new Date(start)
      last.setUTCMonth(last.getUTCMonth() + 1, 0)
      drill({ days: 0, start, end: last.toISOString().slice(0, 10), bucket: 'day', hour: '' })
      return
    }
    const date = time.slice(0, 10)
    drill({ days: 0, start: date, end: date, bucket: 'hour', hour: time.slice(11, 13) })
  }
  function pickGroup(row: UsageGroup, config?: string) {
    if (group.value === 'model') {
      const prefix = options.value.providers.find(p => row.key.startsWith(p + '/'))
      drill({ model: prefix ? row.key.slice(prefix.length + 1) : row.key, provider: prefix || filters.provider })
    } else if (group.value === 'project') {
      projects.set(row.key, row.label)
      drill({ project: row.key })
    } else drill({ provider: row.key, config: config ?? filters.config })
  }
  function reset() {
    history.value = []
    Object.assign(filters, defaults())
    tab.value = 'requests'
    sort.value = 'time'
    order.value = 'desc'
    page.value = 1
  }
  function sortBy(key: SortBy) {
    order.value = sort.value === key && order.value === 'desc' ? 'asc' : 'desc'
    sort.value = key
  }
  let previousTask = ''
  function applyTask() {
    if (route.path !== '/usage') return
    const next = typeof route.query.task === 'string' ? route.query.task : ''
    if (previousTask !== next) {
      previousTask = next
      filters.task = next
      history.value = []
    }
  }
  watch(() => route.path === '/usage' && route.query.task, applyTask, { immediate: true })
  watch([filters, tab, sort, order], () => { page.value = 1 }, { flush: 'sync' })
  const url = computed(() => {
    const query = new URLSearchParams()
    for (const [key, value] of Object.entries(filters)) {
      if (key !== 'days' && value) query.set(key, String(value))
    }
    query.set('group', group.value)
    query.set('page', String(tab.value === 'requests' ? page.value : 1))
    query.set('size', String(size))
    query.set('sort', sort.value)
    query.set('order', order.value)
    return query.toString()
  })
  let controller: AbortController | undefined
  let pending: Promise<void> | undefined
  function stop() {
    controller?.abort()
    loading.value = false
  }
  async function load() {
    stop()
    error.value = ''
    if (!valid.value) return
    controller = new AbortController()
    const { signal } = controller
    const query = url.value
    const { start, end, bucket } = filters
    loading.value = true
    try {
      const result = await api.get<UsageReport>('/api/usage/report?' + query, signal)
      if (signal.aborted || query !== url.value) return
      shownRange.value = { start, end, bucket: result.bucket ?? bucket }
      report.value = result
      options.value = result.filters
      if (page.value > 1 && offset.value >= (count.value || 0)) page.value = 1
    } catch (e) {
      if (!signal.aborted && query === url.value) error.value = String(e)
    } finally {
      if (!signal.aborted) loading.value = false
    }
  }
  watch(url, () => { pending = load() }, { immediate: true })
  async function refresh() {
    const before = url.value
    applyTask()
    if (filters.days) Object.assign(filters, dateRange(filters.days))
    await nextTick()
    if (url.value !== before || loading.value) return pending
    return load()
  }
  function reloadAfterWrite() {
    // 写入之前发起的查询不能在清空详情或覆盖价格之后重新发布旧快照。
    stop()
    return refresh()
  }
  usePageScroll(refresh)
  onDeactivated(stop)
  onBeforeUnmount(stop)
  return { report, filters, page, count, groups, projects, options, tab, sort, order, loading, error, valid,
    range, setBucket, shownRange, switchBucket, pickTime, pickGroup, reset, sortBy, refresh, reloadAfterWrite, history }
}
