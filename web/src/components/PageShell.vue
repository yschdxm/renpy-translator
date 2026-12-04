<script setup lang="ts">
/** 页面骨架：工具栏（不滚）/ 唯一滚动区 / 分页（不滚）三槽
 *
 * 分页器与工具栏在滚动区之外，永远压不住表格内容——这是 issue #6 的结构性
 * 解法（原先靠 sticky + 容器 padding 让位，inset 与 padding 叠加就会遮挡末行）。
 * body 是本页唯一的滚动容器，通过 SCROLL_EL_KEY 提供给 usePageScroll，
 * 顶替原先 AppInner 共享的 n-layout-content 滚动容器。
 */
import { provide, ref } from 'vue'
import { SCROLL_EL_KEY } from '../composables/usePageScroll'

withDefaults(defineProps<{
  /** head/body 是否带页面内边距；全幅布局（图谱、诊断两栏）传 false */
  padded?: boolean
}>(), { padded: true })

const bodyRef = ref<HTMLElement | null>(null)
provide(SCROLL_EL_KEY, () => bodyRef.value)
</script>

<template>
  <div class="page-shell">
    <header v-if="$slots.head" class="page-shell__head" :class="{ 'page-shell__head--pad': padded }">
      <slot name="head" />
    </header>
    <div ref="bodyRef" class="page-shell__body" :class="{ 'page-shell__body--pad': padded }">
      <slot />
    </div>
    <footer v-if="$slots.foot" class="page-shell__foot">
      <slot name="foot" />
    </footer>
  </div>
</template>

<style scoped>
.page-shell {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.page-shell__head { flex: none; }
.page-shell__head--pad { padding: var(--rt-space-4) var(--rt-space-6) 0; }
.page-shell__body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
.page-shell__body--pad { padding: var(--rt-space-4) var(--rt-space-6) var(--rt-space-6); }
.page-shell__foot {
  flex: none;
  padding: var(--rt-space-2) var(--rt-space-6);
  border-top: 1px solid var(--rt-border);
  background: var(--rt-surface0);
}
</style>
