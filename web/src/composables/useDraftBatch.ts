import { computed, ref, shallowReactive, watch, type Ref } from 'vue'
import { pageSelection } from '../lib/pageSelection'

// 选区绑定本次加载的行对象。相同的数字 ID 在不同翻译层、参考来源下可能代表不同条目。
export function useDraftBatch<Row extends object>(options: {
  filtered: () => Row[]
  shown: () => Row[]
  eligible: (row: Row) => boolean
  enabled: () => boolean
  model: Ref<string>
  busy: Ref<boolean>
  loading: Ref<boolean>
  epoch: () => number
  valid: (token: number) => boolean
  label: (row: Row) => string
  request: (row: Row, model: string) => Promise<{ draft: string }>
  receive: (row: Row, draft: string) => void
  failed: (row: Row, error: unknown) => void
}) {
  const selected = shallowReactive(new Set<Row>())
  const progress = ref('')
  const stopping = ref(false)
  const available = computed(() => options.filtered().filter(options.eligible))
  const page = computed(() => options.shown().filter(options.eligible))
  const pageState = computed(() => pageSelection(page.value, r => selected.has(r)))
  const chosen = computed(() => available.value.filter(r => selected.has(r)))
  const disabled = () => options.busy.value || options.loading.value || !options.model.value || !options.enabled()
  function select(row: Row, value: boolean) {
    if (!value) selected.delete(row)
    else if (!disabled() && options.eligible(row)) selected.add(row)
  }
  function clear() { selected.clear() }
  function togglePage(value: boolean) {
    if (!disabled()) for (const row of page.value) select(row, value)
  }
  function selectFiltered() {
    if (disabled()) return
    clear()
    for (const row of available.value) selected.add(row)
  }
  watch([options.model, options.enabled], clear, { flush: 'sync' })

  async function suggest(snapshot: Row[], model: string) {
    const token = options.epoch()
    if (!options.valid(token) || disabled() || !snapshot.length || model !== options.model.value) return
    options.busy.value = true
    stopping.value = false
    try {
      for (const [index, row] of snapshot.entries()) {
        if (stopping.value || !options.valid(token) || !options.enabled() || model !== options.model.value
            || !options.eligible(row) || !selected.has(row)) break
        progress.value = (index + 1) + '/' + snapshot.length
        selected.delete(row)
        try {
          const result = await options.request(row, model)
          if (!options.valid(token) || !options.eligible(row)) break
          options.receive(row, result.draft)
        } catch (error) {
          if (options.valid(token)) options.failed(row, error)
          break
        }
      }
    } finally {
      if (options.valid(token)) {
        options.busy.value = stopping.value = false
        progress.value = ''
      }
    }
  }

  const controls = computed(() => {
    const snapshot = chosen.value
    const model = options.model.value
    return {
      page: pageState.value, total: available.value.length, disabled: disabled(),
      labels: snapshot.map(options.label), progress: progress.value, stopping: stopping.value,
      togglePage, selectFiltered, clear, stop: () => { stopping.value = true },
      confirm: () => {
        if (chosen.value === snapshot) return suggest(snapshot, model)
      },
    }
  })
  return { selected, select, clear, controls, progress, stopping }
}
