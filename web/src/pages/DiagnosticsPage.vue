<script setup lang="ts">
/** 诊断页：常开 AI 轨迹面板（事件记录表 / 时间概览 / 局部检查器）
 *
 * 轨迹形态参照 deepseek-harness 的 ui-trajectory（Trajectory 视图）：
 * Overview 条按真实开始时间/耗时投影调用；选中行打开检查器看
 * token 用量、耗时、请求/响应；消息按 role 展示，JSON 可切原始视图。
 * 跟随尾部：跑批期间自动刷到最新并选中最新一条，手动选中旧记录后暂停跟随。
 */
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  NButton, NEmpty, NSelect, NSpace, NSwitch, NTag, NText, NTooltip,
  useMessage, useDialog,
} from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
import { api, toastError } from '../api/client'
import { renderIcon } from '../components/icons'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import { usePageScroll } from '../composables/usePageScroll'

interface ApiLogEntry {
  id: number
  ts: string
  duration_ms: number | null
  ok: boolean
  attempt: number
  error: string
  task_type: string
  model: string
  usage: Record<string, number> | null
  tokens?: Record<'input' | 'output' | 'hit' | 'uncached' | 'write' | 'reasoning', number | null>
  request: {
    model?: string
    messages?: Array<Record<string, unknown>>
    tools?: unknown
    [k: string]: unknown
  }
  response: Record<string, unknown>
  meta?: {
    request_id?: string
    job_id?: string
    provider?: string
    send_id?: string
    batch_id?: string
    stage?: string
    batch_size?: number
    ttfb_ms?: number
    tool_rounds?: number
    retry_reason?: string
    finish_reason?: string
    streamed?: boolean
  }
}

const message = useMessage()
const entries = ref<ApiLogEntry[]>([])
const warning = ref('')
const dialog = useDialog()
interface Usage {
  day: string; provider: string; model: string; task_type: string
  calls: number; known: number; input_total: number | null; output_total: number | null
  written_total: number | null; uncached_total: number | null; reasoning_total: number | null
  cached_total: number | null; measurable_ratio: number | null
  cached: number; measured: number; failed: number; cache_known: number
}
const daily = ref<Usage[]>([])
const showDaily = ref(false)
async function loadUsage() {
  try {
    daily.value = await api.get<Usage[]>('/api/logs/usage?task_type=' + encodeURIComponent(taskFilter.value))
  } catch (e) { toastError(message, e) }
}
function clearDetails() {
  dialog.warning({
    maskClosable: false,
    title: '清空本地 AI 调用详情？', content: '请求与响应详情无法恢复。每日用量会保留，新请求仍会记录。',
    positiveText: '清空详情', negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await api.del('/api/logs/api')
        selectedId.value = 0
        entries.value = []
        await refresh()
      } catch (e) { toastError(message, e) }
    },
  })
}
let revision = 0
const loading = ref(false)
const selectedId = ref(0)
const follow = ref(true)
const taskFilter = ref('')
const rawRequest = ref(false)
const rawResponse = ref(false)
const wrapLines = ref(true)
let timer: number | null = null

const TASK_LABELS: Record<string, string> = {
  name: '人名翻译', name_analysis: '人物分析', ui: '字符串翻译',
  dialogue: '对话翻译', analysis: '分析', screener: '内嵌提取审查',
  name_review: '人名关联审查', name_advice: '人名建议', fragment: '片段审查', role: '角色审查',
  graph: '关系图谱', scene: '场景摘要', export_fix: '导出修复',
  style_guide: '风格指南', test: '连接测试',
}

const taskOptions = computed(() => [
  { label: '全部类型', value: '' },
  ...Object.entries(TASK_LABELS).map(([value, label]) => ({ label, value })),
])

const selected = ref<ApiLogEntry | null>(null)
watch(selectedId, async (id, _prev, cleanup) => {
  let stale = false
  cleanup(() => { stale = true })
  selected.value = null
  if (!id) return
  try {
    const detail = await api.get<ApiLogEntry>('/api/logs/api/' + id)
    if (!stale) selected.value = detail
  } catch (e) {
    if (!stale) toastError(message, e)
  }
})
const filtered = computed(() => taskFilter.value
  ? entries.value.filter((e) => e.task_type === taskFilter.value)
  : entries.value)

/** 列表倒序展示：最新在最上（后端按时间正序返回，翻页向更旧追加在尾部） */
const listRows = computed(() => [...filtered.value].reverse())

async function refresh(selectNewest = false) {
  if (loading.value && selectNewest) return
  const rev = ++revision
  loading.value = true
  try {
    const qs = new URLSearchParams({ limit: '200' })
    const cursor = selectNewest ? entries.value.at(-1)?.id : undefined
    if (cursor) qs.set('after_id', String(cursor))
    if (taskFilter.value) qs.set('task_type', taskFilter.value)
    const data = await api.get<{entries: ApiLogEntry[]; warning?: string}>(
      '/api/logs/api?' + qs, AbortSignal.timeout(15000))
    if (rev !== revision) return
    if (showDaily.value && (!cursor || data.entries.length)) void loadUsage()
    warning.value = data.warning || ''
    entries.value = cursor ? [...entries.value, ...data.entries].slice(-200) : data.entries
    if (follow.value && entries.value.length) {
      selectedId.value = entries.value.at(-1)!.id
    } else if (!cursor && !entries.value.some(e => e.id === selectedId.value)) {
      selectedId.value = 0
    }
  } catch (e) {
    if (rev === revision) toastError(message, e)
  } finally {
    if (rev === revision) loading.value = false
  }
}

watch(taskFilter, () => {
  entries.value = []
  selectedId.value = 0
  void refresh()
})

function select(e: ApiLogEntry) {
  selectedId.value = e.id
  // 手动翻旧记录：暂停自动跟随，免得新记录把选中顶走
  follow.value = false
}

function pickRow(id: number) {
  const e = entries.value.find((x) => x.id === id)
  if (e) select(e)
}

// ---- Overview 时间条 ----
const timeSpan = computed(() => {
  const list = filtered.value
  if (!list.length) return null
  const times = list.map((e) => Date.parse(e.ts.replace(' ', 'T')))
  const min = Math.min(...times)
  const max = Math.max(...times, min + 1000)
  return { min, span: Math.max(max - min, 1000) }
})

/** 时长按量级切换单位：<1s 用毫秒，<60s 用秒，否则分钟——避免长串毫秒 */
function fmtDur(ms: number | null): string {
  if (ms == null) return '—'
  if (ms < 1000) return `${ms}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  const min = ms / 60000
  return min < 10 ? `${min.toFixed(1)}min` : `${Math.round(min)}min`
}

function barStyle(e: ApiLogEntry) {
  const span = timeSpan.value
  if (!span) return {}
  const t = Date.parse(e.ts.replace(' ', 'T'))
  const left = ((t - span.min) / span.span) * 100
  const width = Math.max(0.6, ((e.duration_ms ?? 0) / span.span) * 100)
  return {
    left: `${Math.min(left, 99.4)}%`,
    width: `${width}%`,
    background: e.ok ? 'var(--rt-primary)' : 'var(--rt-warning)',
  }
}

function barTitle(e: ApiLogEntry) {
  return `${e.ts} · ${TASK_LABELS[e.task_type] || e.task_type}`
      + ` · ${fmtDur(e.duration_ms)}${e.ok ? '' : ' · 失败：' + (e.error || '查看详情')}`
}

// ---- 展示辅助 ----
function taskLabel(t: string) {
  return TASK_LABELS[t] || t || '其他'
}

function usageSummary(entry: ApiLogEntry) {
  const { tokens, usage: u } = entry
  if (tokens) {
    return `↑${tokens.input ?? '—'} ↓${tokens.output ?? '—'} 缓存${tokens.hit ?? '—'}`
  }
  if (!u || !Object.keys(u).length) return '—'
  const details = (u as Record<string, unknown>).prompt_tokens_details as { cached_tokens?: number } | undefined
  const cached = u.prompt_cache_hit_tokens ?? u.cache_read_input_tokens ?? details?.cached_tokens
  return `↑${u.prompt_tokens ?? '—'} ↓${u.completion_tokens ?? '—'} 缓存${cached ?? '—'}`
}

function pretty(obj: unknown) {
  try {
    return JSON.stringify(obj, null, 2)
  } catch {
    return String(obj)
  }
}

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
  } catch { /* 剪贴板不可用时静默 */ }
}

function msgContent(m: Record<string, unknown>) {
  const c = m.content
  if (typeof c === 'string') return c
  return pretty(c)
}

const toolCalls = computed(() => {
  const resp = selected.value?.response as Record<string, unknown> | undefined
  const choices = (resp?.choices || []) as Array<Record<string, unknown>>
  const msg = (choices[0]?.message || {}) as Record<string, unknown>
  return (msg.tool_calls || []) as Array<Record<string, unknown>>
})

onMounted(() => {
  void refresh(true)
})
// keep-alive：轮询随激活启停（隐藏页不后台刷新）
onActivated(() => {
  timer = window.setInterval(() => { void refresh(true) }, 2500)
})
onDeactivated(() => {
  if (timer) window.clearInterval(timer)
})
onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
usePageScroll()  // 数据由轮询刷新，滚动位置仍按路由保留
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header title="诊断" help-section="14" />
        </template>
        <template #actions>
          <n-button size="small" @click="showDaily = !showDaily; if (showDaily) loadUsage()">每日用量</n-button>
          <n-button size="small" :disabled="!entries.length" @click="clearDetails">清空详情</n-button>
          <n-select v-model:value="taskFilter" size="small" style="width: 140px"
                    :options="taskOptions" />
          <n-space align="center" style="gap: 6px">
            <n-switch v-model:value="follow" size="small" />
            <n-text depth="3" class="rt-fs12">跟随最新</n-text>
          </n-space>
          <n-button size="small" :loading="loading" :render-icon="renderIcon(RefreshOutline)"
                    title="刷新" @click="refresh(false)" />
        </template>
      </page-toolbar>
    </template>

    <div class="diag-page">
    <n-text class="page-hint" :type="warning ? 'error' : 'default'">
      {{ warning ? '调用记录保存失败 · ' + warning : 'AI 调用始终记录在本地，详情包含游戏文本，请谨慎分享。' }}
    </n-text>

    <div v-if="showDaily" class="usage-history">
      <div v-for="u in daily" :key="JSON.stringify([u.day,u.provider,u.model,u.task_type])">
        {{ u.day }} · {{ u.provider }} / {{ u.model }} · {{ taskLabel(u.task_type) }} · {{ u.calls }} 次（失败 {{ u.failed }}）·
        用量完整 {{ u.known }}/{{ u.calls }} · 已知输入 {{ u.input_total ?? '未知' }} / 输出 {{ u.output_total ?? '未知' }} ·
        普通输入 {{ u.uncached_total ?? '未知' }} · 缓存读取 {{ u.cached_total ?? '未知' }} ·
        缓存写入 {{ u.written_total ?? '未知' }} · 输出中思考 {{ u.reasoning_total ?? '未知' }} ·
        缓存命中 {{ u.measured ? (100*u.cached/u.measured).toFixed(1) + '%' : '未知' }}（上报 {{ u.cache_known }}/{{ u.calls }}）
        · 可计量请求 {{ u.measurable_ratio == null ? '未知' : (100 * u.measurable_ratio).toFixed(1) + '%' }}
      </div>
      <n-text v-if="!daily.length" depth="3">暂无统计</n-text>
    </div>
    <!-- Overview：一根条 = 一次调用的真实开始时间与耗时 -->
    <div v-if="filtered.length" class="overview">
      <n-tooltip v-for="e in filtered" :key="e.id" trigger="hover" placement="top">
        <template #trigger>
          <div class="bar" :class="{ active: e.id === selectedId }"
               :style="barStyle(e)" @click="pickRow(e.id)" />
        </template>
        {{ barTitle(e) }}
      </n-tooltip>
    </div>

    <div class="main">
      <!-- 事件记录表 -->
      <div class="ledger">
        <div class="row head">
          <span class="c-time">时间</span>
          <span class="c-status">状态</span>
          <span class="c-task">类型</span>
          <span class="c-usage">用量</span>
          <span class="c-dur">耗时</span>
          <span class="c-preview">模型与请求编号</span>
        </div>
        <div v-for="e in listRows" :key="e.id" class="row"
             :class="{ active: e.id === selectedId }" @click="pickRow(e.id)">
          <span class="c-time">{{ e.ts.slice(11) }}</span>
          <span class="c-status">
            <n-tag size="tiny" :type="e.ok ? 'success' : 'warning'"
                   style="width: 42px; justify-content: center">
              {{ e.ok ? '成功' : '失败' }}
            </n-tag>
          </span>
          <span class="c-task">{{ taskLabel(e.task_type) }}</span>
          <span class="c-usage">{{ usageSummary(e) }}</span>
          <span class="c-dur">{{ fmtDur(e.duration_ms) }}</span>
          <span class="c-preview">{{ e.model }} · {{ e.meta?.request_id || '#' + e.id }}</span>
        </div>
        <n-empty v-if="!filtered.length" description="暂无调用记录" style="margin: 24px 0" />
      </div>

      <!-- 局部检查器 -->
      <div v-if="selected" class="inspector">
        <n-space align="center" style="margin-bottom: 6px">
          <n-text strong>#{{ selected.id }}</n-text>
          <n-text v-if="selected.meta?.job_id">任务 {{ selected.meta.job_id }}</n-text>
          <n-text v-if="selected.meta?.batch_id">批次 {{ selected.meta.batch_id }}</n-text>
          <n-text v-if="selected.meta?.request_id">请求 {{ selected.meta.request_id }}</n-text>
          <n-tag size="small">{{ taskLabel(selected.task_type) }}</n-tag>
          <n-tag size="small" :type="selected.ok ? 'success' : 'warning'">
            {{ selected.ok ? '成功' : '失败' }}
          </n-tag>
          <n-button size="tiny" quaternary @click="wrapLines = !wrapLines">
            {{ wrapLines ? '不换行' : '换行' }}
          </n-button>
        </n-space>
        <n-text depth="3" style="display: block; font-size: 12px; margin-bottom: 8px">
          {{ selected.ts }} · {{ selected.model || selected.request?.model || '—' }}
          · {{ fmtDur(selected.duration_ms) }} · 尝试 {{ selected.attempt }} 次
          · {{ usageSummary(selected) }}
          <template v-if="selected.tokens">
            · 普通输入 {{ selected.tokens.uncached ?? '未知' }}
            · 缓存写入 {{ selected.tokens.write ?? '未知' }}
            · 输出中思考 {{ selected.tokens.reasoning ?? '未知' }}
          </template>
          <template v-if="selected.meta?.stage"> · 阶段 {{ selected.meta.stage }}</template>
          <template v-if="selected.meta?.batch_size != null"> · 批量 {{ selected.meta.batch_size }}</template>
          <template v-if="selected.meta?.ttfb_ms != null"> · 首包 {{ fmtDur(selected.meta.ttfb_ms) }}</template>
          <template v-if="selected.meta?.tool_rounds != null"> · 工具轮 {{ selected.meta.tool_rounds }}</template>
          <template v-if="selected.meta?.retry_reason"> · 重试：{{ selected.meta.retry_reason }}</template>
          <template v-if="!selected.ok"> · {{ selected.error }}</template>
        </n-text>

        <div class="section">
          <n-space align="center" style="margin-bottom: 4px">
            <n-text strong>请求</n-text>
            <n-button size="tiny" quaternary @click="rawRequest = !rawRequest">原始 JSON</n-button>
            <n-button size="tiny" quaternary @click="copy(pretty(selected.request))">复制</n-button>
          </n-space>
          <template v-if="rawRequest">
            <pre class="json" :class="{ wrap: wrapLines }">{{ pretty(selected.request) }}</pre>
          </template>
          <template v-else>
            <div v-for="(m, i) in selected.request?.messages || []" :key="i" class="msg">
              <n-tag size="tiny" style="margin-right: 6px">{{ m.role }}</n-tag>
              <pre class="json" :class="{ wrap: wrapLines }">{{ msgContent(m) }}</pre>
            </div>
            <pre v-if="selected.request?.tools" class="json" :class="{ wrap: wrapLines }">tools: {{ pretty(selected.request.tools) }}</pre>
          </template>
        </div>

        <div class="section">
          <n-space align="center" style="margin-bottom: 4px">
            <n-text strong>响应</n-text>
            <n-button size="tiny" quaternary @click="rawResponse = !rawResponse">原始 JSON</n-button>
            <n-button size="tiny" quaternary @click="copy(pretty(selected.response))">复制</n-button>
          </n-space>
          <template v-if="rawResponse">
            <pre class="json" :class="{ wrap: wrapLines }">{{ pretty(selected.response) }}</pre>
          </template>
          <template v-else>
            <pre class="json" :class="{ wrap: wrapLines }">{{ pretty(selected.response) }}</pre>
            <div v-for="(tc, i) in toolCalls" :key="i" class="msg">
              <n-tag size="tiny" type="info" style="margin-right: 6px">tool_call</n-tag>
              <pre class="json" :class="{ wrap: wrapLines }">{{ pretty(tc) }}</pre>
            </div>
          </template>
        </div>
      </div>
    </div>
    </div>
  </page-shell>
</template>

<style scoped>
.usage-history { max-height: 10rem; overflow: auto; padding-block: .5rem; }
.overview {
  position: relative;
  height: 34px;
  margin-bottom: 12px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  overflow: hidden;
}
.bar {
  position: absolute;
  top: 6px;
  bottom: 6px;
  min-width: 2px;
  border-radius: 2px;
  opacity: 0.75;
  cursor: pointer;
}
.bar.active {
  opacity: 1;
  outline: 2px solid var(--rt-text1);
}
/* 撑满 PageShell 的滚动区：列表与详情两栏各自独立滚动（不再整页滚动） */
.diag-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.main {
  display: flex;
  gap: 12px;
  align-items: stretch;
  flex: 1;
  min-height: 0;
}
.ledger {
  flex: 1.2;
  min-width: 0;
  height: 100%;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  overflow-y: auto;
}
.row {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 4px 8px;
  font-size: 12px;
  cursor: pointer;
  border-bottom: 1px solid var(--rt-border);
}
.row.head {
  position: sticky;
  top: 0;
  z-index: 1;
  cursor: default;
  font-weight: 600;
  background: var(--rt-surface1);
}
.row.active {
  background: var(--rt-primaryBg);
}
.row:hover:not(.head) {
  background: var(--rt-surface3);
}
.c-time { width: 58px; flex: none; font-variant-numeric: tabular-nums; }
.c-status { width: 48px; flex: none; }
.c-task { width: 72px; flex: none; }
.c-usage { width: 110px; flex: none; font-variant-numeric: tabular-nums; }
.c-dur { width: 62px; flex: none; font-variant-numeric: tabular-nums; }
.c-preview {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.inspector {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  padding: 10px;
  overflow-y: auto;
}
.section {
  margin-bottom: 12px;
}
.msg {
  margin-bottom: 6px;
}
.json {
  margin: 0;
  padding: 6px 8px;
  font-size: 12px;
  line-height: 1.5;
  font-family: var(--rt-font-mono);
  background: var(--rt-surface1);
  border-radius: var(--rt-radius-sm);
  overflow-x: auto;
  white-space: pre;
}
.json.wrap {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
