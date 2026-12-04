<script setup lang="ts">
/** 页面工具栏：标题区 / 动作区 / 右侧信息三段，窄窗自动换行
 *
 * 动作层级由页面自己排：L1 主操作（实心主色）→ L2 次操作（描边）→ L3 更多（幽灵）。
 */
</script>

<template>
  <div class="page-toolbar">
    <div class="page-toolbar__title"><slot name="title" /></div>
    <div class="page-toolbar__actions"><slot name="actions" /></div>
    <div class="page-toolbar__meta"><slot name="meta" /></div>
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
.page-toolbar__actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  min-width: 0;
}
.page-toolbar__meta {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: var(--rt-space-3);
  color: var(--rt-text3);
  font-size: var(--rt-fs-xs);
}
</style>
