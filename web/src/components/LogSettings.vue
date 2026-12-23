<script setup lang="ts">
import { tr } from '../i18n'
import { computed, onActivated, onMounted, ref } from 'vue'
import { NButton, NInputNumber, NSpace, NSwitch, NText, useMessage } from 'naive-ui'
import { api, copyWithFeedback, toastError } from '../api/client'
import { nativeReady, openFolder } from '../api/native'
import PersistentConfirm from './PersistentConfirm.vue'

interface LogStatus { production: boolean; verbose: boolean; path: string; warning: string; retention_days: number }
const emit = defineEmits<{ changed: [] }>()
const status = ref<LogStatus>()
const retentionDays = ref<number | null>(30)
const busy = ref(false)
const message = useMessage()
const validDays = computed(() => typeof retentionDays.value === 'number'
  && Number.isInteger(retentionDays.value) && retentionDays.value >= 1 && retentionDays.value <= 3650)
const dirtyRetention = computed(() => status.value !== undefined && validDays.value
  && retentionDays.value !== status.value.retention_days)
const shortening = computed(() => status.value !== undefined && validDays.value
  && (retentionDays.value as number) < status.value.retention_days)

async function update(enabled?: boolean) {
  if (busy.value) return
  busy.value = true
  try {
    if (enabled == null) {
      status.value = await api.get<LogStatus>('/api/logs/status')
      retentionDays.value = status.value.retention_days
      return
    }
    // 临时详细日志开关与未保存的保留天数相互独立。
    const keepDraft = status.value && retentionDays.value !== status.value.retention_days
    status.value = await api.put<LogStatus>('/api/logs/verbose?enabled=' + enabled)
    if (!keepDraft) retentionDays.value = status.value.retention_days
  } catch (e) { toastError(message, e) }
  finally { busy.value = false }
}
async function saveRetention() {
  if (busy.value || !dirtyRetention.value) return false
  busy.value = true
  try {
    const next = await api.put<LogStatus>('/api/logs/retention', { days: retentionDays.value })
    status.value = next
    retentionDays.value = next.retention_days
    emit('changed')
    return true
  } catch (e) {
    toastError(message, e)
    return false
  } finally {
    busy.value = false
  }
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
    <n-text strong>{{ tr('应用日志') }}</n-text>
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
    <n-space align="center">
      <n-text>{{ tr('日志保留天数') }}</n-text>
      <n-input-number v-model:value="retentionDays" :min="1" :max="3650" :precision="0" :step="1"
                      :disabled="busy" size="small" :aria-label="tr('日志保留天数')" style="width: 110px" />
      <n-text>{{ tr('天') }}</n-text>
      <persistent-confirm v-if="shortening" @positive-click="saveRetention">
        <template #trigger>
          <n-button size="small" :disabled="busy || !dirtyRetention" :loading="busy">{{ tr('保存') }}</n-button>
        </template>
        {{ tr('缩短期限会删除过期的应用日志，无法撤销。') }}
      </persistent-confirm>
      <n-button v-else size="small" :disabled="busy || !dirtyRetention" :loading="busy"
                @click="saveRetention">{{ tr('保存') }}</n-button>
    </n-space>
    <n-text depth="3">
      {{ tr('应用日志按天保存在本机。默认保留 30 天，可在日志设置中调整。') }}
      <template v-if="status.production">{{ tr('生产环境默认只保存错误日志。') }}</template>
      {{ tr('诊断包仅包含运行环境及最近错误的编号和堆栈位置，不含 AI 请求正文。') }}
    </n-text>
  </n-space>
  <n-text v-else-if="busy">{{ tr('正在加载') }}</n-text>
  <n-button v-else size="small" @click="update()">{{ tr('重试') }}</n-button>
</template>
<style scoped>
.rt-log-settings { margin-block: 1rem; overflow-wrap: anywhere; }
</style>
