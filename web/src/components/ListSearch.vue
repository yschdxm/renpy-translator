<script setup lang="ts">
import { tr } from '../i18n'
import { SearchOutline } from '@vicons/ionicons5'
import { NButton, NIcon, NInput, NInputGroup } from 'naive-ui'

defineProps<{ placeholder: string, explicit?: boolean, disabled?: boolean }>()
const value = defineModel<string>('value', { required: true })
const emit = defineEmits<{ submit: [] }>()

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) emit('submit')
}
</script>

<template>
  <n-input-group class="list-search">
    <n-input v-model:value="value" size="small" :disabled="disabled" :clearable="!explicit"
             :placeholder="placeholder" :input-props="{ 'aria-label': placeholder }"
             @keydown="onKeydown">
      <template #prefix><n-icon :component="SearchOutline" /></template>
    </n-input>
    <n-button v-if="explicit" :disabled="disabled" size="small" @click="emit('submit')">{{ tr('搜索') }}</n-button>
  </n-input-group>
</template>

<style scoped>
.list-search { width: min(var(--list-search-width, 280px), 100%); }
</style>
