<script setup lang="ts">
import { tr } from '../i18n'
/** 统一分页条：左侧总数、右侧页码 + 每页条数
 *
 * 受控组件（page 从 1 起）。服务端分页（TextsPage/GlossaryPage）与客户端
 * 切片（NamesPage）共用；放在 PageShell 的 #foot 槽里，永不遮挡表格。
 */
import { NPagination } from 'naive-ui'

withDefaults(defineProps<{
  /** 当前页，从 1 起 */
  page: number
  pageSize: number
  itemCount: number
  pageSizes?: number[]
  showSizePicker?: boolean
}>(), {
  pageSizes: () => [20, 50, 100],
  showSizePicker: true,
})

const emit = defineEmits<{
  'update:page': [page: number]
  'update:pageSize': [size: number]
}>()
</script>

<template>
  <div class="pager">
    <span class="pager__total">{{ tr('共') }} {{ itemCount }} {{ tr('条') }}</span>
    <n-pagination
      :page="page" :item-count="itemCount" :page-size="pageSize"
      :page-slot="7" :show-size-picker="showSizePicker" :page-sizes="pageSizes"
      @update:page="emit('update:page', $event)"
      @update:page-size="emit('update:pageSize', $event)"
    />
  </div>
</template>

<style scoped>
.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--rt-space-3);
}
.pager__total {
  color: var(--rt-text3);
  font-size: var(--rt-fs-xs);
  font-variant-numeric: tabular-nums;
}
</style>
