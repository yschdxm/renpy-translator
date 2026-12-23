<script setup lang="ts">
import { tr } from '../i18n'
import { NButton, NInput, NInputGroup } from 'naive-ui'

defineProps<{ placeholder: string, explicit?: boolean }>()
const value = defineModel<string>('value', { required: true })
const emit = defineEmits<{ submit: [] }>()

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) emit('submit')
}
</script>

<template>
  <n-input-group class="list-search">
    <n-input v-model:value="value" size="small" :clearable="!explicit"
             :placeholder="placeholder" :input-props="{ 'aria-label': placeholder }"
             @keydown="onKeydown" />
    <n-button v-if="explicit" size="small" @click="emit('submit')">{{ tr('搜索') }}</n-button>
  </n-input-group>
</template>

<style scoped>
.list-search { width: min(280px, 100%); }
</style>
