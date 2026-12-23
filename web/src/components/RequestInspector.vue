<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NSpace, NTag, NText } from 'naive-ui'
import { tr } from '../i18n'
import { api } from '../api/client'
import { taskLabel } from '../lib/taskLabel'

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

const props = defineProps<{ id: number; embedded?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const selected = ref<ApiLogEntry | null>(null)
const failed = ref(false)
const revision = ref(0)
const rawRequest = ref(false)
const rawResponse = ref(false)
const wrapLines = ref(true)
watch([() => props.id, revision], async ([id], _, cleanup) => {
  const controller = new AbortController()
  cleanup(() => controller.abort())
  selected.value = null
  failed.value = false
  try {
    const detail = await api.get<ApiLogEntry>('/api/logs/api/' + id, controller.signal)
    if (!controller.signal.aborted) selected.value = detail
  } catch {
    if (!controller.signal.aborted) failed.value = true
  }
}, { immediate: true })

function fmtDur(ms: number | null): string {
  if (ms == null) return '—'
  if (ms < 1000) return `${ms}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  const min = ms / 60000
  return min < 10 ? `${min.toFixed(1)}min` : `${Math.round(min)}min`
}

function usageSummary(entry: ApiLogEntry) {
  const { tokens, usage: u } = entry
  if (tokens) {
    return `↑${tokens.input ?? '—'} ↓${tokens.output ?? '—'}${tr(' 缓存')}${tokens.hit ?? '—'}`
  }
  if (!u || !Object.keys(u).length) return '—'
  const details = (u as Record<string, unknown>).prompt_tokens_details as { cached_tokens?: number } | undefined
  const cached = u.prompt_cache_hit_tokens ?? u.cache_read_input_tokens ?? details?.cached_tokens
  return `↑${u.prompt_tokens ?? '—'} ↓${u.completion_tokens ?? '—'}${tr(' 缓存')}${cached ?? '—'}`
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

</script>

<template>
  <section class="request-detail" :class="{ embedded }" @keydown.esc="emit('close')">
    <div v-if="!embedded" class="detail-head">
      <strong>{{ tr('请求详情') }}</strong>
      <n-button size="tiny" @click="emit('close')">{{ tr('关闭') }}</n-button>
    </div>
    <div v-if="failed" role="alert">
      {{ tr('请求详情不可用，记录可能已清理。') }}
      <n-button size="tiny" @click="revision++">{{ tr('重试') }}</n-button>
    </div>
    <div v-else-if="!selected" role="status">{{ tr('加载中…') }}</div>
    <div v-else class="inspector">
      <n-space align="center" style="margin-bottom: 6px">
        <n-text strong>#{{ selected.id }}</n-text>
        <n-text v-if="selected.meta?.job_id">{{ tr('任务') }} {{ selected.meta.job_id }}</n-text>
        <n-text v-if="selected.meta?.batch_id">{{ tr('批次') }} {{ selected.meta.batch_id }}</n-text>
        <n-text v-if="selected.meta?.request_id">{{ tr('请求') }} {{ selected.meta.request_id }}</n-text>
        <n-tag size="small">{{ taskLabel(selected.task_type) }}</n-tag>
        <n-tag size="small" :type="selected.ok ? 'success' : 'warning'">
          {{ selected.ok ? tr('成功') : tr('失败') }}
        </n-tag>
        <n-button size="tiny" quaternary @click="wrapLines = !wrapLines">
          {{ wrapLines ? tr('不换行') : tr('换行') }}
        </n-button>
      </n-space>
      <n-text depth="3" style="display: block; font-size: 12px; margin-bottom: 8px">
        {{ selected.ts }} · {{ selected.model || selected.request?.model || '—' }}
        · {{ fmtDur(selected.duration_ms) }} {{ tr('· 尝试') }} {{ selected.attempt }} {{ tr('次 ·') }} {{ usageSummary(selected) }}
        <template v-if="selected.tokens">
          {{ tr('· 普通输入') }} {{ selected.tokens.uncached ?? tr('未知') }}
          {{ tr('· 缓存写入') }} {{ selected.tokens.write ?? tr('未知') }}
          {{ tr('· 输出中思考') }} {{ selected.tokens.reasoning ?? tr('未知') }}
        </template>
        <template v-if="selected.meta?.stage"> {{ tr('· 阶段') }} {{ selected.meta.stage }}</template>
        <template v-if="selected.meta?.batch_size != null"> {{ tr('· 批量') }} {{ selected.meta.batch_size }}</template>
        <template v-if="selected.meta?.ttfb_ms != null"> {{ tr('· 首包') }} {{ fmtDur(selected.meta.ttfb_ms) }}</template>
        <template v-if="selected.meta?.tool_rounds != null"> {{ tr('· 工具轮') }} {{ selected.meta.tool_rounds }}</template>
        <template v-if="selected.meta?.retry_reason"> {{ tr('· 重试：') }}{{ selected.meta.retry_reason }}</template>
        <template v-if="!selected.ok"> · {{ selected.error }}</template>
      </n-text>

      <div class="section">
        <n-space align="center" style="margin-bottom: 4px">
          <n-text strong>{{ tr('请求') }}</n-text>
          <n-button size="tiny" quaternary @click="rawRequest = !rawRequest">{{ tr('原始 JSON') }}</n-button>
          <n-button size="tiny" quaternary @click="copy(pretty(selected.request))">{{ tr('复制') }}</n-button>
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
          <n-text strong>{{ tr('响应') }}</n-text>
          <n-button size="tiny" quaternary @click="rawResponse = !rawResponse">{{ tr('原始 JSON') }}</n-button>
          <n-button size="tiny" quaternary @click="copy(pretty(selected.response))">{{ tr('复制') }}</n-button>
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
  </section>
</template>

<style scoped>
.request-detail {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
  overflow-wrap: anywhere;
}
.detail-head { display: flex; align-items: center; justify-content: space-between; margin-block-end: 6px; }
.inspector {
  flex: 1;
  min-width: 0;
  min-height: 0;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  padding: var(--rt-space-3);
  overflow-y: auto;
}
.request-detail:not(.embedded) .inspector {
  max-height: 45vh;
}
.section {
  margin-bottom: 12px;
}
.msg {
  margin-bottom: 6px;
}
.json {
  margin: 0;
  padding: var(--rt-space-2) var(--rt-space-3);
  font-size: var(--rt-fs-sm);
  line-height: 1.55;
  font-family: var(--rt-font-mono);
  background: var(--rt-surface1);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-sm);
  overflow-x: auto;
  white-space: pre;
}
.json.wrap {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
