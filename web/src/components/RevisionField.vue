<script setup lang="ts">
import { NInput } from 'naive-ui'

defineOptions({ inheritAttrs: false })
defineProps<{ label?: string }>()
const value = defineModel<string>('value', { required: true })
</script>

<template>
  <div class="revision-field">
    <span v-if="label" class="rt-fs12 rt-t2">{{ label }}</span>
    <n-input v-bind="$attrs" v-model:value="value" type="textarea" size="small"
             :autosize="{ minRows: 1, maxRows: 6 }" />
    <div class="revision-field__actions"><slot /></div>
  </div>
</template>

<style scoped>
.revision-field {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--rt-space-2);
}
.revision-field__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  justify-content: flex-end;
  align-items: center;
}
</style>
