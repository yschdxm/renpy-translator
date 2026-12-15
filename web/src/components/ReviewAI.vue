<script setup lang="ts">
import { ref, watch } from 'vue'
import { NButton, NCheckbox, NModal, NRadio, NRadioGroup, NSpace, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import type { useJobTask } from '../composables/useJobTask'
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
const skip = ref(true)
const starting = ref(false)
const preview = ref<{count:number;total:number;manual:number;cached:number;digest:string}>()
let seq = 0
function open(value: string) {
  scope.value = value === 'one' ? 'selected' : 'filtered'
  skip.value = value !== 'one'
  mode.value = value
}
function payload() {
  return {domain:props.domain, filters:props.filters, mode:mode.value, scope:scope.value,
    skip_cached:skip.value, keys:mode.value==='one' ? [props.one] : props.selected}
}
watch([mode,scope,skip],async () => {
  const id = ++seq
  preview.value = undefined
  if (!mode.value) return
  try {
    const res = await api.post<{count:number;total:number;manual:number;cached:number;digest:string}>('/api/current/review/ai',payload())
    if (id === seq) preview.value = res
  } catch(e) {
    if (id === seq) { mode.value = ''; toastError(message,e) }
  }
})
async function start() {
  if (!preview.value?.count || starting.value) return
  starting.value = true
  const body = {...payload(), digest:preview.value.digest}
  try {
    await props.runJob(() => api.post('/api/current/review/ai',body), (status, result) =>
      props.finished(status === 'succeeded' && Array.isArray(result?.keys) ? result.keys : undefined, body.scope === 'all'))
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
            <n-radio value="all">全部候选（不受分类和筛选限制）</n-radio>
            <n-radio value="selected" :disabled="!selected.length">已勾选 {{ selected.length }} 条</n-radio>
          </n-space>
        </n-radio-group>
        <n-checkbox v-model:checked="skip" :disabled="starting">跳过已有有效 AI 判定</n-checkbox>
      </template>
      <div v-if="preview" class="estimate">
        <strong>实际送审 {{ preview.count }} 条</strong>
        <div>范围内 {{ preview.total }} 条 · 已保护人工决定 {{ preview.manual }} 条 · 跳过缓存 {{ preview.cached }} 条</div>
        <div v-if="!preview.count">没有符合条件的条目，可更换范围或审查方式。</div>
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
