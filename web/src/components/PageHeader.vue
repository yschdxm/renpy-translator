<script setup lang="ts">
/** 统一页头：标题 + 作用域副标题 + 本页帮助。页面操作放在 PageToolbar 的 actions 槽。
 *  放在 PageToolbar 的 #title 槽里（页面骨架统一由 PageShell 提供） */
import PageHelp from './PageHelp.vue'

defineProps<{
  title: string
  subtitle?: string
  helpSection?: string
}>()
</script>

<template>
  <div class="page-header">
    <h2 class="page-header__title">{{ title }}</h2>
    <span v-if="subtitle" class="page-header__subtitle">{{ subtitle }}</span>
    <page-help v-if="helpSection" :section="helpSection" />
    <slot name="actions" />
  </div>
</template>

<style scoped>
/* 不带 margin-bottom：页头常内嵌在工具栏行里，自带下边距会把标题顶得比按钮高 */
.page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--rt-space-2);
  min-inline-size: 0;
  max-inline-size: 100%;
  overflow-wrap: anywhere;
}
.page-header__title {
  margin: 0;
  font-size: var(--rt-fs-xl);
  font-weight: 600;
  line-height: 1.3;
  color: var(--rt-text1);
}
.page-header__subtitle {
  font-size: var(--rt-fs-xs);
  color: var(--rt-text3);
}
</style>
