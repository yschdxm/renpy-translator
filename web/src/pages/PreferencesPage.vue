<script setup lang="ts">
import { onActivated, ref } from 'vue'
import { useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import LogSettings from '../components/LogSettings.vue'
import PreferencesForm from '../components/PreferencesForm.vue'
import type { Setup } from '../composables/preferences'

const setup = ref<Setup>()
const message = useMessage()
const revision = ref(0)
async function refresh() {
  try {
    setup.value = await api.get<Setup>('/api/preferences')
    revision.value++
  } catch (e) { toastError(message, e) }
}
onActivated(refresh)
function saved(enabled: boolean) {
  window.dispatchEvent(new CustomEvent('rt:preferences', {detail: enabled}))
  void refresh()
}
</script>
<template>
  <page-shell>
    <template #head><page-header title="偏好设置" /></template>
    <div style="max-width: 700px">
      <log-settings />
      <preferences-form v-if="setup" :key="revision" :setup="setup" @done="saved" />
    </div>
  </page-shell>
</template>
