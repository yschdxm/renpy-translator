<script setup lang="ts">
import { tr } from '../i18n'
import { NButton, NModal } from 'naive-ui'

defineProps<{
  kind: 'workspace' | 'revision' | 'preview'
  title: string
  show: boolean
  locked?: boolean
  blockEscape?: boolean
  refreshable?: boolean
  refreshDisabled?: boolean
}>()
defineEmits<{ close: []; refresh: [] }>()
</script>

<template>
  <n-modal :show="show" preset="card" role="dialog" :title="title" :aria-label="title"
    class="rt-review-modal" :class="'rt-review-' + kind" :mask-closable="false"
    :closable="!locked" :close-on-esc="!locked && !blockEscape"
    @update:show="v => { if (!v && !locked) $emit('close') }">
    <template v-if="$slots.actions || refreshable" #header-extra>
      <div class="review-tools">
        <slot name="actions" />
        <n-button v-if="refreshable" size="small" :disabled="refreshDisabled" @click="$emit('refresh')">{{ tr('刷新') }}</n-button>
      </div>
    </template>
    <slot />
    <template v-if="$slots.footer" #footer><slot name="footer" /></template>
  </n-modal>
</template>

<style>
.rt-review-modal.n-card {
  width: min(var(--review-width), 96vw);
  max-height: 94dvh;
  max-width: 96vw;
  overflow-wrap: anywhere;
}
.rt-review-workspace { --review-width: 1160px; height: min(850px, 94dvh); }
.rt-review-revision { --review-width: 940px; }
.rt-review-preview { --review-width: 580px; }
.rt-review-modal > .n-card-header { gap: var(--rt-space-2); flex-wrap: wrap; }
.rt-review-modal > .n-card-header .n-card-header__main { flex: 1 1 auto; }
.rt-review-modal .review-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--rt-space-2);
}
.rt-review-modal > .n-card-content { min-height: 0; overflow: auto; }
.rt-review-workspace.n-card > .n-card-content { padding: 0; display: flex; flex-direction: column; }
.rt-review-modal > .n-card__footer { flex: none; }
.rt-review-revision .revision-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--rt-space-2);
  padding: var(--rt-space-3);
  border-top: 1px solid var(--rt-border);
}
.rt-review-revision .revision-list {
  max-height: clamp(9rem, 100dvh - 320px, 58dvh);
  overflow: auto;
  overflow-wrap: anywhere;
  scrollbar-gutter: stable;
}
@media (max-width: 740px) {
  .rt-review-modal > .n-card-header .n-card-header__extra { order: 1; flex-basis: 100%; }
}
</style>
