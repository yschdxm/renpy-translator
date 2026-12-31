<script setup lang="ts">
import { useWorkspaceVisible } from '../composables/useWorkspaceVisible'
import { computed, nextTick, onActivated, onDeactivated, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { NButton, NEmpty, NSelect, NSwitch, NText } from 'naive-ui'
import { api } from '../api/client'
import { tr } from '../i18n'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import LogSettings from '../components/LogSettings.vue'
import EventTimeline from '../components/EventTimeline.vue'
import ListSearch from '../components/ListSearch.vue'
import Pager from '../components/Pager.vue'

type EventId = string | number
interface LogEntry { id?: EventId; ts?: string; time: string; level: string; panel: string; message: string }
interface LogHistory { more?: boolean; entries: LogEntry[]; cursor: string; reset: boolean; retention_days: number }
interface Row extends LogEntry { id: EventId }
const entries = shallowRef<Row[]>([])
const retentionDays = ref(30)
const level = ref<string | null>(null)
const panel = ref<string | null>(null)
const query = ref('')
const page = ref(1)
const pageSize = ref(50)
const selectedId = ref<EventId>()
const following = ref(true)
const loading = ref(false)
const failed = ref(false)
const settings = ref(false)
const list = ref<HTMLElement>()
const pageContent = ref<HTMLElement>()
const levels = computed(() => [...new Set(['ERROR', 'WARNING', 'INFO', ...entries.value.map(e => e.level)])]
  .map(value => ({ label: value, value })))
const panels = computed(() => {
  const names = new Set(entries.value.map(e => e.panel))
  if (panel.value !== null) names.add(panel.value)
  return [...names].sort().map(value => ({ label: value || tr('通用'), value }))
})
const filtered = computed(() => {
  const search = query.value.trim().toLowerCase()
  return entries.value.filter(row => (!level.value || row.level === level.value)
    && (panel.value === null || row.panel === panel.value)
    && (!search || [row.message, row.panel, row.level, row.ts || row.time].some(s => s.toLowerCase().includes(search))))
})
const events = computed(() => filtered.value.map(row => ({
  id: row.id, ts: row.ts || row.time, ok: !['ERROR', 'CRITICAL'].includes(row.level),
  label: [row.level, row.panel || tr('通用'), row.message.slice(0, 120)].join(' · '),
})))
const newest = computed(() => [...filtered.value].reverse())
const selected = computed(() => newest.value.find(row => row.id === selectedId.value))
const visible = computed(() => newest.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))

function dayKey(row: LogEntry) {
  const s = row.ts?.trim()
  return s && /^\d{4}-\d{2}-\d{2}/.test(s) ? s.slice(0, 10) : ''
}
const multiDay = computed(() => {
  const days = new Set<string>()
  for (const row of entries.value) {
    const day = dayKey(row)
    if (day) days.add(day)
    if (days.size > 1) return true
  }
  return false
})
function formatRowTime(row: LogEntry) {
  const ts = row.ts
  if (!ts) return row.time
  const time = ts.slice(11, 23) || row.time
  if (multiDay.value && /^\d{4}-\d{2}-\d{2}/.test(ts)) return `${ts.slice(0, 10)} ${time}`
  return time
}

// 仅旧服务端缺少 ID 时按相邻快照匹配，临时键与服务端的 UUID 分开。
let serial = 0
function signature(e: LogEntry) {
  return JSON.stringify([e.ts || e.time, e.level, e.panel, e.message])
}
function normalize(row: LogEntry, legacyIds?: Map<string, string[]>): Row {
  return {
    ...row,
    id: row.id ?? legacyIds?.get(signature(row))?.shift() ?? 'legacy:' + ++serial,
  }
}
function accept(data: LogHistory) {
  retentionDays.value = data.retention_days
  cursor = data.cursor
  const incoming = data.entries
  if (data.reset) {
    const ids = new Map<string, string[]>()
    if (incoming.some(row => row.id == null)) {
      for (const row of entries.value) {
        if (typeof row.id !== 'string' || !row.id.startsWith('legacy:')) continue
        const key = signature(row)
        if (!ids.has(key)) ids.set(key, [])
        ids.get(key)!.push(row.id)
      }
    }
    const seen = new Set<EventId>()
    const rows: Row[] = []
    for (const raw of incoming) {
      const row = normalize(raw, ids)
      if (seen.has(row.id)) continue
      seen.add(row.id)
      rows.push(row)
    }
    if (rows.length === entries.value.length && rows.every((row, i) => row.id === entries.value[i].id)) return
    entries.value = rows
  } else {
    if (!incoming.length) return
    const existing = new Set(entries.value.map(row => row.id))
    const added: Row[] = []
    for (const raw of incoming) {
      const row = normalize(raw)
      if (existing.has(row.id)) continue
      existing.add(row.id)
      added.push(row)
    }
    if (!added.length) return
    entries.value = [...entries.value, ...added]
  }
  const index = following.value || selectedId.value == null ? 0 : newest.value.findIndex(row => row.id === selectedId.value)
  if (index < 0 && newest.value.length) {
    // 暂停查看时保留期裁剪淘汰了原记录，不能把相同文案的新行当作原记录。
    page.value = 1
    return
  }
  selectIndex(Math.max(0, index))
}
function selectIndex(index: number) {
  selectedId.value = newest.value[index]?.id
  page.value = Math.floor(index / pageSize.value) + 1
}
function top() {
  const body = pageContent.value?.parentElement
  if (body) body.scrollTop = 0
}
watch([query, level, panel], () => {
  selectIndex(0)
  top()
})
function choose(id: string | number) {
  const index = newest.value.findIndex(row => row.id === id)
  if (index < 0) return
  follow(false)
  selectIndex(index)
  void nextTick(() => list.value?.querySelector('[aria-pressed="true"]')?.scrollIntoView?.({ block: 'nearest' }))
}
function changePage(value: number) {
  follow(false)
  selectIndex((value - 1) * pageSize.value)
  top()
}
function resize(value: number) {
  pageSize.value = value
  selectIndex(Math.max(0, newest.value.findIndex(row => row.id === selectedId.value)))
  top()
}

let cursor = ''
let pending: AbortController | undefined
let timer: number | undefined
async function refresh(force = false) {
  if (pending) {
    if (!force) return
    pending.abort()
    pending = undefined
  }
  if (force) cursor = ''
  const controller = new AbortController()
  pending = controller
  loading.value = true
  try {
    while (true) {
      const url = cursor ? '/api/logs/history?cursor=' + encodeURIComponent(cursor) : '/api/logs/history'
      const data = await api.get<LogHistory>(url, controller.signal)
      if (pending !== controller) return
      accept(data)
      if (!data.more) break
    }
    failed.value = false
  } catch {
    if (pending === controller) failed.value = true
  } finally {
    if (pending === controller) {
      pending = undefined
      loading.value = false
    }
  }
}
function stop() {
  window.clearInterval(timer)
  timer = undefined
  pending?.abort()
  pending = undefined
  loading.value = false
}
const workspaceVisible = useWorkspaceVisible()
const active = ref(true)
watch(workspaceVisible, visible => { if (visible && active.value) start(); else stop() })
function start() {
  if (!workspaceVisible.value || timer !== undefined) return
  void refresh()
  if (following.value) timer = window.setInterval(() => refresh(), 3000)
}
function follow(value: boolean) {
  following.value = value
  stop()
  if (value) {
    selectIndex(0)
    top()
    start()
  }
}
onMounted(start)
onActivated(() => { active.value = true; start() })
onDeactivated(() => { active.value = false; stop() })
onUnmounted(stop)
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title><page-header :title="tr('应用日志')" help-section="14" /></template>
        <template #actions>
          <n-switch size="small" :value="following" :aria-label="tr('跟随最新日志')" @update:value="follow" />
          <span>{{ tr('跟随最新日志') }}</span>
          <n-button size="small" :aria-label="tr('日志设置')" :aria-expanded="settings"
                    @click="settings = !settings; top()">{{ tr('日志设置') }}</n-button>
        </template>
        <template #meta>
          <span>{{ tr('日志保留天数') }}：{{ retentionDays }} {{ tr('天') }}</span>
          <span>{{ filtered.length }} / {{ entries.length }}</span>
          <n-text v-if="failed" type="error" role="alert">{{ tr('日志加载失败') }}</n-text>
        </template>
        <template #refresh><page-refresh :loading="loading" @refresh="refresh" /></template>
      </page-toolbar>
      <div class="page-filters">
        <list-search v-model:value="query" :placeholder="tr('搜索日志')" />
        <n-select v-model:value="level" clearable size="small" :options="levels" :placeholder="tr('全部级别')"
                  :virtual-scroll="false" :aria-label="tr('日志级别')" style="width: 150px" />
        <n-select v-model:value="panel" clearable filterable size="small" :options="panels" :placeholder="tr('全部模块')"
                  :virtual-scroll="panels.length > 50" :aria-label="tr('模块')" style="width: 180px" />
        <n-button size="small" :disabled="!query && !level && panel === null"
                  @click="query = ''; level = panel = null">{{ tr('重置') }}</n-button>
      </div>
    </template>
    <div ref="pageContent" class="log-content">
      <div v-if="settings" class="settings"><log-settings @changed="refresh(true)" /></div>
      <n-text depth="3" class="rt-fs12">{{ tr('在「应用日志」中搜索保留期内的日志，按级别和模块筛选。点时间线或列表中的事件查看详情。开启「跟随最新日志」可自动刷新。') }}</n-text>
      <event-timeline :events="events" :selected="selectedId" @select="choose" />
      <div v-if="visible.length" class="log-grid">
        <div ref="list" class="log-list">
          <button v-for="row in visible" :key="row.id" class="log-row" type="button"
                  :aria-pressed="row.id === selectedId" @click="choose(row.id)">
            <time class="rt-mono rt-t3" :datetime="row.ts || row.time" :title="row.ts">{{ formatRowTime(row) }}</time>
            <strong :class="'level-' + row.level">{{ row.level }}</strong>
            <span class="rt-truncate rt-t2" :title="row.panel">{{ row.panel || tr('通用') }}</span>
            <span class="rt-truncate" dir="auto">{{ row.message }}</span>
          </button>
        </div>
        <aside v-if="selected" class="log-detail">
          <strong>{{ tr('日志详情') }}</strong>
          <div class="rt-fs12 rt-t2">
            <time class="rt-mono" :datetime="selected.ts || selected.time">{{ selected.ts || selected.time }}</time> ·
            <strong :class="'level-' + selected.level">{{ selected.level }}</strong> ·
            {{ selected.panel || tr('通用') }}
          </div>
          <div class="rt-prewrap" dir="auto">{{ selected.message }}</div>
        </aside>
        <aside v-else class="log-detail" role="status">{{ tr('日志详情') }} · {{ tr('已过期') }}</aside>
      </div>
      <n-empty v-else-if="!failed" :description="entries.length ? tr('没有匹配的日志') : loading ? tr('正在加载') : tr('暂无日志')" />
    </div>
    <template #foot>
      <pager :page="page" :page-size="pageSize" :item-count="filtered.length"
             @update:page="changePage" @update:page-size="resize" />
    </template>
  </page-shell>
</template>

<style scoped>
.log-content { display: grid; gap: var(--rt-space-3); grid-template-columns: minmax(0, 1fr); container-type: inline-size; }
.log-grid { display: grid; gap: var(--rt-space-3); grid-template-columns: minmax(0, 3fr) minmax(240px, 2fr); align-items: start; }
.log-list, .log-detail, .settings { border: 1px solid var(--rt-border); border-radius: var(--rt-radius-md); }
.settings { padding-inline: var(--rt-space-3); }
.log-detail {
  position: sticky; top: 0; background: var(--rt-surface1); padding: var(--rt-space-3);
  display: grid; gap: var(--rt-space-2); overflow-wrap: anywhere;
}
.log-row {
  display: grid; gap: var(--rt-space-2); align-items: center; grid-template-columns: auto 8ch minmax(0, 22%) minmax(0, 1fr);
  width: 100%; cursor: pointer; border: 0; background: transparent; text-align: start;
  font: inherit; font-size: var(--rt-fs-sm); color: var(--rt-text1); padding: var(--rt-space-2);
}
.log-row + .log-row { border-block-start: 1px solid var(--rt-border); }
.log-row:hover { background: var(--rt-surface3); }
.log-row[aria-pressed="true"] { background: var(--rt-surfaceActive); box-shadow: inset 3px 0 var(--rt-primary); }
.level-ERROR, .level-CRITICAL { color: var(--rt-error); }
.level-WARNING { color: var(--rt-warning); }
.level-INFO { color: var(--rt-info); }
@container (max-width: 720px) {
  .log-grid { grid-template-columns: minmax(0, 1fr); }
  .log-detail { grid-row: 1; max-block-size: 25vh; overflow: auto; }
  .log-row { grid-template-columns: auto auto minmax(0, 1fr); scroll-margin-block-start: 25vh; }
  .log-row > :last-child { grid-column: 1 / -1; }
}
</style>
