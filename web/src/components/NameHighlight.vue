<script setup lang="ts">
import { computed } from 'vue'
import {
  buildHighlightSegments,
  type HighlightSegment,
  type HighlightSpan,
} from '../lib/nameHighlights'

const props = withDefaults(defineProps<{
  text: string
  spans?: readonly HighlightSpan[]
  selectedKey?: string | readonly string[] | null
  hoveredKey?: string | readonly string[] | null
  interactive?: boolean
  disabled?: boolean
  maxLength?: number
}>(), {
  spans: () => [],
  selectedKey: null,
  hoveredKey: null,
  interactive: false,
  disabled: false,
  maxLength: undefined,
})

const emit = defineEmits<{
  select: [segment: HighlightSegment]
  hover: [keys: string[] | null]
}>()

const segments = computed(() =>
  buildHighlightSegments(props.text, props.spans, {
    selectedKey: props.selectedKey,
    hoveredKey: props.hoveredKey,
    maxLength: props.maxLength,
  }),
)

function onSelect(seg: HighlightSegment) {
  if (!props.interactive || props.disabled || !seg.marked) return
  emit('select', seg)
}

function onHover(seg: HighlightSegment | null) {
  if (!props.interactive || props.disabled) return
  emit('hover', seg?.marked ? seg.pairKeys : null)
}
</script>

<template><span class="nh-root"><template v-for="(seg, i) in segments" :key="i"><span
  v-if="seg.marked"
  class="nh-mark marked"
  :class="[
    `nh-state-${seg.state}`,
    {
      'is-selected': seg.selected,
      'is-linked': seg.linked,
      'is-interactive': interactive && !disabled,
    },
  ]"
  data-highlight="true"
  :data-state="seg.state"
  :data-highlight-id="seg.id"
  :data-pair-keys="seg.pairKeys.join(',')"
  :data-selected="String(seg.selected)"
  :data-linked="String(seg.linked)"
  :role="interactive ? 'button' : undefined"
  :tabindex="interactive && !disabled ? 0 : undefined"
  :aria-label="seg.ariaLabel || seg.label || seg.text"
  :aria-pressed="interactive ? seg.selected : undefined"
  :aria-disabled="interactive && disabled ? true : undefined"
  @click="onSelect(seg)"
  @keydown.enter.prevent="onSelect(seg)"
  @keydown.space.prevent="onSelect(seg)"
  @mouseenter="onHover(seg)"
  @mouseleave="onHover(null)"
  @focus="onHover(seg)"
  @blur="onHover(null)"
>{{ seg.text }}</span><template v-else>{{ seg.text }}</template></template></span></template>

<style scoped>
.nh-root {
  white-space: inherit;
}

.nh-mark {
  --nh-bg: var(--rt-surfaceActive, rgba(59, 130, 246, 0.16));
  --nh-fg: var(--rt-primary, #2563eb);
  --nh-border: rgba(59, 130, 246, 0.45);
  background: var(--nh-bg);
  color: var(--nh-fg);
  border: 1px solid var(--nh-border);
  border-radius: 3px;
  padding: 0 2px;
  font-weight: 600;
  box-decoration-break: clone;
  -webkit-box-decoration-break: clone;
  user-select: text;
  transition: outline-color 0.12s ease, box-shadow 0.12s ease, background-color 0.12s ease;
}

.nh-mark.is-interactive {
  cursor: pointer;
}

/* 待/需要判断：橙色 */
.nh-state-pending {
  --nh-bg: var(--rt-hl-pending-bg, rgba(245, 158, 11, 0.2));
  --nh-fg: var(--rt-hl-pending-fg, var(--rt-warning, #d97706));
  --nh-border: var(--rt-hl-pending-border, rgba(245, 158, 11, 0.55));
}

/* 可直接关联：蓝色 */
.nh-state-ready {
  --nh-bg: var(--rt-hl-ready-bg, var(--rt-primaryBg, rgba(59, 130, 246, 0.16)));
  --nh-fg: var(--rt-hl-ready-fg, var(--rt-primary, #2563eb));
  --nh-border: var(--rt-hl-ready-border, rgba(59, 130, 246, 0.55));
}

/* 已确认：浅绿色 */
.nh-state-confirmed {
  --nh-bg: var(--rt-hl-confirmed-bg, var(--rt-successBg, rgba(34, 197, 94, 0.16)));
  --nh-fg: var(--rt-hl-confirmed-fg, var(--rt-success, #16a34a));
  --nh-border: var(--rt-hl-confirmed-border, rgba(34, 197, 94, 0.5));
}

/* 冲突：红色 */
.nh-state-conflict {
  --nh-bg: var(--rt-hl-conflict-bg, var(--rt-errorBg, rgba(239, 68, 68, 0.18)));
  --nh-fg: var(--rt-hl-conflict-fg, var(--rt-error, #dc2626));
  --nh-border: var(--rt-hl-conflict-border, rgba(239, 68, 68, 0.6));
}

/* 疑似新名：紫色 */
.nh-state-discovery {
  --nh-bg: var(--rt-hl-discovery-bg, rgba(168, 85, 247, 0.18));
  --nh-fg: var(--rt-hl-discovery-fg, var(--rt-syntaxFunc, #9333ea));
  --nh-border: var(--rt-hl-discovery-border, rgba(168, 85, 247, 0.55));
}

/* 原译文对应联动强调 */
.nh-mark.is-linked {
  box-shadow: 0 0 0 1px currentColor;
  filter: saturate(1.15);
}

/* 选中描边 */
.nh-mark.is-selected {
  outline: 2px solid currentColor;
  outline-offset: 0;
  box-shadow: 0 0 0 1px currentColor;
}
</style>
