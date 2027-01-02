<script setup lang="ts">
/** 页面骨架：工具栏（不滚）/ 唯一滚动区 / 分页（不滚）三槽
 *
 * 分页器与工具栏在滚动区之外，永远压不住表格内容——这是 issue #6 的结构性
 * 解法（原先靠 sticky + 容器 padding 让位，inset 与 padding 叠加就会遮挡末行）。
 * body 是本页唯一的滚动容器（.page-shell__body），usePageScroll 按这个选择器
 * 取当前活动页的滚动元素做位置保留。
 */
withDefaults(defineProps<{
  /** head/body 是否带页面内边距；全幅布局（图谱、诊断两栏）传 false */
  padded?: boolean
}>(), { padded: true })
</script>

<template>
  <div class="page-shell">
    <header v-if="$slots.head" class="page-shell__head" :class="{ 'page-shell__head--pad': padded }">
      <slot name="head" />
    </header>
    <div class="page-shell__body" :class="{ 'page-shell__body--pad': padded }">
      <slot />
    </div>
    <footer v-if="$slots.foot" class="page-shell__foot">
      <slot name="foot" />
    </footer>
  </div>
</template>

<style scoped>
.page-shell {
  --page-inset: var(--rt-space-6);
  height: 100%;
  min-height: 0;
  min-inline-size: 0;
  display: flex;
  flex-direction: column;
}
.page-shell__head {
  flex: none;
  /* 仅在短窗或多行筛选占满视区时让页头独立滚动，给正文留出操作空间。 */
  background: var(--rt-surface0);
  border-block-end: 1px solid var(--rt-border);
  max-block-size: 50%;
  overflow: auto;
}
.page-shell__head--pad {
  /* 为底部控件的焦点环留出空间，避免焦点或边框触发滚动条。 */
  padding: var(--rt-space-3) var(--page-inset);
}
.page-shell__body {
  flex: 1;
  min-height: 0;
  min-inline-size: 0;
  overflow: auto;
}
.page-shell__body--pad { padding: var(--rt-space-4) var(--page-inset) var(--page-inset); }
.page-shell__head--pad + .page-shell__body--pad { padding-block-start: var(--rt-space-3); }
.page-shell__foot {
  flex: none;
  padding: var(--rt-space-2) var(--page-inset);
  border-top: 1px solid var(--rt-border);
  background: var(--rt-surface0);
}
@media (max-width: 960px), (max-height: 600px) {
  .page-shell { --page-inset: var(--rt-space-3); }
  .page-shell__head--pad,
  .page-shell__body--pad { padding-block-start: var(--rt-space-3); }
  .page-shell__head--pad + .page-shell__body--pad { padding-block-start: var(--rt-space-2); }
}
</style>
