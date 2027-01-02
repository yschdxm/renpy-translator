<script setup lang="ts">
import { NButton, NText, useMessage } from 'naive-ui'
import { tr } from '../i18n'

const props = defineProps<{ label: string; text: string; available: boolean; saving: boolean; conflict: boolean }>()
defineEmits<{ save: []; cancel: [] }>()
const message = useMessage()

async function copy() {
  try {
    await navigator.clipboard.writeText(props.text)
    message.success(tr('已复制'))
  } catch { message.warning(tr('剪贴板不可用，请手动复制')) }
}
</script>

<template>
  <div class="inline-draft">
    <n-text type="warning">{{ conflict ? tr('存在冲突') : tr('存在未保存修改') }}</n-text>
    <span class="draft-content" :title="label + ' · ' + text">{{ label }} · {{ text }}</span>
    <n-button v-if="available" size="small" type="primary" :loading="saving" @click="$emit('save')">
      {{ tr('保存') }}
    </n-button>
    <n-button v-else size="small" @click="copy">{{ tr('复制') }}</n-button>
    <n-button size="small" :disabled="saving" @click="$emit('cancel')">{{ tr('放弃修改') }}</n-button>
  </div>
</template>

<style scoped>
.inline-draft { display: flex; align-items: center; gap: var(--rt-space-2); padding-top: var(--rt-space-2); }
.draft-content { flex: 1; min-width: 0; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
</style>
