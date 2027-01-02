<script setup lang="ts">
import { NButton, NText } from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
import { tr } from '../i18n'
import { renderIcon } from './icons'

defineProps<{
  loading?: boolean
  disabled?: boolean
  failed?: boolean
  label?: string
}>()
defineEmits<{ refresh: [] }>()
</script>

<template>
  <n-text v-if="failed" role="alert" type="error" class="rt-fs13">{{ tr('加载失败') }}</n-text>
  <n-button size="small" quaternary class="page-refresh"
            :loading="loading" :disabled="disabled || loading"
            :type="failed ? 'warning' : 'default'" :render-icon="renderIcon(RefreshOutline)"
            :title="failed ? tr('重试') : tr('刷新')" :aria-label="failed ? tr('重试') : label || tr('刷新')"
            @click="$emit('refresh')">
    <template v-if="failed" #default>{{ tr('重试') }}</template>
  </n-button>
</template>
