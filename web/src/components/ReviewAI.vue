<script setup lang="ts">
import { tr } from '../i18n'
import { computed, ref, watch } from 'vue'
import ReviewModal from './ReviewModal.vue'
import ProgressLine from './ProgressLine.vue'
import {
  NButton,
  NCheckbox,
  NInputNumber,
  NRadio,
  NRadioGroup,
  NSelect,
  NSpace,
  NSpin,
  NText,
  useMessage,
} from 'naive-ui'
import { api, toastError } from '../api/client'
import type { useJobTask } from '../composables/useJobTask'

type CachePolicy = 'skip_high' | 'skip_all' | 'rerun'
type PermissionMode = 'suggest' | 'balanced' | 'auto'
type ReviewWorkspace = 'occurrence' | 'role' | 'discovery' | 'project'
type ReviewMode = '' | 'smart' | 'deep' | 'one'
type ReviewScope = 'filtered' | 'all' | 'selected'

interface ReviewPreview {
  count: number
  advice_count: number
  affected_count?: number
  dedup_reused?: number
  total: number
  manual: number
  cached: number
  discovery_only?: number
  role_pending?: number
  rule_resolved?: number
  uncertain_reusable?: number
  cache_policy?: CachePolicy
  generation?: number
  readiness_preparing?: boolean
  readiness_job_id?: string
  stale?: boolean
  token_estimate?: { input: number; output: number; requests: number }
  token_estimate_overflow?: boolean
  digest: string
}

interface ReviewStats {
  applied: number
  skipped_apply: number
  failed: number
  skipped_stale: number
  manual_needed: number
  advice_count: number
}

interface CompletionState {
  adviceErrors: string[]
  stats: ReviewStats
  batch_id?: number | string
  undone: boolean
  budget_reached: boolean
  tokens_used: number
}

const props = withDefaults(defineProps<{
  domain: 'names' | 'embedded'
  filters: object
  selected: string[]
  disabled: boolean
  one?: string
  workspace?: ReviewWorkspace
  finished: (keys?: string[], all?: boolean) => void
  runJob: ReturnType<typeof useJobTask>['runJob']
}>(), {
  workspace: 'occurrence',
})

const message = useMessage()
const mode = ref<ReviewMode>('')
const scope = ref<ReviewScope>('filtered')
const cachePolicy = ref<CachePolicy>('skip_high')
const permission = ref<PermissionMode>('balanced')
const tokenBudget = ref<number | null>(0)
const deepReview = ref(false)
const showAdvanced = ref(false)
const starting = ref(false)
const undoing = ref(false)
const preview = ref<ReviewPreview>()
const completion = ref<CompletionState | null>(null)
let seq = 0
const tokenFormat = new Intl.NumberFormat('zh-CN')

const cachePolicyOptions = [
  { get label() { return tr('跳过已有高置信判定（推荐）') }, value: 'skip_high' },
  { get label() { return tr('跳过所有有效 AI 判定') }, value: 'skip_all' },
  { get label() { return tr('重新审查（忽略已有 AI 缓存）') }, value: 'rerun' },
]

const permissionHints: Record<PermissionMode, string> = {
  suggest: '只生成审查建议，由你确认后再应用。',
  balanced: '高置信结果自动应用，其余保留为建议或待人工确认。',
  auto: '在安全约束内尽量自动应用，仍保留可撤销批次。',
}

const workspaceScopes: Partial<Record<ReviewWorkspace, ReviewScope[]>> = {
  role: ['filtered'],
  discovery: ['filtered'],
}

const resultStats: Array<{ key: keyof ReviewStats; label: string }> = [
  { key: 'applied', get label() { return tr('已应用') } },
  { key: 'skipped_apply', get label() { return tr('跳过应用') } },
  { key: 'failed', get label() { return tr('无效或缺失结果') } },
  { key: 'skipped_stale', get label() { return tr('数据变化已跳过') } },
  { key: 'manual_needed', get label() { return tr('待人工确认') } },
  { key: 'advice_count', get label() { return tr('审查建议') } },
]

const requestMode = computed<ReviewMode>(() => (
  mode.value === 'smart' && props.domain === 'names' && deepReview.value ? 'deep' : mode.value
))

const modalTitle = computed(() => {
  if (mode.value === 'one') return tr('AI 核对本条')
  if (props.domain === 'names') return tr('AI 自动审查')
  return mode.value === 'smart' ? tr('AI 智能审查') : tr('AI 深度审查')
})

const hasBatchId = computed(() => {
  const value = completion.value?.batch_id
  return value !== undefined && value !== null && value !== ''
})

function scopeAllowed(value: ReviewScope) {
  if (props.domain === 'embedded') return true
  return (workspaceScopes[props.workspace] ?? ['filtered', 'all', 'selected']).includes(value)
}

function defaultScope(): ReviewScope {
  if (props.domain === 'embedded') return props.selected.length ? 'selected' : 'filtered'
  if (props.workspace === 'role' || props.workspace === 'discovery') return 'filtered'
  if (props.selected.length) return 'selected'
  return props.workspace === 'project' ? 'all' : 'filtered'
}

function reviewTargetsAvailable() {
  if (mode.value === 'one') return typeof props.one === 'string' && props.one.length > 0
  if (scope.value === 'selected') return props.selected.length > 0
  return true
}

const canStart = computed(() => {
  const current = preview.value
  return !props.disabled && !!current?.count && !!current.digest && !current.stale
    && !current.token_estimate_overflow
    && !current.readiness_preparing
    && reviewTargetsAvailable()
})

function resetReviewOptions() {
  permission.value = 'balanced'
  tokenBudget.value = 0
  deepReview.value = false
  showAdvanced.value = false
  completion.value = null
}

function open(value: Exclude<ReviewMode, ''>) {
  if (value === 'one' && !props.one) return
  resetReviewOptions()
  if (value === 'one') {
    scope.value = 'selected'
    cachePolicy.value = 'rerun'
    mode.value = 'one'
    return
  }
  scope.value = defaultScope()
  cachePolicy.value = 'skip_high'
  mode.value = value
}

function normalizedTokenBudget() {
  const value = tokenBudget.value
  return typeof value === 'number' && Number.isFinite(value) ? Math.max(0, Math.trunc(value)) : 0
}

function payload() {
  const policy: CachePolicy = mode.value === 'one' ? 'rerun' : cachePolicy.value
  const keys = mode.value === 'one' ? (props.one ? [props.one] : []) : [...props.selected]
  const common = {
    domain: props.domain,
    filters: props.filters,
    mode: requestMode.value,
    scope: scope.value,
    cache_policy: policy,
    skip_cached: policy !== 'rerun',
    keys,
  }
  if (props.domain === 'embedded') return common
  return {
    ...common,
    permission: permission.value,
    token_budget: normalizedTokenBudget(),
    workspace: props.workspace,
  }
}

function numericCount(value: unknown) {
  const count = Number(value)
  return Number.isFinite(count) ? count : 0
}

function readStats(result: Record<string, unknown>): ReviewStats {
  return {
    applied: numericCount(result.applied),
    skipped_apply: numericCount(result.skipped_apply),
    failed: numericCount(result.failed),
    skipped_stale: numericCount(result.skipped_stale),
    manual_needed: numericCount(result.manual_needed),
    advice_count: numericCount(result.advice_count),
  }
}

watch([mode, scope, cachePolicy, permission, tokenBudget, deepReview], async () => {
  const id = ++seq
  preview.value = undefined
  if (!mode.value) return
  try {
    const res = await api.post<ReviewPreview>('/api/current/review/ai', payload())
    if (id === seq) preview.value = res
  } catch (e) {
    if (id === seq) { mode.value = ''; toastError(message, e) }
  }
})

function closePreview() {
  seq += 1
  preview.value = undefined
  mode.value = ''
}

// 两个领域共用同一份预览约束。父层重建等值筛选对象时保持当前预览。
watch(() => JSON.stringify([props.domain, props.workspace, props.one, props.selected, props.filters]), () => {
  if (mode.value && !starting.value) closePreview()
}, { flush: 'sync' })

async function start() {
  const current = preview.value
  if (!canStart.value || starting.value || !current) return
  starting.value = true
  completion.value = null
  const body = { ...payload(), digest: current.digest }
  try {
    await props.runJob(
      () => api.post('/api/current/review/ai', body),
      (status, result) => {
        if (props.domain === 'names' && status === 'succeeded' && result) {
          const stats = readStats(result)
          const batchId = result.batch_id
          const budgetReached = result.budget_reached === true
          const hasTokenUsage = typeof result.tokens_used === 'number' && Number.isFinite(result.tokens_used)
          const tokensUsed = hasTokenUsage ? Math.max(0, result.tokens_used as number) : 0
          completion.value = {
            adviceErrors: Array.isArray(result.advice_errors)
              ? result.advice_errors.filter((e): e is string => typeof e === 'string') : [],
            stats,
            batch_id: typeof batchId === 'number' || typeof batchId === 'string' ? batchId : undefined,
            undone: false,
            budget_reached: budgetReached,
            tokens_used: tokensUsed,
          }
          let summary = resultStats
            .map(({ key, label }) => `${label} ${stats[key]}${tr(' 条')}`)
            .join(' · ')
          if (budgetReached) {
            summary += ` · 预算已耗尽（已使用 ${tokenFormat.format(tokensUsed)} Token）`
          } else if (hasTokenUsage) {
            summary += ` · 已使用 ${tokenFormat.format(tokensUsed)} Token`
          }
          if (stats.failed > 0 || stats.skipped_stale > 0 || stats.skipped_apply > 0 || budgetReached) {
            message.warning(summary, { duration: 9000 })
          } else {
            message.info(summary, { duration: 7000 })
          }
        }
        props.finished(
          status === 'succeeded' && Array.isArray(result?.keys) ? result.keys : undefined,
          body.scope === 'all',
        )
      },
      { customSuccess: props.domain === 'names' && !props.one },
    )
    mode.value = ''
  } finally { starting.value = false }
}

function markUndone(result: Record<string, unknown> | null | undefined) {
  const current = completion.value
  if (!current || current.undone) return
  const conflicts = Number(result?.conflicts || 0)
  current.undone = !conflicts
  if (conflicts) message.warning(`${tr('已还原 ')}${result?.restored ?? 0}${tr(' 项，另有 ')}${conflicts}${tr(' 项存在后续修改，已保留')}`)
  else message.success(tr('已撤销本次 AI 自动应用'), { duration: 5000 })
  props.finished(
    Array.isArray(result?.keys) ? result.keys : undefined,
    false,
  )
}

async function undoApplied() {
  const current = completion.value
  if (!current || !hasBatchId.value || undoing.value || current.undone) return
  const batchId = current.batch_id as number | string
  undoing.value = true
  let asyncJobPending = false
  try {
    const response = await api.post<Record<string, unknown>>('/api/current/review/undo', { batch_id: batchId })
    const jobId = response?.job_id
    if (typeof jobId === 'string' && jobId) {
      asyncJobPending = true
      await props.runJob(
        async () => ({ job_id: jobId }),
        (status, result) => {
          asyncJobPending = false
          undoing.value = false
          if (status === 'succeeded') markUndone(result)
        },
        { customSuccess: true },
      )
      return
    }
    markUndone(response)
  } catch (e) {
    toastError(message, e)
  } finally {
    if (!asyncJobPending) undoing.value = false
  }
}
</script>

<template>
  <n-button v-if="one" size="small" text type="primary" :disabled="disabled" @click="open('one')">{{ tr('AI 核对本条') }}</n-button>
  <template v-else-if="domain === 'names'">
    <n-button size="small" secondary :disabled="disabled" @click="open('smart')">{{ tr('AI 自动审查') }}</n-button>
  </template>
  <template v-else>
    <n-button size="small" secondary :disabled="disabled" @click="open('smart')">{{ tr('AI 智能审查') }}</n-button>
    <n-button size="small" :disabled="disabled" @click="open('deep')">{{ tr('AI 深度审查') }}</n-button>
  </template>
  <review-modal kind="preview" :show="!!mode" :title="modalTitle" :locked="starting" @close="closePreview">
    <n-space vertical size="large">
      <template v-if="mode !== 'one'">
        <div v-if="domain === 'names'">
          {{ requestMode === 'deep' ? tr('逐条深入核对指定范围，包括规则已判定的内容。') : tr('自动核对范围内条目，并按应用权限生成建议或自动应用。') }}
        </div>
        <div v-else>{{ mode==='smart' ? tr('仅检查疑难、遗漏或有冲突的候选。') : tr('逐条深入核对指定范围，包括规则已判定的内容。') }}</div>
        <n-radio-group v-model:value="scope" :disabled="starting">
          <n-space vertical>
            <n-radio value="filtered" :disabled="starting || !scopeAllowed('filtered')">{{ tr('当前分类和筛选结果（跨页）') }}</n-radio>
            <n-radio value="all" :disabled="starting || !scopeAllowed('all')">{{ domain === 'names' ? tr('全项目（不受分类和筛选限制）') : (mode === 'smart' ? tr('全项目智能审查（不受分类和筛选限制）') : tr('全项目深度核查（含弱线索与已排除句）')) }}</n-radio>
            <n-radio value="selected" :disabled="starting || !scopeAllowed('selected') || !selected.length">{{ tr('已勾选') }} {{ selected.length }} {{ tr('条') }}</n-radio>
          </n-space>
        </n-radio-group>
        <n-text v-if="domain === 'names' && !scopeAllowed('all')" depth="3" style="font-size: 12px">
          {{ tr('当前工作区只按页面筛选范围审查，不支持改为全项目或已勾选范围。') }}
        </n-text>
        <n-space v-if="domain === 'names'" vertical :size="4">
          <n-text depth="2" style="font-size: 12px">{{ tr('自动应用权限') }}</n-text>
          <n-radio-group v-model:value="permission" :disabled="starting" :aria-label="tr('自动应用权限')">
            <n-space>
              <n-radio value="suggest">{{ tr('仅生成建议') }}</n-radio>
              <n-radio value="balanced">{{ tr('平衡（推荐）') }}</n-radio>
              <n-radio value="auto">{{ tr('自动应用') }}</n-radio>
            </n-space>
          </n-radio-group>
          <n-text depth="3" style="font-size: 12px">{{ tr(permissionHints[permission]) }}</n-text>
        </n-space>
        <n-space vertical :size="4">
          <n-text depth="2" style="font-size: 12px">{{ tr('已有 AI 判定处理策略') }}</n-text>
          <n-select
            v-model:value="cachePolicy"
            size="small"
            :options="cachePolicyOptions"
            :disabled="starting"
          />
        </n-space>
        <template v-if="domain === 'names'">
          <n-button text size="small" type="primary" :disabled="starting" @click="showAdvanced = !showAdvanced">
            {{ showAdvanced ? tr('收起高级选项') : tr('高级选项') }}
          </n-button>
          <n-space v-if="showAdvanced" vertical size="medium" class="advanced-options">
            <n-checkbox v-model:checked="deepReview" :disabled="starting">
              {{ tr('深度复查（逐条深入核对指定范围，包括规则已判定的内容）') }}
            </n-checkbox>
            <n-space vertical :size="4">
              <n-text depth="2" style="font-size: 12px">{{ tr('Token 预算（0 表示不限）') }}</n-text>
              <n-input-number
                v-model:value="tokenBudget"
                size="small"
                :min="0"
                :step="1000"
                :precision="0"
                :disabled="starting"
                :aria-label="tr('Token 预算')"
                style="width: 200px"
              />
              <n-text depth="3" style="font-size: 12px">
                {{ tr('预算在每次请求前按估算值检查，达到预算后不再发起新请求；已发出的在途请求仍可能使实际 Token 用量超过预算。0 表示不限。') }}
              </n-text>
            </n-space>
          </n-space>
        </template>
      </template>
      <div v-if="preview" class="estimate">
        <div v-if="preview.readiness_preparing" style="color: var(--rt-warning, #d97706); font-size: 12px; margin-bottom: 6px">
          {{ tr('人名数据正在后台准备或重新扫描，当前预览基于旧版本（v') }}{{ preview.generation ?? 0 }}{{ tr('），请等待完成后再重新预览发送。') }}
        </div>
        <n-text v-if="(preview.stale && !preview.readiness_preparing) || !preview.digest" type="warning" role="alert">
          {{ tr('审查范围或配置已变化，请重新预览') }}
        </n-text>
        <strong>{{ tr('实际送审') }} {{ preview.count }} {{ tr('条') }}</strong>
        <div v-if="domain === 'names'" style="font-size: 12px; margin-top: 2px">
          {{ tr('其中审查建议') }} {{ preview.advice_count ?? 0 }} {{ tr('条，已计入实际送审数量') }}
        </div>
        <div v-if="domain === 'names' && preview.dedup_reused" style="font-size: 12px; margin-top: 2px">
          {{ tr('涉及文本') }} {{ preview.affected_count }} {{ tr('条 · 重复复用') }} {{ preview.dedup_reused }} {{ tr('条 · 实际送审') }} {{ preview.count }} {{ tr('条') }}
        </div>
        <div>{{ tr('范围内') }} {{ preview.total }} {{ tr('条 · 人工跳过') }} {{ preview.manual }} {{ tr('条 · 缓存命中') }} {{ preview.cached }} {{ tr('条') }}</div>
        <div v-if="domain === 'names'" style="font-size: 12px; margin-top: 4px">
          {{ tr('纯发现跳过') }} {{ preview.discovery_only || 0 }} {{ tr('条 · 仅角色级待定') }} {{ preview.role_pending || 0 }} {{ tr('条 · 规则已解决') }} {{ preview.rule_resolved || 0 }} {{ tr('条') }}
        </div>
        <div v-if="preview.uncertain_reusable" style="font-size: 12px; margin-top: 4px">
          {{ tr('其中') }} {{ preview.uncertain_reusable }} {{ tr('条已有依据未变的低置信/不确定判定，如需跳过可切换为「跳过所有有效 AI 判定」。') }}
        </div>
        <div v-if="preview.token_estimate" class="token-estimate">
          {{ tr('首轮预计') }} {{ preview.token_estimate.requests }} {{ tr('次请求 · 输入约') }} {{ tokenFormat.format(preview.token_estimate.input) }} {{ tr('Token · 输出约') }} {{ tokenFormat.format(preview.token_estimate.output) }} Token
          <div>{{ tr('精审、复核和重试会增加消耗。') }}</div>
        </div>
        <div v-if="preview.token_estimate_overflow" class="token-estimate" role="alert">
          {{ tr('部分文本超过当前模型的容量，请调整模型配置或缩小送审范围。') }}
        </div>
        <div v-if="!preview.count">{{ tr('没有符合条件的条目，可更换范围、策略或审查方式。') }}</div>
      </div>
      <n-space v-else align="center" role="status"><n-spin size="small" />{{ tr('正在核对范围…') }}</n-space>
      <div class="rt-t2">{{ tr('将向当前模型发送') }}{{ domain==='names'?tr('原文、译文、角色和必要上下文'):tr('相关候选和源码') }}{{ tr('，可能产生费用。') }}{{ domain === 'names' && permission !== 'suggest' ? tr('符合条件的结果会自动写入，可在审查结果中撤销。') : tr('仅更新建议。') }}{{ tr('人工决定始终保留。') }}</div>
    </n-space>
    <template v-if="mode" #footer>
      <n-space justify="end">
        <n-button :disabled="starting" @click="closePreview">{{ tr('取消') }}</n-button>
        <n-button type="primary" :loading="starting" :disabled="!canStart" @click="start">{{ tr('开始审查') }}</n-button>
      </n-space>
    </template>
  </review-modal>
  <review-modal kind="preview" :show="!!completion" :title="tr('AI 自动审查结果')" :locked="undoing"
    @close="completion = null">
    <n-space v-if="completion" vertical size="large">
      <ProgressLine v-if="!completion.budget_reached" :value="1" status="success" />
      <div class="review-result" :class="{ warning: completion.stats.failed > 0 || completion.stats.skipped_stale > 0 || completion.stats.skipped_apply > 0 || completion.budget_reached }">
        <div v-for="item in resultStats" :key="item.key" class="result-stat" :data-stat="item.key">
          <span>{{ item.label }}</span>
          <strong>{{ completion.stats[item.key] }} {{ tr('条') }}</strong>
        </div>
      </div>
      <details v-if="completion.adviceErrors.length" open>
        <summary>{{ tr('以下项目未写入，请人工核对（最多显示 20 项）') }}</summary>
        <ul style="max-height: 18vh; overflow: auto">
          <li v-for="(reason,i) in completion.adviceErrors" :key="i">{{ reason }}</li>
        </ul>
      </details>
      <div class="budget-result" :class="{ exhausted: completion.budget_reached }"
        :data-budget-reached="completion.budget_reached" :data-tokens-used="completion.tokens_used">
        <div class="budget-line">
          <span>{{ tr('已使用 Token') }} <strong>{{ tokenFormat.format(completion.tokens_used) }}</strong></span>
          <strong>{{ completion.budget_reached ? tr('预算已耗尽，已停止发起后续请求') : tr('预算未耗尽') }}</strong>
        </div>
        <div class="budget-note">{{ tr('预算按请求前的估算值检查，已发出的在途请求仍可能使实际用量超过预算。') }}</div>
      </div>
    </n-space>
    <template v-if="completion" #footer>
      <n-space justify="end">
        <n-button v-if="hasBatchId" type="warning" secondary :loading="undoing" :disabled="undoing || completion.undone"
          @click="undoApplied">
          {{ completion.undone ? tr('已撤销') : tr('撤销自动应用') }}
        </n-button>
        <n-button :disabled="undoing" @click="completion = null">{{ tr('关闭') }}</n-button>
      </n-space>
    </template>
  </review-modal>
</template>
<style scoped>
.estimate { padding:14px; background:var(--rt-surfaceActive); border-radius:8px; }
.estimate strong { color:var(--rt-primary); font-size:16px; }
.token-estimate { font-size: 12px; margin-top: 6px; }
.advanced-options { padding: 10px 12px; background: var(--rt-surfaceActive); border-radius: 8px; }
.review-result { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 18px; padding: 14px; background: var(--rt-surfaceActive); border-radius: 8px; }
.review-result.warning { border: 1px solid var(--rt-warning, #d97706); }
.result-stat { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.result-stat strong { color: var(--rt-primary); }
.budget-result { padding: 12px 14px; background: var(--rt-surfaceActive); border-radius: 8px; font-size: 13px; }
.budget-result.exhausted { border: 1px solid var(--rt-warning, #d97706); }
.budget-line { display: flex; justify-content: space-between; gap: 12px; }
.budget-result.exhausted .budget-line > strong { color: var(--rt-warning, #d97706); }
.budget-note { margin-top: 6px; color: var(--rt-text3, #888); font-size: 12px; }
</style>
