<script setup lang="ts">
import { tr } from '../i18n'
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
    if (setup.value) return
    setup.value = await api.get<Setup>('/api/preferences')
    revision.value++
  } catch (e) { toastError(message, e) }
}
onActivated(refresh)
function saved(enabled: boolean) {
  window.dispatchEvent(new CustomEvent('rt:preferences', {detail: enabled}))
  setup.value = undefined
  void refresh()
}
</script>
<template>
  <page-shell>
    <template #head><page-header :title="tr('偏好设置')" help-section="20" /></template>
    <div class="page-narrow page-stack">
      <preferences-form v-if="setup" :key="revision" :setup="setup" @done="saved" />
      <log-settings />
    </div>
  </page-shell>
</template>
