<script setup lang="ts">
import { tr } from '../i18n'
import { computed, ref } from 'vue'
import { taskLabel } from '../lib/taskLabel'
import { formatNumber, localTime, money, type UsageRequest, type SortBy } from '../lib/usage'

defineProps<{ rows: UsageRequest[], active?: number, sort: SortBy, order: 'asc' | 'desc' }>()
const emit = defineEmits<{ sort: [key: SortBy], select: [id: string | number] }>()
const columns = {
  time: '时间', project: '项目', provider: '供应商', model: '模型', cost: '费用', input: '输入', output: '输出',
  cache_read: '缓存读取', duration_ms: '耗时', ok: '状态', task: '任务', config: '配置',
  cache_write: '缓存写入', ttfb_ms: '首次有效响应', first_text_ms: '可见首字',
  speed: '端到端平均速度 (Token/s)', status: '状态码', attempt: '尝试序号',
}
type Column = keyof typeof columns
const keys = Object.keys(columns) as Column[]
const selected = ref<Column[]>(keys.slice(0, 11))
const visible = computed(() => keys.filter(key => selected.value.includes(key)))
const custom = ref(false)
function sortable(key: Column): key is SortBy {
  return ['time', 'cost', 'input', 'output', 'duration_ms'].includes(key)
}
function value(row: UsageRequest, key: Column) {
  if (key === 'cost') return money(row.currency, row.cost)
  if (key === 'time') return localTime(row.ts)
  if (key === 'project' && (row.project_id === 'legacy' || row.project_id === 'none')) return tr(row.project || '未知')
  if (key === 'task') return taskLabel(row.task)
  if (key === 'ok') return row.ok ? tr('成功') : tr('失败')
  if (key === 'speed' && !row.duration_ms) return '—'
  const raw = row[key]
  if (typeof raw !== 'number') return raw || '—'
  if (key.endsWith('_ms')) return formatNumber(raw) + ' ms'
  return formatNumber(raw)
}
</script>

<template>
  <details class="columns" @keydown.esc="($event.currentTarget as HTMLDetailsElement).open = false">
    <summary>{{ tr('显示列') }}</summary>
    <div>
      <label v-for="key in keys" :key="key">
        <input v-model="selected" type="checkbox" :value="key" :disabled="key === 'time'" @change="custom = true" />
        {{ tr(columns[key]) }}
      </label>
    </div>
  </details>
  <div v-if="rows.length" class="usage-scroll">
    <table :aria-label="tr('请求日志')" class="usage-requests" :class="{ custom }">
      <thead>
        <tr>
          <th v-for="key in visible" :key="key" :class="key"
              :aria-sort="sort === key ? (order === 'asc' ? 'ascending' : 'descending') : undefined">
            <button v-if="sortable(key)" type="button" @click="emit('sort', key)">
              {{ tr(columns[key]) }} {{ sort !== key ? '↕' : order === 'asc' ? '↑' : '↓' }}
            </button>
            <template v-else>{{ tr(columns[key]) }}</template>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.id ?? row.ts" :class="[row.ok ? 'success' : 'failed', { inspectable: row.id }]"
            :aria-selected="active === row.id" @click="row.id && emit('select', row.id)">
          <td v-for="key in visible" :key="key" :class="key" :title="value(row, key)">
            <button v-if="key === 'time' && row.id" type="button" class="rt-primary"
                    :aria-label="tr('查看诊断 ') + localTime(row.ts)"
                    @click.stop="emit('select', row.id)">
              {{ localTime(row.ts).slice(5) }}
            </button>
            <template v-else>{{ value(row, key) }}</template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.columns { color: var(--rt-text2); }
summary { cursor: pointer; width: fit-content; margin-inline-start: auto; }
.columns div { display: flex; flex-wrap: wrap; gap: var(--rt-space-2); padding: var(--rt-space-2) 0; }
.columns label { display: flex; align-items: center; }
.inspectable { cursor: pointer; }
tr[aria-selected=true] { background: var(--rt-primaryBg); }
.success .ok { color: var(--rt-success); }
.failed .ok { color: var(--rt-error); }
td.ok::before { content: '●'; margin-inline-end: var(--rt-space-1); font-size: 0.75em; }
th button:hover, th[aria-sort] { color: var(--rt-primary); }
.time, .model, .provider, .project, .task, .config { text-align: start; }
@container usage (max-width: 960px) {
  table:not(.custom) :is(.duration_ms, .cache_read) { display: none; }
}
@container usage (max-width: 750px) {
  table:not(.custom) :is(.provider, .project) { display: none; }
}
</style>
