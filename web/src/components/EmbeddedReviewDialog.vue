<script setup lang="ts">
import { tr } from '../i18n'
/** 内嵌文本复核（嵌在 JobProgressDialog 的 question 插槽中）
 *
 * 行：勾选 + 原文 + 出处 + AI 判定标记（理由 tooltip）+ 单句精判 + 源码查看
 * 底：全选/全不选/仅选AI建议 | 取消 / 重判筛出 / 精判筛出 / 标记并重新生成模板
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NCheckbox, NInput, NPagination, NSelect, NSpace, NSpin, NTag, useMessage } from 'naive-ui'
import { CodeOutline, SparklesOutline } from '@vicons/ionicons5'
import { api, toastError } from '../api/client'
import { useJobsStore, type JobView } from '../stores/jobs'
import { useSessionStore } from '../stores/session'
import { renderIcon } from './icons'
import { highlightCode } from '../lib/codeHighlight'

export interface EmbeddedRow {
  id: number
  text: string
  kind: string
  hint: string
  file: string
  line: number
  confidence: string
  raw: string
  ai_keep: number   // 1 / 0 / -1
  ai_reason: string
  ai_danger: number // 1 = 静态分析发现比较/键名/资源等非显示用途
  ai_evidence: string // AI 判决引用的代码位置（file:line）
  apply_path: string  // 'table' = 写入翻译表（不改源码）, 'wrap' = 源码包 _()
  source: string    // 'rule' = 静态规则判定, 'ai' = 模型判定, 'pending' = 未判定
  status: string
}

const props = defineProps<{ job: JobView; question: { question_id: string; payload: unknown } }>()

const message = useMessage()
const jobsStore = useJobsStore()
const session = useSessionStore()

const rows = ref<EmbeddedRow[]>([])
const chosen = ref<Set<number>>(new Set())
const refining = ref<Set<number>>(new Set())
interface SnippetLine { no: number; text: string; is_target: boolean }
const snippet = ref<{ id: number; lines?: SnippetLine[] } | null>(null)
const reasonFor = ref<number | null>(null)
const answering = ref(false)
const page = ref(1)
// 本次扫描是否运行了 AI 预筛（跳过预筛时未决项交人工，不冒充 AI 建议）
const aiPrescreenRun = ref(true)

let overrides: Record<number, boolean> = {}
const refinedIds = new Set<number>()
function defaultChecked(r: EmbeddedRow): boolean {
  return r.ai_keep === 1 && r.status !== 'skipped'
}

// 新问题（重判后再问）→ 重置本地状态
let generation = 0
onBeforeUnmount(() => {
  generation++
  snippet.value = null
})
watch([() => props.job.id, () => props.question.question_id], () => {
  generation++
  answering.value = false
  refining.value = new Set()
  const payload = props.question.payload as { rows: EmbeddedRow[]; ai_prescreen_run?: boolean; overrides?: Record<number, boolean> }
  aiPrescreenRun.value = payload.ai_prescreen_run !== false
  rows.value = payload.rows.map((r) => ({ ...r }))
  overrides = { ...payload.overrides }
  refinedIds.clear()
  chosen.value = new Set(rows.value.filter(r => overrides[r.id] ?? defaultChecked(r)).map(r => r.id))
  snippet.value = null
  reasonFor.value = null
  page.value = 1
}, { immediate: true })

const chosenCount = computed(() => chosen.value.size)

// ---- 筛选 ----

// ---- 筛选 ----
const search = ref('')
const verdictFilter = ref('all')   // all | keep | drop | undecided
const sourceFilter = ref('all')    // all | rule | ai
const kindFilter = ref('all')      // all | screen | python
const dangerFilter = ref('all')    // all | danger | safe

const filteredRows = computed(() => rows.value.filter((r) => {
  if (verdictFilter.value === 'undecided' && r.ai_keep !== -1) return false
  if (verdictFilter.value === 'keep' && r.ai_keep !== 1) return false
  if (verdictFilter.value === 'drop' && r.ai_keep !== 0) return false
  if (sourceFilter.value !== 'all' && r.source !== sourceFilter.value) return false
  if (kindFilter.value !== 'all' && r.kind !== kindFilter.value) return false
  if (dangerFilter.value === 'danger' && !r.ai_danger) return false
  if (dangerFilter.value === 'safe' && r.ai_danger) return false
  if (search.value) {
    const q = search.value.toLowerCase()
    return r.text.toLowerCase().includes(q)
      || r.file.toLowerCase().includes(q)
      || r.hint.toLowerCase().includes(q)
  }
  return true
}))

const verdictOptions = [
  { get label() { return tr('全部判定') }, value: 'all' },
  { get label() { return tr('建议保留') }, value: 'keep' },
  { get label() { return tr('建议丢弃') }, value: 'drop' },
  { get label() { return tr('未判定') }, value: 'undecided' },
]
const sourceOptions = [
  { get label() { return tr('全部来源') }, value: 'all' },
  { get label() { return tr('规则判定') }, value: 'rule' },
  { get label() { return tr('AI 判定') }, value: 'ai' },
  { get label() { return tr('未判定') }, value: 'pending' },
]
const kindOptions = [
  { get label() { return tr('全部类型') }, value: 'all' },
  { get label() { return tr('屏幕语言') }, value: 'screen' },
  { get label() { return tr('脚本数据') }, value: 'python' },
  { get label() { return tr('插值模板') }, value: 'fstring' },
]
const dangerOptions = [
  { get label() { return tr('全部风险') }, value: 'all' },
  { get label() { return tr('仅 ⚠ 风险') }, value: 'danger' },
  { get label() { return tr('无 ⚠ 风险') }, value: 'safe' },
]

// ---- 分页（候选可达数千行，全量渲染 checkbox/tag/按钮会卡死对话框） ----
const PAGE_SIZE = 100
const pageCount = computed(() =>
  Math.max(1, Math.ceil(filteredRows.value.length / PAGE_SIZE)))
const pagedRows = computed(() =>
  filteredRows.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))

// 筛选条件变化回到第一页
watch([search, verdictFilter, sourceFilter, kindFilter, dangerFilter], () => {
  page.value = 1
})

function toggle(id: number, v: boolean) {
  overrides[id] = v
  if (v) chosen.value.add(id)
  else chosen.value.delete(id)
}

// 全选/全不选作用于当前筛选出的行（所见即所得）
function setAll(v: boolean) {
  const next = new Set(chosen.value)
  for (const r of filteredRows.value) {
    overrides[r.id] = v
    if (v) next.add(r.id)
    else next.delete(r.id)
  }
  chosen.value = next
}

function setAi() {
  for (const r of filteredRows.value) toggle(r.id, r.ai_keep === 1)
}

function reviewUrl(id: number, action: 'snippet' | 'refine') {
  const job = encodeURIComponent(props.job.id)
  const question = encodeURIComponent(props.question.question_id)
  return `/api/current/embedded/review/${job}/${question}/rows/${id}/${action}`
}

async function toggleSnippet(id: number) {
  if (snippet.value?.id === id) {
    snippet.value = null
    return
  }
  snippet.value = { id }
  const target = snippet.value
  try {
    const data = await api.get<{ lines: SnippetLine[] }>(reviewUrl(id, 'snippet'))
    if (snippet.value === target) target.lines = data.lines
  } catch (e) {
    if (snippet.value !== target) return
    snippet.value = null
    toastError(message, e)
  }
}

// 精判并发上限：一次精判的 agentic 循环要挂几十秒连接，
// Chromium 对单域名限 6 个连接（SSE 已占 2 个），
// 不加限制地点多个精判会把心跳 /api/health 挤在队列里 → 误判服务断联
const MAX_CONCURRENT_REFINE = 2
let refineActive = 0
const refineWaiters: Array<() => void> = []

async function acquireRefineSlot(): Promise<void> {
  if (refineActive < MAX_CONCURRENT_REFINE) {
    refineActive++
    return
  }
  await new Promise<void>((resolve) => refineWaiters.push(resolve))
  refineActive++
}

function releaseRefineSlot(): void {
  refineActive--
  const next = refineWaiters.shift()
  if (next) next()
}

async function refineOne(row: EmbeddedRow) {
  if (answering.value || refining.value.has(row.id) || props.job.cancelling) return
  const version = generation
  refining.value.add(row.id)
  await acquireRefineSlot()
  try {
    if (version !== generation || props.job.cancelling) return
    const data = await api.post<{ ai_keep: number; ai_reason: string; ai_danger: number; ai_evidence: string; apply_path: string }>(
      reviewUrl(row.id, 'refine'))
    if (version !== generation || props.job.cancelling) return
    row.ai_keep = data.ai_keep
    row.ai_reason = data.ai_reason
    row.ai_danger = data.ai_danger
    row.ai_evidence = data.ai_evidence
    row.apply_path = data.apply_path
    row.source = 'ai'   // 单句精判是模型判定
    refinedIds.add(row.id)
    if (!(row.id in overrides)) {
      if (data.ai_keep === 1) chosen.value.add(row.id)
      else chosen.value.delete(row.id)
    }
  } catch (e) {
    if (version === generation) toastError(message, e)
  } finally {
    releaseRefineSlot()
    if (version === generation) refining.value.delete(row.id)
  }
}

async function answer(payload: Record<string, unknown>) {
  if (answering.value) return
  const version = generation
  answering.value = true
  try {
    await jobsStore.answer(props.job.id, props.question.question_id, { ...payload, overrides, refined_ids: [...refinedIds] })
  } catch (e) {
    if (version === generation) toastError(message, e)
  } finally {
    if (version === generation) answering.value = false
  }
}

function confirm() {
  answer({ action: 'confirm', chosen_ids: [...chosen.value] })
}

function truncate(s: string, n: number): string {
  return s.length > n ? s.slice(0, n - 3) + '...' : s
}
</script>

<template>
  <div style="border-top: 1px solid var(--rt-border); padding-top: 10px">
    <n-space align="center" style="margin-bottom: 8px" wrap>
      <span style="font-weight: 600">{{ tr('界面文字复核，共') }} {{ rows.length }} {{ tr('条候选') }}</span>
      <n-tag size="small">{{ tr('已选') }} {{ chosenCount }}/{{ rows.length }}</n-tag>
      <n-button size="tiny" quaternary @click="setAll(true)">{{ tr('全选') }}</n-button>
      <n-button size="tiny" quaternary @click="setAll(false)">{{ tr('全不选') }}</n-button>
      <n-button size="tiny" quaternary @click="setAi">{{ aiPrescreenRun ? tr('仅选 AI 建议') : tr('仅选保留建议') }}</n-button>
    </n-space>
    <n-space align="center" style="margin-bottom: 8px" wrap size="small">
      <n-input
        v-model:value="search" size="tiny" clearable :placeholder="tr('搜索文本/出处')"
        style="width: 180px"
      />
      <n-select v-model:value="verdictFilter" size="tiny" :options="verdictOptions" style="width: 110px" />
      <n-select v-model:value="sourceFilter" size="tiny" :options="sourceOptions" style="width: 110px" />
      <n-select v-model:value="kindFilter" size="tiny" :options="kindOptions" style="width: 110px" />
      <n-select v-model:value="dangerFilter" size="tiny" :options="dangerOptions" style="width: 110px" />
      <span v-if="filteredRows.length !== rows.length" class="rt-fs12 rt-t3">
        {{ tr('筛出') }} {{ filteredRows.length }} {{ tr('条') }}
      </span>
    </n-space>
    <div v-if="!aiPrescreenRun" class="rt-fs12 rt-info" style="margin-bottom: 8px">
      {{ tr('本次未运行 AI 预筛，仅通过内置规则完成初筛，不消耗模型额度。未判定的条目需要人工确认，默认不勾选。') }}
    </div>
    <div class="rt-fs12 rt-warning" style="margin-bottom: 8px">
      {{ tr('✓/✗ 为判定结论：规则判定由静态分析得出，AI 判定由模型多次投票得出；已判定条目默认不再重新筛选。⚠ 表示该文本除显示外还用于比较、键名或资源查找，翻译后相关功能可能失效。复核灰区仅针对结论与证据冲突的条目进行纠错，最终以人工勾选为准。') }}<br>
      {{ tr('「表」仅写入翻译表，不修改游戏代码；「包」为原文添加翻译函数，适用于拼接或格式化生成的文本；「模板」将拼接文本改写为固定模板，在导出时替换。部分数据在游戏启动时求值，运行中切换语言不会更新，需在开局选定语言或重启游戏后生效。') }}
    </div>

    <div class="embedded-review__list">
      <div v-for="r in pagedRows" :key="r.id" style="padding: 3px 0; border-bottom: 1px solid var(--rt-border)">
        <n-space align="center" :wrap="false" size="small">
          <n-checkbox
            :checked="chosen.has(r.id)" size="small"
            @update:checked="(v: boolean) => toggle(r.id, v)"
          />
          <span style="flex: 1; font-size: 13px; word-break: break-all">
            {{ truncate(r.text, 80) }}
            <span class="rt-t3 rt-fs12">〔{{ r.hint }} · {{ r.file }}:{{ r.line }}〕</span>
          </span>
          <n-tag
            v-if="r.ai_danger" size="tiny" type="warning" :bordered="false"
          >⚠</n-tag>
          <n-tag
            v-if="r.ai_keep === 1 && r.apply_path" size="tiny" :bordered="false"
            :type="r.apply_path === 'wrap' ? 'info' : (r.apply_path === 'fstring' ? 'warning' : 'default')"
            :title="r.apply_path === 'wrap' ? tr('添加翻译函数，用于拼接或格式化的文本') : (r.apply_path === 'fstring' ? tr('改写为固定模板，导出时替换，不修改比较逻辑') : tr('写入翻译表（不改源码）'))"
          >{{ r.apply_path === 'wrap' ? tr('包') : (r.apply_path === 'fstring' ? tr('模板') : tr('表')) }}</n-tag>
          <n-tag
            v-if="r.ai_keep !== -1" size="tiny"
            :type="r.ai_keep ? 'success' : 'error'" :bordered="false"
          >
            {{ (r.ai_keep ? '✓' : '✗') + (r.source === 'rule' ? tr('规则') : 'AI') }}
          </n-tag>
          <n-button
            v-if="r.ai_reason || r.ai_danger" size="tiny" quaternary
            @click="reasonFor = reasonFor === r.id ? null : r.id"
          >{{ tr('理由') }}</n-button>
          <n-button
            size="tiny" quaternary :loading="refining.has(r.id)"
            :disabled="answering || job.cancelling"
            :render-icon="renderIcon(SparklesOutline)" @click="refineOne(r)"
          >{{ tr('精判') }}</n-button>
          <n-button
            size="tiny" quaternary :render-icon="renderIcon(CodeOutline)"
            @click="toggleSnippet(r.id)"
          >{{ tr('源码') }}</n-button>
        </n-space>
        <div
          v-if="reasonFor === r.id && (r.ai_reason || r.ai_danger)"
          class="rt-t3" style="font-size: 12px; margin: 2px 0 2px 24px; word-break: break-all; max-height: 120px; overflow-y: auto"
        >
          <span v-if="r.ai_danger" class="rt-warning">
            {{ tr('⚠ 静态分析发现该文本还用于比较、键名或资源查找，翻译后相关功能可能失效。') }}
          </span>
          {{ r.ai_reason }}
          <span v-if="r.ai_evidence" class="rt-info">
            <br>{{ tr('证据：') }}{{ r.ai_evidence }}
          </span>
        </div>
        <div v-if="snippet?.id === r.id" class="review-source">
          <n-spin v-if="!snippet.lines" size="small" />
          <div v-for="line in snippet.lines" :key="line.no" :class="{ target: line.is_target }">
            <span class="rt-t3">{{ line.no }}</span>
            <code v-html="highlightCode(line.text, line.is_target ? r.raw : '')" />
          </div>
        </div>
      </div>
    </div>
    <n-pagination
      v-if="pageCount > 1" v-model:page="page" :page-count="pageCount"
      size="small" style="margin-top: 6px; justify-content: center"
    />

    <n-space justify="end" class="embedded-review__actions">
      <n-button size="small" :disabled="answering" @click="answer({ action: 'cancel' })">{{ tr('取消') }}</n-button>
      <n-button
        size="small" type="warning" :disabled="answering || !!refining.size || !filteredRows.length || !session.hasTranslator"
        :title="session.hasTranslator ? '' : tr('AI 复核需要先配置模型')"
        @click="answer({ action: 'recheck', row_ids: filteredRows.map((r) => r.id) })"
      >
        {{ tr('重新判定') }} {{ filteredRows.length }} {{ tr('条') }}
      </n-button>
      <n-button
        size="small" type="warning" :disabled="answering || !!refining.size || !filteredRows.length || !session.hasTranslator"
        :title="session.hasTranslator ? '' : tr('AI 精判需要先配置模型')"
        @click="answer({ action: 'refine_all', row_ids: filteredRows.map((r) => r.id) })"
      >
        {{ tr('对筛选出的') }} {{ filteredRows.length }} {{ tr('条执行精判') }}
      </n-button>
      <n-button size="small" type="primary" :disabled="answering || !!refining.size" @click="confirm">
        {{ tr('标记并重新生成模板') }}
      </n-button>
    </n-space>
  </div>
</template>

<style scoped>
.review-source {
  margin: 6px 0 6px 24px;
  padding: 8px;
  background: var(--rt-surface0);
  font: 12px/1.6 var(--rt-font-mono);
  overflow-x: auto;
  white-space: pre;
}
.review-source .target { background: var(--rt-warningBg); }
.review-source .rt-t3 { display: inline-block; min-width: 4ch; user-select: none; }
.review-source :deep(.code-snippet__mark) { background: var(--rt-mark); color: var(--rt-markFg); }
.review-source :deep(.hljs-keyword) { color: var(--rt-syntaxKeyword); }
.review-source :deep(.hljs-string) { color: var(--rt-syntaxString); }
.review-source :deep(.hljs-number) { color: var(--rt-syntaxNumber); }
.review-source :deep(.hljs-comment) { color: var(--rt-text3); font-style: italic; }
/* 列表不自滚：所在的任务对话框限高后，内容区是唯一滚动区。
   底部操作按钮吸底，长列表滚动时始终可见。 */
.embedded-review__list { min-width: 0; }
.embedded-review__actions {
  position: sticky;
  bottom: 0;
  margin-top: 10px;
  padding: 10px 0;
  border-top: 1px solid var(--rt-border);
  background: var(--rt-surface1);
}
</style>
