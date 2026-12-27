<script setup lang="ts">
import { tr } from '../i18n'
import { onActivated, onMounted, ref } from 'vue'
import { NButton, NSpin, useMessage } from 'naive-ui'
import { toastError } from '../api/client'
import { readPreferences } from '../i18n/sync'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import LanSettings from '../components/LanSettings.vue'
import { useSessionStore } from '../stores/session'
import PreferencesForm from '../components/PreferencesForm.vue'
import type { Setup } from '../composables/preferences'

const session = useSessionStore()
const setup = ref<Setup>()
const message = useMessage()
const form = ref<InstanceType<typeof PreferencesForm>>()
const loading = ref(false)
async function refresh() {
  if (setup.value || loading.value) return
  loading.value = true
  try {
    setup.value = await readPreferences()
  } catch (e) { toastError(message, e) }
  finally { loading.value = false }
}
onMounted(refresh)
onActivated(refresh)
function saved(enabled: boolean) {
  window.dispatchEvent(new CustomEvent('rt:preferences', {detail: enabled}))
}
</script>
<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title><page-header :title="tr('偏好设置')" help-section="20" /></template>
        <template #actions>
          <lan-settings v-if="!session.remote" />
          <n-button v-if="form && !form.wizard" size="small"
                    :disabled="form.busy || form.saving || form.saveFailed || form.invalid"
                    @click="form.startWizard()">{{ tr('重新运行向导') }}</n-button>
          <n-button v-if="!setup && !loading" size="small" @click="refresh">{{ tr('重试') }}</n-button>
        </template>
        <template #meta>
          <n-spin v-if="loading" size="small" />
          <span v-else-if="form?.status" role="status">{{ form.status }}</span>
        </template>
      </page-toolbar>
    </template>
    <div class="page-narrow page-stack">
      <preferences-form v-if="setup" ref="form" :setup="setup" @done="saved" />
    </div>
  </page-shell>
</template>
