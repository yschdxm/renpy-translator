<script setup lang="ts">
import { NButton, NModal, NSpace } from 'naive-ui'
import { tr } from '../i18n'

defineProps<{ show: boolean; title?: string; action?: string }>()
defineEmits<{ cancel: []; discard: [] }>()
</script>

<template>
  <n-modal :show="show" preset="dialog" type="warning" :closable="false" :mask-closable="false"
    :title="title || tr('放弃未保存的修改？')" :aria-label="title || tr('放弃未保存的修改？')"
    @update:show="visible => { if (!visible) $emit('cancel') }">
    <slot />
    <template #action>
      <n-space justify="end">
        <n-button size="small" @click="$emit('cancel')">{{ tr('继续编辑') }}</n-button>
        <slot name="keep" />
        <n-button size="small" type="warning" @click="$emit('discard')">{{ action || tr('放弃修改并继续') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>
