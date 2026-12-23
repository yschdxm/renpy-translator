<script setup lang="ts">
import { tr } from '../i18n'
import { onActivated, onMounted, ref } from 'vue'
import { NButton, NSpace, NSwitch, NText, useMessage } from 'naive-ui'
import { api, copyWithFeedback, toastError } from '../api/client'
import { nativeReady, openFolder } from '../api/native'

interface LogStatus { production: boolean; verbose: boolean; path: string; warning: string }
const status = ref<LogStatus>()
const busy = ref(false)
const message = useMessage()
async function update(enabled?: boolean) {
  if (busy.value) return
  busy.value = true
  try {
    status.value = enabled == null ? await api.get<LogStatus>('/api/logs/status')
      : await api.put<LogStatus>('/api/logs/verbose?enabled=' + enabled)
  } catch (e) { toastError(message, e) }
  finally { busy.value = false }
}
async function reveal() {
  const path = status.value?.path
  if (!path) return
  try {
    if (await nativeReady()) await openFolder(path)
    else await copyWithFeedback(message, path)
  } catch (e) { toastError(message, e) }
}
onMounted(() => update())
onActivated(() => update())
</script>
<template>
  <n-space v-if="status" vertical class="rt-log-settings">
    <n-text strong>{{ tr('应用错误日志') }}</n-text>
    <n-text v-if="status.warning" type="warning">{{ tr('日志写入异常（') }}{{ status.warning }}{{ tr('），请检查目录权限。') }}</n-text>
    <n-text depth="3">{{ status.path || tr('当前没有可写目录') }}</n-text>
    <n-space align="center">
      <n-button v-if="status.path" size="small" @click="reveal">{{ tr('打开或复制目录') }}</n-button>
      <n-button size="small" tag="a" href="/api/logs/report" download="diagnostics.zip">{{ tr('导出脱敏诊断包') }}</n-button>
      <template v-if="status.production">
        <n-switch :value="status.verbose" :disabled="busy" :loading="busy" size="small" :aria-label="tr('临时详细日志')" @update:value="update" />
        <n-text>{{ tr('临时详细日志（服务重启后关闭）') }}</n-text>
      </template>
      <n-text v-else>{{ tr('开发环境已启用详细日志') }}</n-text>
    </n-space>
    <n-text depth="3">{{ tr('详细日志开关只影响文件记录。') }}{{ tr('诊断包仅包含运行环境及最近错误的编号和堆栈位置，不含 AI 请求正文。') }}</n-text>
  </n-space>
  <n-text v-else-if="busy">{{ tr('正在加载') }}</n-text>
  <n-button v-else size="small" @click="update()">{{ tr('重试') }}</n-button>
</template>
<style scoped>
.rt-log-settings { margin-block: 1rem; overflow-wrap: anywhere; }
</style>
