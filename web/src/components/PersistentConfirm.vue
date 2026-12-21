<script setup lang="ts">
import { ref } from 'vue'
import { NPopconfirm } from 'naive-ui'

const props = defineProps<{ onPositiveClick: (event: MouseEvent) => unknown }>()
const visible = ref(false)
const pending = ref(false)

// Only explicit actions may dismiss the confirmation. NPopconfirm also
// requests show=false on an outside click, so don't bind show with v-model.
async function confirm(event: MouseEvent) {
  if (pending.value) return false
  pending.value = true
  try {
    if (await props.onPositiveClick(event) !== false) visible.value = false
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <NPopconfirm :show="visible" @update:show="show => { if (show) visible = true }"
    :positive-button-props="{ loading: pending }" :negative-button-props="{ disabled: pending }"
    @positive-click="confirm" @negative-click="visible = false">
    <template #trigger><slot name="trigger" /></template>
    <slot />
  </NPopconfirm>
</template>
