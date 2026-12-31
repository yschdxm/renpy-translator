<script setup lang="ts">
import { computed, onActivated, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCard, NSelect, NSpace, NText, useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import PageToolbar from '../components/PageToolbar.vue'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import TranslationOptions from '../components/TranslationOptions.vue'
import { useTranslationOptions } from '../composables/useTranslationOptions'
import { useSessionStore } from '../stores/session'
import { projectId } from '../workspace'
import { tr } from '../i18n'

interface Binding {
  binding: string
  legacy?: boolean
  revision: number
  effective: string
  models: {id:string; name:string; model:string}[]
}
const router = useRouter()
const message = useMessage()
const session = useSessionStore()
const options = useTranslationOptions(ref(true))
const value = ref<Binding>()
const saving = ref(false)
const choices = computed(() => [
  ...(value.value?.legacy ? [{label:tr('全局') + ' → ' + tr('项目'), value:'legacy', disabled:true}] : []),
  {label: tr('全局') + ' · ' + tr('默认'), value: ''},
  ...(value.value?.models ?? []).map(m => ({label:m.name + ' · ' + m.model, value:m.id})),
])
const effective = computed(() => choices.value.find(c => c.value && c.value === value.value?.effective))
const endpoint = '/api/current/model-binding'
let epoch = 0
async function loadBinding() {
  const ticket = ++epoch
  try {
    const result = await api.get<Binding>(endpoint)
    if (ticket === epoch) value.value = result
  } catch (e) { if (ticket === epoch) toastError(message, e) }
}
async function select(binding:string) {
  if (!value.value || saving.value || (!value.value.legacy && binding === value.value.binding)) return
  saving.value = true
  const ticket = ++epoch
  try {
    const result = await api.put<Binding>(endpoint, { binding, expected_revision:value.value.revision })
    if (ticket === epoch) value.value = result
    else await loadBinding()
    await session.refresh()
    toastOk(message, tr('已保存'))
  } catch (e) {
    toastError(message, e)
    await loadBinding()
  } finally { saving.value = false }
}
const loading = ref(false)
async function reload() {
  if (loading.value || saving.value) return
  loading.value = true
  try { await Promise.all([loadBinding(), options.loadTranslateOptions()]) }
  finally { loading.value = false }
}
let mounted = false
onMounted(() => {
  window.addEventListener('rt:model-changed', loadBinding)
  reload()
  queueMicrotask(() => { mounted = true })
})
onActivated(() => { if (mounted) reload() })
onUnmounted(() => { epoch++; window.removeEventListener('rt:model-changed', loadBinding) })
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title><page-header help-section="1,6" :title="tr('翻译模式')" :subtitle="session.currentProject" /></template>
        <template #actions>
          <n-button size="small" @click="router.push('/dialogue?style=1')">{{ tr('风格指南') }}</n-button>
          <n-button size="small" @click="router.push('/prompts')">{{ tr('提示词设置') }}</n-button>
        </template>
        <template #refresh><page-refresh :loading="loading" :disabled="saving" @refresh="reload" /></template>
      </page-toolbar>
    </template>
    <n-space vertical size="large">
      <n-card :title="tr('模型配置')" size="small">
        <n-space vertical>
          <n-select :aria-label="tr('模型配置')" :disabled="!value || saving"
                    :value="value?.legacy ? 'legacy' : value?.binding || ''" :options="choices" :fallback-option="false"
                    :placeholder="tr('未配置')" @update:value="select" />
          <n-space align="center">
            <n-text :type="effective ? 'default' : 'warning'">{{ effective?.label ?? tr('未配置') }}</n-text>
            <n-button secondary size="small" @click="router.push('/models')">{{ tr('模型配置') }}</n-button>
            <n-button secondary size="small" @click="router.push({path:'/usage', query:{project:projectId}})">
              {{ tr('用量统计') }}
            </n-button>
          </n-space>
        </n-space>
      </n-card>
      <translation-options :options="options" />
    </n-space>
  </page-shell>
</template>
