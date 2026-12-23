<script setup lang="ts">
import { tr } from '../../i18n'
/** 草稿与内置默认 / 全局覆盖 / 项目覆盖的行级差异对照 */
import { computed, ref, watch } from 'vue'
import { NSelect, NTag } from 'naive-ui'
import type { PromptItem } from './promptUtils'
import { diffLines } from './promptUtils'

type DiffTarget = 'default' | 'global' | 'project'

const props = defineProps<{
  prompt: PromptItem
  draft: string
}>()

const target = ref<DiffTarget>('default')

const options = computed(() => [
  { get label() { return tr('对照：内置默认') }, value: 'default' },
  {
    label: props.prompt.global_override !== null ? tr('对照：全局覆盖') : tr('对照：全局覆盖（无）'),
    value: 'global',
    disabled: props.prompt.global_override === null,
  },
  {
    label: props.prompt.project_override !== null ? tr('对照：项目覆盖') : tr('对照：项目覆盖（无）'),
    value: 'project',
    disabled: props.prompt.project_override === null,
  },
])

watch(() => props.prompt.id, () => {
  target.value = 'default'
})

const baseText = computed(() => {
  if (target.value === 'global') return props.prompt.global_override ?? props.prompt.default_text
  if (target.value === 'project') return props.prompt.project_override ?? props.prompt.default_text
  return props.prompt.default_text
})

const result = computed(() => diffLines(baseText.value, props.draft))
const isIdentical = computed(() => result.value.added === 0 && result.value.removed === 0)
</script>

<template>
  <div class="prompt-diff">
    <div class="prompt-diff__bar">
      <n-select v-model:value="target" :options="options" size="small"
                :aria-label="tr('选择差异对照基准')" style="width: 210px" />
      <n-tag v-if="isIdentical" size="small" type="success">{{ tr('与基准一致') }}</n-tag>
      <template v-else>
        <n-tag size="small" type="success">+{{ result.added }}</n-tag>
        <n-tag size="small" type="error">-{{ result.removed }}</n-tag>
      </template>
    </div>

    <div v-if="isIdentical" class="prompt-diff__same rt-fs12 rt-t3">
      {{ tr('当前草稿与所选基准内容完全一致。') }}
    </div>
    <div v-else class="prompt-diff__lines rt-mono rt-fs12">
      <div v-for="(line, idx) in result.lines" :key="idx"
           class="prompt-diff__line" :class="`is-${line.type}`">
        <span class="prompt-diff__gutter">{{ line.type === 'add' ? '+' : line.type === 'del' ? '-' : ' ' }}</span>
        <span class="prompt-diff__text">{{ line.text || ' ' }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.prompt-diff { display: flex; flex-direction: column; gap: var(--rt-space-2); }
.prompt-diff__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--rt-space-2); }
.prompt-diff__same {
  padding: var(--rt-space-2) var(--rt-space-3);
  border: 1px dashed var(--rt-border);
  border-radius: var(--rt-radius-md);
}
.prompt-diff__lines {
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface0);
  max-height: 260px;
  overflow: auto;
}
.prompt-diff__line { display: flex; gap: var(--rt-space-2); padding: 1px var(--rt-space-2); }
.prompt-diff__line.is-add { background: var(--rt-successBg); color: var(--rt-success); }
.prompt-diff__line.is-del { background: var(--rt-errorBg); color: var(--rt-error); }
.prompt-diff__line.is-same { color: var(--rt-text2); }
.prompt-diff__gutter { width: 14px; flex: none; user-select: none; }
.prompt-diff__text { white-space: pre-wrap; overflow-wrap: anywhere; min-width: 0; }
</style>
