<script setup lang="ts">
import { tr } from '../i18n'
import { NInput, NSpace, NSwitch, NText } from 'naive-ui'
import { bytes, type Original } from '../composables/preferences'

defineProps<{
  original?: Original
  zip?: File | null
  parts?: File[]
  estimate: string
  loading: boolean
}>()
const backup = defineModel<boolean>('backup', {required:true})
const version = defineModel<string>('version', {required:true})
</script>
<template>
  <n-text v-if="loading" depth="3">{{ tr('正在读取备份设置…') }}</n-text>
  <n-text v-else-if="original">
    {{ original.name }} · {{ original.version }} · {{ bytes(original.size) }}{{ tr('，使用前自动校验。') }}
  </n-text>
  <n-space v-else vertical>
    <n-space align="center"><n-switch v-model:value="backup" />{{ tr('备份原游戏') }}</n-space>
    <n-input v-if="backup" v-model:value="version" :placeholder="tr('备份版本说明（可选）')" />
    <n-text depth="3" class="rt-fs12">
      <template v-if="!backup">{{ tr('请自行保留原游戏，日后修复项目时可能需要。') }}</template>
      <template v-else-if="zip">{{ tr('ZIP 大小') }} {{ bytes(zip.size + (parts?.reduce((total, f) => total + f.size, 0) || 0)) }}{{ tr('，备份约占解压后一份游戏的空间。') }}</template>
      <template v-else>{{ estimate || tr('完整备份约占一份原游戏的空间。') }}</template>
    </n-text>
  </n-space>
</template>
