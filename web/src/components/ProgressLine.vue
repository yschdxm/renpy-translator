<!-- 统一进度条组件。
     规范（与后端 emit_progress 约定对齐）：
     - 任务级进度一律传 0-1（后端 emit_progress 约定）；
     - 统计级 0-100 的值传入前由调用方除以 100；
     - 高度统一 8px，不允许各页面自定义 height，不允许页面直接用 n-progress；
     - status 保持受控：不传即 'default'，不做 value>=1 自动 success。
     阶段文本由后端 progress text 提供，格式「正在{动作}... ({done}/{total})」。 -->
<script setup lang="ts">
import { computed } from 'vue'
import { NProgress } from 'naive-ui'
import { percent } from '../lib/progress'

interface Props {
  /** 进度值 0-1（超出范围自动 clamp） */
  value: number
  /** 受控状态，不传为 'default' */
  status?: 'default' | 'success' | 'error' | 'warning'
  /** 进行中动画，透传给 n-progress */
  processing?: boolean
  /** 是否显示百分比文本（默认显示） */
  showText?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  status: 'default',
  processing: false,
  showText: true,
})

const percentage = computed(() => percent(props.value, props.processing))
</script>

<template>
  <NProgress
    type="line"
    :percentage="percentage"
    :status="status"
    :processing="processing"
    :show-indicator="showText"
    :height="8"
  />
</template>
