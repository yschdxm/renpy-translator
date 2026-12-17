<script setup lang="ts">
import { ref, watch } from 'vue'
import { NButton, NModal, NRadio, NRadioGroup, NSelect, NSpace, NText, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import type { useJobTask } from '../composables/useJobTask'

type CachePolicy = 'skip_high' | 'skip_all' | 'rerun'

interface ReviewPreview {
  count: number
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
  digest: string
}

const props = defineProps<{
  domain: 'names' | 'embedded'
  filters: object
  selected: string[]
  disabled: boolean
  one?: string
  finished: (keys?: string[], all?: boolean) => void
  runJob: ReturnType<typeof useJobTask>['runJob']
}>()
const message = useMessage()
const mode = ref('')
const scope = ref('filtered')
const cachePolicy = ref<CachePolicy>('skip_high')
const starting = ref(false)
const preview = ref<ReviewPreview>()
let seq = 0

const cachePolicyOptions = [
  { label: '跳过已有高置信判定（推荐）', value: 'skip_high' },
  { label: '跳过所有有效 AI 判定', value: 'skip_all' },
  { label: '重新审查（忽略已有 AI 缓存）', value: 'rerun' },
]

function open(value: string) {
  scope.value = value === 'one' ? 'selected' : 'filtered'
  cachePolicy.value = value === 'one' ? 'rerun' : 'skip_high'
  mode.value = value
}

function payload() {
  const policy: CachePolicy = mode.value === 'one' ? 'rerun' : cachePolicy.value
  return {
    domain: props.domain,
    filters: props.filters,
    mode: mode.value,
    scope: scope.value,
    cache_policy: policy,
    skip_cached: policy !== 'rerun',
    keys: mode.value === 'one' ? [props.one] : props.selected,
  }
}

watch([mode, scope, cachePolicy], async () => {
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

async function start() {
  if (!preview.value?.count || starting.value) return
  starting.value = true
  const body = { ...payload(), digest: preview.value.digest }
  try {
    await props.runJob(
      () => api.post('/api/current/review/ai', body),
      (status, result) =>
        props.finished(
          status === 'succeeded' && Array.isArray(result?.keys) ? result.keys : undefined,
          body.scope === 'all',
        ),
    )
    mode.value = ''
  } finally { starting.value = false }
}
</script>

<template>
  <n-button v-if="one" size="small" text type="primary" :disabled="disabled" @click="open('one')">AI 核对本条</n-button>
  <template v-else>
    <n-button size="small" secondary :disabled="disabled" @click="open('smart')">AI 智能审查</n-button>
    <n-button size="small" :disabled="disabled" @click="open('deep')">AI 深度审查</n-button>
  </template>
  <n-modal :show="!!mode" preset="card" style="width:min(520px,95vw)" :mask-closable="false"
    :title="mode==='one'?'AI 核对本条':mode==='smart'?'AI 智能审查':'AI 深度审查'"
    @update:show="v => { if(!v) mode='' }">
    <n-space vertical size="large">
      <template v-if="mode !== 'one'">
        <div>{{ mode==='smart' ? '仅检查疑难、遗漏或有冲突的候选。' : '逐条深入核对指定范围，包括规则已判定的内容。' }}</div>
        <n-radio-group v-model:value="scope" :disabled="starting">
          <n-space vertical>
            <n-radio value="filtered">当前分类和筛选结果（跨页）</n-radio>
            <n-radio value="all">{{ domain === 'names' ? (mode === 'smart' ? '全项目智能审查（不受分类和筛选限制）' : '全项目深度核查（含弱线索与已排除句）') : '全部候选（不受分类和筛选限制）' }}</n-radio>
            <n-radio value="selected" :disabled="!selected.length">已勾选 {{ selected.length }} 条</n-radio>
          </n-space>
        </n-radio-group>
        <n-space vertical :size="4">
          <n-text depth="2" style="font-size: 12px">已有 AI 判定处理策略</n-text>
          <n-select
            v-model:value="cachePolicy"
            size="small"
            :options="cachePolicyOptions"
            :disabled="starting"
          />
        </n-space>
      </template>
      <div v-if="preview" class="estimate">
        <strong>实际送审 {{ preview.count }} 条</strong>
        <div v-if="domain === 'names' && preview.dedup_reused" style="font-size: 12px; margin-top: 2px">
          涉及文本 {{ preview.affected_count }} 条 · 重复复用 {{ preview.dedup_reused }} 条 · 实际送审 {{ preview.count }} 条
        </div>
        <div>范围内 {{ preview.total }} 条 · 人工跳过 {{ preview.manual }} 条 · 缓存命中 {{ preview.cached }} 条</div>
        <div v-if="domain === 'names'" style="font-size: 12px; margin-top: 4px">
          纯发现跳过 {{ preview.discovery_only || 0 }} 条 · 仅角色级待定 {{ preview.role_pending || 0 }} 条 · 规则已解决 {{ preview.rule_resolved || 0 }} 条
        </div>
        <div v-if="preview.uncertain_reusable" style="font-size: 12px; margin-top: 4px">
          其中 {{ preview.uncertain_reusable }} 条已有依据未变的低置信/不确定判定，如需跳过可切换为「跳过所有有效 AI 判定」。
        </div>
        <div v-if="!preview.count">没有符合条件的条目，可更换范围、策略或审查方式。</div>
      </div>
      <div v-else>正在核对范围…</div>
      <div class="rt-t2">将向当前模型发送{{ domain==='names'?'原文、译文、角色和必要上下文':'相关候选和源码' }}，可能产生费用。仅更新建议，人工决定始终保留。</div>
      <n-space justify="end">
        <n-button :disabled="starting" @click="mode=''">取消</n-button>
        <n-button type="primary" :loading="starting" :disabled="!preview?.count" @click="start">开始审查</n-button>
      </n-space>
    </n-space>
  </n-modal>
</template>
<style scoped>
.estimate { padding:14px; background:var(--rt-surfaceActive); border-radius:8px; }
.estimate strong { color:var(--rt-primary); font-size:16px; }
</style>
