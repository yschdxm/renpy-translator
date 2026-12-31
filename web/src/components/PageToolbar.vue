<script setup lang="ts">
/** 页面工具栏：标题在行首，操作靠行尾，状态独占下一行。
 *
 * 动作层级由页面自己排：L1 主操作（实心主色）→ L2 次操作（描边）→ L3 更多（幽灵）。
 */
</script>

<template>
  <div class="page-toolbar">
    <div v-if="$slots.title" class="page-toolbar__title"><slot name="title" /></div>
    <div v-if="$slots.actions || $slots.refresh" class="page-toolbar__actions">
      <slot name="actions" />
      <slot name="refresh" />
    </div>
    <div v-if="$slots.meta" class="page-toolbar__meta"><slot name="meta" /></div>
  </div>
</template>

<style scoped>
.page-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2) var(--rt-space-3);
}
.page-toolbar__title,
.page-toolbar__actions,
.page-toolbar__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  min-inline-size: 0;
  max-inline-size: 100%;
  overflow-wrap: anywhere;
}
.page-toolbar__actions {
  /* 先让操作在标题旁的剩余空间内折行，空间过小时再整组换行。 */
  flex: 1 1 18rem;
  justify-content: flex-end;
  margin-inline-start: auto;
}
.page-toolbar__meta {
  flex-basis: 100%;
  color: var(--rt-text3);
  font-size: var(--rt-fs-xs);
}
/* 插槽存在但条件内容为空时也不占用间距。 */
.page-toolbar > :empty { display: none; }
</style>
