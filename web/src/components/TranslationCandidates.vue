<script setup lang="ts">
import { computed, ref } from 'vue'
import { NButton } from 'naive-ui'
import { tr } from '../i18n'

interface Candidate {
  id: string
  folder: string
  layer: string
  kind: 'exact' | 'alias' | 'variant' | 'unknown'
  total: number
  translated: number | null
  preview?: string[]
  selected: boolean
  remembered?: boolean
}

type Answer = { action: 'keep' | 'delete'; selected: string[] } | { action: 'cancel' | 'skip' }
const props = defineProps<{ payload: Record<string, unknown>; disabled: boolean }>()
const emit = defineEmits<{ answer: [answer: Answer] }>()
const candidates = computed(() => props.payload.candidates as Candidate[])
const matches = (row: Candidate) => row.kind === 'exact' || row.kind === 'alias'
const hasTarget = computed(() => candidates.value.some(matches))
const hasPreview = computed(() => candidates.value.some(row => row.preview?.length))
const canDelete = computed(() => props.payload.can_delete === true)

// AppInner keys this component by question_id. Replayed snapshots must not reset a choice.
const checked = ref(candidates.value
  .filter(row => row.selected === true && (matches(row) || row.remembered === true))
  .map(row => row.id))
const selection = computed(() => {
  const ids = new Set(checked.value)
  return candidates.value.filter(row => ids.has(row.id)).map(row => row.id)
})
const allSelected = computed(() => selection.value.length > 0 && selection.value.length === candidates.value.length)
function deleteAll() {
  if (props.disabled || !canDelete.value || !allSelected.value) return
  emit('answer', { action:'delete', selected:selection.value })
}
function revealPreview(event: Event) {
  const details = event.currentTarget as HTMLDetailsElement
  if (details.open) details.scrollIntoView?.({ block:'nearest' })
}
function kindLabel(kind: Candidate['kind']) {
  switch (kind) {
    case 'exact': return tr('与目标语言一致')
    case 'alias': return tr('同一语言的别名')
    case 'variant': return tr('地区变体')
    default: return tr('未识别的语言')
  }
}
</script>

<template>
  <section class="translation-candidates" :aria-label="tr('发现已有译文')">
    <div class="heading">
      <strong class="rt-fs16">{{ tr('发现已有译文') }}</strong>
      <span class="rt-fs13">{{ tr('目标语言') }} <bdi class="rt-primary">{{ payload.target_name }}</bdi>
        <bdi v-if="payload.target_layer" class="rt-t2 rt-mono">{{ payload.target_layer }}</bdi>
      </span>
    </div>
    <div class="rt-fs13 rt-t2">
      <p v-if="!hasTarget">{{ tr('未找到与目标语言明确匹配的译本。可跳过导入，或手动勾选已核对的译本。') }}</p>
      <p v-if="candidates.length">{{ hasPreview
        ? tr('请先预览译文。勾选即确认该译本适用于目标语言。')
        : tr('勾选即确认该译本适用于目标语言。') }}</p>
    </div>
    <ul v-if="candidates.length" class="choices">
      <li v-for="row in candidates" :key="row.id">
        <label>
          <input v-model="checked" type="checkbox" :value="row.id" :disabled="disabled" />
          <span class="identity">
            <span><span class="rt-fs12 rt-t2">{{ tr('文件夹') }}</span> <bdi>{{ row.folder }}</bdi></span>
            <span><span class="rt-fs12 rt-t2">{{ tr('语言标识') }}</span> <bdi class="rt-mono">{{ row.layer }}</bdi></span>
            <span class="rt-fs12" :class="matches(row) ? 'rt-primary' : 'rt-warning'">{{ kindLabel(row.kind) }}</span>
          </span>
        </label>
        <div class="metadata rt-fs13 rt-t2">
          <span>{{ tr('已译') }} <bdi>{{ row.translated ?? tr('未知') }}</bdi> · {{ tr('总计') }} {{ row.total }}</span>
          <span v-if="!row.preview?.length">{{ tr('没有可预览的译文') }}</span>
        </div>
        <details v-if="row.preview?.length" @toggle="revealPreview">
          <summary class="rt-primary rt-fs13" :aria-label="[tr('预览'), row.folder, row.layer].join(' · ')">
            {{ tr('预览') }}
          </summary>
          <p v-for="(sample, index) in row.preview" :key="index" dir="auto" class="rt-prewrap">{{ sample }}</p>
        </details>
      </li>
    </ul>
    <div v-if="canDelete || payload.translation_choice === 'update'" class="rt-fs13 rt-t2">
      <span v-if="canDelete">{{ tr('删除操作仅影响游戏副本中的目标语言译本，不会修改原游戏。') }}</span>
      <span v-if="payload.translation_choice === 'update'">{{ canDelete ? ' ' : '' }}{{ tr('项目中已保存的人工译文会保留。') }}</span>
    </div>
    <div class="actions">
      <n-button size="small" :disabled="disabled" @click="emit('answer', {action:'cancel'})">
        {{ tr('取消') }}
      </n-button>
      <n-button v-if="!hasTarget" size="small" :disabled="disabled" @click="emit('answer', {action:'skip'})">
        {{ tr('跳过导入') }}
      </n-button>
      <n-button size="small" type="primary" :disabled="disabled || !selection.length"
                @click="emit('answer', {action:'keep', selected:selection})">
        {{ tr('导入所选译文') }}
      </n-button>
      <n-button v-if="canDelete" size="small" secondary type="error" :disabled="disabled || !allSelected"
                @click="deleteAll">
        {{ tr('删除全部目标译本并重新翻译') }}
      </n-button>
    </div>
  </section>
</template>

<style scoped>
/* 只在本题出现时压缩日志，给候选列表和换行的操作按钮留出空间。 */
:global(.job-dialog__body:has(.translation-candidates)) {
  max-height: calc(100dvh - 7.5rem);
  overflow: hidden auto;
}
:global(.job-dialog__body:has(.translation-candidates) .job-dialog__log) {
  max-height: clamp(1lh, 100dvh - 42rem, 4lh);
}
:global(.job-dialog__question:has(.translation-candidates)), .translation-candidates {
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.translation-candidates {
  gap: var(--rt-space-2);
  padding-block-start: var(--rt-space-3);
  border-block-start: 1px solid var(--rt-border);
  overflow-wrap: anywhere;
}
p, ul { margin: 0; }
.heading, .identity, .metadata, .actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--rt-space-1) var(--rt-space-3);
}
.heading, .metadata { justify-content: space-between; }
.heading > span { display: flex; flex-wrap: wrap; gap: var(--rt-space-1) var(--rt-space-2); }
.choices {
  min-height: min(6rem, 23vh);
  max-height: min(48vh, 26rem);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0;
  list-style: none;
  border: 1px solid var(--rt-borderStrong);
  border-radius: var(--rt-radius-md);
}
li { padding: var(--rt-space-2) var(--rt-space-3); }
li + li { border-block-start: 1px solid var(--rt-border); }
li:has(:checked) { background: var(--rt-surfaceActive); }
label { display: flex; gap: var(--rt-space-2); align-items: baseline; cursor: pointer; }
input { margin: 0; inline-size: 1rem; block-size: 1rem; flex: none; accent-color: var(--rt-primary); }
.identity { min-width: 0; flex: 1; }
.identity > :last-child { margin-inline-start: auto; }
.metadata, details { margin-inline-start: calc(1rem + var(--rt-space-2)); }
summary { cursor: pointer; width: fit-content; }
details p { margin-block-start: var(--rt-space-1); padding: var(--rt-space-2); background: var(--rt-surface0); }
.actions { justify-content: flex-end; gap: var(--rt-space-2); }
.actions .n-button { max-width: 100%; height: auto; min-height: var(--n-height); padding-block: var(--rt-space-1); }
.actions :deep(.n-button__content) { white-space: normal; line-height: 1.4; text-align: center; }
@media (max-height: 600px) {
  :global(.job-dialog__body:has(.translation-candidates)), .translation-candidates, .actions { row-gap: var(--rt-space-1); }
  :global(.job-dialog__body:has(.translation-candidates) .job-dialog__log-panel) { padding-block: var(--rt-space-1); }
  .translation-candidates { padding-block-start: var(--rt-space-1); }
  .choices { min-height: 5rem; }
  li { padding-block: var(--rt-space-1); }
}
</style>
