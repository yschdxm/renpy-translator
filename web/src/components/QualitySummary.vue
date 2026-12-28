<script setup lang="ts">
import { NSpace, NText } from 'naive-ui'
import { tr } from '../i18n'
import type { QualitySummary } from '../lib/quality'
import QualityCheck from './QualityCheck.vue'

defineProps<{ summary: QualitySummary }>()
defineEmits<{ changed: [] }>()
</script>

<template>
  <n-space align="center">
    <n-text :type="summary.total ? 'warning' : 'default'">{{ tr('译文检查') }} · {{ summary.total }}</n-text>
    <quality-check v-for="(count, kind) in summary.counts" :key="kind" :kind="kind"
      :count="count" @changed="$emit('changed')" />
  </n-space>
</template>
